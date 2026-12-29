"""MASTER-06. The diagnosis of AI-02B, on invented rows and on the recorded results."""

import json

import pytest

from research.ai import rootcause, train2
from research.ai.features2 import SELECTED


def _row(recording: str, role: str, start: int, value: float = 0.0) -> dict:
    return {"recording": recording, "group": recording, "role": role, "start": start,
            "row": [value] * len(SELECTED), "spread_rule": False, "v1_any": False}  # fmt: skip


def test_recorded_verdicts_follow_from_the_recorded_counts():
    recorded = json.loads(train2.RESULTS.read_text(encoding="utf-8"))
    found = rootcause.verdict_check(recorded)
    assert all(v["sameAsRecorded"] and v["status"] == "REJECTED" for v in found.values())
    assert {f: v["failedRules"] for f, v in found.items()} == {
        "random_forest": ["2"], "lightgbm": ["2"]}  # fmt: skip
    assert found["random_forest"]["rules"]["2"]["observed"] == 933
    assert found["lightgbm"]["rules"]["2"]["observed"] == 114
    share = rootcause.contributions(recorded, "random_forest")
    assert share["largest"] == "hue_bridge"
    assert share["episodesWithoutLargest"] == 151


def test_structure_shows_that_no_recording_holds_both_classes():
    rows = [_row("a", "scan", 0, 1.0), _row("a", "scan", 10, 1.0), _row("b", "benign", 0, 1.0)]
    found = rootcause.structure(rows)
    assert found["recordingsWithBothClasses"] == []
    assert found["scanRecordings"] == ["a"]
    assert found["vectorsInSeveralRecordings"] == 1
    assert found["recordings"]["a"]["scanEpisodes"] == 1
    rows.append(_row("b", "scan", 500))
    assert rootcause.structure(rows)["recordingsWithBothClasses"] == ["b"]


def test_one_memory_is_longer_than_the_purge():
    assert rootcause.horizons()["longerThanPurge"] == ["contact_interval_cv_min"]


def test_own_calibration_never_flags_the_windows_that_set_the_limit():
    test = [_row("home", "benign", 10 * i) for i in range(200)]
    test.append(_row("scan", "scan", 0))
    scores = [0.9] * 40 + [0.1] * 159 + [0.95] + [0.5]
    flags = rootcause.own_calibration(test, scores)
    assert not any(flags[:40])
    assert flags[199]
    assert not flags[200]


def test_an_existing_output_is_kept(tmp_path, monkeypatch):
    kept = tmp_path / "out.json"
    kept.write_text("mine", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["rootcause", str(kept)])
    with pytest.raises(SystemExit, match="must be new"):
        rootcause.main()
    assert kept.read_text(encoding="utf-8") == "mine"
