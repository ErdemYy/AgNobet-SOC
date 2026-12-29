"""MASTER-14B. The decision over several computers, on invented results worked out by hand."""

import copy
import json

import pytest

from research.ai import deviation2 as second
from research.ai import external
from research.ai import independent_eval as single
from research.ai import independent_set as group
from research.ai.independent import Unfit
from research.ai.tests.test_ai_independent_eval import commit, git, stretch

NAMES = (*single.CANDIDATES, "robust", "linear_reconstruction", "target_count")
PLAIN = {"robust", "linear_reconstruction", "target_count"}


def run(share=0.01, hourly=1.0, marked=1, seen=5, rules=0):
    return {
        "cleanTime": {"markedShare": share, "falseAlarmsPerHour": hourly, "halfHours": 20,
                      "halfHoursMarked": None if marked is None else {"1": 9, "3": marked, "6": 0}},
        "episodes": {"noticed": seen},
        "kinds": {"scan": {"episodes": 6, "model": seen, "rules": rules}},
        "windows": {"confusion": {"tp": 90, "fn": 5, "fnWithoutScore": 5, "fp": 1, "tn": 900}},
    }  # fmt: skip


def result(enough=True, **change):
    """One computer; every seed of every candidate alike, the plain references a little worse."""
    methods, decisions = {}, {}
    for name in NAMES:
        one = run(seen=4) if name in PLAIN else run(**change)
        methods[name] = {"runs": [{"seed": i} | copy.deepcopy(one)
                                  for i in range(1 if name in PLAIN else 3)]}  # fmt: skip
        if name in single.CANDIDATES:
            methods[name]["seedAgreement"] = [0.97, 0.96]
            decisions[name] = {"seeds": [{"N1": {"met": enough}}] * 3}
    return {"metrics": {"methods": methods, "decisions": decisions}}


def six(**change):
    return {name: result(**change) for name in group.COMPUTERS}


def gains(own=0.95, plain=0.90):
    return {name: {"robust": [plain], "isolation_forest": [own] * 3, "autoencoder": [own] * 3}
            for name in group.COMPUTERS}  # fmt: skip


def status(results, name="lightgbm", against=None):
    return group.decide(results, gains() if against is None else against, name)


def test_the_limits_are_the_earlier_ones_and_the_six_were_named_before_any_data():
    told = group.method()
    assert told["limits"] == {k: second.LIMITS[k] for k in sorted(second.LIMITS)}
    assert (group.LIMITS["devices"], group.LIMITS["worstShare"]) == (6, 0.05)
    assert list(told["computers"].values()).count("windows") == 4
    committed = json.loads(group.template_path().read_text("utf-8"))
    assert committed == single.as_json(told)


@pytest.mark.parametrize("name", single.CANDIDATES)
def test_even_when_everything_is_met_nothing_is_accepted(name):
    said = status(six(), name)
    assert said["status"] == "PASSED_ON_ONE_NETWORK"
    assert said["accepted"] is False
    assert {"windows_10_or_11", "another_publisher", "user_decision"} <= set(said["stillMissing"])
    assert ("K4" in said["met"]) == (name in group.OWN)  # LightGBM knows no "own" computer


def test_five_computers_or_five_with_enough_labels_are_too_few():
    five = dict(list(six().items())[:5])
    assert status(five)["status"] == "INSUFFICIENT_DATA"
    poor = six() | {"ctu-sme-11-macbook-1": result(enough=False)}
    said = status(poor)
    assert said["status"] == "INSUFFICIENT_DATA"
    assert said["seeds"][0]["K1"]["computers"] == 5


def test_a_computer_with_few_labels_still_counts_for_the_load():
    poor = six() | {"ctu-sme-11-macbook-1": result(enough=False, share=0.2)}
    assert status(poor)["met"]["K2"] is False


@pytest.mark.parametrize(
    ("where", "change", "failed", "code"),
    [
        ("ctu-sme-11-win7ad-1", {"share": 0.06}, "K2", "REJECTED_LOAD"),  # the worst computer
        (None, {"share": 0.021}, "K2", "REJECTED_LOAD"),  # the median
        (None, {"hourly": 2.1}, "K2", "REJECTED_LOAD"),
        (None, {"marked": 3}, "K5", "REJECTED_LOAD"),  # W1 falls with it
        (None, {"seen": 4}, "K7", "NO_ADDED_VALUE"),
        (None, {"rules": 2}, "K6", "NO_ADDED_VALUE"),  # the rules met it already
    ],
)
def test_each_condition_can_stop_it(where, change, failed, code):
    results = six() | {n: result(**change) for n in group.COMPUTERS if where in (None, n)}
    said = status(results)
    assert (said["met"][failed], said["status"]) == (False, code)


def test_quiet_mac_and_linux_computers_do_not_hide_loud_windows_ones():
    """Over all six the median is fine; over the four Windows computers it is not."""
    loud = {n: result(share=0.03) for n in ("ctu-sme-11-win7ad-1", "ctu-sme-11-win7full-1",
                                            "ctu-sme-11-win7full-2")}  # fmt: skip
    said = status(six(share=0.005) | loud)
    assert said["met"]["K2"] is True
    assert (said["met"]["W1"], said["status"]) == (False, "REJECTED_LOAD")


def test_one_bad_seed_is_enough_and_a_missing_number_is_never_met():
    results = six()
    results["ctu-sme-11-win7ad-1"]["metrics"]["methods"]["lightgbm"]["runs"][2]["cleanTime"][
        "markedShare"] = 0.5  # fmt: skip
    assert status(results)["status"] == "REJECTED_LOAD"
    assert status(six(share=None, marked=None))["met"]["K2"] is None
    assert status(six(share=None, marked=None))["status"] == "NOT_MEASURABLE"
    unstable = six()
    unstable["ctu-sme-11-win7ad-1"]["metrics"]["methods"]["lightgbm"]["seedAgreement"] = [0.97, 0.8]
    assert status(unstable)["status"] == "REJECTED_UNSTABLE"


def test_own_behaviour_has_to_beat_the_plain_reference_on_most_computers():
    said = status(six(), "isolation_forest", gains(own=0.91))
    assert (said["met"]["K4"], said["status"]) == (False, "NO_ADDED_VALUE")  # gain under 0.02
    some = gains()
    for name in list(some)[:3]:
        some[name]["isolation_forest"] = [0.5] * 3
    assert status(six(), "isolation_forest", some)["met"]["K4"] is False
    assert status(six(), "isolation_forest", {})["met"]["K4"] is None


def test_the_autoencoder_is_held_against_the_forest_and_the_linear_method():
    results = six()
    for r in results.values():
        for forest in r["metrics"]["methods"]["isolation_forest"]["runs"]:
            forest["episodes"]["noticed"] = 6
            forest["cleanTime"]["halfHoursMarked"]["3"] = 0
    said = status(results, "autoencoder")
    assert (said["met"]["A1"], said["met"]["A2"]) == (False, False)


def test_cross_scores_use_clean_time_of_the_test_part_only(monkeypatch):
    """Each invented computer has a level of its own; its model scores the distance from it."""
    monkeypatch.setattr(single, "TRAIN_LEAST", 100)

    class Near:
        def __init__(self, level):
            self.level = level

        def score(self, values):
            assert values[0] != 9.0  # the attack is never shown to it
            return abs(values[0] - self.level)

    seen = []

    def fitted(train, name, seed):
        seen.append((name, seed))
        return Near(train[0].values[0]), b""

    monkeypatch.setattr(single, "fitted", fitted)
    kept = {}
    for i, name in enumerate(("a", "b")):
        rows = stretch(0, 900, level=float(i))
        kept[name] = rows + stretch(12_000, 40, "malicious", 9.0) + stretch(14_000, 100, level=i)
    told = group.cross(kept)
    assert told["a"] == told["b"] == {"robust": [1.0], "isolation_forest": [1.0] * 3,
                                      "autoencoder": [1.0] * 3}  # fmt: skip
    assert len(seen) == 2 * 7


# ------------------------------------------------------------------------------------ the one look
@pytest.fixture
def folder(tmp_path, monkeypatch):
    git(tmp_path, "init", "-q")
    monkeypatch.setattr(external, "ROOT", tmp_path)
    monkeypatch.setattr(single.independent, "store", lambda: tmp_path / "local" / "independent")
    group.write_template()
    return tmp_path


def refused(code):
    with pytest.raises(Unfit) as why:
        group.evaluate()
    assert str(why.value) == code


def measured(name, **change):
    where = single.paths(name)
    body = result(**change) | {"source": {"sourceJsonSha256": "s"}}
    where["evidence"].write_text(json.dumps(body), "utf-8")
    where["prepared"].parent.mkdir(parents=True, exist_ok=True)
    single.three_data._write(where["prepared"], {
        "source": "s", "rows": [], "check": {"verdict": "COMPATIBLE"}})  # fmt: skip


def test_it_runs_once_after_every_named_computer_was_looked_at(folder, monkeypatch):
    monkeypatch.setattr(group, "cross", lambda rows: gains())
    refused("template_not_committed")
    commit()
    refused("computers_missing")
    first, *rest = group.COMPUTERS
    for name in rest:
        measured(name)
    assert group.state()[first]["state"] == "not_looked_at"
    refused("computers_missing")
    measured(first)
    refused("result_not_committed")
    commit()
    assert set(group.evaluate().values()) == {"PASSED_ON_ONE_NETWORK"}
    kept = json.loads(group.result_path().read_text("utf-8"))
    assert kept["activation"] == "BLOCKED"
    refused("already_evaluated")


def test_a_computer_that_does_not_fit_is_not_replaced(folder, monkeypatch):
    monkeypatch.setattr(group, "cross", lambda rows: {})
    first, *rest = group.COMPUTERS
    for name in rest:
        measured(name)
    where = single.paths(first)["prepared"]
    where.parent.mkdir(parents=True)
    single.three_data._write(where, {"check": {"verdict": "NOT_USABLE"}})
    commit()
    assert group.state()[first]["state"] == "not_usable"
    assert set(group.evaluate().values()) == {"INSUFFICIENT_DATA"}
