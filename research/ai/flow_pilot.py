"""MASTER-06. One registered development experiment on the two approved AIT flow environments.

    python -m research.ai.flow_pilot check       # reads, reconciles and splits; fits nothing
    python -m research.ai.flow_pilot freeze      # once, before any fit
    python -m research.ai.flow_pilot run         # refuses unless the committed plan still holds
    python -m research.ai.flow_pilot synthetic   # invented flows through the same code; no result

FLOW_RESEARCH_ONLY: inputs are flow starts (``flow_contract``), not the product's packet windows.
Labels are the publisher's, so precision, recall, F1 and AUC stay null. No model is loaded by the
product; the product reader refuses these files because their schema digest is another one.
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
from pathlib import Path
from typing import Any

import numpy as np

from research.ai import compare2, external, flow_source, models, treetable
from research.ai.features import WINDOW_SECONDS
from research.ai.flow_contract import LABELS, ORDER, POSITIVE, SCHEMA, SCHEMA_SHA256, SCOPE
from research.ai.flow_source import MEMORY_SECONDS, Counts, Flow, Window
from research.ai.resources import guarded, require
from research.ai.train2 import Statistical, write
from research.detection.flood_benchmark import METRIC_GATE

EVIDENCE = external.ROOT / "docs/evidence/master-06"
FREEZE, RESULTS = EVIDENCE / "flow-experiment.json", EVIDENCE / "flow-results.json"
RUN_ID = "m06-flow-1"
CODE = ("flow_pilot.py", "flow_source.py", "flow_contract.py", "models.py", "compare2.py",
        "train2.py", "treetable.py", "resources.py")  # fmt: skip
PLAN: dict[str, Any] = {
    "runId": RUN_ID,
    "scope": SCOPE,
    "question": "does a model trained on flow starts of one AIT environment find windows of "
    "horizontal host discovery in the other that a plain count of targets misses, without "
    "flagging more benign episodes",
    "use": "development; both environments count as seen from now on",
    "notAsked": "vertical port scans, web scans, DoS, DDoS, real home networks, the packet model",
    "unit": "one device inside the test network and one 10 s window with at least one flow start",
    "target": {
        "positive": "the device starts at least one flow labelled host_discover_local and no flow "
        "of the window has another malicious or unknown label",
        "negative": "every flow of the window has a label that the publisher lists as benign",
        "leftOut": "mixed, unknown, partial and other malicious windows; the last are only counted",
        "notMerged": "host_discover_dmz and service_scan are other questions; they are not added "
        "to reach a sample size",
        "labelConfidence": "publisher; assigned from the attack schedule and end points, not "
        "independent",
    },
    "features": "flow_contract.ORDER in that order; missing stays NaN with its reason",
    "families": ["logistic", "lightgbm"],
    "settings": {
        "logistic": "signed log1p, median and missing flags, standard scaling, L2 with C=1, "
        "balanced classes; all learned on training windows",
        "lightgbm": "models.SETTINGS unchanged",
    },
    "whyATree": "AI-02B rejected two tree models; the diagnosis found one column as good as the "
    "forest. The linear model is the first candidate, the tree the controlled comparison",
    "search": "none",
    "seeds": {"main": models.SEED, "repeat": models.SEED, "other": models.SEED + 1},
    "directions": [["russellmitchell", "fox"], ["fox", "russellmitchell"]],
    "eligible": f"at least {models.MIN_UNITS} training windows per class and calibration windows "
    "(models.MIN_UNITS, unchanged); otherwise that direction is not fitted",
    "calibration": {
        "windows": "first 20% of each training device's benign windows, in time order",
        "purgeSeconds": MEMORY_SECONDS + 2 * WINDOW_SECONDS,
        "threshold": "above the highest calibration score",
        "alsoReported": "the 1% point of AI-02B; it decides nothing",
    },
    "identicalVectors": "a training vector equal to a held-out scan vector is dropped; equal "
    "benign vectors are counted and kept, because quiet windows of counts are equal everywhere",
    "baselines": {
        "start_spread": "more than 86 targets tried in 10 minutes (the frozen limit without its "
        "answer condition, which a flow table cannot give)",
        "one_column": "targets in the window, above the highest calibration value",
        "robust_behaviour": "distance from benign medians, above the highest calibration score; "
        "it abstains where too few features have a scale",
    },
    "notComparable": {
        "v1": "needs packets and answer times",
        "spread_rule": "its answered share is not known at the window's end",
        "ai-02b models": "another schema",
    },
    "controls": ["shuffled training labels", "which values are missing, without the values"],
    "failure": {
        "1": "in an evaluated direction it does not find more scan windows that start_spread "
        "misses than it misses windows that start_spread finds",
        "2": "it flags more held-out benign episodes than start_spread does",
        "3": "of two evaluated directions, the gain of 1 exists in only one",
        "4": "the same family on shuffled labels finds at least half as many scan windows",
        "5": "a repeat with the same seed does not give the same scores",
        "6": "one_column finds at least as many scan windows with no more benign episodes",
    },
    "decision": "any failure: REJECTED. Otherwise INSUFFICIENT_DATA if a direction could not be "
    f"fitted or a test side has fewer than {models.MIN_UNITS} scan windows. Otherwise "
    "RESEARCH_ONLY. No other status is possible in this run",
    "metricGate": METRIC_GATE,
    "withheld": external.WITHHELD,
    "budget": {"fits": "per direction and family: main, repeat, other seed, shuffled, missing",
               "wallMinutes": 60, "ramGiB": 4, "minFreeRamGiB": 1.5, "threads": 4},
    "setAside": flow_source.SET_ASIDE,
}  # fmt: skip
APPROVAL = models.TrainingApproval(True, "docs/v2/MASTER_06_EXPERIMENT_PLAN.md#onay", SCHEMA_SHA256)
SPREAD = ORDER.index("attempt_targets_10m")
TARGETS = ORDER.index("targets")
RAM = int(PLAN["budget"]["minFreeRamGiB"] * 2**30)


def store() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", "")) / "AgNobet/ai-research/ait-netflow-v2"


# ---------------------------------------------------------------------------------------- data
def load(name: str) -> tuple[list[Window], dict[str, Any]]:
    path = store() / "raw" / f"{name}_netflows.zip"
    if flow_source.environment_of(path) != name:
        raise PermissionError("this environment is not approved")
    # Raw bytes: external._digest evens out line endings, which is wrong for a binary file.
    if hashlib.sha256(path.read_bytes()).hexdigest() != flow_source.ARCHIVES[name]:
        raise flow_source.SourceError("archive_digest")
    counts, begun = Counts(), time.perf_counter()
    ordered = flow_source.flows(path, counts)
    read = time.perf_counter() - begun
    rows = list(flow_source.windows(name, ordered, counts))
    if not counts.agrees():
        raise flow_source.SourceError("rows_do_not_add_up")
    return rows, summary(rows, counts, ordered) | {
        "secondsToRead": round(read, 1),
        "featureMsPerWindow": round(
            (time.perf_counter() - begun - read) * 1000 / max(1, len(rows)), 4),
    }  # fmt: skip


def summary(rows: Sequence[Window], counts: Counts, ordered: Sequence[Flow]) -> dict[str, Any]:
    scan = [r for r in rows if r.role == "scan"]
    return {
        "rows": dict(counts.rows),
        "flowsWithoutMonitoredDevice": sum(
            not (f.client_inside or f.server_inside) for f in ordered
        ),
        "flowsByLabelBeforeMerging": dict(counts.labels.most_common()),
        # Every abstained window by an anonymous id: environment, device number, window number.
        "abstained": {
            f"{r.environment}:d{r.device}:w{(r.start - rows[0].start) // WINDOW_SECONDS}": r.role
            for r in rows
            if r.role.startswith("abstain")
        },
        "windows": dict(sorted(counts.windows.items())),
        "devices": len({r.device for r in rows}),
        "scanDevices": len({r.device for r in scan}),
        "scanEpisodes": sum(compare2.episodes(s) for s in by_device(scan).values()),
        "scanSeconds": (max(r.start for r in scan) - min(r.start for r in scan) + WINDOW_SECONDS)
        if scan else 0,
        "observedHours": round((ordered[-1].start - ordered[0].start) / 3600, 2) if ordered else 0,
        "benignWindowsOfScanDevices": sum(
            r.role == "benign" and r.device in {s.device for s in scan} for r in rows),
        "missing": dict(Counter(f"{n}:{why}" for r in rows for n, why in r.missing.items())),
    }  # fmt: skip


def by_device(rows: Sequence[Window]) -> dict[tuple[str, int], list[int]]:
    out: dict[tuple[str, int], list[int]] = defaultdict(list)
    for r in rows:
        out[r.environment, r.device].append(r.start)
    return {k: sorted(v) for k, v in out.items()}


def split(train: Sequence[Window], test: Sequence[Window]) -> dict[str, list[Window]]:
    """One environment whole on each side; calibration and training are purged."""
    parts: dict[str, list[Window]] = {
        "train": [r for r in train if r.role == "scan"], "calibration": [],
        "test": [r for r in test if r.role in ("scan", "benign", "other")],
    }  # fmt: skip
    benign: dict[int, list[Window]] = defaultdict(list)
    for r in train:
        if r.role == "benign":
            benign[r.device].append(r)
    for some in benign.values():
        some.sort(key=lambda r: r.start)
        kept = some[: len(some) // 5]
        parts["calibration"] += kept
        last = kept[-1].start if kept else -math.inf
        purge = PLAN["calibration"]["purgeSeconds"]
        parts["train"] += [r for r in some[len(kept) :] if r.start - last > purge]
    held = {tuple(map(repr, r.row)) for r in parts["test"] if r.role == "scan"}
    kept_rows = [r for r in parts["train"] if tuple(map(repr, r.row)) not in held]
    parts["dropped"] = [r for r in parts["train"] if tuple(map(repr, r.row)) in held]
    parts["train"] = kept_rows
    return parts


def problems(parts: dict[str, list[Window]]) -> list[str]:
    """What blocks a fit. A thin test side does not block it; it limits what may be concluded."""
    out = []
    sides = [{r.environment for r in parts[p]} for p in ("train", "test")]
    if sides[0] & sides[1] or {r.environment for r in parts["calibration"]} & sides[1]:
        out.append("environment_on_both_sides")
    for part, roles in (("train", ("scan", "benign")), ("calibration", ("benign",))):
        for role in roles:
            n = sum(r.role == role for r in parts[part])
            if n < models.MIN_UNITS:
                out.append(f"too_few:{part}:{role}:{n}_of_{models.MIN_UNITS}")
    return out


# --------------------------------------------------------------------------------------- models
class Logistic:
    """Plain linear model with everything it learned in the open, so it can be stored as JSON."""

    def __init__(self, seed: int) -> None:
        self.seed = seed

    def _shape(self, rows: Sequence[Sequence[float]]) -> Any:
        x = np.array(rows, dtype=float)
        x = np.sign(x) * np.log1p(np.abs(x))
        gaps = np.isnan(x)
        return np.hstack([(np.where(gaps, self.mid, x) - self.mean) / self.scale, gaps])

    def fit(self, rows: Sequence[Sequence[float]], labels: Sequence[int]) -> "Logistic":
        from sklearn.linear_model import LogisticRegression

        x = np.array(rows, dtype=float)
        x = np.sign(x) * np.log1p(np.abs(x))
        self.mid = np.array([
            float(np.median(c[~np.isnan(c)])) if (~np.isnan(c)).any() else 0.0 for c in x.T
        ])  # fmt: skip
        full = np.where(np.isnan(x), self.mid, x)
        self.mean, spread = full.mean(axis=0), full.std(axis=0)
        self.scale = np.where(spread > 0, spread, 1.0)
        model = LogisticRegression(
            C=1.0, class_weight="balanced", max_iter=2000, random_state=self.seed
        ).fit(self._shape(rows), np.array(labels))
        self.weights, self.bias = model.coef_[0], float(model.intercept_[0])
        self.converged = int(model.n_iter_[0]) < 2000
        return self

    def score(self, rows: Sequence[Sequence[float]]) -> list[float]:
        z = self._shape(rows) @ self.weights + self.bias
        return [float(v) for v in z]  # log-odds: no two high scores fall together at 1.0

    def table(self) -> dict[str, Any]:
        return {"mid": self.mid.tolist(), "mean": self.mean.tolist(), "scale": self.scale.tolist(),
                "weights": self.weights.tolist(), "bias": self.bias}  # fmt: skip


class Tree:
    def __init__(self, seed: int) -> None:
        self.seed = seed

    def fit(self, rows: Sequence[Sequence[float]], labels: Sequence[int]) -> "Tree":
        built = models.build("lightgbm", random_state=self.seed)
        assert isinstance(built, models.Estimator)  # noqa: S101 - it is
        self.model = built.build()
        self.model.fit(np.array(rows), np.array(labels))
        self.model.n_jobs = 1
        return self

    def score(self, rows: Sequence[Sequence[float]]) -> list[float]:
        return [float(p) for p in self.model.predict_proba(np.array(rows))[:, 1]] if rows else []


def fit(family: str, rows: Any, labels: list[int], seed: int, approval: Any) -> Any:
    if (
        not isinstance(approval, models.TrainingApproval)
        or approval.approved_by_user is not True or not approval.reference
        or approval.schema_sha256 != SCHEMA_SHA256
    ):  # fmt: skip
        raise models.TrainingNotApproved("training needs the user's separate approval")
    kinds: dict[str, Any] = {"logistic": Logistic, "lightgbm": Tree}
    return kinds[family](seed).fit(rows, labels)


# ---------------------------------------------------------------------------------------- counts
def tally(rows: Sequence[Window], flags: Sequence[bool | None]) -> dict[str, Any]:
    """Counts by role. Episodes join flagged windows of one device less than a minute apart."""
    out: dict[str, Any] = {}
    for role in ("scan", "benign", "other"):
        mine = [(r, f) for r, f in zip(rows, flags, strict=True) if r.role == role]
        hit = by_device([r for r, f in mine if f])
        episodes = {k: compare2.episodes(v) for k, v in hit.items()}
        rule = [r.row[SPREAD] > 86 for r, _ in mine]
        out[role] = {
            "windows": len(mine), "flagged": sum(bool(f) for _, f in mine),
            "abstained": sum(f is None for _, f in mine),
            "episodes": sum(episodes.values()), "devicesFlagged": len(episodes),
            "largestDeviceShare": round(max(episodes.values()) / sum(episodes.values()), 3)
            if episodes else None,
            "notByRule": sum(bool(f) and not s for (_, f), s in zip(mine, rule, strict=True)),
            "ruleOnly": sum(not f and s for (_, f), s in zip(mine, rule, strict=True)),
        }  # fmt: skip
    scanners = {r.device for r in rows if r.role == "scan"}
    out["benignOfScanDevice"] = {
        "windows": sum(r.role == "benign" and r.device in scanners for r in rows),
        "flagged": sum(bool(f) and r.role == "benign" and r.device in scanners
                       for r, f in zip(rows, flags, strict=True)),
    }  # fmt: skip
    return out


def above(scores: Sequence[float | None], limit: float) -> list[bool | None]:
    return [None if s is None else s > limit for s in scores]


def latency(score: Any, rows: Sequence[list[float]]) -> dict[str, float]:
    some = rows[:: max(1, len(rows) // 300)][:300]
    took = []
    for row in some:
        begun = time.perf_counter()
        score([row])
        took.append((time.perf_counter() - begun) * 1000)
    took.sort()
    return {"windows": len(took), "threads": 1, "p50Ms": round(statistics.median(took), 4),
            "p95Ms": round(took[int(0.95 * len(took))], 4)}  # fmt: skip


def direction(train: Sequence[Window], test: Sequence[Window], folder: Path | None) -> Any:
    """One registered direction. Returns counts; raises nothing for thin data, but fits nothing."""
    parts = split(train, test)
    out: dict[str, Any] = {
        "sizes": {k: dict(Counter(r.role for r in v)) for k, v in parts.items()},
        "problems": problems(parts), "fitted": False,
    }  # fmt: skip
    known = {tuple(map(repr, r.row)) for r in parts["test"] if r.role == "benign"}
    out["equalBenignVectorsKept"] = sum(
        r.role == "benign" and tuple(map(repr, r.row)) in known for r in parts["train"]
    )
    held = parts["test"]
    out["methods"] = {"start_spread": tally(held, [r.row[SPREAD] > 86 for r in held])}
    if out["problems"]:
        return out
    out["fitted"] = True
    x = {k: [r.row for r in parts[k]] for k in ("train", "calibration", "test")}
    y = [int(r.role == "scan") for r in parts["train"]]
    column = max(r[TARGETS] for r in x["calibration"])
    out["methods"]["one_column"] = tally(held, [r[TARGETS] > column for r in x["test"]])
    normal = Statistical([r for r, label in zip(x["train"], y, strict=True) if not label])
    low = [v for v in normal.score(x["calibration"]) if v is not None]
    out["methods"]["robust_behaviour"] = tally(
        held, above(normal.score(x["test"]), max(low, default=math.inf))
    )
    for key in ("onePercentPoint", "controls", "repeat", "cost", "artefacts", "importance"):
        out[key] = {}
    for family in PLAN["families"]:
        begun = time.perf_counter()
        model = fit(family, x["train"], y, PLAN["seeds"]["main"], APPROVAL)
        seconds = time.perf_counter() - begun
        found, low = model.score(x["test"]), model.score(x["calibration"])
        limit = max(low)
        out["methods"][family] = tally(held, above(found, limit)) | {"threshold": limit}
        point = sorted(low, reverse=True)[int(0.01 * len(low))]
        out["onePercentPoint"][family] = tally(held, above(found, point))
        out["cost"][family] = {"fitSeconds": round(seconds, 3), **latency(model.score, x["test"])}
        again = fit(family, x["train"], y, PLAN["seeds"]["repeat"], APPROVAL).score(x["test"])
        other = fit(family, x["train"], y, PLAN["seeds"]["other"], APPROVAL)
        out["repeat"][family] = {
            "sameScores": again == found,
            "otherSeed": tally(held, above(other.score(x["test"]),
                                           max(other.score(x["calibration"])))),
        }  # fmt: skip
        mixed = list(y)
        random.Random(models.SEED).shuffle(mixed)  # noqa: S311 - a control, not a secret
        control = fit(family, x["train"], mixed, PLAN["seeds"]["main"], APPROVAL)
        out["controls"][f"{family}:shuffled_labels"] = tally(
            held, above(control.score(x["test"]), max(control.score(x["calibration"])))
        )
        blank = {k: [[float(v != v) for v in r] for r in m] for k, m in x.items()}
        gaps = fit(family, blank["train"], y, PLAN["seeds"]["main"], APPROVAL)
        out["controls"][f"{family}:missingness_only"] = tally(
            held, above(gaps.score(blank["test"]), max(gaps.score(blank["calibration"])))
        )
        table, weights = export(family, model, limit)
        out["importance"][family] = weights[:6]
        raw = json.dumps(table, separators=(",", ":"), allow_nan=False).encode()
        digest = hashlib.sha256(raw).hexdigest()
        out["artefacts"][family] = {"sha256": digest, "bytes": len(raw), "schema": SCHEMA}
        if folder is not None:
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"{RUN_ID}-{family}-{digest[:12]}.json"
            if not path.exists():
                path.write_bytes(raw)
    return out


def export(family: str, model: Any, limit: float) -> tuple[dict[str, Any], list[Any]]:
    """Numbers only, for the research folder. The schema digest keeps it out of the product."""
    names = [*ORDER, *(f"missing:{n}" for n in ORDER)]
    if family == "lightgbm":
        table = treetable.export(family, model.model, features=ORDER, schema_sha256=SCHEMA_SHA256,
                                 threshold=limit, version=RUN_ID)  # fmt: skip
        gain = model.model.booster_.feature_importance("gain")
        weights = [(n, float(g / (gain.sum() or 1))) for n, g in zip(ORDER, gain, strict=True)]
    else:
        table = {"kind": "logistic", "scope": SCOPE, "schemaSha256": SCHEMA_SHA256,
                 "features": list(ORDER), "threshold": limit, "version": RUN_ID,
                 **model.table()}  # fmt: skip
        weights = list(zip(names, map(float, model.weights), strict=True))
    weights.sort(key=lambda p: -abs(p[1]))
    return table, [[n, round(w, 4)] for n, w in weights]


# ----------------------------------------------------------------------------------- reading rule
def verdicts(directions: dict[str, Any]) -> dict[str, Any]:
    """PLAN's failure rules, applied without looking at anything else."""
    done = {k: d for k, d in directions.items() if d["fitted"]}
    out = {}
    for family in PLAN["families"]:
        cell = {k: d["methods"][family] for k, d in done.items()}
        gain = {k: c["scan"]["notByRule"] - c["scan"]["ruleOnly"] for k, c in cell.items()}

        def sums(name: str, role: str, key: str, where: str = "methods") -> int:
            return sum(d[where][name][role][key] for d in done.values())

        mine = sums(family, "benign", "episodes")
        found = sums(family, "scan", "flagged")
        failed = [k for k, bad in (
            ("1", any(g <= 0 for g in gain.values())),
            ("2", mine > sums("start_spread", "benign", "episodes")),
            ("3", len(gain) == 2 and sum(g > 0 for g in gain.values()) == 1),
            ("4", 2 * sums(f"{family}:shuffled_labels", "scan", "flagged", "controls")
             >= max(1, found)),
            ("5", not all(d["repeat"][family]["sameScores"] for d in done.values())),
            ("6", sums("one_column", "scan", "flagged") >= found
             and sums("one_column", "benign", "episodes") <= mine),
        ) if bad] if done else []  # fmt: skip
        thin = [f"{k}:not_fitted" for k, d in directions.items() if not d["fitted"]]
        thin += [f"{k}:test_scan_windows_{c['scan']['windows']}_of_{models.MIN_UNITS}"
                 for k, c in cell.items() if c["scan"]["windows"] < models.MIN_UNITS]  # fmt: skip
        out[family] = {
            "gainOverStartSpread": gain, "benignEpisodes": mine,
            "startSpreadBenignEpisodes": sums("start_spread", "benign", "episodes"),
            "failedRules": failed, "tooThin": thin,
            "status": "REJECTED" if failed else "INSUFFICIENT_DATA" if thin else "RESEARCH_ONLY",
        }  # fmt: skip
    return out


# --------------------------------------------------------------------------------------- record
def record() -> dict[str, Any]:
    return {
        "schema": "agnobet-flow-experiment-v1",
        "plan": PLAN,
        "features": {"schema": SCHEMA, "sha256": SCHEMA_SHA256, "order": ORDER},
        "labels": {"positive": POSITIVE, "map": LABELS},
        "data": {"record": flow_source.RECORD, "sha256": flow_source.ARCHIVES},
        "code": {n: _code(Path(__file__).with_name(n)) for n in CODE},
        "approval": APPROVAL.reference,
    }


def _code(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def check() -> None:
    data = {n: load(n) for n in flow_source.ARCHIVES}
    for name, (_, facts) in data.items():
        print(name, json.dumps(facts))
    for a, b in PLAN["directions"]:
        parts = split(data[a][0], data[b][0])
        print(a, "->", b, {k: dict(Counter(r.role for r in v)) for k, v in parts.items()},
              problems(parts))  # fmt: skip


def freeze() -> None:
    if FREEZE.exists():
        raise SystemExit("already frozen; a change needs a new, disclosed version")
    write(FREEZE, record())


def verify() -> None:
    frozen = json.loads(FREEZE.read_text(encoding="utf-8"))
    if not external.committed(FREEZE):
        raise PermissionError("the plan is not committed")
    now = json.loads(json.dumps(record()))
    if now != frozen:
        raise PermissionError(f"frozen state changed: {[k for k in now if now[k] != frozen[k]]}")


def _job(a: str, b: str, folder: str) -> tuple[Any, Any]:
    left, right = load(a), load(b)
    return direction(left[0], right[0], Path(folder)), {a: left[1], b: right[1]}


def run() -> None:
    verify()
    if RESULTS.exists():
        raise SystemExit("already run; a second run would not be the registered one")
    begun, before = time.perf_counter(), require(store(), RAM, 5 * 2**30)
    directions: dict[str, Any] = {}
    data: dict[str, Any] = {}
    for a, b in PLAN["directions"]:
        (result, facts), cost = guarded(_job, a, b, str(store() / "models"), ram=RAM,
                                        max_seconds=1800)  # fmt: skip
        directions[f"{a}->{b}"] = result | {"process": cost}
        data |= facts
        print(a, b, cost, flush=True)
    write(RESULTS, {
        "schema": "agnobet-flow-results-v1", "runId": RUN_ID, "scope": SCOPE,
        "experimentSha256": external._digest(FREEZE), "atStart": before,
        "metrics": dict.fromkeys(external.WITHHELD),
        "whyNoMetrics": "publisher labels, development data, one scanning device and one event per "
        "environment; the metric gate is not met",
        "data": data, "directions": directions, "verdicts": verdicts(directions),
        "productPath": "INCOMPATIBLE", "activation": "BLOCKED",
        "minutes": round((time.perf_counter() - begun) / 60, 2),
    })  # fmt: skip


# ------------------------------------------------------------------------------- invented flows
def invented(environment: str, seed: int, scan_windows: int, hours: int = 3) -> list[Flow]:
    """Ten talkative devices and one that also sweeps addresses. For testing the code path."""
    roll = random.Random(seed)  # noqa: S311 - constructed data
    out = []

    def add(at: float, client: str, server: str, port: int, kind: str) -> None:
        key = ("tcp", client, str(roll.randrange(1024, 65535)), server, str(port))
        out.append(Flow(at, "tcp", client, server, port, key, True, False, kind))

    begin = 1_700_000_000
    for w in range(hours * 360):
        for d in range(11):
            for _ in range(roll.choice((0, 1, 1, 2, 6))):
                add(begin + w * 10 + roll.random() * 10, f"{environment}-{d}",
                    f"peer-{roll.randrange(40)}", roll.choice((80, 443)), "benign")  # fmt: skip
    for w in range(scan_windows):
        for n in range(roll.randrange(20, 60)):
            add(begin + (hours * 180 + w) * 10 + roll.random() * 10, f"{environment}-0",
                f"swept-{w}-{n}", 80, POSITIVE)  # fmt: skip
    return sorted(out, key=lambda f: f.start)


def synthetic() -> dict[str, Any]:
    sides = [list(flow_source.windows(n, invented(n, s, k), Counts()))
             for n, s, k in (("a", 1, 40), ("b", 2, 40), ("c", 3, 5))]  # fmt: skip
    a, b, c = sides
    return {
        "use": "SYNTHETIC: tests the code path; says nothing about detection",
        "directions": {"a->b": direction(a, b, None), "c->a": direction(c, a, None)},
    }


if __name__ == "__main__":
    step: Any = {
        "check": check, "freeze": freeze, "run": run,
        "synthetic": lambda: print(json.dumps(synthetic(), indent=1)),
    }.get(" ".join(sys.argv[1:]))  # fmt: skip
    if step is None:
        raise SystemExit(__doc__)
    step()
