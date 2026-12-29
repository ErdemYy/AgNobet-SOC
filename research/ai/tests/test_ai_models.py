"""AI-01 model interface and split checks. No model is trained: fits are refused or replaced."""

import math
import sys
from collections.abc import Sequence
from dataclasses import replace
from typing import Any

import pytest

from research.ai import features as f
from research.ai import leakage, models
from research.ai.leakage import Sample

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows standalone runtime")
OK = {"status": "ok", "flags": []}


def vector(level: float, n: int, **changes: Any) -> f.WindowVector:
    values: list[float | None] = [0.5] * len(f.FEATURES)
    values[0], values[1] = level, float(n)
    missing = {"z_packets": "baseline_warmup"}
    values[f.FEATURES.index("z_packets")] = None
    return replace(f.WindowVector(0, n * 10, tuple(values), missing, OK), **changes)


def parts() -> dict[str, Sequence[Sample]]:
    out: dict[str, Sequence[Sample]] = {}
    n = 0
    for part in ("train", "validation", "test"):
        rows = []
        for i in range(80):
            n += 1
            bad = i % 2 == 1
            level = 100.0 + i if bad else float(i % 7)
            rows.append(Sample(vector(level, n), bad, "synthetic", f"{part}-{i // 40}"))
        out[part] = rows
    return out


class Level:
    """Stub with a fixed rule: the first feature is the score; one row in the test abstains."""

    name, supervised = "stub", False
    abstain_at: float | None = None

    def fit(self, rows: Any, labels: Any) -> None:
        raise AssertionError("nothing may be fitted")

    def score(self, rows: list[list[float]]) -> list[float | None]:
        return [None if r[0] == self.abstain_at else r[0] for r in rows]

    def explain(self, row: list[float]) -> list[tuple[str, float]]:
        return [(f.FEATURES[0], row[0])]


def test_training_is_refused_without_an_approval() -> None:
    wrong = models.TrainingApproval(True, "x", schema_sha256="0" * 64)
    for approval in (None, models.TrainingApproval(False, "x"), wrong):
        for model in models.candidates():
            with pytest.raises(models.TrainingNotApproved):
                models.fit(model, parts()["train"], approval)


def test_the_four_families_share_one_interface_and_accept_missing_values() -> None:
    found = models.candidates()
    assert [m.name for m in found] == [
        "robust_behaviour", "isolation_forest", "random_forest", "lightgbm",
    ]  # fmt: skip
    for model in found:
        with pytest.raises(RuntimeError, match="model_not_fitted"):
            model.score([[0.0] * len(f.FEATURES)])
        if isinstance(model, models.Estimator):  # constructed, not fitted
            assert model.build().__sklearn_tags__().input_tags.allow_nan is True


def test_the_statistical_model_explains_its_score_and_abstains() -> None:
    model = models.RobustBehaviour(centre={n: (1.0, 0.5) for n in f.FEATURES[:12]})
    row = [1.0] * len(f.FEATURES)
    row[2] = 4.0
    assert model.explain(row)[0] == (f.FEATURES[2], 6.0)
    assert model.score([row]) == [2.0]
    assert model.score([[math.nan] * len(f.FEATURES)]) == [None]


def test_comparison_counts_an_abstention_on_an_attack_as_a_miss() -> None:
    stub = Level()
    stub.abstain_at = 101.0
    out = models.compare([stub], parts(), max_false_alarm_share=0.0)
    assert (out["status"], out["problems"]) == ("COMPARED", [])
    result = out["models"]["stub"]
    assert result["counts"] == {"tp": 39, "fp": 0, "fn": 0, "tn": 40}
    assert result["abstained"] == {"positive": 1, "negative": 0}
    assert result["recall"] == pytest.approx(39 / 40)


def test_leaking_or_thin_data_gives_no_numbers() -> None:
    shared = parts()
    shared["test"] = [*shared["test"], shared["train"][0]]
    out = models.compare([Level()], shared, max_false_alarm_share=0.01)
    assert (out["status"], out["models"]) == ("NOT_COMPARABLE", None)
    assert "group_in_several_parts:train-0" in out["problems"]
    assert "identical_vectors_across_parts:1" in out["problems"]
    thin = parts()
    thin["test"] = [replace(s, group="one") for s in thin["test"][:40]]
    problems = models.readiness_problems(thin)
    assert "too_few_units:test:positive" in problems
    assert "too_few_independent_test_groups" in problems
    odd = parts()
    first = odd["train"][0]
    flagged = replace(first.vector, quality={"status": "degraded", "flags": ["partial_window"]})
    odd["train"] = [
        replace(first, positive=None, vector=flagged),
        replace(first, vector=replace(first.vector, schema_sha256="0" * 64)),
        *odd["train"][1:],
    ]
    problems = models.readiness_problems(odd)
    assert {"unlabelled_sample:train", "partial_window:train", "invalid_vector:train"} <= set(
        problems
    )


def test_a_feature_that_names_the_data_set_is_flagged() -> None:
    a = [vector(float(i), i) for i in range(50)]
    b = [vector(1000.0 + i, i) for i in range(50)]
    out = leakage.separability(a, b)
    assert out[f.FEATURES[0]] == {"auc": 0.0, "missingShareDifference": 0.0, "review": True}
    assert out[f.FEATURES[1]]["auc"] == 0.5
    assert not out[f.FEATURES[1]]["review"]
    assert leakage.rank_auc([1.0], []) is None
