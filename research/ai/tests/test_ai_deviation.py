"""MASTER-07. Trees grown by scikit-learn, scored by the product's own code. Invented rows."""

import copy
import json
import math
import random

import pytest

from research.ai import deviation as dv
from research.ai.features2 import SCHEMA_SHA256

product = dv.product
WIDTH = len(product.NAMES)


def rows(seed, count, shift=0.0):
    rng = random.Random(seed)  # noqa: S311 - repeatable, not a secret
    out = []
    for _ in range(count):
        r = [rng.gauss(shift, 1 + i / 8) for i in range(WIDTH)]
        for name in product.QUIET:  # the inputs that may be silent, in a third of the windows
            if rng.random() < 0.33:
                r[product.NAMES.index(name)] = math.nan
        out.append(r)
    return out


@pytest.fixture(scope="module")
def forest():
    model = dv.fit_forest(rows(1, 900), dv.SEEDS[0])
    return model, dv.export_forest(model, "isolation-test")


def test_scores_equal_scikit_learn_also_with_missing_values(forest):
    model, table = forest
    mixed = rows(1, 900) + rows(2, 400) + rows(3, 200, shift=6.0)
    assert dv.largest_gap(dv.read(dv.raw(table)), model, mixed) < dv.TOLERANCE


def test_unusual_rows_score_higher_and_scores_are_no_percentage(forest):
    _, table = forest
    read = dv.read(dv.raw(table))
    usual = sorted(read.score(r) for r in rows(4, 300))
    far = sorted(read.score(r) for r in rows(5, 300, shift=8.0))
    assert usual[150] < far[150]
    assert all(0 < s < 1 for s in usual + far)
    assert read.score_type == "deviation_score"


def test_the_same_seed_gives_the_same_file_and_the_same_scores(forest):
    _, table = forest
    again = dv.export_forest(dv.fit_forest(rows(1, 900), dv.SEEDS[0]), "isolation-test")
    assert dv.raw(again) == dv.raw(table)
    one, two = dv.read(dv.raw(table)), dv.read(dv.raw(again))
    assert [one.score(r) for r in rows(6, 50)] == [two.score(r) for r in rows(6, 50)]


def test_a_known_small_tree_gives_the_known_number():
    # 4 training rows: one split off at the root, three left together.
    tree = {"f": [0, -1, -1], "t": [1.5, 0.0, 0.0], "l": [1, 0, 0], "r": [2, 0, 0],
            "m": [1, 0, 0], "n": [0, 1, 3]}  # fmt: skip
    table = dv._head(product.ISOLATION_SCHEMA, "known", 0.5) | {"subsample": 4, "trees": [tree]}
    read = dv.read(dv.raw(table))

    def c(n):
        return 2 * (math.log(n - 1) + 0.5772156649015329) - 2 * (n - 1) / n

    low, high, silent = ([x] + [0.0] * (WIDTH - 1) for x in (1.0, 2.0, math.nan))
    assert read.score(low) == pytest.approx(2 ** (-1 / c(4)), abs=1e-15)
    assert read.score(high) == pytest.approx(2 ** (-(1 + c(3)) / c(4)), abs=1e-15)
    assert read.score(silent) == read.score(low)  # the learned side of a missing value
    assert [product.path_constant(n) for n in (0, 1, 2)] == [0, 0, 1]


def broken(table, change):
    new = copy.deepcopy(table)
    change(new)
    return new


def put(tree, column, i, value):
    def change(t):
        t["trees"][tree][column][i] = value

    return change


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda t: t.update(featureSchemaSha256="0" * 64), "feature_schema_mismatch"),
        (lambda t: t.update(contractSha256="0" * 64), "input_contract_mismatch"),
        (lambda t: t["features"].reverse(), "input_order_mismatch"),
        (lambda t: t.update(task="horizontal_scan"), "model_format_invalid"),
        (lambda t: t.update(scoreType="uncalibrated_probability"), "model_format_invalid"),
        (lambda t: t.update(threshold=True), "model_format_invalid"),
        (lambda t: t.update(threshold=1.5), "model_format_invalid"),
        (lambda t: t.update(subsample=128), "model_structure_invalid"),
        (lambda t: t.update(trees=[]), "model_format_invalid"),
        (lambda t: t.update(trees=t["trees"] * 6), "model_format_invalid"),
        (lambda t: t["trees"][0]["n"].pop(), "model_format_invalid"),
        (lambda t: t["trees"][0].update(code="x"), "model_format_invalid"),
        (put(0, "l", 0, 0), "model_structure_invalid"),  # a loop
        (put(0, "l", 0, 10**6), "model_structure_invalid"),  # outside the tree
        (lambda t: put(0, "r", 0, t["trees"][0]["l"][0])(t), "model_structure_invalid"),  # shared
        (put(0, "f", 0, WIDTH), "model_format_invalid"),
        (put(0, "f", 0, 1.0), "model_format_invalid"),
        (put(0, "m", 0, 2), "model_format_invalid"),
        (put(0, "t", 0, "1"), "model_format_invalid"),
    ],
)
def test_a_damaged_forest_is_refused(forest, change, code):
    with pytest.raises(product.DeviationError, match=code):
        dv.read(dv.raw(broken(forest[1], change)))


def test_numbers_that_are_not_json_and_deep_trees_are_refused(forest):
    good = dv.raw(forest[1]).decode()
    cut = good.index('"t":[') + 5
    for word in ("NaN", "Infinity", "-Infinity", "1e999"):
        bad = good[:cut] + word + good[good.index(",", cut) :]
        with pytest.raises(product.DeviationError):
            dv.read(bad.encode())
    for bad in (b"", b"[]", b"\xff\xfe", b"[" * 100_000, b"null"):
        with pytest.raises(product.DeviationError):
            dv.read(bad)
    # A chain deeper than any tree of this training can be.
    n = product.MAX_DEPTH + 2
    chain = {"f": [0, -1] * n + [-1], "t": [0.0] * (2 * n + 1), "m": [0] * (2 * n + 1),
             "l": [i + 1 if i % 2 == 0 and i < 2 * n else 0 for i in range(2 * n + 1)],
             "r": [i + 2 if i % 2 == 0 and i < 2 * n else 0 for i in range(2 * n + 1)],
             "n": [0, 1] * n + [1]}  # fmt: skip
    table = broken(forest[1], lambda t: t.update(trees=[chain], subsample=n + 1))
    with pytest.raises(product.DeviationError, match="model_structure_invalid"):
        dv.read(dv.raw(table))


def test_the_plain_reference_is_the_mean_of_the_three_largest_distances():
    table = dv.fit_robust(rows(1, 900), "robust-test") | {"threshold": 4.0}
    read = dv.read(dv.raw(table))
    r = [0.0] * WIDTH
    centre = table["centre"]
    want = sorted((abs(0 - m) / s for m, s in centre.values()), reverse=True)[:3]
    assert read.score(r) == pytest.approx(sum(want) / 3)
    assert read.score([math.nan] * WIDTH) is None  # too little to say anything
    for change in (lambda t: t["centre"].update(packets_per_second=[0.0, 0.0]),
                   lambda t: t["centre"].update(other=[0.0, 1.0]),
                   lambda t: t.update(top=0), lambda t: t.update(minPresent=99)):  # fmt: skip
        with pytest.raises(product.DeviationError):
            dv.read(dv.raw(broken(table, change)))


# ------------------------------------------------------------------------------- the input contract
def window(**change):
    named = {name: 0.5 for name in dv.FEATURES} | {"packets_per_second": 10.0} | change
    return named, {k: "no_tcp" for k, v in named.items() if v is None}


def test_one_transform_and_three_kinds_of_no_value():
    named, _ = window()
    values, why = product.row(named, {}, [])
    assert why is None
    assert values[0] == math.log1p(10.0)
    assert values[product.NAMES.index("inbound_packet_share")] == 0.5
    share = "tcp_reset_packet_share"
    quiet, _ = product.row(named | {share: None}, {share: "no_tcp"}, [])
    assert math.isnan(quiet[product.NAMES.index(share)])  # silence is a value of its own, not zero
    late = product.row(named | {"new_flow_share": None}, {"new_flow_share": "flow_warmup"}, [])
    assert late == (None, "history_too_short")
    lost = product.row(named | {share: None}, {share: "transport_header_incomplete"}, [])
    assert lost == (None, "transport_header_incomplete")
    # The same word on an input that is never silent is a gap, not a silence.
    assert product.row(named | {"remote_hosts": None}, {"remote_hosts": "no_tcp"}, [])[0] is None


@pytest.mark.parametrize("flag", product.UNUSABLE)
def test_a_window_with_a_broken_observation_is_not_judged(flag):
    assert product.row(window()[0], {}, [flag]) == (None, flag)


@pytest.mark.parametrize(
    ("value", "code"),
    [(math.nan, "input_not_finite"), (math.inf, "input_not_finite"), (-1.0, "input_out_of_range"),
     (True, "input_not_finite"), ("1", "input_not_finite")],
)  # fmt: skip
def test_a_forbidden_input_is_refused_not_repaired(value, code):
    assert product.row(window(packets_per_second=value)[0], {}, []) == (None, code)


def test_a_missing_name_and_a_huge_input_are_refused(forest):
    named, _ = window()
    del named["remote_hosts"]
    assert product.row(named, {}, []) == (None, "input_missing")
    with pytest.raises(product.DeviationError, match="input_out_of_range"):
        dv.read(dv.raw(forest[1])).score([1e300] * WIDTH)


def test_no_identity_label_or_clock_is_an_input():
    words = ("ip_address", "mac", "host_id", "start", "label", "file", "name", "device", "dataset")
    assert not [n for n in product.NAMES if any(w in n for w in words)]
    assert set(product.NAMES) <= set(dv.FEATURES)
    assert "contact_interval_cv_min" not in product.NAMES  # its past has no fixed length


# -------------------------------------------------------------------------------------- experiment
def test_parts_never_touch_and_the_threshold_comes_from_calibration():
    stamps = [(1000 + 10 * i, [float(i)]) for i in range(2000)]
    train, calibration = dv.split(stamps)
    assert calibration[0][0] - (train[-1][0] + 10) >= product.HISTORY_SECONDS
    assert not {s for s, _ in train} & {s for s, _ in calibration}
    scores = [float(i) for i in range(1000)]
    cut = dv.operating_point(scores)
    assert sum(s > cut for s in scores) <= dv.FLAG_SHARE * 1000
    assert dv.operating_point([1.0] * 500) == 1.0  # equal scores flag nothing: no forced share


def test_auc_and_episodes_on_known_cases():
    assert dv.auc([1, 2, 3], [4, 5]) == 1
    assert dv.auc([4, 5], [1, 2, 3]) == 0
    assert dv.auc([1, 1], [1, 1, 1]) == 0.5
    assert dv.auc([1, 3], [2, 2]) == 0.5
    assert dv.episodes([]) == 0
    assert dv.episodes([0, 10, 70, 131]) == 2


def result(own_auc, reference, share=0.01, rank=0.99):
    def method(value):
        return {"flaggedShare": share, "episodesPerHour": 1.0, "aucOwnAgainstOtherDevices": value}

    return {"status": "EVALUATED", "methods": {
        "robust": method(reference),
        "isolation_forest": method(own_auc) | {"seedSpearman": [rank, rank]}}}  # fmt: skip


@pytest.mark.parametrize(
    ("rows_", "want"),
    [
        ([result(0.9, 0.8)] * 6, "RESEARCH_CANDIDATE"),
        ([result(0.81, 0.8)] * 6, "NO_ADDED_VALUE"),
        ([result(0.9, 0.8)] * 3 + [result(0.7, 0.8)] * 3, "NO_ADDED_VALUE"),
        ([result(0.9, 0.8, share=0.03)] * 6, "REJECTED_LOAD"),
        ([result(0.9, 0.8)] * 5 + [result(0.9, 0.8, share=0.2)], "REJECTED_LOAD"),
        ([result(0.9, 0.8, rank=0.5)] * 6, "REJECTED_UNSTABLE"),
        ([result(0.9, 0.8)] * 5 + [{"status": "INSUFFICIENT_DATA"}], "INSUFFICIENT_DATA"),
    ],
)
def test_the_written_rules_decide(rows_, want):
    assert dv.decide(rows_)["isolation_forest"] == want


def test_training_needs_the_committed_design(monkeypatch):
    monkeypatch.setattr(dv, "FLAG_SHARE", 0.02)
    with pytest.raises(SystemExit, match="design is missing or differs"):
        dv.train()


def test_the_design_file_says_what_the_code_does():
    assert json.loads(dv.PLAN.read_text(encoding="utf-8")) == json.loads(dv.text(dv.plan()))
    assert dv.plan()["featureSchemaSha256"] == SCHEMA_SHA256
