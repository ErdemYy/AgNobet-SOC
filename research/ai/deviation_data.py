"""MASTER-07. Windows of ordinary traffic, one device at a time. Development data, read-only.

    python -m research.ai.deviation_data catalog            what is on this computer, by name only
    python -m research.ai.deviation_data prepare            CICIDS2017 Wednesday and Friday

A device's view is what the live capture filter would give on that device: its own IPv4 packets, cut
to 128 bytes. Windows come from ``FastWindows``, the extractor of the product's shadow process. The
stored rows hold feature values, reasons and quality, never an address or a file name.
"""

import gzip
import json
import mmap
import os
import struct
import sys
import time
from collections import Counter
from collections.abc import Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from ipaddress import ip_address
from pathlib import Path
from typing import Any

from research.ai import sensor
from research.ai.fast import FastWindows
from research.ai.features import SNAPLEN, Record
from research.ai.features2 import SCHEMA_SHA256

DATASET = Path(os.environ.get("AGNOBET_CICIDS2017", "C:/Datasets/CICIDS2017"))
DAYS = {"wednesday": "Wednesday-workingHours.pcap", "friday": "Friday-WorkingHours.pcap"}
# Letters in every output. Left out: the web server and the Heartbleed target, both attacked by the
# publisher's schedule on these two days.
DEVICES = {
    letter: f"192.168.10.{n}"
    for letter, n in zip("ABCDEFGHIJK", (3, 5, 8, 9, 12, 14, 15, 16, 17, 19, 25), strict=True)
}
SCHEDULED_BOT = ("B", "C", "D", "F", "G")  # publisher's schedule for Friday 10:02-11:02 (UTC-3)
SAMPLE = ("friday", "H", 45 * 60)  # one device's first minutes, kept as packets for the replay
WORKERS = 8
_BLOCK, _EPB = struct.Struct("<II"), struct.Struct("<IIIIIII")
# Never opened, listed or summarised here: preregistered or blind material.
RESERVED = ("final-2", "IoT-23 21-1", "IoT-23 42-1", "IoT-23 7-1", "AIT blind environments")


def store() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / "ai-research" / "master-07"


def _resolution(body: bytes) -> tuple[int, float]:
    """Link type and time unit of an interface block, read as ``ctu13_extended`` reads them."""
    unit, at = 1e-6, 8
    while at + 4 <= len(body):
        code, size = struct.unpack_from("<HH", body, at)
        at += 4
        if code == 0:
            break
        if code == 9 and size == 1:
            unit = 2.0 ** -(body[at] & 0x7F) if body[at] & 0x80 else 10.0 ** -body[at]
        at += (size + 3) & ~3
    return struct.unpack_from("<H", body)[0], unit


def frames(path: Path, wanted: frozenset[bytes]) -> Iterator[tuple[bytes, bytes, Record]]:
    """(source, destination, record) of the IPv4 packets with a wanted end.

    The same records ``sensor.records`` gives; the rest is skipped before anything is built."""
    sensor.refuse_evaluation_data(path)
    links: list[tuple[int, float]] = []
    with path.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        at, end = 0, len(data)
        while at + 12 <= end:
            kind, size = _BLOCK.unpack_from(data, at)
            if size < 12 or at + size > end:
                break  # a cut-off last block ends the recording
            if kind == 6:
                _, _, link, high, low, kept, wire = _EPB.unpack_from(data, at)
                first = at + 28
                if kept >= 34 and data[first + 12 : first + 14] == b"\x08\x00":
                    a, b = data[first + 26 : first + 30], data[first + 30 : first + 34]
                    if (a in wanted or b in wanted) and links[link][0] == 1:
                        stamp = ((high << 32) | low) * links[link][1]
                        yield a, b, (stamp, wire, data[first : first + min(kept, SNAPLEN)])
            elif kind == 0x0A0D0D0A:
                links.clear()
            elif kind == 1:
                links.append(_resolution(data[at + 8 : at + size - 4]))
            at += size


def ordered(rows: Iterable[Record], stats: Counter[str]) -> Iterator[Record]:
    order = import_module("cicids2017").order_capture_records
    yield from order(rows, stats)


def packed(letter: str) -> bytes:
    return ip_address(DEVICES[letter]).packed


def pcap(path: Path, rows: Iterable[Record]) -> int:
    """A plain pcap of the cut frames; the original wire length stays."""
    count = 0
    with path.open("wb") as out:
        out.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, SNAPLEN, 1))
        for stamp, wire, frame in rows:
            whole = round(stamp * 1_000_000)
            out.write(struct.pack("<IIII", whole // 10**6, whole % 10**6, len(frame), wire))
            out.write(frame)
            count += 1
    return count


def line(vector: Any) -> str:
    """One stored window. ``values`` in the order of the v2 schema."""
    quality = {k: vector.quality[k] for k in ("flags", "coveredSeconds", "packets")}
    row = {"start": vector.start, "values": vector.values, "missing": vector.missing}
    return json.dumps(row | {"quality": quality}, allow_nan=False)


def _prepare(job: tuple[str, tuple[str, ...]]) -> list[dict[str, Any]]:
    """One pass over one day for a few devices, each with an extractor of its own."""
    day, letters = job
    begun = time.perf_counter()
    decode = sensor.capture_module().endpoints
    names = {packed(x): x for x in letters}
    kept: dict[str, list[Record]] = {x: [] for x in letters}
    windows = {x: FastWindows([ip_address(DEVICES[x])], decode) for x in letters}
    stats: dict[str, Counter[str]] = {x: Counter() for x in letters}
    pairs: dict[str, list[Any]] = {x: [] for x in letters}
    pending: dict[str, Any] = {}

    def feed(letter: str) -> Iterator[Record]:
        # The ordering keeps one second of packets back, so it needs one endless stream per device.
        while True:
            batch, kept[letter] = kept[letter], []
            yield from batch
            if letter in closing:
                yield from kept[letter]
                return
            yield None  # type: ignore[misc]  # a pause: the ordering hands it through at once

    closing: set[str] = set()
    for x in letters:
        pending[x] = ordered(feed(x), stats[x])

    def drain(letter: str) -> None:
        def ready() -> Iterator[Record]:
            for row in pending[letter]:
                if row is None:
                    return
                yield row

        pairs[letter] += windows[letter].run(ready())

    first: dict[str, float] = {}
    last: dict[str, float] = {}
    sample: list[Record] = []
    for a, b, record in frames(DATASET / "PCAPs" / DAYS[day], frozenset(names)):
        for end in {a, b} & names.keys():
            x = names[end]
            first.setdefault(x, record[0])
            last[x] = record[0]
            kept[x].append(record)
            if (day, x) == SAMPLE[:2] and record[0] < first[x] + SAMPLE[2]:
                sample.append(record)
            if len(kept[x]) >= 4096:
                drain(x)
    folder = store() / "windows"
    out = []
    for x in letters:
        closing.add(x)
        drain(x)
        pairs[x] += windows[x].finish_pairs()
        with gzip.open(folder / f"{day}-{x}.jsonl.gz", "wt", encoding="utf-8") as stream:
            stream.writelines(line(v) + "\n" for _, v in pairs[x])
        span = last[x] - first[x] if x in first else 0.0
        out.append({
            "day": day, "device": x, "packets": windows[x].count, "windows": len(pairs[x]),
            "observedSeconds": round(span, 1), "disorder": dict(stats[x]), "schema": SCHEMA_SHA256,
        })  # fmt: skip
    if sample:
        rows = ordered(sample, Counter())
        out[0]["samplePackets"] = pcap(store() / "sample.pcap", rows)
    seconds = round(time.perf_counter() - begun, 1)
    return [row | {"passSeconds": seconds} for row in out]


def prepare() -> list[dict[str, Any]]:
    (store() / "windows").mkdir(parents=True, exist_ok=True)
    letters = list(DEVICES)
    each = WORKERS // len(DAYS)
    jobs = [(day, tuple(letters[i::each])) for day in DAYS for i in range(each)]
    with ProcessPoolExecutor(WORKERS) as pool:
        rows = [r for part in pool.map(_prepare, jobs) for r in part]
    rows.sort(key=lambda r: (r["day"], r["device"]))
    (store() / "prepare.json").write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
    return rows


def load(day: str, letter: str) -> list[dict[str, Any]]:
    path = store() / "windows" / f"{day}-{letter}.jsonl.gz"
    with gzip.open(path, "rt", encoding="utf-8") as lines:
        return [json.loads(text) for text in lines]


def catalog() -> list[dict[str, Any]]:
    """Local development recordings by family. Only names and sizes; no recording is opened."""
    research = store().parent
    old = research.parent / "professional-soc-live"
    families = (
        ("CICIDS2017 Wednesday, Friday", DATASET / "PCAPs", "packets",
         "office devices, two whole working days", "publisher schedule and flow labels",
         "ordinary behaviour per device; this task"),
        ("CSE-CIC-IDS2018 quiet and attack blocks", old / "abc-botnet-ddos-20261207", "packets",
         "few servers, hours", "schedule only", "seen in AI-01/02; one network"),
        ("IoT-23, development scenarios", research / "ai-01b" / "raw", "packets",
         "single IoT devices", "publisher flow labels", "seen in AI-01B/02A"),
        ("AIT netflow v2, two environments", research / "ait-netflow-v2" / "raw", "flow summaries",
         "simulated company, days", "publisher labels",
         "no: flow table does not give the packet features"),
        ("Own Wi-Fi, 30 minutes, 8 December", old / "wifi-benign-30min-20261208",
         "detector summary", "one session", "none",
         "no: only counters were kept, no v2 window can be computed"),
    )  # fmt: skip
    out = []
    for name, folder, kind, span, labels, use in families:
        files = [p for p in folder.rglob("*") if p.is_file()] if folder.is_dir() else []
        out.append({
            "family": name, "kind": kind, "span": span, "labels": labels, "use": use,
            "present": bool(files), "files": len(files),
            "gigabytes": round(sum(p.stat().st_size for p in files) / 1e9, 2),
        })  # fmt: skip
    return out


if __name__ == "__main__":
    if sys.argv[1:] == ["catalog"]:
        print(json.dumps({"families": catalog(), "notOpened": RESERVED}, indent=1))
    elif sys.argv[1:] == ["prepare"]:
        begun = time.perf_counter()
        for r in prepare():
            print(r["day"], r["device"], r["packets"], r["windows"], r["observedSeconds"],
                  r["passSeconds"])  # fmt: skip
        print("seconds", round(time.perf_counter() - begun, 1))
    else:
        raise SystemExit(__doc__)
