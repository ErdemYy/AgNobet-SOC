"""final-2 (A3, A4): fixed sample, fixed order, invalid records against detector failures."""

import copy
import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from research.validation import attack_lab_adapter as ad
from research.validation import lab, study
from research.validation import preregistration as pr
from research.validation.tests.test_detect02a_3 import _traces

ROOT = Path(__file__).resolve().parents[3]
_EVIDENCE = json.loads(
    (ROOT / "docs/v2/LAB_PHASE1_RETEST_EVIDENCE.json").read_text(encoding="utf-8")
)
INFO = {"id": pr.identity(), "status": "final", "sealed": True}
Pair = tuple[dict[str, Any], dict[str, Any]]


def _pair(scenario: str, session: int) -> Pair:
    """A correct constructed run in the real record shape (not a lab result)."""
    run, ref = (
        copy.deepcopy(_EVIDENCE["runs"][0]),
        copy.deepcopy(_EVIDENCE["referenceRecords"][0]),
    )
    spec = ad.SCENARIOS[scenario]
    proc = f"proc/{session:016x}"
    bind = {"preregistrationSha256": pr.digest(), "preregistration": INFO, "processSession": proc}
    fired = [
        {"detector": d, "rules": ["r"], "signals": 1, "firstWindowEnd": "2026-12-22T08:45:40+00:00"}
        for d in spec["detectors"]
    ]
    run |= bind | {"scenario": scenario}
    run["observation"] |= {"expected": list(spec["detectors"]), "detected": fired}
    ref |= bind | {"scenarioId": "attack_lab/" + scenario, "expectedClass": spec["class"]}
    return run, ref


def _plan() -> list[Pair]:
    return [_pair(name, k) for k, names in enumerate(pr.schedule()) for name in names]


def _seal(pairs: list[Pair], *, traces: bool = True) -> dict[str, Any]:
    runs, refs = [], []
    prev_run = prev_ref = lab.GENESIS
    for n, (run, ref) in enumerate(pairs):
        ref |= {"seq": n, "prev": prev_ref}
        ref["hash"] = prev_ref = lab.sha256({k: v for k, v in ref.items() if k != "hash"})
        run |= {"seq": n, "prev": prev_run, "runId": f"{n:032x}"}
        run["reference"] = {"hash": ref["hash"], "processSession": ref["processSession"]}
        run["hash"] = prev_run = lab.sha256({k: v for k, v in run.items() if k != "hash"})
        runs.append(run)
        refs.append(ref)
    return study.assess_study(runs, refs, latency_traces=_traces(60) if traces else ())


def _first(pairs: list[Pair], scenario: str) -> int:
    return next(i for i, p in enumerate(pairs) if p[0]["scenario"] == scenario)


def _silence(run: dict[str, Any]) -> None:
    obs = run["observation"]
    obs |= {"detected": [], "missed": obs["expected"], "verdict": "fail"}


def _not_started(run: dict[str, Any], ref: dict[str, Any]) -> None:
    run |= {"status": "failed", "error": "lab_capture_not_running"}
    _silence(run)
    run["observation"]["verdict"] = "error"
    run["evidence"] = run["evidence"] | {"capturedPackets": 0}
    ref |= {"completion": "failed_precheck", "endedUtc": None}
    ref["clock"] |= {"endedMonotonic": None}
    ref["counters"] = ref["counters"] | {"generatorStarted": 0}


def test_the_sample_and_the_order_are_fixed_in_advance() -> None:
    plan = pr.schedule()
    assert [len(s) for s in plan] == [30] * 6
    assert Counter(n for s in plan for n in s) == {
        "normal": 96,
        "ddos": 42,
        "syn_flood": 21,
        "udp_flood": 21,
    }
    design = pr.planned_design()
    assert design["runsZeroErrors"] == pr.TOTAL_UNITS == 180
    assert plan == pr.schedule() == pr.payload()["study"]["schedule"]
    assert len({tuple(s) for s in plan}) == 6
    assert set(pr.PLANNED_SCENARIOS) == {"attack_lab/" + n for s in plan for n in s}


def test_the_version_1_rules_are_unchanged() -> None:
    old = json.loads(
        (pr.SEAL_PATH.parent / "lab-preregistration-final-1.json").read_text(encoding="utf-8")
    )
    assert lab.sha256(old["payload"]) == old["sha256"] == pr.SUPERSEDES["sha256"]
    new = pr.payload()
    assert {k: v for k, v in old["payload"].items() if k != "version"} == {
        k: v for k, v in new.items() if k not in ("version", "supersedes", "study")
    }


def test_a_complete_correct_study_meets_the_targets() -> None:
    out = _seal(_plan())
    assert (out["verdict"], out["evaluatedUnits"], out["complete"]) == ("TARGETS_MET", 180, True)
    assert out["assessment"]["sessionGroups"] == 6
    # Unmeasured latency is no pass.
    assert _seal(_plan(), traces=False)["verdict"] == "TARGETS_NOT_MET"


@pytest.mark.parametrize("scenario", ["syn_flood", "ddos", "normal"])
def test_one_detector_failure_fails_the_fixed_sample_and_is_reported(scenario: str) -> None:
    pairs = _plan()
    run = pairs[_first(pairs, scenario)][0]
    if scenario == "normal":
        run["observation"]["unexpected"] = _pair("ddos", 0)[0]["observation"]["detected"]
        run["observation"]["verdict"] = "fail"
    else:
        _silence(run)
    out = _seal(pairs)
    assert out["verdict"] == "TARGETS_NOT_MET"
    assert out["complete"] is True
    assert out["assessment"]["perClass"] is not None
    key = "false_alarm" if scenario == "normal" else "miss:" + ad.SCENARIOS[scenario]["class"]
    assert out["detectorFailures"][key] == 1
    assert out["technicallyInvalid"] == {}


def test_an_alarm_of_an_unlisted_detector_is_a_false_alarm_not_an_invalid_record() -> None:
    pairs = _plan()
    obs = pairs[_first(pairs, "normal")][0]["observation"]
    obs |= {
        "unexpected": [
            {
                "detector": "new_one",
                "rules": [],
                "signals": 1,
                "firstWindowEnd": "2026-12-22T08:45:40+00:00",
            }
        ],
        "verdict": "fail",
    }
    out = _seal(pairs)
    assert out["detectorFailures"] == {"false_alarm": 1, "unreadable_output": 1}
    assert out["technicallyInvalid"] == {}
    assert out["verdict"] == "TARGETS_NOT_MET"


def test_an_output_error_after_completed_traffic_is_a_detector_failure() -> None:
    pairs = _plan()
    run = pairs[_first(pairs, "ddos")][0]
    _silence(run)
    run |= {"status": "failed", "error": "ValueError"}
    run["observation"]["verdict"] = "error"
    run["evidence"] = run["evidence"] | {"capturedPackets": 0}
    out = _seal(pairs)
    assert out["detectorFailures"] == {"miss:ddos": 1, "unreadable_output": 1}
    assert out["verdict"] == "TARGETS_NOT_MET"


@pytest.mark.parametrize(
    ("completion", "packets", "reason"),
    [
        ("aborted", 5, "generator_aborted"),
        ("cancelled", 5, "generator_cancelled"),
        ("completed", 0, "no_captured_packets"),
    ],
)
def test_an_invalid_unit_is_not_replaced_and_leaves_the_study_open(
    completion: str, packets: int, reason: str
) -> None:
    pairs = _plan()
    i = _first(pairs, "syn_flood")
    run, ref = pairs[i]
    _silence(run)  # the sensor saw nothing: this must not turn into a miss
    ref["completion"] = completion
    run["evidence"] = run["evidence"] | {"capturedPackets": packets}
    if completion != "completed":
        run |= {"status": "failed", "error": "OSError"}
        run["observation"]["verdict"] = "error"
    out = _seal(pairs)
    assert out["technicallyInvalid"] == {reason: 1}
    assert out["detectorFailures"] == {}
    assert (out["verdict"], out["assessment"], out["evaluatedUnits"]) == (
        "NOT_EVALUABLE",
        None,
        179,
    )
    # Running the slot again does not repair it: the extra run is outside the order.
    pairs = _plan()
    pairs[i][1]["completion"] = "aborted"
    pairs[i][0].update(status="failed", error="OSError")
    pairs.insert(i + 1, _pair("syn_flood", 0))
    again = _seal(pairs)
    assert again["verdict"] == "NOT_EVALUABLE"
    assert again["deviations"]["run_outside_the_order"] > 0


def test_an_incomplete_study_cannot_hide_a_failure() -> None:
    pairs = _plan()
    _silence(pairs[_first(pairs, "ddos")][0])
    out = _seal(pairs[:40])
    assert out["complete"] is False
    assert out["slotsNotRun"] == 140
    assert out["verdict"] == "TARGETS_NOT_MET"
    assert out["targetsOutOfReach"] == ["recall:ddos"]
    assert out["assessment"] is None
    assert _seal(_plan()[:40])["verdict"] == "NOT_EVALUABLE"


def test_a_run_that_never_started_may_retry_the_same_slot_only() -> None:
    pairs = _plan()
    for _ in range(2):
        failed = _pair(pairs[5][0]["scenario"], 0)
        _not_started(*failed)
        pairs.insert(5, failed)
    out = _seal(pairs)
    assert (out["verdict"], out["neverStartedAttempts"]) == ("TARGETS_MET", 2)
    third = _pair(pairs[5][0]["scenario"], 0)
    _not_started(*third)
    out = _seal([*pairs[:5], third, *pairs[5:]])
    assert out["technicallyInvalid"]["never_started"] == 1
    assert out["verdict"] == "NOT_EVALUABLE"


def test_extra_reordered_and_foreign_runs_are_deviations() -> None:
    extra = [*_plan(), _pair("normal", 5)]
    out = _seal(extra)
    assert out["deviations"] == {"run_outside_the_order": 1}
    assert out["verdict"] == "NOT_EVALUABLE"
    seventh = [*_plan(), _pair("normal", 6)]
    assert _seal(seventh)["deviations"] == {"run_outside_the_order": 1}
    swapped = _plan()
    i = next(n for n in range(28) if swapped[n][0]["scenario"] != swapped[n + 1][0]["scenario"])
    swapped[i], swapped[i + 1] = swapped[i + 1], swapped[i]
    out = _seal(swapped)
    assert out["deviations"]["run_outside_the_order"] == 30 - i
    assert out["verdict"] == "NOT_EVALUABLE"
    back = [*_plan()[:60], _pair("normal", 0)]
    assert _seal(back)["deviations"] == {"run_outside_the_order": 1}


def test_a_failure_outside_the_order_is_still_shown() -> None:
    late = _pair("ddos", 5)
    _silence(late[0])
    assert _seal([*_plan(), late])["outsideTheOrder"] == {"miss:ddos": 1}


def test_records_of_another_preregistration_and_broken_chains_never_count() -> None:
    pairs = _plan()
    for part in pairs[0]:
        part |= {
            "preregistrationSha256": pr.SUPERSEDES["sha256"],
            "preregistration": INFO | {"id": pr.SUPERSEDES["id"]},
        }
    out = _seal(pairs)
    assert out["technicallyInvalid"] == {"record_identity_or_session_mismatch": 1}
    assert out["verdict"] == "NOT_EVALUABLE"
    runs, refs = copy.deepcopy(_EVIDENCE["runs"]), _EVIDENCE["referenceRecords"]
    assert study.assess_study(runs, refs)["evaluatedUnits"] == 0
    runs[0]["scenario"] = "ddos"
    assert study.assess_study(runs, refs)["deviations"] == ["chain_broken"]


def test_technical_validity_never_reads_the_detector_output() -> None:
    run, ref = _pair("ddos", 0)
    other = copy.deepcopy(run)
    _silence(other)
    for rejection in (None, "no_captured_packets", "preregistration_missing", "run_ValueError"):
        assert study.technical_reason(run, ref, rejection) == study.technical_reason(
            other, ref, rejection
        )
