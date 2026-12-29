"""Research-only checks using recorded inputs and synthetic host aggregates."""

import json
from dataclasses import replace
from typing import Any

import pytest

from agnobet_detector.config import DetectorSettings, load_config
from research.detection import benchmark as bench
from research.detection.peer_baseline import PeerWindow, evaluate


def test_golden_replay_does_not_turn_signature_into_behavior() -> None:
    result = bench.benchmark()
    assert result["lab"]["accepted"] == 24
    assert result["lab"]["behavior"] == {}
    assert result["lab"]["ids_alert_inputs"] == 1
    assert result["normalization"]["zeek901"]["skipped"] == {
        "zeek.files": 1,
        "zeek.packet_filter": 1,
    }
    assert result["zeek_fixture_comparison"] == {
        "flows": 6,
        "features": 14,
        "jointly_defined": 84,
        "equal_defined": 84,
        "missingness_changes": 0,
    }


def test_feature_comparison_refuses_missing_and_ambiguous_inputs() -> None:
    first, second, _ = bench.load_logs()
    flow = next(iter(bench.flow_index(second).values()))
    with pytest.raises(ValueError, match="ambiguous"):
        bench.compare_features(first, [*second, flow])
    with pytest.raises(ValueError, match="unpaired"):
        bench.compare_features(first, [e for e in second if e != flow])
    del flow.attributes["conn.orig_pkts"]
    with pytest.raises(ValueError, match="counter"):
        bench.compare_features(first, second)


def test_counter_drift_is_visible_despite_same_flow_keys() -> None:
    first, second, _ = bench.load_logs()
    flow = next(iter(bench.flow_index(second).values()))
    flow.attributes["conn.orig_ip_bytes"] = 12345
    result = bench.compare_features(first, list(reversed(second)))
    assert result["equal_defined"] < result["jointly_defined"]


@pytest.mark.skipif(not bench.SCENARIO.exists(), reason="local synthetic run absent")
def test_scenarios_and_redelivery_keep_same_signals() -> None:
    events = bench.load_scenarios()
    cfg, settings = load_config(), DetectorSettings()
    original = bench.replay(events, cfg, settings)
    assert original["accepted"] == 837
    assert original["behavior"] == {
        "port_scan.vertical": 1,
        "port_scan.horizontal": 1,
        "ssh_bruteforce.connection_burst": 1,
        "beaconing.periodic": 1,
        "dns_tunneling.encoded_queries": 1,
        "dga.dga_like_burst": 1,
        "outbound_transfer.unusual_upload": 1,
    }
    assert original["negative_host_hits"] == 0
    assert original["source_rule_digest"] == (
        "4cc97fabbe29e782fe98fd76b2a24f54b6b11de5a0adc01e8b950fd3ec66556d"
    )
    assert bench.replay(events + events, cfg, settings) == original | {"duplicates": 837}
    assert bench.replay(list(reversed(events)), cfg, settings) == original


@pytest.fixture
def ledger() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(bench.LEDGER.read_bytes())
    return data


def test_separate_exposure_from_active_windows(ledger: dict[str, Any]) -> None:
    summary = bench.ledger_summary(ledger)
    assert summary["label"] == "assumed_benign"
    ddos = summary["detectors"][bench.DDOS]
    assert ddos["flagged_windows"] == 4
    assert ddos["evaluated"] == 348
    assert ddos["adjacent_row_groups"] == 2
    assert ddos["flagged_per_observed_hour"] == 8.0014
    assert ddos["flagged_per_recorded_window_hour"] == ddos["published_per_hour"] == 8.2759
    assert summary["detectors"]["beacon_periodicity"]["flagged_windows"] == 2


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("observedSeconds", 0),
        ("observedSeconds", float("nan")),
        ("observedSeconds", True),
        ("containsAddresses", True),
        ("truncated", True),
        ("schema", "unverified"),
        ("packets", 5),
    ],
)
def test_bad_exposure_or_incomplete_ledger(ledger: dict[str, Any], key: str, value: Any) -> None:
    ledger[key] = value
    with pytest.raises(ValueError, match=r"invalid|mismatch"):
        bench.ledger_summary(ledger)


@pytest.mark.parametrize(
    "change",
    [
        {"evaluated": False, "falseAlarm": True},
        {"activity": -1},
        {"falseAlarm": 1},
        {"unexpected_field": "redact"},
        {"falseAlarm": True},
    ],
)
def test_invalid_window_or_count(ledger: dict[str, Any], change: dict[str, Any]) -> None:
    ledger["detectors"][bench.DDOS]["rows"][0].update(change)
    with pytest.raises(ValueError, match=r"invalid window|mismatch"):
        bench.ledger_summary(ledger)


BASE = PeerWindow(12, ("sensor", "host", "service"), frozenset({"one"}), True, False)
HISTORY = [replace(BASE, hour=i, approved_baseline=True) for i in range(12)]
SPIKE = replace(BASE, peers=frozenset(str(i) for i in range(12)))


def test_novel_internal_peers_require_both_novelty_and_volume() -> None:
    assert evaluate(HISTORY, SPIKE).status == "review"
    assert evaluate(HISTORY, BASE).status == "quiet"
    familiar = [replace(row, peers=frozenset({str(row.hour)})) for row in HISTORY]
    assert evaluate(familiar, SPIKE).status == "quiet"
    busy = [replace(row, peers=frozenset(f"known{i}" for i in range(12))) for row in HISTORY]
    assert evaluate(busy, SPIKE).status == "quiet"


@pytest.mark.parametrize(
    ("row", "status"),
    [
        (replace(BASE, hour=13), "time_or_scope_mismatch"),
        (replace(BASE, hour=11), "time_or_scope_mismatch"),
        (replace(BASE, scope=("another", "host", "service")), "time_or_scope_mismatch"),
        (replace(BASE, shared=True), "insufficient_quality"),
        (replace(BASE, complete=False), "insufficient_quality"),
    ],
)
def test_peer_abstention(row: PeerWindow, status: str) -> None:
    assert evaluate(HISTORY, row).status == status


def test_cold_start_and_history_contamination() -> None:
    assert evaluate(HISTORY[1:], SPIKE).status == "insufficient_history"
    assert evaluate([*HISTORY[:-1], BASE], SPIKE).status == "untrusted_history"
