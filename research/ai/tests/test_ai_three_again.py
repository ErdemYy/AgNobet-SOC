"""MASTER-13. Reproduction of the kept experiment: the comparison itself, and what is missing."""

import json

import pytest

from research.ai import three, three_again, three_data


def test_clocks_and_the_corrected_count_are_left_out_and_nothing_else():
    clean = {"flagged": 3, "beside": {"both": 1}}
    row = {"seed": 1, "fitSeconds": 2.0, "clean": clean, "devices": {"B": {"clean": clean}}}
    left = {"seed": 1, "clean": {"flagged": 3}, "devices": {"B": {"clean": {"flagged": 3}}}}
    assert three_again.bare(row) == left
    assert clean["beside"]  # the given row is not changed


def test_a_difference_is_said_and_no_evidence_is_written(monkeypatch, capsys):
    before = three.RESULT.read_bytes()
    row = json.loads(before)["own"][0]["runs"][0]
    seen = []

    def changed(job):
        seen.append((job, len(three.models.SEEDS)))
        return {"runs": [row | {"scored": row["scored"] + 1}]}

    monkeypatch.setattr(three, "own", changed)
    monkeypatch.setattr(three_data, "store", lambda: three.EVIDENCE)  # a folder that is there
    with pytest.raises(SystemExit) as stopped:
        three_again.main(["autoencoder", "A"])
    assert stopped.value.code == 1
    told = json.loads(capsys.readouterr().out)
    assert (told["verdict"], told["different"]) == ("DIFFERENT", ["scored"])
    assert seen == [(("A", "autoencoder"), 1)]
    assert len(three.models.SEEDS) == 3  # as before
    assert three.RESULT.read_bytes() == before


@pytest.mark.parametrize(
    "arguments", [[], ["median"], ["lightgbm", "H"], ["autoencoder", "AB"], ["autoencoder", ""]]
)
def test_only_the_named_candidates_and_groups(arguments):
    with pytest.raises(SystemExit, match="Fits one candidate again"):
        three_again.main(arguments)


def test_what_is_missing_is_named(monkeypatch, tmp_path):
    monkeypatch.setattr(three_data, "store", lambda: tmp_path / "none")
    with pytest.raises(SystemExit, match="CICIDS2017") as stopped:
        three_again.main(["isolation_forest"])
    assert "deviation_mix windows" in str(stopped.value)
    monkeypatch.setattr(three_again, "find_spec", lambda name: None)
    with pytest.raises(SystemExit, match="lightgbm"):
        three_again.main(["lightgbm"])
