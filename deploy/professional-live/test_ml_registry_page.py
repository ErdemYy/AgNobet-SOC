"""The /ml page registry: the verified LightGBM research models in the shape the web page parses."""
import os
from pathlib import Path

import pytest
from model_lab import PINS, ml_evaluations, ml_model_detail, ml_models

DEFAULT_ROOT = Path(__file__).resolve().parents[2] / "data/ml/models"
MODELS = Path(os.environ.get("AGNOBET_TEST_MODEL_ROOT", DEFAULT_ROOT))
pytestmark = pytest.mark.skipif(
    "AGNOBET_TEST_MODEL_ROOT" not in os.environ and not MODELS.is_dir(),
    reason="model artifacts not in this checkout",
)


def test_every_verified_model_is_listed_as_experimental_research_with_its_test_accuracy() -> None:
    items = ml_models(MODELS)["items"]
    assert [m["id"] for m in items] == list(PINS)
    for m in items:
        assert m["status"] == "experimental"
        assert not m["dataset_gates_passed"]
        assert m["research_only"] is True
        assert m["activated_at"] is None
        assert m["feature_schema"] == "agnobet-flow-v1" and len(m["artifact_sha256"]) == 64
        s = m["summary"]
        assert 0.9 < s["roc_auc"] <= 1 and 0 < s["pr_auc"] <= 1 and 0 <= s["fpr"] < 0.05
        assert s["test_rows"] > 100_000 and 0 < s["operating_threshold"] < 1


def test_detail_carries_blockers_limitations_and_files_and_rejects_unknown_ids():
    model_id = next(iter(PINS))
    d = ml_model_detail(model_id, MODELS)
    assert d["status"] == "experimental"
    assert d["dataset_gates_passed"] is False
    assert d["gates"]["checks"]["feature_parity"]["pass"] is False
    assert d["activation_blockers"] == ["research_only", "live_feature_schema_mismatch"]
    assert d["artifact_verified"] is True and d["events"] == [] and len(d["dataset_sha256"]) == 64
    assert d["limitations"]["tr"] and d["limitations"]["en"]
    assert all(isinstance(v, float) for v in d["thresholds"].values())
    assert ml_model_detail("not-a-model", MODELS) is None


def test_evaluations_cover_four_splits_with_confusion_matrices():
    model_id = next(iter(PINS))
    items = ml_evaluations(model_id, MODELS)["items"]
    assert [e["split"] for e in items] == ["valid", "calib", "test", "test_novel"]
    test = items[2]
    c = test["metrics"]["at"]["operating"]["confusion"]
    assert c["tp"] + c["fp"] + c["fn"] + c["tn"] == test["rows"]
    assert test["metrics"]["baselines"] and test["metrics"]["recall_by_category"]
    assert len(ml_evaluations(None, MODELS)["items"]) == 4 * len(PINS)


def test_a_model_whose_files_do_not_verify_is_not_listed(tmp_path):
    assert ml_models(tmp_path)["items"] == []
    assert ml_evaluations(None, tmp_path)["items"] == []
