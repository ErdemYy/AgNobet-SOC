"""MASTER-05. The offline event check on small invented tables; all numbers worked out by hand."""

import copy
import json
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from research.ai import iot23, sensor
from research.validation import offline_events as oe
from research.validation import offline_events_examples as ex
from research.validation.offline_events_examples import alert, event, signal, table

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = oe.FIXTURES / "offline_events"
SCAN = "portscan_behavior"
SEEN = [{"start": 0, "end": 1000, "state": "ok"}]
CLASS_MAP = {"scan": "port_scan", "flood": "dos", "tunnel": "dns_tunnel", "bot": "botnet"}


def counts(name: str = "port_scan", **parts: Any) -> dict[str, Any]:
    rows = table(0, 1000, **({"visibility": SEEN} | parts))
    assert oe.table_problems(rows, {"classMap": CLASS_MAP}) == []
    return oe.evaluate(rows, {"classMap": CLASS_MAP}, 10)["perClass"][name]


def approved() -> dict[str, Any]:
    plan = json.loads(oe.PLAN.read_text(encoding="utf-8"))
    return plan | {
        "status": "APPROVED", "approvalReference": "invented, for this test only",
        "codeSha256": oe.code_sha256(),
    }  # fmt: skip


def result(tmp_path: Path, tables: dict[str, Any], plan: Any = None, **more: Any) -> dict[str, Any]:
    plan = plan or json.loads(oe.PLAN.read_text(encoding="utf-8"))
    return oe.run(ex.write(tmp_path / "in", tables, **more), plan)


# -------------------------------------------------------------------------------------- matching
def test_exact_match_and_delay() -> None:
    c = counts(events=[event("e", "scan", 100, 110)], alerts=[alert("a", SCAN, 100, 110)])
    assert (c["tp"], c["fn"], c["fp"], c["repeatNotices"]) == (1, 0, 0, 0)
    assert c["delaySeconds"] == {"measured": 1, "notMeasured": 0, "median": 10, "max": 10}


def test_a_repeated_notice_is_neither_a_second_hit_nor_a_false_alarm() -> None:
    twice = [alert("a", SCAN, 100, 110), alert("b", SCAN, 115, 125)]
    c = counts(events=[event("e", "scan", 100, 130)], alerts=twice)
    assert (c["tp"], c["fn"], c["fp"], c["repeatNotices"]) == (1, 0, 0, 1)


def test_one_alert_over_two_events_is_credited_once() -> None:
    both = [event("e1", "scan", 100, 110), event("e2", "scan", 130, 140)]
    c = counts(events=both, alerts=[alert("a", SCAN, 100, 140)])
    assert (c["tp"], c["fn"], c["fp"]) == (1, 1, 0)
    assert c["missedBecause"] == {"covered_by_an_alert_credited_to_another_event": 1}


@pytest.mark.parametrize("turn", [False, True])
def test_as_many_pairs_as_possible_in_any_order(turn: bool) -> None:
    # "wide" fits both events, "narrow" only the first: a greedy choice would lose the second event.
    events = [event("e1", "scan", 100, 110), event("e2", "scan", 200, 210)]
    alerts = [alert("wide", SCAN, 90, 210), alert("narrow", SCAN, 95, 110)]
    if turn:
        events, alerts = events[::-1], alerts[::-1]
    c = counts(events=events, alerts=alerts)
    assert (c["tp"], c["fn"], c["repeatNotices"]) == (2, 0, 0)


def test_a_long_chain_of_events_needs_no_recursion() -> None:
    n = 3000
    events = [event(f"e{i:05}", "scan", i * 100, i * 100 + 10) for i in range(n)]
    alerts = [alert(f"a{i:05}", SCAN, i * 100 - 95, i * 100 + 5) for i in range(1, n)]
    alerts.append(alert("z", SCAN, 0, 5))
    named = [e | {"class": "port_scan"} for e in events]
    assert len(oe.match(alerts, named, 10)) == n


def test_missed_event_and_its_reason() -> None:
    held = [signal("s", SCAN, 100, 110, "abstained")]
    one = [event("e", "scan", 100, 110)]
    assert counts(events=one)["missedBecause"] == {"no_signal": 1}
    assert counts(events=one, signals=held)["missedBecause"] == {
        "signal_without_alert:abstained": 1
    }


def test_wrong_class_is_a_miss_there_and_a_false_alarm_here() -> None:
    parts = {"events": [event("e", "flood", 100, 110)], "alerts": [alert("a", SCAN, 100, 110)]}
    assert (counts(**parts)["fpOtherClass"], counts(**parts)["tp"]) == (1, 0)
    assert counts("dos", **parts)["fn"] == 1


@pytest.mark.parametrize(("start", "tp"), [(120, 1), (120.001, 0), (90, 1), (79, 0)])
def test_the_tolerance_includes_its_edge(start: float, tp: int) -> None:
    end = start if start > 100 else start + 1
    if start == 90:
        end = 90
    c = counts(events=[event("e", "scan", 100, 110)], alerts=[alert("a", SCAN, start, end)])
    assert c["tp"] == tp


def test_unlabelled_and_uncertain_time_are_never_normal() -> None:
    parts = {
        "events": [event("u", "scan", 500, 510, "uncertain")],
        "normal": [{"start": 0, "end": 100}],
        "alerts": [alert("a", SCAN, 505, 508), alert("b", SCAN, 700, 710),
                   alert("c", SCAN, 95, 105)],
    }  # fmt: skip
    c = counts(**parts)
    assert c["fp"] == 0
    assert (c["alertsOnUncertainLabels"], c["alertsInUnlabelledTime"]) == (1, 2)


@pytest.mark.parametrize(
    ("visibility", "why"),
    [
        ([{"start": 0, "end": 1000, "state": "lost"}], "visibility_lost"),
        ([{"start": 0, "end": 1000, "state": "capacity"}], "capacity_loss"),
        ([{"start": 0, "end": 1000, "state": "one_way"}], "one_way"),
        ([*SEEN, {"start": 100, "end": 101, "state": "lost"}], "no_signal_partly_visibility_lost"),
        ([], "visibility_not_measured"),
        ([{"start": 0, "end": 105, "state": "ok"}], "visibility_not_measured"),
    ],
)
def test_lost_visibility_stays_in_the_denominator(visibility: list[Any], why: str) -> None:
    c = counts(events=[event("e", "scan", 100, 110)], visibility=visibility)
    assert (c["fn"], c["missedBecause"]) == (1, {why: 1})


def test_missing_direction_and_missing_decision_time_are_reported() -> None:
    given = [alert("a", SCAN, 100, 110, direction="unknown", decidedAt=None)]
    c = counts(events=[event("e", "scan", 100, 110)], alerts=given)
    assert c["alertsWithoutBothDirections"] == 1
    assert c["delaySeconds"] == {"measured": 0, "notMeasured": 1, "median": None, "max": None}


def test_a_detector_of_two_classes_hits_only_the_class_of_the_event() -> None:
    parts = {"events": [event("e", "tunnel", 1, 9)], "alerts": [alert("a", "dns_anomaly", 1, 9)]}
    assert counts("dns_tunnel", **parts)["tp"] == 1
    dga = counts("dga", **parts)
    assert (dga["tp"], dga["fp"], dga["hitsForAnotherClass"]) == (0, 0, 1)


# ------------------------------------------------------------------------------------------ rates
def test_zero_denominators_are_null_with_a_reason() -> None:
    cell = {"tp": 0, "fp": 0, "fn": 0, "fpInNormalTime": 0, "supported": True}
    out = oe.arithmetic([cell], 0)
    assert [out[k] for k in ("precision", "recall", "f1", "falseAlarmsPerNormalHour")] == [None] * 4
    assert out["reasons"]["recall"] == "zero_denominator"
    assert out["trueNegatives"] is None


def test_an_unsupported_class_gets_no_rate_at_all() -> None:
    c = counts("botnet", events=[event("e", "bot", 1, 9)])
    assert (c["supported"], c["fn"]) == (False, 1)
    assert oe.arithmetic([c], 3600)["reasons"]["recall"] == "class_not_supported"


def test_the_example_by_hand(tmp_path: Path) -> None:
    out = result(tmp_path, ex.example())
    first = out["sources"][0]
    assert first["label"] == "TEST / OFFLINE"
    assert first["counts"]["alertVerdicts"] == {
        "hit": 1, "in_normal_time": 1, "other_class": 1, "repeat_notice": 1,
        "uncertain_label": 1, "unlabelled_time": 1,
    }  # fmt: skip
    scan = first["testArithmetic"]["port_scan"]
    assert (scan["precision"], scan["recall"], scan["f1"]) == (0.5, 0.3333, 0.4)
    assert scan["falseAlarmsPerNormalHour"] == 0.0  # its false alarm was not in normal time
    assert first["testArithmetic"]["dos"]["falseAlarmsPerNormalHour"] == 2.0  # one in half an hour
    assert out["rates"] is None


def test_only_the_whole_set_of_conditions_opens_a_rate(tmp_path: Path) -> None:
    def tables(count: int) -> dict[str, Any]:
        rows = {}
        for shift, name in enumerate(("site-a", "site-b")):
            at = [100 * i + shift for i in range(count)]
            rows[name] = table(
                0, 10000,
                events=[event(f"e{t}", "scan", t, t + 10) for t in at],
                alerts=[alert(f"a{t}", SCAN, t, t + 10) for t in at[1:]],
                normal=[{"start": t + 50, "end": t + 60} for t in at],
                visibility=[{"start": 0, "end": 10000, "state": "ok"}],
            )  # fmt: skip
        return rows

    good = {
        "use": "evaluation", "synthetic": False, "labelMethod": "independent_event_log",
        "permission": "invented, for this test only",
    }  # fmt: skip
    more = {"site_a": good, "site_b": good}
    out = result(tmp_path / "1", tables(15), approved(), **more)
    assert out["rates"]["port_scan"]["recall"] == round(28 / 30, 4)
    assert set(out["rates"]["port_scan"]["perGroup"]) == {"site-a", "site-b"}
    assert out["rates"]["dos"] is None
    out = result(tmp_path / "2", tables(14), approved(), **more)
    assert out["rates"]["port_scan"] is None
    assert out["sampleShortfall"]["port_scan"][0] == "min_positive_units_28_of_30"
    changes: dict[str, Any] = {
        "development_input": {"use": "development"},
        "already_seen": {"seenIn": ["AI-02A"]},
        "rule_chosen_on_this_input": {"chosenByLooking": ["spread rule"]},
        "label_not_independent": {"labelMethod": "schedule"},
        "label_from_an_evaluated_detector": {"labelledBy": [SCAN]},
        "independence_unknown": {"groupId": None},
        "licence_not_recorded": {"license": "unknown"},
        "no_permission_for_this_evaluation": {"permission": None},
    }
    for why, change in changes.items():
        out = result(
            tmp_path / why, tables(1), approved(), site_a=good | change, site_b=good | change
        )
        assert why in out["rateReasons"]
        assert out["rates"] is None
    assert "plan_is_a_draft" in result(tmp_path / "3", tables(1), None, **more)["rateReasons"]
    old = approved() | {"codeSha256": "0" * 64}
    assert (
        "plan_belongs_to_other_code"
        in result(tmp_path / "4", tables(1), old, **more)["rateReasons"]
    )


def test_the_shipped_plan_is_a_draft_that_nobody_approved() -> None:
    plan = json.loads(oe.PLAN.read_text(encoding="utf-8"))
    assert (plan["status"], plan["approvalReference"], plan["codeSha256"]) == ("DRAFT", None, None)


# -------------------------------------------------------------------------------------- acceptance
@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"captureId": "c"}, "one_capture_in_two_groups"),
        ({"captureId": "c", "groupId": None}, "one_capture_in_two_groups"),
        ({"environment": "one place"}, "overlapping_time_in_one_environment"),
    ],
)
def test_one_capture_in_two_files_is_found(tmp_path: Path, change: Any, problem: str) -> None:
    out = result(tmp_path, ex.example(), example_everyday=change, example_quiet=change)
    assert [p["problem"] for p in out["crossProblems"]] == [problem]
    assert all("shares_material_with_another_source" in s["rateBlockers"] for s in out["sources"])


def test_the_same_file_and_a_group_on_both_sides_are_found(tmp_path: Path) -> None:
    rows = ex.example()["example-quiet"]
    out = result(
        tmp_path,
        {"x": rows, "y": rows},
        x={"groupId": "g"},
        y={"groupId": "g", "use": "evaluation"},
    )
    assert {p["problem"] for p in out["crossProblems"]} == {
        "same_file_twice", "development_and_evaluation_share_a_group",
    }  # fmt: skip


def test_a_contradicting_label_rejects_the_source(tmp_path: Path) -> None:
    rows = table(0, 100, events=[event("e", "scan", 10, 20)], normal=[{"start": 15, "end": 40}])
    row = result(tmp_path, {"x": rows})["sources"][0]
    assert row["problems"] == ["label_contradiction_event_in_normal_time"]
    assert row["counts"] is None


@pytest.mark.parametrize(
    ("damage", "problem"),
    [
        (lambda t: t.pop("alerts"), "table_fields"),
        (lambda t: t["alerts"][0].update(start="x"), "alerts_time"),
        (lambda t: t["alerts"][0].update(start=float("nan")), "alerts_time"),
        (lambda t: t["alerts"][0].update(end=0), "alerts_time"),
        (lambda t: t["alerts"].append(t["alerts"][0]), "alerts_id"),
        (lambda t: t["alerts"][0].update(detector="new"), "alerts_detector"),
        (lambda t: t["alerts"][0].pop("direction"), "alerts_direction"),
        (lambda t: t["events"][0].update(label="?"), "events_label"),
        (lambda t: t["events"].append(3), "events_time"),
        (lambda t: t["visibility"][0].update(state="fine"), "visibility_state"),
    ],
)
def test_damaged_tables_are_refused(damage: Any, problem: str) -> None:
    rows = copy.deepcopy(ex.example()["example-everyday"])
    damage(rows)
    found = oe.table_problems(rows, ex.source("x", ""))
    assert problem in found


def test_changed_corrupt_and_missing_files(tmp_path: Path) -> None:
    path = ex.write(tmp_path, ex.example())
    plan = json.loads(oe.PLAN.read_text(encoding="utf-8"))
    (tmp_path / "example-quiet.json").write_text("{", encoding="utf-8")
    (tmp_path / "example-everyday.json").unlink()
    found = [s["problems"] for s in oe.run(path, plan)["sources"]]
    assert found == [["file_missing"], ["sha256_mismatch"]]
    held = json.loads(path.read_text(encoding="utf-8"))
    held["sources"][1]["sha256"] = oe.digest(tmp_path / "example-quiet.json")
    held["sources"][0]["file"] = "model.pkl"
    path.write_text(json.dumps(held), encoding="utf-8")
    found = [s["problems"] for s in oe.run(path, plan)["sources"]]
    assert found == [["not_a_json_table"], ["corrupt_json"]]
    held["sources"][0].pop("license")
    path.write_text(json.dumps(held), encoding="utf-8")
    assert oe.run(path, plan)["manifestProblems"] == ["source_0:fields"]


def test_the_exclusion_rules_are_those_of_the_ai_work() -> None:
    assert set(oe.RESERVED) == set(iot23.RESERVED)
    assert oe.LAB_MARKERS == sensor.LAB_MARKERS


@pytest.mark.parametrize("name", sorted(oe.RESERVED))
def test_reserved_recordings_are_refused_by_name_before_any_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    path = ex.write(tmp_path, {"x": table(0, 1)}, x={"origin": f"IoT-23 {name}"})
    monkeypatch.setattr(oe, "digest", lambda _: pytest.fail("a reserved file was read"))
    row = oe.run(path, json.loads(oe.PLAN.read_text(encoding="utf-8")))["sources"][0]
    assert row["problems"] == ["reserved_recording_not_opened"]


# ----------------------------------------------------------------------------------------- command
def test_two_runs_agree_and_nothing_is_sent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(socket, "socket", lambda *_, **__: pytest.fail("network used"))
    a, b = (oe.main(FIXTURES / "manifest.json", tmp_path / n) for n in ("a", "b"))
    assert a["stableSha256"] == b["stableSha256"]
    assert a["result"] == b["result"]
    text = (tmp_path / "a/summary.md").read_text(encoding="utf-8")
    assert "**yok (null)**" in text
    assert "TEST / OFFLINE" in text


def test_the_command_and_the_tracked_example_are_current(tmp_path: Path) -> None:
    ex.write(tmp_path / "again", ex.example())
    for path in FIXTURES.iterdir():
        assert (
            path.read_bytes().replace(b"\r\n", b"\n")
            == (tmp_path / "again" / path.name).read_bytes()
        )
    done = subprocess.run(  # noqa: S603 - this interpreter, this module
        [sys.executable, "-m", "research.validation.offline_events",
         str(FIXTURES / "manifest.json"), str(tmp_path / "out")],
        cwd=ROOT, capture_output=True, check=False,
    )  # fmt: skip
    assert done.returncode == 0
    assert (tmp_path / "out/result.json").is_file()


def test_the_detector_list_is_the_one_of_the_product() -> None:
    from research.detection.release_parity import module

    live = module("live_ids", None).DETECTORS
    alerting = {name for name, spec in live.items() if spec["liveAlert"]}
    assert alerting == set(oe.DETECTOR_CLASSES)
    assert len(oe.CLASSES) == 13
