"""The scan contract and the two-limit experiment, on invented rows only."""

import json
import math
from pathlib import Path
from typing import Any

import pytest

from research.ai.features2 import SELECTED
from research.coverage import contract as c
from research.coverage import scan_rule as s

LIMITS = (20.0, 0.5)


def scan(targets: int, ports: int, *, syn: int = 3, answered: bool = False,
         **change: Any) -> c.Assessment:  # fmt: skip
    attempts = [{"target": f"host-{t:06x}", "port": 1000 + p, "syn": syn, "answered": answered}
                for t in range(targets) for p in range(ports)]  # fmt: skip
    record = {"start": "2026-12-01T08:00:00Z", "seconds": 10, "source": "host-ffffff",
              "attempts": attempts, "sawReplies": True}  # fmt: skip
    return s.assess_scan(record | change)


def test_scan_both_measures_together_flag_a_wide_and_repeated_probe() -> None:
    assert s.evaluate(200, 0.9, LIMITS) is True
    assert scan(1, 40).reasons == ("vertical",)
    wide = scan(40, 1)
    assert (wide.verdict, wide.reasons) == ("indicator", ("horizontal",))
    assert wide.values["synRepeatShare"] == round(2 / 3, 4)


def test_scan_ordinary_repeats_and_many_ordinary_targets_stay_quiet() -> None:
    assert s.evaluate(200, 0.1, LIMITS) is False  # many targets that answer at once
    assert s.evaluate(3, 0.9, LIMITS) is False  # one dead server, tried again and again
    assert s.evaluate(20, 0.9, LIMITS) is False  # the limit itself is not above the limit
    assert s.evaluate(200, 0.5, LIMITS) is False
    assert scan(5, 3).verdict == "nothing_seen"
    assert scan(40, 1, answered=True).reasons == ("most_targets_answered",)


def test_scan_a_source_without_attempts_is_not_evaluable() -> None:
    assert scan(0, 0).missing == ("tcp_connection_attempts",)
    assert scan(0, 0).values["synRepeatShare"] is None
    assert scan(40, 1, sawReplies=False).missing == ("reply_direction",)
    assert scan(40, 1, seconds=4).missing == ("complete_window",)
    assert s.evaluate(None, 0.9, LIMITS) is None
    assert s.evaluate(math.nan, 0.9, LIMITS) is None
    assert s.evaluate(200, math.nan, LIMITS) is None
    assert s.evaluate(3, None, LIMITS) is False  # already decided by the first value
    with pytest.raises(c.InputError, match="inconsistent_counts"):
        scan(2, 1, syn=0)


def row(role: str, targets: float, repeats: float) -> dict[str, Any]:
    values = [0.0] * len(SELECTED)
    values[s.TARGETS], values[s.REPEATS] = targets, repeats
    return {"role": role, "row": values}


def test_limits_are_chosen_without_one_flagged_normal_window() -> None:
    rows = [row("benign", 100, 0.15), row("benign", 8, 1.0), row("scan", 90, 0.9),
            row("scan", 30, 0.45)]  # fmt: skip
    limits, note = s.choose(rows, s.grids()["both"])
    assert limits == (20.0, 0.4)  # both scans; of equal pairs the larger limits
    assert note["developmentScanFound"] == 2
    assert not any(s.flags(rows[:2], limits))
    assert s.choose(rows, s.grids()["count_only"])[0] == (600.0, -math.inf)
    assert s.choose(rows, s.grids()["repeat_only"])[0] == s.SILENT
    assert not any(s.flags(rows, s.SILENT))


def fold(episodes: int, gain: int, usable: int = 3) -> dict[str, Any]:
    cell = {"windows": 10, "flagged": episodes, "episodes": episodes, "abstained": 0}
    names = ("both", "count_only", "repeat_only", "spread_rule", "v1_scan_rule")
    cells = {"hue_bridge:benign": cell, "hide_and_seek:scan": cell, "muhstik:scan": cell}
    return {"methods": dict.fromkeys(names, cells), "selection": {"both": {"usablePairs": usable}},
            "gain": dict.fromkeys(("spread_rule", "count_only", "repeat_only"), gain)}  # fmt: skip


@pytest.mark.parametrize(
    ("made", "failed"),
    [
        ((0, 5), []),
        ((1, 5), ["1"]),
        ((0, 0), ["2", "3"]),
        ((0, 5, 0), ["4"]),
    ],
)
def test_one_normal_episode_is_enough_to_reject(made: tuple[int, ...], failed: list[str]) -> None:
    found = s.verdict({"hide_and_seek|x": fold(*made), "muhstik|x": fold(0, 5)})
    assert found["failedRules"] == failed
    assert found["status"] == ("REJECTED" if failed else "DEVELOPMENT_CANDIDATE")


@pytest.mark.skipif(not s.RESULTS.exists(), reason="the registered run has not happened yet")
def test_the_recorded_result_follows_from_its_counts() -> None:
    result = json.loads(s.RESULTS.read_text(encoding="utf-8"))
    assert s.verdict(result["folds"]) == result["verdict"]
    assert set(result["metrics"].values()) == {None}
    assert result["activation"] == "BLOCKED"
    assert json.loads(s.FREEZE.read_text(encoding="utf-8"))["plan"] == json.loads(
        json.dumps(s.PLAN)
    )


def test_the_decision_document_quotes_the_recorded_numbers() -> None:
    text = Path("docs/v2/MODEL_DECISION_FINAL.md").read_text(encoding="utf-8")
    result = json.loads(s.RESULTS.read_text(encoding="utf-8"))["verdict"]
    rows = {"both": "**İki eşik birlikte**", "count_only": "Yalnız hedef sayısı",
            "repeat_only": "Yalnız tekrar", "spread_rule": "Yalın yayılma kuralı (dondurulmuş)",
            "v1_scan_rule": "Üründeki hızlı tarama kuralı"}  # fmt: skip
    for name, title in rows.items():
        m = result["methods"][name]
        numbers = [m["normalEpisodes"], *m["scanFound"].values()]
        cells = [f"{n:,}".replace(",", ".") for n in numbers]
        line = next(x for x in text.splitlines() if x.startswith(f"| {title} |"))
        assert [c.strip().strip("*") for c in line.split("|")[2:5]] == cells
    old = json.loads(Path("docs/evidence/ai-02b/results.json").read_text(encoding="utf-8"))
    assert [v["benignEpisodes"] for v in old["verdicts"].values()] == [933, 114]
