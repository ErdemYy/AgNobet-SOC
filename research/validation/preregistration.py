"""Preregistered acceptance targets (sealed, final version 2) and their assessment.

The targets were frozen before any evaluable lab result existed. They sit *behind* the unchanged
metric gate (lab.METRIC_GATE): when the gate is not met, nothing is assessed.

Version 1 was sealed by the user's O3-M decision with the rules of draft 4. Version 2 keeps every
one of those rules and adds the study protocol the user decided next (A3, A4): a fixed sample of
180 units, what counts as technically invalid and what as a detector failure, and a run order
fixed in advance. The verdict of the study comes from study.assess_study(). The seal record
(SEAL_PATH) fixes the id, version, digest, time, source commit and the SHA-256 of every
EVALUATION_SOURCES file, this one included. After any change to those files or to the rules,
seal_problems() is not empty and assess() returns NOT_EVALUABLE. A change therefore needs a new
VERSION with its own record; an existing record is never edited. This file must not contain the
sealed digest itself, because the record hashes this file.

Counting rules, fixed in advance:
- a unit is one scenario run (an episode), never a packet or a window;
- recall of class c = candidates whose observed class is c / all units labelled c; abstentions and
  candidates of another class count as misses, they are not excluded;
- precision of class c = correct candidates of class c / all candidates the mechanism labelled c,
  including those on negative controls and on other classes;
- false alarm rate = candidates on negative-control units / negative-control units; abstentions on
  negative controls are reported next to it, and a conservative rate counts them as alarms;
- every proportion carries a 95% Wilson interval.

Decision rule (O3 option B, ``ci95_bound``; chosen by the user on 22 Dec 2026):
- all decisions use unrounded values; rounding is for reports only;
- recall and precision: the Wilson 95% lower bound must reach the target;
- false alarm rate: the Wilson 95% upper bound must stay at or below the target;
- F1: no exact interval exists for F1; it is judged conservatively from the two lower bounds,
  F1_low = 2 * P_low * R_low / (P_low + R_low), which must reach the target;
- median end-to-end latency: the upper end of the distribution-free 95% interval of the median;
- every target must hold for every class at once (intersection-union test: no multiplicity
  correction is needed for an all-must-pass decision);
- session groups: Wilson assumes independent units, but runs inside one session group share host,
  clock and load. Every group therefore holds at least GROUP_SHARE_FACTOR / groups of the units of
  each class and of the negative controls, and meets the point targets (recall, precision, F1 and
  false alarm rate) on its own;
- dependence: the bounds at the Kish effective sample size are reported for assumed ICC values;
  those at DEPENDENCE_ICC join the verdict (K2).
The previous point-estimate rule stays available (``point_estimate_with_reported_ci``) for
comparison.

Decisions K1-K5 (accepted by the user on 22 Dec 2026; draft 4, sealed since version 1):
- K1 group: a session group is one preregistered operator session, separated from the next by an
  application restart; the runtime writes the process session id (``processSession``) into every
  reference and archive record and the reader uses it as the group. A restart is a boundary that can
  be checked in the records; it does not by itself prove that groups are statistically independent.
- K2 design: PLANNED_SESSION_GROUPS = 6 groups. DEPENDENCE_ICC = 0.02 is a planning assumption, not
  a measured value; the ICC-adjusted bounds at that value join the verdict, and the bounds for every
  value in ICC_SENSITIVITY are reported next to it.
- K3 classes: ``dos`` is assessed as one class with every rule above, and each of its scenarios
  (syn_flood, udp_flood) is also reported on its own and must meet the recall point target alone and
  hold at least SUBCLASS_SHARE_MIN of the class units. Precision is a property of the class claim
  (the detector says ``dos``, not which scenario), so it is reported for the class only.
- K4 abstentions on negative controls: they stay in the denominator (never removed) and are reported
  as a count, as the evaluable coverage (units with a decision / units) and as the conservative rate
  that counts them as alarms. The coverage condition is part of the verdict: the Wilson 95% lower
  bound of the evaluable coverage must reach NEGATIVE_COVERAGE_MIN.
- K5 latency: a trace counts only when measured on one host, in a visible browser tab that had been
  visible without interruption since the alert was stored, with no wall-clock step and with UTC and
  monotonic durations agreeing within LATENCY_VALIDITY["max_utc_monotonic_disagreement_seconds"].
  Other traces are counted as unmeasured with their reason, never hidden. Clock resolution
  (perf_counter 0.1 us, browser 0.1 ms) is not measurement accuracy; the stated uncertainty stays
  about +-20 ms on one host plus the poll and window delays, which are latency, not error.
"""

import hashlib
import json
import math
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from research.validation import lab
from research.validation.latency import summarise

SCHEMA = "agnobet-lab-preregistration-v1"
# The sealed version (O3-M). Any change to the rules or the evaluation needs VERSION + 1.
VERSION = 2
STATUS = "final"
# The version this one replaces. Its record stays in seals/ as historical evidence.
SUPERSEDES = {
    "id": f"{SCHEMA}/final-1",
    "sha256": "48df655648d11afdef7919a63b347102c3d4a3f3beeb486714899cc038c71f02",
    "recordSha256": "8413e350b2b17c1825012abbf0f765ce80d9728a152e6e8404b2a669b7b14110",
}
# The draft it was sealed from; Phase 1 records name this digest and stay outside the sample.
DRAFT_VERSION = 4
DRAFT_STATUS = "draft_k1_k5_accepted_unsealed"
DRAFT_SHA256 = "35ed8e48d2da6d0b7737f5385515153b257bb5c0414a89b06264aa06e76c7de9"
SEAL_SCHEMA = "agnobet-lab-preregistration-seal-v1"
SEAL_PATH = Path(__file__).parent / "seals" / f"lab-preregistration-final-{VERSION}.json"
# Everything that decides which units count, how they are labelled and how the verdict is formed.
EVALUATION_SOURCES = (
    "attack_lab_adapter.py",
    "lab.py",
    "latency.py",
    "preregistration.py",
    "reference_log.py",
    "study.py",
)
TARGETS: dict[str, Any] = {
    "recall_min": 0.90,
    "precision_min": 0.90,
    "f1_min": 0.90,
    "negative_control_false_alarm_max": 0.05,
    "median_end_to_end_latency_max_seconds": 15.0,
    "min_positive_units_per_class": 30,
    "min_negative_units_per_class": 30,
    "min_independent_session_groups": 2,
    "evidence_integrity": 1.0,
}
RULES = ("ci95_bound", "point_estimate_with_reported_ci")
DECISION_RULE = "ci95_bound"
# Every session group holds at least GROUP_SHARE_FACTOR / groups of the units (1/3 for two groups)
# of each class and of the negative controls, and meets every point target on its own.
GROUP_SHARE_FACTOR = 2 / 3
# K1: what one session group is.
GROUP_DEFINITION = "process_session_separated_by_application_restart"
# K2: assumed intra-group correlation for the dependence-adjusted bound. A planning assumption
# chosen before any lab result, NOT a measured value (an ICC cannot be estimated from all-correct
# outcomes).
DEPENDENCE_ICC: float | None = 0.02
DEPENDENCE_ICC_BASIS = "planning_assumption_not_measured"
ICC_SENSITIVITY = (0.0, 0.01, 0.02, 0.05, 0.10)
PLANNED_SESSION_GROUPS = 6
# The DETECT-02B scenario list (card section 5, to be confirmed by permission O1).
PLANNED_SCENARIOS = (
    "attack_lab/syn_flood",
    "attack_lab/udp_flood",
    "attack_lab/ddos",
    "attack_lab/normal",
)
# K3: scenarios that share one class; each is also reported and judged on its own.
SUBCLASS_SCENARIOS: dict[str, tuple[str, ...]] = {
    "dos": ("attack_lab/syn_flood", "attack_lab/udp_flood"),
}
SUBCLASS_SHARE_MIN = 1 / 3
# K4: Wilson 95% lower bound of the evaluable coverage of negative controls.
NEGATIVE_COVERAGE_MIN = 0.90
# K5: when an end-to-end latency trace is valid.
LATENCY_VALIDITY: dict[str, Any] = {
    "same_host": True,
    "browser_tab_visible": True,
    "visible_since_at_or_before_alert_persisted": True,
    "no_wall_clock_step": True,
    "max_utc_monotonic_disagreement_seconds": 0.05,
}
Z95 = 1.959963984540054
# A3: the fixed sample. Per session group: 7 dos, 7 ddos and 16 normal runs; the two dos scenarios
# alternate between 3 and 4 so that each has 21 runs in total.
SESSION_UNITS: tuple[dict[str, int], ...] = tuple(
    {"syn_flood": 3 + k % 2, "udp_flood": 4 - k % 2, "ddos": 7, "normal": 16}
    for k in range(PLANNED_SESSION_GROUPS)
)
TOTAL_UNITS = 180
MAX_ATTEMPTS_PER_SLOT = 3
# A4: the order is a hash sort of a fixed text, so it depends on no result and no random state.
ORDER_SEED = f"{SCHEMA}/final-{VERSION}/order"


def schedule() -> list[list[str]]:
    """The run order of every session group, fixed before the first run."""
    out = []
    for k, units in enumerate(SESSION_UNITS):
        slots = [(name, i) for name, n in sorted(units.items()) for i in range(n)]
        slots.sort(
            key=lambda s: hashlib.sha256(f"{ORDER_SEED}|{k}|{s[0]}|{s[1]}".encode()).hexdigest()
        )
        out.append([name for name, _ in slots])
    return out


def protocol() -> dict[str, Any]:
    """A3 and A4. study.py applies these rules; the texts say what a machine cannot check."""
    return {
        "units": TOTAL_UNITS,
        "unitsPerSession": [dict(u) for u in SESSION_UNITS],
        "sampleExtension": "none",
        "interimDecisions": "none_no_stop_or_addition_based_on_results",
        "studiesPerVersion": 1,
        "neverStarted": {
            "definition": "reference_generatorStarted_is_0_no_traffic_no_observation",
            "handling": "same_slot_again_and_every_attempt_recorded",
            "maxAttemptsPerSlot": MAX_ATTEMPTS_PER_SLOT,
        },
        "technicallyInvalid": {
            "definition": "decided_without_the_detector_output",
            "reasons": [
                "generator_aborted",
                "generator_cancelled",
                "no_captured_packets",
                "reference_missing_or_unusable",
                "record_identity_or_session_mismatch",
            ],
            "handling": "slot_stays_invalid_not_repeated_not_replaced",
        },
        "detectorFailure": {
            "definition": "completed_traffic_with_captured_packets_and_a_wrong_or_missing_decision",
            "reasons": [
                "miss",
                "wrong_class",
                "abstention_on_an_attack",
                "false_alarm",
                "detector_output_missing_or_unreadable_after_completed_traffic",
            ],
            "handling": "counted_never_repeated_never_excluded",
        },
        "unlistedCause": "detector_failure",
        "incompleteStudy": "NOT_EVALUABLE_unless_the_targets_are_already_out_of_reach",
        "orderDeviation": "NOT_EVALUABLE_and_the_runs_outside_the_order_are_reported",
        "declaredAndCommittedBeforeTheFirstRun": [
            "preregistration_sha256",
            "package_sha256",
            "new_empty_profile",
        ],
        "orderMethod": "ascending_sha256_of_seed|session_index|scenario|copy_index",
        "orderSeed": ORDER_SEED,
        "schedule": schedule(),
    }


def rules() -> dict[str, Any]:
    """The preregistered rules, identical in draft 4 and in every sealed version."""
    return {
        "targets": TARGETS,
        "gate": lab.METRIC_GATE,
        "rule": DECISION_RULE,
        "groupShareFactor": round(GROUP_SHARE_FACTOR, 6),
        "groupRuleCovers": ["recall", "precision", "f1", "false_alarm"],
        "dependenceIcc": DEPENDENCE_ICC,
        "decisionValues": "unrounded",
        "groupDefinition": GROUP_DEFINITION,
        "dependenceIccBasis": DEPENDENCE_ICC_BASIS,
        "plannedSessionGroups": PLANNED_SESSION_GROUPS,
        "plannedScenarios": list(PLANNED_SCENARIOS),
        "subclassScenarios": {k: list(v) for k, v in SUBCLASS_SCENARIOS.items()},
        "subclassShareMin": round(SUBCLASS_SHARE_MIN, 6),
        "negativeCoverageMin": NEGATIVE_COVERAGE_MIN,
        "latencyValidity": LATENCY_VALIDITY,
    }


def draft_payload() -> dict[str, Any]:
    return {"schema": SCHEMA, "draft": DRAFT_VERSION, **rules()}


def payload() -> dict[str, Any]:
    """Everything the digest covers; the packaged runtime ships the same content."""
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "basedOnDraft": {"version": DRAFT_VERSION, "sha256": DRAFT_SHA256},
        "supersedes": SUPERSEDES,
        **rules(),
        "study": protocol(),
    }


def identity() -> str:
    return f"{SCHEMA}/final-{VERSION}"


def draft_identity() -> str:
    return f"{SCHEMA}/draft-{DRAFT_VERSION}"


def digest() -> str:
    return lab.sha256(payload())


def known_identities() -> dict[str, dict[str, Any]]:
    """The only id, status and seal flag a record may claim for a known digest."""
    return {
        DRAFT_SHA256: {"id": draft_identity(), "status": DRAFT_STATUS, "sealed": False},
        SUPERSEDES["sha256"]: {"id": SUPERSEDES["id"], "status": STATUS, "sealed": True},
        digest(): {"id": identity(), "status": STATUS, "sealed": True},
    }


def source_hashes() -> dict[str, str]:
    """SHA-256 of the evaluation sources with LF line ends (independent of the checkout)."""
    root = Path(__file__).parent
    return {
        name: hashlib.sha256((root / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for name in EVALUATION_SOURCES
    }


def seal_problems() -> list[str]:
    """Why the seal does not hold (empty = intact). Fail closed: no readable record, no seal."""
    try:
        record = json.loads(SEAL_PATH.read_text(encoding="utf-8"))
        expected = {
            "schema": SEAL_SCHEMA,
            "id": identity(),
            "version": VERSION,
            "status": STATUS,
            "sha256": digest(),
            "payload": payload(),
        }
        out = [f"seal_{k}_mismatch" for k, v in expected.items() if record[k] != v]
        if lab.sha256(draft_payload()) != DRAFT_SHA256:
            out.append("seal_draft_rules_changed")
        old = (SEAL_PATH.parent / "lab-preregistration-final-1.json").read_bytes()
        if hashlib.sha256(old.replace(b"\r\n", b"\n")).hexdigest() != SUPERSEDES["recordSha256"]:
            out.append("seal_history_changed")
        now, sealed = source_hashes(), record["evaluationSources"]
        out += [f"seal_source_changed:{n}" for n in now if sealed.get(n) != now[n]]
        if set(sealed) != set(now):
            out.append("seal_source_list_changed")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ["seal_record_unreadable"]
    return out


def wilson_raw(k: float, n: float, z: float = Z95) -> tuple[float, float] | None:
    """Wilson score interval, unrounded. Decisions use these values (rounding could pass a miss)."""
    if n <= 0:
        return None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(max(0.0, p * (1 - p) / n + z * z / (4 * n * n))) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def wilson(k: float, n: float, z: float = Z95) -> list[float] | None:
    """Rounded for reports only."""
    w = wilson_raw(k, n, z)
    return None if w is None else [round(w[0], 4), round(w[1], 4)]


def min_units_for_lower_bound(target: float, misses: int = 0) -> int:
    """Smallest n where (n - misses)/n successes give a Wilson lower bound >= target."""
    n = misses + 1
    while (w := wilson_raw(n - misses, n)) is None or w[0] < target:
        n += 1
    return n


def min_units_for_upper_bound(target: float, alarms: int = 0) -> int:
    """Smallest n where alarms/n give a Wilson upper bound <= target."""
    n = alarms + 1
    while (w := wilson_raw(alarms, n)) is None or w[1] > target:
        n += 1
    return n


def effective_n(group_sizes: Sequence[int], icc: float) -> float:
    """Kish design effect for clustered units: n / (1 + (m - 1) * icc), m = sum(m_i^2) / n."""
    n = sum(group_sizes)
    if n == 0:
        return 0.0
    m = sum(x * x for x in group_sizes) / n
    return n / (1 + (m - 1) * icc)


def _min_total_with_icc(groups: int, icc: float, *, need_eff: int, cap: int = 5000) -> int | None:
    """Smallest balanced total whose effective size reaches need_eff (None if unreachable)."""
    for n in range(groups, cap + 1, groups):
        if effective_n([n // groups] * groups, icc) >= need_eff:
            return n
    return None


def _group_adequacy(groups: int, errors: int, *, pooled: int, limit: float) -> dict[str, int]:
    """Totals so that the pooled bound holds and every group meets the point target on its own."""
    share = math.ceil(pooled * GROUP_SHARE_FACTOR / groups)
    # Worst case: all errors fall into one group, which must still meet the point target alone.
    per_group_worst = math.ceil(round(errors / limit, 9)) if errors else 1
    return {
        "pooledMinimum": pooled,
        "minPerGroupShare": share,
        "worstCaseAllErrorsInOneGroup": max(pooled, groups * max(share, per_group_worst)),
    }


def adequacy() -> dict[str, Any]:
    """What a sample can and cannot show under the selected rule. Computed, not assumed."""
    n_pos = TARGETS["min_positive_units_per_class"]
    n_neg = TARGETS["min_negative_units_per_class"]
    recall, far = TARGETS["recall_min"], TARGETS["negative_control_false_alarm_max"]
    miss_limit, alarm_limit = 1 - recall, far
    pos_need = {k: min_units_for_lower_bound(recall, k) for k in range(4)}
    neg_need = {k: min_units_for_upper_bound(far, k) for k in range(4)}
    return {
        "atMinimumSample": {
            "recallAllCorrectCi95": wilson(n_pos, n_pos),
            "recallOneMissCi95": wilson(n_pos - 1, n_pos),
            "recallThreeMissesCi95": wilson(n_pos - 3, n_pos),
            "falseAlarmZeroCi95": wilson(0, n_neg),
            "falseAlarmOneCi95": wilson(1, n_neg),
            "maxMissesForRecallPointTarget": n_pos - math.ceil(recall * n_pos),
            "maxAlarmsForFalseAlarmPointTarget": math.floor(far * n_neg),
        },
        # The minimum under the CI rule *if every unit is correct*. Each error raises it.
        "unitsNeededForCiBound": {
            "recallLowerBoundAtTargetWithZeroMisses": pos_need[0],
            "falseAlarmUpperBoundAtTargetWithZeroAlarms": neg_need[0],
        },
        "unitsNeededByErrors": {"recall": pos_need, "falseAlarm": neg_need},
        "withGroupRule": {
            str(g): {
                "positivesPerClass": {
                    k: _group_adequacy(g, k, pooled=pos_need[k], limit=miss_limit) for k in range(4)
                },
                "negatives": {
                    k: _group_adequacy(g, k, pooled=neg_need[k], limit=alarm_limit)
                    for k in range(4)
                },
            }
            for g in (2, 3, 4)
        },
        # Zero errors, balanced groups: totals whose dependence-adjusted size still meets the bound.
        "dependenceSensitivity": {
            str(g): {
                str(icc): {
                    "positivesPerClass": _min_total_with_icc(g, icc, need_eff=pos_need[0]),
                    "negatives": _min_total_with_icc(g, icc, need_eff=neg_need[0]),
                }
                for icc in ICC_SENSITIVITY
            }
            for g in (2, 3, 4, 6, 8)
        },
        "limitations": [
            "units_inside_one_session_group_are_not_independent",
            "two_session_groups_cannot_estimate_between_group_variance",
            "wilson_intervals_assume_independent_units",
            "icc_cannot_be_estimated_from_all_correct_outcomes",
            "repeated_runs_of_one_generator_measure_repeatability_not_generalisation",
            "f1_interval_is_a_conservative_bound_not_an_exact_interval",
            "loopback_lab_is_not_a_physical_network",
            "the_lab_scenarios_are_the_only_attack_variants",
            "an_application_restart_is_a_boundary_not_proof_of_independence",
            "icc_0_02_is_a_planning_assumption_not_a_measurement",
            "clock_resolution_is_not_measurement_accuracy",
        ],
        "plannedDesign": planned_design(),
    }


def planned_design() -> dict[str, Any]:
    """K2: the run plan at the chosen ICC and group count, zero errors (each error raises it)."""
    g, icc = PLANNED_SESSION_GROUPS, DEPENDENCE_ICC or 0.0
    pos_need = min_units_for_lower_bound(TARGETS["recall_min"])
    neg_need = min_units_for_upper_bound(TARGETS["negative_control_false_alarm_max"])
    pos = _min_total_with_icc(g, icc, need_eff=pos_need)
    neg = _min_total_with_icc(g, icc, need_eff=neg_need)
    # Every group share and every K3 scenario share must also hold.
    if pos is not None:
        pos = max(pos, g * math.ceil(pos_need * GROUP_SHARE_FACTOR / g))
    classes = list(lab_classes())
    return {
        "sessionGroups": g,
        "icc": icc,
        "iccBasis": DEPENDENCE_ICC_BASIS,
        "positivesPerClass": pos,
        "negatives": neg,
        "classes": classes,
        "runsZeroErrors": None if pos is None or neg is None else pos * len(classes) + neg,
        "dosScenarioMinimumEach": None if pos is None else math.ceil(pos * SUBCLASS_SHARE_MIN),
    }


def lab_classes() -> tuple[str, ...]:
    """Attack classes of the planned scenarios (negative controls excluded)."""
    from research.validation.attack_lab_adapter import SCENARIOS

    names = [sid.split("/", 1)[1] for sid in PLANNED_SCENARIOS]
    return tuple(sorted({SCENARIOS[n]["class"] for n in names if SCENARIOS[n]["class"]}))


def latency_trace_reasons(conditions: Any) -> list[str]:
    """K5: why a latency trace is not valid (empty = valid). Missing conditions are a reason."""
    if not isinstance(conditions, dict):
        return ["k5_conditions_not_recorded"]
    out: list[str] = []
    if conditions.get("sameHost") is not True:
        out.append("k5_not_same_host")
    if conditions.get("visibilityState") != "visible":
        out.append("k5_tab_not_visible")
    since, persisted = conditions.get("visibleSinceUtc"), conditions.get("persistedUtc")
    try:
        visible_in_time = (
            isinstance(since, str)
            and isinstance(persisted, str)
            and _epoch_z(since) <= _epoch_z(persisted)
        )
    except ValueError:
        visible_in_time = False
    if not visible_in_time:
        out.append("k5_tab_hidden_after_alert_persisted")
    if conditions.get("clockStep") is not False:
        out.append("k5_wall_clock_step")
    drift = conditions.get("utcMonotonicDisagreementSeconds")
    limit = LATENCY_VALIDITY["max_utc_monotonic_disagreement_seconds"]
    if not isinstance(drift, (int, float)) or isinstance(drift, bool) or not abs(drift) <= limit:
        out.append("k5_utc_monotonic_disagreement")
    return out


def _epoch_z(value: str) -> float:
    from datetime import datetime

    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("naive time")
    return parsed.timestamp()


def _k5_filter(traces: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Traces failing K5 stay counted: their end-to-end segment becomes unmeasured with a reason."""
    out = []
    for t in traces:
        reasons = latency_trace_reasons(t.get("conditions"))
        if reasons and t["segments"]["end_to_end"]["status"] == "measured":
            seg = {"seconds": None, "uncertainty": None, "status": reasons[0]}
            t = t | {"segments": t["segments"] | {"end_to_end": seg}, "k5Reasons": reasons}
        out.append(t)
    return out


def _rate(k: int, n: int) -> float | None:
    return round(k / n, 4) if n else None


def _class_counts(rows: list[dict[str, Any]], cls: str) -> dict[str, int]:
    pos = [r for r in rows if r["reference"]["label_class"] == cls]
    hit = sum(
        r["observation"]["disposition"] == "candidate" and r["observation"]["observed_class"] == cls
        for r in pos
    )
    claimed = sum(
        r["observation"]["disposition"] == "candidate" and r["observation"]["observed_class"] == cls
        for r in rows
    )
    abstain = sum(r["observation"]["disposition"] == "abstain" for r in pos)
    return {"units": len(pos), "tp": hit, "claimed": claimed, "abstain": abstain}


def _raw(k: int, n: int) -> float | None:
    return k / n if n else None


def _f1_raw(p: float | None, r: float | None) -> float:
    return 2 * p * r / (p + r) if p and r else 0.0


def _point_ok(c: dict[str, int]) -> bool:
    recall, precision = _raw(c["tp"], c["units"]), _raw(c["tp"], c["claimed"])
    return (
        recall is not None
        and recall >= TARGETS["recall_min"]
        and precision is not None
        and precision >= TARGETS["precision_min"]
        and _f1_raw(precision, recall) >= TARGETS["f1_min"]
    )


def _share_ok(part: int, total: int, groups: int) -> bool:
    return part >= GROUP_SHARE_FACTOR * total / groups


def assess(
    ledger: lab.Ledger,
    mechanism: str,
    *,
    latency_traces: Sequence[dict[str, Any]] = (),
    integrity_ok: bool,
    rule: str = DECISION_RULE,
) -> dict[str, Any]:
    if rule not in RULES:
        raise ValueError("unknown decision rule")
    gate = lab.evaluate(ledger, mechanism)
    blockers = sorted({b for c in gate["perClass"].values() for b in c["metricBlockers"]})
    if not gate["perClass"]:
        blockers = blockers or ["no_attack_units"]
    base = {
        "schema": SCHEMA,
        "status": STATUS,
        "preregistrationSha256": digest(),
        "decisionRule": rule,
        "mechanism": mechanism,
        "metricGate": "MET" if not blockers else "NOT_MET",
        "metricBlockers": blockers,
        "evidenceIntegrity": 1.0 if integrity_ok else 0.0,
        "sealProblems": (broken := seal_problems()),
    }
    if blockers or not integrity_ok or broken:
        # Behind the gate nothing is assessed, not even point estimates.
        return base | {"verdict": "NOT_EVALUABLE", "perClass": None, "negativeControls": None}
    ci = rule == "ci95_bound"
    rows = [e["record"] for e in ledger.entries if e["record"]["mechanism"] == mechanism]
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        groups[r["reference"]["capture_group"]].append(r)
    n_groups = len(groups)
    negatives = [r for r in rows if r["reference"]["label_class"] is None]
    neg_alarm = sum(r["observation"]["disposition"] == "candidate" for r in negatives)
    neg_abstain = sum(r["observation"]["disposition"] == "abstain" for r in negatives)
    target_far = TARGETS["negative_control_false_alarm_max"]
    per_class: dict[str, Any] = {}
    met: list[bool] = []
    for cls in sorted(gate["perClass"]):
        c = _class_counts(rows, cls)
        recall, precision = _raw(c["tp"], c["units"]), _raw(c["tp"], c["claimed"])
        r_ci, p_ci = wilson_raw(c["tp"], c["units"]), wilson_raw(c["tp"], c["claimed"])
        f1 = _f1_raw(precision, recall)
        f1_low = _f1_raw(p_ci[0] if p_ci else None, r_ci[0] if r_ci else None)
        by_group = {g: _class_counts(rs, cls) for g, rs in sorted(groups.items())}
        group_ok = all(
            _share_ok(gc["units"], c["units"], n_groups) and _point_ok(gc)
            for gc in by_group.values()
        )
        r_val = r_ci[0] if ci and r_ci else recall
        p_val = p_ci[0] if ci and p_ci else precision
        ok = {
            "recall": r_val is not None and r_val >= TARGETS["recall_min"],
            "precision": p_val is not None and p_val >= TARGETS["precision_min"],
            "f1": (f1_low if ci else f1) >= TARGETS["f1_min"],
            "units": c["units"] >= TARGETS["min_positive_units_per_class"],
            "sessionGroups": group_ok if ci else True,
        }
        dependence = _dependence(
            [gc["tp"] for gc in by_group.values()], [gc["units"] for gc in by_group.values()]
        )
        if ci and DEPENDENCE_ICC is not None:
            ok["dependenceAdjusted"] = (
                dependence[str(DEPENDENCE_ICC)]["lower"] >= TARGETS["recall_min"]
            )
        if ci:
            ok["plannedSessionGroups"] = n_groups >= PLANNED_SESSION_GROUPS
        by_scenario = _by_scenario(rows, cls, c["units"])
        if ci and by_scenario:
            ok["eachScenario"] = all(s["met"] for s in by_scenario.values())
        met.append(all(ok.values()))
        per_class[cls] = {
            "units": c["units"],
            "truePositives": c["tp"],
            "abstain": c["abstain"],
            "recall": _round(recall),
            "recallCi95": wilson(c["tp"], c["units"]),
            "precision": _round(precision),
            "precisionCi95": wilson(c["tp"], c["claimed"]),
            "f1": round(f1, 4),
            "f1ConservativeLow": round(f1_low, 4),
            "byGroup": {
                g: {
                    "units": gc["units"],
                    "recall": _rate(gc["tp"], gc["units"]),
                    "precision": _rate(gc["tp"], gc["claimed"]),
                }
                for g, gc in by_group.items()
            },
            "recallDependenceSensitivity": dependence,
            **({"byScenario": by_scenario} if by_scenario else {}),
            "targetsMet": ok,
        }
    far = _raw(neg_alarm, len(negatives))
    far_ci = wilson_raw(neg_alarm, len(negatives))
    far_val = far_ci[1] if ci and far_ci else far
    neg_groups: dict[str, tuple[int, int]] = {}
    for g, rs in sorted(groups.items()):
        negs = [r for r in rs if r["reference"]["label_class"] is None]
        alarms = sum(r["observation"]["disposition"] == "candidate" for r in negs)
        neg_groups[g] = (alarms, len(negs))
    neg_group_ok = all(
        n > 0 and _share_ok(n, len(negatives), n_groups) and a / n <= target_far
        for a, n in neg_groups.values()
    )
    neg_ok = far_val is not None and far_val <= target_far and (neg_group_ok if ci else True)
    far_dependence = _dependence(
        [n - a for a, n in neg_groups.values()], [n for _, n in neg_groups.values()]
    )
    if ci and DEPENDENCE_ICC is not None:
        neg_ok = neg_ok and 1 - far_dependence[str(DEPENDENCE_ICC)]["lower"] <= target_far
    evaluable = len(negatives) - neg_abstain
    coverage_ci = wilson_raw(evaluable, len(negatives))
    coverage_ok = coverage_ci is not None and coverage_ci[0] >= NEGATIVE_COVERAGE_MIN
    if ci:
        neg_ok = neg_ok and coverage_ok
    latency = summarise(_k5_filter(latency_traces)) if latency_traces else None
    lat_val = None
    if latency is not None:
        lat_val = (
            latency["medianCi95Seconds"][1]
            if ci and latency["medianCi95Seconds"]
            else (None if ci else latency["medianSeconds"])
        )
    lat_ok = lat_val is not None and lat_val <= TARGETS["median_end_to_end_latency_max_seconds"]
    return base | {
        "verdict": "TARGETS_MET" if all(met) and neg_ok and lat_ok else "TARGETS_NOT_MET",
        "sessionGroups": n_groups,
        "perClass": per_class,
        "negativeControls": {
            "units": len(negatives),
            "falseAlarms": neg_alarm,
            "abstain": neg_abstain,
            "falseAlarmRate": _round(far),
            "falseAlarmCi95": wilson(neg_alarm, len(negatives)),
            "conservativeRateAbstainAsAlarm": _rate(neg_alarm + neg_abstain, len(negatives)),
            "evaluableUnits": evaluable,
            "evaluableCoverage": _rate(evaluable, len(negatives)),
            "evaluableCoverageCi95": wilson(evaluable, len(negatives)),
            "coverageConditionMet": coverage_ok,
            "byGroup": {g: {"units": n, "falseAlarms": a} for g, (a, n) in neg_groups.items()},
            "groupRuleMet": neg_group_ok,
            # Specificity side: 1 - lower bound of the correct-silence rate.
            "falseAlarmUpperDependenceSensitivity": {
                k: round(1 - v["lower"], 4) for k, v in far_dependence.items()
            },
            "targetMet": neg_ok,
        },
        "latency": latency if latency else {"status": "not_measured"},
        "latencyTargetMet": lat_ok,
    }


def _by_scenario(rows: list[dict[str, Any]], cls: str, class_units: int) -> dict[str, Any]:
    """K3: each scenario of a shared class, on its own (recall only: the claim names the class)."""
    out: dict[str, Any] = {}
    for sid in SUBCLASS_SCENARIOS.get(cls, ()):
        units = [
            r for r in rows if r["scenario_id"] == sid and r["reference"]["label_class"] == cls
        ]
        tp = sum(
            r["observation"]["disposition"] == "candidate"
            and r["observation"]["observed_class"] == cls
            for r in units
        )
        recall = _raw(tp, len(units))
        share_ok = len(units) >= SUBCLASS_SHARE_MIN * class_units and len(units) > 0
        out[sid] = {
            "units": len(units),
            "truePositives": tp,
            "recall": _round(recall),
            "recallCi95": wilson(tp, len(units)),
            "shareMet": share_ok,
            "met": share_ok and recall is not None and recall >= TARGETS["recall_min"],
        }
    return out


def _round(v: float | None) -> float | None:
    return None if v is None else round(v, 4)


def _dependence(successes: Sequence[int], sizes: Sequence[int]) -> dict[str, dict[str, float]]:
    """Wilson lower bound of the success rate at the effective sample size, per assumed ICC."""
    k, n = sum(successes), sum(sizes)
    out: dict[str, dict[str, float]] = {}
    for icc in ICC_SENSITIVITY if DEPENDENCE_ICC is None else (*ICC_SENSITIVITY, DEPENDENCE_ICC):
        n_eff = effective_n(sizes, icc)
        w = wilson_raw(k / n * n_eff, n_eff) if n and n_eff else None
        out[str(icc)] = {"nEffective": round(n_eff, 2), "lower": w[0] if w else 0.0}
    return out


def draft() -> dict[str, Any]:
    """Draft 4 as committed in docs/evidence/detect-02a-3 (reproducible from the sealed rules)."""
    return {
        "schema": SCHEMA,
        "draftVersion": DRAFT_VERSION,
        "status": DRAFT_STATUS,
        "sha256": lab.sha256(draft_payload()),
        "targets": TARGETS,
        "metricGate": lab.METRIC_GATE,
        "decisionRule": DECISION_RULE,
        "groupShareFactor": round(GROUP_SHARE_FACTOR, 6),
        "dependenceIcc": DEPENDENCE_ICC,
        "dependenceIccBasis": DEPENDENCE_ICC_BASIS,
        "iccSensitivity": list(ICC_SENSITIVITY),
        "groupDefinition": GROUP_DEFINITION,
        "plannedSessionGroups": PLANNED_SESSION_GROUPS,
        "plannedScenarios": list(PLANNED_SCENARIOS),
        "subclassScenarios": {k: list(v) for k, v in SUBCLASS_SCENARIOS.items()},
        "subclassShareMin": round(SUBCLASS_SHARE_MIN, 6),
        "negativeCoverageMin": NEGATIVE_COVERAGE_MIN,
        "latencyValidity": LATENCY_VALIDITY,
        "adequacy": adequacy(),
    }
