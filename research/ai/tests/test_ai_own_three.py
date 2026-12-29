"""MASTER-13. The personal comparison and the frozen candidate, on invented numbers only."""

import json
import random
import time

import pytest

from research.ai import deviation_check, own_three, own_training, three, three_data, three_models
from research.ai import deviation_data as data
from research.ai.features2 import FEATURES

HALF = own_training.HALF_HOUR


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(own_training, "recordings", lambda: tmp_path / "raw")
    monkeypatch.setattr(own_training, "store", lambda: tmp_path / "kept")
    monkeypatch.setattr(three_data, "store", lambda: tmp_path / "office")
    monkeypatch.setattr(three_models, "OWN", {
        k: three_models.OWN[k] for k in ("robust", "linear_reconstruction")})  # fmt: skip
    (tmp_path / "kept").mkdir()
    return tmp_path


def windows(count, seed, shift=0.0):
    rng = random.Random(seed)  # noqa: S311 - made-up numbers
    return [{"start": 10 * i, "values": [rng.random() + shift for _ in FEATURES], "missing": {},
             "quality": {"flags": []}} for i in range(count)]  # fmt: skip


def summary(home, name, day, hours, *, seed=1, odd=(), days_left=10, alerts=()):
    rows = windows(int(hours * 360), seed)
    for i in odd:
        rows[i] = windows(1, seed + 100, 9.0)[0] | {"start": 10 * i}
    folder = home / "kept" / name
    folder.mkdir()
    case = {"malware": "mirai", "later": 0, "start": 900}
    kept = {
        "windows": rows,
        "mixtures": [case | {"windows": rows[:90] + [
            r | {"start": 900 + 10 * i} for i, r in enumerate(windows(180, seed + 7, 9.0))]}],
        "rules": {"signals": list(alerts), "errors": 0, "sameWindows": True, "cases": [
            {"malware": None, "later": 0, "start": 900, "alerts": 0, "detectors": {}},
            case | {"alerts": 0, "detectors": {}}]},
    }  # fmt: skip
    for kind, content in kept.items():
        three_data._write(folder / f"{kind}.json.gz", content)
    about = {"schema": own_training.SCHEMA, "id": name, "day": day, "seconds": len(rows) * 10,
             "usable": len(rows), "createdAt": time.time(),
             "deleteAfter": time.time() + days_left * 86_400}  # fmt: skip
    (folder / "source.json").write_text(json.dumps(about), encoding="utf-8")


def test_every_method_is_measured_on_the_second_day_and_the_old_result_stays(home):
    old = home / "kept" / "result.json"
    old.write_text("{}", encoding="utf-8")
    alert = {"detector": "beacon_periodicity", "from": 100, "to": 110, "decision": "alerted"}
    summary(home, "a", 100, 4)
    summary(home, "b", 101, 2, seed=2, odd=range(400, 410), alerts=[alert])
    out = own_three.compare()
    assert [r["method"] for r in out["own"]] == ["robust", "linear_reconstruction"]
    assert out["independent"] is False
    for row in out["own"]:
        side = row["beside"]
        assert side["cases"] == {"both": 0, "onlyRules": 0, "onlyModel": 1, "neither": 0}
        assert side["ruleAlerts"] == 1
        assert side["fullHalfHoursNoticed"] == [1, 4]
        assert side["periods"]["onlyRules"] == 1
    assert old.read_text(encoding="utf-8") == "{}"


def test_the_candidate_is_frozen_and_waits_for_valid_time(home):
    summary(home, "a", 100, 4)
    summary(home, "b", 101, 2, seed=2)
    about = own_three.candidate()
    with pytest.raises(SystemExit, match="not trained again"):
        own_three.candidate()
    summary(home, "c", 102, 3, seed=3)
    short = own_three.evaluate()
    assert short == {"id": own_three.ID, "fullHalfHours": 6, "needed": 10,
                     "status": "MORE_VALID_TIME_NEEDED"}  # fmt: skip
    summary(home, "d", 103, 5.5, seed=4, odd=range(400, 410))
    first = own_three.evaluate()
    assert first["status"] == "TESTED_ONCE"
    assert first["measured"]["cleanHalfHoursNoticed"] == [1, 11]
    assert first["decision"]["quiet"] is True  # one of eleven is under ten percent
    summary(home, "e", 104, 6, seed=5)
    assert own_three.evaluate() == first  # another day does not change the answer
    assert about["lastTrainingDay"] == 101


def test_the_older_command_shows_no_result_of_the_new_day(home):
    summary(home, "a", 100, 4)
    summary(home, "b", 101, 3, seed=2)
    assert own_training.train()["status"] == "TESTED"
    own_three.candidate()
    assert own_training.train()["status"] == "TESTED"  # the two known days, as before
    summary(home, "c", 102, 3, seed=3)
    with pytest.raises(SystemExit, match="own_three check"):
        own_training.train()


def test_a_half_hour_with_gaps_is_not_valid_time():
    day = [(10 * i, 0.0) for i in range(180) if i % 5] + [(1800 + 10 * i, 0.0) for i in range(180)]
    assert [len(h) for h in own_three.valid(day)] == [180]


def test_the_candidate_goes_with_the_first_day_it_was_trained_on(home):
    summary(home, "a", 100, 4, days_left=-1)
    summary(home, "b", 101, 2, seed=2)
    own_three.candidate()
    assert own_three.folder().is_dir()
    own_three.expire()
    assert not own_three.folder().exists()
    assert [e["id"] for e in own_training.entries()] == ["b"]


def test_a_changed_candidate_file_is_not_used(home):
    summary(home, "a", 100, 4)
    summary(home, "b", 101, 2, seed=2)
    own_three.candidate()
    path = own_three.folder() / "model.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(SystemExit, match="has changed"):
        own_three.evaluate()


def test_the_check_only_looks(home, monkeypatch):
    out = own_three.check()
    assert out["startsARecording"] is False
    assert out["ready"] is False
    summary(home, "a", 100, 4)
    summary(home, "b", 101, 2, seed=2)
    own_three.candidate()
    before = sorted(home.rglob("*"))
    out = own_three.check()
    assert out["newDay"] is True
    assert out["fullHalfHoursSoFar"] == 0
    assert sorted(home.rglob("*")) == before


def test_the_rules_see_the_packets_the_summary_was_made_from(home):
    run = home / "raw" / "20261226-090000"
    run.mkdir(parents=True)
    note = {"ownComputer": True, "ownNetwork": True, "address": deviation_check.SYNTHETIC_HOST}
    (run / own_training.NOTE).write_text(json.dumps(note), encoding="utf-8-sig")
    path = run / "kayit_00001.pcap"
    data.pcap(path, list(deviation_check.ordinary(3, 900)))
    got = own_three._day(([path], deviation_check.SYNTHETIC_HOST))
    again = own_training.windows(deviation_check.ordinary(3, 900), deviation_check.SYNTHETIC_HOST)
    assert [w["values"] for w in got["windows"]] == [w["values"] for w in again]
    assert got["windows"][0]["start"] == 0
    assert got["errors"] == 0


def test_a_fitted_model_is_kept_in_the_products_form(home):
    train = [[random.Random(i).random() + j for j in range(22)] for i in range(120)]  # noqa: S311
    (home / "office").mkdir()
    about = three.keep(three_models.OWN["robust"](train), train, "robust-A-0", 1.5)
    raw = (home / "office" / "models" / "robust-A-0.json").read_bytes()
    assert about["sha256"] == three_models.digest(raw)
    assert three_models.read(raw).threshold == 1.5


def test_a_stopped_count_of_the_rules_goes_on_where_it_was(home, monkeypatch):
    """Two short days in the form of the recorder; the second is too short for made-up cases."""
    monkeypatch.setattr(own_training, "recordings", lambda: home / "raw")
    for day, seed in (("20261225", 3), ("20261226", 4)):
        run = home / "raw" / f"{day}-090000"
        run.mkdir(parents=True)
        note = {"ownComputer": True, "ownNetwork": True, "address": deviation_check.SYNTHETIC_HOST}
        (run / own_training.NOTE).write_text(json.dumps(note), encoding="utf-8-sig")
        data.pcap(run / "kayit_00001.pcap", list(deviation_check.ordinary(seed, 900)))
        own_training.prepare(run)
    name = own_three.split()[1][0]["id"]
    folder = own_training.store() / name
    made = []
    monkeypatch.setattr(own_three, "as_completed", lambda jobs: made.append(len(jobs)) or [])
    with pytest.raises(FileNotFoundError):
        own_three.rules()  # stopped before the first part was kept
    monkeypatch.undo()
    monkeypatch.setattr(own_training, "store", lambda: folder.parent)
    monkeypatch.setattr(own_training, "recordings", lambda: home / "raw")
    found = own_three.rules()["day-1"]
    assert made == [1]
    assert found["sameWindowsAsSummary"] is True
    assert (found["cases"], found["errors"]) == (0, 0)
    assert (folder / "rules.json.gz").is_file()
    assert not (folder / "rules-parts").exists()
