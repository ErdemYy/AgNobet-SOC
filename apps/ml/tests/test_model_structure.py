"""A model text that points outside its own trees never reaches LightGBM (CVE-2026-92786)."""

import re

import lightgbm as lgb
import numpy as np
import pytest

from agnobet_ml.registry import IntegrityError, check_structure


@pytest.fixture(scope="module")
def model() -> str:
    rng = np.random.default_rng(7)
    x = rng.normal(size=(600, 4))
    x[:, 3] = rng.integers(0, 6, 600)
    y = (x[:, 0] + (x[:, 3] % 2) > 0.5).astype(int)
    data = lgb.Dataset(x, y, categorical_feature=[3])
    params = {"objective": "binary", "num_leaves": 7, "verbose": -1, "num_threads": 1}
    return str(lgb.train(params, data, 4).model_to_string())


def first(model: str, name: str, change: object) -> str:
    """Change the first entry of one array of the first tree."""
    return re.sub(rf"(?m)^{name}=\S+", f"{name}={change}", model, count=1)


def test_a_trained_model_passes_also_with_windows_line_ends(model: str) -> None:
    assert re.search(r"(?m)^num_cat=[1-9]", model), "the example must contain a category split"
    check_structure(model)
    check_structure(model.replace("\n", "\r\n"))


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("left_child", 5000), ("left_child", -5000), ("right_child", 0), ("split_feature", 99),
        ("split_feature", -1), ("num_leaves", 3), ("num_leaves", 0), ("num_leaves", "x"),
        ("cat_boundaries", 4), ("num_cat", 0), ("max_feature_idx", 0),
    ],
)  # fmt: skip
def test_a_reference_outside_the_tree_is_refused(model: str, name: str, value: object) -> None:
    changed = first(model, name, value)
    assert changed != model
    with pytest.raises(IntegrityError, match="model_structure_invalid"):
        check_structure(changed)


def test_nodes_that_only_reach_each_other_are_refused() -> None:
    """Every node has one parent, but nodes 1 and 2 form a circle beside the root."""
    tree = "\n".join((
        "tree", "max_feature_idx=1", "", "Tree=0", "num_leaves=4", "num_cat=0",
        "split_feature=0 0 0", "decision_type=2 2 2", "threshold=1 1 1",
        "left_child=-1 2 1", "right_child=-2 -3 -4", "leaf_value=0 0 0 0",
    ))  # fmt: skip
    with pytest.raises(IntegrityError):
        check_structure(tree)
    good = tree.replace("left_child=-1 2 1", "left_child=1 2 -1")
    check_structure(good)
