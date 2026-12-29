"""MASTER-14C: which inputs moved a score. Hand-made tables; nothing here was learned."""

import itertools
import json
import math
import random
import sys
from math import factorial
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]

import ai_explain as explain  # noqa: E402
import ai_trial_models as models  # noqa: E402
import pytest  # noqa: E402

from research.ai.features2 import SCHEMA_SHA256  # noqa: E402

N = len(models.NAMES)
USUAL = {name: [1.0, 0.5] for name in models.NAMES}
HEAD = {
    "id": "TEST-ONLY",
    "version": "1",
    "featureSchemaSha256": SCHEMA_SHA256,
    "contractSha256": models.CONTRACT_SHA256,
    "features": list(models.NAMES),
    "usual": USUAL,
}


def read(data):
    return models.read(json.dumps(data).encode(), schema_sha256=SCHEMA_SHA256)


def grow(rng, inputs, depth, leaf, columns):
    """One random tree in the file's column form; children lie behind their parent."""
    at = len(columns["f"])
    split = depth > 0 and rng.random() < 0.85
    row = {"f": rng.choice(inputs) if split else -1, "t": round(rng.uniform(0, 2), 3)}
    for k in columns:
        columns[k].append(row.get(k, 0))
    if not split:
        columns["t"][at] = 0.0
        leaf(columns, at)
        return at
    columns["m"][at] = rng.randint(0, 1)
    columns["l"][at] = grow(rng, inputs, depth - 1, leaf, columns)
    columns["r"][at] = grow(rng, inputs, depth - 1, leaf, columns)
    return at


def boosted(rng, inputs, trees=5, depth=4):
    out = []
    for _ in range(trees):
        columns = {k: [] for k in "ftlrmv"}

        def leaf(c, i):
            c["v"][i] = round(rng.uniform(-1, 1), 4)

        grow(rng, inputs, depth, leaf, columns)
        out.append(columns)
    return read(
        HEAD
        | {
            "schema": models.MODEL_SCHEMA,
            "task": models.SUSPICION,
            "scoreType": "uncalibrated_probability",
            "link": "sigmoid",
            "float32": False,
            "threshold": 0.5,
            "base": 0.1,
            "trees": out,
        }
    )


def raw(table, x):
    p = table.score(x)
    return math.log(p / (1 - p))


def brute(value, x, ref, inputs):
    """Shapley's own definition: the mean gain over every order of the inputs."""
    out = [0.0] * N
    for k in inputs:
        rest = [i for i in inputs if i != k]
        for size in range(len(rest) + 1):
            for chosen in itertools.combinations(rest, size):
                weight = factorial(size) * factorial(len(rest) - size) / factorial(len(inputs))
                base = [x[i] if i in chosen else ref[i] for i in range(N)]
                out[k] += weight * (
                    value([x[k] if i == k else v for i, v in enumerate(base)]) - value(base)
                )
    return out


@pytest.mark.parametrize("seed", range(6))
def test_tree_shares_are_the_exact_shapley_values(seed):
    rng = random.Random(seed)  # noqa: S311 - repeatable, not a secret
    inputs = [2, 5, 9, 11, 20]
    table = boosted(rng, inputs)
    x = [rng.uniform(0, 2) for _ in range(N)]
    x[5] = math.nan if seed % 2 else x[5]  # a silent input follows its learned side
    ref = explain.reference(table, x)
    found = explain.parts(table, x)
    assert found == pytest.approx(brute(lambda v: raw(table, v), x, ref, inputs), abs=1e-9)
    assert math.fsum(found) == pytest.approx(raw(table, x) - raw(table, ref), abs=1e-9)
    assert all(found[i] == 0 for i in range(N) if i not in inputs)


def forest():
    """Input 0 far above its usual level is cut off at once; everything else lies deep."""
    tree = {
        "f": [0, 3, -1, -1, -1],
        "t": [3.0, 1.0, 0.0, 0.0, 0.0],
        "l": [1, 2, 0, 0, 0],
        "r": [4, 3, 0, 0, 0],
        "m": [1, 1, 0, 0, 0],
        "n": [0, 0, 5, 2, 1],
    }
    return read(
        HEAD
        | {
            "schema": models.base.ISOLATION_SCHEMA,
            "task": models.base.TASK,
            "scoreType": models.base.SCORE_TYPE,
            "threshold": 0.6,
            "subsample": 8,
            "trees": [tree],
        }
    )


def test_a_short_path_in_the_forest_counts_as_raising_the_score():
    table = forest()
    x = [1.0] * N
    assert explain.tell(table, [(x, explain.parts(table, x))]) == []  # the usual level itself
    x[0] = 5.0
    assert table.score(x) > table.score([1.0] * N)
    told = explain.tell(table, [(x, explain.parts(table, x))])
    assert [t["name"] for t in told] == [models.NAMES[0]]
    assert told[0]["share"] == 1
    assert told[0]["value"] == pytest.approx(math.expm1(5.0), abs=1e-3)  # back in its own unit
    assert told[0]["usual"] == pytest.approx(math.expm1(1.0), abs=1e-3)
    assert told[0]["distance"] == 8
    x[0] = 0.0  # below the usual level the forest sees nothing unusual
    assert explain.tell(table, [(x, explain.parts(table, x))]) == []


def network():
    one = [0.0] * N
    return read(
        HEAD
        | {
            "schema": models.RECONSTRUCTION_SCHEMA,
            "family": "autoencoder",
            "task": models.base.TASK,
            "scoreType": models.base.SCORE_TYPE,
            "activation": "tanh",
            "threshold": 1.0,
            "mean": [1.0] * N,
            "scale": [0.5] * N,
            "layers": [{"w": [one], "b": [0.0]}, {"w": [[0.0]] * N, "b": [0.0] * N}],
        }
    )


def test_the_network_is_told_by_its_own_misses():
    table = network()
    x = [1.0] * N
    x[4], x[7], x[9] = 2.0, 3.0, math.nan  # misses 4 and 16; the silent input is not judged
    told = explain.tell(table, [(x, explain.parts(table, x))])
    assert [(t["name"], t["share"]) for t in told] == [
        (models.NAMES[7], 0.8),
        (models.NAMES[4], 0.2),
    ]
    assert math.fsum(explain.parts(table, x)) / (N - 1) == pytest.approx(table.score(x))


def test_a_minute_is_told_as_a_whole_and_a_missing_value_stays_missing():
    table = network()
    first, second = [1.0] * N, [1.0] * N
    first[4], second[4], second[8] = 2.0, math.nan, 1.5
    told = explain.tell(table, [(v, explain.parts(table, v)) for v in (first, second)])
    assert [t["name"] for t in told] == [models.NAMES[4], models.NAMES[8]]
    assert told[0]["value"] == pytest.approx(models_unit(4, 2.0), abs=1e-3)  # of the one it had
    silent = [math.nan if i == 4 else 1.0 for i in range(N)]
    fake = [1.0 if i == 4 else 0.0 for i in range(N)]
    (one,) = explain.tell(table, [(silent, fake)])
    assert (one["value"], one["distance"], one["clear"]) == (None, None, False)
    assert explain.tell(table, []) == []


@pytest.mark.parametrize(
    ("name", "value", "usual", "distance", "clear"),
    [
        ("new_flow_share", 0.3, 0.2, 1.0, True),
        ("new_flow_share", 0.9, 0.2, 0.99, False),
        # the usual level never moved: a tenth for a share, one whole unit for a count
        ("attempts_answered_share_1m", 0.0, 1.0, None, True),
        ("attempts_answered_share_1m", 0.9, 1.0, None, True),
        ("attempts_answered_share_1m", 0.95, 1.0, None, False),
        ("tcp_attempts_out", 1.0, 0.0, None, True),
        ("tcp_attempts_out", 0.9, 0.0, None, False),
        ("tcp_attempts_out", None, 0.0, None, False),
        ("tcp_attempts_out", 5.0, None, None, False),
    ],
)
def test_a_difference_is_clear_from_a_stated_size_on(name, value, usual, distance, clear):
    assert explain.differs(name, value, usual, distance) is clear


def models_unit(i, value):
    return math.expm1(value) if models.INPUTS[i][1] == "log1p" else value


def test_an_input_without_a_usual_level_gets_no_share():
    usual = {k: v for k, v in USUAL.items() if k != models.NAMES[0]}
    data = HEAD | {"usual": usual}
    table = forest()
    table.usual = {k: tuple(v) for k, v in data["usual"].items()}
    x = [5.0, *[1.0] * (N - 1)]
    assert explain.tell(table, [(x, explain.parts(table, x))]) == []


# ------------------------------------------------------------------ MASTER-14D: by behaviour
def test_every_input_belongs_to_exactly_one_behaviour():
    inside = [i for _, inputs in explain.BEHAVIOURS for i in inputs]
    assert sorted(inside) == sorted(models.NAMES)


def test_a_behaviour_gets_the_sum_of_its_inputs_and_only_clear_ones_may_be_told():
    table = forest()
    at = {name: i for i, name in enumerate(models.NAMES)}
    values = [1.0] * N
    values[at["remote_hosts"]] = 5.0
    shares = [0.0] * N
    shares[at["remote_hosts"]], shares[at["remote_ports_contacted"]] = 3.0, 1.0
    shares[at["udp_packet_share"]], shares[at["packets_per_second"]] = 1.0, -9.0
    told = explain.behaviours(table, [(values, shares)])
    assert [(b["id"], b["share"]) for b in told] == [("targets", 0.8), ("protocol", 0.2)]
    assert [(c["name"], c["clear"]) for c in told[0]["inputs"]] == [
        ("remote_hosts", True), ("remote_ports_contacted", False)]  # fmt: skip
    assert told[0]["clear"]
    assert not told[1]["clear"]
    assert explain.behaviours(table, []) == []
    assert explain.behaviours(table, [(values, [0.0] * N)]) == []
