"""MASTER-14C: the permission with an end. A hand-written table and invented packets; no capture, no
model of anybody's and nothing outside the test's own folder."""

import ast
import copy
import hashlib
import json
import re
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import ai_deviation as deviation
import ai_research
import ai_shadow
import ai_shadow_models as models
import ai_trial_models
import pytest
from capture import Capture, endpoints
from test_ai_deviation_shadow import recent
from test_ai_shadow import (  # noqa: F401 - ``server`` is a fixture
    HERE,
    LOCAL,
    Switched,
    capture_run,
    material,
    offer,
    server,
    slow_scan,
)

from research.ai.fast import FastWindows
from research.ai.features2 import SCHEMA_SHA256

RELEASE, MINE = "9.9.9", "this-computer"
START = datetime(2027, 1, 2, 9, 0, tzinfo=UTC)
# On a usual day of this invented computer its attempts are answered; the table has to agree.
USUAL = {n: [float(n == "attempts_answered_share_1m"), 1.0] for n in ai_trial_models.NAMES}


class Clock:
    """Two clocks a test can move, together or apart."""

    def __init__(self):
        self.wall, self.steady = START, 1000.0

    def pass_(self, seconds):
        self.wall += timedelta(seconds=seconds)
        self.steady += seconds


def evidence(digest, code):
    about = {"release": RELEASE, "codeSha256": code}
    model = {"modelSha256": digest, "codeSha256": code}
    return {n: about | {"tests": 4, "failed": 0} for n in ai_research.TESTED} | {
        "third_day": {"modelSha256": digest, "fullHalfHours": 11, "flaggedShare": 0.004,
                      "episodesPerHour": 0.4, "cleanHalfHoursNoticed": [1, 11],
                      "silentRuleNoticed": [[2, 11], [11, 11]]},
        "same_score": model | {"recordings": 5, "scored": 900, "different": 0, "queueLost": 0},
        "explanation": model | {"markedWindows": 60, "named": 0.44, "random": 0.10},
    }  # fmt: skip


MEASURED = {"hours": 1.02, "latencyP95Ms": 900.0, "peakMemoryMiB": 60.0, "cpuCores": 0.1,
            "queueLost": 0, "captureLost": 0, "attempt": 1}  # fmt: skip


@pytest.fixture
def world(tmp_path):
    """A complete folder: a table, ten checks that are met, and the seventh."""
    folder, clock = tmp_path / "research-live", Clock()
    folder.mkdir()
    raw = json.dumps(recent(threshold=0.5, usual=USUAL)).encode()
    digest, code = hashlib.sha256(raw).hexdigest(), ai_research.code_digest()
    told = {
        "schema": ai_research.CHECKS_SCHEMA, "computer": MINE,
        "notAfter": "2027-01-08T17:19:04+00:00",
        "model": {"id": "TEST-ONLY", "version": "1", "task": deviation.TASK, "sha256": digest,
                  "family": "isolation_forest"},
        "checks": evidence(digest, code),
    }  # fmt: skip
    measured = MEASURED | {"modelSha256": digest, "codeSha256": code, "release": RELEASE}

    def write(change=None, model=raw, seventh=measured):
        (folder / "model.json").write_bytes(model)
        (folder / "checks.json").write_text(json.dumps(told if change is None else change))
        (folder / "measured.json").unlink(missing_ok=True)
        if seventh is not None:
            (folder / "measured.json").write_text(json.dumps(seventh))

    def make(shadow=None, **over):
        options = {"release": RELEASE, "computer": lambda: MINE,
                   "now": lambda: clock.wall, "clock": lambda: clock.steady}  # fmt: skip
        return ai_research.Research(folder, shadow or Switched(on=False), **(options | over))

    write()
    return SimpleNamespace(folder=folder, clock=clock, told=told, raw=raw, write=write, make=make,
                           digest=digest, measured=measured)  # fmt: skip


def ask(world, purpose="show", minutes=None, **over):
    minutes = minutes or (ai_research.MEASURE_MINUTES if purpose == "measure" else 30)
    return {"purpose": purpose, "minutes": minutes, "model": world.digest[:12],
            "acknowledged": True} | over  # fmt: skip


def states(view):
    return {r["id"]: r["state"] for r in view["checks"]}


# ------------------------------------------------------------------------------- the eleven checks
def test_the_checks_and_their_limits_are_those_written_down_before():
    text = (HERE.parents[1] / "docs/v2/MASTER_14C_AKADEMIK_GOLGE.md").read_text("utf-8")
    rows = [line for line in text.splitlines() if line.startswith("| ") and line[2].isdigit()]
    assert len(rows) == len(ai_research.CHECKS) == 11
    from research.ai import own_three, own_training

    limits = ai_research.LIMITS
    assert {k: limits[k] for k in own_training.LIMITS} == own_training.LIMITS
    assert limits["fullHalfHours"] == own_three.VALID_HALVES
    assert (limits["peakMemoryMiB"], limits["cpuCores"]) == (
        ai_shadow.MEMORY_MIB, ai_shadow.CPU_CORES)  # fmt: skip
    for part in ("≥ %40", "iki kat", "p95 ≤ 5 sn", "en az bir saat"):
        assert part in text
    assert (limits["riseRemoved"], limits["timesRandom"], limits["latencyP95Ms"],
            limits["hours"]) == (0.40, 2.0, 5000.0, 1.0)  # fmt: skip


def test_without_a_folder_nothing_can_be_opened_and_nothing_is_called_met(tmp_path):
    shadow = Switched(on=False)
    research = ai_research.Research(tmp_path / "none", shadow, release=RELEASE)
    view = research.state()
    assert (view["state"], view["may"], view["reason"]) == ("closed", None, "no_candidate")
    assert set(states(view).values()) == {"missing"}
    assert view["accepted"] is False
    assert view["model"] is None
    for purpose, minutes in (("show", 30), ("measure", 120)):
        code, said = research.start({"purpose": purpose, "minutes": minutes, "model": "0" * 12,
                                     "acknowledged": True}, "token")  # fmt: skip
        assert (code, said["reason"]) == (409, "no_candidate")
    assert not shadow.enabled()
    assert not (tmp_path / "none").exists()  # looking makes no folder


def test_with_all_eleven_met_only_the_user_opens_it(world):
    research = world.make()
    view = research.state()
    assert set(states(view).values()) == {"met"}
    assert (view["state"], view["may"], view["reason"]) == ("closed", "show", None)
    assert view["model"]["mark"] == world.digest[:12]
    assert "TEST-ONLY" not in json.dumps(view)


@pytest.mark.parametrize("name", [c for c in ai_research.CHECKS if c != "model_file"])
@pytest.mark.parametrize("how", ["missing", "unreadable"])
def test_one_open_check_is_enough_to_stop_it(world, name, how):
    told, seventh = copy.deepcopy(world.told), dict(world.measured)
    if name == "real_capture":
        seventh = None if how == "missing" else {"hours": "many"}
    elif how == "missing":
        del told["checks"][name]
    else:
        told["checks"][name] = {"met": True, "passed": True}  # a word is no evidence
    world.write(told, seventh=seventh)
    research = world.make()
    view = research.state()
    assert states(view)[name] == "missing"
    assert view["may"] == ("measure" if name == "real_capture" else None)
    assert research.start(ask(world), "token")[0] == 409
    assert not research.shadow.enabled()


@pytest.mark.parametrize(
    ("name", "change"),
    [
        ("alarms_unchanged", {"failed": 1}),
        ("no_address", {"tests": 0}),
        ("third_day", {"flaggedShare": 0.0201}),
        ("third_day", {"episodesPerHour": 2.01}),
        ("third_day", {"cleanHalfHoursNoticed": [2, 11]}),
        ("third_day", {"fullHalfHours": 9}),
        ("third_day", {"silentRuleNoticed": [[7, 10], [0, 0]]}),
        ("same_score", {"different": 1}),
        ("same_score", {"recordings": 4}),
        ("same_score", {"scored": 0}),
        ("explanation", {"named": 0.39}),
        ("explanation", {"named": 0.5, "random": 0.26}),
        ("explanation", {"markedWindows": 0}),
        ("real_capture", {"hours": 0.99}),
        ("real_capture", {"queueLost": 1}),
        ("real_capture", {"captureLost": 1}),
        ("real_capture", {"latencyP95Ms": 5001}),
        ("real_capture", {"peakMemoryMiB": 385}),
        ("real_capture", {"cpuCores": 1.51}),
    ],
)
def test_a_number_over_its_limit_is_a_failed_check(world, name, change):
    told, seventh = copy.deepcopy(world.told), dict(world.measured)
    (seventh if name == "real_capture" else told["checks"][name]).update(change)
    world.write(told, seventh=seventh)
    research = world.make()
    view = research.state()
    assert states(view)[name] == "failed"
    # Only the measurement may be made again; every try is counted. The scores stay closed.
    again = ("measure", None) if name == "real_capture" else (None, "check_failed")
    assert (view["may"], view["reason"]) == again
    assert research.start(ask(world), "token")[0] == 409


@pytest.mark.parametrize("value", [None, "0", True, -1, float("nan"), float("inf")])
def test_what_is_no_number_is_no_evidence(world, value):
    told = copy.deepcopy(world.told)
    told["checks"]["third_day"]["flaggedShare"] = value
    world.write(told)
    assert states(world.make().state())["third_day"] == "missing"


def test_evidence_for_another_release_code_or_model_does_not_count(world):
    other = states(world.make(release="9.9.10").state())
    assert {k for k, v in other.items() if v != "met"} == {*ai_research.TESTED, "real_capture"}
    assert all(v != "met" for k, v in states(world.make(release=None).state()).items()
               if k in ai_research.TESTED)  # fmt: skip
    research = world.make()
    research.code = "another"
    left = {k for k, v in states(research.state()).items() if v == "met"}
    assert left == {"third_day", "model_file"}
    told = copy.deepcopy(world.told)
    told["checks"]["third_day"]["modelSha256"] = "0" * 64
    world.write(told)
    assert states(world.make().state())["third_day"] == "missing"


def test_the_record_cannot_bring_the_seventh_check_itself(world):
    told = copy.deepcopy(world.told)
    told["checks"]["real_capture"] = world.measured
    world.write(told, seventh=None)
    assert states(world.make().state())["real_capture"] == "missing"


# --------------------------------------------------------------------------------------- the model
def test_a_changed_model_is_refused_also_between_the_page_and_the_button(world):
    research = world.make()
    assert research.start(ask(world, model="0" * 12), "token")[1]["reason"] == "model_changed"
    world.write(model=world.raw + b" ")
    assert research.state()["reason"] == "model_digest_mismatch"
    assert research.start(ask(world), "token")[1]["reason"] == "model_digest_mismatch"
    assert not research.shadow.enabled()


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"contractSha256": "0" * 64}, "input_contract_mismatch"),
        ({"task": ai_trial_models.SUSPICION}, "model_task_mismatch"),
        ({"threshold": 0.1}, "model_selfcheck_failed"),
        ({"id": "another"}, "model_identity_mismatch"),
    ],
)
def test_a_model_that_does_not_fit_is_refused_although_its_digest_is_right(world, change, code):
    raw = json.dumps(recent(threshold=0.5, usual=USUAL) | change).encode()
    told = copy.deepcopy(world.told)
    told["model"]["sha256"] = hashlib.sha256(raw).hexdigest()
    if "task" in change:
        told["model"]["task"] = change["task"]
    world.write(told, model=raw)
    assert world.make().state()["reason"] == code


def test_another_computer_cannot_use_it(world):
    research = world.make(computer=lambda: "another")
    assert research.state()["reason"] == "other_computer"
    assert (world.folder / "model.json").exists()  # not this computer's to remove


def test_the_copy_goes_when_the_right_to_keep_it_ends(world):
    research = world.make()
    assert research.start(ask(world, minutes=240), "token")[0] == 200
    (world.folder / "somebody-elses.txt").write_text("stays")
    world.clock.pass_((datetime(2027, 1, 8, 17, 19, 4, tzinfo=UTC) - START).total_seconds())
    assert research.state()["reason"] == "model_expired"
    assert [p.name for p in world.folder.iterdir()] == ["somebody-elses.txt"]
    assert research.state()["reason"] == "no_candidate"


# ----------------------------------------------------------------------------------------- the end
@pytest.mark.parametrize("how", ["both", "steady", "wall"])
def test_it_closes_when_its_time_is_over_whichever_clock_says_so(world, how):
    research = world.make()
    assert research.start(ask(world, minutes=30), "token")[0] == 200
    assert research.state()["secondsLeft"] == 1800
    world.clock.pass_(1799)
    assert research.state()["state"] == "open"
    if how != "wall":
        world.clock.steady += 1
    if how != "steady":
        world.clock.wall += timedelta(seconds=1)
    if how == "steady":
        world.clock.wall -= timedelta(hours=5)  # setting the clock back gains nothing
    view = research.state()
    assert (view["state"], view["endedBy"], view["secondsLeft"]) == ("closed", "time_ended", None)
    assert not research.shadow.enabled()
    assert research.shadow.grant is None
    assert research.ended() == ["time_ended"]  # the audit log hears it although the page was first
    assert research.ended() == []


def test_no_permission_outlives_the_seventh_of_january(world):
    world.clock.wall = ai_research.LAST_MOMENT - timedelta(minutes=10)
    research = world.make()
    assert research.start(ask(world, minutes=240), "token")[0] == 200
    assert research.state()["secondsLeft"] == 600
    world.clock.pass_(600)
    assert research.state()["reason"] == "period_over"
    assert research.start(ask(world), "token")[0] == 409


def test_one_button_ends_it_and_a_second_press_does_no_harm(world):
    research = world.make()
    research.start(ask(world), "token")
    tap = research.shadow.begin("a" * 16, "live", LOCAL)
    assert research.stop() == (200, {"state": "closed"})
    assert tap.cancelled.is_set()
    assert research.state()["endedBy"] == "switched_off"
    assert research.stop()[0] == 200
    assert research.shadow.status()["state"] == "off"
    tap.join()


def test_it_ends_with_the_sign_in_and_with_the_ordinary_switch(world):
    research = world.make()
    research.start(ask(world), "token")
    research.shadow.signed_out(lambda token: True)
    assert research.state()["state"] == "open"
    research.shadow.signed_out(lambda token: False)
    assert research.state()["endedBy"] == "sign_in_ended"
    research.start(ask(world), "token")
    on = {"enabled": True, "acknowledged": True}
    assert research.shadow.switch(on, "somebody")[0] == 409  # nobody takes it over
    assert research.shadow.owner == "token"
    research.shadow.switch({"enabled": False}, "somebody")
    assert research.state()["endedBy"] == "switched_off"


def test_a_new_start_of_the_application_finds_it_closed(world):
    before = {p.name: p.read_bytes() for p in world.folder.iterdir()}
    first = world.make()
    first.start(ask(world, minutes=240), "token")
    assert {p.name: p.read_bytes() for p in world.folder.iterdir()} == before  # nothing written
    again = world.make()
    view = again.state()
    assert (view["state"], view["endedBy"], view["may"]) == ("closed", None, "show")
    assert again.shadow.grant is None
    assert not again.shadow.enabled()
    assert again.shadow.begin("b" * 16, "live", LOCAL) is None


@pytest.mark.parametrize(
    "body",
    [
        {"purpose": "accept"}, {"minutes": 45}, {"minutes": True}, {"minutes": "30"},
        {"minutes": 241}, {"acknowledged": False}, {"acknowledged": 1}, {"file": "C:/m.json"},
        {"purpose": "measure", "minutes": 30},
    ],
)  # fmt: skip
def test_an_odd_request_opens_nothing(world, body):
    research = world.make()
    assert research.start(ask(world) | body, "token")[0] == 422
    for other in (None, [], {}, {"acknowledged": True}):
        assert research.start(other, "token")[0] == 422
    assert research.state()["state"] == "closed"


def test_two_permissions_at_once_are_refused(world):
    research = world.make()
    assert research.start(ask(world), "token")[0] == 200
    assert research.start(ask(world, minutes=240), "token") == (409, {"error": "research_open"})
    assert research.state()["secondsLeft"] == 1800


# ------------------------------------------------------------------------------- the model at work
def finish(shadow, tap, records):
    offer(tap, records)
    tap.finish()
    tap.driver.join(30)
    assert not tap.driver.is_alive()
    return shadow.status(None, lambda session: [])


def test_the_page_gets_the_scores_the_reasons_and_a_line_that_grows(world):
    records = slow_scan(seconds=400)
    shadow = Switched(on=False)
    research = world.make(shadow)
    research.start(ask(world), "token")
    tap = shadow.begin("c" * 16, "live", LOCAL)
    half = len(records) // 2
    offer(tap, records[:half])
    end = time.monotonic() + 30
    while not (shadow.status().get("series") and not tap.queue) and time.monotonic() < end:
        time.sleep(0.05)
    early = shadow.status()["series"][0]
    view = finish(shadow, tap, records[half:])
    (line,) = view["series"]
    assert line["windows"] > early["windows"] > 0
    assert line["points"][: early["windows"]] == early["points"]  # nothing drawn is redrawn
    assert view["diagnosis"]["scoreAvailable"] is True
    assert [e["family"] for e in view["evaluators"] if e["kind"] == "model"] == ["isolation_forest"]
    table = ai_trial_models.read(world.raw, schema_sha256=SCHEMA_SHA256)
    machine, minute, want = FastWindows(LOCAL, endpoints), ai_trial_models.Minute(), []
    cut = [(s, w, f[:128]) for s, w, f in records]
    for _, v in [*machine.run(cut), *machine.finish_pairs()]:
        values, _ = table.row(v.named(), v.missing, v.quality["flags"])
        mean = None if values is None else minute.add(v.start, table.score(values))
        want.append(None if mean is None else round(mean, 6))
    assert [p["score"] for p in line["points"]] == want
    named = {c["name"] for u in line["unusual"] for c in u["contributions"]}
    assert named  # and only what the table asks
    assert named <= {"attempt_targets_1m", "attempts_answered_share_1m"}
    assert view["effects"] == "none"
    research.stop()
    assert shadow.status()["latest"] == []  # the results end with the right to them


@pytest.mark.parametrize("trouble", ["none", "crash", "refused"])
def test_the_eight_rules_say_the_same_with_a_permission_open(world, trouble, monkeypatch):
    records = material()
    _, before, status = capture_run(records, None, monkeypatch)
    assert any(s["detector"] == "portscan_behavior" for s in before)
    over = {"command": [sys.executable, "-c", "raise SystemExit(3)"]} if trouble == "crash" else {}
    shadow = Switched(on=False, **over)
    research = world.make(shadow)
    assert research.start(ask(world), "token")[0] == 200
    if trouble == "refused":
        shadow.grant.raw += b" "
    _, after, status2 = capture_run(records, shadow, monkeypatch)
    assert after == before
    assert status2 == status
    shadow.current.driver.join(30)
    view = shadow.status()
    if trouble == "crash":
        assert (view["state"], view["reason"]) == ("failed", "worker_exit")
    elif trouble == "refused":
        refused = [e for e in view["evaluators"] if e["kind"] == "model"]
        assert [(e["state"], e["reason"]) for e in refused] == [
            ("refused", "model_digest_mismatch")]  # fmt: skip
    shadow.close()


def test_the_process_ends_the_permission_by_itself_as_well(world):
    """Even if the server's own guard slept, no score comes after the end."""
    shadow = Switched(on=False)
    research = world.make(shadow)
    research.start(ask(world), "token")
    shadow.grant.left = lambda: 0.0
    shadow.grant.over = lambda: False
    tap = shadow.begin("d" * 16, "live", LOCAL)
    view = finish(shadow, tap, slow_scan(seconds=200))
    rows = [r for w in view["latest"] for r in w["results"] if r["kind"] == "model"]
    assert rows
    assert {(r["reason"], r["score"]) for r in rows} == {("permission_ended", None)}
    rules = [r for w in view["latest"] for r in w["results"] if r["kind"] == "rule"]
    assert any(r["state"] == "candidate" for r in rules)  # the rest of the process goes on


def test_a_model_larger_than_one_message_arrives_whole(world, monkeypatch):
    monkeypatch.setattr(ai_shadow.wire, "MAX_MESSAGE", 500)
    shadow = Switched(on=False)
    research = world.make(shadow)
    research.start(ask(world), "token")
    assert len(shadow.grant.raw) > 1000
    view = finish(shadow, shadow.begin("e" * 16, "live", LOCAL), slow_scan(seconds=400))
    assert view["series"][0]["scored"] > 0


# ----------------------------------------------------------------------------- measuring, unseen
SAID = "Packets received/dropped on interface 'x': 9000/{} (pcap:0/dumpcap:0/flushed:0/ps_ifdrop:0)"


def measured_session(shadow, records, words):
    """The invented packets arrive at once, so the clock stands still: delay is not tested here."""
    tap = shadow.begin("f" * 16, "live", LOCAL)
    tap.clock = lambda: 0.0
    offer(tap, records)
    end = time.monotonic() + 20
    while not tap.latency_ms and tap.driver.is_alive() and time.monotonic() < end:
        time.sleep(0.02)
    if words is not None:
        tap.heard(words)
    tap.finish()
    tap.driver.join(30)
    return tap


def test_measuring_keeps_time_loss_and_cost_and_no_score(world, monkeypatch):
    world.write(seventh=None)
    monkeypatch.setitem(ai_research.LIMITS, "hours", 0.05)
    shadow = Switched(on=False)
    research = world.make(shadow)
    assert research.state()["may"] == "measure"
    assert research.start(ask(world), "token")[0] == 409
    assert research.start(ask(world, "measure"), "token")[0] == 200
    records = slow_scan(seconds=130)
    tap = measured_session(shadow, records, SAID.format(0))
    view = shadow.status(None, lambda session: [])
    text = json.dumps(view)
    assert (tap.rows, tap.series) == (type(tap.rows)(maxlen=ai_shadow.KEEP_ROWS), {})
    assert tap.counts["windows"] > 0
    assert set(tap.counts) == {"windows"}
    assert "series" not in view
    assert "candidate" not in text
    assert view["session"] is None
    assert view["diagnosis"]["reason"] == "scores_withheld"
    assert research.state()["state"] == "measuring"  # one session was too short
    assert not (world.folder / "measured.json").exists()
    measured_session(shadow, records, SAID.format(0))
    view = research.state()
    assert (view["state"], view["endedBy"], view["may"]) == ("closed", "measured", "show"), view
    told = json.loads((world.folder / "measured.json").read_text())
    assert (told["sessions"], told["queueLost"], told["captureLost"], told["attempt"]) == (
        2, 0, 0, 1)  # fmt: skip
    assert told["hours"] == pytest.approx(2 * 130 / 3600, abs=0.002)
    assert 0 < told["peakMemoryMiB"] <= 384
    assert not {k for k in told if "score" in k.lower()}


def test_what_was_lost_fails_the_check_and_every_try_is_counted(world, monkeypatch):
    monkeypatch.setitem(ai_research.LIMITS, "hours", 0.03)
    world.write(seventh=world.measured | {"hours": 0.01, "attempt": 3})
    shadow = Switched(on=False)
    research = world.make(shadow)
    assert states(research.state())["real_capture"] == "failed"
    assert research.start(ask(world, "measure"), "token")[0] == 200
    measured_session(shadow, slow_scan(seconds=130), SAID.format(7))
    view = research.state()
    assert states(view)["real_capture"] == "failed"
    assert view["may"] == "measure"
    assert research.start(ask(world), "token")[0] == 409
    told = json.loads((world.folder / "measured.json").read_text())
    assert (told["captureLost"], told["attempt"]) == (7, 4)


def test_a_session_without_the_drivers_word_or_with_a_fault_adds_no_time(world):
    world.write(seventh=None)
    shadow = Switched(on=False)
    research = world.make(shadow)
    research.start(ask(world, "measure"), "token")
    measured_session(shadow, slow_scan(seconds=60), None)  # stopped by hand: dumpcap says nothing
    seen = research.state()["measurement"]
    assert (seen["sessions"], seen["hours"], seen["latencyP95Ms"]) == (1, 0, None)
    shadow.command = [sys.executable, "-c", "raise SystemExit(3)"]
    measured_session(shadow, slow_scan(seconds=60), SAID.format(0))
    seen = research.state()["measurement"]
    assert (seen["sessions"], seen["hours"]) == (2, 0)
    assert seen["queueLost"] >= 1
    research.stop()
    assert not (world.folder / "measured.json").exists()


def test_only_a_measuring_permission_changes_how_the_capture_is_started(world):
    """dumpcap's last words are asked for then, and only then."""
    shadow = Switched(on=False)
    research = world.make(shadow)

    assert shadow.driver_words() is None
    research.start(ask(world), "token")
    assert shadow.driver_words() is None
    research.stop()
    world.write(seventh=None)
    research.start(ask(world, "measure"), "token")
    words = shadow.driver_words()
    assert words is not None
    words.write(SAID.format(4).encode())
    cap, heard = Capture(flow_features=False), []
    cap.driver_words = words
    cap._pass_on_driver_words(SimpleNamespace(heard=heard.append))
    assert words.closed
    assert ai_shadow.DRIVER.findall(heard[0]) == [("9000", "4")]
    assert cap.driver_words is None
    shadow.close()


# -------------------------------------------------------------------------------------- the server
def test_only_an_administrator_at_the_computer_opens_it_and_the_log_tells(server, world):  # noqa: F811
    srv, req, login, *_ = server
    view, start, stop = (f"/api/v1/ml/shadow{x}" for x in ("", "/research/start", "/research/stop"))
    assert srv.research.folder == srv.profile.parent / "research-live"
    assert srv.research.release  # the running release has a name to compare with
    srv.research = world.make(srv.shadow)
    admin, csrf = login("admin")
    analyst, analyst_csrf = login("analyst")
    said = req("GET", view, cookie=analyst)[1]
    assert said["research"]["state"] == "closed"
    assert str(world.folder.parent) not in json.dumps(said)
    assert req("POST", start, ask(world), analyst, analyst_csrf)[0] == 403
    assert req("POST", stop, None, analyst, analyst_csrf)[0] == 403
    assert req("POST", start, ask(world), admin)[0] == 403  # CSRF missing
    assert req("POST", start, ask(world, file="x"), admin, csrf)[0] == 422
    assert req("POST", start, ask(world), admin, csrf)[0] == 200
    assert srv.capture.status()["state"] == "idle"  # it starts no capture
    now = req("GET", view, cookie=analyst)[1]
    assert (now["research"]["state"], now["state"]) == ("open", "waiting")
    assert now["diagnosis"]["stoppedAt"] == "session"
    assert req("POST", start, ask(world), admin, csrf)[0] == 409
    assert req("POST", stop, None, admin, csrf)[0] == 200
    assert req("GET", view, cookie=admin)[1]["state"] == "off"
    assert req("POST", start, ask(world), admin, csrf)[0] == 200
    assert req("POST", "/api/v1/auth/logout", None, admin, csrf)[0] == 204
    assert req("GET", view, cookie=analyst)[1]["research"]["endedBy"] == "sign_in_ended"
    srv.research_guard()
    log = [(e["actor_type"], e["action"], e["outcome"]) for e in srv.soc.audit_entries
           if e["action"].startswith("ml.research")]  # fmt: skip
    assert log.count(("admin", "ml.research_start", "success")) == 2
    assert ("analyst", "ml.research_start", "denied") in log
    assert ("admin", "ml.research_stop", "success") in log
    assert log.count(("system", "ml.research_ended", "success")) == 2


def test_a_tablet_cannot_open_it():
    import server as module

    assert "/ml/shadow/research/start".startswith(module.ON_THE_PC)
    assert not "/ml/shadow/research/stop".startswith(module.ON_THE_PC)  # it may always end it


def test_a_fault_of_the_guard_closes_the_permission_and_not_the_monitoring(server, world):  # noqa: F811
    srv, *_ = server
    srv.research = world.make(srv.shadow)
    srv.research.start(ask(world), "token")
    srv.research.tick = lambda: 1 / 0
    srv.research_guard()
    assert srv.shadow.grant is None
    assert not srv.shadow.enabled()
    assert srv.guard_error is None


def test_every_code_has_words_in_both_languages():
    root = HERE.parents[1] / "apps/web/src/i18n"
    names = ("research-permit", "shadow", "ai-now")
    said = {n: (root / f"{n}.ts").read_text("utf-8") for n in names}
    source = (HERE / "ai_research.py").read_text("utf-8")
    codes = set(re.findall(r'(?:Error\(|need\(.*, )"([a-z]+_[a-z_]+)"', source))
    codes |= set(re.findall(r'^ +"([a-z_]+)"\)  # fmt: skip$', source, re.MULTILINE))
    codes |= {"period_over", "check_failed", "checks_missing"}
    assert {"no_candidate", "model_expired", "other_computer"} <= codes
    words = said["research-permit"] + said["shadow"]
    assert [c for c in sorted(codes) if len(re.findall(rf'\b{c}: "', words)) != 2] == []
    for code in ("time_ended", "switched_off", "sign_in_ended", "measured"):
        assert len(re.findall(rf'\b{code}: "', said["research-permit"])) == 2, code
    for code in ("scores_withheld", "permission_ended"):
        assert len(re.findall(rf'\b{code}: "', said["shadow"])) == 2
    assert said["ai-now"].count("time_ended:") == 2
    for name in ai_research.CHECKS:
        assert len(re.findall(rf'\b{name}: "', said["research-permit"])) == 2, name


def test_it_accepts_nothing_and_cannot_reach_an_alert():
    assert models.PINNED_MODELS == {}
    source = (HERE / "ai_research.py").read_text("utf-8")
    tree = ast.parse(source)
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {
        n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}  # fmt: skip
    assert imported == {
        "contextlib", "hashlib", "json", "math", "os", "threading", "time", "winreg", "datetime",
        "pathlib", "ai_deviation", "ai_shadow_models"}  # fmt: skip
    for word in ("environ", "getenv", "argv", "pickle", "PINNED_MODELS[", "alert("):
        assert word not in source
    from build import RUNTIME_MODULES

    assert set(ai_research.CODE) <= set(RUNTIME_MODULES)
    assert Path(ai_research.__file__).parent == HERE
