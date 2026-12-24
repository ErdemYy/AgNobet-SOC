"""AI-02C. What must hold before a reserved recording is opened, and what may be said afterwards.

Nothing here reads a recording. ``may_open`` answers whether the single evaluation is allowed;
``judge`` turns windows that were scored once into counts, and into rates only behind the
project's unchanged metric gate. Tested on invented windows only.
"""

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from research.ai.compare2 import episodes
from research.ai.external import WITHHELD
from research.ai.leakage import rank_auc
from research.detection.flood_benchmark import METRIC_GATE

DECIDED = ("positive", "negative")


@dataclass(frozen=True)
class Permission:
    """One decision of the user about one recording. Never filled in by this project's code."""

    recording: str
    approved_by_user: bool = False
    reference: str = ""  # where the user's decision is recorded
    usage_right: str = ""  # licence or written permission for this recording
    budget: str = ""  # download, disk and time limits the user accepted
    candidate_sha256: str = ""  # the one frozen model or rule
    candidate_committed: bool = False


def may_open(recording: str, given: Permission | None, results_exist: bool) -> list[str]:
    """Every reason against opening; an empty list is the only yes."""
    if given is None:
        return ["no_permission"]
    checks = {
        "other_recording": given.recording != recording,
        "not_approved_by_user": given.approved_by_user is not True or not given.reference,
        "usage_right_not_recorded": not given.usage_right,
        "budget_not_recorded": not given.budget,
        "candidate_not_frozen": len(given.candidate_sha256) != 64 or not given.candidate_committed,
        "already_evaluated_once": results_exist,
    }
    return [name for name, bad in checks.items() if bad]


@dataclass(frozen=True)
class Scored:
    """One 10 s window after the single evaluation."""

    recording: str
    group: str  # capture and device: the unit of independence
    start: int
    truth: str  # positive | negative | uncertain
    label_source: str  # independent | publisher | schedule
    candidate: bool | None  # None: abstained
    v1: bool
    score: float | None = None


def _cell(rows: Sequence[Scored]) -> dict[str, Any]:
    ordered = sorted(rows, key=lambda r: r.start)
    pairs = Counter((bool(r.candidate), r.v1) for r in ordered)
    return {
        "windows": len(rows),
        "evaluable": sum(r.truth in DECIDED for r in rows),
        "uncertainLabel": sum(r.truth not in DECIDED for r in rows),
        "abstained": sum(r.candidate is None for r in rows),
        "candidateOnly": pairs[True, False], "v1Only": pairs[False, True],
        "both": pairs[True, True],
        "events": {
            "candidate": episodes([r.start for r in ordered if r.candidate]),
            "v1": episodes([r.start for r in ordered if r.v1]),
        },
        # Not "false alarms": nobody has confirmed what these windows were.
        "flaggedWithNegativeLabel": sum(bool(r.candidate) and r.truth == "negative" for r in rows),
    }  # fmt: skip


def gate(rows: Sequence[Scored]) -> list[str]:
    used = [r for r in rows if r.truth in DECIDED]
    count = Counter(r.truth for r in used)
    checks = {
        "label_source_not_independent":
            any(r.label_source != METRIC_GATE["label_source"] for r in used) or not used,
        "insufficient_positive_units": count["positive"] < METRIC_GATE["min_positive_units"],
        "insufficient_negative_units": count["negative"] < METRIC_GATE["min_negative_units"],
        "insufficient_independent_captures":
            len({r.group for r in used}) < METRIC_GATE["min_independent_captures"],
    }  # fmt: skip
    return [name for name, bad in checks.items() if bad]


def judge(rows: Sequence[Scored]) -> dict[str, Any]:
    by_recording = defaultdict(list)
    for r in rows:
        by_recording[r.recording].append(r)
    blockers = gate(rows)
    out: dict[str, Any] = {
        "recordings": {k: _cell(v) for k, v in sorted(by_recording.items())},
        "gate": "NOT_MET" if blockers else "MET", "blockers": blockers,
        "metrics": dict.fromkeys(WITHHELD), "withheldBecause": {},
    }  # fmt: skip
    if blockers:
        out["withheldBecause"] = dict.fromkeys(WITHHELD, blockers)
        return out
    used = [r for r in rows if r.truth in DECIDED]
    # An abstention on a positive window is a miss; it is never removed from the denominator.
    tp = sum(r.truth == "positive" and r.candidate is True for r in used)
    flagged = sum(r.candidate is True for r in used)
    positives = sum(r.truth == "positive" for r in used)
    precision, recall = (tp / flagged if flagged else None), tp / positives
    metrics = out["metrics"]
    metrics.update(precision=precision, recall=recall)
    if precision is not None:
        metrics["f1"] = 2 * precision * recall / (precision + recall) if tp else 0.0
    scores = {t: [r.score for r in used if r.truth == t and r.score is not None] for t in DECIDED}
    if all(r.score is not None for r in used):
        metrics["rocAuc"] = rank_auc(scores["positive"], scores["negative"])
        metrics["prAuc"] = average_precision(scores["positive"], scores["negative"])
    for name in WITHHELD:
        if metrics[name] is None:
            why = "no_window_was_flagged" if name in ("precision", "f1") else "no_complete_score"
            out["withheldBecause"][name] = [why]
    out["denominators"] = {"positives": positives, "flagged": flagged, "windows": len(used)}
    out["byGroup"] = {
        g: {"positives": sum(r.truth == "positive" for r in some),
            "found": sum(r.truth == "positive" and r.candidate is True for r in some)}
        for g in sorted({r.group for r in used})
        for some in [[r for r in used if r.group == g]]
    }  # fmt: skip
    return out


def average_precision(positive: Sequence[float], negative: Sequence[float]) -> float:
    """Step-wise area under the precision-recall points; equal scores enter together."""
    total, found, seen = 0.0, 0, 0
    here, other = Counter(positive), Counter(negative)
    for value in sorted(here | other, reverse=True):
        found, seen = found + here[value], seen + here[value] + other[value]
        total += here[value] / len(positive) * found / seen
    return total
