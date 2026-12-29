"""AI-02B / AI-03. The product's shadow path on local recordings, outside the product. Offline only.

    python -m research.ai.bench3 parity   # full packets against the 128 bytes a live capture keeps
    python -m research.ai.bench3 speed    # V1 alone and V1 with the shadow, same records
    python -m research.ai.bench3 real     # the trained (rejected) tables through queue and worker

``real`` hands the research tables to the product's own worker from here; the product pins none.
Records are in memory first. Unpaced replay is a load test, not the speed of a live capture.
"""

import hashlib
import json
import statistics
import sys
import time
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from ipaddress import ip_address
from itertools import islice
from pathlib import Path
from typing import Any

from research.ai import bench2, dataset2018, iot23, sensor, train2
from research.ai.external import ROOT
from research.ai.fast import FastWindows
from research.ai.features import SNAPLEN, Record
from research.ai.features2 import FEATURES, SCHEMA_SHA256
from research.detection.cic2018_eval import base

PACKETS, REPEATS, BATCH = 60_000, 3, 256
SPEED = ("loic_udp", "hoic", "hide_and_seek", "muhstik", "mirai", "echo_dot", "quiet_1",
         "many_flows")  # fmt: skip
REAL = ("hue_bridge", "echo_dot", "hakai", "hide_and_seek", "muhstik")
OUT = train2.EVIDENCE.parent / "master-ai03"


def spread(values: list[float]) -> dict[str, float]:
    cut = statistics.quantiles(values, n=100, method="inclusive")
    return {"p50": round(cut[49], 3), "p95": round(cut[94], 3), "p99": round(cut[98], 3),
            "max": round(max(values), 3)}  # fmt: skip


def shadow(host: str, pins: dict[str, Any], models: Path | None = None) -> Any:
    """The product's session class with its real worker process; every answer is kept."""
    sensor.capture_module()
    sys.path.append(str(ROOT / "deploy/professor-demo"))  # as in the package
    base: Any = import_module("ai_shadow")
    folder = str(models or train2.store() / "models")
    code = (
        "import sys;from pathlib import Path;here=Path.cwd();"
        "sys.path[:0]=[str(here),str(here.parents[1])];"
        "import ai_shadow_worker as w;"
        f"sys.exit(w.serve(sys.stdin.buffer,sys.stdout.buffer,pins={pins!r},folder={folder!r}))"
    )

    class Kept(base.ShadowSession):  # type: ignore[misc]
        def __init__(self) -> None:
            super().__init__(
                "bench", "offline_replay", [ip_address(host)],
                command=[sys.__dict__["_base_executable"], "-B", "-c", code],
                reserve=lambda _: None,
            )  # fmt: skip
            self.kept: list[Any] = []
            self.peak: float | None = None

        def _store(self, row: Any) -> None:
            self.kept.append(row)
            super()._store(row)

        def _close(self) -> None:
            if self.job is not None:
                used = import_module("windows_job").peak_bytes(self.job)
                self.peak = round(used / 2**20, 1) if used else None
            super()._close()

    return Kept()


def pins() -> dict[str, Any]:
    tables = json.loads(train2.RESULTS.read_text(encoding="utf-8"))["tables"]
    return {
        t["file"]: {"sha256": t["sha256"], "role": "shadow", "task": "horizontal_scan",
                    "id": f"agnobet-research-{f.replace('_', '-')}", "version": train2.VERSION,
                    "approval": "offline research run only; rejected by its plan"}
        for f, t in tables.items()
    }  # fmt: skip


def replay(host: str, records: list[Record], analysis: Any) -> dict[str, Any]:
    """What the capture thread does per record: decode, V1, and with ``analysis`` the hand-over."""
    decode = sensor.capture_module().endpoints
    live: Any = import_module("live_ids")
    pipe = live.LiveIdsPipeline(source="offline_replay", mask=live.hmac_mask(b"bench"),
                                evidence={}, local=[host])  # fmt: skip
    each = []
    cpu, begun = time.thread_time(), time.perf_counter()
    for i in range(0, len(records), BATCH):
        part = records[i : i + BATCH]
        t = time.perf_counter()
        for record in part:
            row = decode(record[2], record[1])
            pipe.observe(record)
            if analysis is not None:
                analysis.offer(record[0], record[0], record[2], row)
        each.append((time.perf_counter() - t) * 1000)
    wall, spent = time.perf_counter() - begun, time.thread_time() - cpu
    signals = pipe.finish()
    digest = hashlib.sha256(json.dumps(signals, sort_keys=True, default=str).encode()).hexdigest()
    return {"wall": wall, "cpu": spent, "batchMs": spread(each), "signals": len(signals),
            "digest": digest, "v1Packets": pipe.packets}  # fmt: skip


def comparable(name: str) -> tuple[str, list[Record]]:
    host, rows = bench2.source(name)
    return host, [(s, w, f[:SNAPLEN]) for s, w, f in islice(rows, PACKETS)]


def speed(name: str) -> dict[str, Any]:
    host, records = comparable(name)
    replay(host, records[:5000], None)  # warm-up, not counted
    off: list[dict[str, Any]] = []
    on: list[dict[str, Any]] = []
    sessions = []
    for i in range(REPEATS):
        for kind in ("off", "on") if i % 2 == 0 else ("on", "off"):
            analysis = shadow(host, {}) if kind == "on" else None
            if analysis is not None:
                analysis.start()
                while analysis.state == "starting":  # the worker's start is not the replay's cost
                    time.sleep(0.01)
            row = replay(host, records, analysis)
            (off if kind == "off" else on).append(row)
            if analysis is not None:
                analysis.finish()
                analysis.join(30)
                sessions.append(analysis)
    wall = {k: statistics.median(r["wall"] for r in v) for k, v in (("off", off), ("on", on))}
    last = sessions[-1]
    return {
        "recording": name, "packets": len(records), "repeats": REPEATS,
        "v1PacketsPerSecond": {k: round(len(records) / v) for k, v in wall.items()},
        "v1RunsPacketsPerSecond": {
            "off": [round(len(records) / r["wall"]) for r in off],
            "on": [round(len(records) / r["wall"]) for r in on],
        },
        "addedWallShare": round(wall["on"] / wall["off"] - 1, 4),
        "addedCpuMicrosecondsPerPacket": round(
            (statistics.median(r["cpu"] for r in on) - statistics.median(r["cpu"] for r in off))
            / len(records) * 1e6, 2),
        "batchMs": {"batch": BATCH, "off": off[-1]["batchMs"], "on": on[-1]["batchMs"]},
        "v1SameSignals": len({r["digest"] for r in off + on}) == 1,
        "v1SawEveryPacket": all(r["v1Packets"] == len(records) for r in off + on),
        "v1Signals": off[0]["signals"],
        "shadow": [
            {"state": s.state, "reason": s.reason, "offered": s.offered, "accepted": s.taken,
             "skipped": dict(s.skipped), "gaps": dict(s.gaps), "queueHigh": s.high,
             "windows": len(s.kept), "workerPeakCommitMiB": s.peak}
            for s in sessions
        ],
        "evaluationMs": spread([r["evaluationMs"] for r in last.kept]) if len(last.kept) > 1
        else None,
    }  # fmt: skip


def real(name: str) -> dict[str, Any]:
    """Backpressure instead of loss, so every window can be compared with the direct computation."""
    host, records = comparable(name)
    decode = sensor.capture_module().endpoints
    models: Any = import_module("ai_shadow_models")
    analysis = shadow(host, pins())
    analysis.start()
    for record in records:
        while len(analysis.queue) > 10_000 and analysis.state != "failed":
            time.sleep(0.001)
        analysis.offer(record[0], record[0], record[2], decode(record[2], record[1]))
    analysis.finish()
    analysis.join(60)
    tables = [models.SpreadRule()]
    for file, pin in pins().items():
        tables.append(models.load_model(
            train2.store() / "models", file, pin,
            schema_sha256=SCHEMA_SHA256, features=FEATURES))  # fmt: skip
    windows = FastWindows([ip_address(host)], decode)
    direct = [v for _, v in [*windows.run(records), *windows.finish_pairs()]]
    same, cost = 0, []
    for vector, row in zip(direct, analysis.kept, strict=True):
        want = [t.evaluate(vector) for t in tables]
        got = [{k: r[k] for k in w} for w, r in zip(want, row["results"], strict=True)]
        same += json.dumps(want) == json.dumps(got) and vector.start == row["start"]
        cost.append(row["evaluationMs"])
    found: dict[str, Counter[str]] = {}
    for row in analysis.kept:
        for r in row["results"]:
            state = r["state"] if r["state"] != "abstained" else f"abstained:{r['reason']}"
            found.setdefault(r["id"], Counter())[state] += 1
    return {
        "recording": name, "packets": len(records), "state": analysis.state,
        "evaluators": [e["id"] for e in analysis.about["evaluators"]],
        "accepted": analysis.taken, "skipped": dict(analysis.skipped),
        "windows": len(analysis.kept), "equalToDirectComputation": same,
        "results": {k: dict(v) for k, v in found.items()},
        "evaluationMs": spread(cost), "workerPeakCommitMiB": analysis.peak,
    }  # fmt: skip


def parity(name: str) -> dict[str, Any]:
    decode = sensor.capture_module().endpoints
    if name in bench2.dataset2018_names():
        block = next(b for b in dataset2018.BLOCKS if b.name == name)
        host, lo, hi = block.host, dataset2018._utc(block.begin), dataset2018._utc(block.end)
        with sensor.open_recording(base() / block.files[0]) as stream:
            rows = [r for r in sensor.records(stream, snaplen=None) if lo <= r[0] < hi]
    else:
        entry = iot23.load_manifest()["scenarios"][name]
        host = entry["device"]
        path = iot23.store() / "raw" / name / entry["files"]["recording"]["name"]
        rows = []
        with iot23.recording(path) as stream:
            try:
                for r in islice(sensor.records(stream, snaplen=None), 150_000):
                    rows.append(r)  # what was read before a cut-off end stays
            except (EOFError, ValueError, RuntimeError):
                pass
    made = []
    for cut in (None, SNAPLEN):
        machine = FastWindows([ip_address(host)], decode)
        part = [(s, w, f[:cut]) for s, w, f in rows]
        made.append([*machine.run(part), *machine.finish_pairs()])
    pairs = list(zip(*made, strict=True))
    differs: Counter[str] = Counter()
    for (_, a), (_, b) in pairs:
        for key, x in a.named().items():
            if x != b.named()[key] or a.missing.get(key) != b.missing.get(key):
                differs[key] += 1
    return {
        "recording": name, "packets": len(rows), "windows": len(pairs),
        "packetsLongerThan128": sum(len(f) > SNAPLEN for _, _, f in rows),
        "v1Schema37Equal": sum(a == b for (a, _), (b, _) in pairs),
        "v2SchemaEqual": sum(a == b for (_, a), (_, b) in pairs),
        "differingFeatures": dict(differs),
        "missingReasons": dict(Counter(
            f"{k}:{why}" for (_, v), _ in pairs for k, why in v.missing.items()).most_common(12)),
    }  # fmt: skip


def run(what: str) -> None:
    job: Callable[[str], dict[str, Any]]
    if what == "parity":
        names, job, workers = [s.key for s in iot23.SCENARIOS] + ["quiet_1", "quiet_4"], parity, 2
    elif what == "speed":
        names, job, workers = list(SPEED), speed, 1  # alone, so the numbers mean something
    else:
        names, job, workers = list(REAL), real, 2
    with ProcessPoolExecutor(workers, max_tasks_per_child=1) as pool:
        rows = []
        for row in pool.map(job, names):
            print(json.dumps(row), flush=True)
            rows.append(row)
    train2.write(OUT / f"shadow-{what}.json", {
        "note": "offline replay of local development recordings; not a live capture's capacity",
        "runs": rows,
    })  # fmt: skip


if __name__ == "__main__":
    if sys.argv[1:] not in (["parity"], ["speed"], ["real"]):
        raise SystemExit(__doc__)
    run(sys.argv[1])
