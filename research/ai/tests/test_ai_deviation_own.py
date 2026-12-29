"""MASTER-07. The preparation tool and the one-command check, on invented traffic only."""

import gzip
import json
import time

import pytest

from research.ai import deviation_check as check
from research.ai import deviation_data as data
from research.ai import deviation_own as own
from research.ai import sensor

HOST = check.SYNTHETIC_HOST


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "store", lambda: tmp_path / "store")
    return tmp_path


def recording(home, seconds=1500):
    path = home / "my-private-name.pcap"
    data.pcap(path, check.ordinary(3, seconds))
    return path


def prepare(path, **over):
    return own.prepare(path, [HOST], **({"computer": True, "network": True} | over))


def test_only_anonymous_windows_are_kept(home):
    about = prepare(recording(home))
    kept = home / "store" / "own" / about["id"]
    assert sorted(p.name for p in kept.iterdir()) == ["source.json", "windows.jsonl.gz"]
    with gzip.open(kept / "windows.jsonl.gz", "rt", encoding="utf-8") as lines:
        rows = [json.loads(line) for line in lines]
    text = json.dumps(rows) + (kept / "source.json").read_text(encoding="utf-8")
    for word in ("10.9.0", "203.0.113", "my-private-name", "pcap", str(int(check.START))[:6]):
        assert word not in text
    assert rows[0]["start"] == 0
    assert set(rows[0]) == {"start", "values", "missing", "quality"}
    assert about["windows"] == len(rows) > 140


@pytest.mark.parametrize("missing", ["computer", "network"])
def test_without_the_own_statement_nothing_happens(home, missing):
    with pytest.raises(SystemExit, match="own statement"):
        prepare(recording(home), **{missing: False})
    assert not (home / "store").exists()


def test_a_reserved_recording_is_refused_before_it_is_opened(home):
    folder = home / sensor.LAB_MARKERS[0]
    folder.mkdir()
    with pytest.raises(PermissionError, match="preregistered"):
        prepare(folder / "not-even-there.pcap")
    assert not (home / "store").exists()


def test_a_stop_leaves_nothing_behind(home, monkeypatch):
    path = recording(home)

    def stopped(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr(own.data, "line", stopped)
    with pytest.raises(KeyboardInterrupt):
        prepare(path)
    assert list((home / "store" / "own").iterdir()) == []


def test_old_summaries_go_and_foreign_folders_stay(home, monkeypatch, capsys):
    path = recording(home)
    first, second = prepare(path), prepare(path)
    foreign = home / "store" / "own" / "notes"
    foreign.mkdir()
    (foreign / "source.json").write_text("{}", encoding="utf-8")
    own.main(["purge", first["id"]])
    assert json.loads(capsys.readouterr().out) == {"deleted": [first["id"]]}
    later = time.time() + (own.KEEP_DAYS + 1) * 86_400
    monkeypatch.setattr(own.time, "time", lambda: later)
    own.main(["list"])  # any command deletes what is too old
    assert json.loads(capsys.readouterr().out) == []
    assert foreign.is_dir()
    assert not (home / "store" / "own" / second["id"]).exists()


def test_too_little_data_trains_nothing(home):
    about = prepare(recording(home))
    out = own.train(about["id"])
    assert (out["status"], out["models"]) == ("INSUFFICIENT_DATA", [])
    with pytest.raises(SystemExit, match="unknown id"):
        own.train("../../elsewhere")


def test_enough_data_trains_two_tables_that_the_strict_reader_takes(home):
    about = prepare(recording(home, seconds=13_000))
    out = own.train(about["id"])
    assert (out["status"], out["shadow"]) == ("TRAINED_NOT_EVALUATED", "BLOCKED")
    for m in out["models"]:
        raw = (home / "store" / "own" / about["id"] / f"{m['id']}.json").read_bytes()
        assert own.dv.read(raw).threshold == m["threshold"]


def test_the_check_trains_loads_in_a_new_process_and_leaves_v1_alone():
    with check.scratch() as folder:  # the shadow process must be able to read it, see there
        result = check.check("synthetic", folder)
    assert not folder.exists()
    assert result["ok"] is True
    assert result["dataKind"] == "SYNTHETIC_PIPELINE_ONLY"
    assert result["productPinsAModel"] is False
    assert result["v1"]["identicalWithModelAndInventory"] is True
    assert result["v1"]["signals"] > 0  # equal because it was compared, not because it was empty
    for r in result["models"].values():
        assert r["loadedInNewProcess"]
        assert r["sameAsDirectComputation"]
        assert r["scored"] > 200
        assert r["highestWindow"]["score"] > r["typicalWindow"]["score"]
    text = check.told(result)
    assert "saldırı olasılığı değildir" in text  # noqa: RUF001 - Turkish
    assert HOST not in json.dumps(result)
