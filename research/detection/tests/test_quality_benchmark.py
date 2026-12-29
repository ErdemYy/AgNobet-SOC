"""Deterministic counter providers and benchmark failure paths."""

import json
from datetime import UTC, datetime, timedelta
from importlib import import_module
from pathlib import Path
from types import ModuleType

import pytest

from research.detection import benchmark as bench

NOW = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.fixture
def quality(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(bench.ROOT / "deploy/professional-live"))
    return import_module("capture_quality")


def test_only_report_available_counters(quality: ModuleType) -> None:
    status = {
        "capacityTelemetry": {"featureCapacityDrops": 0, "flowTableEvicted": 12},
        "liveIds": {"lastPacketAt": NOW.isoformat(), "errors": 2, "nonIp": 123},
    }
    sample = quality.Sample.from_status("one", NOW, status)
    result = quality.QualityMonitor(lambda: sample, stale_seconds=10).poll()
    assert result["counters"]["parseErrors"] is None
    assert result["counters"]["idsErrors"] == 2
    assert result["health"] == "partial"
    assert quality.proposed_capture_loss(result) == {
        "measuredAt": NOW.isoformat(),
        "featureCapacityDrops": 0,
        "flowTableEvicted": 12,
        "kernelDropped": None,
        "interfaceDropped": None,
    }
    sample = quality.Sample.from_status("two", NOW, {})
    result = quality.QualityMonitor(lambda: sample, stale_seconds=10).poll()
    assert result["health"] == "unknown"
    assert quality.proposed_capture_loss(result) is None
    assert all(x is None for x in result["counters"].values())


def test_counter_reset_unavailable_and_new_session(quality: ModuleType) -> None:
    samples = iter(
        quality.Sample(session, NOW + timedelta(seconds=i), {"kernelDropped": value}, NOW)
        for i, (session, value) in enumerate(
            [("a", 7), ("a", 9), ("a", 1), ("a", None), ("a", 5), ("b", 3)]
        )
    )
    monitor = quality.QualityMonitor(samples.__next__, stale_seconds=4)
    assert monitor.poll()["deltas"]["kernelDropped"] is None
    assert monitor.poll()["deltas"]["kernelDropped"] == 2
    reset = monitor.poll()
    assert reset["resets"] == ["kernelDropped"]
    assert reset["deltas"]["kernelDropped"] is None
    assert reset["health"] == "degraded"
    assert monitor.poll()["counters"]["kernelDropped"] is None
    assert monitor.poll()["deltas"]["kernelDropped"] is None
    new = monitor.poll()
    assert new["health"] == "stale"
    assert new["intervalSeconds"] is None
    assert not new["resets"]
    assert new["deltas"]["kernelDropped"] is None


def test_counter_units_are_not_summed(quality: ModuleType) -> None:
    zero = dict.fromkeys(quality.COUNTERS, 0)
    counts = {name: i for i, name in enumerate(quality.COUNTERS, 1)}
    samples = iter(
        quality.Sample("a", NOW + timedelta(seconds=i), values, NOW, 2.25)
        for i, values in enumerate((zero, zero, counts))
    )
    monitor = quality.QualityMonitor(samples.__next__, stale_seconds=3)
    assert monitor.poll()["health"] == "partial"
    assert monitor.poll()["health"] == "healthy"
    result = monitor.poll()
    assert result["health"] == "degraded"
    assert result["deltas"] == counts
    assert result["processingLatencyMs"] == 2.25
    assert result["dataAgeSeconds"] == 2
    assert "lossPercent" not in result


@pytest.mark.parametrize("value", [-1, False, 1.2, float("nan")])
def test_invalid_counts_do_not_advance_baseline(quality: ModuleType, value: float) -> None:
    samples = iter(
        quality.Sample("a", NOW + timedelta(seconds=i), {"queueDropped": v})
        for i, v in enumerate([2, value, 3])
    )
    monitor = quality.QualityMonitor(samples.__next__, stale_seconds=5)
    monitor.poll()
    with pytest.raises(ValueError, match="invalid counter"):
        monitor.poll()
    assert monitor.poll()["deltas"]["queueDropped"] == 1


def test_non_monotone_samples_rejected(quality: ModuleType) -> None:
    monitor = quality.QualityMonitor(lambda: quality.Sample("a", NOW), stale_seconds=4)
    monitor.poll()
    with pytest.raises(ValueError, match="sample time"):
        monitor.poll()


def test_core_without_private_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bench, "SCENARIO", tmp_path / "absent")
    report = bench.run_report(scenarios=False, timed=False)
    assert report["status"] == "passed"
    assert report["scenario_status"] == "skipped"
    assert report["scenario_skip_reason"] == "private_local_fixture_absent"
    assert report["live_latency_ms"] is None
    assert report["sources"]["historical_wifi"]["origin"] == "historical_physical"
    assert report["elapsed_ms"] > 0
    json.dumps(report, allow_nan=False)
    report = bench.run_report(scenarios=True, timed=False)
    assert report["status"] == "failed"
    assert report["error"] == "FileNotFoundError"
    assert report["scenario_status"] == "incomplete"


@pytest.mark.parametrize("replacement", [None, b"{}"])
def test_missing_or_changed_core_never_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, replacement: bytes | None
) -> None:
    monkeypatch.setattr(bench, "ROOT", tmp_path)
    monkeypatch.setattr(bench, "LEDGER", tmp_path / "ledger.json")
    if replacement:
        bench.LEDGER.write_bytes(replacement)
        monkeypatch.setattr(bench, "recorded_inputs", lambda: {"changed": "hash"})
    report = bench.run_report(scenarios=False, timed=False)
    assert report["status"] == "failed"
    assert "lab" not in report


def test_success_requires_expected_results(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bench, "compare_features", lambda *_: {"equal_defined": 0})
    result = bench.run_report(scenarios=False, timed=False)
    assert result["status"] == "failed"
    assert result["reason"] == "core regression mismatch"
