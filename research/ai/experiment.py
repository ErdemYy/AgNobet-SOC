"""AI-01A. Train and compare the four model families on development data. Research only.

    python -m research.ai.experiment run <results.json> <registry.json>

DESIGN below was fixed before the first fit. Whole attack events are held out, then whole days;
no window is assigned at random. The labels follow a schedule, so ``METRIC_GATE`` is not met and
no rate is written: only counts, score quantiles and technical results. All windows come from one
network on two days, which is not an independent test of anything.
"""

import hashlib
import json
import random
import statistics
import sys
import time
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from research.ai import artefacts, models
from research.ai import dataset2018 as data
from research.ai.features import BASELINE_MAX, FEATURES, SCHEMA, SCHEMA_SHA256, WINDOW_SECONDS
from research.ai.leakage import Sample, separability, split_problems
from research.ai.resources import guarded, peak_rss, require
from research.detection.cic2018_eval import base
from research.detection.flood_benchmark import METRIC_GATE

# DESIGN (before the first fit)
FALSE_ALARM_SHARE = 0.01  # of benign calibration windows
CALIBRATION = 0.2  # first fifth of every training block's benign windows
PURGE_SECONDS = BASELINE_MAX * WINDOW_SECONDS  # longest history one vector can carry
QUIET = {"loic_udp": "quiet_1", "hoic": "quiet_2", "bot_am": "quiet_3", "bot_pm": "quiet_4"}
FOLDS = {
    event: tuple(b.name for b in data.BLOCKS if b.event == event or b.name == quiet)
    for event, quiet in QUIET.items()
} | {
    f"day_{day[5:]}": tuple(b.name for b in data.BLOCKS if b.begin[:10] == day)
    for day in ("2018-02-21", "2018-03-02")
}
# Reported beside the fixed settings. Nothing is chosen from them: four events cannot carry it.
VARIANTS: dict[str, tuple[dict[str, Any], ...]] = {
    "robust_behaviour": ({"top": 1}, {"top": 8}),
    "isolation_forest": ({"max_samples": 1024}, {"n_estimators": 500}),
    "random_forest": ({"min_samples_leaf": 20}, {"max_depth": 6}),
    "lightgbm": ({"num_leaves": 7, "n_estimators": 100}, {"min_child_samples": 100}),
}
APPROVAL = models.TrainingApproval(True, "docs/v2/AI_01A_TRAINING_REPORT.md#onay")
# END DESIGN


@dataclass(frozen=True)
class Unit:
    block: str
    sample: Sample
    outside_attempts: int


def load_units(blocks: Sequence[data.Block] = data.BLOCKS) -> list[Unit]:
    out = []
    for block in blocks:
        rows = data.load(block)
        extra = {r["start"]: r["outsideAttempts"] for r in rows}
        out += [Unit(block.name, s, extra[s.vector.start]) for s in data.samples(block, rows)]
    return out


def split(units: Sequence[Unit], held_out: Sequence[str]) -> dict[str, list[Unit]]:
    """Test: whole blocks. Calibration: early benign windows of the others, purged on both sides."""
    parts: dict[str, list[Unit]] = {"train": [], "validation": [], "test": []}
    for name in dict.fromkeys(u.block for u in units):
        rows = sorted((u for u in units if u.block == name), key=lambda u: u.sample.vector.start)
        if name in held_out:
            parts["test"] += rows
            continue
        benign = [u for u in rows if not u.sample.positive]
        kept = benign[: int(CALIBRATION * len(benign))]
        times = [u.sample.vector.start for u in kept]
        parts["validation"] += kept
        parts["train"] += [
            u for u in rows if all(abs(u.sample.vector.start - t) > PURGE_SECONDS for t in times)
        ]
    return parts


def metric_gate(units: Sequence[Unit]) -> dict[str, Any]:
    """The existing gate, unchanged. Schedule labels can never pass it."""
    positives = sum(bool(u.sample.positive) for u in units)
    blockers = ["label_source_schedule_context"]
    if positives < METRIC_GATE["min_positive_units"]:
        blockers.append("insufficient_positive_units")
    if len(units) - positives < METRIC_GATE["min_negative_units"]:
        blockers.append("insufficient_negative_units")
    if len({u.sample.group for u in units}) < METRIC_GATE["min_independent_captures"]:
        blockers.append("insufficient_independent_captures")
    return {
        "status": "NOT_MET", "blockers": blockers,
        "withheld": ["precision", "recall", "f1", "prAuc", "rocAuc", "falseAlarmRate"],
    }  # fmt: skip


def quantiles(values: Sequence[float]) -> list[float] | None:
    if len(values) < 2:
        return None
    cut = statistics.quantiles(values, n=20, method="inclusive")
    return [round(cut[i], 5) for i in (0, 4, 9, 14, 18)]


def matrix(units: Sequence[Unit]) -> models.Rows:
    return [u.sample.vector.row() for u in units]


class VolumeOnly:
    """Control: packets per second as the score. A model must do more than this."""

    name, supervised = "volume_only", False

    def fit(self, rows: models.Rows, labels: list[int] | None) -> None:
        pass

    def score(self, rows: models.Rows) -> list[float | None]:
        return [None if r[0] != r[0] else r[0] for r in rows]

    def explain(self, row: list[float]) -> list[tuple[str, float]]:
        return [(FEATURES[0], row[0])]


def judge(
    model: models.Model, parts: dict[str, list[Unit]], rows: dict[str, models.Rows]
) -> dict[str, Any]:
    """Counts on the held-out blocks at the point fixed on benign calibration windows."""
    calibration = [r for r, u in zip(rows["validation"], parts["validation"], strict=True)
                   if not u.sample.positive]  # fmt: skip
    threshold = models.operating_point(model, calibration, FALSE_ALARM_SHARE)
    if threshold is None:
        return {"status": "no_operating_point"}
    scores = model.score(rows["test"])
    results = [
        models.outcome(bool(u.sample.positive), v, threshold)
        for u, v in zip(parts["test"], scores, strict=True)
    ]
    by_block: dict[str, Counter[str]] = {}
    for unit, result in zip(parts["test"], results, strict=True):
        by_block.setdefault(unit.block, Counter())[result] += 1
    split_scores: dict[bool, list[float]] = {True: [], False: []}
    for unit, value in zip(parts["test"], scores, strict=True):
        if value is not None:
            split_scores[bool(unit.sample.positive)].append(value)
    return {
        "status": "counted", "threshold": threshold, "counts": dict(Counter(results)),
        "byBlock": {k: dict(v) for k, v in by_block.items()},
        "scoreQuantiles_5_25_50_75_95": {
            "attack": quantiles(split_scores[True]), "benign": quantiles(split_scores[False]),
        },
        "_results": results,
    }  # fmt: skip


def reasons(model: models.Model, rows: models.Rows, limit: int = 60) -> list[tuple[str, int]]:
    """Which feature contributes most, counted over evenly spaced windows."""
    step = max(1, len(rows) // limit)
    return Counter(model.explain(r)[0][0] for r in rows[::step][:limit]).most_common(5)


def one_fit(fold: str, family: str) -> dict[str, Any]:
    """Runs in its own process, so time and memory belong to this family alone."""
    parts = split(load_units(), FOLDS[fold])
    rows = {k: matrix(v) for k, v in parts.items()}
    model = models.build(family)
    before, begun = peak_rss(), time.perf_counter()
    models.fit(model, [u.sample for u in parts["train"]], APPROVAL)
    fit_seconds, after = time.perf_counter() - begun, peak_rss()
    out = judge(model, parts, rows)
    begun = time.perf_counter()
    model.score(rows["test"])
    batch = (time.perf_counter() - begun) / len(rows["test"])
    singles = []
    for row in rows["test"][:30]:
        begun = time.perf_counter()
        model.score([row])
        singles.append(time.perf_counter() - begun)
    results = out.pop("_results", [])
    used = [u for u in parts["train"] if model.supervised or not u.sample.positive]
    picked = {
        label: [r for r, result in zip(rows["test"], results, strict=True) if result == label]
        for label in ("tp", "fp", "fn")
    }
    return out | {
        "trainWindows": len(used),
        "trainAttackWindows": sum(bool(u.sample.positive) for u in used),
        "features": len(FEATURES),
        "fitSeconds": round(fit_seconds, 3),
        "fitPeakRssGrowthMiB": round((after - before) / 2**20, 1),
        "scoreMicrosecondsPerWindowBatch": round(batch * 1e6, 1),
        "scoreMillisecondsSingleWindow": round(statistics.median(singles) * 1e3, 3),
        "topReason": {k: reasons(model, v) for k, v in picked.items() if v},
    }


def side_checks(fold: str) -> dict[str, Any]:
    """Setting variants, a cleaner reference and controls for one fold; counts only."""
    parts = split(load_units(), FOLDS[fold])
    rows = {k: matrix(v) for k, v in parts.items()}
    out: dict[str, Any] = {}

    def run(
        name: str, model: models.Model, train: Sequence[Unit], view: dict[str, models.Rows]
    ) -> None:
        models.fit(model, [u.sample for u in train], APPROVAL)
        found = judge(model, parts, view)
        out[name] = found.get("counts", found["status"])

    for family, changes in VARIANTS.items():
        for change in changes:
            label = ",".join(f"{k}={v}" for k, v in change.items())
            run(f"{family}[{label}]", models.build(family, **change), parts["train"], rows)
    clean = [u for u in parts["train"] if u.outside_attempts == 0]
    for family in ("robust_behaviour", "isolation_forest"):
        run(f"{family}[no_outside_attempts_in_reference]", models.build(family), clean, rows)
    run("control:volume_only", VolumeOnly(), parts["train"], rows)
    # Controls below bypass ``fit`` on purpose: their inputs are not feature vectors.
    mask = {k: [[float(v != v) for v in r] for r in m] for k, m in rows.items()}
    labels = [int(bool(u.sample.positive)) for u in parts["train"]]
    masked = models.build("lightgbm")
    masked.fit(mask["train"], labels)
    out["control:lightgbm_on_missingness_only"] = judge(masked, parts, mask).get("counts")
    random.Random(models.SEED).shuffle(labels)  # noqa: S311 - a control, not a secret
    shuffled = models.build("lightgbm")
    shuffled.fit(rows["train"], labels)
    out["control:lightgbm_on_shuffled_labels"] = judge(shuffled, parts, rows).get("counts")
    return out


def final_fit(family: str, folder: str) -> dict[str, Any]:
    """The registered artefact: every block, minus the calibration windows that set its point."""
    parts = split(load_units(), ())
    model = models.build(family)
    models.fit(model, [u.sample for u in parts["train"]], APPROVAL)
    benign = matrix(parts["validation"])
    threshold = models.operating_point(model, benign, FALSE_ALARM_SHARE)
    if threshold is None:
        raise ValueError("no_operating_point")
    entry = artefacts.save(Path(folder), model, threshold)
    entry |= {"family": family, "activation": artefacts.ACTIVATION}
    probe = matrix(parts["train"])[::7]
    again, same_threshold = artefacts.load(Path(folder), entry)
    scores = model.score(probe)
    if again.score(probe) != scores or same_threshold != threshold:
        raise ValueError("reloaded_model_differs")
    digest = hashlib.sha256(json.dumps(scores).encode()).hexdigest()
    used = [u for u in parts["train"] if model.supervised or not u.sample.positive]
    top = model.importance()[:10] if isinstance(model, models.Estimator) else []
    return entry | {
        "scoresSha256": digest, "threshold": threshold, "trainWindows": len(used),
        "trainAttackWindows": sum(bool(u.sample.positive) for u in used),
        "importance": [[n, round(w, 4)] for n, w in top],
        "topReasonByEvent": {
            event: reasons(model, matrix([
                u for u in parts["train"] if u.sample.positive and u.block.startswith(event)
            ]))
            for event in QUIET
        },
    }  # fmt: skip


def data_report(units: Sequence[Unit]) -> dict[str, Any]:
    benign = {
        day: [u.sample.vector for u in units
              if not u.sample.positive and u.sample.group.endswith(day)]
        for day in ("2018-02-21", "2018-03-02")
    }  # fmt: skip
    shift = separability(*benign.values())
    folds: dict[str, Any] = {}
    for fold, blocks in FOLDS.items():
        parts = split(units, blocks)
        plain: dict[str, Sequence[Sample]] = {k: [u.sample for u in v] for k, v in parts.items()}
        folds[fold] = {
            "testBlocks": blocks,
            "sizes": {
                k: {"attack": sum(bool(u.sample.positive) for u in v),
                    "benign": sum(not u.sample.positive for u in v)}
                for k, v in parts.items()
            },
            "splitProblems": split_problems(plain),
            # The published comparison refuses this data; recorded, not worked around.
            "comparisonInterface": models.compare(
                [], plain, max_false_alarm_share=FALSE_ALARM_SHARE
            ),
            "metricGate": metric_gate(parts["test"]),
        }  # fmt: skip
    return {
        "blocks": {b.name: data.census(b, data.load(b)) for b in data.BLOCKS},
        "folds": folds,
        "benignDayShift": {n: v for n, v in shift.items() if v["review"]},
    }


def provenance() -> list[dict[str, str]]:
    manifest = json.loads((base() / "download-manifest.json").read_text(encoding="utf-8"))
    used = {Path(f).stem for b in data.BLOCKS for f in b.files}
    entries = [*manifest["paket_b"], *manifest["paket_c"]]
    return [
        {"member": e["member"], "deflateSha256": e["sha256"]}
        for e in entries
        if Path(e["compressed_path"]).stem in used
    ]


def run(results: str, registry: str) -> int:
    store, ram = data.store(), data.MIN_FREE_RAM
    out: dict[str, Any] = {
        "schema": "agnobet-ai-01a-v1", "use": "development_only", "features": SCHEMA,
        "featuresSha256": SCHEMA_SHA256, "falseAlarmShare": FALSE_ALARM_SHARE,
        "settings": models.SETTINGS, "atStart": require(store, ram, data.MIN_FREE_DISK),
        "extraction": json.loads((store / "build.json").read_text(encoding="utf-8")),
        "data": data_report(load_units()), "fits": {}, "sideChecks": {},
    }  # fmt: skip
    for fold in FOLDS:
        out["fits"][fold] = {}
        for family in models.SETTINGS:  # one after another, never in parallel
            row, cost = guarded(one_fit, fold, family, ram=ram)
            out["fits"][fold][family] = row | {"process": cost}
            print(fold, family, row.get("counts"), row["fitSeconds"], cost, flush=True)
        out["sideChecks"][fold], cost = guarded(side_checks, fold, ram=ram)
        print(fold, "side checks", cost, flush=True)
    folder, entries = store / "models", []
    for family in models.SETTINGS:
        first, cost = guarded(final_fit, family, str(folder), ram=ram)
        second, _ = guarded(final_fit, family, str(folder), ram=ram)
        entries.append({
            "id": f"agnobet-research-{family.replace('_', '-')}", "version": "ai-01a.1",
            **first, "settings": models.SETTINGS[family],
            "featureContract": {"schema": SCHEMA, "sha256": SCHEMA_SHA256},
            "reproduced": {
                "sameScores": first["scoresSha256"] == second["scoresSha256"],
                "sameFile": first["sha256"] == second["sha256"],
            },
            "process": cost, "researchStatus": "DEVELOPMENT_ONLY",
        })  # fmt: skip
        print(family, first["file"], entries[-1]["reproduced"], flush=True)
    out["atEnd"] = require(store, ram, data.MIN_FREE_DISK)
    book = {
        "schema": "agnobet-research-model-registry-v1",
        "folder": "%LOCALAPPDATA%/AgNobet/ai-research/ai-01a/models",
        "loadedByProduct": False,
        "trainingData": {
            "dataset": "CSE-CIC-IDS2018", "source": data.SOURCE, "use": "development_only",
            "labels": "publisher schedule, cross-checked with published attacker addresses",
            "members": provenance(), "blocks": [b.name for b in data.BLOCKS],
        },
        "approval": APPROVAL.reference, "models": entries,
    }  # fmt: skip
    for path, content in ((results, out), (registry, book)):
        text = json.dumps(content, indent=1, allow_nan=False) + "\n"
        Path(path).write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "run":
        raise SystemExit(__doc__)
    raise SystemExit(run(*sys.argv[2:]))
