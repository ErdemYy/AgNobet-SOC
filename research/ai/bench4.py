"""MASTER-07. What the shadow costs V1: paired repeats, unpaced and at a set packet rate. Offline.

    python -m research.ai.bench4 <recording> [<result.json>]

The same records, alternating shadow off / on, so slow drift of the computer hits both sides. Only
the shipped rule runs in the shadow; the product has no approved model and this measures none.
Unpaced replay is a load test. The paced part feeds a set rate and measures how long V1's thread is
busy per packet. Neither is the capacity of a live capture, and driver loss is not measured here.
"""

import cProfile
import json
import pstats
import statistics
import sys
import threading
import time
from importlib import import_module
from pathlib import Path
from typing import Any

from research.ai import bench3, sensor

PACKETS, PAIRS = 30_000, 5
RATE, SECONDS = 2_000, 8  # packets per second, length of one paced run


class Depth(threading.Thread):
    """Queue depth every 10 ms, read from outside."""

    def __init__(self, analysis: Any) -> None:
        super().__init__(daemon=True)
        self.analysis, self.seen, self.done = analysis, [0], threading.Event()

    def run(self) -> None:
        while not self.done.wait(0.01):
            self.seen.append(len(self.analysis.queue))


def percent(values: list[float]) -> dict[str, float]:
    return bench3.spread(values) if len(values) > 1 else {}


def with_shadow(host: str, work: Any) -> tuple[Any, dict[str, Any]]:
    analysis = bench3.shadow(host, {})
    analysis.start()
    while analysis.state == "starting":
        time.sleep(0.01)
    depth = Depth(analysis)
    depth.start()
    result = work(analysis)
    begun = time.perf_counter()
    analysis.finish()
    analysis.join(30)
    closing = time.perf_counter() - begun
    depth.done.set()
    depth.join()
    return result, {
        "state": analysis.state, "offered": analysis.offered, "accepted": analysis.taken,
        "notJudged": {k: n for k, n in analysis.skipped.items() if n},
        "queueHigh": analysis.high, "queueDepth": percent([float(n) for n in depth.seen]),
        "closeSeconds": round(closing, 3), "windows": len(analysis.kept),
        "workerPeakCommitMiB": analysis.peak,
        "evaluationMs": percent([r["evaluationMs"] for r in analysis.kept]),
    }  # fmt: skip


def paced(host: str, records: list[Any], analysis: Any) -> dict[str, Any]:
    """``RATE`` packets a second in groups of 20; how long the capture thread is busy with each."""
    live: Any = import_module("live_ids")
    decode = sensor.capture_module().endpoints
    pipe = live.LiveIdsPipeline(source="offline_replay", mask=live.hmac_mask(b"bench"),
                                evidence={}, local=[host])  # fmt: skip
    busy, late, group = [], 0, 20
    begun, cpu = time.perf_counter(), time.thread_time()
    for i in range(0, min(len(records), RATE * SECONDS), group):
        due = begun + i / RATE
        if (wait := due - time.perf_counter()) > 0:
            time.sleep(wait)
        elif wait < -0.05:
            late += 1
        for record in records[i : i + group]:
            t = time.perf_counter()
            row = decode(record[2], record[1])
            pipe.observe(record)
            if analysis is not None:
                analysis.offer(record[0], record[0], record[2], row)
            busy.append((time.perf_counter() - t) * 1000)
    wall, spent = time.perf_counter() - begun, time.thread_time() - cpu
    return {"packets": len(busy), "packetMs": percent(busy), "groupsOver50msLate": late,
            "captureThreadCpuShare": round(spent / wall, 4),
            "signals": len(pipe.finish())}  # fmt: skip


def hot(host: str, records: list[Any]) -> list[dict[str, Any]]:
    """Where the capture thread spends its time with the shadow on. The profiler itself slows it."""
    profile = cProfile.Profile()

    def work(analysis: Any) -> None:
        profile.enable()
        bench3.replay(host, records[:10_000], analysis)
        profile.disable()

    with_shadow(host, work)
    stats: Any = pstats.Stats(profile)
    whole = stats.total_tt
    rows = sorted(stats.stats.items(), key=lambda kv: -kv[1][2])[:12]
    return [
        {"function": f"{Path(f).name}:{name}", "calls": n, "ownShare": round(own / whole, 3)}
        for (f, _, name), (_, n, own, _, _) in rows
    ]


def measure(name: str) -> dict[str, Any]:
    host, records = bench3.comparable(name)
    records = records[:PACKETS]
    bench3.replay(host, records[:5000], None)
    off, on, shadows = [], [], []
    for i in range(PAIRS):
        for kind in ("off", "on") if i % 2 == 0 else ("on", "off"):
            if kind == "off":
                off.append(bench3.replay(host, records, None))
            else:
                row, seen = with_shadow(host, lambda a: bench3.replay(host, records, a))
                on.append(row)
                shadows.append(seen)
    shares = sorted(b["wall"] / a["wall"] - 1 for a, b in zip(off, on, strict=True))
    slow_off = paced(host, records, None)
    slow_on, slow_shadow = with_shadow(host, lambda a: paced(host, records, a))
    return {
        "recording": name, "packets": len(records), "pairs": PAIRS,
        "unpaced": {
            "v1PacketsPerSecond": {
                k: [round(len(records) / r["wall"]) for r in v]
                for k, v in (("off", off), ("on", on))
            },
            "addedWallShare": {
                "min": round(shares[0], 3), "median": round(statistics.median(shares), 3),
                "max": round(shares[-1], 3),
            },
            "addedCpuMicrosecondsPerPacket": round(statistics.median(
                (b["cpu"] - a["cpu"]) / len(records) * 1e6
                for a, b in zip(off, on, strict=True)), 2),
            "batchMs": {"batch": bench3.BATCH, "off": off[-1]["batchMs"], "on": on[-1]["batchMs"]},
            "v1SameResult": len({r["digest"] for r in off + on}) == 1,
            "v1SawEveryPacket": all(r["v1Packets"] == len(records) for r in off + on),
            "shadow": shadows,
        },
        "paced": {"packetsPerSecond": RATE, "seconds": SECONDS, "off": slow_off, "on": slow_on,
                  "shadow": slow_shadow},
        "profile": hot(host, records),
        "driverLoss": None,
    }  # fmt: skip


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[1] not in bench3.SPEED:
        raise SystemExit(__doc__)
    row = measure(sys.argv[1])
    text = json.dumps(row, indent=1)
    if len(sys.argv) == 3:
        Path(sys.argv[2]).write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)
