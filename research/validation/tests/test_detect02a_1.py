"""DETECT-02A.1: Attack Lab adapter, reference label log, latency contract, preregistration."""

import ast
import copy
import json
from pathlib import Path
from typing import Any

import pytest

from research.validation import attack_lab_adapter as ad
from research.validation import lab
from research.validation import preregistration as pr
from research.validation import reference_log as rl
from research.validation.latency import (
    Clock,
    LatencyContractError,
    Stamp,
    interval,
    measure,
    median_ci_ranks,
    summarise,
)

ROOT = Path(__file__).resolve().parents[3]
FIX = ROOT / "research/validation/fixtures"
REAL = FIX / "attack_lab_2026-12-15_state.json"
SYN = FIX / "attack_lab_synthetic_state.json"
REFLOG = FIX / "reference_log_synthetic.jsonl"
DRAFT1 = "ef77375fa03bc60dcc37339eb9baefe884a6d19037520cd08356b78def4b0be6"
T0 = 1796119200.0


def _load(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


# ------------------------------------------------------------------ adapter
def test_scenario_map_matches_attack_lab_source() -> None:
    tree = ast.parse((ROOT / "deploy/professional-live/attack_lab.py").read_text(encoding="utf-8"))
    node = next(
        n
        for n in tree.body
        if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "SCENARIOS" for t in n.targets)
    )
    assert isinstance(node.value, ast.Dict)
    source: dict[str, list[str]] = {}
    for k, v in zip(node.value.keys, node.value.values, strict=True):
        assert isinstance(k, ast.Constant)
        assert isinstance(v, ast.Dict)
        keys = [ast.literal_eval(x) for x in v.keys if x is not None]
        assert isinstance(k.value, str)
        source[k.value] = ast.literal_eval(v.values[keys.index("expected")])
    assert {k: list(s["detectors"]) for k, s in ad.SCENARIOS.items()} == source


def test_existing_record_is_never_independent_and_failed_runs_are_listed() -> None:
    out = ad.adapt(_load(REAL), source_name=REAL.name)
    assert out["accepted"] == 1
    assert out["rejectedByReason"] == {"run_lab_capture_not_running": 8}
    assert out["source"]["historySummaryOnly"] == 9
    result = out["report"]["results"][ad.MECHANISM]
    assert result["labelSources"] == ["schedule_context"]
    assert result["negativeControls"]["falseAlarmRate"] is None
    assert result["perClass"] == {}


def test_synthetic_report_with_reference_log() -> None:
    out = ad.adapt(_load(SYN), rl.load(REFLOG), source_name=SYN.name)
    assert out["accepted"] == 5
    assert out["rejectedByReason"] == {
        "isolation_not_verified": 1,
        "malformed_record": 1,
        "reference_run_aborted": 1,
        "run_lab_capture_not_running": 1,
    }
    rows = {e["record"]["scenario_id"]: e["record"] for e in out["ledger"]}
    # Synthetic labels are 'constructed': they can never open the metric gate.
    assert {r["reference"]["source"] for r in rows.values()} == {"constructed"}
    syn = rows["attack_lab/syn_flood"]["observation"]
    assert syn["observed_class"] == "dos"
    assert list(syn["detectors"]) == ["portscan_behavior", "single_source_flood"]
    lat = {
        k: next(x for x in r["latency"] if x["kind"] == "packet_time")["seconds"]
        for k, r in rows.items()
    }
    assert lat["attack_lab/syn_flood"] == 12.0
    assert lat["attack_lab/ddos"] is None
    for r in out["report"]["results"][ad.MECHANISM]["perClass"].values():
        assert r["metricGate"] == "NOT_MET"
        assert r["recall"] is None


def test_adapter_output_is_reproducible() -> None:
    a = json.dumps(ad.adapt(_load(SYN), rl.load(REFLOG)), sort_keys=True)
    b = json.dumps(ad.adapt(_load(SYN), rl.load(REFLOG)), sort_keys=True)
    assert a == b


def test_udp_flood_without_two_way_visibility_is_rejected_not_scored() -> None:
    out = ad.adapt(_load(SYN))  # no reference log: visibility unknown
    assert {"scenario": "udp_flood", "reason": "coverage_requirement_unmet"} in out["rejected"]


def test_label_does_not_depend_on_sensor_output() -> None:
    report = _load(SYN)
    flipped = copy.deepcopy(report)
    flipped["results"]["portscan"]["detected"] = []
    flipped["results"]["portscan"]["missed"] = ["portscan_behavior"]
    flipped["results"]["portscan"]["verdict"] = "fail"
    refs = rl.load(REFLOG)

    def ref(r: dict[str, Any]) -> dict[str, Any]:
        rows = {e["record"]["scenario_id"]: e["record"] for e in ad.adapt(r, refs)["ledger"]}
        row: dict[str, Any] = rows["attack_lab/portscan"]
        return row

    a, b = ref(report), ref(flipped)
    assert a["reference"] == b["reference"]
    assert a["observation"]["disposition"] == "candidate"
    assert b["observation"]["disposition"] == "no_candidate"


def _ref_entries(
    tmp_path: Path, specs: list[tuple[str, str | None, float, float]]
) -> list[dict[str, Any]]:
    w = rl.ReferenceLogWriter(tmp_path / "r.jsonl", pr.digest())
    for sid, cls, start, dur in specs:
        w.append(
            runGroup="test/group-a",
            scenarioId="attack_lab/" + sid,
            scenarioVersion=1,
            expectedClass=cls,
            referenceSource="attacker_generator_log",
            startedUtc=rl.iso_utc(start),
            endedUtc=rl.iso_utc(start + dur),
            clock={"domain": "gen/boot-1", "startedMonotonic": 10.0, "endedMonotonic": 10.0 + dur},
            visibility={"coverage": "unknown", "snaplen": 128, "path": "loopback"},
            completion="completed",
            counters={},
        )
    return rl.load(tmp_path / "r.jsonl")


def test_reference_matching_rejections(tmp_path: Path) -> None:
    report = _load(SYN)
    two = _ref_entries(
        tmp_path, [("portscan", "portscan", T0 + 101, 4), ("portscan", "portscan", T0 + 105, 4)]
    )
    out = ad.adapt(report, two)
    assert {"scenario": "portscan", "reason": "ambiguous_reference"} in out["rejected"]
    assert {"scenario": "normal", "reason": "no_matching_reference"} in out["rejected"]
    (tmp_path / "y").mkdir()
    mismatch = _ref_entries(tmp_path / "y", [("portscan", "dos", T0 + 102, 8)])
    out = ad.adapt(report, mismatch)
    assert {"scenario": "portscan", "reason": "reference_class_mismatch"} in out["rejected"]


def test_independent_reference_labels_the_session_independent(tmp_path: Path) -> None:
    refs = _ref_entries(tmp_path, [("portscan", "portscan", T0 + 102, 8)])
    report = {"results": {"portscan": _load(SYN)["results"]["portscan"]}, "history": []}
    out = ad.adapt(report, refs)
    rec = out["ledger"][0]["record"]
    assert rec["reference"]["source"] == "independent"
    assert rec["reference"]["capture_group"] == "test/group-a"
    # One group and one unit: the gate stays closed even with an independent label.
    gate = out["report"]["results"][ad.MECHANISM]["perClass"]["portscan"]
    assert "insufficient_independent_captures" in gate["metricBlockers"]


# ------------------------------------------------------------------ reference log
def test_static_reference_log_verifies_and_tampering_is_detected(tmp_path: Path) -> None:
    entries = rl.load(REFLOG)
    assert len(entries) == 7
    # The static log was written under preregistration draft 1 (DETECT-02A.1) and stays as recorded.
    assert {e["preregistrationSha256"] for e in entries} == {DRAFT1}
    lines = REFLOG.read_text(encoding="utf-8").splitlines()
    edited = json.loads(lines[2])
    edited["expectedClass"] = "ddos"
    for bad in (
        [lines[0], lines[1], json.dumps(edited), *lines[3:]],
        [lines[0], lines[2], lines[1], *lines[3:]],
        lines[1:],
    ):
        path = tmp_path / "bad.jsonl"
        path.write_text("\n".join(bad) + "\n", encoding="utf-8")
        with pytest.raises(rl.ReferenceLogError):
            rl.load(path)


def _entry(**over: Any) -> dict[str, Any]:
    base = dict(rl.load(REFLOG)[1])
    base.update(over)
    return base


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"verdict": "pass"}, "sensor fields"),
        ({"counters": {"detected": 3}}, "sensor fields"),
        ({"startedUtc": "2026-12-01T10:00:00+00:00"}, "UTC"),
        ({"endedUtc": None}, "completed run needs an end"),
        ({"referenceSource": "sensor"}, "referenceSource"),
        ({"completion": "maybe"}, "completion"),
        ({"visibility": {"coverage": "all", "snaplen": 128, "path": "loopback"}}, "visibility"),
        ({"clock": {"domain": "g", "startedMonotonic": 5.0, "endedMonotonic": 1.0}}, "backwards"),
    ],
)
def test_reference_record_validation(change: dict[str, Any], message: str) -> None:
    with pytest.raises(rl.ReferenceLogError, match=message):
        rl.validate(_entry(**change))


def test_clock_step_makes_a_run_unusable() -> None:
    entry = _entry(clock={"domain": "g", "startedMonotonic": 0.0, "endedMonotonic": 2.0})
    ref = rl.to_reference(entry, log_sha256="0" * 64)
    assert ref.timing["durationSeconds"] == 2.0  # durations from the monotonic clock only
    assert not ref.usable
    assert ref.reasons == ("wall_clock_step",)


def test_writer_chains_and_reopens(tmp_path: Path) -> None:
    entries = _ref_entries(tmp_path, [("normal", None, T0, 5), ("ddos", "ddos", T0 + 10, 5)])
    assert rl.verify(entries)
    assert entries[1]["prev"] == entries[0]["hash"]
    again = rl.ReferenceLogWriter(tmp_path / "r.jsonl", pr.digest())
    assert len(again.entries) == 2


# ------------------------------------------------------------------ latency
UTC_S = Clock("utc", "sensor-host", 0.05)
UTC_G = Clock("utc", "generator-host", 0.05)
MONO_S = Clock("monotonic", "sensor-host/boot-1")


def test_clock_kinds_never_mix() -> None:
    a = Stamp("packet_observed", 100.0, MONO_S, "pcap_header")
    assert interval(a, Stamp("detector_decision", T0, UTC_S, "live_ids"))["status"] == (
        "clock_kind_mismatch"
    )
    other = Clock("monotonic", "sensor-host/boot-2")
    assert interval(a, Stamp("detector_decision", 105.0, other, "live_ids"))["status"] == (
        "monotonic_domain_mismatch"
    )
    unsynced = Clock("utc", "browser")
    b = Stamp("alert_persisted", T0, UTC_S, "alert_store")
    assert interval(b, Stamp("frontend_visible", T0 + 1, unsynced, "frontend"))["status"] == (
        "utc_not_synchronised"
    )
    with pytest.raises(LatencyContractError):
        Clock("monotonic", "x", 0.1)
    with pytest.raises(LatencyContractError, match="outside the sensor"):
        Stamp("reference_onset", T0, UTC_S, "live_ids")


def _trace(env: str) -> list[Stamp]:
    return [
        Stamp("reference_onset", T0, UTC_G, "reference_log"),
        Stamp("packet_observed", T0 + 0.2, UTC_S, "pcap_header"),
        Stamp("packet_observed", 50.0, MONO_S, "live_ids"),
        Stamp("detector_decision", 58.0, MONO_S, "live_ids"),
        Stamp("detector_decision", T0 + 8.2, UTC_S, "live_ids"),
        Stamp("alert_persisted", 58.5, MONO_S, "alert_store"),
        Stamp("alert_persisted", T0 + 8.7, UTC_S, "alert_store"),
        Stamp("frontend_visible", T0 + 11.0, UTC_G, "frontend"),
    ]


def test_live_trace_segments() -> None:
    seg = measure("lab_live", _trace("lab_live"))["segments"]
    assert seg["detection"] == {
        "seconds": 8.0,
        "uncertainty": 0.0,
        "status": "measured",
        "clock": "monotonic",
        "kind": "detection_latency",
    }
    assert seg["end_to_end"]["seconds"] == 11.0
    assert seg["end_to_end"]["uncertainty"] == 0.0  # both on the generator-host clock
    assert seg["onset_to_decision"]["uncertainty"] == 0.1  # two hosts: sync errors add up
    assert seg["presentation"]["clock"] == "utc"


def test_offline_trace_is_processing_time_only() -> None:
    out = measure("offline_replay", _trace("offline_replay"))["segments"]
    assert {s["kind"] for s in out.values()} == {"offline_processing"}
    assert out["end_to_end"]["status"] == "requires_live_lab"
    summary = summarise([measure("offline_replay", _trace("x"))])
    assert summary["medianSeconds"] is None
    assert summary["unmeasured"] == {"not_live": 1}


def test_median_ci_ranks_are_exact() -> None:
    assert median_ci_ranks(5) is None
    assert median_ci_ranks(30) == [10, 21]
    assert median_ci_ranks(60) == [22, 39]


# ------------------------------------------------------------------ preregistration
DRAFT4 = "35ed8e48d2da6d0b7737f5385515153b257bb5c0414a89b06264aa06e76c7de9"


def test_targets_and_gate_are_pinned() -> None:
    assert pr.TARGETS == {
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
    assert lab.METRIC_GATE["min_positive_units"] == pr.TARGETS["min_positive_units_per_class"]
    assert lab.METRIC_GATE["min_independent_captures"] == 2
    # A change to targets, gate or decision rule after results must show up here in review.
    # Draft 1 (DETECT-02A.1, DRAFT1) used the point-estimate rule. Draft 2 (DETECT-02A.2) changes
    # only the proposed decision rule to O3 option B, before any lab result; targets are unchanged.
    assert pr.digest() != DRAFT1
    # Draft 2 (21e160b5...a50e10d) proposed option B. Draft 3 (9d97df3a...412340cf, 22 Dec)
    # added the group false-alarm rule, unrounded decisions and the dependence sensitivity.
    # Draft 4 (22 Dec, DETECT-02A.3) records decisions K1-K5. Targets unchanged throughout.
    assert lab.sha256(pr.draft_payload()) == pr.DRAFT_SHA256 == DRAFT4
    # Sealed as final version 1 (O3-M) with the same rules; see test_o3m_seal.py.
    assert pr.STATUS == "final"


def test_adequacy_is_computed() -> None:
    a = pr.adequacy()
    assert a["atMinimumSample"]["recallAllCorrectCi95"] == [0.8865, 1.0]
    assert a["atMinimumSample"]["falseAlarmZeroCi95"] == [0.0, 0.1135]
    assert a["atMinimumSample"]["maxMissesForRecallPointTarget"] == 3
    assert a["atMinimumSample"]["maxAlarmsForFalseAlarmPointTarget"] == 1
    assert a["unitsNeededForCiBound"] == {
        "recallLowerBoundAtTargetWithZeroMisses": 35,
        "falseAlarmUpperBoundAtTargetWithZeroAlarms": 73,
    }


def test_assess_is_not_evaluable_on_existing_data() -> None:
    out = ad.adapt(_load(REAL))
    reg = ad.registry()
    led = lab.Ledger(reg)
    led.entries = out["ledger"]
    res = pr.assess(led, ad.MECHANISM, integrity_ok=lab.Ledger.verify(led.entries))
    assert res["verdict"] == "NOT_EVALUABLE"
    assert res["perClass"] is None


def _gate_ledger(misses: int, abstain: int, neg_alarms: int) -> lab.Ledger:
    reg = ad.registry()
    led = lab.Ledger(reg)
    for g in range(2):
        for i in range(20):
            n = g * 20 + i
            if n < misses:
                obs = lab.Observation("no_candidate", None, (), None)
            elif n < misses + abstain:
                obs = lab.Observation("abstain", None, (), None)
            else:
                obs = lab.Observation("candidate", "portscan", ("portscan_behavior",), T0 + n + 5)
            ref = lab.ReferenceLabel("independent", "portscan", T0 + n, f"{n:064x}", f"g{g}")
            led.append(
                lab.Session(
                    "attack_lab/portscan",
                    1,
                    "m",
                    ref,
                    lab.Visibility("unknown", 128),
                    obs,
                    f"{n:064x}",
                )
            )
            nobs = (
                lab.Observation("candidate", "portscan", ("portscan_behavior",), T0 + n)
                if n < neg_alarms
                else lab.Observation("no_candidate", None, (), None)
            )
            nref = lab.ReferenceLabel("independent", None, T0 + n, f"{n + 100:064x}", f"g{g}")
            led.append(
                lab.Session(
                    "attack_lab/normal",
                    1,
                    "m",
                    nref,
                    lab.Visibility("unknown", 128),
                    nobs,
                    f"{n + 100:064x}",
                )
            )
    return led


# DETECT-02A.3 (K5): a latency trace counts only with its validity conditions recorded.
K5_OK = {
    "sameHost": True,
    "visibilityState": "visible",
    "visibleSinceUtc": "2026-12-22T09:00:00Z",
    "persistedUtc": "2026-12-22T10:00:00Z",
    "clockStep": False,
    "utcMonotonicDisagreementSeconds": 0.002,
}


def _live_traces(n: int, e2e: float) -> list[dict[str, Any]]:
    gen = Clock("utc", "gen", 0.01)
    return [
        measure(
            "lab_live",
            [
                Stamp("reference_onset", T0, gen, "reference_log"),
                Stamp("frontend_visible", T0 + e2e, gen, "frontend"),
            ],
        )
        | {"conditions": K5_OK}
        for _ in range(n)
    ]


def test_assess_counts_abstentions_as_misses() -> None:
    led = _gate_ledger(misses=1, abstain=2, neg_alarms=1)
    point = "point_estimate_with_reported_ci"
    res = pr.assess(led, "m", latency_traces=_live_traces(30, 9.0), integrity_ok=True, rule=point)
    pc = res["perClass"]["portscan"]
    assert pc["units"] == 40
    assert pc["truePositives"] == 37
    assert pc["abstain"] == 2
    assert pc["recall"] == 0.925
    assert pc["precision"] == round(37 / 38, 4)  # the alarm on a negative control counts
    assert res["negativeControls"]["falseAlarmRate"] == 0.025
    assert res["negativeControls"]["conservativeRateAbstainAsAlarm"] == 0.025
    assert res["latency"]["medianSeconds"] == 9.0
    assert res["verdict"] == "TARGETS_MET"
    worse = pr.assess(
        _gate_ledger(misses=2, abstain=3, neg_alarms=0),
        "m",
        latency_traces=_live_traces(30, 9.0),
        integrity_ok=True,
        rule=point,
    )
    assert worse["perClass"]["portscan"]["recall"] == 0.875
    assert worse["verdict"] == "TARGETS_NOT_MET"
    assert pr.assess(led, "m", integrity_ok=False)["verdict"] == "NOT_EVALUABLE"
    no_latency = pr.assess(led, "m", integrity_ok=True, rule=point)
    # The proposed CI rule is stricter: 37/40 has a recall lower bound of about 0.80.
    strict = pr.assess(led, "m", latency_traces=_live_traces(30, 9.0), integrity_ok=True)
    assert strict["verdict"] == "TARGETS_NOT_MET"
    assert strict["perClass"]["portscan"]["targetsMet"]["recall"] is False
    assert no_latency["latency"] == {"status": "not_measured"}
    assert no_latency["verdict"] == "TARGETS_NOT_MET"
