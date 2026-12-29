"""AI-02B. Does a trained model beat the simple spread rule on slow horizontal scans? Development.

    python -m research.ai.train2 check     # reads and splits the real data; fits nothing
    python -m research.ai.train2 freeze    # once, before any fit
    python -m research.ai.train2 run       # refuses unless the committed plan still describes all

The plan, the data digests and this code are frozen in ``preregistration-2.json`` under
``docs/evidence/ai-02b`` and committed before the first fit. Every recording used here was already
looked at in AI-01B and AI-02A, and the spread rule was chosen on it, so nothing below is an
independent result. Rates that need independent labels stay null. No model written here is loaded
by the product.
"""

import hashlib
import json
import math
import os
import random
import statistics
import sys
import time
from collections import Counter, defaultdict
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

from research.ai import compare2, dataset2018, external, iot23, models, treetable, v1on2018
from research.ai import extract2 as x2
from research.ai.features import SCHEMA_SHA256 as V1_SHA256
from research.ai.features2 import FEATURES, SCHEMA, SCHEMA_SHA256, SELECTED
from research.ai.leakage import rank_auc, schema_problems
from research.ai.resources import guarded, peak_rss, require
from research.detection.flood_benchmark import METRIC_GATE

EVIDENCE = external.ROOT / "docs/evidence/ai-02b"
FREEZE, RESULTS = EVIDENCE / "preregistration-2.json", EVIDENCE / "results.json"
CODE = ("train2.py", "treetable.py", "models.py", "compare2.py", "extract2.py", "features.py",
        "features2.py", "fast.py", "leakage.py", "iot23.py", "dataset2018.py",
        "v1on2018.py")  # fmt: skip
PLAN: dict[str, Any] = {
    "question": "does a trained model find held-out slow horizontal scans the frozen rule misses",
    "use": "development; all recordings were inspected in AI-01B and AI-02A",
    "independentOf": "DETECT-02B final-2; no lab profile is read",
    "unit": "one monitored device and one 10 s window (agnobet-live-window-v2)",
    "visibility": "both directions of the device's own traffic, first 128 bytes of each packet",
    "target": {
        "positive": "windows whose commonest malicious flow label is PartOfAHorizontalPortScan",
        "negative": "windows labelled benign in CSE-CIC-IDS2018, Philips Hue and Amazon Echo",
        "leftOut": "every other malicious, mixed, unmatched, partial or warm-up window: not "
        "trained on; other malicious windows are only counted",
        "labelConfidence": "publisher's flow labels and schedule; no independent label",
    },
    "features": "features2.SELECTED in that order; missing stays NaN with its reason",
    "families": ["random_forest", "lightgbm"],
    "notRetrained": {"isolation_forest": "no signal for scans in AI-01B and AI-02A"},
    "settings": "models.SETTINGS unchanged; no hyperparameter search",
    "seeds": {"main": models.SEED, "repeat": models.SEED, "other": models.SEED + 1},
    "folds": {
        "scan": ["hide_and_seek", "muhstik"],
        "benign": ["2018-02-21", "2018-03-02", "hue_bridge", "echo_dot"],
        "rule": "each fold holds out one scan recording and one benign group whole; the three "
        "Mirai scan windows are never trained on",
    },
    "calibration": {
        "windows": "first 20% of each training recording's benign windows, in time order",
        "purgeSeconds": 600,
        "falseAlarmShare": 0.01,
    },
    "identicalVectors": "a training vector that also occurs in the held-out part is dropped",
    "baselines": ["v1_any", "v1_scan_rule", "spread_rule (86 targets, 0.2 answered)",
                  "packet_rate (same calibration)", "robust_behaviour (same calibration)"],
    "controls": ["shuffled training labels", "which values are missing, without the values"],
    "failure": {
        "1": "in either scan recording, summed over its folds, the family does not find more "
        "windows that the spread rule misses than it misses windows that the rule finds",
        "2": "it flags more held-out benign episodes than the spread rule does",
        "3": "the gain of 1 exists in only one of the two scan recordings",
        "4": "the same family on shuffled labels finds at least half as many scan windows",
        "5": "a repeat with the same seed does not give the same scores",
    },
    "selection": "a family that meets any failure rule is out; of several left, the one with the "
    "lower single-window cost; if none is left, the reserved recordings stay unopened",
    "proposedNotApproved": {
        "benignEpisodesPerDeviceDay": 1, "scoreMillisecondsPerWindow": 1, "extraMemoryMiB": 200,
        "note": "from the AI-02B draft; reported beside the results, not used to pass a model",
    },
    "metricGate": METRIC_GATE,
    "withheld": external.WITHHELD,
    "budget": {"wallHours": 2, "ramGiB": 4, "diskGiB": 2, "minFreeRamGiB": 1.5},
    "reserved": iot23.RESERVED,
}  # fmt: skip
SUPERSEDES = {
    "file": "preregistration.json",
    "why": "its run stopped while reading the data, before any fit: V1 had never been computed on "
    "the 2018 blocks. Only that baseline and a check step were added; the plan is unchanged",
}
APPROVAL = models.TrainingApproval(True, "docs/v2/AI_02B_PREREGISTRATION.md#onay", SCHEMA_SHA256)
AT = [FEATURES.index(n) for n in SELECTED]
VERSION = "ai-02b.1"
RAM = int(PLAN["budget"]["minFreeRamGiB"] * 2**30)
# END PLAN


def store() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", "")) / "AgNobet" / "ai-research" / "ai-02b"


# ---------------------------------------------------------------------------------------- data
def group_of(block: dataset2018.Block) -> str:
    return block.begin[:10]


def role(row: dict[str, Any], kind: str) -> str | None:
    """scan | benign | other (counted only) | None (not usable)."""
    if row["excluded"] is not None:
        return None
    if row["label"] == "benign":
        return "benign"
    if kind == "malicious" and row["label"] == "malicious":
        return "scan" if external.main_detail(row) == compare2.SCAN else "other"
    return None


def load() -> list[dict[str, Any]]:
    """Usable windows with their recording and group; addresses and file names stay behind."""
    out = []
    sources = [(b.name, group_of(b), "2018") for b in dataset2018.BLOCKS]
    sources += [(s.key, s.key, s.kind) for s in iot23.SCENARIOS]
    for name, group, kind in sources:
        found, until = v1on2018.load(name) if kind == "2018" else ({}, math.inf)
        for r in x2.load(name):
            what = role(r, kind)
            if what is not None:
                if r["start"] + 10 > until:
                    raise ValueError(f"{name}: V1 did not read a used window")
                v1 = found.get(r["start"], []) if kind == "2018" else r["v1"]
                out.append({
                    "recording": name, "group": group, "role": what, "start": r["start"],
                    "row": [math.nan if r["v2"][i] is None else float(r["v2"][i]) for i in AT],
                    "v1_any": bool(v1), "v1_scan_rule": "portscan_behavior" in v1,
                    "spread_rule": compare2.spread(r, 86.0), "rate": r["values"][0],
                })  # fmt: skip
    return out


def data_digests() -> dict[str, Any]:
    out = {}
    for name in x2.RECORDINGS:
        digest, count = hashlib.sha256(), 0
        for r in x2.load(name):
            digest.update(json.dumps(r, sort_keys=True, separators=(",", ":")).encode())
            count += 1
        out[name] = {"windows": count, "sha256": digest.hexdigest()}
    for b in dataset2018.BLOCKS:
        out[f"v1:{b.name}"] = {"sha256": external._digest(v1on2018.folder() / f"{b.name}.json")}
    return out


def split(
    rows: Sequence[dict[str, Any]], scan: str, benign: str
) -> dict[str, list[dict[str, Any]]]:
    """Whole recordings on one side; calibration and training 10 minutes apart."""
    test = [r for r in rows if (r["role"] == "scan" and r["recording"] in (scan, "mirai"))
            or (r["role"] == "benign" and r["group"] == benign)]  # fmt: skip
    parts: dict[str, list[dict[str, Any]]] = {"train": [], "calibration": [], "test": test}
    share, purge = PLAN["calibration"]["windows"], PLAN["calibration"]["purgeSeconds"]
    assert share.startswith("first 20%")  # noqa: S101 - the number below is the plan's
    by_recording = defaultdict(list)
    for r in rows:
        if r["role"] == "benign" and r["group"] != benign:
            by_recording[r["recording"]].append(r)
    for some in by_recording.values():
        some.sort(key=lambda r: r["start"])
        kept = some[: len(some) // 5]
        parts["calibration"] += kept
        last = kept[-1]["start"] if kept else -math.inf
        parts["train"] += [r for r in some[len(kept) :] if r["start"] - last > purge]
    parts["train"] += [r for r in rows if r["role"] == "scan"
                       and r["recording"] not in (scan, "mirai")]  # fmt: skip
    seen = {tuple(map(repr, r["row"])) for r in [*test, *parts["calibration"]]}
    kept_train = [r for r in parts["train"] if tuple(map(repr, r["row"])) not in seen]
    parts["dropped"] = [{}] * (len(parts["train"]) - len(kept_train))
    parts["train"] = kept_train
    return parts


def problems(parts: dict[str, list[dict[str, Any]]]) -> list[str]:
    out = schema_problems(SELECTED)
    where: dict[str, set[str]] = defaultdict(set)
    for part in ("train", "test"):
        for r in parts[part]:
            where[r["group"]].add(part)
    out += [f"group_on_both_sides:{g}" for g, w in sorted(where.items()) if len(w) > 1]
    for part, kinds in (("train", ("scan", "benign")), ("calibration", ("benign",))):
        for kind in kinds:
            if sum(r["role"] == kind for r in parts[part]) < models.MIN_UNITS:
                out.append(f"too_few:{part}:{kind}")
    return out


# --------------------------------------------------------------------------------------- models
def fit(
    family: str, rows: models.Rows, labels: list[int], seed: int,
    approval: models.TrainingApproval | None,
) -> Any:  # fmt: skip
    """The v2 counterpart of ``models.fit``: the same gate, bound to the v2 schema."""
    if (
        approval is None or approval.approved_by_user is not True or not approval.reference
        or approval.schema_sha256 != SCHEMA_SHA256 or SCHEMA_SHA256 == V1_SHA256
    ):  # fmt: skip
        raise models.TrainingNotApproved("training needs the user's separate approval")
    if family not in PLAN["families"]:
        raise ValueError("family is not in the plan")
    built = models.build(family, random_state=seed)
    assert isinstance(built, models.Estimator)  # noqa: S101 - both families are
    model = built.build()
    model.fit(np.array(rows), np.array(labels))
    model.n_jobs = 1
    return model


def scores(model: Any, rows: models.Rows) -> list[float]:
    return [float(p) for p in model.predict_proba(np.array(rows))[:, 1]] if rows else []


def edge(values: Sequence[float | None]) -> float:
    usable = sorted((v for v in values if v is not None), reverse=True)
    if len(usable) < models.MIN_UNITS:
        raise ValueError("no_operating_point")
    return usable[int(PLAN["calibration"]["falseAlarmShare"] * len(usable))]


class Statistical:
    """AI-01A's robust_behaviour on the v2 columns: mean of the three largest robust distances."""

    def __init__(self, rows: models.Rows) -> None:
        table = np.array(rows)
        self.mid, self.spread = np.full(table.shape[1], np.nan), np.full(table.shape[1], np.nan)
        for i, column in enumerate(table.T):
            seen = column[~np.isnan(column)]
            if len(seen) >= models.MIN_UNITS:
                mid = float(np.median(seen))
                spread = 1.4826 * float(np.median(np.abs(seen - mid)))
                if spread > 0:
                    self.mid[i], self.spread[i] = mid, spread

    def score(self, rows: models.Rows) -> list[float | None]:
        far = np.abs(np.array(rows) - self.mid) / self.spread
        enough = (~np.isnan(far)).sum(axis=1) >= models.SETTINGS["robust_behaviour"]["min_present"]
        top = np.sort(np.where(np.isnan(far), -np.inf, far), axis=1)[:, -3:].mean(axis=1)
        return [float(v) if ok else None for v, ok in zip(top, enough, strict=True)]


def tally(rows: Sequence[dict[str, Any]], flags: Sequence[bool | None]) -> dict[str, Any]:
    """Counts by recording and role. An episode joins windows less than a minute apart."""
    out: dict[str, Any] = {}
    cells = defaultdict(list)
    for r, f in zip(rows, flags, strict=True):
        cells[r["recording"], r["role"]].append((r["start"], f, r["spread_rule"], r["v1_any"]))
    for (recording, what), some in sorted(cells.items()):
        hit = sorted(s for s, f, *_ in some if f)
        out[f"{recording}:{what}"] = {
            "windows": len(some), "flagged": len(hit),
            "abstained": sum(f is None for _, f, *_ in some),
            "episodes": compare2.episodes(hit),
            "notByRule": sum(bool(f) and not s for _, f, s, _ in some),
            "ruleOnly": sum(not f and bool(s) for _, f, s, _ in some),
            "notByV1": sum(bool(f) and not v for _, f, _, v in some),
            "v1Only": sum(not f and v for _, f, _, v in some),
        }  # fmt: skip
    return out


def one_fold(scan: str, benign: str) -> dict[str, Any]:
    every = load()
    parts = split(every, scan, benign)
    wrong = problems(parts)
    if wrong:
        raise ValueError(f"split refused: {wrong}")
    others = [r for r in every if r["role"] == "other" and r["recording"] == scan]
    test = parts["test"] + others
    x = {k: [r["row"] for r in parts[k]] for k in ("train", "calibration")}
    x["test"] = [r["row"] for r in test]
    y = [int(r["role"] == "scan") for r in parts["train"]]
    out: dict[str, Any] = {
        "sizes": {k: dict(Counter(r.get("role", "dropped") for r in v)) for k, v in parts.items()},
        "methods": {}, "controls": {}, "cost": {}, "repeat": {},
    }  # fmt: skip

    def judged(values: Sequence[float | None], limit: float) -> list[bool | None]:
        return [None if v is None else v > limit for v in values]

    for family in PLAN["families"]:
        begun, before = time.perf_counter(), peak_rss()
        model = fit(family, x["train"], y, PLAN["seeds"]["main"], APPROVAL)
        seconds, grown = time.perf_counter() - begun, (peak_rss() - before) / 2**20
        found, limit = scores(model, x["test"]), edge(scores(model, x["calibration"]))
        out["methods"][family] = tally(test, judged(found, limit)) | {"threshold": limit}
        single = []
        for row in x["test"][:: max(1, len(x["test"]) // 40)][:40]:
            t = time.perf_counter()
            scores(model, [row])
            single.append((time.perf_counter() - t) * 1000)
        out["cost"][family] = {
            "fitSeconds": round(seconds, 2), "peakRssGrowthMiB": round(grown, 1),
            "librarySingleWindowMs": round(statistics.median(single), 3),
        }  # fmt: skip
        again = scores(fit(family, x["train"], y, PLAN["seeds"]["repeat"], APPROVAL), x["test"])
        other = fit(family, x["train"], y, PLAN["seeds"]["other"], APPROVAL)
        flags = judged(scores(other, x["test"]), edge(scores(other, x["calibration"])))
        out["repeat"][family] = {
            "sameScores": again == found,
            "largestDifference": max(abs(a - b) for a, b in zip(again, found, strict=True)),
            "otherSeed": tally(test, flags),
        }  # fmt: skip
        mixed = list(y)
        random.Random(models.SEED).shuffle(mixed)  # noqa: S311 - a control, not a secret
        shuffled = fit(family, x["train"], mixed, PLAN["seeds"]["main"], APPROVAL)
        flags = judged(scores(shuffled, x["test"]), edge(scores(shuffled, x["calibration"])))
        out["controls"][f"{family}:shuffled_labels"] = tally(test, flags)
        blank = {k: [[float(v != v) for v in r] for r in m] for k, m in x.items()}
        gaps = fit(family, blank["train"], y, PLAN["seeds"]["main"], APPROVAL)
        flags = judged(scores(gaps, blank["test"]), edge(scores(gaps, blank["calibration"])))
        out["controls"][f"{family}:missingness_only"] = tally(test, flags)
    normal = Statistical([r for r, label in zip(x["train"], y, strict=True) if not label])
    out["methods"]["robust_behaviour"] = tally(
        test, judged(normal.score(x["test"]), edge(normal.score(x["calibration"])))
    )
    out["methods"]["packet_rate"] = tally(
        test, judged([r["rate"] for r in test], edge([r["rate"] for r in parts["calibration"]]))
    )
    for name in ("spread_rule", "v1_any", "v1_scan_rule"):
        out["methods"][name] = tally(test, [r[name] for r in test])
    return out


# ----------------------------------------------------------------------------------- reading rule
def verdicts(folds: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """The failure rules of PLAN, applied without looking at anything else."""

    def total(family: str, cell: str, key: str, what: str = "methods", tail: str = "") -> int:
        return sum(int(f[what][family + tail].get(cell, {}).get(key, 0)) for f in folds.values())

    benign = sorted({c for f in folds.values() for c in f["methods"]["spread_rule"]
                     if c.endswith(":benign")})  # fmt: skip
    out = {}
    for family in PLAN["families"]:
        gain, held = {}, {}
        for scan in PLAN["folds"]["scan"]:
            cell = f"{scan}:scan"
            gain[scan] = total(family, cell, "notByRule") - total(family, cell, "ruleOnly")
            control = total(family, cell, "flagged", "controls", ":shuffled_labels")
            held[scan] = total(family, cell, "flagged"), control
        mine = sum(total(family, c, "episodes") for c in benign)
        rule = sum(total("spread_rule", c, "episodes") for c in benign)
        failed = [k for k, bad in (
            ("1", any(g <= 0 for g in gain.values())),
            ("2", mine > rule),
            ("3", sum(g > 0 for g in gain.values()) == 1),
            ("4", any(control * 2 >= max(1, found) for found, control in held.values())),
            ("5", not all(f["repeat"][family]["sameScores"] for f in folds.values())),
        ) if bad]  # fmt: skip
        out[family] = {
            "windowGainOverRule": gain, "benignEpisodes": mine, "ruleBenignEpisodes": rule,
            "scanWindowsFoundAndOnShuffledLabels": held, "failedRules": failed,
            "status": "REJECTED" if failed else "DEVELOPMENT_CANDIDATE",
        }  # fmt: skip
    return out


def separability(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """How far one value alone, or its absence, tells scan from benign windows."""
    scan = [r["row"] for r in rows if r["role"] == "scan"]
    benign = [r["row"] for r in rows if r["role"] == "benign"]
    out = {}
    for i, name in enumerate(SELECTED):
        a, b = [r[i] for r in scan], [r[i] for r in benign]
        auc = rank_auc([v for v in a if v == v], [v for v in b if v == v])
        gap = abs(sum(v != v for v in a) / len(a) - sum(v != v for v in b) / len(b))
        out[name] = {"auc": auc and round(max(auc, 1 - auc), 4), "missingShareGap": round(gap, 4)}
    return dict(sorted(out.items(), key=lambda p: -(p[1]["auc"] or 0)))


def final_fit(family: str, folder: str) -> dict[str, Any]:
    """One research table from all development recordings; it cannot be judged on any of them."""
    from research.ai.sensor import capture_module

    capture_module()
    from importlib import import_module

    reader = import_module("ai_shadow_models")
    rows = load()
    parts = split(rows, "", "")
    x, y = [r["row"] for r in parts["train"]], [int(r["role"] == "scan") for r in parts["train"]]
    begun = time.perf_counter()
    model = fit(family, x, y, PLAN["seeds"]["main"], APPROVAL)
    seconds = time.perf_counter() - begun
    limit = edge(scores(model, [r["row"] for r in parts["calibration"]]))
    table = treetable.export(family, model, features=SELECTED, schema_sha256=SCHEMA_SHA256,
                             threshold=limit, version=VERSION)  # fmt: skip
    raw = json.dumps(table, separators=(",", ":"), allow_nan=False).encode()
    digest = hashlib.sha256(raw).hexdigest()
    path = Path(folder) / f"{family}-{digest[:12]}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(raw)
    walk = reader.TreeTable(json.loads(raw), schema_sha256=SCHEMA_SHA256, features=FEATURES)
    probe = [r["row"] for r in rows][:: max(1, len(rows) // 4000)]
    library, single, mine = scores(model, probe), [], []
    for row in probe:
        t = time.perf_counter()
        mine.append(walk.score(row))
        single.append((time.perf_counter() - t) * 1000)
    return {
        "file": path.name, "sha256": digest, "bytes": len(raw), "threshold": limit,
        "trees": len(table["trees"]), "nodes": sum(len(t["f"]) for t in table["trees"]),
        "fitSeconds": round(seconds, 2), "trainWindows": dict(Counter(map(str, y))),
        "parity": {"windows": len(probe),
                   "largestDifference": max(abs(a - b) for a, b in zip(library, mine, strict=True)),
                   "sameDecision": all((a > limit) == (b > limit)
                                       for a, b in zip(library, mine, strict=True))},
        "tableMsPerWindow": {"p50": round(statistics.median(single), 4),
                             "p99": round(sorted(single)[int(.99 * len(single))], 4)},
        "importance": [[SELECTED[i], round(float(w), 4)] for i, w in sorted(
            enumerate(_weights(model)), key=lambda p: -p[1])[:8]],
    }  # fmt: skip


def _weights(model: Any) -> Any:
    booster = getattr(model, "booster_", None)
    w = model.feature_importances_ if booster is None else booster.feature_importance("gain")
    return w / w.sum()


# --------------------------------------------------------------------------------------- record
def record() -> dict[str, Any]:
    return {
        "schema": "agnobet-ai-02b-preregistration-v2",
        "supersedes": SUPERSEDES,
        "plan": PLAN,
        "features": {"schema": SCHEMA, "sha256": SCHEMA_SHA256, "count": len(SELECTED),
                     "order": SELECTED},
        "settings": {f: models.SETTINGS[f] for f in PLAN["families"]},
        "data": data_digests(),
        "code": {name: external._digest(Path(__file__).with_name(name)) for name in CODE},
        "approval": APPROVAL.reference,
    }  # fmt: skip


def write(path: Path, content: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=1, allow_nan=False) + "\n", encoding="utf-8",
                    newline="\n")  # fmt: skip


def check() -> None:
    rows = load()
    print(Counter((r["group"], r["role"]) for r in rows))
    for scan in PLAN["folds"]["scan"]:
        for benign in PLAN["folds"]["benign"]:
            parts = split(rows, scan, benign)
            sizes = {k: dict(Counter(r.get("role", "dropped") for r in v))
                     for k, v in parts.items()}  # fmt: skip
            print(scan, benign, sizes, problems(parts))


def freeze() -> None:
    if FREEZE.exists():
        raise SystemExit("already frozen; a change needs a new, disclosed version")
    write(FREEZE, record())


def verify() -> dict[str, Any]:
    frozen: dict[str, Any] = json.loads(FREEZE.read_text(encoding="utf-8"))
    if not external.committed(FREEZE):
        raise PermissionError("the plan is not committed")
    now = json.loads(json.dumps(record()))
    if now != frozen:
        raise PermissionError(f"frozen state changed: {[k for k in now if now[k] != frozen[k]]}")
    return frozen


def run() -> None:
    verify()
    if RESULTS.exists():
        raise SystemExit("already run; a second run would not be the registered one")
    begun, before = time.perf_counter(), require(store(), RAM, 5 * 2**30)
    names = [(s, b) for s in PLAN["folds"]["scan"] for b in PLAN["folds"]["benign"]]

    def one(pair: tuple[str, str]) -> tuple[str, dict[str, Any]]:
        result, cost = guarded(one_fold, *pair, ram=RAM, max_seconds=1800)
        print(*pair, cost["seconds"], cost["peakRssMiB"], flush=True)
        return "|".join(pair), result | {"process": cost}

    with ThreadPoolExecutor(2) as pool:
        folds = dict(pool.map(one, names))
    final = {f: guarded(final_fit, f, str(store() / "models"), ram=RAM)[0]
             for f in PLAN["families"]}  # fmt: skip
    found = verdicts(folds)
    left = [f for f, v in found.items() if v["status"] != "REJECTED"]
    write(RESULTS, {
        "schema": "agnobet-ai-02b-results-v1", "use": "development_only",
        "preregistrationSha256": external._digest(FREEZE), "atStart": before,
        "metrics": dict.fromkeys(external.WITHHELD),
        "whyNoMetrics": "labels are the publisher's, not independent; the metric gate is not met",
        "folds": folds, "verdicts": found,
        "candidate": min(left, key=lambda f: final[f]["tableMsPerWindow"]["p50"], default=None),
        "reservedRecordingsOpened": False,
        "separability": separability(load()),
        "tables": final, "activation": "BLOCKED",
        "minutes": round((time.perf_counter() - begun) / 60, 1),
    })  # fmt: skip


if __name__ == "__main__":
    step: Any = {"check": check, "freeze": freeze, "run": run}.get(" ".join(sys.argv[1:]))
    if step is None:
        raise SystemExit(__doc__)
    step()
