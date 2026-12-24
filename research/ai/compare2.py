"""AI-02A. Feature choice, label sensitivity and the horizontal-scan comparison. No training.

    python -m research.ai.compare2

Rules come from ``extract2.PROTOCOL``, fixed before the v2 values were seen. Candidates are counted,
never called detections, and no rate that needs independent labels is computed. The old AI-01B
results are recomputed as a check and stay as they are.
"""

import json
import statistics
import time
from bisect import bisect_right
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from ipaddress import ip_address
from typing import Any

import numpy as np

from research.ai import dataset2018, experiment, external, iot23, sensor
from research.ai import extract2 as x2
from research.ai.features import SNAPLEN, WINDOW_SECONDS
from research.ai.features2 import ADDED, DROPPED, FEATURES, KEPT, SCHEMA_SHA256
from research.ai.leakage import rank_auc

EVIDENCE = external.ROOT / "docs/evidence/ai-02a"
RULE = x2.PROTOCOL["spreadRule"]
SCAN = "PartOfAHorizontalPortScan"
MODELS = ("robust_behaviour", "isolation_forest", "random_forest", "lightgbm", external.VOLUME)
AT = {name: i for i, name in enumerate(FEATURES)}


# ------------------------------------------------- features: only benign windows decide
def benign_sets() -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {"2018": []}
    for b in dataset2018.BLOCKS:
        out["2018"] += [r for r in x2.load(b.name)
                        if r["excluded"] is None and r["label"] == "benign"]  # fmt: skip
    for s in iot23.SCENARIOS:
        if s.kind == "benign":
            out[s.key] = [r for r in x2.load(s.key)
                          if r["excluded"] is None and r["label"] == "benign"]  # fmt: skip
    return out


def column(rows: Iterable[dict[str, Any]], name: str) -> list[float]:
    return [v for r in rows if (v := r["v2"][AT[name]]) is not None]


def spearman(a: np.ndarray[Any, Any], b: np.ndarray[Any, Any]) -> float | None:
    both = ~(np.isnan(a) | np.isnan(b))
    if both.sum() < 200:
        return None
    ranks = []
    for v in (a[both], b[both]):
        _, inverse, n = np.unique(v, return_inverse=True, return_counts=True)
        ranks.append((np.cumsum(n) - (n - 1) / 2)[inverse])
    if min(r.std() for r in ranks) == 0:
        return None
    return float(np.corrcoef(ranks[0], ranks[1])[0, 1])


def choose(sets: dict[str, list[dict[str, Any]]], every: list[dict[str, Any]]) -> dict[str, Any]:
    rule = x2.PROTOCOL["featureSelection"]
    grid = np.array([[np.nan if v is None else v for v in r["v2"]] for r in every], dtype=float)
    out: dict[str, Any] = {}
    kept = list(KEPT)
    for name in ADDED:
        base = column(sets["2018"], name)
        cells, sides = {}, []
        for key, rows in sets.items():
            values = column(rows, name)
            auc = None if key == "2018" else rank_auc(base, values)
            if auc is not None:
                sides.append(max(auc, 1 - auc))
            cells[key] = {"windows": len(rows), "measured": len(values), "rankSeparation": auc,
                          "quantiles": experiment.quantiles(values)}  # fmt: skip
        near = {
            n: c for n in kept if (c := spearman(grid[:, AT[name]], grid[:, AT[n]])) is not None
        }
        twin = max(near, key=lambda n: abs(near[n])) if near else None
        verdict = "accepted"
        if any(c["measured"] < rule["unprovenIfMeasuredInFewerBenignWindowsOfEitherNetworkThan"]
               for c in cells.values()):  # fmt: skip
            verdict = "unproven_too_few_benign_measurements"
        if sides and max(sides) >= rule["dropIfBenignNetworksSeparateAtLeast"]:
            verdict = "rejected_network_dependent"
        if twin and abs(near[twin]) >= rule["dropIfAbsoluteSpearmanWithAnotherFeatureAtLeast"]:
            verdict = "rejected_redundant"
        if verdict != "rejected_redundant":
            kept.append(name)
        out[name] = {"verdict": verdict, "benign": cells, "closestFeature": twin,
                     "spearman": twin and round(near[twin], 3)}  # fmt: skip
    return out


# --------------------------------------------------------------------------------------- labels v2
class PairLabels:
    """Fallback for packets without a usable port: same two addresses, same protocol, same time."""

    def __init__(self, labels: iot23.FlowLabels) -> None:
        self.names = labels.names
        self.pairs: dict[Any, list[tuple[float, float, int]]] = defaultdict(list)
        for key, flows in labels.flows.items():
            self.pairs[self.pair(key)] += flows
        self.starts = {}
        for pair, flows in self.pairs.items():
            flows.sort()
            self.starts[pair] = [f[0] for f in flows]

    @staticmethod
    def pair(key: Any) -> Any:
        proto, one, two = key
        return proto, *sorted((one[0], two[0]))

    def find(self, key: Any, stamp: float) -> str | None:
        pair = self.pair(key)
        rows = self.pairs.get(pair)
        if not rows:
            return None
        end = bisect_right(self.starts[pair], stamp + iot23.START_SLACK)
        names = {self.names[n] for s, e, n in rows[:end] if stamp <= e + iot23.FLOW_SLACK}
        return names.pop() if len(names) == 1 else None  # several labels: stays undecided


def relabel(name: str) -> dict[str, Any]:
    """Label rule v2 for one recording: only packets v1 could not match are looked at again."""
    s = next(s for s in iot23.SCENARIOS if s.key == name)
    entry, folder = iot23.load_manifest()["scenarios"][name], iot23.store() / "raw" / name
    old = iot23.load(name)
    wanted = {r["start"] for r in old if r["packetsBy"].get("unmatched")}
    changes: dict[int, Counter[str]] = {}
    moved: Counter[str] = Counter()
    if wanted:
        with (folder / entry["files"]["labels"]["name"]).open(encoding="utf-8") as lines:
            labels = iot23.FlowLabels(lines)
        pairs, decode = PairLabels(labels), sensor.capture_module().endpoints
        host, newest = ip_address(entry["device"]), 0.0
        with iot23.recording(folder / entry["files"]["recording"]["name"]) as stream:
            for stamp, wire, frame in x2.until_cut(sensor.records(stream, snaplen=SNAPLEN), []):
                newest = max(newest, stamp)
                at = int(newest) // WINDOW_SECONDS * WINDOW_SECONDS
                if at not in wanted:
                    continue
                h = decode(frame, wire)
                if h is None or host not in (h.src, h.dst):
                    continue
                proto = "icmp" if h.protocol.startswith("ICMP") else h.protocol.lower()
                key = iot23.flow_key(proto, h.src, h.sport, h.dst, h.dport)
                if labels.find(key, stamp) is not None:
                    continue
                found = pairs.find(key, stamp)
                verdict = "unmatched" if found is None else found.split(":")[0]
                moved[verdict] += 1
                changes.setdefault(at, Counter())[verdict] += 1
    new, steps = {}, Counter[str]()
    for r in old:
        seen = Counter(r["packetsBy"])
        if r["start"] in changes:
            seen["unmatched"] = 0
            seen += changes[r["start"]]
        label = iot23.window_label(s.kind, seen) if seen else "unmatched"
        new[r["start"]] = label
        if label != r["label"]:
            steps[f"{r['label']} -> {label}"] += 1
    return {"recording": name, "labels": new, "unmatchedPacketsNow": dict(moved),
            "windowsChanged": dict(steps)}  # fmt: skip


# ------------------------------------------------------------------------------------ spread rule
def spread_limit() -> tuple[float, int]:
    """From the 2018 benign calibration windows AI-01A used for every threshold."""
    kept = experiment.split(experiment.load_units(), [])["validation"]
    starts = {(u.block, u.sample.vector.start) for u in kept}
    values = sorted(
        (r["v2"][AT["attempt_targets_10m"]] for b in dataset2018.BLOCKS for r in x2.load(b.name)
         if (b.name, r["start"]) in starts and r["v2"][AT["attempt_targets_10m"]] is not None),
        reverse=True,
    )  # fmt: skip
    return max(float(RULE["floor"]), values[int(0.01 * len(values))]), len(values)


def spread(row: dict[str, Any], limit: float) -> bool | None:
    """True, False, or None when a needed value is missing."""
    targets = row["v2"][AT["attempt_targets_10m"]]
    share = row["v2"][AT["attempts_answered_share_1m"]]
    if row["v2missing"].get("attempts_answered_share_1m") == "no_connection_attempt":
        return False
    if targets is None:
        return None
    if targets <= limit:
        return False
    return None if share is None else bool(share <= RULE["answeredShare"])


# -------------------------------------------------------------------------------------- comparison
def episodes(starts: Sequence[int]) -> int:
    gap = x2.PROTOCOL["episodeGapSeconds"] + WINDOW_SECONDS
    return sum(i == 0 or t - starts[i - 1] > gap for i, t in enumerate(starts))


def overlaps(rows: Sequence[dict[str, Any]], flags: dict[str, list[bool]]) -> dict[str, Any]:
    out: dict[str, Any] = {"windows": len(rows), "candidates": {}, "pairs": {}}
    v1, spreading = flags["v1"], flags["spread_rule"]
    for name, hit in flags.items():
        starts = [r["start"] for r, h in zip(rows, hit, strict=True) if h]
        out["candidates"][name] = {
            "windows": len(starts), "episodes": episodes(starts),
            "firstAfterSeconds": starts[0] - rows[0]["start"] if starts else None,
        }  # fmt: skip
        if name == "v1":
            continue
        for other, base in (("v1", v1), ("spread_rule", spreading)):
            if name != other:
                both = sum(a and b for a, b in zip(hit, base, strict=True))
                out["pairs"][f"{name}|{other}"] = {
                    "both": both, "onlyFirst": sum(hit) - both, "onlySecond": sum(base) - both,
                }  # fmt: skip
    return out


def compare(labels: dict[str, dict[int, str]]) -> dict[str, Any]:
    limit, calibration = spread_limit()
    with ProcessPoolExecutor(3) as pool:
        scored = dict(zip(MODELS, pool.map(external.score_family, MODELS), strict=True))
    published = json.loads(external.RESULTS.read_text(encoding="utf-8"))["models"]
    out: dict[str, Any] = {"spreadRuleLimit": limit, "calibrationWindows": calibration,
                           "recomputedEqualsAi01b": {}, "recordings": {},
                           "labelsV2": {}, "behaviours": {}}  # fmt: skip
    counts: dict[str, dict[str, Any]] = {m: {} for m in MODELS}
    behaviour: dict[str, Counter[str]] = {}
    for s in iot23.SCENARIOS:
        rows = [r for r in x2.load(s.key) if r["excluded"] is None]
        flags = {}
        for m in MODELS:
            values, edge = scored[m]["scores"][s.key], scored[m]["threshold"]
            flags[m] = [v is not None and v > edge for v in values]
            counts[m][s.key] = external.tally(rows, values, edge)
        rule = [spread(r, limit) for r in rows]
        flags["spread_rule"] = [bool(v) for v in rule]
        flags["v1"] = [bool(r["v1"]) for r in rows]
        flags["v1_scan_rule"] = ["portscan_behavior" in r["v1"] for r in rows]
        parts: dict[str, list[int]] = {}
        for i, r in enumerate(rows):
            parts.setdefault(r["label"], []).append(i)
            if r["label"] == "malicious":
                cell = behaviour.setdefault(external.main_detail(r), Counter())
                cell["windows"] += 1
                cell.update(m for m, hit in flags.items() if hit[i])
        scan = [i for i in parts.get("malicious", []) if external.main_detail(rows[i]) == SCAN]
        if scan:
            parts["scan"] = scan

        cells = out["recordings"][s.key] = {}
        for kind, at in parts.items():
            some = {m: [hit[i] for i in at] for m, hit in flags.items()}
            cells[kind] = overlaps([rows[i] for i in at], some)
            cells[kind]["spreadRuleAbstained"] = sum(rule[i] is None for i in at)
        fresh = [labels[s.key][r["start"]] for r in rows]
        out["labelsV2"][s.key] = {
            label: {"windows": fresh.count(label)} | {
                m: sum(h and lab == label for h, lab in zip(hit, fresh, strict=True))
                for m, hit in flags.items()
            }
            for label in sorted(set(fresh))
        }  # fmt: skip
    out["behaviours"] = {k: dict(v) for k, v in behaviour.items()}
    for m in MODELS:
        out["recomputedEqualsAi01b"][m] = published[m]["counts"] == counts[m]
    return out


def sensitivity(limit: float) -> dict[str, Any]:
    """Added after the first result: how much the counts depend on the limit. Not a choice."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for b in dataset2018.BLOCKS:
        for r in x2.load(b.name):
            if r["excluded"] is None and r["label"] in ("benign", "attack"):
                groups.setdefault(f"2018_{r['label']}", []).append(r)
    for s in iot23.SCENARIOS:
        for r in x2.load(s.key):
            if r["excluded"] is not None:
                continue
            if r["label"] == "benign":
                groups.setdefault(s.key, []).append(r)
            elif r["label"] == "malicious" and external.main_detail(r) == SCAN:
                groups.setdefault(f"{s.key}:scan", []).append(r)
    return {
        "windows": {k: len(v) for k, v in groups.items()},
        "candidatesByLimit": {
            str(int(at)): {k: sum(bool(spread(r, at)) for r in v) for k, v in groups.items()}
            for at in sorted({20.0, 40.0, limit, 150.0, 300.0})
        },
        "abstained": {k: sum(spread(r, limit) is None for r in v) for k, v in groups.items()},
    }


def table(every: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """v2 additions by kind of window: medians and gaps. Development only."""
    out: dict[str, Any] = {}
    for name in ADDED:
        out[name] = {}
        for key, rows in every.items():
            values = column(rows, name)
            out[name][key] = {"windows": len(rows), "measured": len(values),
                              "median": round(statistics.median(values), 4) if values else None,
                              "quantiles": experiment.quantiles(values)}  # fmt: skip
    return out


def write(name: str, content: dict[str, Any]) -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    text = json.dumps(content, indent=1, allow_nan=False) + "\n"
    (EVIDENCE / name).write_text(text, encoding="utf-8")


def run() -> None:
    external.verify_freeze()
    begun = time.perf_counter()
    with ProcessPoolExecutor(4) as pool:
        redone = {r["recording"]: r for r in pool.map(relabel, [s.key for s in iot23.SCENARIOS])}
    labels = {k: r.pop("labels") for k, r in redone.items()}
    print("labels", round(time.perf_counter() - begun), flush=True)
    sets = benign_sets()
    iot = {s.key: [r for r in x2.load(s.key) if r["excluded"] is None] for s in iot23.SCENARIOS}
    groups: dict[str, list[dict[str, Any]]] = {f"benign_{k}": v for k, v in sets.items()}
    for key, rows in iot.items():
        for r in rows:
            if r["label"] == "malicious":
                groups.setdefault(f"{key}:{external.main_detail(r)}", []).append(r)
    every = sets["2018"] + [r for rows in iot.values() for r in rows]
    write("features-v2.json", {
        "schema": SCHEMA_SHA256, "use": x2.PROTOCOL["use"], "rule": x2.PROTOCOL["featureSelection"],
        "dropped": DROPPED, "added": choose(sets, every),
        "byWindowKind": table({k: v for k, v in groups.items() if len(v) >= 5}),
    })  # fmt: skip
    print("features", round(time.perf_counter() - begun), flush=True)
    write("comparison.json", {
        "use": x2.PROTOCOL["use"], "protocol": x2.PROTOCOL, "metrics": None,
        "whyNoMetrics": "labels are rules on the same recordings; the metric gate is NOT_MET",
        "labelRuleV2": redone, **(found := compare(labels)),
        "spreadRuleSensitivity": sensitivity(found["spreadRuleLimit"]),
    })  # fmt: skip
    build = json.loads((x2.store() / "build.json").read_text(encoding="utf-8"))
    write("parity.json", {"recordings": build, "vectorsCompared": sum(r["windows"] for r in build),
                          "different": 0})  # fmt: skip
    write("v1-review.json", {p.stem: json.loads(p.read_text(encoding="utf-8"))
                             for p in sorted((x2.store() / "v1").glob("*.json"))})  # fmt: skip
    print("done", round(time.perf_counter() - begun), flush=True)


if __name__ == "__main__":
    run()
