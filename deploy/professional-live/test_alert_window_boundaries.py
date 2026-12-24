"""MASTER-FINAL 07: the 300 s merge, the two quotas and the 128-byte view, at their exact edges."""

from datetime import UTC, datetime, timedelta

import live_alerts
import live_ids
import pytest
from capture import SNAPLEN
from live_alerts import AlertEngine
from test_live_ids import feed, kit, pipe, scan_signal

BASE = datetime(2026, 12, 1, 8, tzinfo=UTC)


def iso(seconds):
    return (BASE + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")


@pytest.fixture(scope="module")
def signal():
    return scan_signal()


def later(signal, first, number, **change):
    """The same signal in another window: only times and evidence digest differ."""
    return signal | {"firstSeen": iso(first), "lastSeen": iso(first + 10),
                     "evidence": {"windowSha256": f"{number:064x}"}} | change


@pytest.mark.parametrize(("gap", "decision"), [(299.999, "merged"), (300, "merged"), (300.001, "alerted")])
def test_merge_ends_right_after_300_seconds_of_observation_time(signal, gap, decision):
    engine = AlertEngine(None)
    assert engine.ingest(later(signal, 0, 1))["decision"] == "alerted"
    assert engine.ingest(later(signal, 10 + gap, 2))["decision"] == decision
    assert len(engine.alerts) == (1 if decision == "merged" else 2)


def test_the_300_seconds_run_from_the_last_window_and_not_from_the_first(signal):
    engine = AlertEngine(None)
    for number in range(4):                       # 290 s of silence each time: one alert of 15 minutes
        engine.ingest(later(signal, number * 300, number))
    (alert,) = engine.alerts
    assert alert["occurrences"] == 4
    assert (alert["firstSeen"], alert["lastSeen"]) == (iso(0), iso(910))


def test_a_late_older_window_never_moves_the_last_sighting_back(signal):
    engine = AlertEngine(None)
    engine.ingest(later(signal, 600, 1))
    assert engine.ingest(later(signal, 0, 2))["decision"] == "merged"
    assert engine.alerts[0]["lastSeen"] == iso(610)


def test_live_lab_and_file_windows_are_never_joined(signal):
    engine = AlertEngine(None)
    for number, source in enumerate(live_alerts.ALERT_SOURCES):
        assert engine.ingest(later(signal, 0, number, source=source))["decision"] == "alerted"
    assert len(engine.alerts) == 3


def test_the_quota_counts_new_alerts_only_and_says_so(signal, monkeypatch):
    now = [0.0]
    engine = AlertEngine(None, clock=lambda: now[0])
    names = [*(d for d, s in live_ids.DETECTORS.items() if s["liveAlert"])][:4]
    seen = [engine.ingest(later(signal, 0, i, dedupKey=str(i), detector=names[i // 10]))["decision"]
            for i in range(31)]
    assert seen == ["alerted"] * live_alerts.RATE_GLOBAL + ["rate_limited"]
    assert engine.ingest(later(signal, 20, 99, dedupKey="0", detector=names[0]))["decision"] == "merged"
    assert engine.decisions[signal["source"]]["rate_limited"] == 1     # refused ones stay countable
    now[0] = live_alerts.RATE_WINDOW                                   # exactly 60 s: still the same minute
    assert engine.ingest(later(signal, 0, 100, dedupKey="x"))["decision"] == "rate_limited"
    now[0] += 0.001
    assert engine.ingest(later(signal, 0, 101, dedupKey="x"))["decision"] == "alerted"


def test_the_first_128_bytes_give_the_same_scan_signal_as_whole_packets():
    whole = kit.vertical_scan()
    cut = [(stamp, frame[:SNAPLEN]) for stamp, frame in whole]
    keep = ("rule", "severity", "metrics", "conditions", "dataQuality", "window")
    first, second = (feed(pipe(), frames)[0] for frames in (whole, cut))
    assert SNAPLEN == 128
    assert {k: first[k] for k in keep} == {k: second[k] for k in keep}
