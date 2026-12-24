"""AI-02B pipeline on invented windows. This proves the tools, never a detection result."""

import json
import math
import random
import sys
from typing import Any

import numpy as np
import pytest

from research.ai import external, models, train2, treetable
from research.ai.features import SCHEMA_SHA256 as V1_SHA256
from research.ai.features2 import FEATURES, SCHEMA_SHA256, SELECTED

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows standalone runtime")
TARGETS = SELECTED.index("attempt_targets_10m")


def invented(recording: str, group: str, role: str, count: int, seed: int) -> list[dict[str, Any]]:
    rng, out = random.Random(seed), []  # noqa: S311
    for i in range(count):
        row = [rng.random() if rng.random() > 0.1 else math.nan for _ in SELECTED]
        row[TARGETS] = rng.uniform(100, 400) if role == "scan" else rng.uniform(0, 20)
        out.append({
            "recording": recording, "group": group, "role": role, "start": 1000 + 10 * i,
            "row": row, "v1_any": rng.random() < 0.2, "v1_scan_rule": False,
            "spread_rule": role == "scan" and rng.random() < 0.5, "rate": rng.random(),
        })  # fmt: skip
    return out


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    rows = [
        *invented("hide_and_seek", "hide_and_seek", "scan", 90, 1),
        *invented("hide_and_seek", "hide_and_seek", "other", 20, 2),
        *invented("muhstik", "muhstik", "scan", 80, 3),
        *invented("mirai", "mirai", "scan", 3, 4),
        *invented("quiet_1", "2018-02-21", "benign", 400, 5),
        *invented("bot_1", "2018-03-02", "benign", 400, 6),
        *invented("hue_bridge", "hue_bridge", "benign", 400, 7),
        *invented("echo_dot", "echo_dot", "benign", 400, 8),
    ]
    monkeypatch.setattr(train2, "load", lambda: rows)
    return rows


def test_split_keeps_recordings_whole_and_ten_minutes_between(world: list[dict[str, Any]]) -> None:
    copy = dict(world[-1], recording="quiet_1", group="2018-02-21", start=99_999)
    world.append(copy)  # the same vector on the other side must not be trained on
    parts = train2.split(world, "muhstik", "echo_dot")
    assert train2.problems(parts) == []
    assert {r["recording"] for r in parts["test"]} == {"muhstik", "mirai", "echo_dot"}
    assert {r["recording"] for r in parts["train"] if r["role"] == "scan"} == {"hide_and_seek"}
    assert len(parts["dropped"]) == 1
    assert copy not in parts["train"]
    for name in ("quiet_1", "bot_1", "hue_bridge"):
        kept = [r["start"] for r in parts["calibration"] if r["recording"] == name]
        used = [r["start"] for r in parts["train"] if r["recording"] == name]
        assert len(kept) == 80
        assert min(used) - max(kept) > 600
    broken = parts | {"train": [*parts["train"], parts["test"][0]]}
    assert "group_on_both_sides:muhstik" in train2.problems(broken)


def test_training_needs_an_approval_bound_to_the_new_schema() -> None:
    for wrong in (None, models.TrainingApproval(False, "x", SCHEMA_SHA256),
                  models.TrainingApproval(True, "", SCHEMA_SHA256),
                  models.TrainingApproval(True, "x", V1_SHA256)):  # fmt: skip
        with pytest.raises(models.TrainingNotApproved):
            train2.fit("lightgbm", [[0.0]], [0], 1, wrong)
    with pytest.raises(ValueError, match="not in the plan"):
        train2.fit("isolation_forest", [[0.0]], [0], 1, train2.APPROVAL)
    assert len(SELECTED) == 42
    assert train2.APPROVAL.schema_sha256 == SCHEMA_SHA256


def test_one_fold_counts_every_method_and_the_rules_read_it(world: list[dict[str, Any]]) -> None:
    fold = train2.one_fold("muhstik", "echo_dot")
    assert set(fold["methods"]) == {"random_forest", "lightgbm", "robust_behaviour", "packet_rate",
                                    "spread_rule", "v1_any", "v1_scan_rule"}  # fmt: skip
    for family in train2.PLAN["families"]:
        cell = fold["methods"][family]["muhstik:scan"]
        assert cell["windows"] == 80
        assert cell["flagged"] == 80
        assert cell["ruleOnly"] == 0
        assert fold["repeat"][family]["sameScores"]
    assert "hide_and_seek:other" not in fold["methods"]["lightgbm"]
    other = train2.one_fold("hide_and_seek", "echo_dot")
    good = train2.verdicts({"a": fold, "b": other})
    assert all(v["windowGainOverRule"]["muhstik"] > 0 for v in good.values())
    worse = json.loads(json.dumps(fold))
    worse["methods"]["lightgbm"]["muhstik:scan"].update(notByRule=0, ruleOnly=5)
    failed = train2.verdicts({"a": worse, "b": other})["lightgbm"]
    assert {"1", "3"} <= set(failed["failedRules"])
    assert failed["status"] == "REJECTED"


@pytest.mark.parametrize("family", ["random_forest", "lightgbm"])
def test_the_table_gives_the_library_scores_also_with_missing_values(family: str) -> None:
    from research.ai.sensor import capture_module

    capture_module()
    from importlib import import_module

    rows = [r["row"] for r in invented("a", "a", "benign", 300, 9)]
    rows += [r["row"] for r in invented("b", "b", "scan", 300, 10)]
    model = train2.fit(family, rows, [0] * 300 + [1] * 300, 5, train2.APPROVAL)
    table = treetable.export(family, model, features=SELECTED, schema_sha256=SCHEMA_SHA256,
                             threshold=0.5, version="test")  # fmt: skip
    text = json.dumps(table, allow_nan=False)
    walk = import_module("ai_shadow_models").TreeTable(
        json.loads(text), schema_sha256=SCHEMA_SHA256, features=FEATURES
    )
    probe = [*rows, [math.nan] * len(SELECTED), [0.0] * len(SELECTED)]
    library = model.predict_proba(np.array(probe))[:, 1]
    assert max(abs(walk.score(r) - p) for r, p in zip(probe, library, strict=True)) < 1e-12


def test_a_run_without_the_committed_plan_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    monkeypatch.setattr(train2, "FREEZE", external.ROOT / "docs/evidence/ai-02b/none.json")
    with pytest.raises(FileNotFoundError):
        train2.run()
