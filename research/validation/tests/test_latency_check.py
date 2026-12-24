"""The independent latency check on constructed records (not measurements of a lab run)."""

import copy
import re
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from research.validation import latency_check as lc
from research.validation import latency_traces as lt
from research.validation import preregistration as pr
from research.validation import study
from research.validation.tests.test_latency_traces import _records, _stamp

type Case = tuple[list[Any], list[Any], list[Any], list[Any]]


@cache
def _built() -> Case:
    exports, runs, refs = _records("visible")
    return lt.build(exports, runs, refs), exports, runs, refs


@pytest.fixture
def case() -> Case:
    return copy.deepcopy(_built())


def _measured(case: Case) -> Any:
    return next(t for t in case[0] if t["segments"]["end_to_end"]["status"] == "measured")


def _alert(case: Case, trace: Any) -> Any:
    wanted = trace["run"]["alertId"]
    return next(a for e in case[1] for a in e["alerts"] if a["id"] == wanted)


def _row(case: Case, trace: Any) -> Any:
    wanted = trace["run"]["alertId"]
    return next(r for e in case[1] for r in e["rows"] if r["alertId"] == wanted)


def _found(case: Case) -> set[str]:
    out = lc.check(*case)
    assert out["usable"] is out["consistent"] is (not out["problems"])
    return {p.split(":")[0] for p in out["problems"]}


def test_sound_traces_are_usable_and_the_coverage_is_stated(case: Case) -> None:
    out = lc.check(*case)
    assert (out["usable"], out["problems"]) == (True, [])
    c = out["coverage"]
    assert c["runs"] == 84
    assert 0 < c["measured"] < 84
    assert c["coveragePercent"] == round(100 * c["measured"] / 84, 1)
    assert c["unmeasured"] == {"merged_into_open_alert": 84 - c["measured"]}
    assert sum(s["measured"] for s in c["byScenario"].values()) == c["measured"]
    assert c["represents"] == "measured_runs_only"
    assert f"{c['measured']} of 84" in c["statement"]
    # The same count the sealed study reports; the check adds no rule of its own.
    sealed = study.assess_study(case[2], case[3], latency_traces=case[0])
    assert sealed["assessment"]["latency"]["measured"] == c["measured"]


def test_a_trace_of_another_session_is_refused_where_the_sealed_study_cannot_see_it(
    case: Case,
) -> None:
    traces = case[0]
    sessions = {r["runId"]: r["processSession"] for r in case[2]}
    first = _measured(case)
    other = next(
        t
        for t in traces
        if t["segments"]["end_to_end"]["status"] != "measured"
        and sessions[t["run"]["runId"]] != sessions[first["run"]["runId"]]
        and t["run"]["scenario"] == first["run"]["scenario"]
    )
    label = other["run"]["runId"]
    other.clear()
    other.update(copy.deepcopy(first))
    other["run"]["runId"] = label
    problems = lc.check(*case)["problems"]
    assert f"stamp_of_another_process:decision:{label}" in problems
    assert f"page_served_by_another_process:{label}" in problems
    assert any(p.startswith("alert_used_for_several_runs") for p in problems)
    sealed = study.assess_study(case[2], case[3], latency_traces=traces)
    assert sealed["verdict"] != "NOT_EVALUABLE"  # hence this check, before the study


@pytest.mark.parametrize("stage", ["observed", "decision", "persisted", "stored"])
def test_every_stamp_must_come_from_the_runs_own_process(case: Case, stage: str) -> None:
    _alert(case, _measured(case))["latency"][stage]["clockDomain"] = "sensor-proc/ffffffffffff"
    assert "stamp_of_another_process" in _found(case)


def test_a_page_of_a_restarted_server_is_refused(case: Case) -> None:
    _row(case, _measured(case))["servedClock"] = "sensor-proc/ffffffffffff"
    assert _found(case) == {"page_served_by_another_process"}


def test_a_decision_of_the_next_run_is_refused(case: Case) -> None:
    traces = case[0]
    first = _measured(case)
    following = traces[traces.index(first) + 1]
    alert = _alert(case, first)["id"]
    following["run"]["alertId"], first["run"]["alertId"] = alert, None
    assert {"decision_outside_this_run", "measured_without_alert"} <= _found(case)


@pytest.mark.parametrize(
    ("where", "change", "problem"),
    [
        ("alert", {"source": "live"}, "alert_of_another_source"),
        ("alert", {"detector": "beacon_periodicity"}, "detector_not_of_this_scenario"),
        (
            "alert",
            {"evidence": {"captureScope": lc.SYNTHETIC_SCOPE}},
            "synthetic_and_recorded_data_mixed",
        ),
        ("row", {"source": "offline_replay"}, "row_of_another_source"),
        ("row", {"visibleState": "hidden"}, "condition_differs"),
        ("row", {"visibleUtc": "2026-12-23T00:00:00.000Z"}, "clock_step_not_reported"),
        ("row", {"visibleClock": "sensor-proc/x"}, "visible_stamp_not_from_a_browser"),
    ],
)
def test_foreign_or_altered_records_are_refused(
    case: Case, where: str, change: Any, problem: str
) -> None:
    trace = _measured(case)
    (_alert if where == "alert" else _row)(case, trace).update(change)
    assert problem in _found(case)


def test_invented_numbers_and_an_impossible_order_are_refused(case: Case) -> None:
    trace = _measured(case)
    trace["segments"]["end_to_end"]["seconds"] -= 1
    trace["segments"]["onset_to_decision"]["seconds"] -= 1
    alert = _alert(case, trace)
    alert["latency"]["observed"] = _stamp(1e6) | {
        "clockDomain": alert["latency"]["decision"]["clockDomain"]
    }
    assert {
        "end_to_end_not_from_these_stamps",
        "decision_time_not_from_these_stamps",
        "stamps_out_of_order",
    } <= _found(case)


def test_missing_repeated_and_unknown_records_are_refused(case: Case) -> None:
    traces, exports, *_ = case
    dropped = traces.pop()
    traces.append(copy.deepcopy(traces[0]))
    foreign = copy.deepcopy(dropped)
    foreign["run"]["runId"] = "f" * 32
    traces.append(foreign)
    page = next(e for e in exports if e["rows"])
    page["rows"].append(copy.deepcopy(page["rows"][0]))
    again = copy.deepcopy(page)
    again["alerts"][0]["latency"]["decision"]["monotonic"] += 1
    again["rows"][0]["visibleUtc"] = "2026-12-22T10:00:11.500Z"
    exports.append(again)
    assert {
        "run_without_trace", "several_traces_for_run", "trace_of_no_completed_attack_run",
        "duplicate_row_in_export", "alert_stamps_differ_between_exports",
        "row_differs_between_exports",
    } <= _found(case)  # fmt: skip


def test_an_unmeasured_run_is_explained_and_never_dropped() -> None:
    exports, runs, refs = copy.deepcopy(_records("hidden"))
    missed = next(r for r in runs if r["scenario"] == "ddos")
    missed["observation"]["detected"] = []
    for export in exports:  # that run raised nothing, so no alert of it exists
        export["alerts"] = [a for a in export["alerts"] if a["id"] != f"al-{missed['seq']}"]
    out = lc.check(lt.build(exports, runs, refs), exports, runs, refs)
    c = out["coverage"]
    assert (out["usable"], c["measured"], c["coveragePercent"]) == (True, 0, 0.0)
    assert c["unmeasured"]["not_detected"] == 1
    assert c["unmeasured"]["k5_tab_not_visible"] > 1
    assert sum(c["unmeasured"].values()) == c["runs"] == 84


def test_synthetic_chains_can_be_checked_but_never_used(case: Case) -> None:
    for export in case[1]:
        for alert in export["alerts"]:
            alert["evidence"] = {"captureScope": lc.SYNTHETIC_SCOPE}
    out = lc.check(*case, synthetic=True)
    assert (out["consistent"], out["usable"], out["synthetic"]) == (True, False, True)


def test_the_check_changes_no_rule() -> None:
    assert "latency_check.py" not in pr.EVALUATION_SOURCES
    assert pr.seal_problems() == []
    source = Path(__file__).resolve().parents[3] / "deploy/professional-live/live_alerts.py"
    assert re.search(r"^COOLDOWN_SECONDS = 300\.0\b", source.read_text(encoding="utf-8"), re.M)
