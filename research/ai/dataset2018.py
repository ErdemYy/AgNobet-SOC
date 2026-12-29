"""AI-01A. Labelled windows from the local CSE-CIC-IDS2018 recordings. Development data only.

    python -m research.ai.dataset2018 build      (streams the recordings once, writes a small cache)

Every block gets a fresh extractor, so neither a flow nor a host's own history crosses a block.
Labels never enter a vector: they come from the publisher's schedule and, beside it, from whether
the published attacker address was seen in the window. A window on which the two disagree is
``ambiguous`` and used by no model. That is still a schedule label, not an independent one.
"""

import gzip
import json
import os
import sys
import time
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from ipaddress import ip_address
from pathlib import Path
from typing import Any

from research.ai import sensor
from research.ai.features import (
    BASELINE_MIN,
    SCHEMA_SHA256,
    WINDOW_SECONDS,
    FeatureWindows,
    Record,
    WindowVector,
)
from research.ai.leakage import Sample
from research.detection.cic2018_eval import base

SOURCE = "https://www.unb.ca/cic/datasets/ids-2018.html"
EMBARGO_SECONDS = 120  # as in DETECT-01B
MIN_FREE_RAM, MIN_FREE_DISK = 2 << 30, 20 << 30
NET = "172.31.69."
FLOOD = frozenset(
    {
        "18.218.115.60", "18.219.9.1", "18.219.32.43", "18.218.55.126", "52.14.136.135",
        "18.219.5.43", "18.216.200.189", "18.218.229.235", "18.218.11.51", "18.216.24.42",
    }
)  # fmt: skip
BOT = frozenset({"18.219.211.138"})


def _utc(text: str) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=UTC).timestamp())


@dataclass(frozen=True)
class Block:
    """One uninterrupted stretch of one host. ``event`` names the attack it holds, if any."""

    name: str
    files: tuple[str, ...]
    host: str
    begin: str  # UTC
    end: str
    event: str | None = None
    attack: tuple[str, str] | None = None  # publisher schedule, UTC (AST + 4 h)
    attackers: frozenset[str] = frozenset()

    @property
    def group(self) -> str:
        return "cse-cic-ids2018/" + self.begin[:10]


C, B = "paket_c_2018_ddos/", "paket_b_2018_botnet/capEC2AMAZ-O4EL3NG-172.31.69."
D1, D2 = "2018-02-21T", "2018-03-02T"
QUIET = C + "capEC2AMAZ-O4EL3NG-172.31.69.10.pcap"


def _bots() -> Iterator[Block]:
    for host, files in (("26", ("26a", "26")), ("29", ("29",)), ("30", ("30",))):
        paths = tuple(f"{B}{f}.pcap" for f in files)
        for part, begin, end, start, stop in (
            ("am", "12:40", "16:30", "14:11", "15:34"),
            ("pm", "16:45", "21:31", "18:24", "19:55"),
        ):
            yield Block(
                f"bot_{part}_h{host}", paths, NET + host, D2 + begin, D2 + end,
                f"bot_{part}", (D2 + start, D2 + stop), BOT,
            )  # fmt: skip


BLOCKS = (
    # One quiet server, four stretches with ten minutes between them.
    Block("quiet_1", (QUIET,), NET + "10", D1 + "12:25", D1 + "14:00"),
    Block("quiet_2", (QUIET,), NET + "10", D1 + "14:10", D1 + "15:45"),
    Block("quiet_3", (QUIET,), NET + "10", D1 + "15:55", D1 + "17:30"),
    Block("quiet_4", (QUIET,), NET + "10", D1 + "17:40", D1 + "20:00"),
    # The LOIC flood is about 1 M packets per window; its first 5 minutes give 30 windows.
    Block(
        "loic_udp", (C + "UCAP172.31.69.28_part_1.deflate",), NET + "28",
        D1 + "12:30", D1 + "14:14:10", "loic_udp", (D1 + "14:09", D1 + "14:43"), FLOOD,
    ),
    Block(
        "hoic", (C + "UCAP172.31.69.28_part_2.deflate",), NET + "28",
        D1 + "17:50", D1 + "21:00", "hoic", (D1 + "18:05", D1 + "19:05"), FLOOD,
    ),
    *_bots(),
)  # fmt: skip


def store() -> Path:
    """Research artefacts: outside Git, outside the product and outside every live profile."""
    return Path(os.environ.get("LOCALAPPDATA", "")) / "AgNobet" / "ai-research" / "ai-01a"


def label(block: Block, start: int, attacker_packets: int) -> str:
    if block.attack is None:
        return "benign" if attacker_packets == 0 else "ambiguous"
    begin, end = (_utc(t) for t in block.attack)
    if begin <= start and start + WINDOW_SECONDS <= end:
        return "attack" if attacker_packets else "ambiguous"
    if start < end + EMBARGO_SECONDS and start + WINDOW_SECONDS > begin - EMBARGO_SECONDS:
        return "embargo"
    return "ambiguous" if attacker_packets else "benign"


def exclusion(vector: WindowVector) -> str | None:
    if "partial_window" in vector.quality["flags"]:
        return "partial_window"
    return "baseline_warmup" if vector.quality["baselineWindows"] < BASELINE_MIN else None


def extract_block(block: Block, rows: Iterator[Record]) -> list[dict[str, Any]]:
    """Vectors plus label facts. The facts are counted beside the extractor, never inside it."""
    host = ip_address(block.host)
    attackers = {ip_address(a) for a in block.attackers}
    decode = sensor.capture_module().endpoints
    facts: dict[int, Counter[str]] = {}
    now = 0

    def watched(frame: bytes, wire: int) -> Any:
        h = decode(frame, wire)
        if h is not None:
            seen = facts.setdefault(now, Counter())
            if h.src in attackers or h.dst in attackers:
                seen["attacker"] += 1
            syn = h.tcp_flags is not None and h.tcp_flags & 0x17 == 0x02
            if syn and h.dst == host and not h.src.is_private and h.src not in attackers:
                seen["outsideAttempts"] += 1  # unsolicited internet traffic in "normal"
        return h

    windows = FeatureWindows([host], watched)
    vectors: list[WindowVector] = []
    begin, end = _utc(block.begin), _utc(block.end)
    for stamp, wire, frame in rows:
        if stamp < begin:
            continue
        if stamp >= end:
            break
        now = int(stamp) // WINDOW_SECONDS * WINDOW_SECONDS
        vectors += windows.feed((stamp, wire, frame))
    vectors += windows.finish()
    out = []
    for v in vectors:
        seen = facts.get(v.start, Counter())
        out.append({
            "block": block.name, "start": v.start, "values": v.values, "missing": v.missing,
            "quality": v.quality, "label": label(block, v.start, seen["attacker"]),
            "excluded": exclusion(v),
            "attackerPacketShare": round(seen["attacker"] / v.quality["packets"], 4),
            "outsideAttempts": seen["outsideAttempts"],
        })  # fmt: skip
    return out


def _chain(block: Block) -> Iterator[Record]:
    for name in block.files:
        with sensor.open_recording(base() / name) as stream:
            yield from sensor.records(stream)


def _build(block: Block) -> dict[str, Any]:
    begun = time.perf_counter()
    rows = extract_block(block, _chain(block))
    from research.ai.resources import peak_rss

    path = store() / "windows" / f"{block.name}.jsonl.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as out:
        for row in rows:
            out.write(json.dumps(row, allow_nan=False) + "\n")
    return {
        "block": block.name, "windows": len(rows),
        "packets": sum(r["quality"]["packets"] for r in rows),
        "seconds": round(time.perf_counter() - begun, 1), "peakRssMiB": round(peak_rss() / 2**20),
        "schema": SCHEMA_SHA256,
    }  # fmt: skip


def build(workers: int = 4) -> list[dict[str, Any]]:
    from research.ai.resources import require

    require(store(), MIN_FREE_RAM, MIN_FREE_DISK)
    done = []
    with ProcessPoolExecutor(workers) as pool:
        for row in pool.map(_build, BLOCKS):
            print(row, flush=True)
            done.append(row)
    text = json.dumps(done, indent=1) + "\n"
    (store() / "build.json").write_text(text, encoding="utf-8")
    return done


def load(block: Block) -> list[dict[str, Any]]:
    with gzip.open(store() / "windows" / f"{block.name}.jsonl.gz", "rt", encoding="utf-8") as rows:
        return [json.loads(line) for line in rows]


def samples(block: Block, rows: list[dict[str, Any]]) -> list[Sample]:
    """Usable windows only: complete, warmed up and with an undisputed label."""
    return [
        Sample(
            WindowVector(0, r["start"], tuple(r["values"]), r["missing"], r["quality"]),
            r["label"] == "attack", "cse-cic-ids2018", block.group,
        )
        for r in rows
        if r["excluded"] is None and r["label"] in ("attack", "benign")
    ]  # fmt: skip


def census(block: Block, rows: list[dict[str, Any]]) -> dict[str, Any]:
    kept = [r for r in rows if r["excluded"] is None]
    benign = [r for r in kept if r["label"] == "benign"]
    attack = [r for r in kept if r["label"] == "attack"]
    shares = sorted(r["attackerPacketShare"] for r in attack)
    return {
        "day": block.begin[:10], "event": block.event, "windows": len(rows),
        "excluded": dict(Counter(r["excluded"] for r in rows if r["excluded"])),
        "labels": dict(Counter(r["label"] for r in kept)),
        "degradedQuality": dict(Counter(f for r in kept for f in r["quality"]["flags"])),
        "benignWithOutsideAttempts": sum(r["outsideAttempts"] > 0 for r in benign),
        "attackerPacketShareMedian": shares[len(shares) // 2] if shares else None,
    }  # fmt: skip


if __name__ == "__main__":
    if sys.argv[1:] != ["build"]:
        raise SystemExit(__doc__)
    build()
