"""MASTER-04/05. V1 detector and alert book of an earlier commit against those of this tree.

    python -m research.detection.release_parity one <old|new> <input>
    python -m research.detection.release_parity run <commit> <new empty folder> [--recordings]

``run`` gives both the same fixed inputs and compares every signal and every stored alert whole:
type, severity, confidence, times, evidence, merge key, occurrences, quota decisions and order. The
constructed inputs need no data; ``--recordings`` adds the development recordings of DETECT-03A.
Only values that are random or taken from the wall clock are left out (``RANDOM``). Offline only, no
independent labels: this shows equal behaviour, not detection success.
"""

import hashlib
import json
import os
import subprocess
import sys
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

from research.ai import sensor
from research.detection import capacity_compare as cc

PRODUCT = "deploy/professional-live"
# Alert id and creation times come from uuid4 and the wall clock, timing from a monotonic clock.
RANDOM = ("id", "createdAt", "updatedAt", "history", "latency", "timing")
Input = tuple[str, list[str], Iterator[cc.Record]]


def module(name: str, commit: str | None) -> Any:
    sensor.capture_module()  # makes the sensor folder importable
    if commit is None:
        return import_module(name)
    source = subprocess.run(  # noqa: S603 - fixed program, this repository only
        ["git", "show", f"{commit}:{PRODUCT}/{name}.py"],  # noqa: S607
        cwd=cc.ROOT, check=True, capture_output=True,
    ).stdout  # fmt: skip
    before = ModuleType(f"{name}_before")
    exec(compile(source, f"{name}_before.py", "exec"), before.__dict__)  # noqa: S102 - our own commit
    return before


def constructed() -> list[Input]:
    from research.detection import flood_benchmark as fb
    from research.validation import negative_controls as nc

    kit = fb.load_live()["ids_testkit"]
    named = [(f"scenario/{s.name}", s.rows) for s in fb.scenarios(kit)]
    named += [(f"negative/{f.name}", f.rows) for f in nc.fixtures()]
    return [(name, [], ((t, len(d), d) for t, d in rows)) for name, rows in named]


def book_only(live_alerts: Any) -> dict[str, Any]:
    """Quota, cooldown, false alarms, merging and refused sources, which recordings rarely reach."""
    clock = [0.0]
    book = live_alerts.AlertEngine(None, clock=lambda: clock[0])
    steps: list[dict[str, Any]] = []

    def give(key: str, at: int, **more: Any) -> dict[str, Any]:
        stamp = f"2026-01-01T{at // 3600:02}:{at // 60 % 60:02}:{at % 60:02}Z"
        signal = {
            "source": "offline_replay", "detector": "portscan_behavior", "detectorVersion": "1.0.0",
            "gate": "live_candidate", "category": "reconnaissance", "attackType": "PortScan",
            "rule": "invented", "severity": "medium", "confidence": 0.5, "mitre": [],
            "firstSeen": stamp, "lastSeen": stamp, "window": {"start": stamp, "end": stamp},
            "sourceEndpoint": None, "destinationEndpoint": None, "destinationPort": 1,
            "metrics": {"n": at}, "conditions": [], "reason": {}, "dataQuality": {"status": "ok"},
            "evidence": {"windowSha256": f"{key}-{at}", "samples": []}, "dedupKey": key,
        } | more  # fmt: skip
        signal["fingerprint"] = f"{key}-{at}-{more}"
        clock[0] = float(at)
        done: dict[str, Any] = book.ingest(json.loads(json.dumps(signal)))
        steps.append({"input": stable(signal), "decision": done["decision"]})
        return done

    others = ("auth_abuse_rate", "dns_anomaly", "outbound_volume", "beacon_periodicity")
    for i in range(13):
        give(f"scan-{i}", i)  # the quota of one detector
    for detector in others:
        for i in range(8):
            give(f"{detector}-{i}", 20 + i, detector=detector)  # the quota of all detectors
    first = give("again", 200)
    give("again", 210, severity="high")  # merged, new snapshot
    give("again", 220, severity="low")  # merged, snapshot kept
    give("again", 220, severity="low")  # the same evidence twice
    give("again", 521)  # one second after the cooldown
    wrong = give("wrong", 600)
    user = {"id": "u", "display_name": "u", "role": "analyst"}
    for done, status in ((wrong, "false_positive"), (first, "closed")):
        book.transition(done["alertId"], {"status": status, "expected_version": 1}, user)
    give("wrong", 700)
    give("bad", 800, dataQuality={"status": "degraded", "flags": []})
    give("none", 810, dataQuality=None)
    give("elsewhere", 820, source="somewhere")
    summary = book.summary()["alerts"]["offline_replay"]
    return {
        "input": "book_only", "packets": 0, "capacityEvents": 0, "signals": steps,
        "alerts": stable(book.alerts), "shadow": stable(book.shadow),
        "book": {k: v for k, v in summary.items() if k != "lastAlertAt"},
    }  # fmt: skip


def inputs(name: str) -> list[Input]:
    if name == "constructed":
        return constructed()
    device, rows = cc.records(name, [])
    return [(name, [device], rows)]


def stable(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: stable(v) for k, v in value.items() if k not in RANDOM}
    return [stable(v) for v in value] if isinstance(value, list) else value


def follow(live_ids: Any, live_alerts: Any, given: Input) -> dict[str, Any]:
    """One input through detector and alert book, with packet time as the book's clock."""
    name, local, rows = given
    clock, signals = [0.0], []
    book = live_alerts.AlertEngine(None, clock=lambda: clock[0])

    def sink(signal: dict[str, Any]) -> None:
        kept = json.loads(json.dumps(stable(signal)))  # before the book adds to it
        signals.append(kept | {"decision": book.ingest(signal)["decision"]})

    pipe = live_ids.LiveIdsPipeline(
        source="offline_replay", mask=live_ids.hmac_mask(b"release-parity-key"), evidence={},
        local=local or None, sink=sink,
    )  # fmt: skip
    for record in rows:
        clock[0] = max(clock[0], record[0])
        pipe.observe(record)
    pipe.finish()
    summary = book.summary()["alerts"]["offline_replay"]
    return {
        "input": name, "packets": pipe.packets, "capacityEvents": pipe.capacity_events,
        "signals": signals, "alerts": stable(book.alerts), "shadow": stable(book.shadow),
        "book": {k: v for k, v in summary.items() if k != "lastAlertAt"},
    }  # fmt: skip


def one(which: str, name: str) -> list[dict[str, Any]]:
    commit = None if which == "new" else which
    engines = module("live_ids", commit), module("live_alerts", commit)
    if name == "book_only":
        return [book_only(engines[1])]
    return [follow(*engines, given) for given in inputs(name)]


def compare(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """What differs between two followed inputs; an empty ``different`` is the only pass."""
    text = [json.dumps(side, sort_keys=True) for side in (old, new)]
    return {
        "input": new["input"], "packets": new["packets"], "capacityEvents": new["capacityEvents"],
        "signals": [len(old["signals"]), len(new["signals"])],
        "alerts": [len(old["alerts"]), len(new["alerts"])],
        "decisions": new["book"]["decisions"], "severities": new["book"]["bySeverity"],
        "different": [k for k in old if old[k] != new[k]] + sorted(new.keys() - old.keys()),
        "sha256": hashlib.sha256(text[1].encode()).hexdigest(),
        "identical": text[0] == text[1],
    }  # fmt: skip


def run(commit: str, folder: Path, recordings: bool) -> dict[str, Any]:
    folder.mkdir(parents=True)
    names = ["constructed", "book_only", *cc.MADE_UP, *(cc.RECORDINGS if recordings else ())]

    def spawn(job: tuple[str, str]) -> None:
        which, name = job
        out = subprocess.run(  # noqa: S603
            [sys.executable, "-m", "research.detection.release_parity", "one", which, name],
            cwd=cc.ROOT, check=True, capture_output=True, env=os.environ | {"PYTHONHASHSEED": "0"},
        ).stdout  # fmt: skip
        (folder / f"{name}-{'new' if which == 'new' else 'old'}.json").write_bytes(out)
        print(which, name, flush=True)

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(spawn, [(w, n) for n in names for w in (commit, "new")]))
    rows = []
    for name in names:
        old, new = (json.loads((folder / f"{name}-{w}.json").read_text()) for w in ("old", "new"))
        if len(old) != len(new):
            raise SystemExit(f"{name}: the two sides read different inputs")
        rows += [compare(a, b) for a, b in zip(old, new, strict=True)]
    result = {
        "schema": "agnobet-release-parity-v1", "oldCommit": commit,
        "note": "No independent labels. Equal behaviour, not detection success.",
        "leftOut": list(RANDOM), "verdict": "PASS" if all(r["identical"] for r in rows) else "FAIL",
        "inputs": rows,
    }  # fmt: skip
    text = json.dumps(result, indent=1) + "\n"
    (folder / "parity.json").write_text(text, encoding="utf-8", newline="\n")
    return result


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "one":
        json.dump(one(sys.argv[2], sys.argv[3]), sys.stdout)
    elif sys.argv[1:2] == ["run"] and sys.argv[4:] in ([], ["--recordings"]):
        out = run(sys.argv[2], Path(sys.argv[3]), len(sys.argv) == 5)
        print(out["verdict"], len(out["inputs"]))
        raise SystemExit(out["verdict"] != "PASS")
    else:
        raise SystemExit(__doc__)
