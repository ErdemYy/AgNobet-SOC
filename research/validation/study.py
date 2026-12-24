"""The verdict of the preregistered study: 180 fixed units in a fixed order (decisions A3 and A4).

Input is the run archive and the reference log of the one study profile. Every archived run is
matched to the preregistered schedule and put into exactly one group:
- never started: the reference says the generator did not start. No traffic, no observation; the
  same slot may be tried again, at most MAX_ATTEMPTS_PER_SLOT times;
- technically invalid: decided from the generator side, the packet count or the record identity,
  never from the detector output. The slot stays invalid and is not repeated;
- evaluated: everything else. A detector output that is missing or unreadable after completed
  traffic is a detector failure, not an invalid record.

Failures are never hidden behind an incomplete study: when the targets are out of reach even if
every missing unit were correct, the verdict is TARGETS_NOT_MET. Otherwise a missing unit or a
deviation from the order makes the study NOT_EVALUABLE. Rates are reported for a complete study
only.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from research.validation import attack_lab_adapter as ad
from research.validation import lab
from research.validation import preregistration as pr
from research.validation.reference_log import verify

SCHEMA = "agnobet-lab-study-v1"
_IDENTITY = ("preregistration_", "process_session_")
_REFERENCE = ("reference_", "no_matching_reference", "ambiguous_reference", "isolation_")


def technical_reason(
    run: Mapping[str, Any], reference: Mapping[str, Any] | None, rejection: str | None
) -> str | None:
    """Why a run is technically invalid, or None. Uses no detector output."""
    if reference is None:
        return "reference_missing_or_unusable"
    if reference["completion"] != "completed":
        return "generator_" + str(reference["completion"])
    if rejection is None:
        return None
    if rejection == "no_captured_packets":
        return rejection
    if rejection.startswith(_IDENTITY):
        return "record_identity_or_session_mismatch"
    if rejection.startswith(_REFERENCE):
        return "reference_missing_or_unusable"
    return None


def never_started(reference: Mapping[str, Any] | None) -> bool:
    return reference is not None and reference["counters"].get("generatorStarted") == 0


def out_of_reach(failures: Mapping[str, int]) -> list[str]:
    """Targets that fail even if every other planned unit were correct (keys as in _outcome)."""
    out = []
    planned = {c: 0 for c in pr.lab_classes()}
    negatives = 0
    for units in pr.SESSION_UNITS:
        for name, n in units.items():
            cls = ad.SCENARIOS[name]["class"]
            if cls:
                planned[cls] += n
            else:
                negatives += n
    recall, precision = pr.TARGETS["recall_min"], pr.TARGETS["precision_min"]
    for cls, n in planned.items():
        hit = n - failures.get("miss:" + cls, 0)
        low = pr.wilson_raw(hit, n)
        if low is None or low[0] < recall:
            out.append("recall:" + cls)
        low = pr.wilson_raw(hit, hit + failures.get("false_claim:" + cls, 0))
        if low is None or low[0] < precision:
            out.append("precision:" + cls)
    high = pr.wilson_raw(failures.get("false_alarm", 0), negatives)
    if high is None or high[1] > pr.TARGETS["negative_control_false_alarm_max"]:
        out.append("false_alarm")
    low = pr.wilson_raw(negatives - failures.get("negative_abstention", 0), negatives)
    if low is None or low[0] < pr.NEGATIVE_COVERAGE_MIN:
        out.append("negative_coverage")
    return out


def _outcome(scenario: str, record: Mapping[str, Any] | None) -> list[str]:
    """Failures of one evaluated run (empty = correct). No record: unusable detector output."""
    cls = ad.SCENARIOS[scenario]["class"]
    if record is None:
        return ["unreadable_output", "miss:" + cls if cls else "false_alarm"]
    seen = record["observation"]
    if seen["disposition"] == "candidate":
        claim = "false_claim:" + str(seen["observed_class"])
        if cls is None:
            return ["false_alarm", claim]
        return [] if seen["observed_class"] == cls else ["miss:" + cls, claim]
    if cls is None:
        return ["negative_abstention"] if seen["disposition"] == "abstain" else []
    return ["miss:" + cls]


def assess_study(
    records: list[dict[str, Any]],
    reference_entries: list[dict[str, Any]],
    *,
    latency_traces: Sequence[dict[str, Any]] = (),
) -> dict[str, Any]:
    base: dict[str, Any] = {
        "schema": SCHEMA,
        "preregistration": pr.identity(),
        "preregistrationSha256": pr.digest(),
        "plannedUnits": pr.TOTAL_UNITS,
        "sealProblems": pr.seal_problems(),
        "assessment": None,
    }
    if not verify(reference_entries) or not ad.verify_archive(records):
        return base | {"verdict": "NOT_EVALUABLE", "deviations": ["chain_broken"]}
    adapted = ad.adapt_archive(records, reference_entries, preregistration=pr.digest())
    rejected = {r["scenario"]: r["reason"] for r in adapted["rejected"]}
    entries = iter(adapted["ledger"])
    refs = {e["hash"]: e for e in reference_entries}
    schedule = pr.schedule()
    sessions: list[str] = []
    position: list[int] = [0] * len(schedule)
    attempts: list[int] = [0] * len(schedule)
    in_order: list[bool] = [True] * len(schedule)
    deviations: Counter[str] = Counter()
    invalid: Counter[str] = Counter()
    failures: Counter[str] = Counter()
    outside: Counter[str] = Counter()
    retries = evaluated = 0
    for run in sorted(records, key=lambda r: r["seq"]):
        rejection = rejected.get(run["runId"])
        entry = None if rejection else next(entries)
        reference = refs.get((run.get("reference") or {}).get("hash"))
        session = str(run.get("processSession"))
        if session not in sessions:
            sessions.append(session)
        k = sessions.index(session)
        # A session that returns after a later one began, or a seventh one, is not in the plan.
        planned = k < len(schedule) and k == len(sessions) - 1 and in_order[k]
        if planned and (
            position[k] >= len(schedule[k]) or run["scenario"] != schedule[k][position[k]]
        ):
            in_order[k] = planned = False
        technical = technical_reason(run, reference, rejection)
        outcome = (
            []
            if technical
            else _outcome(run["scenario"], entry["record"] if entry is not None else None)
        )
        if not planned:
            deviations["run_outside_the_order"] += 1
            outside.update(outcome or [technical or "correct"])
            continue
        if never_started(reference):
            retries += 1
            attempts[k] += 1
            if attempts[k] >= pr.MAX_ATTEMPTS_PER_SLOT:
                invalid["never_started"] += 1
                position[k], attempts[k] = position[k] + 1, 0
            continue
        position[k], attempts[k] = position[k] + 1, 0
        if technical:
            invalid[technical] += 1
            continue
        evaluated += 1
        failures.update(outcome)
    used = {(r.get("reference") or {}).get("hash") for r in records}
    if orphans := len(set(refs) - used):
        deviations["reference_without_run"] += orphans
    not_run = pr.TOTAL_UNITS - sum(position)
    lost = out_of_reach(failures)
    complete = evaluated == pr.TOTAL_UNITS and not deviations
    out = base | {
        "evaluatedUnits": evaluated,
        "technicallyInvalid": dict(sorted(invalid.items())),
        "neverStartedAttempts": retries,
        "slotsNotRun": not_run,
        "deviations": dict(sorted(deviations.items())),
        "outsideTheOrder": dict(sorted(outside.items())),
        "detectorFailures": dict(sorted(failures.items())),
        "targetsOutOfReach": lost,
        "complete": complete,
    }
    if base["sealProblems"]:
        return out | {"verdict": "NOT_EVALUABLE"}
    if complete and not failures["unreadable_output"]:
        ledger = lab.Ledger(ad.registry())
        ledger.entries = adapted["ledger"]
        result = pr.assess(ledger, ad.MECHANISM, latency_traces=latency_traces, integrity_ok=True)
        return out | {"assessment": result, "verdict": result["verdict"]}
    return out | {"verdict": "TARGETS_NOT_MET" if lost else "NOT_EVALUABLE"}
