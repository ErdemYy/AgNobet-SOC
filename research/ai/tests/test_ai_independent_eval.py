"""MASTER-14B. The one look at an independent source: its gate, its split and its numbers, on
invented windows whose answers were worked out by hand."""

import json
import math
import random
import subprocess

import pytest

from research.ai import acceptance, external, independent, three_data
from research.ai import deviation as first
from research.ai import independent_eval as ev
from research.ai import independent_report as table
from research.ai import three_models as models
from research.ai.independent import Row, Unfit

NAME, WIDTH = "invented-source", len(models.NAMES)


def row(at, label="benign", level=0.0, kind=None, why=None):
    return Row(at, label, kind, None if why else [level] * WIDTH, why)


def stretch(begin, count, label="benign", level=0.0, kind=None):
    return [row(begin + 10 * i, label, level, kind) for i in range(count)]


def one_minute_apart():
    """Two clean hours, then 60 malicious windows, then two clean hours far away."""
    rows = stretch(0, 720) + stretch(7200 + 700, 60, "malicious", 1.0, "C&C")
    return rows + stretch(7200 + 700 + 600 + 700, 720)


def rules_of(part, signals=()):
    told, seen, false = ev.by_rules(part, signals)
    return {"told": told, "seen": seen, "false": false}


class Level:
    """Scores a window by its first value; ``limit`` decides what is marked."""

    def __init__(self, limit=0.5, score=lambda v: v[0]):
        self.threshold, self.score = limit, score


# ------------------------------------------------------------------------------------ the numbers
def test_a_perfect_score_and_one_that_never_speaks():
    part = ev.Part(one_minute_apart())
    run, _ = ev.one(part, Level(), rules_of(part))
    w = run["windows"]
    # The first two windows of each clean stretch and of the attack have no minute behind them.
    assert w["confusion"] == {"tp": 58, "fn": 0, "fnWithoutScore": 2, "fp": 0, "tn": 1436}
    assert (w["precision"], w["recall"], w["recallOfScored"]) == (1.0, 0.96667, 1.0)
    assert w["coverage"] == 0.96667
    assert w["f1"] == round(2 * 58 / (2 * 58 + 2), 5)
    assert (w["rocAuc"], w["prAuc"], w["falsePositiveRate"]) == (1.0, 1.0, 0.0)
    assert run["cleanTime"]["falseAlarmsPerHour"] == 0.0
    assert run["cleanTime"]["hours"] == 4.0
    assert run["episodes"]["noticed"] == 1
    assert run["episodes"]["recall"] is None  # one episode is too few for a rate
    assert run["episodes"]["why"]["recall"] == "too_few_episodes"
    assert run["episodes"]["delaySeconds"]["median"] == 30  # the third window's end

    never, _ = ev.one(part, Level(9), rules_of(part))
    w = never["windows"]
    assert (w["precision"], w["why"]["precision"]) == (None, "nothing_marked")
    assert (w["recall"], w["f1"], w["rocAuc"]) == (0.0, 0.0, 1.0)
    assert never["episodes"]["why"]["delaySeconds"] == "nothing_noticed"


def test_every_cell_by_hand():
    """Ten marks: 4 of 40 malicious windows, 6 of the clean ones."""
    rows = stretch(0, 360) + stretch(5000, 40, "malicious", kind="scan") + stretch(7000, 360)
    marked = {5100, 5110, 5120, 5130, 1000, 1010, 1020, 8000, 8010, 8020}
    scored = [(r.start, float(r.start in marked)) for r in rows]
    w = ev.by_window(ev.Part(rows), scored, 0.5)
    assert w["confusion"] == {"tp": 4, "fn": 36, "fnWithoutScore": 0, "fp": 6, "tn": 714}
    assert (w["precision"], w["recall"]) == (0.4, 0.1)
    assert w["f1"] == round(2 * 0.4 * 0.1 / 0.5, 5)
    assert w["falsePositiveRate"] == round(6 / 720, 5)
    clean = ev.clean_time(ev.Part(rows), scored, 0.5)
    assert clean["falseAlarms"] == 2  # two groups, not six windows
    assert clean["falseAlarmsPerHour"] == 1.0
    assert (clean["halfHoursMarked"], clean["why"]["halfHoursMarked"]) == (
        None, "too_few_clean_half_hours")  # fmt: skip


def test_ranks_agree_with_scikit_learn_also_with_equal_scores():
    metrics = pytest.importorskip("sklearn.metrics")
    draw = random.Random(4)  # noqa: S311 - repeatable, not a secret
    for digits in (0, 1, 6):  # many ties, some ties, none
        good = [round(draw.gauss(0, 1), digits) for _ in range(400)]
        bad = [round(draw.gauss(0.7, 1), digits) for _ in range(90)]
        truth, scores = [0] * 400 + [1] * 90, good + bad
        assert first.auc(good, bad) == pytest.approx(metrics.roc_auc_score(truth, scores))
        assert acceptance.average_precision(bad, good) == pytest.approx(
            metrics.average_precision_score(truth, scores)
        )


def test_a_random_score_is_worth_nothing():
    draw = random.Random(1)  # noqa: S311 - repeatable, not a secret
    rows = stretch(0, 3000) + stretch(31_000, 1500, "malicious") + stretch(47_000, 3000)
    scored = [(r.start, draw.random()) for r in rows]
    w = ev.by_window(ev.Part(rows), scored, 0.99)
    assert abs(w["rocAuc"] - 0.5) < 0.03
    assert abs(w["prAuc"] - w["maliciousShare"]) < 0.03
    low, high = w["interval95"]["falsePositiveRate"]
    assert low < w["falsePositiveRate"] < high
    assert w["interval95"] == ev.by_window(ev.Part(rows), scored, 0.99)["interval95"]


@pytest.mark.parametrize(
    ("rows", "reason"),
    [
        (stretch(0, 720), "no_malicious_window"),
        (stretch(0, 720, "malicious"), "no_benign_window"),
        (stretch(0, 720) + stretch(9000, 5, "malicious"), "too_few_malicious_windows"),
    ],
)
def test_with_one_class_there_is_no_number_but_a_reason(rows, reason):
    part = ev.Part(rows)
    run, _ = ev.one(part, Level(), rules_of(part))
    for name in ("precision", "f1", "rocAuc", "prAuc"):
        assert run["windows"][name] is None
        assert run["windows"]["why"][name] == reason
    assert run["windows"]["interval95"] == {"value": None, "why": reason}


def test_what_the_model_could_not_judge_counts_as_missed():
    bad = stretch(5000, 40, "malicious", 1.0)
    bad[10:] = [row(r.start, "malicious", why="sensor_loss") for r in bad[10:]]
    part = ev.Part(stretch(0, 360) + bad)
    w = ev.one(part, Level(), rules_of(part))[0]["windows"]
    assert w["confusion"]["fnWithoutScore"] == 32
    assert (w["recall"], w["recallOfScored"], w["coverage"]) == (0.2, 1.0, 0.2)
    assert w["why"]["rocAuc"] == "too_few_malicious_windows_with_a_score"
    assert part.counts()["notUsable"] == {"malicious": {"sensor_loss": 30}}


def test_unknown_is_never_benign_and_neither_is_a_minute_it_shares():
    rows = stretch(0, 100) + stretch(1000, 50, "unknown", 1.0) + stretch(1500, 100)
    part = ev.Part(rows)
    run, _ = ev.one(part, Level(), rules_of(part))
    w = run["windows"]
    assert w["leftOut"]["unknown"] == 50
    assert w["leftOut"]["unknownMarked"] == 47  # its first three share a minute with quiet ones
    assert w["leftOut"]["benignInAMixedMinute"] == 5
    assert w["confusion"]["fp"] == 0
    assert w["falsePositiveRateStrict"] > w["falsePositiveRate"]
    assert w["why"]["recall"] == "no_malicious_window"


# ------------------------------------------------------------------------------- beside the rules
def episodes_apart(count=6, kinds=("scan",)):
    """An hour of quiet, then an attack of two minutes every hour."""
    rows = []
    for i in range(count):
        rows += stretch(i * 3600, 360 - 12 if i else 360)
        at = (i + 1) * 3600 - 120 if i else 3600
        rows += stretch(at, 12, "malicious", 1.0, kinds[i % len(kinds)])
    return sorted({r.start: r for r in rows}.values())


def signal(begin, end, detector="portscan_behavior", decision="alerted"):
    return {"detector": detector, "from": float(begin), "to": float(end), "decision": decision}


def test_the_rules_are_heard_generously_and_only_when_a_person_would_have_seen_them():
    rows = stretch(0, 720) + stretch(7900, 12, "malicious") + stretch(9000, 360)
    rows += stretch(13_400, 12, "malicious") + stretch(14_300, 360)
    part = ev.Part(rows)
    signals = [
        signal(7000, 7960, "beacon_periodicity"),  # its evidence reaches back; it still counts
        signal(13_400, 13_460, decision="shadow"),  # nobody was told
        signal(2990, 3000),  # clean time
        signal(3100, 3110),  # a second alert of a new period
    ]
    told, seen, false = ev.by_rules(part, signals)
    assert [e["noticed"] for e in seen] == [True, False]
    assert seen[0]["delay"] == 60
    assert (told["trueAlarms"], told["falseAlarms"]) == (1, 2)
    assert [p["detector"] for p in false] == ["portscan_behavior"] * 2
    mine = [
        {"kind": "x", "noticed": False, "before": False},
        {"kind": "x", "noticed": True, "before": False},
    ]
    beside = ev.added(part, mine, seen, [3000, 3010, 11_000], false)
    assert beside["episodes"] == {"both": 0, "onlyModel": 1, "onlyRules": 1, "neither": 0}
    assert beside["falseAlarms"] == {
        "modelPeriods": 2, "rulePeriods": 2, "both": 1, "onlyModel": 1, "onlyRules": 1,
    }  # fmt: skip
    assert beside["extraFalseAlarmsPerHour"] == round(1 / part.hours, 4)


def test_an_attack_that_was_already_marked_before_it_began_says_nothing():
    rows = one_minute_apart()
    part = ev.Part(rows)
    begin = part.episodes[0]["from"]
    scored = [(t, 1.0) for t in range(begin - 60, begin + 300, 10)]
    told, seen = ev.by_model(part, scored, 0.5)
    assert seen[0]["before"] is True
    assert (told["alreadyMarkedBefore"], told["noticed"], told["missed"]) == (1, 0, 0)


# ------------------------------------------------------------------------------- split and leakage
def test_training_is_the_earliest_clean_time_and_stays_away_from_the_test():
    rows = stretch(0, 500) + stretch(6000, 6, "malicious") + stretch(7000, 6000)
    train, test, why = ev.split(rows)
    assert why is None
    assert len(train) == 2166  # a third of the 6500 clean ones
    assert all(abs(r.start - 6000) >= ev.GUARD for r in train)
    assert test[0].start - train[-1].start == 10 + ev.GUARD
    assert ev.no_leak(train, test)["secondsBetween"] == ev.GUARD


def test_too_little_clean_time_trains_nothing_and_says_so():
    train, test, why = ev.split(stretch(0, 900))
    assert (train, len(test), why) == ([], 900, "too_little_clean_time_to_train")


@pytest.mark.parametrize(
    ("train", "test", "code"),
    [
        (stretch(0, 50), stretch(400, 50), "training_not_before_test"),
        (stretch(5000, 50), stretch(0, 50), "training_not_before_test"),
        (stretch(0, 50, "unknown"), stretch(5000, 50), "training_not_clean"),
        ([*stretch(0, 5), row(60, why="sensor_loss")], stretch(5000, 5), "training_not_clean"),
    ],
)
def test_parts_that_touch_are_refused(train, test, code):
    with pytest.raises(Unfit, match=code):
        ev.no_leak(train, test)


def test_a_copy_of_the_training_windows_is_refused():
    rows = [Row(10 * i, "benign", None, [3.0 + i / 7] * WIDTH, None) for i in range(100)]
    known = {ev.fingerprint(r.values) for r in rows}
    with pytest.raises(Unfit, match="test_windows_known_from_training"):
        ev.copied(rows, known)
    assert ev.copied(rows, set())["copies"] == 0
    assert ev.copied(rows, None)["why"] == "training_data_not_on_this_computer"


def test_a_word_of_the_publisher_that_could_hold_an_address_is_not_repeated():
    assert ev.safe("C&C") == "malicious"
    assert ev.safe("PartOfAHorizontalPortScan") == "PartOfAHorizontalPortScan"
    assert ev.safe("From 10.1.2.3") == "malicious"
    assert ev.safe(None) == "malicious"


# --------------------------------------------------------------------------- the whole comparison
def ordinary(count, seed=2):
    """Windows a small network can learn: a few inputs move together."""
    draw, out = random.Random(seed), []  # noqa: S311 - repeatable, not a secret
    for i in range(count):
        busy = 1.5 + math.sin(i / 40) + draw.gauss(0, 0.2)
        out.append([round(busy * (0.2 + j / WIDTH) + draw.gauss(0, 0.1), 6) for j in range(WIDTH)])
    return out


@pytest.fixture(scope="module")
def recording():
    """Eleven hours: attacks of two minutes every half hour in the last seven."""
    rows = []
    for i, values in enumerate(ordinary(3960)):
        at = 10 * i
        bad = at > 14_400 and at % 1800 < 120
        if bad:
            values = [v + 6 for v in values]
        rows.append(
            Row(at, "malicious" if bad else "benign", "scan" if bad else None, values, None)
        )
    return rows


@pytest.fixture(scope="module")
def boosted():
    """An invented LightGBM file: one split, on the tried addresses."""
    tree = {"f": [models.TARGETS, -1, -1], "t": [5.0, 0.0, 0.0], "l": [1, -1, -1],
            "r": [2, -1, -1], "m": [1, 0, 0], "v": [0.0, -3.0, 3.0]}  # fmt: skip

    class Small:
        family = "lightgbm"

        def table(self):
            return {"link": "sigmoid", "scoreType": "uncalibrated_probability", "float32": False,
                    "base": 0.0, "trees": [tree]}  # fmt: skip

    return models.export(Small(), ordinary(50), name="small", version="t", threshold=0.4)


@pytest.fixture
def short(monkeypatch):
    monkeypatch.setitem(models.AUTOENCODER, "maxEpochs", 2)
    monkeypatch.setattr(ev, "RESAMPLES", 50)


@pytest.fixture
def pins(boosted):
    pin = {"name": "small", "sha256": models.digest(boosted), "bytes": len(boosted),
           "targetCountThreshold": 5.0}  # fmt: skip
    return {models.SEEDS[0]: pin, models.SEEDS[1]: pin}


def test_the_same_recording_gives_the_same_bytes_and_every_method_an_answer(
    recording, boosted, pins, short
):
    signals = [signal(16_200, 16_260), signal(9000, 9010)]
    files = dict.fromkeys(pins, boosted)
    kept = []
    out = ev.compare(recording, signals, pins, files, lambda *a: kept.append(a[:2]))
    again = ev.compare(recording, signals, pins, files)
    assert first.text(out) == first.text(again)
    assert out["leakage"]["secondsBetween"] >= ev.GUARD
    assert [len(out["methods"][n]["runs"]) for n in (*ev.CANDIDATES, "robust")] == [2, 3, 3, 1]
    assert len(kept) == 8
    light = out["methods"]["lightgbm"]["runs"][0]
    assert light["wholeRecording"]["windows"]["recall"] > 0.6
    assert light["wholeRecording"]["windows"]["precision"] == 1.0
    assert out["parts"]["whole"]["episodes"] == 14
    decided = out["decisions"]
    assert {d["accepted"] for d in decided.values()} == {False}
    assert decided["lightgbm"]["met"]["K1"] is False
    assert decided["lightgbm"]["met"]["K4"] is None
    assert decided["lightgbm"]["met"]["K7"] is False  # the plain count sees just as much
    # Counted apart from this code: only seven half hours are clean and full; ten are asked.
    assert light["wholeRecording"]["cleanTime"]["halfHours"] == 7
    assert decided["lightgbm"]["status"] == "NOT_ENOUGH_LABELLED_TIME"
    assert out["rules"]["rocAuc"] is None


def test_nothing_after_the_split_reaches_a_model_or_its_threshold(recording, boosted, pins, short):
    """Other values and other labels in the test part: the same trained files, byte for byte."""
    edge = ev.split(recording)[1][0].start
    other = [r if r.start < edge or r.label == "malicious"
             else r._replace(values=[v * 3 + 1 for v in r.values]) for r in recording]  # fmt: skip
    made = []
    for rows in (recording, other):
        kept = {}
        ev.compare(rows, [], pins, dict.fromkeys(pins, boosted),
                   lambda name, seed, raw, kept=kept: kept.update({(name, seed): raw}))  # fmt: skip
        made.append(kept)
    assert len(made[0]) == 8
    assert made[0] == made[1]


def test_flipping_the_labels_changes_no_score_of_a_frozen_model(recording, boosted):
    scorer = models.read(boosted)
    turned = [r._replace(label="benign", kind=None) for r in recording]
    assert ev.minutes(recording, scorer.score) == ev.minutes(turned, scorer.score)


def test_without_enough_clean_time_only_the_frozen_model_is_measured(boosted, pins, short):
    rows = stretch(0, 600) + stretch(7000, 40, "malicious", 6.0, "scan")
    out = ev.compare(rows, [], pins, dict.fromkeys(pins, boosted))
    assert out["decisions"]["isolation_forest"] == {
        "status": "NOT_TRAINED", "why": "too_little_clean_time_to_train", "accepted": False,
    }  # fmt: skip
    assert out["methods"]["lightgbm"]["runs"][0]["windows"]["recall"] > 0.9
    assert out["decisions"]["lightgbm"]["status"] == "NOT_ENOUGH_LABELLED_TIME"


def passing(**change):
    """A run that meets every condition one computer can meet."""
    clean = {"markedShare": 0.001, "falseAlarmsPerHour": 0.1, "halfHours": 20,
             "halfHoursMarked": {"1": 1, "3": 0, "6": 0}} | change.pop("clean", {})  # fmt: skip
    episodes = {"noticed": 9, "recall": 0.9} | change.pop("episodes", {})
    kinds = {"scan": {"episodes": 10, "model": 9, "rules": 0}}
    return {"cleanTime": clean, "episodes": episodes, "kinds": kinds,
            "windows": {"coverage": 0.95}} | change  # fmt: skip


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({}, "PASSED_ON_ONE_COMPUTER"),
        ({"clean": {"markedShare": 0.021}}, "REJECTED_LOAD"),
        ({"clean": {"falseAlarmsPerHour": 2.1}}, "REJECTED_LOAD"),
        ({"clean": {"halfHoursMarked": {"1": 9, "3": 3, "6": 0}}}, "NO_ADDED_VALUE"),
        ({"clean": {"halfHoursMarked": None}}, "NOT_ENOUGH_LABELLED_TIME"),
        ({"windows": {"coverage": 0.5}}, "REJECTED_COVERAGE"),
        ({"episodes": {"noticed": 4}}, "NO_ADDED_VALUE"),
        ({"kinds": {}}, "NOT_MEASURABLE"),
        ({"kinds": {"scan": {"episodes": 10, "model": 9, "rules": 5}}}, "NO_ADDED_VALUE"),
    ],
)
def test_one_failed_seed_is_enough_and_one_computer_never_accepts(change, status):
    part = {"windows": {"malicious": 300, "benign": 5000}, "episodes": 10}
    whole = {"parts": {"test": part}, "noTraining": None, "methods": {
        "lightgbm": {"runs": [passing(), passing(**change)], "seedAgreement": [0.95]},
        "target_count": {"runs": [passing(episodes={"noticed": 5})]},
    }}  # fmt: skip
    decided = ev.decide("lightgbm", whole)
    assert decided["status"] == status
    assert decided["accepted"] is False
    whole["methods"]["lightgbm"]["seedAgreement"] = [0.5]
    if status == "PASSED_ON_ONE_COMPUTER":
        assert ev.decide("lightgbm", whole)["status"] == "REJECTED_UNSTABLE"


def test_the_limits_are_those_of_the_earlier_experiments():
    asked = ev.method()
    for name, value in asked["limits"].items():
        assert value == ev.second.LIMITS[name]
    assert asked["limits"]["controlNoticedShare"] == 0.10
    assert asked["own"]["guardSeconds"] == 610
    assert ev.committed_template_matches() in (True, None)


# ------------------------------------------------------------------------------------- the gate
@pytest.fixture
def source(tmp_path, monkeypatch, recording, boosted, pins, short):
    """A repository of its own, a source that was 'prepared' and a frozen model in its folder."""
    root, local = tmp_path / "repo", tmp_path / "local"
    (root / "docs" / "evidence" / "master-14").mkdir(parents=True)
    folder = local / "independent" / NAME
    folder.mkdir(parents=True)
    monkeypatch.setattr(external, "ROOT", root)
    monkeypatch.setattr(independent, "store", lambda: local / "independent")
    monkeypatch.setattr(three_data, "store", lambda: local / "m13")
    monkeypatch.setattr(ev.iot23, "store", lambda: local / "none")
    monkeypatch.setattr(ev, "trained_windows", lambda: None)
    monkeypatch.setattr(ev, "frozen", lambda: pins)
    monkeypatch.setattr(ev, "guarded", lambda job, *a, **k: (
        job(a[0], a[1][:20]), {"peakRssMiB": 70.0, "startRssMiB": 69.0}))  # fmt: skip
    (local / "m13" / "models").mkdir(parents=True)
    (local / "m13" / "models" / "small.json").write_bytes(boosted)
    (folder / "one.pcap").write_bytes(b"packets")
    (folder / "conn.log.labeled").write_bytes(b"labels")
    names = {p["name"]: p for p in independent.pins(NAME)}
    told = independent.EXAMPLE | {
        "id": NAME, "title": "Invented", "publisher": "nobody", "accessed": "2026-12-27",
        "licenceReadBy": "test", "publisherFamilies": ["invented"], "host": "10.0.0.5",
        "files": [{k: names["one.pcap"][k] for k in ("name", "bytes", "sha256")}],
        "labels": {"kind": "zeek", "file": "conn.log.labeled", "offsetSeconds": 0,
                   **{k: names["conn.log.labeled"][k] for k in ("bytes", "sha256")}},
    }  # fmt: skip
    (folder / "source.json").write_text(json.dumps(told), encoding="utf-8")
    fits = {"verdict": "COMPATIBLE", "problems": []}
    monkeypatch.setattr(independent, "survey", lambda *a: (
        [r._replace(start=r.start + 5000) for r in recording], fits))  # fmt: skip
    git(root, "init", "-q")
    return folder


def git(root, *words):
    told = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c",
            "core.autocrlf=false", "-c", "commit.gpgsign=false", *words]  # fmt: skip
    subprocess.run(told, cwd=root, check=True, capture_output=True)  # noqa: S603 - fixed words


def commit():
    git(external.ROOT, "add", "-A")
    git(external.ROOT, "commit", "-q", "-m", "x")


def ready():
    ev.write_template()
    commit()
    ev.prepare(NAME)
    ev.write_plan(NAME)
    commit()


def refused(code, job=ev.evaluate):
    with pytest.raises(Unfit, match=code):
        job(NAME)


def test_it_runs_once_and_only_with_everything_committed(source):
    ev.write_template()
    refused("not_prepared", ev.write_plan)
    ev.prepare(NAME)
    refused("template_not_committed", ev.write_plan)
    commit()
    ev.write_plan(NAME)
    refused("plan_not_committed")
    commit()
    result = ev.evaluate(NAME)
    where = ev.paths(NAME)
    kept = where["result"].read_bytes()
    assert kept == where["evidence"].read_bytes()
    assert result["metricsSha256"] == json.loads(kept)["metricsSha256"]
    assert "10.0.0.5" not in kept.decode() + where["report"].read_text("utf-8")
    refused("already_evaluated")
    where["evidence"].unlink()
    refused("already_evaluated")  # the first result on this computer is enough
    assert where["result"].read_bytes() == kept
    refused("already_begun", ev.write_plan)


def test_the_same_files_under_another_name_are_refused(source):
    ready()
    ev.evaluate(NAME)
    other = source.parent / "another-name"
    other.mkdir()
    for path in source.iterdir():
        (other / path.name).write_bytes(path.read_bytes())
    told = json.loads((other / "source.json").read_text("utf-8")) | {"id": "another-name"}
    (other / "source.json").write_text(json.dumps(told), encoding="utf-8")
    with pytest.raises(Unfit, match="already_evaluated"):
        ev.prepare("another-name")


@pytest.mark.parametrize(
    ("break_it", "code"),
    [
        (lambda folder: (folder / "one.pcap").write_bytes(b"pockets"), "file_digest_differs"),
        (lambda folder: ev.paths(NAME)["plan"].write_text("{}"), "plan_not_committed"),
        (lambda folder: (three_data.store() / "models" / "small.json").write_bytes(b"{}"),
         "frozen_model_changed"),
        (lambda folder: ev.write_new(ev.paths(NAME)["begun"], '{"planSha256": "other"}'),
         "begun_with_another_plan"),
    ],
)  # fmt: skip
def test_whatever_changed_after_the_plan_stops_it(source, break_it, code):
    ready()
    break_it(source)
    refused(code)
    assert not ev.paths(NAME)["result"].exists()


def test_a_run_that_broke_off_may_be_repeated_with_the_same_plan_only(source, monkeypatch):
    ready()

    def broken(*_):
        raise RuntimeError("power cut")

    with monkeypatch.context() as during:
        during.setattr(ev, "compare", broken)
        with pytest.raises(RuntimeError, match="power cut"):
            ev.evaluate(NAME)
    assert ev.paths(NAME)["begun"].is_file()
    assert not ev.paths(NAME)["result"].exists()
    refused("already_begun", ev.write_plan)
    ev.evaluate(NAME)
    assert ev.paths(NAME)["result"].is_file()


def test_other_limits_or_other_code_need_a_new_plan(source, monkeypatch):
    ready()
    monkeypatch.setattr(ev, "COVERAGE", 0.1)
    refused("template_differs_from_the_code")
    monkeypatch.undo()


def test_a_file_known_from_earlier_work_is_refused(source):
    known = independent.digest(source / "one.pcap")
    path = external.ROOT / "docs" / "evidence" / "old.json"
    path.write_text(json.dumps({"sha256": known}), encoding="utf-8")
    refused("file_known_from_earlier_work", ev.prepare)


def test_a_source_that_does_not_fit_gets_no_plan(source, monkeypatch, recording):
    fits = {"verdict": "NOT_USABLE", "problems": ["x"]}
    monkeypatch.setattr(independent, "survey", lambda *a: (recording, fits))
    ev.write_template()
    commit()
    ev.prepare(NAME)
    refused("source_not_compatible", ev.write_plan)


# ------------------------------------------------------------------------------------ the report
def test_the_table_shows_reasons_where_there_are_no_numbers(source):
    ready()
    result = ev.as_json(ev.evaluate(NAME))
    text = table.text(result)
    assert "ölçülemedi (" in text
    assert "None" not in text
    assert "null" not in text
    assert text.index("LightGBM") < text.index("Isolation Forest") < text.index("Autoencoder")
    assert "Sekiz V1 kuralı" in text  # noqa: RUF001 - Turkish
    assert table.shown({"x": None, "why": {"x": "new_code"}}, "x") == "ölçülemedi (new_code)"


def test_cost_is_told_for_the_products_own_reader(boosted):
    told = ev.cost(boosted, ordinary(30))
    assert told["windows"] == 30
    assert told["scoreMs"]["p95"] >= told["scoreMs"]["p50"] >= 0
    assert told["bytes"] == len(boosted)


def test_cost_is_measured_in_a_process_of_its_own(boosted):
    rows = [Row(10 * i, "benign", None, v, None) for i, v in enumerate(ordinary(30))]
    told = ev.costs({"lightgbm": boosted}, rows)
    assert told["lightgbm"]["windows"] == 30
    assert told["lightgbm"]["peakRssMiB"] > 0
    assert (told["rules"], told["whyNull"]["rules"]) == (None, "measured_in_master_07_shadow_cost")
