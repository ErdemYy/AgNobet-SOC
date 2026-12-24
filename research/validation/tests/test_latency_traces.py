"""Latency trace builder on constructed stamps (not measurements of a lab run)."""

import copy
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from research.validation import attack_lab_adapter as ad
from research.validation import lab, study
from research.validation import latency_traces as lt
from research.validation import preregistration as pr
from research.validation.tests.test_final2_study import _plan

ROW = json.loads((Path(__file__).parent / "latency_row.json").read_text(encoding="utf-8"))
T0 = datetime(2026, 12, 22, 10, 0, tzinfo=UTC).timestamp()  # sensor monotonic 1000.0
DOMAIN = "sensor-proc/aaaaaaaaaaaa"


def _utc(second: float) -> str:
    return datetime.fromtimestamp(T0 + second, UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _stamp(second: float, stage: str = "s") -> dict[str, Any]:
    return {
        "stage": stage,
        "utc": _utc(second),
        "utcDomain": "sensor-host-utc",
        "monotonic": 1000 + second,
        "clockDomain": DOMAIN,
        "clockSource": "perf_counter",
    }


def _alert(second: float = 8.0, detector: str = "distributed_flood", aid: str = "al-1") -> Any:
    return {
        "id": aid,
        "source": "lab_live",
        "detector": detector,
        "latency": {
            "observed": _stamp(second - 0.001),
            "decision": _stamp(second),
            "persisted": _stamp(second + 0.002),
            "stored": _stamp(second + 0.010),
        },
    }


def _run(n: int, start: float, scenario: str = "ddos", completion: str = "completed") -> Any:
    ref = {
        "hash": f"h{n}",
        "completion": completion,
        "startedUtc": _utc(start),
        "endedUtc": _utc(start + 15),
        "clock": {
            "domain": DOMAIN,
            "startedMonotonic": 1000 + start,
            "endedMonotonic": 1015 + start,
        },
    }
    return {"seq": n, "runId": f"r{n}", "scenario": scenario, "reference": {"hash": f"h{n}"}}, ref


def _export(alerts: list[Any], rows: list[Any], origin: str = "http://127.0.0.1:47631") -> Any:
    return {"schema": lt.EXPORT_SCHEMA, "origin": origin, "alerts": alerts, "rows": rows}


def _one(alert: Any = None, row: Any = None, **export: Any) -> dict[str, Any]:
    run, ref = _run(0, 0.0)
    alert = alert or _alert()
    rows = [ROW if row is None else row]
    (trace,) = lt.build([_export([alert], rows, **export)], [run], [ref])
    return trace


def test_a_complete_trace_measures_every_stage_and_is_valid() -> None:
    t = _one()
    seg = t["segments"]
    assert {n: s["status"] for n, s in seg.items()} == dict.fromkeys(seg, "measured")
    assert seg["detection"]["seconds"] == pytest.approx(0.001)
    assert seg["detection"]["clock"] == "monotonic"
    assert seg["persistence"]["seconds"] == pytest.approx(0.010)
    assert seg["end_to_end"] == {
        "seconds": 10.5,
        "uncertainty": 0.02,
        "status": "measured",
        "clock": "utc",
        "kind": "detection_latency",
    }
    assert t["transport"]["stored_to_served"]["seconds"] == pytest.approx(2.39)
    assert t["transport"]["served_to_visible"]["seconds"] == pytest.approx(0.1)
    assert t["transport"]["served_to_visible"]["uncertainty"] == 0.02
    assert pr.latency_trace_reasons(t["conditions"]) == []
    assert t["conditions"]["utcMonotonicDisagreementSeconds"] < 0.001


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"visibleState": "hidden", "visibleSinceUtc": None}, "k5_tab_not_visible"),
        # Hidden for a while after the alert was stored, visible again when it was stamped.
        ({"visibleSinceUtc": _utc(9)}, "k5_tab_hidden_after_alert_persisted"),
        ({"visibleSinceUtc": "2026-12-22 09:59"}, "k5_tab_hidden_after_alert_persisted"),
        ({"visibleUtc": _utc(12.5)}, "k5_wall_clock_step"),
        ({"visibleClock": "browser/x"}, "k5_utc_monotonic_disagreement"),
    ],
)
def test_an_invalid_browser_condition_is_counted_not_hidden(change: Any, reason: str) -> None:
    t = _one(row=ROW | change)
    assert reason in pr.latency_trace_reasons(t["conditions"])
    after = lt.report([t])["endToEndAfterK5"]
    assert (after["traces"], after["measured"]) == (1, 0)
    assert sum(after["unmeasured"].values()) == 1


def test_a_browser_on_another_host_is_not_comparable() -> None:
    t = _one(origin="http://192.0.2.7:47631")
    assert pr.latency_trace_reasons(t["conditions"]) == ["k5_not_same_host"]


@pytest.mark.parametrize(
    "bad", [None, "", "12.5", {"utc": "x"}, _stamp(8) | {"monotonic": float("nan")}]
)
def test_missing_or_malformed_stamps_are_missing_stages(bad: Any) -> None:
    alert = _alert()
    alert["latency"]["observed"] = bad
    t = _one(alert)
    assert t["segments"]["detection"]["status"] == "stage_missing"
    assert t["segments"]["end_to_end"]["status"] == "measured"
    alert = _alert()
    alert["latency"]["persisted"] = bad
    assert "k5_tab_hidden_after_alert_persisted" in pr.latency_trace_reasons(
        _one(alert)["conditions"]
    )


def test_without_a_store_time_the_record_time_is_used() -> None:
    alert = _alert()
    del alert["latency"]["stored"]
    assert _one(alert)["segments"]["persistence"]["seconds"] == pytest.approx(0.002)


def test_a_server_clock_step_and_an_impossible_order_invalidate_the_trace() -> None:
    alert = _alert()
    for k in ("decision", "persisted", "stored", "observed"):
        alert["latency"][k] = alert["latency"][k] | {"utc": _utc(8.2)}
    assert "k5_wall_clock_step" in pr.latency_trace_reasons(_one(alert)["conditions"])
    # Shown before it was stored: both clocks of the browser agree with each other, yet it is false.
    early = ROW | {"visibleUtc": "2026-12-22T10:00:05.000Z", "visibleMonotonic": "65.0"}
    t = _one(row=early)
    assert t["segments"]["presentation"]["status"] == "negative_interval"
    assert pr.latency_trace_reasons(t["conditions"]) == ["k5_wall_clock_step"]


def test_every_completed_attack_run_has_exactly_one_trace() -> None:
    plan = [
        _run(0, 0.0),
        _run(1, 60.0),  # merged by the alert engine into al-1: no new row
        _run(2, 120.0, "syn_flood"),  # missed
        _run(3, 180.0, "normal"),
        _run(4, 240.0, "ddos", "aborted"),
        _run(5, 300.0, "syn_flood"),
    ]
    alerts = [_alert(), _alert(308.0, "single_source_flood", "al-2")]
    export = _export(alerts, [ROW])
    traces = lt.build([export, copy.deepcopy(export)], [p[0] for p in plan], [p[1] for p in plan])
    assert [(t["run"]["runId"], t["run"]["alertId"], t["run"]["note"]) for t in traces] == [
        ("r0", "al-1", None),
        ("r1", None, "no_new_alert_earlier_alert_exists"),
        ("r2", None, "no_alert"),
        ("r5", "al-2", None),
    ]
    out = lt.report(traces)["endToEndAfterK5"]
    assert (out["traces"], out["measured"], out["unmeasured"]) == (4, 1, {"stage_missing": 3})
    # Below six measured traces there is no interval, so the sealed target cannot be met.
    assert out["medianCi95Seconds"] is None


def test_an_alert_of_another_process_or_source_is_never_used() -> None:
    for change in ({"source": "live"}, {"detector": "beacon_periodicity"}):
        assert _one(_alert() | change)["run"]["alertId"] is None
    other = _alert()
    other["latency"]["decision"] |= {"clockDomain": "sensor-proc/bbbbbbbbbbbb"}
    assert _one(other)["run"]["alertId"] is None


def test_the_builder_changes_no_sealed_file() -> None:
    assert "latency_traces.py" not in pr.EVALUATION_SOURCES
    assert pr.seal_problems() == []


def _records(visible_state: str) -> tuple[list[Any], list[Any], list[Any]]:
    """180 constructed runs: page exports, run archive and reference log."""
    runs, refs, exports = [], [], []
    prev_run = prev_ref = lab.GENESIS
    second, session = 0.0, ""
    last: dict[str, float] = {}
    opened: dict[str, dict[str, Any]] = {}
    page: dict[str, Any] = {}
    for n, (run, ref) in enumerate(_plan()):
        if run["processSession"] != session:
            session, last = run["processSession"], {}
            page = _export([], [])
            exports.append(page)
        domain = "sensor-proc/" + session[-12:]
        ref["clock"] |= {
            "domain": domain,
            "startedMonotonic": 1000 + second,
            "endedMonotonic": 1015 + second,
        }
        ref |= {"startedUtc": _utc(second), "endedUtc": _utc(second + 15)}
        ref |= {"seq": n, "prev": prev_ref}
        ref["hash"] = prev_ref = lab.sha256({k: v for k, v in ref.items() if k != "hash"})
        run |= {"seq": n, "prev": prev_run, "runId": f"{n:032x}", "startedAt": _utc(second - 2)}
        run["reference"] = {"hash": ref["hash"], "processSession": session}
        for d in run["observation"]["detected"]:
            d["firstWindowEnd"] = _utc(second + 8)
        run["hash"] = prev_run = lab.sha256({k: v for k, v in run.items() if k != "hash"})
        runs.append(run)
        refs.append(ref)
        for detector in ad.SCENARIOS[run["scenario"]]["detectors"]:
            # The product merges a repeat within 300 s into the open alert.
            if detector not in last or second - last[detector] > 300:
                alert = _alert(second + 8, detector, f"al-{n}")
                for k in ("observed", "decision", "persisted", "stored"):
                    alert["latency"][k] = alert["latency"][k] | {"clockDomain": domain}
                opened[detector] = alert
                page["alerts"].append(alert)
                page["rows"].append(
                    ROW
                    | {
                        "alertId": f"al-{n}",
                        "visibleUtc": _utc(second + 10.5),
                        "visibleMonotonic": str(second + 70.5),
                        "servedUtc": _utc(second + 10.4),
                        "servedMonotonic": str(1010.4 + second),
                        "servedClock": domain,
                        "visibleState": visible_state,
                    }
                )
            else:
                opened[detector]["occurrences"] = opened[detector].get("occurrences", 1) + 1
            last[detector] = second
        second += 40
    return exports, runs, refs


def _study(visible_state: str) -> dict[str, Any]:
    exports, runs, refs = _records(visible_state)
    traces = lt.build(exports, runs, refs)
    return study.assess_study(runs, refs, latency_traces=traces)


def test_records_traces_and_sealed_study_fit_together() -> None:
    out = _study("visible")
    assert (out["verdict"], out["complete"], out["deviations"]) == ("TARGETS_MET", True, {})
    latency = out["assessment"]["latency"]
    # Every attack run is counted; merged repeats are unmeasured, not dropped.
    assert latency["traces"] == 84
    assert 6 <= latency["measured"] < 84
    assert latency["unmeasured"] == {"stage_missing": 84 - latency["measured"]}
    assert latency["maxUncertaintySeconds"] == 0.02
    # The same study in a background tab has no valid latency and cannot pass.
    hidden = _study("hidden")
    assert hidden["verdict"] == "TARGETS_NOT_MET"
    assert hidden["assessment"]["latency"]["measured"] == 0
    assert hidden["assessment"]["latency"]["unmeasured"]["k5_tab_not_visible"] >= 6
