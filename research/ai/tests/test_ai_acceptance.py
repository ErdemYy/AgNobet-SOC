"""AI-02C rules on invented windows; no recording, reserved or not, is read."""

import io
import struct
from dataclasses import replace
from pathlib import Path

import pytest

from research.ai import acceptance, iot23, sensor
from research.ai.acceptance import Permission, Scored, judge, may_open

FULL = Permission("x", True, "docs#y", "CC BY", "2 GB, 1 h", "a" * 64, True)


def windows(source: str = "independent", groups: int = 2, count: int = 40) -> list[Scored]:
    out = []
    for g in range(groups):
        for i in range(count):
            truth = "positive" if i % 2 else "negative"
            out.append(Scored(f"r{g}", f"g{g}", 1000 + 10 * i, truth, source,
                              truth == "positive", i % 4 == 0, 0.9 if i % 2 else 0.1))  # fmt: skip
    return out


def test_every_missing_part_of_a_permission_keeps_the_recording_closed() -> None:
    assert may_open("x", None, False) == ["no_permission"]
    assert may_open("x", FULL, False) == []
    for change, why in (
        ({"recording": "y"}, "other_recording"),
        ({"approved_by_user": False}, "not_approved_by_user"),
        ({"reference": ""}, "not_approved_by_user"),
        ({"usage_right": ""}, "usage_right_not_recorded"),
        ({"budget": ""}, "budget_not_recorded"),
        ({"candidate_sha256": ""}, "candidate_not_frozen"),
        ({"candidate_committed": False}, "candidate_not_frozen"),
    ):
        assert may_open("x", replace(FULL, **change), False) == [why]
    assert may_open("x", FULL, True) == ["already_evaluated_once"]


def test_reserved_recordings_are_neither_planned_nor_on_disk() -> None:
    folders = {s.folder for s in iot23.SCENARIOS}
    assert not folders & set(iot23.RESERVED)
    assert len(iot23.RESERVED) == 3
    raw = iot23.store() / "raw"
    if raw.exists():
        assert {p.name for p in raw.iterdir()} == {s.key for s in iot23.SCENARIOS}


@pytest.mark.parametrize("source", ["publisher", "schedule"])
def test_rates_stay_null_without_independent_labels(source: str) -> None:
    out = judge(windows(source))
    assert out["gate"] == "NOT_MET"
    assert out["blockers"] == ["label_source_not_independent"]
    assert set(out["metrics"].values()) == {None}
    assert set(out["withheldBecause"]) == set(out["metrics"])
    assert out["recordings"]["r0"]["evaluable"] == 40


def test_counts_keep_windows_events_and_abstentions_apart() -> None:
    rows = windows(groups=1)
    rows[0] = replace(rows[0], candidate=None)
    rows[1] = replace(rows[1], truth="uncertain")
    cell = judge(rows)["recordings"]["r0"]
    assert (cell["abstained"], cell["uncertainLabel"], cell["evaluable"]) == (1, 1, 39)
    assert (cell["candidateOnly"], cell["v1Only"], cell["both"]) == (20, 10, 0)
    assert cell["events"] == {"candidate": 1, "v1": 1}  # closer than a minute: one event
    assert "insufficient_independent_captures" in judge(rows)["blockers"]


def test_rates_behind_the_gate_count_an_abstention_as_a_miss() -> None:
    rows = windows()
    perfect = judge(rows)
    assert perfect["gate"] == "MET"
    assert set(perfect["metrics"].values()) == {1.0}
    rows[1] = replace(rows[1], candidate=None, score=None)
    out = judge(rows)
    assert out["metrics"]["recall"] == 39 / 40
    assert out["metrics"]["rocAuc"] is None
    assert out["withheldBecause"]["rocAuc"] == ["no_complete_score"]
    assert out["denominators"] == {"positives": 40, "flagged": 39, "windows": 80}
    assert out["byGroup"]["g0"] == {"positives": 20, "found": 19}
    silent = judge([replace(r, candidate=False) for r in windows()])
    assert silent["metrics"]["precision"] is None
    assert silent["metrics"]["recall"] == 0


def test_average_precision_by_hand() -> None:
    assert acceptance.average_precision([0.9, 0.4], [0.6]) == pytest.approx((1 + 2 / 3) / 2)
    assert acceptance.average_precision([0.5], [0.5]) == 0.5


def _capture(frames: int, cut: int = 0) -> bytes:
    body = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
    for i in range(frames):
        body += struct.pack("<IIII", 100 + i, 0, 60, 60) + bytes(60)
    return body[: len(body) - cut]


def test_the_reader_takes_an_invented_recording_and_reports_a_cut_end(tmp_path: Path) -> None:
    whole = list(sensor.records(io.BytesIO(_capture(5)), snaplen=128))
    assert [r[0] for r in whole] == [100, 101, 102, 103, 104]
    seen: list[object] = []
    with pytest.raises((EOFError, ValueError, RuntimeError)):
        seen.extend(sensor.records(io.BytesIO(_capture(5, cut=10)), snaplen=128))
    assert len(seen) == 4
    assert iot23.looks_right("recording", _capture(1))
    assert not iot23.looks_right("recording", b"<html>")
    assert not iot23.looks_right("labels", b"PK\x03\x04")
