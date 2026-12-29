"""MASTER-14D: what is done to scores for short events, and how several observers are counted."""

import math
import random

import pytest

pytest.importorskip("numpy")
from research.ai import deviation2 as method
from research.ai import model_studies as studies
from research.ai import short_events as short


def series(n=200, seed=1, holes=()):
    draw = random.Random(seed)  # noqa: S311 - repeatable
    times = [i * 10 for i in range(n) if i not in holes]
    return times, [draw.random() for _ in times]


def test_the_minute_is_the_products_own():
    times, scores = series(holes={5, 6, 7, 8, 9, 40, 41, 90})
    mine, theirs = short.WAYS[short.PRODUCT](times, scores), method.minute(times, scores)
    assert [t for t, _ in mine] == [t for t, _ in theirs]
    assert all(math.isclose(a, b) for (_, a), (_, b) in zip(mine, theirs, strict=True))


@pytest.mark.parametrize("name", list(short.WAYS))
def test_no_way_looks_ahead(name):
    """What is told for a window may not change with what comes after it."""
    times, scores = series(holes={30, 31})
    whole = dict(short.WAYS[name](times, scores))
    for cut in (20, 60, 150):
        part = short.WAYS[name](times[:cut], scores[:cut])
        assert part == [(t, whole[t]) for t, _ in part]


def test_one_high_window_and_a_hole():
    times, scores = list(range(0, 1000, 10)), [0.1] * 100
    scores[50] = 1.0
    ways = {n: dict(w(times, scores)) for n, w in short.WAYS.items()}
    assert ways["single_10s"][500] == 1.0
    assert ways["two_of_three"][500] == ways["two_of_three"][510] == 0.1  # one alone is not two
    assert ways["sudden_change"][500] == pytest.approx(0.9)
    assert ways["mean_60s"][500] == pytest.approx(0.25)
    scores[51] = 1.0
    assert dict(short.repeated(times, scores))[510] == 1.0
    gone = [(t, s) for t, s in zip(times, scores, strict=True) if t != 510]
    assert 510 not in dict(short.repeated(*map(list, zip(*gone, strict=True))))


def test_each_way_gets_its_own_threshold_by_the_same_rule():
    parts = [series(900, seed) for seed in (1, 2, 3)]
    limits = short.limits_of(parts)
    assert set(limits) == {*short.WAYS, "several_scales"}
    for name, limit in limits.items():
        told = [s for p in parts for _, s in short.marks(*p, limits)[name]]
        assert sum(s > limit for s in told) <= 0.01 * len(told)


def test_noticed_counts_from_the_events_first_window_to_a_minute_after_it():
    told = [(t, 1.0 if t in (90, 200) else 0.0) for t in range(0, 400, 10)]
    assert short.noticed(told, 0.5, 103, 133) is None  # 90 is before, 200 is after 133 + 60
    assert short.noticed(told, 0.5, 103, 143) == 200 + 10 - 103
    assert short.noticed(told, 0.5, 93, 103) == 7


def test_an_event_that_many_see_is_one_event():
    rows = [
        {
            "hours": 2.0,
            "newAlerts": [100],
            "clean": {
                "rules": [100],
                "forest": [100, 110],
                "lightgbm": [120],
                "autoencoder": [5000],
            },
            "cases": [
                {
                    "start": 0,
                    "rules": False,
                    "marks": {
                        "forest": [10, 20, 30],
                        "lightgbm": [30, 40],
                        "autoencoder": [10, 20, 30],
                    },
                    "twin": {"forest": [], "lightgbm": [], "autoencoder": [10, 20, 30]},
                }
            ],
        }
    ]
    all_ = studies.company(rows, studies.MEMBERS)
    assert (all_["noticed"], all_["falseEventsPerHour"]) == (1, 1.0)  # 100 to 120 once, and 5000
    assert studies.company(rows, ("lightgbm",))["noticed"] == 0  # two marks are too few
    assert studies.company(rows, ("autoencoder",))["noticed"] == 0  # marked without malware too
    pair = studies.company(rows, ("rules",), pair=True)
    assert studies.agreed(rows[0]["clean"]) == []  # the rules are no model
    assert (pair["noticed"], pair["falseEventsPerHour"]) == (1, 0.5)
    assert studies.agreed(rows[0]["cases"][0]["marks"]) == [10, 20, 30]


def test_the_variants_cut_what_lies_far_and_keep_the_recipe():
    draw = random.Random(3)  # noqa: S311 - repeatable
    rows = [[draw.gauss(i, 1) for i in range(len(studies.NAMES))] for _ in range(400)]
    before = studies.three_models.HIDDEN
    for name, make in studies.VARIANTS.items():
        model = make(rows, 1)
        far = [[1e6] * len(studies.NAMES)]
        assert abs(model.scaled(studies.np.array(far))).max() == studies.FAR, name
        assert model.score(far)[0] > model.score(rows[:1])[0]
        assert model.layers[0][0].shape[1] == (6 if name == "small" else 12)
    assert before == studies.three_models.HIDDEN
