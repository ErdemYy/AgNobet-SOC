"""MASTER-07. Learn one computer's usual traffic and measure how far a window is from it.

    python -m research.ai.deviation plan        write the design (before any window is looked at)
    python -m research.ai.deviation train       fit, export, check and evaluate; needs the design
                                                committed and unchanged

Two methods on the same rows: a median with its absolute deviation, and an isolation forest. Input
order, scaling and the meaning of a missing value come from the product module ``ai_deviation``,
which also computes every score used here; scikit-learn grows the trees and checks the numbers.
Nothing is registered with the product. docs/v2/MASTER_07_EXPERIMENT_PLAN.md explains the design.
"""

import hashlib
import json
import math
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from pathlib import Path
from statistics import median
from typing import Any

from research.ai import deviation_data as data
from research.ai import sensor
from research.ai.features2 import FEATURES, SCHEMA, SCHEMA_SHA256

sensor.capture_module()  # makes the product folder importable
product: Any = import_module("ai_deviation")

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "docs" / "evidence" / "master-07"
PLAN = EVIDENCE / "deviation-plan.json"
ID = "m07-deviation-1"
FOREST = {"n_estimators": 100, "max_samples": 256, "max_features": 1.0, "bootstrap": False}
SEEDS = (20261224, 20261225, 20261226)
TOP, MIN_PRESENT = 3, 10
TRAIN_SHARE, FLAG_SHARE = 0.7, 0.01
MINIMUM = {"train": 720, "calibration": 300, "test": 360}
EPISODE_GAP = 60
TOLERANCE = 1e-9
LIMITS = {
    "devices": 6, "medianShare": 0.02, "worstShare": 0.05, "medianEpisodesPerHour": 2.0,
    "spearman": 0.9, "winShare": 2 / 3, "medianAucGain": 0.02,
}  # fmt: skip
BOT_SCHEDULE = (1499432520, 1499436120)  # 2017-07-07 10:02 to 11:02 at UTC-3
type Rows = list[list[float]]


def plan() -> dict[str, Any]:
    return {
        "schema": "agnobet-deviation-plan-v1", "id": ID, "task": product.TASK,
        "use": "development; seen recordings; no validation",
        "featureSchema": SCHEMA, "featureSchemaSha256": SCHEMA_SHA256,
        "contract": product.CONTRACT, "contractSha256": product.CONTRACT_SHA256,
        "inputs": [list(i) for i in product.INPUTS],
        "groups": {"unit": "device", "devices": list(data.DEVICES), "pooled": False},
        "days": {"trainAndCalibration": "wednesday", "test": "friday"},
        "trainShare": TRAIN_SHARE, "purgeSeconds": product.HISTORY_SECONDS, "minimum": MINIMUM,
        "forest": FOREST, "seeds": list(SEEDS), "robust": {"top": TOP, "minPresent": MIN_PRESENT},
        "threshold": f"score exceeded by at most {FLAG_SHARE} of the calibration windows",
        "episodeGapSeconds": EPISODE_GAP, "scoreTolerance": TOLERANCE, "limits": LIMITS,
        "scheduleContext": {"devices": list(data.SCHEDULED_BOT), "utc": list(BOT_SCHEDULE)},
        "withheld": ["precision", "recall", "f1", "prAuc"],
    }  # fmt: skip


def text(value: Any) -> str:
    return json.dumps(value, indent=1, allow_nan=False) + "\n"


def committed_plan() -> str:
    """The design's digest, only if Git holds exactly what this code says."""
    name = PLAN.relative_to(ROOT).as_posix()
    held = subprocess.run(  # noqa: S603 - fixed program, this repository only
        ["git", "show", f"HEAD:{name}"], cwd=ROOT, capture_output=True, check=False,  # noqa: S607
    ).stdout.replace(b"\r\n", b"\n")  # fmt: skip
    if held != text(plan()).encode():
        raise SystemExit("the committed design is missing or differs from this code; nothing done")
    return hashlib.sha256(held).hexdigest()


# ------------------------------------------------------------------------------------- one device
def judge(rows: Sequence[dict[str, Any]]) -> tuple[list[tuple[int, list[float]]], Counter[str]]:
    """(start, inputs) of the windows that can be judged, and why the others cannot."""
    out, reasons = [], Counter[str]()
    for r in rows:
        named = dict(zip(FEATURES, r["values"], strict=True))
        values, why = product.row(named, r["missing"], r["quality"]["flags"])
        if values is None:
            reasons[why] += 1
        else:
            out.append((r["start"], values))
    return out, reasons


def split(rows: list[tuple[int, Any]]) -> tuple[list[tuple[int, Any]], list[tuple[int, Any]]]:
    """Earlier part and later part, further apart than any input can look back."""
    train = rows[: int(TRAIN_SHARE * len(rows))]
    edge = train[-1][0] + 10 + product.HISTORY_SECONDS if train else 0
    return train, [r for r in rows[len(train) :] if r[0] >= edge]


def operating_point(scores: Sequence[float], share: float = FLAG_SHARE) -> float:
    ranked = sorted(scores, reverse=True)
    return ranked[int(share * len(ranked))]


def episodes(times: Sequence[int]) -> int:
    return sum(i == 0 or t - times[i - 1] > EPISODE_GAP for i, t in enumerate(times))


def auc(own: Sequence[float], other: Sequence[float]) -> float:
    """Chance that another device's window scores higher than an own one; ties count half."""
    ranked = sorted([(v, 0) for v in own] + [(v, 1) for v in other])
    wins, below, i = 0.0, 0, 0
    while i < len(ranked):
        j = i
        while j < len(ranked) and ranked[j][0] == ranked[i][0]:
            j += 1
        mine = sum(1 for _, side in ranked[i:j] if not side)
        wins += (j - i - mine) * (below + mine / 2)
        below += mine
        i = j
    return wins / (len(own) * len(other))


# ---------------------------------------------------------------------------------------- methods
def _head(schema: str, name: str, threshold: float) -> dict[str, Any]:
    return {
        "schema": schema, "id": name, "version": ID, "task": product.TASK,
        "scoreType": product.SCORE_TYPE, "featureSchema": SCHEMA,
        "featureSchemaSha256": SCHEMA_SHA256, "contractSha256": product.CONTRACT_SHA256,
        "features": list(product.NAMES), "threshold": threshold,
    }  # fmt: skip


def fit_robust(rows: Rows, name: str) -> dict[str, Any]:
    centre = {}
    for i, feature in enumerate(product.NAMES):
        seen = [r[i] for r in rows if not math.isnan(r[i])]
        middle = median(seen) if seen else 0.0
        spread = 1.4826 * median(abs(v - middle) for v in seen) if seen else 0.0
        if spread > 0:
            centre[feature] = [middle, spread]
    head = _head(product.ROBUST_SCHEMA, name, 0.0)
    return head | {"top": TOP, "minPresent": MIN_PRESENT, "centre": centre}


def fit_forest(rows: Rows, seed: int) -> Any:
    from sklearn.ensemble import IsolationForest

    return IsolationForest(**FOREST, random_state=seed, n_jobs=1).fit(rows)


def export_forest(model: Any, name: str) -> dict[str, Any]:
    trees = []
    for estimator in model.estimators_:
        t = estimator.tree_
        columns = zip(t.feature.tolist(), t.threshold.tolist(), t.children_left.tolist(),
                      t.children_right.tolist(), t.missing_go_to_left.tolist(),
                      t.n_node_samples.tolist(), strict=True)  # fmt: skip
        nodes = [
            (-1, 0.0, 0, 0, 0, n) if left < 0 else (f, cut, left, right, int(missing), 0)
            for f, cut, left, right, missing, n in columns
        ]
        trees.append(
            {k: list(c) for k, c in zip(product.COLUMNS, zip(*nodes, strict=True), strict=True)}
        )
    head = _head(product.ISOLATION_SCHEMA, name, 1.0)
    return head | {"subsample": int(model.max_samples_), "trees": trees}


def raw(table: dict[str, Any]) -> bytes:
    return json.dumps(table, separators=(",", ":"), allow_nan=False).encode()


def read(blob: bytes) -> Any:
    return product.read_table(blob, schema_sha256=SCHEMA_SHA256)


def largest_gap(table: Any, model: Any, rows: Rows) -> float:
    """Between the product's score and scikit-learn's own, on the same inputs."""
    theirs = (-model.score_samples(rows)).tolist()
    return max(abs(float(table.score(r)) - float(s)) for r, s in zip(rows, theirs, strict=True))


def spearman(a: Sequence[float], b: Sequence[float]) -> float:
    from scipy.stats import spearmanr

    return float(spearmanr(a, b).statistic)


# ------------------------------------------------------------------------------------- evaluation
def summary(
    table: Any, test: list[tuple[int, list[float]]], others: Rows, rows: Sequence[dict[str, Any]]
) -> dict[str, Any]:
    scored = [(start, table.score(values)) for start, values in test]
    usable = [(start, s) for start, s in scored if s is not None]
    hits = [start for start, s in usable if s > table.threshold]
    hours = (rows[-1]["start"] - rows[0]["start"] + 10) / 3600
    elsewhere = [s for r in others if (s := table.score(r)) is not None]
    values = sorted(s for _, s in usable)
    found = episodes(hits)
    return {
        "judged": len(usable), "tooFewInputs": len(scored) - len(usable), "flagged": len(hits),
        "flaggedShare": round(len(hits) / len(usable), 5), "episodes": found,
        "episodesPerHour": round(found / hours, 3),
        "windowsPerEpisode": round(len(hits) / found, 2) if found else None,
        "scores": {q: round(values[min(len(values) - 1, int(p * len(values)))], 5)
                   for q, p in (("p05", 0.05), ("p50", 0.5), ("p95", 0.95), ("max", 1))},
        "aucOwnAgainstOtherDevices": round(auc([s for _, s in usable], elsewhere), 5),
    }  # fmt: skip


def in_schedule(table: Any, test: list[tuple[int, list[float]]]) -> dict[str, Any]:
    out = {}
    lo, hi = BOT_SCHEDULE
    for name, inside in (("inSchedule", True), ("outside", False)):
        scores = [table.score(v) for start, v in test if (lo <= start < hi) == inside]
        kept = [s for s in scores if s is not None]
        hits = sum(s > table.threshold for s in kept)
        out[name] = {"windows": len(kept), "flagged": hits,
                     "share": round(hits / len(kept), 5) if kept else None}  # fmt: skip
    return out


def device(letter: str) -> dict[str, Any]:
    """Fit and measure one device's two models. The other devices appear only as a contrast."""
    first, last = data.load("wednesday", letter), data.load("friday", letter)
    early, why_early = judge(first)
    test, why_test = judge(last)
    train, calibration = split(early)
    span = last[-1]["start"] - last[0]["start"] + 10 if last else 0
    out: dict[str, Any] = {
        "device": letter,
        "windows": {"wednesday": len(first), "friday": len(last), "train": len(train),
                    "calibration": len(calibration), "test": len(test)},
        "abstained": {"wednesday": dict(why_early), "friday": dict(why_test)},
        "fridayCoverage": round(len(last) * 10 / span, 4) if span else 0.0,
        "gapSeconds": calibration[0][0] - train[-1][0] - 10 if train and calibration else None,
    }  # fmt: skip
    short = [k for k, n in MINIMUM.items() if out["windows"][k] < n]
    if short:
        return out | {"status": "INSUFFICIENT_DATA", "tooFew": short}
    others = [v for x in data.DEVICES if x != letter for _, v in judge(data.load("friday", x))[0]]
    rows = [v for _, v in train]
    folder = data.store() / "models"
    out |= {"status": "EVALUATED", "methods": {}, "contrastWindows": len(others)}

    def keep(name: str, table: dict[str, Any]) -> tuple[Any, dict[str, Any]]:
        fitted = read(raw(table))
        scores = [s for _, v in calibration if (s := fitted.score(v)) is not None]
        table["threshold"] = operating_point(scores)
        blob = raw(table)
        digest = hashlib.sha256(blob).hexdigest()
        path = folder / f"{name}-{digest[:12]}.json"
        path.write_bytes(blob)
        about = {"file": path.name, "sha256": digest, "bytes": len(blob),
                 "threshold": table["threshold"]}  # fmt: skip
        return read(blob), about

    begun = time.perf_counter()
    robust, about = keep(f"robust-{letter}", fit_robust(rows, f"robust-{letter}"))
    about["trainSeconds"] = round(time.perf_counter() - begun, 3)
    out["methods"]["robust"] = about | summary(robust, test, others, last)
    kept = []
    for seed in SEEDS:
        begun = time.perf_counter()
        model = fit_forest(rows, seed)
        name = f"isolation-{letter}" + ("" if seed == SEEDS[0] else f"-{seed}")
        table = export_forest(model, name)
        seconds = round(time.perf_counter() - begun, 3)
        fitted = read(raw(table))
        gap = largest_gap(fitted, model, rows + [v for _, v in test])
        if gap > TOLERANCE:
            raise RuntimeError(f"{name}: scores differ from scikit-learn by {gap}")
        kept.append([fitted.score(v) for _, v in test])
        if seed != SEEDS[0]:
            continue
        forest, about = keep(name, table)
        about |= {"trainSeconds": seconds, "largestScoreGap": gap, "seed": seed,
                  "trees": len(table["trees"]), "subsample": table["subsample"],
                  "nodes": sum(len(t["f"]) for t in table["trees"])}  # fmt: skip
        out["methods"]["isolation_forest"] = about | summary(forest, test, others, last)
    agreement = [spearman(kept[0], k) for k in kept[1:]]
    out["methods"]["isolation_forest"]["seedSpearman"] = [round(v, 4) for v in agreement]
    if letter in data.SCHEDULED_BOT:
        out["scheduleContext"] = {
            "robust": in_schedule(robust, test), "isolation_forest": in_schedule(forest, test),
        }  # fmt: skip
    return out


def decide(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The rules of the design, applied as written."""
    done = [r for r in rows if r["status"] == "EVALUATED"]
    out: dict[str, Any] = {"devicesEvaluated": len(done), "K1": len(done) >= LIMITS["devices"]}
    if not out["K1"]:
        return out | {"robust": "INSUFFICIENT_DATA", "isolation_forest": "INSUFFICIENT_DATA"}
    load = {}
    for name in ("robust", "isolation_forest"):
        shares = [r["methods"][name]["flaggedShare"] for r in done]
        hourly = median(r["methods"][name]["episodesPerHour"] for r in done)
        load[name] = (
            median(shares) <= LIMITS["medianShare"]
            and max(shares) <= LIMITS["worstShare"]
            and hourly <= LIMITS["medianEpisodesPerHour"]
        )
        out[f"K2_{name}"] = {
            "met": load[name], "medianShare": median(shares), "worstShare": max(shares),
            "medianEpisodesPerHour": hourly,
        }  # fmt: skip
    worst = min(v for r in done for v in r["methods"]["isolation_forest"]["seedSpearman"])
    out["K3"] = {"met": worst >= LIMITS["spearman"], "worstSpearman": worst}
    gains = [
        r["methods"]["isolation_forest"]["aucOwnAgainstOtherDevices"]
        - r["methods"]["robust"]["aucOwnAgainstOtherDevices"]
        for r in done
    ]
    wins = sum(g > 0 for g in gains)
    better = wins >= LIMITS["winShare"] * len(done) and median(gains) >= LIMITS["medianAucGain"]
    out["K4"] = {"met": better, "wins": wins, "medianAucGain": round(median(gains), 5)}
    out["robust"] = "USABLE_REFERENCE" if load["robust"] else "REJECTED_LOAD"
    if not load["isolation_forest"]:
        out["isolation_forest"] = "REJECTED_LOAD"
    elif not out["K3"]["met"]:
        out["isolation_forest"] = "REJECTED_UNSTABLE"
    else:
        out["isolation_forest"] = "RESEARCH_CANDIDATE" if better else "NO_ADDED_VALUE"
    return out


def train() -> dict[str, Any]:
    digest = committed_plan()
    import sklearn

    (data.store() / "models").mkdir(parents=True, exist_ok=True)
    begun = time.perf_counter()
    with ProcessPoolExecutor(6) as pool:
        rows = list(pool.map(device, data.DEVICES))
    result = {
        "schema": "agnobet-deviation-result-v1", "id": ID, "planSha256": digest,
        "use": "development; seen recordings; no validation",
        "library": {"scikit-learn": sklearn.__version__, "python": sys.version.split()[0]},
        "decision": decide(rows), "devices": rows,
        "precision": None, "recall": None, "f1": None, "prAuc": None,
        "whyNull": "no confirmed labels; the publisher's schedule is context only",
        "activation": {"status": "BLOCKED", "reasons": [
            "trained_on_other_computers", "no_independent_validation", "no_user_approval",
        ]},
        "wallSeconds": round(time.perf_counter() - begun, 1),
    }  # fmt: skip
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "deviation-results.json").write_text(text(result), encoding="utf-8", newline="\n")
    return result


if __name__ == "__main__":
    if sys.argv[1:] == ["plan"]:
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        PLAN.write_text(text(plan()), encoding="utf-8", newline="\n")
    elif sys.argv[1:] == ["train"]:
        print(json.dumps(train()["decision"], indent=1))
    else:
        raise SystemExit(__doc__)
