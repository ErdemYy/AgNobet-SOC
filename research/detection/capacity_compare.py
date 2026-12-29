"""DETECT-03A. The V1 engine before and after the capacity repair, on the same recordings.

    python -m research.detection.capacity_compare one <old|new> <input>
    python -m research.detection.capacity_compare decisions   every input, both engines, 3 at a time
    python -m research.detection.capacity_compare cost        heavy inputs one by one, two rounds
    python -m research.detection.capacity_compare summary     write docs/evidence/detect-03a

Offline only. "old" is the engine of commit ab8a4ce, read from Git. Signals go through the product's
alert engine with packet time as its clock, so the unchanged merge, repeat and quota rules apply.
The recordings have no independent labels: the counts say what the engine did, not whether it was
right. Per-signal rows stay outside the repository; no address is written.
"""

import json
import os
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from itertools import pairwise
from pathlib import Path
from types import ModuleType
from typing import Any

from research.ai import iot23, sensor
from research.ai.bench2 import rss
from research.ai.extract2 import until_cut

ROOT = Path(__file__).resolve().parents[2]
BASE = "ab8a4ce"
ENGINE = "deploy/professional-live/live_ids.py"
RECORDINGS = ("hide_and_seek", "muhstik", "hakai", "torii", "mirai", "hue_bridge", "echo_dot")
MADE_UP = ("connection_spray", "spoofed_udp", "pressure_then_quiet")
COST = ("muhstik", "connection_spray", "spoofed_udp", "pressure_then_quiet")
Record = tuple[float, int, bytes]
DEVICE = "192.168.50.2"


def store() -> Path:
    folder = iot23.store().parent / "detect-03a"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def engine(name: str) -> Any:
    sensor.capture_module()  # makes the sensor folder importable
    if name == "new":
        return import_module("live_ids")
    source = subprocess.run(  # noqa: S603
        ["git", "show", f"{BASE}:{ENGINE}"],  # noqa: S607
        cwd=ROOT, check=True, capture_output=True,
    ).stdout  # fmt: skip
    module = ModuleType("live_ids_before")
    exec(compile(source, "live_ids_before.py", "exec"), module.__dict__)  # noqa: S102 - our own commit
    return module


def made_up(name: str) -> Iterator[Record]:
    """Header bytes in memory; nothing is sent. Peers come from 93.0.0.0/8 and 45.0.0.0/8."""
    from research.ai.tests.test_ai_fast import SYN, frame

    start = 1_700_000_000.0
    if name == "spoofed_udp":  # one datagram each from ever new senders to one host
        base = bytearray(frame("45.0.0.1", DEVICE, 4000, 9999, proto=17))
        for i in range(400_000):
            base[26:30] = (0x2D000000 + i + 1).to_bytes(4, "big")
            yield start + 40 + i * 40 / 400_000, len(base), bytes(base)
        return
    base = bytearray(frame(DEVICE, "93.0.0.1", 3000, 23, flags=SYN))
    windows = 3 if name == "connection_spray" else 40
    for w in range(windows):  # a third of the long input is under pressure, then it is quiet
        count = 130_000 if name == "connection_spray" else (60_000 if w < 6 else 2_000)
        for i in range(count):
            base[30:34] = (0x5D000000 + w * 200_000 + i + 1).to_bytes(4, "big")
            yield start + w * 60 + i * 9 / count, 54, bytes(base)


def records(name: str, note: list[str]) -> tuple[str, Iterator[Record]]:
    if name in MADE_UP:
        return DEVICE, made_up(name)
    entry = iot23.load_manifest()["scenarios"][name]
    path = iot23.store() / "raw" / name / entry["files"]["recording"]["name"]

    def rows() -> Iterator[Record]:
        with iot23.recording(path) as stream:
            yield from until_cut(sensor.records(stream, snaplen=128), note)

    return entry["device"], rows()


def entries(value: Any) -> int:
    if isinstance(value, dict):
        return len(value) + sum(entries(v) for v in value.values())
    return len(value) if isinstance(value, (list, tuple, set)) else 0


def tables(pipe: Any) -> dict[str, int]:
    """Stored entries per detector: open windows and long-lived tables."""
    out = {"payload_memory": len(pipe.established)}
    for d in pipe.detectors:
        out[d.name] = sum(entries(state) for state, *_ in d.windows.values())
        for table in ("history", "initiator", "contacted", "forgotten"):
            if hasattr(d, table):
                out[f"{d.name}.{table}"] = len(getattr(d, table))
    return out


def one(which: str, name: str) -> dict[str, Any]:
    live_ids = engine(which)
    alerts: Any = import_module("live_alerts")
    clock = [0.0]
    book = alerts.AlertEngine(None, clock=lambda: clock[0])
    rows: list[dict[str, Any]] = []
    windows: dict[str, dict[int, bool]] = {}

    def sink(signal: dict[str, Any]) -> None:
        flags = signal["dataQuality"]["flags"]
        decision = book.ingest(signal)["decision"]
        rows.append({
            "id": signal["evidence"]["windowSha256"], "detector": signal["detector"],
            "rule": signal["rule"], "flags": flags, "decision": decision,
            "key": signal["dedupKey"], "start": signal["window"]["start"],
            "abstention": signal.get("abstention"),
        })  # fmt: skip

    def window(detector: str, start: int, ok: bool) -> None:
        seen = windows.setdefault(detector, {})
        seen[start] = seen.get(start, True) and ok

    note: list[str] = []
    device, source = records(name, note)
    pipe = live_ids.LiveIdsPipeline(
        source="offline_replay", mask=live_ids.hmac_mask(b"detect-03a-offline-compare-key"),
        evidence={}, local=[device], sink=sink, window_sink=window,
    )  # fmt: skip
    steps = Counter[int]()  # nearest-rank latency from 1 µs bins, so the measurement stays small
    longest, memory, largest = 0.0, [rss()], Counter[str]()
    began, cpu = time.perf_counter(), time.process_time()
    inside = 0.0
    for n, record in enumerate(source, 1):
        clock[0] = max(clock[0], record[0])
        t = time.perf_counter()
        pipe.observe(record)
        spent = time.perf_counter() - t
        inside += spent
        steps[int(spent * 1e6)] += 1
        longest = max(longest, spent)
        if n % 5_000 == 0:
            memory.append(rss())
        if n % 20_000 == 0:
            largest |= Counter(tables(pipe))
    pipe.finish()
    wall, cpu = time.perf_counter() - began, time.process_time() - cpu
    memory.append(rss())
    status = pipe.status()
    result = {
        "engine": which, "input": name, "packets": pipe.packets,
        "readStopped": note[0].split(":")[0] if note else None,
        "windows": {
            d: {"closed": len(w), "degraded": sum(not ok for ok in w.values())}
            for d, w in sorted(windows.items())
        },
        "signals": len(rows), "decisions": dict(Counter(r["decision"] for r in rows)),
        "byDetector": {
            d: dict(Counter(r["decision"] for r in rows if r["detector"] == d))
            for d in sorted({r["detector"] for r in rows})
        },
        "abstainedFlags": dict(Counter(
            "+".join(r["flags"]) for r in rows if r["decision"] == "abstained")),
        "abstentionReasons": book.summary()["alerts"]["offline_replay"]["abstentionReasons"]
        if which == "new" else None,
        "capacityEvents": status["capacityEvents"], "stateItemsAtEnd": status["stateItems"],
        "detectors": status.get("detectors", {}).get("items"),
        "cost": {
            "packetsPerSecondInEngine": round(pipe.packets / inside),
            "microsecondsPerPacket": round(inside / pipe.packets * 1e6, 2),
            "cpuSeconds": round(cpu, 1), "wallSeconds": round(wall, 1),
            "p50us": quantile(steps, 0.5), "p95us": quantile(steps, 0.95),
            "p99us": quantile(steps, 0.99), "longestMs": round(longest * 1e3, 1),
            "rssStartMiB": memory[0] >> 20, "rssMeanMiB": sum(memory) // len(memory) >> 20,
            "rssPeakMiB": max(memory) >> 20, "rssEndMiB": memory[-1] >> 20,
            "rssByTenthMiB": [memory[i * (len(memory) - 1) // 10] >> 20 for i in range(11)],
            "largestTables": dict(largest),
        },
    }  # fmt: skip
    return result | {"rows": rows}


def quantile(bins: Counter[int], q: float) -> int:
    left = q * sum(bins.values())
    for value in sorted(bins):
        left -= bins[value]
        if left <= 0:
            return value
    return 0


def spawn(job: tuple[str, str, str]) -> None:
    kind, which, name = job
    out = subprocess.run(  # noqa: S603
        [sys.executable, "-m", __spec__.name, "one", which, name],
        cwd=ROOT, check=True, capture_output=True, env=os.environ | {"PYTHONHASHSEED": "0"},
    ).stdout  # fmt: skip
    (store() / f"{kind}-{which}-{name}.json").write_bytes(out)
    print(kind, which, name, flush=True)


def load(kind: str, which: str, name: str) -> dict[str, Any]:
    text = (store() / f"{kind}-{which}-{name}.json").read_text(encoding="utf-8")
    return dict(json.loads(text))


def difference(name: str) -> dict[str, Any]:
    """Signal by signal: which decision changed, and why the rest could not alert."""
    old, new = load("decisions", "old", name), load("decisions", "new", name)
    before = {r["id"]: r for r in old["rows"]}
    after = {r["id"]: r for r in new["rows"]}
    changed = Counter[str]()
    for key in before.keys() & after.keys():
        a, b = before[key], after[key]
        if (a["decision"], a["flags"]) != (b["decision"], b["flags"]):
            changed[
                f"{b['detector']}: {a['decision']} [{'+'.join(a['flags']) or 'ok'}] -> "
                f"{b['decision']} [{'+'.join(b['flags']) or 'ok'}]"
            ] += 1
    comparable = [k for k in old if k not in ("engine", "cost", "rows", "detectors",
                                              "abstentionReasons", "stateItemsAtEnd")]  # fmt: skip
    return {
        "onlyOld": Counter(r["detector"] for k, r in before.items() if k not in after),
        "onlyNew": Counter(r["detector"] for k, r in after.items() if k not in before),
        "changed": dict(sorted(changed.items())),
        "identical": before.keys() == after.keys() and not changed
        and all(old[k] == new[k] for k in comparable),
        "sameOrder": [r["id"] for r in old["rows"]] == [r["id"] for r in new["rows"]],
    }  # fmt: skip


# Fields added to a signal since the old engine. They explain and decide nothing (DETECT-03A, 03B).
LATER = ("abstention", "replyObservation")


def fixtures() -> dict[str, Any]:
    """The constructed lab scenarios and negative controls: do both engines say exactly the same?"""
    from research.detection import flood_benchmark as fb
    from research.validation import negative_controls as nc

    kit = fb.load_live()["ids_testkit"]
    inputs = [(f"scenario/{s.name}", list(s.rows)) for s in fb.scenarios(kit)]
    inputs += [(f"negative/{f.name}", list(f.rows)) for f in nc.fixtures()]
    different, signals, lossy = [], 0, 0
    for name, rows in inputs:
        seen = []
        for which in ("old", "new"):
            pipe = engine(which).LiveIdsPipeline(source="offline_replay", mask=str, evidence={})
            for stamp, data in rows:
                pipe.observe((stamp, len(data), data))
            pipe.finish()
            seen.append(
                sorted(
                    json.dumps({k: v for k, v in s.items() if k not in LATER}, sort_keys=True)
                    for s in pipe.signals
                )
            )
        lossy += pipe.capacity_events > 0
        signals += len(seen[1])
        if seen[0] != seen[1]:
            different.append(name)
    return {"inputs": len(inputs), "signals": signals, "withCapacityLoss": lossy,
            "different": different}  # fmt: skip


def portscan_view(name: str) -> dict[str, Any]:
    """What happened to each scan signal: distinct alert keys and the gaps between repeated ones."""
    out: dict[str, Any] = {}
    for which in ("old", "new"):
        rows = [r for r in load("decisions", which, name)["rows"]
                if r["detector"] == "portscan_behavior"]  # fmt: skip
        starts = sorted(r["start"] for r in rows)
        out[which] = {
            "signals": len(rows), "decisions": dict(Counter(r["decision"] for r in rows)),
            "rules": dict(Counter(r["rule"] for r in rows)),
            "distinctKeys": len({r["key"] for r in rows}),
            "sameWindowPairs": sum(a == b for a, b in pairwise(starts)),
            "flags": dict(Counter("+".join(r["flags"]) or "ok" for r in rows)),
        }  # fmt: skip
    return out


def summary() -> None:
    folder = ROOT / "docs/evidence/detect-03a"
    folder.mkdir(parents=True, exist_ok=True)
    names = (*RECORDINGS, *MADE_UP)
    body = {
        "schema": "agnobet-detect03a-comparison-v1", "oldEngine": BASE,
        "note": "No independent labels. Counts of engine behaviour, not of detection success.",
        "inputs": {
            n: {w: {k: v for k, v in load("decisions", w, n).items() if k not in ("rows", "cost")}
                for w in ("old", "new")} | {"difference": difference(n)}
            for n in names
        },
        "muhstikPortScan": portscan_view("muhstik"),
        "constructedLabInputs": fixtures(),
    }  # fmt: skip
    cost = {
        "schema": "agnobet-detect03a-cost-v1",
        "oldEngine": BASE,
        "note": "Offline, one process at a time, one computer. Not a live capture capacity.",
        "inputs": {
            n: {w: [load(k, w, n)["cost"] for k in ("cost1", "cost2")] for w in ("old", "new")}
            for n in COST
        },
    }
    for file, value in (("comparison.json", body), ("cost.json", cost)):
        text = json.dumps(value, indent=1, sort_keys=False) + "\n"
        (folder / file).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "one" and len(sys.argv) == 4:
        json.dump(one(sys.argv[2], sys.argv[3]), sys.stdout)
    elif command == "decisions":
        jobs = [("decisions", w, n) for n in (*RECORDINGS, *MADE_UP) for w in ("old", "new")]
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(spawn, jobs))
    elif command == "cost":
        for n in COST:
            for kind, w in (("cost1", "old"), ("cost1", "new"), ("cost2", "new"), ("cost2", "old")):
                spawn((kind, w, n))
    elif command == "summary":
        summary()
    else:
        raise SystemExit(__doc__)
