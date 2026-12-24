"""MASTER-06. Why were the two AI-02B models rejected? Diagnosis on inspected development data.

    python -m research.ai.rootcause <new output.json>

The AI-02B verdict is not reopened: its results file is only read, and nothing here can pass a
model. The recorded verdicts are computed again from the recorded counts. Then the same models are
fitted again with the same rows, settings and seed; only if they give the recorded counts is one
condition changed at a time (the operating point, or where it was calibrated). Counts only, by
recording; no address, time or row leaves this module.
"""

import json
import math
import sys
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from statistics import median
from typing import Any

from research.ai import compare2, train2
from research.ai.features import FLOW_TTL_SECONDS, WINDOW_SECONDS
from research.ai.features2 import CONTACT_TTL, LONG, SELECTED
from research.ai.leakage import rank_auc

Row = dict[str, Any]
SIMPLE = ("attempt_targets_10m", "syn_repeat_share")  # one column, calibrated like the models


# ------------------------------------------------------------------------- from the recorded file
def verdict_check(results: dict[str, Any]) -> dict[str, Any]:
    """Expected and observed value of every rule, and whether the recorded verdict follows."""
    again = train2.verdicts(results["folds"])
    out = {}
    for family, v in again.items():
        held = v["scanWindowsFoundAndOnShuffledLabels"]
        out[family] = {
            "sameAsRecorded": json.loads(json.dumps(v)) == results["verdicts"][family],
            "status": v["status"],
            "rules": {
                "1": {"required": "gain > 0 in both", "observed": v["windowGainOverRule"]},
                "2": {"required": f"benign episodes <= {v['ruleBenignEpisodes']}",
                      "observed": v["benignEpisodes"],
                      "difference": v["benignEpisodes"] - v["ruleBenignEpisodes"]},
                "3": {"required": "gain not in one recording only",
                      "observed": sum(g > 0 for g in v["windowGainOverRule"].values())},
                "4": {"required": "shuffled labels find less than half", "observed": held},
                "5": {"required": "same scores on repeat", "observed": "5" not in v["failedRules"]},
            },
            "failedRules": v["failedRules"],
        }  # fmt: skip
    return out


def contributions(results: dict[str, Any], method: str) -> dict[str, Any]:
    """Which recordings and folds make up the benign episodes of one method."""
    cells, windows, flagged = Counter[str](), Counter[str](), Counter[str]()
    folds = Counter[str]()
    for name, fold in results["folds"].items():
        for cell, c in fold["methods"][method].items():
            recording, _, role = cell.partition(":")  # beside the cells stands the threshold
            if role == "benign":
                cells[recording] += c["episodes"]
                windows[recording] += c["windows"]
                flagged[recording] += c["flagged"]
                folds[name] += c["episodes"]
    total = sum(cells.values())
    top = cells.most_common(1)[0] if total else (None, 0)
    return {
        "episodes": total,
        "byRecording": {k: {"episodes": n, "flagged": flagged[k], "windows": windows[k]}
                        for k, n in cells.most_common()},
        "byFold": dict(folds),
        "largest": top[0], "largestShare": round(top[1] / total, 3) if total else None,
        "episodesWithoutLargest": total - top[1],
        "flaggedShare": round(sum(flagged.values()) / sum(windows.values()), 4),
    }  # fmt: skip


# --------------------------------------------------------------------- from the data, without a fit
def structure(rows: Sequence[Row]) -> dict[str, Any]:
    roles: dict[str, Counter[str]] = defaultdict(Counter)
    starts: dict[tuple[str, str], list[int]] = defaultdict(list)
    vectors: dict[str, set[Any]] = defaultdict(set)
    for r in rows:
        roles[r["recording"]][r["role"]] += 1
        starts[r["recording"], r["role"]].append(r["start"])
        vectors[r["recording"]].add(tuple(map(repr, r["row"])))
    both = sorted(k for k, c in roles.items() if c["scan"] and c["benign"])
    where: Counter[Any] = Counter(v for some in vectors.values() for v in some)
    return {
        "recordings": {
            k: {**c, "hours": round(sum(c.values()) * WINDOW_SECONDS / 3600, 2),
                "distinctVectors": len(vectors[k]),
                "scanEpisodes": compare2.episodes(sorted(starts[k, "scan"]))}
            for k, c in sorted(roles.items())
        },
        "recordingsWithBothClasses": both,
        "scanRecordings": sorted(k for k, c in roles.items() if c["scan"]),
        "vectorsInSeveralRecordings": sum(n > 1 for n in where.values()),
    }  # fmt: skip


def identity(rows: Sequence[Row]) -> dict[str, Any]:
    """Do the inputs tell benign environments apart as well as they tell scans from benign?"""
    benign: dict[str, list[list[float]]] = defaultdict(list)
    for r in rows:
        if r["role"] == "benign":
            benign[r["group"]].append(r["row"])
    out = {}
    for group, mine in sorted(benign.items()):
        others = [v for g, some in benign.items() if g != group for v in some]
        best = []
        for i, name in enumerate(SELECTED):
            auc = rank_auc([v[i] for v in mine if v[i] == v[i]],
                           [v[i] for v in others if v[i] == v[i]])  # fmt: skip
            if auc is not None:
                best.append((round(max(auc, 1 - auc), 4), name))
        best.sort(reverse=True)
        out[group] = {"best": best[:3], "columnsAbove0.9": sum(a >= 0.9 for a, _ in best)}
    return out


def horizons() -> dict[str, Any]:
    """The longest memory behind a value against the gap between calibration and training."""
    purge = train2.PLAN["calibration"]["purgeSeconds"]
    memory = {
        "windowed features": LONG * WINDOW_SECONDS,
        "flow table": FLOW_TTL_SECONDS,
        "contact_interval_cv_min": CONTACT_TTL // 10**6,
    }
    return {
        "purgeSeconds": purge, "memorySeconds": memory,
        "longerThanPurge": sorted(k for k, v in memory.items() if v > purge),
        "touches": "calibration and training windows of the same benign recording; the held-out "
        "side consists of other recordings",
    }  # fmt: skip


# ------------------------------------------------------------------- the same fit, one change each
def benign_counts(test: Sequence[Row], flags: Sequence[bool]) -> dict[str, Any]:
    cells = train2.tally(test, flags)
    benign = {k: v for k, v in cells.items() if k.endswith(":benign")}
    scan = {k: v for k, v in cells.items() if k.endswith(":scan") and not k.startswith("mirai")}
    return {
        "benignWindows": sum(v["windows"] for v in benign.values()),
        "benignFlagged": sum(v["flagged"] for v in benign.values()),
        "benignEpisodes": sum(v["episodes"] for v in benign.values()),
        "scanFound": sum(v["flagged"] for v in scan.values()),
        "scanWindows": sum(v["windows"] for v in scan.values()),
        "gain": sum(v["notByRule"] - v["ruleOnly"] for v in scan.values()),
    }


def own_calibration(test: Sequence[Row], scores: Sequence[float]) -> list[bool]:
    """If the held-out benign recordings had set their own operating point. Diagnosis only: their
    first fifth is used for the threshold and is never flagged."""
    limits: dict[str, float] = {}
    first: dict[str, int] = {}
    by: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for r, s in zip(test, scores, strict=True):
        if r["role"] == "benign":
            by[r["recording"]].append((r["start"], s))
    for name, some in by.items():
        some.sort()
        kept = some[: len(some) // 5]
        limits[name], first[name] = train2.edge([s for _, s in kept]), kept[-1][0]
    top = max(limits.values())
    return [
        s > limits.get(r["recording"], top) and r["start"] > first.get(r["recording"], -1)
        for r, s in zip(test, scores, strict=True)
    ]


def medians(rows: Sequence[Row], flags: Sequence[bool], recording: str) -> dict[str, Any] | None:
    """The columns in which one recording's flagged benign windows differ most from the rest."""
    mine = [(r["row"], f) for r, f in zip(rows, flags, strict=True)
            if r["recording"] == recording and r["role"] == "benign"]  # fmt: skip
    hit, rest = [v for v, f in mine if f], [v for v, f in mine if not f]
    if len(hit) < 5 or len(rest) < 5:
        return None
    found = []
    for i, name in enumerate(SELECTED):
        a, b = [v[i] for v in hit if v[i] == v[i]], [v[i] for v in rest if v[i] == v[i]]
        auc = rank_auc(a, b)
        if auc is not None and len(a) >= 5:
            found.append((round(max(auc, 1 - auc), 3), name, round(median(a), 3),
                          round(median(b), 3)))  # fmt: skip
    found.sort(reverse=True)
    return {"flagged": len(hit), "rest": len(rest),
            "columns": [{"name": n, "auc": a, "medianFlagged": x, "medianRest": y}
                        for a, n, x, y in found[:4]]}  # fmt: skip


def one_fold(every: Sequence[Row], recorded: dict[str, Any], scan: str, benign: str) -> Any:
    parts = train2.split(every, scan, benign)
    if train2.problems(parts):
        raise ValueError("split_refused")
    test, cal = parts["test"], parts["calibration"]
    x = {k: [r["row"] for r in parts[k]] for k in ("train", "calibration", "test")}
    y = [int(r["role"] == "scan") for r in parts["train"]]
    out: dict[str, Any] = {"calibrationWindows": len(cal)}
    for family in train2.PLAN["families"]:
        model = train2.fit(family, x["train"], y, train2.PLAN["seeds"]["main"], train2.APPROVAL)
        found, low = train2.scores(model, x["test"]), train2.scores(model, x["calibration"])
        limit = train2.edge(low)
        flags = [s > limit for s in found]
        same = all(
            {k: v for k, v in recorded["methods"][family][cell].items()} == counts
            for cell, counts in train2.tally(test, flags).items()
        )
        out[family] = {
            "sameCountsAsRecorded": same,
            "recordedPoint": benign_counts(test, flags),
            "noFalseAlarmInCalibration": benign_counts(test, [s > max(low) for s in found]),
            "ownCalibration": benign_counts(test, own_calibration(test, found)),
            "scoreAtLeastHalf": benign_counts(test, [s >= 0.5 for s in found]),
            "flaggedBenign": {k: v for k in sorted({r["recording"] for r in test})
                              if (v := medians(test, flags, k))},
        }  # fmt: skip
    for name in SIMPLE:
        i = SELECTED.index(name)
        low = [r[i] if r[i] == r[i] else -math.inf for r in x["calibration"]]
        now = [r[i] if r[i] == r[i] else -math.inf for r in x["test"]]
        out[name] = {
            "sameOperatingPoint": benign_counts(test, [v > train2.edge(low) for v in now]),
            "noFalseAlarmInCalibration": benign_counts(test, [v > max(low) for v in now]),
        }
    return out


def total(folds: dict[str, Any], who: str, how: str) -> dict[str, int]:
    keys = ("benignWindows", "benignFlagged", "benignEpisodes", "scanFound", "scanWindows", "gain")
    out = {k: sum(f[who][how][k] for f in folds.values()) for k in keys}
    for scan in train2.PLAN["folds"]["scan"]:
        out[f"gain:{scan}"] = sum(
            f[who][how]["gain"] for n, f in folds.items() if n.startswith(scan)
        )
    return out


def main() -> int:
    path = Path(sys.argv[1])
    if path.exists():
        raise SystemExit("the output must be new")
    results = json.loads(train2.RESULTS.read_text(encoding="utf-8"))
    rows = train2.load()
    ways = ("recordedPoint", "noFalseAlarmInCalibration", "ownCalibration", "scoreAtLeastHalf")
    out: dict[str, Any] = {
        "schema": "agnobet-ai-02b-rootcause-v1",
        "use": "diagnosis on inspected development data; the AI-02B verdict stands",
        "verdicts": verdict_check(results),
        "benignEpisodes": {m: contributions(results, m) for m in (
            "random_forest", "lightgbm", "robust_behaviour", "packet_rate", "spread_rule")},
        "structure": structure(rows),
        "benignEnvironments": identity(rows),
        "horizons": horizons(),
    }  # fmt: skip
    folds = {}
    for name, recorded in results["folds"].items():
        folds[name] = one_fold(rows, recorded, *name.split("|"))
        print(name, "done", flush=True)
    out["changes"] = {
        f: {w: total(folds, f, w) for w in ways} for f in train2.PLAN["families"]
    } | {n: {w: total(folds, n, w) for w in ("sameOperatingPoint", "noFalseAlarmInCalibration")}
         for n in SIMPLE}  # fmt: skip
    out["folds"] = folds
    path.write_text(json.dumps(out, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
