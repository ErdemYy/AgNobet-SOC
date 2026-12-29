"""AI-02A. Old and new extractor on the same records and the same computer. Offline only.

    python -m research.ai.bench2 speed | long

Records are read into memory first, so disk and file parsing are outside the numbers. These are
offline speeds of one process. They say nothing about how many packets a live capture can take.
"""

import ctypes
import json
import statistics
import sys
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor
from ipaddress import ip_address
from itertools import dropwhile, islice
from typing import Any

from research.ai import dataset2018, iot23, sensor
from research.ai.compare2 import write
from research.ai.fast import FastWindows
from research.ai.features import FeatureWindows, Record
from research.ai.resources import _Process, peak_rss

PACKETS, REPEATS, BATCH = 200_000, 3, 256
# Floods start inside the attack; the others at the start of the recording.
CASES = {"loic_udp": 60, "hoic": 900, "quiet_1": 0, "hide_and_seek": 0, "muhstik": 0, "mirai": 0,
         "echo_dot": 0, "many_flows": 0}  # fmt: skip


def rss() -> int:
    """Memory of this process now."""
    row = _Process()
    row.cb = ctypes.sizeof(row)
    call: Any = ctypes.WinDLL("psapi").GetProcessMemoryInfo
    call.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
    kernel: Any = ctypes.WinDLL("kernel32").GetCurrentProcess
    kernel.restype = ctypes.c_void_p
    call(kernel(), ctypes.byref(row), row.cb)
    return int(row.rss)


def many_flows() -> Iterator[Record]:
    """Made-up headers in memory: more flows than the table holds, one packet each."""
    from research.ai.tests.test_ai_fast import SYN, frame

    base = bytearray(frame("192.168.50.2", "93.184.216.1", 1, 80, flags=SYN))
    for i in range(PACKETS):
        base[30:36] = (0x5DB80000 + i % 250 * 256 + 1).to_bytes(4, "big") + b"\0\x50"
        base[34:36] = (1024 + i // 250).to_bytes(2, "big")
        yield 1000 + i * 9 / PACKETS, 54, bytes(base)


def source(name: str) -> tuple[str, Iterator[Record]]:
    if name == "many_flows":
        return "192.168.50.2", many_flows()
    if name in dataset2018_names():
        block = next(b for b in dataset2018.BLOCKS if b.name == name)
        begin = dataset2018._utc(block.attack[0] if CASES[name] and block.attack else block.begin)
        begin += CASES[name]
        return block.host, dropwhile(lambda r: r[0] < begin, dataset2018._chain(block))
    entry = iot23.load_manifest()["scenarios"][name]

    def rows() -> Iterator[Record]:
        path = iot23.store() / "raw" / name / entry["files"]["recording"]["name"]
        with iot23.recording(path) as stream:
            yield from sensor.records(stream)

    return entry["device"], rows()


def dataset2018_names() -> set[str]:
    return {b.name for b in dataset2018.BLOCKS}


def engine(kind: str, host: str) -> tuple[Any, Callable[[list[Record]], list[Any]]]:
    decode = sensor.capture_module().endpoints
    if kind == "new":
        fast = FastWindows([ip_address(host)], decode)
        return fast, lambda batch: list(fast.run(batch))
    old = FeatureWindows([ip_address(host)], decode)
    return old, lambda batch: [v for r in batch for v in old.feed(r)]


def end(kind: str, machine: Any) -> list[Any]:
    return list(machine.finish_pairs() if kind == "new" else machine.finish())


def measure(job: tuple[str, str]) -> dict[str, Any]:
    kind, name = job
    host, rows = source(name)
    records = list(islice(rows, PACKETS))
    before, runs, digests = rss(), [], set()
    for _ in range(REPEATS):
        machine, feed = engine(kind, host)
        cpu, begun = time.process_time(), time.perf_counter()
        out = feed(records) + end(kind, machine)
        wall, spent = time.perf_counter() - begun, time.process_time() - cpu
        runs.append((wall, spent))
        digests.add(hash(repr([p[0] for p in out] if kind == "new" else out)))
    peak = peak_rss()
    machine, feed = engine(kind, host)
    each, closing = [], []
    for i in range(0, len(records), BATCH):
        part = records[i : i + BATCH]
        begun = time.perf_counter()
        closed = feed(part)
        took = time.perf_counter() - begun
        each.append(took / len(part) * 1e6)
        if closed:
            closing.append(took * 1e3)
    cut = statistics.quantiles(each, n=100, method="inclusive")
    wall, spent = (statistics.median(r[i] for r in runs) for i in (0, 1))
    return {
        "engine": kind, "recording": name, "packets": len(records), "windows": len(out),
        "packetsPerSecond": round(len(records) / wall),
        "slowestRunPacketsPerSecond": round(len(records) / max(r[0] for r in runs)),
        "windowsPerSecond": round(len(out) / wall, 1), "cpuShareOfOneCore": round(spent / wall, 3),
        "cpuMicrosecondsPerPacket": round(spent / len(records) * 1e6, 2),
        "microsecondsPerPacketInBatches": {
            "batch": BATCH, "p50": round(cut[49], 2), "p95": round(cut[94], 2),
            "p99": round(cut[98], 2), "max": round(max(each), 2),
        },
        "slowestBatchThatClosedAWindowMs": round(max(closing), 2) if closing else None,
        "addedPeakMiB": round((peak - before) / 2**20, 1), "sameResultEveryRun": len(digests) == 1,
        "resultDigest": digests.pop(),
    }  # fmt: skip


def long_run(kind: str) -> dict[str, Any]:
    """The longest recording from start to end: does memory keep growing?"""
    host, rows = source("hide_and_seek")
    machine, feed = engine(kind, host)
    begin, points, count, windows, spent = rss(), [], 0, 0, 0.0
    while batch := list(islice(rows, 50_000)):
        begun = time.perf_counter()
        windows += len(feed(batch))
        spent += time.perf_counter() - begun
        count += len(batch)
        point: dict[str, Any] = {"packets": count, "addedMiB": round((rss() - begin) / 2**20, 1),
                                 "stateItems": machine.state}  # fmt: skip
        if kind == "new":
            memory = machine.memory[0]
            point |= {
                "flows": machine.slots, "peersOnce": len(memory.once),
                "peersReturning": len(memory.regular), "targets10m": len(memory.targets),
            }  # fmt: skip
        points.append(point)
    added = [p["addedMiB"] for p in points]
    return {
        "engine": kind, "recording": "hide_and_seek", "packets": count, "windows": windows,
        "packetsPerSecond": round(count / spent), "meanAddedMiB": round(statistics.mean(added), 1),
        "peakAddedMiB": max(added), "peakProcessMiB": round(peak_rss() / 2**20), "points": points,
    }  # fmt: skip


def run(what: str) -> None:
    if what == "long":
        with ProcessPoolExecutor(2) as pool:
            write("benchmark-long.json", {"runs": list(pool.map(long_run, ("old", "new")))})
        return
    jobs = [(kind, name) for name in CASES for kind in ("old", "new")]
    # Two at a time: the pair of one recording mostly runs side by side, under equal conditions.
    with ProcessPoolExecutor(2, max_tasks_per_child=1) as pool:
        rows = list(pool.map(measure, jobs))
    for row in rows:
        print(json.dumps({k: v for k, v in row.items() if k != "resultDigest"}))
    write("benchmark.json", {"note": "offline, one process, records in memory; not live capacity",
                             "repeats": REPEATS, "runs": rows})  # fmt: skip


if __name__ == "__main__":
    if sys.argv[1:] not in (["speed"], ["long"]):
        raise SystemExit(__doc__)
    run(sys.argv[1])
