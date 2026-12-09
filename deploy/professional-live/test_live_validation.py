import math

import pytest

from live_validation import (
    CRITERIA, benign_summary, clopper_pearson, decide_gate, effective_sample_size, lag1_autocorrelation,
    poisson_rate_interval, required_hours,
)


def test_exact_intervals_match_closed_forms():
    lo, hi = clopper_pearson(0, 300)
    assert lo == 0.0 and hi == pytest.approx(1 - 0.025 ** (1 / 300), rel=1e-6)
    lo, hi = clopper_pearson(300, 300)
    assert hi == 1.0 and lo == pytest.approx(0.025 ** (1 / 300), rel=1e-6)
    lo, hi = clopper_pearson(3, 300)
    assert 0.002 < lo < 0.003 and 0.028 < hi < 0.03
    lo, hi = poisson_rate_interval(0, 8.0)
    assert lo == 0.0 and hi == pytest.approx(-math.log(0.025) / 8, rel=1e-6)
    with pytest.raises(ValueError):
        clopper_pearson(5, 3)
    with pytest.raises(ValueError):
        poisson_rate_interval(1, 0)


def test_dependence_reduces_effective_windows_and_never_inflates_them():
    assert lag1_autocorrelation([1, 1, 1, 1]) is None
    assert lag1_autocorrelation([1, 2, 3, 4, 5, 6]) > 0.4
    assert effective_sample_size(300, None) == 300
    assert effective_sample_size(300, 0.5) == 100
    assert effective_sample_size(300, -0.8) == 300
    assert required_hours(300, 5, warmup_windows=12) == pytest.approx(312 * 5 / 3600)
    assert required_hours(300, 5, warmup_windows=12, rho=0.5) == pytest.approx(912 * 5 / 3600)


def _session(condition, n, alarms=(), activity=lambda i: i % 7):
    return {"condition": condition, "windows": [
        {"evaluated": True, "falseAlarm": i in alarms, "activity": activity(i)} for i in range(n)]}


def test_benign_summary_excludes_warmup_and_reports_intervals():
    sessions = [_session(c, 112, alarms={50} if c == "media" else ()) for c in CRITERIA["ddos_relative_window"]["benignConditions"]]
    out = benign_summary(sessions, window_seconds=5, warmup_windows=12)
    assert out["evaluatedWindows"] == 400 and out["falseAlarms"] == 1
    assert out["windowsByCondition"] == {"web": 100, "file_transfer": 100, "media": 100, "idle": 100}
    assert out["fprInterval95"][0] <= out["fpr"] <= out["fprInterval95"][1]
    assert out["effectiveWindows"] <= 400
    # Warm-up windows of a session never count, even if they would have alarmed.
    assert benign_summary([_session("web", 12, alarms={3})], window_seconds=5, warmup_windows=12)["falseAlarms"] == 0


def test_no_detector_is_verified_without_independent_live_evidence_and_approval():
    assert decide_gate("ddos_relative_window", {})["supportedGate"] == "shadow_ready"
    assert decide_gate("beacon_periodicity", {"userApproval": True})["supportedGate"] == "shadow_ready"
    good_benign = benign_summary([_session(c, 2000, activity=lambda i: (i * 7919) % 13) for c in ("web", "file_transfer", "media", "idle")],
                                 window_seconds=5, warmup_windows=12)
    evidence = {"benign": good_benign, "chainVerified": True, "attackLab": True}
    decision = decide_gate("ddos_relative_window", evidence)
    assert decision["reasons"] == ["user_approval_missing"] and decision["supportedGate"] == "shadow_ready"
    assert decide_gate("ddos_relative_window", evidence | {"userApproval": True})["supportedGate"] == "live_verified"
    assert decide_gate("ddos_relative_window", evidence | {"userApproval": True, "attackLab": False})["supportedGate"] == "shadow_ready"
    assert all(decide_gate(d, {})["appliesAutomatically"] is False for d in CRITERIA)


def test_portscan_needs_controlled_runs_negative_controls_and_benign_hours():
    benign = benign_summary([_session(c, 1500) for c in ("web", "file_transfer", "media", "idle")], window_seconds=10)
    assert benign["hours"] >= 8
    base = {"benign": benign, "positiveRuns": 10, "detectedRuns": 10, "maxDetectionWindowsObserved": 1,
            "negativeControls": 5, "negativeControlAlerts": 0, "chainVerified": True, "userApproval": True}
    assert decide_gate("portscan_behavior", base)["supportedGate"] == "live_verified"
    assert "controlled_positive_runs_insufficient_or_missed" in decide_gate("portscan_behavior", base | {"detectedRuns": 9})["reasons"]
    assert "negative_controls_insufficient_or_alerted" in decide_gate("portscan_behavior", base | {"negativeControlAlerts": 1})["reasons"]
    assert "detection_latency_unverified" in decide_gate("portscan_behavior", base | {"maxDetectionWindowsObserved": 3})["reasons"]
    short = benign_summary([_session("web", 100)], window_seconds=10)
    assert decide_gate("portscan_behavior", base | {"benign": short})["supportedGate"] == "live_candidate"
