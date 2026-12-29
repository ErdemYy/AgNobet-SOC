"""The recount of the rules' alerts: the moment of speaking, and what chance alone would reach."""

import pytest

from research.ai import independent_after as after


def test_only_the_moment_of_speaking_counts():
    attack = {"from": 1000.0, "to": 1100.0}
    long_ago = {"from": 0.0, "to": 5000.0}  # hours of evidence around the attack
    assert after.evidence(attack, long_ago)
    assert not after.spoken(attack, long_ago)
    assert after.spoken(attack, {"from": 0.0, "to": 1050.0})
    assert after.spoken(attack, {"from": 0.0, "to": 1100.0 + after.single.JOIN})
    assert not after.spoken(attack, {"from": 0.0, "to": 1101.0 + after.single.JOIN})
    assert not after.spoken(attack, {"from": 900.0, "to": 1000.0})


def test_chance_is_told_from_skill_and_the_answer_repeats():
    attacks = [{"from": 3600.0 * h, "to": 3600.0 * h + 20} for h in range(1, 20)]
    good = [{"from": e["from"], "to": e["from"] + 10} for e in attacks]
    told = after.by_chance(attacks, good, after.spoken, 0.0, 86_400.0)
    assert told["noticed"] == told["ofEpisodes"] == 19
    assert told["byChanceMean"] < 4
    assert told["shareOfShiftsAtLeastAsGood"] < 0.05
    always = [{"from": 0.0, "to": 86_400.0}]
    told = after.by_chance(attacks, always, after.evidence, 0.0, 86_400.0)
    assert told["byChanceMean"] > 5  # one alert with a day of evidence "sees" nearly everything
    assert told == after.by_chance(attacks, always, after.evidence, 0.0, 86_400.0)


def test_nothing_is_described_before_the_single_evaluation(tmp_path, monkeypatch):
    monkeypatch.setattr(after.single, "paths", lambda _: {"evidence": tmp_path / "no.json"})
    with pytest.raises(after.single.independent.Unfit, match="not_evaluated_yet"):
        after.describe("any-source")
