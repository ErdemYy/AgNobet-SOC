"""AI-02B. A fitted forest as plain numbers, for the shadow path's reader (``TreeTable``).

The research pickles of AI-01A can run code when loaded and can never leave this folder. A table
cannot, and the same walk reads scikit-learn and LightGBM trees. ``export`` proves nothing by
itself: the caller compares the scores of both forms on real windows.
"""

import math
import sys
from collections.abc import Sequence
from typing import Any

SCHEMA = "agnobet-tree-table-v1"
LARGEST = sys.float_info.max


def _forest(model: Any) -> list[dict[str, list[Any]]]:
    out: list[dict[str, list[Any]]] = []
    for estimator in model.estimators_:
        t = estimator.tree_
        leaf = t.children_left < 0
        out.append({
            "f": [-1 if end else int(f) for f, end in zip(t.feature, leaf, strict=True)],
            # An infinite edge splits missing from present; the largest number does the same.
            "t": [0.0 if end else max(-LARGEST, min(LARGEST, float(v)))
                  for v, end in zip(t.threshold, leaf, strict=True)],
            "l": [0 if end else int(v) for v, end in zip(t.children_left, leaf, strict=True)],
            "r": [0 if end else int(v) for v, end in zip(t.children_right, leaf, strict=True)],
            "m": [int(v) for v in t.missing_go_to_left],
            "v": [float(v[0][1]) for v in t.value],  # share of the positive class in the leaf
        })  # fmt: skip
    return out


def _boosted(model: Any) -> list[dict[str, list[Any]]]:
    out = []
    for info in model.booster_.dump_model()["tree_info"]:
        tree: dict[str, list[Any]] = {k: [] for k in ("f", "t", "l", "r", "m", "v")}

        def add(node: dict[str, Any], tree: dict[str, list[Any]] = tree) -> int:
            at = len(tree["f"])
            if "split_feature" not in node:
                for k, v in zip("ftlrmv", (-1, 0.0, 0, 0, 0, float(node["leaf_value"])),
                                strict=True):  # fmt: skip
                    tree[k].append(v)
                return at
            if node["decision_type"] != "<=" or node["missing_type"] not in ("NaN", "None"):
                raise ValueError("unsupported split")
            edge = float(node["threshold"])
            # Without a missing branch LightGBM reads a missing value as zero.
            left = node["default_left"] if node["missing_type"] == "NaN" else edge >= 0
            for k, v in zip("ftlrmv", (int(node["split_feature"]), edge, 0, 0, int(left), 0.0),
                            strict=True):  # fmt: skip
                tree[k].append(v)
            tree["l"][at] = add(node["left_child"])
            tree["r"][at] = add(node["right_child"])
            return at

        add(info["tree_structure"])
        out.append(tree)
    return out


def export(
    family: str, model: Any, *, features: Sequence[str], schema_sha256: str, threshold: float,
    version: str,
) -> dict[str, Any]:  # fmt: skip
    if not math.isfinite(threshold):
        raise ValueError("no threshold")
    forest = family == "random_forest"
    return {
        "schema": SCHEMA, "id": f"agnobet-research-{family.replace('_', '-')}", "version": version,
        "task": "horizontal_scan", "featureSchemaSha256": schema_sha256,
        "features": list(features), "link": "mean" if forest else "sigmoid",
        "scoreType": "uncalibrated_probability", "float32": forest, "base": 0.0,
        "threshold": threshold, "trees": _forest(model) if forest else _boosted(model),
    }  # fmt: skip
