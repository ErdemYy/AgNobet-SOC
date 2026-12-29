"""MASTER-07. V1 with and without the model and the inventory: same decisions, and at what cost.

    python -m research.ai.deviation_matrix parity    34 fixed inputs, three times each way
    python -m research.ai.deviation_matrix cost      a few inputs alone, alternating, three pairs

"On" is the shadow queue, its process with two trained tables, and the device inventory over an
invented cache, stepping twenty times as often as in the product (parity) or as often (cost).
Unpaced replay is a load test; it is not the speed of a live capture and shows no driver loss.
"""

import json
import statistics
import sys
import time
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import islice
from typing import Any

from research.ai import bench2, bench3, sensor
from research.ai import deviation as dv
from research.ai import deviation_check as check
from research.ai import deviation_data as data
from research.ai.features import SNAPLEN, Record
from research.detection import capacity_compare as cc
from research.detection import release_parity as rp

REPEATS, WORKERS = 3, 8
NAMES = ("constructed", "book_only", *cc.MADE_UP, *cc.RECORDINGS)
COST = ("ordinary_day", "mirai", "spoofed_udp")
COST_PACKETS = 60_000


def pins() -> dict[str, Any]:
    """The two tables of one device, as the offline check pins them. Only here."""
    _, _, files, _ = check.recorded()
    out: dict[str, Any] = {}
    for path in files.values():
        out |= check.pin(path, dv.read(path.read_bytes()))
    return out


def busiest(rows: list[Record]) -> str:
    """The address most packets have at one end: the monitored computer of a constructed input."""
    decode = sensor.capture_module().endpoints
    seen: Counter[str] = Counter()
    for record in rows:
        row = decode(record[2], record[1])
        if row is not None:
            seen.update((str(row[0]), str(row[1])))
    return seen.most_common(1)[0][0] if seen else "10.9.0.20"


def cut(rows: Any) -> Iterator[Record]:
    return ((stamp, wire, frame[:SNAPLEN]) for stamp, wire, frame in rows)


def follow(name: str, host: str, rows: Any, on: bool, **more: Any) -> dict[str, Any]:
    tap = bench3.shadow(host, pins(), data.store() / "models") if on else None
    if tap is not None:
        tap.start()
        while tap.state == "starting":  # its start is not the replay's cost
            time.sleep(0.01)
    out = check.through_capture(cut(rows), host, tap, inventory=on, **more)
    out |= {"input": name, "on": on}
    if tap is not None:
        begun = time.perf_counter()
        tap.join(60)
        scores = [r["score"] for w in tap.kept for r in w["results"] if r["kind"] == "model"]
        out["shadow"] = {
            "state": tap.state, "reason": tap.reason, "windows": len(tap.kept),
            "scores": sum(s is not None for s in scores), "offered": tap.offered,
            "queueLoss": sum(tap.skipped.values()), "queueHigh": tap.high,
            "evaluationMs": [w["evaluationMs"] for w in tap.kept],
            "peakCommitMiB": tap.peak, "closeSeconds": round(time.perf_counter() - begun, 3),
        }  # fmt: skip
    return out


def job(what: tuple[str, bool, int]) -> list[dict[str, Any]]:
    name, on, _ = what
    if name == "book_only":  # it has no packet: neither the model nor the inventory is asked
        row = rp.one("new", name)[0]
        text = json.dumps(row, sort_keys=True)
        return [{"input": name, "on": on, "packets": 0, "signals": len(row["signals"]),
                 "alerts": len(row["alerts"]), "sha256": sha256(text.encode()).hexdigest(),
                 "captureErrors": 0, "inventorySteps": 0}]  # fmt: skip
    if name == "constructed":
        kept = [(n, list(rows)) for n, _, rows in rp.constructed()]
        return [follow(n, busiest(rows), rows, on) for n, rows in kept]
    host, stream = cc.records(name, [])
    return [follow(name, host, stream, on)]


def parity() -> dict[str, Any]:
    order = ("hide_and_seek", "muhstik", "pressure_then_quiet", "spoofed_udp", "connection_spray")
    names = sorted(NAMES, key=lambda n: order.index(n) if n in order else 9)
    jobs = [(n, on, i) for n in names for i in range(REPEATS) for on in (False, True)]
    begun = time.perf_counter()
    found: dict[str, dict[bool, list[dict[str, Any]]]] = {}
    with ProcessPoolExecutor(WORKERS, max_tasks_per_child=1) as pool:
        for rows in pool.map(job, jobs):
            for row in rows:
                found.setdefault(row["input"], {}).setdefault(row["on"], []).append(row)
            print(rows[0]["input"], rows[0]["on"], flush=True)
    inputs = []
    for name, sides in found.items():
        off, on = sides[False], sides[True]
        shadows = [r["shadow"] for r in on if "shadow" in r]
        inputs.append({
            "input": name, "packets": off[0]["packets"], "signals": off[0]["signals"],
            "alerts": off[0]["alerts"], "runs": [len(off), len(on)],
            "sha256": off[0]["sha256"],
            "identical": len({r["sha256"] for r in off + on}) == 1,
            "captureErrors": sum(r["captureErrors"] for r in off + on),
            "shadowStates": sorted({s["state"] for s in shadows}),
            "windows": [s["windows"] for s in shadows], "scores": [s["scores"] for s in shadows],
            "queueLoss": [s["queueLoss"] for s in shadows],
            "inventorySteps": [r["inventorySteps"] for r in on],
        })  # fmt: skip
    return {
        "schema": "agnobet-deviation-parity-v1",
        "note": "No independent labels. Equal decisions, not detection success.",
        "repeats": REPEATS, "inputCount": len(inputs),
        "verdict": "PASS" if len(inputs) == 34 and all(r["identical"] for r in inputs) else "FAIL",
        "wallSeconds": round(time.perf_counter() - begun, 1), "inputs": inputs,
    }  # fmt: skip


def spread(values: list[float]) -> dict[str, float] | None:
    return bench3.spread(values) if len(values) > 1 else None


def cancelled(host: str, rows: list[Record]) -> dict[str, Any]:
    """How long the end of a right takes while the process still has work."""
    decode = sensor.capture_module().endpoints
    tap = bench3.shadow(host, pins(), data.store() / "models")
    tap.start()
    while tap.state == "starting":
        time.sleep(0.01)
    for r in rows[:15_000]:
        tap.offer(r[0], r[0], r[2], decode(r[2], r[1]))
    waiting, process = len(tap.queue), tap.process
    begun = time.perf_counter()
    tap.cancel()
    tap.join(10)
    seconds = time.perf_counter() - begun
    return {"queuedAtCancel": waiting, "seconds": round(seconds, 3), "state": tap.state,
            "processGone": process.poll() is not None, "left": len(tap.queue)}  # fmt: skip


def cost() -> dict[str, Any]:
    out = []
    for name in COST:
        if name == "ordinary_day":
            rows, host, _, _ = check.recorded()
        else:
            host, stream = cc.records(name, [])
            rows = list(islice(stream, COST_PACKETS))
        rows = list(cut(rows[:COST_PACKETS]))
        follow(name, host, rows[:5000], False)  # warm-up, not counted
        sides: dict[bool, list[dict[str, Any]]] = {False: [], True: []}
        memory: dict[bool, list[int]] = {False: [], True: []}
        for i in range(REPEATS):
            for on in (False, True) if i % 2 == 0 else (True, False):
                sides[on].append(follow(name, host, rows, on, every=1.0))
                memory[on].append(bench2.rss() // 2**20)
        off, on_ = sides[False], sides[True]
        cpu = {k: statistics.median(r["spent"]["cpu"] for r in v) for k, v in sides.items()}
        shadow = [r["shadow"] for r in on_]
        out.append({
            "input": name, "packets": len(rows), "pairs": REPEATS,
            "sameDecisions": len({r["sha256"] for r in off + on_}) == 1,
            "packetsPerSecond": {
                "off": [round(len(rows) / r["spent"]["wall"]) for r in off],
                "on": [round(len(rows) / r["spent"]["wall"]) for r in on_]},
            "captureThreadCpuMicrosecondsPerPacket": {
                "off": round(cpu[False] / len(rows) * 1e6, 2),
                "on": round(cpu[True] / len(rows) * 1e6, 2)},
            "batchOf256Ms": {"off": spread([x for r in off for x in r["batchMs"]]),
                             "on": spread([x for r in on_ for x in r["batchMs"]])},
            "serverMemoryMiB": {"off": max(memory[False]), "on": max(memory[True])},
            "shadowProcessPeakCommitMiB": [s["peakCommitMiB"] for s in shadow],
            "windows": [s["windows"] for s in shadow], "scores": [s["scores"] for s in shadow],
            "queueLoss": [s["queueLoss"] for s in shadow],
            "queueHigh": [s["queueHigh"] for s in shadow],
            "evaluationMs": spread([x for s in shadow for x in s["evaluationMs"]]),
            "closeSeconds": [s["closeSeconds"] for s in shadow],
            "inventoryStepMs": spread([x for r in on_ for x in r["inventoryStepMs"]]),
            "cancel": cancelled(host, rows),
        })  # fmt: skip
        print(name, flush=True)
    return {
        "schema": "agnobet-deviation-cost-v1",
        "note": "Unpaced offline replay on this computer. Not the capacity of a live capture.",
        "physicalNetwork": None, "driverLoss": None, "inputs": out,
    }  # fmt: skip


if __name__ == "__main__":
    if sys.argv[1:] not in (["parity"], ["cost"]):
        raise SystemExit(__doc__)
    result = parity() if sys.argv[1] == "parity" else cost()
    name = {"parity": "v1-parity-on-off.json", "cost": "cost.json"}[sys.argv[1]]
    (dv.EVIDENCE / name).write_text(dv.text(result), encoding="utf-8", newline="\n")
    print(result.get("verdict", "measured"))
