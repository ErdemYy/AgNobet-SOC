"""MASTER-15: the offline measurement gives its permission to its own process only."""

import pytest

from research.ai import lesson_offline as offline


def test_the_permission_lives_only_in_the_command_line():
    said = offline.command(("lightgbm",))
    assert said[-2:] == ["1800", "lightgbm"]
    assert "'lightgbm': {'approval': 'offline measurement'" in said[3]
    product = offline.facts.PERMITTED  # dated, and not touched by what this file hands in
    assert {p["notAfter"] for p in product.values()} == {"2027-01-07T23:59:59+03:00"}
    assert offline.LEVELS["three"] == offline.NAMES
    assert offline.LEVELS["off"] == ()


def test_it_runs_only_what_is_named():
    for arguments in ([], ["live"], ["equal", "cost"]):
        with pytest.raises(SystemExit):
            offline.main(arguments)


def test_one_recording_alone_and_together_gives_the_trials_scores():
    item = offline.catalog.RECORDINGS["normal-2"]
    known = [("models", offline.catalog.MODELS[n]) for n in offline.NAMES] + [("recordings", item)]
    if not all(offline.catalog.present(kind, i) for kind, i in known):
        pytest.skip("the pinned files are not on this computer")
    rows = offline.equal_one(("normal-2", offline.NAMES))
    assert [r["model"] for r in rows] == list(offline.NAMES)
    assert all(r["sameAsTheRecordedTrial"] and r["sameThreshold"] and r["scored"] for r in rows)
