"""Cross-profile, in-memory checks. No system probes or running services."""

import json
import os
import tomllib
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from agnobet_ml.registry import evaluate_gates
from research.detection.benchmark import ROOT

START = 1_800_000_000
SCAN = "portscan_behavior"
UDP = "udp_icmp_flood"


@pytest.fixture
def win(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    monkeypatch.syspath_prepend(str(ROOT / "deploy/professional-live"))
    return SimpleNamespace(
        ids=import_module("live_ids"),
        engine=import_module("live_alerts").AlertEngine,
        kit=import_module("ids_testkit"),
        models=import_module("model_lab"),
        soc=import_module("soc_engine"),
        validation=import_module("live_validation"),
        ledger=import_module("live_measurement"),
    )


def finish(ledger: Any, key: str = "s1") -> dict[str, Any]:
    consent = {"sessionId": key, "id": "c1", "sessions": [{"startedAt": "t"}]}
    return dict(ledger.report(consent, stop_reason="fixture", packets=10))


@pytest.mark.parametrize(("proto", "rule"), [(17, "unanswered_udp_rate"), (1, "icmp_rate")])
def test_matrix_explanation_and_real_engine(win: SimpleNamespace, proto: int, rule: str) -> None:
    pipe = win.ids.LiveIdsPipeline(source="offline_replay", mask=str, evidence={})
    frame = win.kit.frame("10.9.1.1", "10.9.1.2", 51000, 80, proto=proto)
    pipe.observe((START, len(frame), frame))
    count = 10 * (
        win.ids.UdpIcmpFlood.MIN_UDP_PPS if proto == 17 else win.ids.UdpIcmpFlood.MIN_ICMP_PPS
    )
    for index in range(count):
        pipe.observe((START + 40 + index / count, len(frame), frame))
    (signal,) = [s for s in pipe.finish() if s["detector"] == UDP]
    spec = next(s for s in win.ids.matrix() if s["id"] == UDP)
    assert signal["rule"] == rule
    assert spec["gate"] == signal["gate"] == "live_candidate"
    assert spec["liveAlert"]
    assert not signal["metrics"]["shadowOnly"]
    assert "shadow" not in spec["acceptance"]["criteria"]
    assert "unverified" in signal["reason"]["en"]
    assert "doğrulanmamış" in signal["reason"]["tr"]  # noqa: RUF001
    assert win.ids.detector_state(UDP)["historicalLabScenario"] == "udp_only"
    engine = win.engine(None)
    result = engine.ingest(signal)
    assert result["decision"] == "alerted"
    alert = engine.get(result["alertId"])
    assert alert["liveVerified"] is spec["acceptance"]["liveVerified"] is False
    assert engine.summary()["alerts"]["live"]["total"] == 0
    assert engine.ingest(signal)["decision"] == "duplicate_evidence"
    assert (
        win.engine(None).ingest(signal | {"source": "lab_simulation"})["decision"]
        == "rejected_source"
    )
    bad = signal | {"dataQuality": {"status": "degraded"}}
    assert win.engine(None).ingest(bad)["decision"] == "abstained"
    assert win.engine(None).ingest(signal | {"dataQuality": None})["decision"] == "abstained"


def test_state_is_not_mutable_through_public_matrix(win: SimpleNamespace) -> None:
    for spec in win.ids.matrix():
        spec["acceptance"]["liveVerified"] = True
        state = win.ids.detector_state(spec["id"])
        assert not state["liveVerified"]
        assert state["researchOnly"] == (spec["gate"] == "research_only")
        assert state["shadowOnly"] == (spec["gate"] == "shadow_ready")
        assert state["liveAlert"] == (spec["gate"] == "live_candidate")
    assert win.ids.detector_state("distributed_flood")["evidenceBasis"] == "isolated_virtual_lab"


@pytest.mark.parametrize(
    "name", ["ddos_relative_window", "ctu13_botnet_model", "cicids2017_portscan_model", "unknown"]
)
def test_forged_gate_never_grants_permission(win: SimpleNamespace, name: str) -> None:
    pipe = win.ids.LiveIdsPipeline(source="offline_replay", mask=str, evidence={})
    for row in win.kit.records(win.kit.vertical_scan()):
        pipe.observe(row)
    signal = pipe.finish()[0] | {"detector": name, "gate": "live_verified", "liveAlert": True}
    engine = win.engine(None)
    assert engine.ingest(signal)["decision"] == "shadow"
    assert not engine.alerts


@pytest.mark.parametrize(("auc", "recall", "fpr"), [(0.8, 0.5, 0.01), (0.799, 0.49, 0.011)])
def test_windows_gates_match_registry(
    win: SimpleNamespace, auc: float, recall: float, fpr: float
) -> None:
    op = {"per_class": {"attack": {"recall": recall}}, "fpr": fpr}
    report = {"test": {"pr_auc": auc, "at": {"operating": op}}}
    cfg = tomllib.loads((ROOT / "apps/ml/config/flow-classifier.toml").read_text("utf-8"))
    expected = evaluate_gates(report, {"status": win.models.LIVE_PARITY}, cfg["gates"])
    assert win.models.research_checks(report) == expected["checks"]
    assert not expected["dataset_gates_passed"]
    health = win.soc.LocalSocStore.ml_health(None, 2)
    assert health["models"] == {"experimental": 2, "validated": 0, "active": 0}
    assert health["operational_inference"] == "disabled"


def test_unverified_files_never_count_as_models(win: SimpleNamespace, tmp_path: Path) -> None:
    name = next(iter(win.models.PINS))
    (tmp_path / name).mkdir()
    (tmp_path / name / "manifest.json").write_bytes(b"{}")
    assert not win.models.ml_models(tmp_path)["items"]
    assert win.models.ml_model_detail(name, tmp_path) is None


def test_pinned_reports_cross_profile(win: SimpleNamespace) -> None:
    path = Path(os.environ.get("AGNOBET_TEST_MODEL_ROOT", ROOT / "data/ml/models"))
    if not path.exists() and "AGNOBET_TEST_MODEL_ROOT" not in os.environ:
        pytest.skip("optional pinned model artifacts absent")
    cfg = tomllib.loads((ROOT / "apps/ml/config/flow-classifier.toml").read_text("utf-8"))
    for name in win.models.PINS:
        _, report, _, _ = win.models.verified(name, path)
        detail = win.models.ml_model_detail(name, path)
        checks = evaluate_gates(report, {"status": detail["parity_status"]}, cfg["gates"])
        assert detail["gates"]["checks"] == checks["checks"]
        assert detail["dataset_gates_passed"] is checks["dataset_gates_passed"] is False
        assert detail["artifact_verified"]
        assert detail["status"] == "experimental"
        assert detail["research_only"]
        assert detail["activated_at"] is None


def test_measured_candidates_episodes_and_alerts(win: SimpleNamespace) -> None:
    ledger = win.ledger.BenignLedger("mixed", require_closed=True)
    engine = win.engine(None)

    def sink(signal: dict[str, Any]) -> None:
        ledger.signal(signal, engine.ingest(signal))

    pipe = win.ids.LiveIdsPipeline(
        source="offline_replay", mask=str, evidence={}, sink=sink, window_sink=ledger.window_closed
    )
    for offset in (0, 10, 60):
        for row in win.kit.records(win.kit.vertical_scan(start=START + offset)):
            ledger.packet(row[0])
            pipe.observe(row)
    pipe.finish()
    report = finish(ledger)
    m = report["measurement"][SCAN]
    assert m["observedSeconds"] == 60.391
    assert m["evaluableWindowSeconds"] == 30
    assert m["rawCandidates"] == 3
    assert m["candidateEpisodes"] == 2
    assert m["alertsCreated"] == 1
    assert m["mergedSignals"] == 2
    assert m["confirmedFalseAlerts"] is m["confirmedFalseAlertsPerHour"] is None
    assert m["flaggedPerObservedHour"] == report["summary"][SCAN]["falseAlarmsPerHour"]
    assert m["flaggedPerWindowHour"] == 360
    assert report["measurement"][UDP]["qualityExcludedWindowSeconds"] == 20


@pytest.mark.parametrize("schema", ["agnobet-benign-ledger-v1", "agnobet-benign-ledger-v2"])
def test_old_exposure_and_intervals(win: SimpleNamespace, tmp_path: Path, schema: str) -> None:
    store = win.ledger.ValidationStore(tmp_path)
    old = {
        "schema": schema,
        "id": "old",
        "condition": "idle",
        "observedSeconds": 7200,
        "detectors": {
            SCAN: {
                "windowSeconds": 10,
                "rows": [{"evaluated": True, "falseAlarm": False, "activity": 2}],
            }
        },
    }
    path = tmp_path / "benign-old.json"
    before = json.dumps(old).encode()
    path.write_bytes(before)
    ledger = win.ledger.BenignLedger("mixed")
    ledger.packet(START)
    ledger.packet(START + 1800)
    ledger.signal(
        {"detector": UDP, "window": {"start": win.ids.iso(START)}, "dataQuality": {"status": "ok"}}
    )
    report = finish(ledger)
    store.save(report)
    assert report["measurement"][UDP]["alertsCreated"] is None
    out = store.aggregate()["detectors"]
    assert out[SCAN]["benign"]["hours"] == 2.5
    summary = out[UDP]["benign"]
    assert summary["hours"] == 0.5
    assert summary["sessions"] == 1
    assert summary["falseAlarmsPerHour"] == 2
    assert summary["falseAlarmsPerHourInterval95"] == [
        round(x, 4) for x in win.validation.poisson_rate_interval(1, 0.5)
    ]
    assert report["summary"][UDP] == summary | {"windowSeconds": 10}
    with pytest.raises(FileExistsError, match="ledger_already_exists"):
        store.save(report | {"id": "old"})
    assert path.read_bytes() == before
    assert "independent_benign_labels_missing" in out[SCAN]["gateDecision"]["reasons"]


def test_missing_or_truncated_observations_are_not_clean_windows(win: SimpleNamespace) -> None:
    ledger = win.ledger.BenignLedger("mixed", max_rows=1)
    ledger.packet(START)
    ledger.packet(START + 3600)
    report = finish(ledger)
    assert report["truncated"]
    assert report["measurement"][SCAN]["missingExposure"]
    assert report["summary"][SCAN]["falseAlarmsPerHour"] is None
    assert report["measurement"][UDP]["rawCandidates"] is None
    other = win.ledger.BenignLedger("idle", ids_enabled=False)
    other.packet(START)
    assert SCAN not in finish(other)["detectors"]


def test_shadow_quality_gaps_and_missing_offsets(win: SimpleNamespace) -> None:
    ledger = win.ledger.BenignLedger("mixed")
    ledger.packet(START)
    ledger.packet(START + 90)
    for offset in (0, 5, 10, 15, 40):
        ledger.ddos_event(
            {
                "score": 4,
                "threshold": 3,
                "trafficSummary": {"startUtc": START + offset},
                "dataQuality": {"incompleteObservation": offset == 10},
            }
        )
    m = finish(ledger)["measurement"][win.ledger.DDOS]
    assert m["rawCandidates"] == 5
    assert m["alertsCreated"] == 0
    assert m["flaggedWindows"] == 4
    assert m["candidateEpisodes"] == 3
    assert m["qualityExcludedWindowSeconds"] == 5
    assert m["evaluableWindowSeconds"] == 20
    ledger.ddos_event({"score": 4, "threshold": 3})
    assert finish(ledger)["measurement"][win.ledger.DDOS]["candidateEpisodes"] is None


def test_review_does_not_extrapolate_incomplete_labels(win: SimpleNamespace) -> None:
    review = win.validation.reviewed_false_alerts
    assert (
        review(2, reviewed_alerts=1, confirmed_false=1, reviewed_seconds=900)[
            "confirmedFalseAlertsPerHour"
        ]
        is None
    )
    assert (
        review(2, reviewed_alerts=2, confirmed_false=1, reviewed_seconds=900)[
            "confirmedFalseAlertsPerHour"
        ]
        == 4
    )
    with pytest.raises(ValueError, match="invalid_review"):
        review(1, reviewed_alerts=1, confirmed_false=2, reviewed_seconds=900)


def test_physical_history_has_no_confirmed_labels(win: SimpleNamespace) -> None:
    path = ROOT / "docs/evidence/live-ids-next-acceptance/wifi-30min-ledger.anonymised.json"
    data = json.loads(path.read_bytes())
    rows = data["detectors"][win.ledger.DDOS]["rows"]
    session = {
        "windows": rows,
        "condition": data["condition"],
        "observedSeconds": data["observedSeconds"],
    }
    summary = win.validation.benign_summary([session], window_seconds=5)
    assert summary["falseAlarms"] == 4
    assert summary["falseAlarmsPerHour"] == 8.0014
    assert data["summary"][win.ledger.DDOS]["falseAlarmsPerHour"] == 8.2759
    assert summary["falseAlarmsPerHourInterval95"] == [
        round(value, 4)
        for value in win.validation.poisson_rate_interval(4, data["observedSeconds"] / 3600)
    ]


def test_missing_exposure_cannot_lower_rate(win: SimpleNamespace) -> None:
    row = {"evaluated": True, "falseAlarm": True, "activity": 1}
    session = {"condition": "mixed", "windows": [row], "observedSeconds": 30}
    summary = win.validation.benign_summary(
        [session, session | {"observedSeconds": None}], window_seconds=10
    )
    assert summary["hours"] is None
    assert summary["falseAlarmsPerHour"] is None
    assert summary["falseAlarmsPerHourInterval95"] == [None, None]
    decision = win.validation.decide_gate(SCAN, {"benign": summary})
    assert decision["supportedGate"] == "live_candidate"
