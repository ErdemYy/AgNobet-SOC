"""Port scans: directions, repeats, and one small pre-registered question. No training.

    python -m research.coverage.scan_rule check     sizes and splits only
    python -m research.coverage.scan_rule freeze    once, then commit the file
    python -m research.coverage.scan_rule run       refuses unless the committed plan still holds

Question from MASTER-06: does "many targets in 10 minutes AND many repeated SYN packets" find more
slow scan windows than the frozen spread rule, without a single flagged episode in normal
recordings? Every recording was inspected before, so the answer is a development result.
"""

import json
import math
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from typing import Any

from research.ai import external, iot23, train2
from research.ai.features2 import SELECTED
from research.coverage import contract as c
from research.detection.release_parity import module

FOLDER = external.ROOT / "docs/evidence/master-final"
FREEZE, RESULTS = FOLDER / "scan-rule-preregistration.json", FOLDER / "scan-rule-results.json"
PLAN: dict[str, Any] = {
    "id": "mf-scan-rule-1",
    "question": "do target count and SYN repeat share together find held-out slow scan windows "
    "that the frozen spread rule misses, with no flagged episode in normal recordings",
    "rule": "attempt_targets_10m > T and syn_repeat_share > R; a missing value means no answer",
    "use": "development; all recordings were inspected in AI-01B, AI-02A, AI-02B and MASTER-06",
    "knownBefore": "each column alone was already counted in MASTER-06 (18 and 234 normal "
    "episodes at the 1% point); the two together were not",
    "training": False,
    "grid": {"T": [5, 10, 20, 40, 86, 150, 300, 600],
             "R": [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]},
    "selection": "per fold, on the fold's development side only: pairs that flag no normal window "
    "there; of these the pair that finds most windows of the other scan recording; ties go to the "
    "larger T, then the larger R; no such pair means the rule stays silent",
    "folds": train2.PLAN["folds"],
    "split": "train2.split unchanged; its calibration and training parts are the development side",
    "comparedOnTheSameWindows": ["spread_rule", "count_only (T, same selection)",
                                 "repeat_only (R, same selection)", "v1_scan_rule"],
    "failure": {
        "1": "one or more flagged episodes in held-out normal recordings",
        "2": "in either scan recording, not more windows gained than lost against spread_rule",
        "3": "in either scan recording, not more windows gained than lost against count_only",
        "4": "the development side of a fold leaves no usable pair",
    },
    "ifItPasses": "DEVELOPMENT_CANDIDATE; still off, and independent data would be needed",
    "separateSource": "flow summaries stay out: there attempt_targets_10m is approximate and "
    "syn_repeat_share has no time (flow_contract.py)",
    "withheld": external.WITHHELD,
    "reservedNotOpened": iot23.RESERVED,
}  # fmt: skip
TARGETS, REPEATS = SELECTED.index("attempt_targets_10m"), SELECTED.index("syn_repeat_share")
CODE = ("research/coverage/scan_rule.py", "research/ai/train2.py", "research/ai/compare2.py",
        "research/ai/features2.py")  # fmt: skip
Limits = tuple[float, float]
SILENT: Limits = (math.inf, math.inf)


def evaluate(targets: float | None, repeats: float | None, limits: Limits) -> bool | None:
    """True, False, or None when a value that is needed was not measured."""
    most, share = limits
    if most > -math.inf:
        if targets is None or targets != targets:
            return None
        if targets <= most:
            return False
    if share == -math.inf:
        return True
    return None if repeats is None or repeats != repeats else repeats > share


# ------------------------------------------------------------------------------ one anonymous table
FIELDS = ("start", "seconds", "source", "attempts", "sawReplies")
ATTEMPT = ("target", "port", "syn", "answered")


def assess_scan(record: Any) -> c.Assessment:
    """Vertical (one target, many ports) or horizontal (one port, many targets)?"""
    row = c.exact(record, FIELDS)
    c.moment(row["start"])
    c.tag(row["source"])
    rule = module("live_ids", None).PortScan
    ports, hosts = defaultdict(set), defaultdict(set)
    answered, syn, places = Counter[tuple[str, int]](), 0, 0
    for raw in row["attempts"]:
        a = c.exact(raw, ATTEMPT)
        target, port = c.tag(a["target"]), c.count(a["port"])
        ports[target].add(port)
        hosts[port].add(target)
        syn += c.count(a["syn"])
        places += 1
        answered[target, port] += c.flag(a["answered"])
    widest = max(map(len, ports.values()), default=0), max(map(len, hosts.values()), default=0)
    values: dict[str, Any] = {
        "attempts": places, "portsOnOneTarget": widest[0], "targetsOnOnePort": widest[1],
        "synRepeatShare": round((syn - places) / syn, 4) if syn >= places > 0 else None,
        "answeredShare": None,
    }  # fmt: skip
    if not places:
        # A flow summary or a UDP-only capture holds no TCP attempt. That is no "0 scans".
        return c.insufficient("port_scan", "tcp_connection_attempts", **values)
    if c.count(row["seconds"]) != rule.seconds:
        return c.insufficient("port_scan", "complete_window", **values)
    if syn < places:
        raise c.InputError("inconsistent_counts")
    if not c.flag(row["sawReplies"]):
        return c.insufficient("port_scan", "reply_direction", **values)
    values["answeredShare"] = share = round(sum(n > 0 for n in answered.values()) / places, 4)
    ways = []
    if widest[0] >= rule.MIN_PORTS:
        ways.append("vertical")
    if widest[1] >= rule.MIN_HOSTS:
        ways.append("horizontal")
    if not ways:
        return c.Assessment("port_scan", "nothing_seen", values=values)
    if share > rule.MAX_PAYLOAD_SHARE:
        return c.Assessment("port_scan", "nothing_seen", ("most_targets_answered",), values=values)
    return c.Assessment("port_scan", "indicator", tuple(ways), values=values)


# --------------------------------------------------------------------------------------- experiment
Row = dict[str, Any]


def flags(rows: Iterable[Row], limits: Limits) -> list[bool | None]:
    return [evaluate(r["row"][TARGETS], r["row"][REPEATS], limits) for r in rows]


def choose(development: Sequence[Row], pairs: Iterable[Limits]) -> tuple[Limits, dict[str, int]]:
    normal = [r for r in development if r["role"] == "benign"]
    scans = [r for r in development if r["role"] == "scan"]
    best, found, usable = SILENT, -1, 0
    for pair in sorted(pairs, reverse=True):  # the larger limits first: a tie keeps them
        if any(flags(normal, pair)):
            continue
        usable += 1
        hits = sum(map(bool, flags(scans, pair)))
        if hits > found:
            best, found = pair, hits
    return best, {"usablePairs": usable, "developmentScanWindows": len(scans),
                  "developmentScanFound": max(0, found), "normalWindows": len(normal)}  # fmt: skip


def grids() -> dict[str, list[Limits]]:
    t, r = PLAN["grid"]["T"], PLAN["grid"]["R"]
    return {
        "both": [(float(a), b) for a in t for b in r],
        "count_only": [(float(a), -math.inf) for a in t],
        "repeat_only": [(-math.inf, b) for b in r],
    }


def against(rows: Sequence[Row], mine: Sequence[Any], other: Sequence[Any]) -> dict[str, int]:
    out = {}
    for scan in PLAN["folds"]["scan"]:
        at = [i for i, r in enumerate(rows) if r["recording"] == scan and r["role"] == "scan"]
        gained = sum(bool(mine[i]) and not other[i] for i in at)
        out[scan] = gained - sum(not mine[i] and bool(other[i]) for i in at)
    return out


def one_fold(every: Sequence[Row], scan: str, benign: str) -> dict[str, Any]:
    parts = train2.split(every, scan, benign)
    wrong = train2.problems(parts)
    if wrong:
        raise ValueError(f"split refused: {wrong}")
    test, development = parts["test"], [*parts["calibration"], *parts["train"]]
    out: dict[str, Any] = {"limits": {}, "selection": {}, "methods": {}}
    made: dict[str, list[Any]] = {}
    for name, pairs in grids().items():
        limits, note = choose(development, pairs)
        made[name] = flags(test, limits)
        out["limits"][name] = [v if math.isfinite(v) else None for v in limits]
        out["selection"][name] = note
    made |= {n: [r[n] for r in test] for n in ("spread_rule", "v1_scan_rule")}
    out["methods"] = {n: train2.tally(test, f) for n, f in made.items()}
    out["gain"] = {n: against(test, made["both"], made[n])[scan]
                   for n in ("spread_rule", "count_only", "repeat_only")}  # fmt: skip
    return out


def verdict(folds: dict[str, Any]) -> dict[str, Any]:
    def normal(name: str, key: str) -> int:
        return sum(v[key] for f in folds.values() for k, v in f["methods"][name].items()
                   if k.endswith(":benign"))  # fmt: skip

    def scans(name: str, key: str) -> dict[str, int]:
        return {s: sum(f["methods"][name][f"{s}:scan"][key] for k, f in folds.items()
                       if k.startswith(s)) for s in PLAN["folds"]["scan"]}  # fmt: skip

    names = ("both", "count_only", "repeat_only", "spread_rule", "v1_scan_rule")
    gain = {o: {s: sum(f["gain"][o] for k, f in folds.items() if k.startswith(s))
                for s in PLAN["folds"]["scan"]}
            for o in ("spread_rule", "count_only", "repeat_only")}  # fmt: skip
    failed = [k for k, bad in (
        ("1", normal("both", "episodes") > 0),
        ("2", min(gain["spread_rule"].values()) <= 0),
        ("3", min(gain["count_only"].values()) <= 0),
        ("4", any(not f["selection"]["both"]["usablePairs"] for f in folds.values())),
    ) if bad]  # fmt: skip
    return {
        "status": "REJECTED" if failed else "DEVELOPMENT_CANDIDATE", "failedRules": failed,
        "gain": gain,
        "methods": {n: {
            "normalWindows": normal(n, "windows"), "normalFlagged": normal(n, "flagged"),
            "normalEpisodes": normal(n, "episodes"), "normalNoAnswer": normal(n, "abstained"),
            "scanWindows": scans(n, "windows"), "scanFound": scans(n, "flagged"),
            "scanNoAnswer": scans(n, "abstained"),
        } for n in names},
    }  # fmt: skip


def record() -> dict[str, Any]:
    return {
        "schema": "agnobet-scan-rule-preregistration-v1", "plan": PLAN,
        "code": {name: external._digest(external.ROOT / name) for name in CODE},
        "data": train2.data_digests(),
    }  # fmt: skip


def check() -> None:
    rows = train2.load()
    for scan in PLAN["folds"]["scan"]:
        for benign in PLAN["folds"]["benign"]:
            parts = train2.split(rows, scan, benign)
            print(scan, benign, {k: len(v) for k, v in parts.items()}, train2.problems(parts))


def freeze() -> None:
    if FREEZE.exists():
        raise SystemExit("already frozen; a change needs a new, disclosed version")
    train2.write(FREEZE, record())


def run() -> None:
    if not external.committed(FREEZE):
        raise PermissionError("the plan is not committed")
    frozen = json.loads(FREEZE.read_text(encoding="utf-8"))
    if json.loads(json.dumps(record())) != frozen:
        raise PermissionError("the plan, the code or the data changed after the freeze")
    if RESULTS.exists():
        raise SystemExit("already run; a second run would not be the registered one")
    rows = train2.load()
    folds = {f"{s}|{b}": one_fold(rows, s, b)
             for s in PLAN["folds"]["scan"] for b in PLAN["folds"]["benign"]}  # fmt: skip
    found = verdict(folds)
    train2.write(RESULTS, {
        "schema": "agnobet-scan-rule-results-v1", "use": "development_only",
        "preregistrationSha256": external._digest(FREEZE), "verdict": found, "folds": folds,
        "metrics": dict.fromkeys(external.WITHHELD),
        "whyNoMetrics": "labels are the publisher's, not independent; the metric gate is not met",
        "reservedRecordingsOpened": False, "activation": "BLOCKED",
    })  # fmt: skip
    print(json.dumps(found, indent=1))


if __name__ == "__main__":
    step: Any = {"check": check, "freeze": freeze, "run": run}.get(" ".join(sys.argv[1:]))
    if step is None:
        raise SystemExit(__doc__)
    step()
