"""The ratchet fails on one more finding and stays quiet when debt is paid back."""

import json

from scripts import ruff_ratchet as r


def test_only_an_increase_is_a_problem() -> None:
    old = {"a.py": {"E501": 3, "S101": 1}, "gone.py": {"E501": 9}}
    assert r.worse(old, {"a.py": {"E501": 2}}) == []
    assert r.worse(old, {"a.py": {"E501": 4, "S101": 1}}) == ["a.py: E501 3 -> 4"]
    assert r.worse(old, {"new.py": {"F401": 1}}) == ["new.py: F401 0 -> 1"]


def test_the_baseline_holds_nothing_for_the_strict_folders() -> None:
    known = json.loads(r.BASELINE.read_text(encoding="utf-8"))
    assert not [f for f in known if f.startswith(("apps/", "packages/", "research/coverage/"))]


def test_an_assert_is_free_in_a_test_file_only() -> None:
    assert r.worse({}, {"x/test_a.py": {"S101": 5}}) == []
    assert r.worse({}, {"x/a.py": {"S101": 1}}) == ["x/a.py: S101 0 -> 1"]
