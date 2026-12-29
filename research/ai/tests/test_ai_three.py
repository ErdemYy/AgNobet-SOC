"""MASTER-13. The three candidates, their tables, the labelled windows and the fixed gates."""

import json
import math
import random

import pytest

from research.ai import deviation2 as second
from research.ai import three, three_data, three_models
from research.ai.features2 import FEATURES

NAMES = three_models.NAMES


def rows(count, seed=1, shift=0.0):
    rng = random.Random(seed)  # noqa: S311 - made-up test rows
    out = []
    for _ in range(count):
        base = rng.gauss(0, 1)
        row = [base * (i % 3) + rng.gauss(0, 0.2) + shift for i in range(len(NAMES))]
        if rng.random() < 0.2:
            row[-1] = math.nan  # a silent input
        out.append(row)
    return out


def window(start, value=0.5):
    return {"start": start, "values": [value] * len(FEATURES), "missing": {},
            "quality": {"flags": []}}  # fmt: skip


# ---------------------------------------------------------------------------------- the makers
@pytest.mark.parametrize("name", list(three_models.OWN))
def test_the_product_reads_every_own_behaviour_model_to_the_same_score(name):
    train, fresh = rows(400), rows(40, 2) + rows(10, 3, shift=6.0)
    model = three_models.OWN[name](train, three_models.SEEDS[0])
    raw = three_models.export(model, train, name=name, version="t", threshold=0.5)
    table = three_models.read(raw)
    assert table.family == name
    for mine, row in zip(model.score(fresh), fresh, strict=True):
        assert table.score(row) == pytest.approx(mine, abs=1e-9)


@pytest.mark.parametrize("name", ["linear_reconstruction", "isolation_forest", "autoencoder"])
def test_traffic_unlike_the_training_rows_scores_higher(name):
    model = three_models.OWN[name](rows(400), three_models.SEEDS[0])
    usual, odd = model.score(rows(60, 5)), model.score(rows(60, 6, shift=8.0))
    assert sorted(usual)[30] < sorted(odd)[30]


def test_the_autoencoder_stops_on_the_last_part_and_keeps_ten_minutes_apart():
    x = three_models.np.arange(1000 * len(NAMES), dtype=float).reshape(1000, -1)
    fitted, held = three_models.Autoencoder.parts(None, x)
    assert len(held) == 150
    assert held[0][0] - fitted[-1][0] == (61 + 1) * len(NAMES)


def test_the_same_seed_gives_the_same_autoencoder_and_another_seed_another_one():
    train, fresh = rows(300), rows(20, 9)
    a, b, c = (three_models.Autoencoder(train, s).score(fresh) for s in (7, 7, 8))
    assert a == b != c


def test_the_tree_model_reads_back_exactly_and_stops_on_the_held_rows():
    # One label in five is wrong, so there is a point after which more trees only learn noise.
    x = rows(300) + rows(300, 2, shift=0.5)
    y, w = [int((i >= 300) != (i % 5 == 0)) for i in range(600)], [1.0] * 600
    held = (rows(80, 3) + rows(80, 4, shift=0.5),
            [int((i >= 80) != (i % 5 == 0)) for i in range(160)], [1.0] * 160)  # fmt: skip
    model = three_models.Boosted(x, y, w, 7, held)
    assert 1 <= model.rounds < three_models.LIGHTGBM["n_estimators"]
    table = three_models.read(
        three_models.export(model, x[:300], name="t", version="t", threshold=0.5)
    )
    fresh = rows(50, 5, shift=0.7)
    for mine, row in zip(model.score(fresh), fresh, strict=True):
        assert table.score(row) == pytest.approx(mine, abs=1e-9)


def test_a_changed_input_order_is_refused():
    train = rows(200)
    raw = json.loads(three_models.export(
        three_models.Robust(train), train, name="t", version="t", threshold=1.0))  # fmt: skip
    raw["features"][0], raw["features"][1] = raw["features"][1], raw["features"][0]
    with pytest.raises(three_models.product.DeviationError):
        three_models.read(json.dumps(raw).encode())


def test_target_count_is_one_input_and_learns_nothing():
    row = [0.0] * len(NAMES)
    row[NAMES.index("attempt_targets_1m")] = 7.0
    assert three_models.TargetCount().score([row]) == [7.0]


# ---------------------------------------------------------------------------- labelled windows
@pytest.fixture
def made(monkeypatch):
    """Two computers with a clean day each; in the mixtures only some windows are malicious."""
    start = three_data.STARTS[0]
    marks = {f"{f}-{k}": [0, 12, 25] for f in three.mix.FAMILIES for k in three.mix.LATER}
    monkeypatch.setattr(three.kept, "marks", lambda: marks)
    day = [window(1000 + 10 * i) for i in range(40)]
    monkeypatch.setattr(three.data, "load", lambda *_: day)

    def mixture(case):
        return [window(case[1] - 20 + 10 * i, 1.0) for i in range(12)]

    monkeypatch.setattr(three.kept, "load", mixture)
    three.usable.cache_clear()
    three.laid.cache_clear()
    yield start
    three.usable.cache_clear()
    three.laid.cache_clear()


def test_only_windows_with_a_malicious_flow_are_positive_and_the_rest_is_left_out(made):
    got = three.labelled("AC", ["mirai", "torii"])
    cases = 2 * len(three_data.STARTS) * len(three.mix.LATER)
    assert got["counts"] == {"clean": 80, "mirai": 3 * cases, "torii": 3 * cases}
    assert got["leftOut"] == 2 * cases * (10 - 3)  # windows before the start are not even counted
    clean = sum(w for w, y in zip(got["w"], got["y"], strict=True) if not y)
    bad = sum(w for w, y in zip(got["w"], got["y"], strict=True) if y)
    assert clean == pytest.approx(bad)


def test_a_left_out_family_never_reaches_the_training_rows(made):
    assert "hakai" not in three.labelled("AC", ["mirai"])["counts"]


# ---------------------------------------------------------------------------- the day and the gates
@pytest.fixture
def friday(monkeypatch):
    kept = {"signals": [], "botWindows": []}
    monkeypatch.setattr(three.kept, "friday", lambda _: kept)
    three.unclean.cache_clear()
    yield kept
    three.unclean.cache_clear()


def test_the_bot_hour_and_every_labelled_flow_are_not_clean_time(friday):
    low, high = three.first.BOT_SCHEDULE
    friday["botWindows"] = [low - 20_000]
    assert not three.clean(low, "B")
    assert not three.clean(low - second.GUARD, "B")
    assert three.clean(high + second.GUARD + 10, "B")
    assert three.clean(low, "A")  # this computer is not on the publisher's list
    assert not three.clean(low - 20_000 + second.GUARD, "A")  # yet one flow of it is labelled
    assert three.clean(low - 20_000 + second.GUARD + 20, "A")


def test_clean_time_counts_the_model_beside_the_rules(friday, monkeypatch):
    begin = 1_000_000
    day = [window(begin + 10 * i) for i in range(720)]  # two hours
    scored = [(begin + 10 * i, 1.0 if 100 <= i < 104 else 0.0) for i in range(720)]
    signals = [
        {"detector": "beacon_periodicity", "from": begin + 1010, "to": begin + 1020,
         "decision": "alerted"},
        {"detector": "outbound_volume", "from": begin + 6000, "to": begin + 6060,
         "decision": "alerted"},
        {"detector": "dns_anomaly", "from": begin + 6000, "to": begin + 6060,
         "decision": "rate_limited"},
    ]  # fmt: skip
    monkeypatch.setattr(three.data, "load", lambda *_: day)
    friday["signals"] = signals
    got = three.day_load("A", scored, 0.5)["clean"]
    assert got["hours"] == 2.0
    assert (got["flagged"], got["episodes"], got["ruleAlerts"]) == (4, 1, 2)
    assert got["halfHours"] == 4
    assert got["halfHoursNoticed"] == {"1": 1, "3": 1, "6": 0}
    assert got["beside"] == {"modelPeriods": 1, "rulePeriods": 2, "both": 1, "onlyModel": 0,
                             "onlyRules": 1}  # fmt: skip


def case(device, malware, flagged, added, segment=1):
    return {"device": device, "segment": segment, "malware": malware, "later": 0, "scored": 180,
            "ruleAlertsAdded": added, "flagged": flagged, "firstSeconds": None,
            "botWindowsBeneath": 0}  # fmt: skip


def test_a_case_whose_clean_twin_was_marked_stands_apart():
    got = three.table([
        case("A", None, 0, 0), case("A", "mirai", 5, 0), case("A", "torii", 0, 0),
        case("A", "hakai", 9, 1), case("A", "muhstik", 2, 1),
        case("B", None, 4, 0), case("B", "mirai", 5, 0),
    ])  # fmt: skip
    assert got == {"both": 1, "onlyRules": 1, "onlyModel": 1, "neither": 1,
                   "cleanTwinAlreadyMarked": {"both": 0, "onlyRules": 0, "onlyModel": 1,
                                              "neither": 0}}  # fmt: skip


def computers(control, noticed, share=0.01):
    return [{"flaggedShare": share, "episodesPerHour": 0.5, "cases": [
        case(x, None, 9 if i < control else 0, 0),
        case(x, "mirai", 9 if i < noticed else 0, 0)]} for i, x in enumerate("BDFHJK")]  # fmt: skip


def test_every_gate_must_hold_for_a_candidate():
    plain = computers(0, 1)
    good = three.gates(computers(0, 6), plain, [0.99], [0.1] * 6)
    assert good["status"] == "DEVELOPMENT_CANDIDATE"
    assert three.gates(computers(2, 6), plain, [0.99], [0.1] * 6)["status"] == "NO_ADDED_VALUE"
    assert three.gates(computers(0, 1), plain, [0.99], [0.1] * 6)["K7"]["met"] is False
    assert three.gates(computers(0, 6, 0.04), plain, [], None)["status"] == "REJECTED_LOAD"
    assert three.gates(computers(0, 6), plain, [0.2], None)["status"] == "REJECTED_UNSTABLE"
    assert "K4" not in three.gates(computers(0, 6), plain, [], None)


def test_a_control_half_hour_with_labelled_bot_flows_does_not_dilute_the_false_marks():
    runs = computers(0, 6)
    controls = [r["cases"][0] for r in runs]
    controls += [case(c["device"], None, 0, 0, segment=2) for c in controls]
    for r, c in zip(runs, controls[6:], strict=True):
        r["cases"].append(c)
    controls[0]["flagged"] = 9
    for c in controls[2:8]:
        c["botWindowsBeneath"] = 4
    got = three.gates(runs, computers(0, 1), [], None)
    assert (got["K5"]["met"], got["K5"]["controlNoticed"]) == (True, [1, 12])
    assert (got["K5b"]["met"], got["K5b"]["controlNoticed"]) == (False, [1, 6])
    assert got["status"] == "NO_ADDED_VALUE"


def test_the_gates_are_the_ones_of_the_second_experiment():
    assert three.plan()["limits"] == second.LIMITS


def test_the_plan_states_its_limits_and_leaves_independent_metrics_empty():
    plan = three.plan()
    assert plan["independentMetrics"] is None
    assert "no live use" in plan["evenIfItPasses"]
    assert set(plan["labelled"]["trainComputers"]).isdisjoint(plan["labelled"]["testComputers"])
    assert plan["contractSha256"] == three_models.product.CONTRACT_SHA256
