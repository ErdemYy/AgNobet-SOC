"""DETECT-03A: the repaired engine against the one before it, on constructed lab inputs."""

import json

import pytest

from research.detection import capacity_compare as compare


def test_constructed_lab_inputs_give_the_same_signals() -> None:
    result = compare.fixtures()
    assert result["inputs"] >= 20
    assert result["signals"] > 0
    assert result["withCapacityLoss"] == 0
    assert result["different"] == []


def test_a_changed_decision_is_seen_and_only_two_named_fields_are_ignored(monkeypatch) -> None:
    # MASTER-04: RC3 let this comparison ignore one more field. It must still see everything else.
    assert compare.LATER == ("abstention", "replyObservation")
    kept, real = set[str](), compare.engine

    def engine(which: str) -> object:
        module = real(which)
        if which == "old":
            return module

        class Changed(module.LiveIdsPipeline):
            def finish(self) -> None:
                super().finish()
                for signal in self.signals:
                    kept.update(signal)
                    signal["severity"] = "info"

        return type("Module", (), {"LiveIdsPipeline": Changed})

    monkeypatch.setattr(compare, "engine", engine)
    assert compare.fixtures()["different"]
    assert {"severity", "confidence", "metrics", "conditions", "dedupKey"} <= kept


def test_published_comparison_is_consistent_and_carries_no_address() -> None:
    path = compare.ROOT / "docs/evidence/detect-03a/comparison.json"
    text = path.read_text(encoding="utf-8")
    for mark in ("192.168.", "203.0.", "IPv4 ", "Users", ".pcap"):
        assert mark not in text
    for name, row in json.loads(text)["inputs"].items():
        for which in ("old", "new"):
            assert sum(row[which]["decisions"].values()) == row[which]["signals"], name
        assert row["difference"]["onlyOld"] == row["difference"]["onlyNew"] == {}
        if name in compare.RECORDINGS and row["old"]["capacityEvents"] == 0:
            assert row["difference"]["identical"], name


@pytest.mark.parametrize("name", compare.MADE_UP)
def test_made_up_inputs_are_reproducible(name: str) -> None:
    first = [r for r, _ in zip(compare.made_up(name), range(50), strict=False)]
    again = [r for r, _ in zip(compare.made_up(name), range(50), strict=False)]
    assert first == again
    assert first[0][0] < first[-1][0]
