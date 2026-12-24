from collections import Counter

from scripts.ruff_delta import compare, symbols

SOURCE = "class A:\n    def f(self):\n        return 1\n\n\ndef g():\n    pass\n"


def test_a_moved_finding_is_not_new() -> None:
    # The key holds no line number: the same finding further down stays the same finding.
    key = ("a.py", "S101", "A.f", "assert x")
    assert compare(Counter([key]), Counter([key]))["added"] == 0


def test_a_repeated_finding_is_counted_and_a_replaced_one_is_seen() -> None:
    one, two = ("a.py", "S101", "f", "assert x"), ("a.py", "S101", "f", "assert y")
    assert compare(Counter([one]), Counter([one, one]))["added"] == 1
    swapped = compare(Counter([one]), Counter([two]))
    assert (swapped["old"], swapped["new"]) == (1, 1)
    assert (swapped["added"], swapped["removed"]) == (1, 1)


def test_the_enclosing_symbol_is_dotted() -> None:
    assert symbols(SOURCE) == [(1, 3, "A"), (2, 3, "A.f"), (6, 7, "g")]
    assert symbols("def broken(") == []
