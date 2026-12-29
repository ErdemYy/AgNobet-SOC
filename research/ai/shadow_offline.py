"""MASTER-14C. The live side path with the four research models, on stored public recordings only.

    python -m research.ai.shadow_offline run        every sample recording through the product's own
                                                    queue, process, limits and view
    python -m research.ai.shadow_offline explain    does an explanation name what moved the score?

Both write ``docs/evidence/master-14``. The product pins no model and cannot do this: the pins are
made here, in memory, for a process that this file starts. Nothing is captured and nothing is sent.
The recordings are the public office computer's of MASTER-13; none of them is a person's own.
"""

import json
import random
import sys
import time
from collections.abc import Sequence
from importlib import import_module
from pathlib import Path
from typing import Any

from research.ai import deviation as first
from research.ai import deviation_check as check
from research.ai import sensor

sys.path.append(str(Path(__file__).resolve().parents[2] / "deploy" / "professor-demo"))
catalog: Any = import_module("ai_trial_catalog")
explain: Any = import_module("ai_explain")
models: Any = import_module("ai_trial_models")
shadow: Any = import_module("ai_shadow")
trial: Any = import_module("ai_trial")
worker: Any = import_module("ai_trial_worker")
EVIDENCE = first.EVIDENCE.parent / "master-14"
KEPT_BACK, SEED = 10_000, 20261227


def tables() -> dict[str, Any]:
    from research.ai.features2 import SCHEMA_SHA256

    return {name: models.read(catalog.opened("models", item), schema_sha256=SCHEMA_SHA256)
            for name, item in catalog.MODELS.items()}  # fmt: skip


def command(known: dict[str, Any]) -> list[str]:
    """The product's worker with pins that exist only in this process's command line."""
    pins: dict[str, Any] = {}
    for name, table in known.items():
        pins |= check.pin(catalog.folder() / "models" / f"{name}.json", table)
    here = str(catalog.ROOT)
    code = (
        f"import sys; sys.path[:0] = [{here!r}, {str(catalog.ROOT.parents[1])!r}, "
        f"{str(catalog.ROOT.parent / 'professor-demo')!r}]\n"
        "import ai_shadow_worker as w, pathlib\n"
        f"raise SystemExit(w.serve(sys.stdin.buffer, sys.stdout.buffer, pins={pins!r}, "
        f"folder=pathlib.Path({str(catalog.folder() / 'models')!r})))"
    )
    return [sys.executable, "-B", "-c", code]


def side(name: str, known: dict[str, Any]) -> tuple[Any, dict[str, Any]]:
    return replay(name, command=command(known))


def replay(name: str, **options: Any) -> tuple[Any, dict[str, Any]]:
    """One recording as a session of its own, read as the application's page would read it."""
    from ipaddress import ip_address

    item = catalog.RECORDINGS[name]
    host = ip_address(item["host"])
    tap = shadow.ShadowSession("offline-" + name, "live", [host], reserve=lambda memory: None,
                               **options)  # fmt: skip
    decode = sensor.capture_module().endpoints
    tap.start()
    for stamp, wire, frame in worker.records(catalog.opened("recordings", item)):
        tap.offer(stamp, stamp, frame, decode(frame, wire))
        while len(tap.queue) > KEPT_BACK and tap.state != "failed":
            time.sleep(0.002)
    tap.finish()
    tap.join(60)
    return tap, tap.view(None, [])


def run(names: Sequence[str] = ()) -> dict[str, Any]:
    known, rows = tables(), []
    for name in names or catalog.RECORDINGS:
        tap, view = side(name, known)
        by = {line["id"]: line for line in view["series"]}
        for model, table in known.items():
            told, line = worker.result(model, name), by[table.id]
            want = [(p["at"], p["score"], p["over"]) for p in told["series"]]
            got = [(p["at"], p["score"], p["over"]) for p in line["points"]]
            said = [[(u["windows"], u["peak"], u["contributions"]) for u in side_["unusual"]]
                    for side_ in (told, line)]  # fmt: skip
            rows.append({
                "recording": name, "model": model, "state": view["state"],
                "windows": line["windows"], "scored": line["scored"],
                "marked": sum(p["over"] for p in line["points"]),
                "sameAsTheTrial": got == want, "sameExplanations": said[0] == said[1],
                "queueLoss": sum(tap.skipped.values()),
                "explained": sum(bool(r.get("contributions")) for w in tap.rows
                                 for r in w["results"] if r["id"] == table.id),
                "resources": {k: view["resources"][k] for k in ("cpuSeconds", "peakMemoryMiB")},
            })  # fmt: skip
            print(rows[-1], flush=True)
    good = all(r["sameAsTheTrial"] and r["sameExplanations"] and r["state"] == "finished"
               and not r["queueLoss"] and r["explained"] == r["scored"] > 0
               for r in rows)  # fmt: skip
    return {
        "schema": "agnobet-shadow-offline-v1", "verdict": "PASS" if good else "FAIL",
        "note": "Every window's score and mark in the live side path against the trial on the same "
                "recording. Offline replay: no live capacity is measured here.",
        "rows": rows,
    }  # fmt: skip


# --------------------------------------------------------------- is what an explanation names true?
def lower(table: Any, values: list[float], names: Sequence[str]) -> float:
    """How much the score falls when the named inputs are put back to their usual level."""
    changed = [table.usual[n][0] if n in names and n in table.usual else v
               for n, v in zip(models.NAMES, values, strict=True)]  # fmt: skip
    return float(table.score(values) - table.score(changed))


def removed(table: Any, rng: random.Random) -> dict[str, list[float]]:
    """For every window the table marked: which share of the rise goes with three named inputs."""
    falls: dict[str, list[float]] = {k: [] for k in ("contribution", "distance", "random")}
    for item in catalog.RECORDINGS.values():
        minute = models.Minute()
        rows = worker.records(catalog.opened("recordings", item))
        for vector in trial.windows(rows, item["host"]):
            values, _ = table.row(vector.named(), vector.missing, vector.quality["flags"])
            score = None if values is None else table.score(values)
            if score is None:
                continue
            mean = minute.add(vector.start, score)
            if mean is None or mean <= table.threshold:
                continue
            whole = lower(table, values, models.NAMES)
            if whole <= 0:
                continue  # this window alone was not above the usual level
            there = [n for n, v in zip(models.NAMES, values, strict=True) if v == v]
            told = explain.tell(table, [(values, explain.parts(table, values))])
            far = [d["name"] for d in models.drivers(table, values)]
            for how, names in (
                ("contribution", [c["name"] for c in told]),
                ("distance", far),
                ("random", rng.sample(there, 3)),
            ):
                falls[how].append(lower(table, values, names) / whole)
    return falls


def explained() -> dict[str, Any]:
    """Deletion test on the windows a model marked. A method that names what moved the score loses
    more of it, when those three inputs become usual, than three inputs drawn at random."""
    known, out = tables(), []
    rng = random.Random(SEED)  # noqa: S311 - repeatable, not a secret
    for model, table in known.items():
        falls = removed(table, rng)
        n = len(falls["random"])
        out.append({
            "model": model, "markedWindows": n,
            "shareOfTheRiseRemoved": {
                how: round(sum(v) / n, 4) if n else None for how, v in falls.items()},
        })  # fmt: skip
        print(out[-1], flush=True)
    return {
        "schema": "agnobet-shadow-explain-v1", "seed": SEED, "inputsNamed": explain.MOST,
        "note": "Mean share of the rise above the usual level that disappears when the named "
                "inputs are put back to their usual level. It tests the explanation against the "
                "model, not the model against the network.",
        "rows": out,
    }  # fmt: skip


def main(arguments: Sequence[str]) -> None:
    jobs = {"run": ("shadow-offline.json", run), "explain": ("shadow-explain.json", explained)}
    if len(arguments) != 1 or arguments[0] not in jobs:
        raise SystemExit(__doc__)
    name, job = jobs[arguments[0]]
    found = job()
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    path: Path = EVIDENCE / name
    path.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(found.get("verdict", "written"), path.name)


if __name__ == "__main__":
    main(sys.argv[1:])
