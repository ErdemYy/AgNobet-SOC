"""MASTER-14C: the tool that prepares the research display. Invented numbers and a hand-written
table; the user's own candidate, days and summaries are never opened here."""

import hashlib
import json
import random
import time
from pathlib import Path

import pytest

from research.ai import own_second, own_three, research_permit
from research.ai import shadow_offline as offline
from research.ai.features2 import SCHEMA_SHA256
from research.ai.independent import Unfit

live, models = research_permit.live, offline.models
MEASURED = {"flaggedShare": 0.004, "episodesPerHour": 0.4, "cleanHalfHoursNoticed": [1, 11],
            "noticed": {"mirai+0h": [11, 11], "mirai+3h": [0, 11]}}  # fmt: skip


def table():
    names = list(models.NAMES)
    columns = [names.index(n) for n in ("attempt_targets_1m", "attempts_answered_share_1m")]
    return {
        "schema": models.SCHEMAS["isolation_forest"], "id": "TEST-ONLY", "version": "1",
        "task": "own_behaviour_deviation", "scoreType": "deviation_score",
        "featureSchemaSha256": SCHEMA_SHA256, "contractSha256": models.CONTRACT_SHA256,
        "features": names, "threshold": 0.5, "subsample": 8,
        "usual": {n: [float(n == "attempts_answered_share_1m"), 1.0] for n in names},
        "trees": [{"f": [*columns, -1, -1, -1], "t": [5.0, 0.5, 0.0, 0.0, 0.0],
                   "l": [1, 2, 0, 0, 0], "r": [4, 3, 0, 0, 0], "m": [1, 0, 0, 0, 0],
                   "n": [0, 0, 3, 4, 1]}],
    }  # fmt: skip


def test_the_tool_writes_where_the_application_looks(tmp_path, monkeypatch):
    """The server reads ``research-live`` beside its profile, and that is in AgNobet."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    profile = tmp_path / "AgNobet" / "any-profile"
    assert research_permit.folder() == profile.parent / "research-live"
    server = (research_permit.WINDOWS / "server.py").read_text("utf-8")
    assert 'ai_research.Research(profile.parent / "research-live"' in server


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A candidate of nobody, in a store of the test's own."""
    store = tmp_path / "ai-research" / "own-training"
    monkeypatch.setattr(research_permit.own, "store", lambda: store)
    assert own_three.folder() == store / "candidate"
    own_three.folder().mkdir(parents=True)
    raw = json.dumps(table()).encode()
    digest = hashlib.sha256(raw).hexdigest()
    (own_three.folder() / "model.json").write_bytes(raw)
    about = {"modelSha256": digest, "deleteAfter": time.time() + 5 * 86_400, "status": "WAITING"}
    (own_three.folder() / "about.json").write_text(json.dumps(about))
    monkeypatch.setattr(research_permit, "recorder_runs", lambda: False)
    monkeypatch.setattr(live, "this_computer", lambda: "mine")
    monkeypatch.setattr(live.Research.__init__, "__kwdefaults__",
                        live.Research.__init__.__kwdefaults__
                        | {"computer": lambda: "mine"})  # fmt: skip
    seen = []
    monkeypatch.setattr(
        research_permit, "same_score",
        lambda raw, pin: seen.append(pin) or {"recordings": 5, "scored": 9, "different": 0,
                                              "queueLost": 0})  # fmt: skip
    monkeypatch.setattr(
        research_permit, "explanation",
        lambda raw: {"markedWindows": 9, "named": 0.5, "random": 0.1})  # fmt: skip

    def result(status="TESTED_ONCE", verdict="RESEARCH_CANDIDATE", **over):
        told = {"status": status, "fullHalfHours": 11, "measured": MEASURED | over,
                "decision": {"result": verdict}}  # fmt: skip
        (own_three.folder() / "result.json").write_text(json.dumps(told))

    def shown(release="9.9.9", bad=0):
        about = {"release": release, "codeSha256": live.code_digest()}
        research_permit.write("tests.json", {
            c: about | {"tests": 3, "failed": bad} for c in live.TESTED})  # fmt: skip

    world = type("World", (), {})()
    world.raw, world.seen, world.result, world.shown = raw, seen, result, shown
    return world


def refused(code):
    with pytest.raises(Unfit) as why:
        research_permit.make()
    assert str(why.value) == code
    assert not (research_permit.folder() / "model.json").exists()


def test_before_the_single_test_nothing_is_prepared_or_looked_at(world):
    refused("the_third_day_was_not_tested_yet")
    world.result(status="MORE_VALID_TIME_NEEDED")
    refused("the_third_day_was_not_tested_yet")
    world.result(verdict="REJECTED")
    refused("the_third_day_was_not_passed")
    assert world.seen == []


def test_nothing_runs_beside_a_recorder(world, monkeypatch):
    world.result()
    monkeypatch.setattr(research_permit, "recorder_runs", lambda: True)
    refused("a_recorder_is_running")


def test_a_changed_candidate_is_not_copied(world):
    world.result()
    (own_three.folder() / "model.json").write_bytes(world.raw + b" ")
    with pytest.raises(SystemExit, match="has changed"):
        research_permit.make()
    assert not research_permit.folder().exists()


def test_a_passed_day_leaves_only_the_real_monitoring_open(world):
    world.result()
    told = research_permit.make()
    assert (told["may"], told["reason"]) == (None, "checks_missing")  # no package was tested
    world.shown()
    told = research_permit.make()
    assert told["may"] == "measure"
    assert {k for k, v in told["checks"].items() if v != "met"} == {"real_capture"}
    assert (told["state"], told["accepted"], told["release"]) == ("closed", False, "9.9.9")
    assert (research_permit.folder() / "model.json").read_bytes() == world.raw
    kept = json.loads((research_permit.folder() / "checks.json").read_text())
    assert "real_capture" not in kept["checks"]
    assert kept["checks"]["third_day"]["silentRuleNoticed"] == [[0, 0], [11, 11]]


def test_the_application_judges_the_numbers_not_the_tool(world):
    world.result(flaggedShare=0.03)  # a verdict that does not fit its own numbers
    world.shown()
    told = research_permit.make()
    assert told["checks"]["third_day"] == "failed"
    assert told["may"] is None
    world.result()
    world.shown(bad=1)
    assert research_permit.make()["checks"]["no_address"] == "failed"


def test_the_copy_ends_with_the_original_and_can_be_removed(world):
    world.result()
    world.shown()
    research_permit.make()
    kept = json.loads((research_permit.folder() / "checks.json").read_text())
    about = json.loads((own_three.folder() / "about.json").read_text())
    assert live.datetime.fromisoformat(kept["notAfter"]).timestamp() == pytest.approx(
        about["deleteAfter"], abs=0.001)  # fmt: skip
    (research_permit.folder() / "stays.txt").write_text("not this tool's")
    assert research_permit.main(["remove"]) is None
    assert [p.name for p in research_permit.folder().iterdir()] == ["stays.txt"]
    assert (own_three.folder() / "model.json").exists()


# ------------------------------------------------------------------------------ what tests show
def test_a_package_with_other_code_or_without_a_browser_result_shows_less(world, monkeypatch):
    app = research_permit.folder().parent / "app"
    (app / "web").mkdir(parents=True)
    for name in live.CODE:
        (app / name).write_bytes((live.HERE / name).read_bytes())
    monkeypatch.setattr(research_permit.versions, "runtime_version", lambda path: "9.9.9")
    good = {c: (2, 0) for c in live.TESTED}
    monkeypatch.setattr(research_permit, "python_tests", lambda: {
        c: good[c] for c in research_permit.PYTHON})  # fmt: skip
    monkeypatch.setattr(research_permit, "page_tests", lambda: {
        c: good[c] for c in research_permit.PAGE})  # fmt: skip
    rows = research_permit.tested(app, None)
    assert {c for c, r in rows.items() if r["failed"]} == set(research_permit.IN_THE_PACKAGE)
    about = {"release": "9.9.9", "codeSha256": live.code_digest()}
    results = [{"check": c, "ok": True} for c in research_permit.IN_THE_PACKAGE]
    browser = app / "browser.json"
    browser.write_text(json.dumps(about | {"results": results}))
    rows = research_permit.tested(app, browser)
    assert all(r["failed"] == 0 and r["tests"] >= 2 for r in rows.values())
    browser.write_text(json.dumps(about | {"release": "9.9.8", "results": results}))
    assert any(r["failed"] for r in research_permit.tested(app, browser).values())
    (app / "ai_shadow.py").write_text("other code")
    with pytest.raises(Unfit, match="the_package_holds_other_code"):
        research_permit.tested(app, browser)


def test_every_named_test_exists():
    for name in (n for names in research_permit.PYTHON.values() for n in names):
        file, test = name.split("::")
        assert f"def {test}(" in (research_permit.WINDOWS / file).read_text("utf-8"), name
    page = (research_permit.WEB / research_permit.PERMIT).read_text("utf-8")
    for title in research_permit.PAGE.values():
        assert f'describe("{title}"' in page
    assert {*research_permit.PYTHON, *research_permit.PAGE} == set(live.TESTED)


# --------------------------------------------------------------- the two measurements themselves
class Shown:
    def __init__(self, points, lost=0):
        self.skipped, self.points = {"queue_full": lost} if lost else {}, points


def test_one_different_window_is_found(monkeypatch):
    points = [{"at": 0, "score": None, "reason": "flow_warmup", "over": False},
              {"at": 10, "score": 0.4, "reason": None, "over": False}]  # fmt: skip
    monkeypatch.setattr(offline.catalog, "RECORDINGS", {"one": {"host": "10.9.0.20"}})
    monkeypatch.setattr(offline.catalog, "opened", lambda kind, item: b"")
    monkeypatch.setattr(offline.worker, "records", lambda raw: [])
    monkeypatch.setattr(offline.trial, "analyse",
                        lambda rows, host, model: {"series": points, "scored": 1})  # fmt: skip
    raw = json.dumps(table()).encode()

    def ask(shown, lost=0):
        view = {"series": [{"id": "TEST-ONLY", "points": shown}]}
        monkeypatch.setattr(offline, "replay", lambda name, **_: (Shown(shown, lost), view))
        return research_permit.same_score(raw, {})

    assert ask(points) == {"recordings": 1, "scored": 1, "different": 0, "queueLost": 0}
    assert ask(points[:1])["different"] == 1
    assert ask([points[0], points[1] | {"score": 0.400001}])["different"] == 1
    assert ask(points, lost=2)["queueLost"] == 2


def test_the_tool_opens_nothing_and_leaves_the_pins_alone():
    source = Path(research_permit.__file__).read_text("utf-8")
    for word in ("PINNED_MODELS", ".start(", "open_research", "urllib", "requests"):
        assert word not in source


def test_the_sixth_check_taken_apart_agrees_with_the_check_itself(world):
    """More named inputs carry more of the rise, and three of them carry what the check says."""
    told = research_permit.why()
    share = list(told["shareWithTheFirstNamed"].values())
    assert told["windows"] > 0
    assert share == sorted(share)
    table = models.read(world.raw, schema_sha256=research_permit.SCHEMA_SHA256)
    falls = offline.removed(table, random.Random(1))["contribution"]  # noqa: S311
    assert told["shareWithTheFirstNamed"]["3"] == pytest.approx(sum(falls) / len(falls), abs=1e-4)
    assert told["limit"] == live.LIMITS["riseRemoved"]


def test_the_second_candidate_takes_the_place_only_after_its_own_day_was_passed(world):
    """The first candidate's failure stays a failure; the second one gains nothing by waiting."""
    world.result(verdict="REJECTED")
    second = own_second.folder()
    second.mkdir()
    raw = json.dumps(table() | {"id": "TEST-SECOND"}).encode()
    about = {"modelSha256": hashlib.sha256(raw).hexdigest(), "status": "WAITS_FOR_A_NEW_DAY",
             "deleteAfter": time.time() + 5 * 86_400}  # fmt: skip
    (second / "model.json").write_bytes(raw)
    (second / "about.json").write_text(json.dumps(about))
    refused("the_third_day_was_not_passed")
    told = {"status": "TESTED_ONCE", "fullHalfHours": 11, "measured": MEASURED}
    (second / "result.json").write_text(json.dumps(told | {"decision": {"result": "REJECTED"}}))
    refused("the_third_day_was_not_passed")
    (second / "result.json").write_text(
        json.dumps(told | {"decision": {"result": "RESEARCH_CANDIDATE"}}))  # fmt: skip
    world.shown()
    assert research_permit.make()["may"] == "measure"
    assert (research_permit.folder() / "model.json").read_bytes() == raw
