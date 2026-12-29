"""AI-01B. Score the frozen AI-01A models on IoT-23. No fit, no new threshold, nothing activated.

    python -m research.ai.external freeze      (before any label or score is looked at)
    python -m research.ai.external run         (needs the freeze record committed to Git)

``METRIC_GATE`` is unchanged. The IoT-23 labels are rules written on the same recordings, not an
independent record, so the gate is not met and every rate stays null: only counts are written.
"""

import hashlib
import json
import statistics
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from research.ai import artefacts, dataset2018, experiment, iot23, models
from research.ai.features import FEATURES, SCHEMA, SCHEMA_SHA256, WindowVector
from research.ai.leakage import separability
from research.ai.resources import guarded, require
from research.detection.flood_benchmark import METRIC_GATE

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "docs/v2/AI_01A_MODEL_REGISTRY.json"
FREEZE = ROOT / "docs/evidence/ai-01b/freeze.json"
RESULTS = ROOT / "docs/evidence/ai-01b/results.json"
CODE = ("iot23.py", "external.py", "features.py", "models.py", "artefacts.py", "sensor.py")
VOLUME = "volume_only"
# PROTOCOL (before any label or score was looked at)
PROTOCOL: dict[str, Any] = {
    "unit": "one 10 s window of the recorded device in which it sent or received a packet",
    "excluded": {
        "partial_window": "first or last window of a recording",
        "baseline_warmup": "fewer than 12 earlier windows, as in AI-01A",
    },
    "labels": {
        "malicious": "at least half of the device's packets belong to flows labelled malicious",
        "mixed": "some malicious packets, but under half; reported apart",
        "unmatched": "no malicious packet and over 10% of packets without a labelled flow",
        "unflagged_on_infected_device": "no malicious packet; not used as a trusted negative",
        "benign": "window of an uninfected device's recording without a malicious flow",
    },
    "matched": "candidate in a malicious window",
    "falseCandidate": "candidate in a benign window",
    "thresholds": "stored with each model in AI-01A; not recalculated",
    # A reading rule, not an acceptance test: no result here can activate a model.
    "generalisesHere": {
        "maliciousScenariosWithAtLeastHalfOfWindowsFound": 3,
        "minimumMaliciousWindowsInAScenario": 30,
        "maximumBenignCandidateShareInEachBenignRecording": 0.05,
    },
    "featureStability": {
        "stable": "benign 2018 against each benign IoT device: rank separation under 0.75",
        "networkDependent": "rank separation or missing-share gap of 0.9 or more for a device",
        "note": "rank separation compares two benign sets; it is not a detection result",
    },
    "readOnce": "the scenarios are scored once with this record; any repeat is disclosed",
}
STABLE, DEPENDENT = 0.75, 0.9
WITHHELD = ("precision", "recall", "f1", "prAuc", "rocAuc")
# END PROTOCOL


def _digest(path: Path) -> str:
    # Text in the repository: line endings must not change the digest.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def volume_threshold() -> float:
    """The packet rate reference at the point the final AI-01A models used: same windows, 1%."""
    parts = experiment.split(experiment.load_units(), ())
    benign = experiment.matrix(parts["validation"])
    value = models.operating_point(experiment.VolumeOnly(), benign, experiment.FALSE_ALARM_SHARE)
    if value is None:
        raise ValueError("no_operating_point")
    return value


def record() -> dict[str, Any]:
    manifest = iot23.load_manifest()
    book = json.loads(REGISTRY.read_text(encoding="utf-8"))
    return {
        "schema": "agnobet-ai-01b-freeze-v1", "use": "external_evaluation_only",
        "source": iot23.HOME, "server": iot23.SERVER, "licence": iot23.LICENCE,
        "licenceNote": "the data set page and README say CC BY 2.0; READMEs of single scenarios "
        "also carry an older sentence asking for authorisation from the Stratosphere Lab",
        "downloadedBytes": manifest["totalBytes"],
        "scenarios": [
            {
                "key": s.key, "folder": iot23.SERVER + "IndividualScenarios/" + s.folder + "/",
                "kind": s.kind, "subject": s.subject, "why": s.why,
                "files": {
                    role: {"bytes": f["bytes"], "sha256": f["sha256"]}
                    for role, f in manifest["scenarios"][s.key]["files"].items()
                },
                "publishedRecordingSha256":
                    manifest["scenarios"][s.key]["publishedRecordingSha256"],
                "matchesPublished": manifest["scenarios"][s.key].get("matchesPublished"),
            }
            for s in iot23.SCENARIOS
        ],
        "reserved": iot23.RESERVED, "notSelected": iot23.NOT_SELECTED,
        "features": {"schema": SCHEMA, "sha256": SCHEMA_SHA256, "count": len(FEATURES)},
        "models": [
            {k: m[k] for k in ("id", "version", "family", "file", "sha256", "threshold")}
            for m in book["models"]
        ],
        "volumeReference": {"feature": FEATURES[0], "threshold": volume_threshold()},
        "labelRules": {
            "flowSlackSeconds": iot23.FLOW_SLACK, "maliciousShare": iot23.MALICIOUS_SHARE,
            "unmatchedShare": iot23.UNMATCHED_SHARE,
        },
        "protocol": PROTOCOL, "metricGate": METRIC_GATE,
        "code": {name: _digest(Path(__file__).with_name(name)) for name in CODE},
    }  # fmt: skip


def freeze() -> None:
    if FREEZE.exists():
        raise SystemExit("already frozen; a change needs a new, disclosed version")
    FREEZE.parent.mkdir(parents=True, exist_ok=True)
    FREEZE.write_text(json.dumps(record(), indent=1) + "\n", encoding="utf-8", newline="\n")


def committed(path: Path) -> bool:
    name = path.relative_to(ROOT).as_posix()
    shown = subprocess.run(  # noqa: S603 - fixed command
        ["git", "show", f"HEAD:{name}"],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        check=False,
    )
    same = shown.stdout.replace(b"\r\n", b"\n") == path.read_bytes().replace(b"\r\n", b"\n")
    return shown.returncode == 0 and same


def verify_freeze() -> dict[str, Any]:
    """The committed record must still describe the code, the data and the models on disk."""
    frozen: dict[str, Any] = json.loads(FREEZE.read_text(encoding="utf-8"))
    if not committed(FREEZE):
        raise PermissionError("freeze record is not committed")
    now = json.loads(json.dumps(record()))
    if now != frozen:
        raise PermissionError(f"frozen state changed: {[k for k in now if now[k] != frozen[k]]}")
    manifest = iot23.load_manifest()["scenarios"]
    for s in frozen["scenarios"]:
        for role, f in s["files"].items():
            path = iot23.store() / "raw" / s["key"] / manifest[s["key"]]["files"][role]["name"]
            if iot23.file_sha256(path) != f["sha256"]:
                raise PermissionError(f"data file changed: {s['key']}/{role}")
    return frozen


# -------------------------------------------------------------------------------------- evaluation
def usable(key: str) -> list[dict[str, Any]]:
    return [r for r in iot23.load(key) if r["excluded"] is None]


def vector(row: dict[str, Any]) -> WindowVector:
    return WindowVector(0, row["start"], tuple(row["values"]), row["missing"], row["quality"])


def score_family(family: str) -> dict[str, Any]:
    """Own process: load by digest, score every usable window, measure time."""
    book = json.loads(REGISTRY.read_text(encoding="utf-8"))
    begun = time.perf_counter()
    model: Any = experiment.VolumeOnly()
    if family == VOLUME:
        threshold = json.loads(FREEZE.read_text(encoding="utf-8"))["volumeReference"]["threshold"]
    else:
        entry = next(m for m in book["models"] if m["family"] == family)
        model, threshold = artefacts.load(dataset2018.store() / "models", entry)
    load_seconds = time.perf_counter() - begun
    scores, singles, spent, count = {}, [], 0.0, 0
    reasons: dict[str, Any] = {}
    for s in iot23.SCENARIOS:
        rows = usable(s.key)
        matrix = [vector(r).row() for r in rows]
        begun = time.perf_counter()
        values = model.score(matrix)
        spent, count = spent + time.perf_counter() - begun, count + len(matrix)
        scores[s.key] = values
        for row in matrix[:20]:
            begun = time.perf_counter()
            model.score([row])
            singles.append(time.perf_counter() - begun)
        hit = [m for m, v in zip(matrix, values, strict=True) if v is not None and v > threshold]
        if hit:
            reasons[s.key] = experiment.reasons(model, hit, limit=30)
    return {
        "threshold": threshold, "scores": scores, "topReasonOfCandidates": reasons,
        "loadSeconds": round(load_seconds, 3),
        "scoreMicrosecondsPerWindowBatch": round(spent / count * 1e6, 1),
        "scoreMillisecondsSingleWindow": round(statistics.median(singles) * 1e3, 3),
    }  # fmt: skip


def tally(
    rows: Sequence[dict[str, Any]], scores: Sequence[float | None], limit: float
) -> dict[str, dict[str, int]]:
    """Counts per window label: windows, candidates, abstentions."""
    out: dict[str, dict[str, int]] = {}
    for row, score in zip(rows, scores, strict=True):
        cell = out.setdefault(row["label"], {"windows": 0, "candidates": 0, "abstained": 0})
        cell["windows"] += 1
        cell["abstained"] += score is None
        cell["candidates"] += score is not None and score > limit
    return out


def main_detail(row: dict[str, Any]) -> str:
    """The commonest malicious behaviour of a window, in the publisher's words."""
    bad = {k: n for k, n in row["details"].items() if k.startswith("malicious")}
    return max(bad, key=lambda k: (bad[k], k)).partition(":")[2] or "malicious (no detail)"


def generalises(by_scenario: dict[str, dict[str, dict[str, int]]]) -> dict[str, Any]:
    """The reading rule fixed in PROTOCOL. The shares it uses are not printed as rates."""
    rule = PROTOCOL["generalisesHere"]
    kinds = {s.key: s.kind for s in iot23.SCENARIOS}
    found, judged, noisy = [], [], []
    for key, cells in by_scenario.items():
        bad, good = cells.get("malicious"), cells.get("benign")
        if (
            kinds[key] == "malicious"
            and bad
            and bad["windows"] >= rule["minimumMaliciousWindowsInAScenario"]
        ):
            judged.append(key)
            if bad["candidates"] * 2 >= bad["windows"]:
                found.append(key)
        limit = rule["maximumBenignCandidateShareInEachBenignRecording"]
        if kinds[key] == "benign" and good and good["candidates"] > limit * good["windows"]:
            noisy.append(key)
    enough = len(found) >= rule["maliciousScenariosWithAtLeastHalfOfWindowsFound"]
    return {"result": enough and not noisy, "judgedScenarios": judged,
            "halfFoundIn": found, "tooManyBenignCandidatesIn": noisy}  # fmt: skip


def metric_gate(rows: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    count = Counter(r["label"] for part in rows.values() for r in part)
    blockers = ["label_source_rules_on_the_same_recording"]  # the gate asks for "independent"
    if count["malicious"] < METRIC_GATE["min_positive_units"]:
        blockers.append("insufficient_positive_units")
    if count["benign"] < METRIC_GATE["min_negative_units"]:
        blockers.append("insufficient_negative_units")
    return {"status": "NOT_MET", "blockers": blockers, "metrics": dict.fromkeys(WITHHELD),
            "independentCaptures": len(rows)}  # fmt: skip


def side_by_side(rows: Sequence[dict[str, Any]], flagged: Sequence[bool]) -> dict[str, Any]:
    """V1 rules and one model on the same windows; kept apart, never combined into a verdict."""
    out: dict[str, Counter[str]] = {}
    for row, model in zip(rows, flagged, strict=True):
        name = {(1, 1): "both", (1, 0): "onlyV1", (0, 1): "onlyModel", (0, 0): "neither"}[
            (int(bool(row["v1"])), int(model))
        ]
        out.setdefault(row["label"], Counter())[name] += 1
    return {k: dict(v) for k, v in out.items()}


def _band(values: Iterable[float | None]) -> list[float] | None:
    return experiment.quantiles([v for v in values if v is not None])


def stability(rows: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Which features keep their range on another network. Benign windows only decide it."""
    units = experiment.load_units()
    base = [u.sample.vector for u in units if not u.sample.positive]
    attack = [u.sample.vector for u in units if u.sample.positive]
    devices = {s.key: [vector(r) for r in rows[s.key] if r["label"] == "benign"]
               for s in iot23.SCENARIOS if s.kind == "benign"}  # fmt: skip
    bad = [vector(r) for part in rows.values() for r in part if r["label"] == "malicious"]
    shift = {key: separability(base, v) for key, v in devices.items() if v}
    out: dict[str, Any] = {}
    for i, name in enumerate(FEATURES):
        seen = sorted(v.values[i] for v in base if v.values[i] is not None)  # type: ignore[type-var]
        lo, hi = seen[len(seen) // 100], seen[-len(seen) // 100]
        cells = {}
        for key, vectors in devices.items():
            values = [v.values[i] for v in vectors]
            cells[key] = {
                "rankSeparation": shift[key][name]["auc"],
                "missing": values.count(None),
                "outside2018Range": sum(v is not None and not lo <= v <= hi for v in values),  # type: ignore[operator]
                "windows": len(values), "quantiles": _band(values),
            }  # fmt: skip
        sides = [max(c["rankSeparation"], 1 - c["rankSeparation"])
                 for c in cells.values() if c["rankSeparation"] is not None]  # fmt: skip
        gaps = [shift[k][name]["missingShareDifference"] or 0 for k in cells]
        dependent = any(v >= DEPENDENT for v in [*sides, *gaps])
        steady = len(sides) == len(cells) and all(v < STABLE for v in sides)
        out[name] = {
            "class": "network_dependent" if dependent else "stable" if steady else "shifted",
            "benignDevices": cells,
            "benign2018": _band(v.values[i] for v in base),
            "attack2018": _band(v.values[i] for v in attack),
            "maliciousIot23": _band(v.values[i] for v in bad),
            "benignIot23": _band(v.values[i] for part in devices.values() for v in part),
            "missingInMalicious": sum(v.values[i] is None for v in bad),
        }
    return out


def audit(key: str) -> dict[str, Any]:
    rows = iot23.load(key)
    kept = [r for r in rows if r["excluded"] is None]
    return {
        "windows": len(rows), "usable": len(kept),
        "excluded": dict(Counter(r["excluded"] for r in rows if r["excluded"])),
        "labels": dict(Counter(r["label"] for r in kept)),
        "maliciousBy": dict(Counter(main_detail(r) for r in kept if r["label"] == "malicious")),
        "quality": dict(Counter(f for r in kept for f in r["quality"]["flags"])),
        "missingValues": sum(len(r["missing"]) for r in kept),
        "windowsWithMissing": sum(bool(r["missing"]) for r in kept),
        "missingReasons": dict(Counter(w for r in kept for w in r["missing"].values())),
        "bothDirectionsSeen": sum(r["quality"]["bothDirectionsSeen"] for r in kept),
        "maliciousPacketShare": _band(
            r["packetsBy"].get("malicious", 0) / sum(r["packetsBy"].values())
            for r in kept if r["label"] in ("malicious", "mixed")
        ),
        "v1Windows": {
            label: dict(Counter(d for r in kept if r["label"] == label for d in r["v1"]))
            for label in sorted({r["label"] for r in kept})
        },
        "v1AnyDetector": {
            label: sum(bool(r["v1"]) for r in kept if r["label"] == label)
            for label in sorted({r["label"] for r in kept})
        },
    }  # fmt: skip


def run() -> None:
    frozen = verify_freeze()
    store, ram = iot23.store(), iot23.MIN_FREE_RAM
    begin = require(store, ram, iot23.MIN_FREE_DISK)
    rows = {s.key: usable(s.key) for s in iot23.SCENARIOS}
    known = {tuple(u.sample.vector.values) for u in experiment.load_units()}
    out: dict[str, Any] = {
        "schema": "agnobet-ai-01b-v1", "use": "external_evaluation_only", "trained": False,
        "freezeSha256": _digest(FREEZE), "metricGate": metric_gate(rows), "atStart": begin,
        "extraction": json.loads((store / "build.json").read_text(encoding="utf-8")),
        "data": {key: audit(key) for key in rows},
        "vectorsAlsoInTrainingData": sum(
            tuple(r["values"]) in known for part in rows.values() for r in part
        ),
        "models": {},
    }  # fmt: skip
    families = [*(m["family"] for m in frozen["models"]), VOLUME]
    for family in families:
        found, cost = guarded(score_family, family, ram=ram)
        scores, limit = found.pop("scores"), found["threshold"]
        counts = {key: tally(rows[key], scores[key], limit) for key in rows}
        details: dict[str, Counter[str]] = {}
        for key, part in rows.items():
            for row, score in zip(part, scores[key], strict=True):
                if row["label"] == "malicious":
                    cell = details.setdefault(main_detail(row), Counter())
                    cell["windows"] += 1
                    cell["candidates"] += score is not None and score > limit
        flags = {k: [v is not None and v > limit for v in scores[k]] for k in rows}
        out["models"][family] = found | {
            "counts": counts, "generalisesHere": generalises(counts),
            "byBehaviour": {k: dict(v) for k, v in details.items()},
            "scoreQuantiles_5_25_50_75_95": {
                key: {
                    label: _band(v for r, v in zip(rows[key], scores[key], strict=True)
                                 if r["label"] == label)
                    for label in counts[key]
                }
                for key in rows
            },
            "besideV1": {key: side_by_side(rows[key], flags[key]) for key in rows},
            "process": cost,
        }  # fmt: skip
        print(family, out["models"][family]["generalisesHere"], flush=True)
    out["features"] = stability(rows)
    out["atEnd"] = require(store, ram, iot23.MIN_FREE_DISK)
    text = json.dumps(out, indent=1, allow_nan=False) + "\n"
    RESULTS.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    step = {"freeze": freeze, "run": run}.get(" ".join(sys.argv[1:]))
    if step is None:
        raise SystemExit(__doc__)
    step()
