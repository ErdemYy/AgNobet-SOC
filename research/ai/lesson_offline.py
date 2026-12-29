"""MASTER-15. The lesson demonstration's own path on stored recordings, never on a network.

    python -m research.ai.lesson_offline equal     every sample recording, each model alone and the
                                                   three together: the scores of the recorded trial?
    python -m research.ai.lesson_offline parity    34 fixed inputs: do the eight rules decide the
                                                   same without it, and with three models in it?
    python -m research.ai.lesson_offline cost      time, CPU, memory, delay and loss with it off,
                                                   with one model and with three, on the same input
    python -m research.ai.lesson_offline clock     do the clock's own marks, which end a window when
                                                   no packet comes, change a value or a score?

The permission is made here, in memory, for a process that this file starts, so that the numbers
can be repeated after the product's own has ended (``ai_lesson_models.PERMITTED``). Nothing is
captured, nothing is sent, and no number here speaks of a physical network.
"""

import json
import sys
import time
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from ipaddress import ip_address
from itertools import islice
from pathlib import Path
from typing import Any

from research.ai import bench2, sensor, three_shadow
from research.ai import deviation as first
from research.ai import deviation_check as check
from research.ai import deviation_matrix as matrix

sys.path.append(str(Path(__file__).resolve().parents[2] / "deploy" / "professor-demo"))
catalog: Any = three_shadow.catalog
lesson: Any = import_module("ai_lesson")
facts: Any = import_module("ai_lesson_models")
trial: Any = import_module("ai_trial_worker")
shadow: Any = import_module("ai_shadow")
NAMES = tuple(facts.FACTS)
EVIDENCE = first.EVIDENCE.parent / "master-15b"  # "master-15" holds the run of rc.13
LEVELS: dict[str, tuple[str, ...]] = {"off": (), "one": NAMES[:1], "three": NAMES}
WORKERS, REPEATS, KEPT_BACK = 6, 3, 10_000
PACE, PACED_SECONDS = 60, 1500  # packet seconds in one real second, for the delay


def command(names: Sequence[str]) -> list[str]:
    """The product's worker with a permission that exists only in this command line."""
    known = {n: {"approval": "offline measurement", "notAfter": "2099-01-01T00:00:00+00:00"}
             for n in names}  # fmt: skip
    paths = [str(catalog.ROOT), str(catalog.ROOT.parent / "professor-demo"),
             str(catalog.ROOT.parents[1])]  # fmt: skip
    code = (f"import sys; sys.path[:0] = {paths!r}\nimport ai_lesson_worker as w\n"
            f"raise SystemExit(w.main(sys.argv[1:], permitted={known!r}))")  # fmt: skip
    # The base interpreter: behind the venv's launcher the measured process would be another one.
    return [sys.__dict__["_base_executable"], "-B", "-c", code, "1800", *names]


class Kept(lesson.LessonSession):  # type: ignore[misc]
    """The demonstration's session; every answer is kept for the comparison."""

    def __init__(self, host: str, names: Sequence[str]) -> None:
        super().__init__("offline", "offline_replay", [ip_address(host)],
                         reserve=lambda memory: None, command=command(names))  # fmt: skip
        self.kept: list[Any] = []
        self.late: list[float] = []

    def _store(self, row: Any) -> None:
        self.kept.append(row)
        super()._store(row)


def opened(host: str, names: Sequence[str]) -> Any:
    tap = Kept(host, names)
    tap.start()
    while tap.state == "starting":  # its start is not the replay's cost
        time.sleep(0.01)
    return tap


# ------------------------------------------------------------------------------ recording = stream
def equal_one(what: tuple[str, tuple[str, ...]]) -> list[dict[str, Any]]:
    name, names = what
    item, decode = catalog.RECORDINGS[name], sensor.capture_module().endpoints
    tap = opened(item["host"], names)
    for stamp, wire, frame in trial.records(catalog.opened("recordings", item)):
        tap.offer(stamp, stamp, frame, decode(frame, wire))
        while len(tap.queue) > KEPT_BACK and tap.state != "failed":
            time.sleep(0.002)
    tap.finish()
    tap.join(60)
    out, zero = [], tap.kept[0]["start"]
    for model in names:
        told = trial.result(model, name)
        said = [(w["start"] - zero, r) for w in tap.kept for r in w["results"] if r["id"] == model]
        got = [(at, None if r["score"] is None else round(r["score"], 6), r["state"] == "candidate")
               for at, r in said]  # fmt: skip
        want = [(p["at"], p["score"], p["over"]) for p in told["series"]]
        out.append({
            "recording": name, "together": len(names), "model": model, "state": tap.state,
            "windows": len(got), "scored": sum(s is not None for _, s, _ in got),
            "marked": sum(over for *_, over in got), "sameAsTheRecordedTrial": got == want,
            "sameThreshold": round(said[0][1]["threshold"] or said[-1][1]["threshold"], 6)
            == told["threshold"], "queueLoss": sum(tap.skipped.values()),
        })  # fmt: skip
    return out


def equal() -> dict[str, Any]:
    jobs = [(r, names) for r in catalog.RECORDINGS for names in [*((n,) for n in NAMES), NAMES]]
    with ProcessPoolExecutor(WORKERS) as pool:
        rows = [row for part in pool.map(equal_one, jobs) for row in part]
    good = all(r["sameAsTheRecordedTrial"] and r["sameThreshold"] and r["state"] == "finished"
               and not r["queueLoss"] and r["scored"] for r in rows)  # fmt: skip
    return {
        "schema": "agnobet-lesson-equal-v1", "verdict": "PASS" if good else "FAIL",
        "note": "Every window: the same time, the same score to six places (as the recorded trial "
                "shows it), the same missing scores and the same marks. Stored public recordings.",
        "rows": rows,
    }  # fmt: skip


# -------------------------------------------------------------------------------- the clock's marks
def marked(rows: Sequence[tuple[float, bytes]]) -> tuple[list[bytes], int]:
    """The queue with a mark wherever the product would have set one."""
    wire, wide = shadow.wire, int(facts.WINDOW)
    out, marks, before = [], 0, None
    for stamp, raw in rows:
        if before is not None:
            due = (int(before - shadow.GRACE) // wide + 1) * wide + shadow.GRACE
            while due + lesson.LAG <= stamp:
                out.append(wire.ITEM.pack(due, 0, 0, 0, 0, 0, wire.OUTSIDE, b"", b""))
                marks, due = marks + 1, due + wide
        out.append(raw)
        before = stamp
    return out, marks


def clock_one(name: str) -> dict[str, Any]:
    item, decode = catalog.RECORDINGS[name], sensor.capture_module().endpoints
    tap = Kept(item["host"], NAMES)  # its queue only; no process is started
    rows: list[tuple[float, bytes]] = []
    for stamp, wire, frame in trial.records(catalog.opened("recordings", item)):
        tap.offer(stamp, stamp, frame, decode(frame, wire))
        rows += [(stamp, tap.queue.popleft()) for _ in range(len(tap.queue))]
    permitted = {n: {"approval": "offline measurement", "notAfter": "2099-01-01T00:00:00+00:00"}
                 for n in NAMES}  # fmt: skip
    worker: Any = import_module("ai_lesson_worker")

    def judged(items: Sequence[bytes]) -> list[Any]:
        own = worker.worker.Analysis(tap.scope, worker.evaluators(NAMES, 1800, permitted=permitted))
        said = [
            w for i in range(0, len(items), 512) for w in own.packets(b"".join(items[i : i + 512]))
        ]
        return [(w["start"], w["host"], w["segment"], w["packets"], w["results"])
                for w in [*said, *own.finish()]]  # fmt: skip

    items, marks = marked(rows)
    plain, other = judged([raw for _, raw in rows]), judged(items)
    return {"recording": name, "packets": len(rows), "marks": marks, "windows": len(plain),
            "sameValuesAndScores": plain == other}  # fmt: skip


def clock() -> dict[str, Any]:
    with ProcessPoolExecutor(WORKERS) as pool:
        rows = list(pool.map(clock_one, catalog.RECORDINGS))
    good = all(r["sameValuesAndScores"] and r["marks"] and r["windows"] for r in rows)
    return {
        "schema": "agnobet-lesson-clock-v1", "verdict": "PASS" if good else "FAIL",
        "note": "Every window with and without the marks that end it when no packet comes: the "
                "measured values, scores, thresholds and states of the three models.",
        "rows": rows,
    }  # fmt: skip


# ------------------------------------------------------------ the capture and the rules beside it
def follow(name: str, host: str, rows: Any, names: Sequence[str]) -> dict[str, Any]:
    """The product's capture, detectors and alert book, with the demonstration at its own place."""
    capture = sensor.capture_module().Capture
    real, tap = capture._prepare_capture, opened(host, names) if names else None

    def prepare(cap: Any, addresses: Any) -> Any:
        cap.lesson_tap = tap
        return real(cap, addresses)

    capture._prepare_capture = prepare
    try:
        out: dict[str, Any] = check.through_capture(matrix.cut(rows), host, None, every=1.0)
    finally:
        capture._prepare_capture = real
    out |= {"input": name, "models": len(names)}
    if tap is not None:
        tap.finish()
        tap.join(60)
        said = [r for w in tap.kept for r in w["results"] if r["id"] in names]
        used = tap.resources() or {}
        out["lesson"] = {
            "state": tap.state, "reason": tap.reason, "windows": len(tap.kept),
            "scores": sum(r["score"] is not None for r in said),
            "errors": sum(r["state"] == "error" for r in said), "offered": tap.offered,
            "queueLoss": sum(tap.skipped.values()), "queueHigh": tap.high,
            "evaluationMs": [w["evaluationMs"] for w in tap.kept],
            "cpuSeconds": used.get("cpuSeconds"), "peakMemoryMiB": used.get("peakMemoryMiB"),
        }  # fmt: skip
    return out


def parity_job(what: tuple[str, bool]) -> list[dict[str, Any]]:
    name, on = what
    if name == "book_only":  # it has no packet, so no model is asked
        return [r | {"models": len(NAMES) * on} for r in matrix.job((name, on, 0))]
    names = NAMES if on else ()
    if name == "constructed":
        kept = [(n, list(rows)) for n, _, rows in three_shadow.rp.constructed()]
        return [follow(n, matrix.busiest(rows), rows, names) for n, rows in kept]
    host, rows = three_shadow.cc.records(name, [])
    return [follow(name, host, rows, names)]


def parity() -> dict[str, Any]:
    heavy = three_shadow.HEAVY
    order = sorted(matrix.NAMES, key=lambda n: heavy.index(n) if n in heavy else 9)
    found: dict[str, dict[bool, dict[str, Any]]] = {}
    with ProcessPoolExecutor(WORKERS, max_tasks_per_child=1) as pool:
        for part in pool.map(parity_job, [(n, on) for n in order for on in (False, True)]):
            for row in part:
                found.setdefault(row["input"], {})[row["models"] > 0] = row
    inputs = []
    for name, sides in found.items():
        off, on, beside = sides[False], sides[True], sides[True].get("lesson", {})
        inputs.append({
            "input": name, "packets": off["packets"], "signals": off["signals"],
            "alerts": off["alerts"], "sha256": off["sha256"],
            "identical": off["sha256"] == on["sha256"],
            "captureErrors": off["captureErrors"] + on["captureErrors"],
            **{k: beside.get(k) for k in ("state", "windows", "scores", "errors", "queueLoss")},
        })  # fmt: skip
    path = first.EVIDENCE / "v1-parity-on-off.json"
    before = {i["input"]: i["sha256"] for i in json.loads(path.read_text("utf-8"))["inputs"]}
    same = all(i["identical"] and i["sha256"] == before.get(i["input"]) for i in inputs)
    return {
        "schema": "agnobet-lesson-parity-v1", "models": list(NAMES), "inputCount": len(inputs),
        "note": "Equal decisions of the eight rules, not detection success. A queue loss is the "
                "demonstration's own: the replay does not wait for it and the rules lose nothing.",
        "sameAsBefore": same, "verdict": "PASS" if len(inputs) == 34 and same else "FAIL",
        "inputs": inputs,
    }  # fmt: skip


# --------------------------------------------------------------------------------------- the cost
def paced(host: str, rows: list[Any], names: Sequence[str]) -> dict[str, Any]:
    """Packets at ``PACE`` times their real speed: how long after the packet that lets a window end
    its scores are there. Live, the seconds in which late answers are awaited come on top."""
    tap, decode = opened(host, names), sensor.capture_module().endpoints
    closed: dict[float | None, float] = {}
    arrived: dict[float, float] = {}
    store = tap._store

    def stored(row: Any) -> None:
        arrived[row["start"]] = time.perf_counter()
        store(row)

    tap._store = stored
    begun, zero, current = time.perf_counter(), rows[0][0], None
    for stamp, wire, frame in rows:
        while time.perf_counter() - begun < (stamp - zero) / PACE:
            time.sleep(0.001)
        place = (stamp - shadow.GRACE) // facts.WINDOW * facts.WINDOW
        if place != current:  # this packet lets the window before it end
            closed[current], current = time.perf_counter(), place
        tap.offer(stamp, stamp, frame, decode(frame, wire))
    high = tap.high
    tap.finish()
    tap.join(60)
    late = [(arrived[w] - closed[w]) * 1000 for w in arrived if w in closed]
    return {"windows": len(arrived), "queueHigh": high, "queueLoss": sum(tap.skipped.values()),
            "delayMs": matrix.spread(late)}  # fmt: skip


def cost() -> dict[str, Any]:
    item = catalog.RECORDINGS["mixed-hide-and-seek"]
    office = list(trial.records(catalog.opened("recordings", item)))
    host, flood = three_shadow.cc.records("spoofed_udp", [])
    inputs = {"mixed-hide-and-seek": (item["host"], office),
              "spoofed_udp": (host, list(islice(flood, three_shadow.COST_PACKETS)))}  # fmt: skip
    out = []
    for name, (where, rows) in inputs.items():
        follow(name, where, rows[:5000], ())  # warm-up, not counted
        runs: dict[str, list[dict[str, Any]]] = {level: [] for level in LEVELS}
        for i in range(REPEATS):
            for level in list(LEVELS)[:: 1 if i % 2 == 0 else -1]:
                runs[level].append(follow(name, where, rows, LEVELS[level]))
        levels = {}
        for level, done in runs.items():
            beside = [r["lesson"] for r in done if "lesson" in r]
            cpu = sorted(r["spent"]["cpu"] for r in done)[REPEATS // 2]
            levels[level] = {
                "models": len(LEVELS[level]),
                "captureThreadMicrosecondsPerPacket": round(cpu / len(rows) * 1e6, 2),
                "batchOf256Ms": matrix.spread([x for r in done for x in r["batchMs"]]),
                "packetsLostByTheCapture": 0 if all(r["packets"] == len(rows) for r in done)
                else "unequal",
            }  # fmt: skip
            if beside:
                levels[level] |= {
                    "windows": [b["windows"] for b in beside],
                    "scores": [b["scores"] for b in beside],
                    "processCpuSeconds": [b["cpuSeconds"] for b in beside],
                    "processPeakMemoryMiB": [b["peakMemoryMiB"] for b in beside],
                    "oneWindowMs": matrix.spread([x for b in beside for x in b["evaluationMs"]]),
                    "queueHigh": [b["queueHigh"] for b in beside],
                    "observationsLostByTheQueue": [b["queueLoss"] for b in beside],
                }  # fmt: skip
        out.append({"input": name, "packets": len(rows), "repeats": REPEATS,
                    "sameDecisions": len({r["sha256"] for d in runs.values() for r in d}) == 1,
                    "levels": levels})  # fmt: skip
    begun = office[0][0]
    part = [r for r in office if r[0] - begun < PACED_SECONDS]
    return {
        "schema": "agnobet-lesson-cost-v1",
        "note": "Offline on this computer. The first part is not paced: far faster than a real "
                "network, so the queue is under more pressure than live. The second is paced.",
        "physicalNetwork": None, "driverLoss": None, "serverMemoryMiB": bench2.rss() // 2**20,
        "inputs": out,
        "paced": {"input": "mixed-hide-and-seek", "timesRealSpeed": PACE, "packets": len(part),
                  "graceSecondsLiveOnTop": shadow.GRACE,
                  "levels": {k: paced(item["host"], part, v) for k, v in LEVELS.items() if v}},
    }  # fmt: skip


def main(arguments: Sequence[str]) -> None:
    jobs = {"equal": equal, "parity": parity, "cost": cost, "clock": clock}
    if len(arguments) != 1 or arguments[0] not in jobs:
        raise SystemExit(__doc__)
    found = jobs[arguments[0]]()
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    path: Path = EVIDENCE / f"lesson-{arguments[0]}.json"
    path.write_text(first.text(found), encoding="utf-8", newline="\n")
    print(found.get("verdict", "measured"), path.name)


if __name__ == "__main__":
    main(sys.argv[1:])
