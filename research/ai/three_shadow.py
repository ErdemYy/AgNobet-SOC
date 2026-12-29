"""MASTER-13. The new models in the live side path, by offline replay only.

    python -m research.ai.three_shadow stream    the sample recordings: does the side process give
                                                 the scores of the trial on a recording?
    python -m research.ai.three_shadow parity    34 fixed inputs, eight rules with the side path
                                                 off and on (all four models in it)
    python -m research.ai.three_shadow cost      time, CPU, memory, queue loss, late start and stop

The product pins no model and cannot do this. The pins are made here, in memory, for a process that
this file starts. Nothing is captured and nothing is sent.
"""

import json
import sys
import time
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from itertools import islice
from pathlib import Path
from typing import Any

from research.ai import bench2, bench3, sensor, three
from research.ai import deviation as first
from research.ai import deviation_check as check
from research.ai import deviation_matrix as matrix

cc: Any = vars(matrix)["cc"]
rp: Any = vars(matrix)["rp"]
catalog: Any = import_module("ai_trial_catalog")
models: Any = import_module("ai_trial_models")
WORKERS, COST_PACKETS = 6, 60_000
HEAVY = ("hide_and_seek", "muhstik", "pressure_then_quiet", "spoofed_udp", "connection_spray")


def pins() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for item in catalog.MODELS.values():
        table = models.read(catalog.opened("models", item), schema_sha256=_schema())
        out |= check.pin(catalog.folder() / "models" / f"{item['id']}.json", table)
    return out


def _schema() -> str:
    from research.ai.features2 import SCHEMA_SHA256

    return SCHEMA_SHA256


def side(host: str) -> Any:
    tap = bench3.shadow(host, pins(), Path(catalog.folder()) / "models")
    tap.start()
    while tap.state == "starting":  # its start is not the replay's cost
        time.sleep(0.01)
    return tap


def follow(name: str, host: str, rows: Any, on: bool, **more: Any) -> dict[str, Any]:
    tap = side(host) if on else None
    out: dict[str, Any] = check.through_capture(matrix.cut(rows), host, tap, **more)
    out |= {"input": name, "on": on}
    if tap is not None:
        begun = time.perf_counter()
        tap.join(60)
        found = [r for w in tap.kept for r in w["results"] if r["kind"] == "model"]
        out["shadow"] = {
            "state": tap.state, "reason": tap.reason, "windows": len(tap.kept),
            "scores": sum(r["score"] is not None for r in found),
            "errors": sum(r["state"] == "error" for r in found), "offered": tap.offered,
            "queueLoss": sum(tap.skipped.values()), "queueHigh": tap.high,
            "evaluationMs": [w["evaluationMs"] for w in tap.kept],
            "peakCommitMiB": tap.peak, "closeSeconds": round(time.perf_counter() - begun, 3),
        }  # fmt: skip
    return out


# ------------------------------------------------------------------------------ recording = stream
def streamed(name: str) -> list[dict[str, Any]]:
    """Every score of the side process against the trial's, for one sample recording."""
    worker: Any = import_module("ai_trial_worker")
    item = catalog.RECORDINGS[name]
    raw = catalog.opened("recordings", item)
    tap = side(item["host"])
    decode = sensor.capture_module().endpoints
    for stamp, wire, frame in worker.records(raw):
        tap.offer(stamp, stamp, frame, decode(frame, wire))
        while len(tap.queue) > 10_000 and tap.state != "failed":
            time.sleep(0.002)
    tap.finish()
    tap.join(60)
    out = []
    for model in catalog.MODELS:
        told = worker.result(model, name)
        path = check.pin(catalog.folder() / "models" / f"{model}.json",
                         models.read(catalog.opened("models", catalog.MODELS[model]),
                                     schema_sha256=_schema()))  # fmt: skip
        who = next(iter(path.values()))["id"]
        zero = tap.kept[0]["start"]
        live = {w["start"] - zero: r["score"] for w in tap.kept for r in w["results"]
                if r["id"] == who and r["score"] is not None}  # fmt: skip
        trial = {p["at"]: p["score"] for p in told["series"] if p["score"] is not None}
        shared = live.keys() & trial.keys()
        out.append({
            "recording": name, "model": model, "state": tap.state,
            "scoredByTrial": len(trial), "scoredBySidePath": len(live),
            "sameWindows": live.keys() == trial.keys(),
            "largestDifference": max((abs(live[t] - trial[t]) for t in shared), default=None),
            "queueLoss": sum(tap.skipped.values()),
        })  # fmt: skip
    return out


def stream() -> dict[str, Any]:
    with ProcessPoolExecutor(3, max_tasks_per_child=1) as pool:
        rows = [r for part in pool.map(streamed, catalog.RECORDINGS) for r in part]
    # The trial rounds a score to six places before it is shown.
    good = all(r["sameWindows"] and r["queueLoss"] == 0 and r["scoredByTrial"]
               and r["largestDifference"] <= 1e-6 for r in rows)  # fmt: skip
    return {"schema": "agnobet-three-stream-v1", "verdict": "PASS" if good else "FAIL",
            "rows": rows}  # fmt: skip


# ----------------------------------------------------------------------- the rules, off against on
def job(what: tuple[str, bool]) -> list[dict[str, Any]]:
    name, on = what
    if name == "book_only":  # it has no packet, so no model is asked
        return matrix.job((name, on, 0))
    if name == "constructed":
        kept = [(n, list(rows)) for n, _, rows in rp.constructed()]
        return [follow(n, matrix.busiest(rows), rows, on) for n, rows in kept]
    host, rows = cc.records(name, [])
    return [follow(name, host, rows, on)]


def parity() -> dict[str, Any]:
    names = sorted(matrix.NAMES, key=lambda n: HEAVY.index(n) if n in HEAVY else 9)
    begun = time.perf_counter()
    found: dict[str, dict[bool, dict[str, Any]]] = {}
    with ProcessPoolExecutor(WORKERS, max_tasks_per_child=1) as pool:
        for rows in pool.map(job, [(n, on) for n in names for on in (False, True)], chunksize=1):
            for row in rows:
                found.setdefault(row["input"], {})[row["on"]] = row
    inputs = []
    for name, sides in found.items():
        off, on, side_ = sides[False], sides[True], sides[True].get("shadow", {})
        inputs.append({
            "input": name, "packets": off["packets"], "signals": off["signals"],
            "alerts": off["alerts"], "sha256": off["sha256"],
            "identical": off["sha256"] == on["sha256"],
            "captureErrors": off["captureErrors"] + on["captureErrors"],
            **{k: side_.get(k) for k in ("state", "windows", "scores", "errors", "queueLoss")},
        })  # fmt: skip
    known = json.loads((first.EVIDENCE / "v1-parity-on-off.json").read_text("utf-8"))["inputs"]
    before = {i["input"]: i["sha256"] for i in known}
    same = all(i["identical"] and i["sha256"] == before.get(i["input"]) for i in inputs)
    return {
        "schema": "agnobet-three-parity-v1", "models": list(catalog.MODELS),
        "note": "Equal decisions of the eight rules, not detection success. The queue loss is the "
                "side path's own: the replay does not wait for it, and the rules lose nothing.",
        "inputCount": len(inputs), "sameAsMaster07": same,
        "verdict": "PASS" if len(inputs) == 34 and same else "FAIL",
        "wallSeconds": round(time.perf_counter() - begun, 1), "inputs": inputs,
    }  # fmt: skip


# --------------------------------------------------------------------------------------- the cost
def cost() -> dict[str, Any]:
    item = catalog.RECORDINGS["mixed-hide-and-seek"]
    worker: Any = import_module("ai_trial_worker")
    office = list(worker.records(catalog.opened("recordings", item)))
    host, flood = cc.records("spoofed_udp", [])
    out = []
    inputs = {"mixed-hide-and-seek": (item["host"], office[:COST_PACKETS]),
              "spoofed_udp": (host, list(islice(flood, COST_PACKETS)))}  # fmt: skip
    for name, (where, rows) in inputs.items():
        follow(name, where, rows[:5000], False)  # warm-up, not counted
        sides: dict[bool, list[dict[str, Any]]] = {False: [], True: []}
        for i in range(3):
            for on in (False, True) if i % 2 == 0 else (True, False):
                sides[on].append(follow(name, where, rows, on, every=1.0))
        off, on_ = sides[False], sides[True]
        beside = [r["shadow"] for r in on_]
        middle = {k: sorted(r["spent"]["cpu"] for r in v)[1] for k, v in sides.items()}
        out.append({
            "input": name, "packets": len(rows), "pairs": 3,
            "sameDecisions": len({r["sha256"] for r in off + on_}) == 1,
            "captureThreadCpuMicrosecondsPerPacket": {
                "off": round(middle[False] / len(rows) * 1e6, 2),
                "on": round(middle[True] / len(rows) * 1e6, 2)},
            "batchOf256Ms": {"off": matrix.spread([x for r in off for x in r["batchMs"]]),
                             "on": matrix.spread([x for r in on_ for x in r["batchMs"]])},
            "serverMemoryMiB": bench2.rss() // 2**20,
            "sideProcessPeakCommitMiB": [s["peakCommitMiB"] for s in beside],
            "windows": [s["windows"] for s in beside], "scores": [s["scores"] for s in beside],
            "sidePathQueueLoss": [s["queueLoss"] for s in beside],
            "offered": [s["offered"] for s in beside],
            "fourModelsOneWindowMs": matrix.spread([x for s in beside for x in s["evaluationMs"]]),
            "closeSeconds": [s["closeSeconds"] for s in beside],
        })  # fmt: skip
    return {
        "schema": "agnobet-three-cost-v1",
        "note": "Unpaced offline replay on this computer, far faster than a real network. Not the "
                "capacity of a live capture.",
        "physicalNetwork": None, "driverLoss": None, "inputs": out,
    }  # fmt: skip


def main(arguments: Sequence[str]) -> None:
    actions = {"stream": stream, "parity": parity, "cost": cost}
    if len(arguments) != 1 or arguments[0] not in actions:
        raise SystemExit(__doc__)
    result = actions[arguments[0]]()
    path = three.EVIDENCE / f"three-{arguments[0]}.json"
    path.write_text(first.text(result), encoding="utf-8", newline="\n")
    print(result.get("verdict", "measured"), path.name)


if __name__ == "__main__":
    main(sys.argv[1:])
