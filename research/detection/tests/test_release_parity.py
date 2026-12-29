"""The release comparison finds a changed decision, and only random fields are left out."""

import copy

import pytest

from research.detection import release_parity as rp


@pytest.fixture(scope="module")
def followed() -> dict[str, object]:
    engines = rp.module("live_ids", None), rp.module("live_alerts", None)
    rows = [rp.follow(*engines, given) for given in rp.constructed()]
    return max(rows, key=lambda r: len(r["alerts"]))


def test_the_same_engine_twice_is_equal(followed) -> None:
    result = rp.compare(followed, copy.deepcopy(followed))
    assert result["identical"]
    assert result["different"] == []
    assert result["alerts"][0] > 0


@pytest.mark.parametrize(
    ("part", "field", "value"),
    [
        ("signals", "severity", "critical"),
        ("signals", "attackType", "other"),
        ("signals", "lastSeen", "2026-01-01T00:00:00Z"),
        ("signals", "decision", "rate_limited"),
        ("signals", "replyObservation", None),
        ("alerts", "occurrences", 99),
        ("alerts", "dedupKey", "x"),
    ],
)
def test_any_changed_field_is_a_difference(followed, part, field, value) -> None:
    other = copy.deepcopy(followed)
    other[part][0][field] = value
    result = rp.compare(followed, other)
    assert not result["identical"]
    assert result["different"] == [part]


def test_a_missing_alert_and_another_order_are_differences(followed) -> None:
    other = copy.deepcopy(followed)
    other["alerts"].pop()
    assert rp.compare(followed, other)["different"] == ["alerts"]
    other = copy.deepcopy(followed)
    other["signals"].append(copy.deepcopy(other["signals"][0]))
    assert rp.compare(followed, other)["different"] == ["signals"]


def test_only_random_values_are_left_out() -> None:
    kept = {"severity": "high", "firstSeen": "t", "evidence": {"windowSha256": "x"}, "version": 1}
    assert rp.stable(kept | dict.fromkeys(rp.RANDOM, "random")) == kept


def test_the_hand_made_signals_reach_every_decision_of_the_book() -> None:
    [row] = rp.one("new", "book_only")
    reached = {step["decision"] for step in row["signals"]}
    assert {"alerted", "merged", "rate_limited", "suppressed_false_positive"} <= reached
    assert {"abstained", "rejected_source", "duplicate_evidence"} <= reached
