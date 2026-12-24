"""DETECT-02A.2: the packaged Attack Lab runtime writes what the research readers accept.

The Attack Lab runs with a mock capture and stub generators: no capture starts, no packet is sent.
"""

import json
import sys
import time
from collections import namedtuple
from pathlib import Path
from typing import Any

import pytest

from research.validation import attack_lab_adapter as ad
from research.validation import negative_controls as nc
from research.validation import preregistration as pr
from research.validation import reference_log as rl
from research.validation.latency import Clock, Stamp, measure

ROOT = Path(__file__).resolve().parents[3]
DEPLOY = ROOT / "deploy/professional-live"
Usage = namedtuple("Usage", "total used free")


@pytest.fixture
def runtime(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(str(DEPLOY))
    al = pytest.importorskip("attack_lab")
    import lab_reference  # type: ignore[import-not-found]
    import lab_run_archive  # type: ignore[import-not-found]

    monkeypatch.setattr(al.time, "sleep", lambda s: None)
    monkeypatch.setattr(al, "GENERATORS", {k: (lambda stop: {"stub": 1}) for k in al.SCENARIOS})
    return al, lab_reference, lab_run_archive


def _lab(tmp_path: Path, runtime: Any, signals: list[dict[str, Any]], prereg: str) -> Any:
    al, lab_reference, lab_run_archive = runtime
    state = {"s": "idle"}

    def start(scenario: str, user: Any, token: str) -> None:
        state["s"] = "running"

    def stop() -> None:
        state["s"] = "stopped"

    return al.AttackLab(
        tmp_path / "attack-lab.json",
        start_capture=start,
        stop_capture=stop,
        capture_state=lambda: state["s"],
        session_signals=lambda: (signals, {}, 99),
        verify=lambda: {"passed": True},
        owner_alive=lambda tok: True,
        capture_reason=lambda: None,
        reference_log=lab_reference.ReferenceLog(tmp_path / "ref.jsonl"),
        archive=lab_run_archive.RunArchive(
            tmp_path / "runs", disk_usage=lambda p: Usage(1, 0, 10**13)
        ),
        preregistration=prereg,
    )


def _wait(lab: Any) -> None:
    deadline = time.monotonic() + 20
    while lab.thread is not None and lab.thread.is_alive():
        assert time.monotonic() < deadline
        time.sleep(0.02)


def test_runtime_output_passes_the_research_reader_and_adapter(
    tmp_path: Path, runtime: Any
) -> None:
    _, _, lab_run_archive = runtime
    end = "2026-12-21T10:00:20+00:00"
    sig = {
        "detector": "single_source_flood",
        "rule": "r",
        "severity": "high",
        "window": {"end": end},
        "metrics": {},
        "evidence": {"windowSha256": "b" * 64},
    }
    lab = _lab(tmp_path, runtime, [sig], pr.digest())
    for _ in range(2):  # two start() calls (batches) in one server process
        lab.start(["syn_flood", "normal"], {"id": "u", "role": "admin"}, "tok")
        _wait(lab)
    entries = rl.load(tmp_path / "ref.jsonl")
    assert len(entries) == 4
    assert {e["referenceSource"] for e in entries} == {"attacker_generator_log"}
    records = lab_run_archive.RunArchive(tmp_path / "runs").load()
    assert len(records) == 4
    out = ad.adapt_archive(records, entries, preregistration=pr.digest())
    assert out["accepted"] == 4
    assert out["source"]["archiveHead"] == records[-1]["hash"]
    assert out["source"]["referenceHead"] == entries[-1]["hash"]
    assert out["rejected"] == []
    rows = [e["record"] for e in out["ledger"]]
    assert {r["reference"]["source"] for r in rows} == {"independent"}
    # DETECT-02A.3 (K1): the group is the process session, not the batch: one process = one group.
    assert len({r["reference"]["capture_group"] for r in rows}) == 1
    assert len({e["runGroup"] for e in entries}) == 2
    # A wrong preregistration hash is rejected, never silently accepted.
    wrong = ad.adapt_archive(records, entries, preregistration="f" * 64)
    assert wrong["accepted"] == 0
    assert wrong["rejectedByReason"] == {"preregistration_mismatch": 4}
    # Any edit to an archived run breaks the chain.
    records[0]["status"] = "failed"
    with pytest.raises(ValueError, match="integrity"):
        ad.adapt_archive(records, entries)


def test_reference_classes_match_the_adapter(runtime: Any) -> None:
    _, lab_reference, _ = runtime
    assert {k: v["class"] for k, v in ad.SCENARIOS.items()} == lab_reference.SCENARIO_CLASS


# ------------------------------------------------------------------ P9 stamps through the contract
def test_alert_stamps_map_to_contract_segments() -> None:
    sensor_mono = Clock("monotonic", "sensor-proc/abc")
    sensor_utc = Clock("utc", "sensor-host-utc", None)
    browser_utc = Clock("utc", "browser-utc", None)
    stamps = [
        Stamp("detector_decision", 100.0, sensor_mono, "live_ids"),
        Stamp("alert_persisted", 100.004, sensor_mono, "alert_store"),
        Stamp("alert_persisted", 1_800_000_000.0, sensor_utc, "alert_store"),
        Stamp("frontend_visible", 1_800_000_001.5, browser_utc, "frontend"),
    ]
    seg = measure("lab_live", stamps)["segments"]
    assert seg["persistence"]["status"] == "measured"
    assert seg["persistence"]["clock"] == "monotonic"
    # Server and browser clocks have no declared sync: the presentation segment is not computed.
    assert seg["presentation"]["status"] == "utc_not_synchronised"


# ------------------------------------------------------------------ P11 negative controls
def test_negative_control_fixtures_are_constructed_and_varied() -> None:
    fixtures = nc.fixtures()
    families = {f.family for f in fixtures}
    assert families == {"normal_web", "heavy_legitimate_service", "large_legitimate_transfer"}
    assert all(f.label == "benign" and f.coverage == "both_directions" for f in fixtures)
    assert len(fixtures) >= 9
    manifest = nc.manifest(fixtures)
    assert manifest == nc.manifest(nc.fixtures())  # deterministic
    assert manifest["labelSource"] == "constructed"


def test_negative_controls_offline_v1_outcome_is_reported_not_assumed() -> None:
    out = nc.run()
    assert out["labelSource"] == "constructed"
    assert out["metricGate"] == "NOT_MET"
    for row in out["fixtures"]:
        assert row["v1"]["disposition"] in ("candidate", "no_candidate")
    fams = out["families"]
    assert fams["normal_web"]["falseCandidates"] == 0
    assert fams["heavy_legitimate_service"]["falseCandidates"] == 0
    # Finding, not a target: V1 outbound_volume flags legitimate backup-like uploads.
    uploads = [r for r in out["fixtures"] if r["name"].startswith("upload_")]
    assert all(r["v1"]["detectors"] == ["outbound_volume"] for r in uploads)


# ------------------------------------------------------------------ O3 option B
def test_ci_rule_is_stricter_than_the_point_rule_and_targets_are_unchanged() -> None:
    assert pr.TARGETS["recall_min"] == 0.90
    assert pr.TARGETS["negative_control_false_alarm_max"] == 0.05
    assert pr.DECISION_RULE == "ci95_bound"
    need = pr.adequacy()["unitsNeededForCiBound"]
    assert need["recallLowerBoundAtTargetWithZeroMisses"] == 35
    assert need["falseAlarmUpperBoundAtTargetWithZeroAlarms"] == 73
    table = pr.adequacy()["unitsNeededByErrors"]
    assert table["recall"][0] == 35
    assert table["recall"][1] > 35
    assert table["falseAlarm"][0] == 73
    assert table["falseAlarm"][1] > 73


def test_reference_log_from_runtime_is_json_lines(tmp_path: Path, runtime: Any) -> None:
    _, lab_reference, _ = runtime
    log = lab_reference.ReferenceLog(tmp_path / "r.jsonl")
    log.append(
        run_group="attack-lab/2026-12-21/0a0b0c0d",
        scenario="normal",
        started_utc="2026-12-21T10:00:00.000000Z",
        ended_utc=None,
        started_mono=1.0,
        ended_mono=None,
        completion="failed_precheck",
        coverage="both_directions",
        snaplen=128,
        counters={"plannedSeconds": 25},
    )
    line = (tmp_path / "r.jsonl").read_text(encoding="utf-8").strip()
    assert json.loads(line)["completion"] == "failed_precheck"
    ref = rl.references(rl.load(tmp_path / "r.jsonl"))[0]
    assert not ref.usable
    assert ref.reasons == ("run_failed_precheck",)
    assert sys.modules["lab_reference"] is lab_reference


def _ledger(groups: list[tuple[int, int, int]]) -> Any:
    """groups: (positives, misses, negatives) per session group; negatives never alarm."""
    from research.validation import lab

    led = lab.Ledger(ad.registry())
    n = 0
    for g, (pos, misses, negs) in enumerate(groups):
        for i in range(pos):
            n += 1
            obs = (
                lab.Observation("no_candidate", None, (), None)
                if i < misses
                else lab.Observation("candidate", "portscan", ("portscan_behavior",), 1e9 + n)
            )
            ref = lab.ReferenceLabel("independent", "portscan", 1e9 + n, f"{n:064x}", f"g{g}")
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
        for _ in range(negs):
            n += 1
            ref = lab.ReferenceLabel("independent", None, 1e9 + n, f"{n:064x}", f"g{g}")
            led.append(
                lab.Session(
                    "attack_lab/normal",
                    1,
                    "m",
                    ref,
                    lab.Visibility("unknown", 128),
                    lab.Observation("no_candidate", None, (), None),
                    f"{n:064x}",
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


def _traces(n: int, seconds: float) -> list[dict[str, Any]]:
    gen = Clock("utc", "gen", 0.01)
    return [
        measure(
            "lab_live",
            [
                Stamp("reference_onset", 0.0, gen, "reference_log"),
                Stamp("frontend_visible", seconds, gen, "frontend"),
            ],
        )
        | {"conditions": K5_OK}
        for _ in range(n)
    ]


def test_ci_rule_passes_only_with_enough_units_and_balanced_groups() -> None:
    # Draft 4 (K2): six planned session groups; at ICC 0.02 that is 42 positives and 96 negatives.
    six = [(7, 0, 16)] * 6
    ok = pr.assess(_ledger(six), "m", latency_traces=_traces(30, 9.0), integrity_ok=True)
    assert ok["verdict"] == "TARGETS_MET"
    assert ok["perClass"]["portscan"]["recallCi95"][0] >= 0.90
    assert ok["negativeControls"]["falseAlarmCi95"][1] <= 0.05
    # 30 perfect units pass the point rule but not the CI rule.
    small = _ledger([(5, 0, 16)] * 6)
    assert pr.assess(small, "m", latency_traces=_traces(30, 9.0), integrity_ok=True)["verdict"] == (
        "TARGETS_NOT_MET"
    )
    # Two groups no longer meet the six-group design, however many units they hold.
    two = pr.assess(
        _ledger([(21, 0, 48), (21, 0, 48)]), "m", latency_traces=_traces(30, 9.0), integrity_ok=True
    )
    assert two["perClass"]["portscan"]["targetsMet"]["plannedSessionGroups"] is False
    assert two["verdict"] == "TARGETS_NOT_MET"
    # One group may not carry the other: all misses in a small group fail the group check.
    lopsided = pr.assess(
        _ledger([(50, 0, 37), (12, 6, 37)]), "m", latency_traces=_traces(30, 9.0), integrity_ok=True
    )
    assert lopsided["perClass"]["portscan"]["targetsMet"]["sessionGroups"] is False
    # The median's CI upper end, not the median, must meet the latency target.
    slow = [*_traces(20, 9.0), *_traces(10, 16.0)]
    lat = pr.assess(_ledger(six), "m", latency_traces=slow, integrity_ok=True)
    assert lat["latency"]["medianSeconds"] == 9.0
    assert lat["latencyTargetMet"] is False


# ------------------------------------------------------------------ draft 3 checks (22 Dec)
def test_decisions_use_unrounded_bounds() -> None:
    # 3 alarms in 172: the upper bound is 0.050019, which rounds to 0.05 but misses the target.
    assert pr.wilson(3, 172)[1] == 0.05  # type: ignore[index]
    raw = pr.wilson_raw(3, 172)
    assert raw is not None
    assert raw[1] > 0.05
    assert pr.adequacy()["unitsNeededByErrors"]["falseAlarm"][3] == 173


def test_every_group_must_keep_false_alarms_within_target() -> None:
    # Pooled 2/110 alarms, but both alarms sit in a 20-unit group (10% > 5%).
    led = _ledger([(18, 0, 90), (18, 0, 20)])
    rows = [e for e in led.entries if e["record"]["reference"]["capture_group"] == "g1"]
    assert rows
    res = pr.assess(led, "m", latency_traces=_traces(30, 9.0), integrity_ok=True)
    assert res["negativeControls"]["groupRuleMet"] is False  # 20 < 2/3 * 110 / 2 share
    assert res["verdict"] == "TARGETS_NOT_MET"


def test_dependence_sensitivity_shows_two_groups_cannot_absorb_moderate_icc() -> None:
    assert pr.effective_n([18, 18], 0.0) == 36
    assert round(pr.effective_n([18, 18], 0.05), 2) == 19.46
    table = pr.adequacy()["dependenceSensitivity"]
    assert table["2"]["0.05"]["negatives"] is None  # max effective size is 2 / 0.05 = 40 < 73
    assert table["6"]["0.02"] == {"positivesPerClass": 42, "negatives": 96}
    res = pr.assess(
        _ledger([(18, 0, 37), (18, 0, 37)]), "m", latency_traces=_traces(30, 9.0), integrity_ok=True
    )
    sens = res["perClass"]["portscan"]["recallDependenceSensitivity"]
    assert sens["0.0"]["lower"] >= 0.90
    assert sens["0.05"]["lower"] < 0.90
    # Draft 4 (K2): 0.02 joins the verdict as a planning assumption; the sensitivity stays reported.
    assert pr.DEPENDENCE_ICC == 0.02
    assert pr.DEPENDENCE_ICC_BASIS == "planning_assumption_not_measured"
    # Two groups of 18 fail both the adjusted bound and the six-group design.
    assert res["perClass"]["portscan"]["targetsMet"]["dependenceAdjusted"] is False
    assert res["verdict"] == "TARGETS_NOT_MET"


def test_group_rule_totals_for_two_and_four_groups() -> None:
    rule = pr.adequacy()["withGroupRule"]
    # Two groups: the group rule never raises the pooled totals.
    assert all(
        v["worstCaseAllErrorsInOneGroup"] == v["pooledMinimum"]
        for v in rule["2"]["positivesPerClass"].values()
    )
    # Four groups, three misses in one group: that group needs 30 units, so 120 in all.
    assert rule["4"]["positivesPerClass"][3]["worstCaseAllErrorsInOneGroup"] == 120
