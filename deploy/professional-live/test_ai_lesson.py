"""MASTER-15: the lesson demonstration. Invented traffic and models; nothing is captured or sent.

Permissions are handed in through arguments that only a test uses. The last tests show that the
product has no such way in, and use the real pinned files when this computer has them."""

import ast
import hashlib
import json
import re
import sys
import time
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address
from types import SimpleNamespace

import ai_lesson
import ai_lesson_models as lesson
import ai_lesson_worker
import ai_research
import ai_shadow
import ai_shadow_models as models
import ai_trial_catalog as catalog
import ai_trial_worker
import capture
import pytest
from capture import Capture, endpoints
from test_ai_shadow import (  # noqa: F401 - ``server`` is a fixture
    HERE,
    LOCAL,
    capture_run,
    server,
    slow_scan,
)
from test_ai_trial import Shelf, fitted

from research.ai import deviation_check

HOST = deviation_check.SYNTHETIC_HOST
VIEW, START, STOP = (f"/api/v1/ml/lesson{x}" for x in ("", "/start", "/stop"))
ASK = {"minutes": 15, "acknowledged": True}
NAMES = tuple(lesson.FACTS)
FAMILY = {"isolation-forest": "isolation_forest", "lightgbm": "robust", "autoencoder": "robust"}
LAST = "2027-01-07T20:59:59+00:00"
WRAPPER = """
import json, sys
sys.path[:0] = {paths!r}
import ai_trial_catalog as catalog
known = json.loads(open({known!r}, encoding="utf-8").read())
if known["models"]:
    catalog.MODELS = known["models"]
import ai_lesson_worker
{change}
raise SystemExit(ai_lesson_worker.main(sys.argv[1:], permitted={permitted!r}))
"""


def allow(*names, last=LAST):
    return {n: {"approval": "a test", "notAfter": last} for n in names}


@pytest.fixture(scope="module")
def raw_models():
    return {family: fitted(family) for family in set(FAMILY.values())}


class World:
    """One running session of an invented capture, with a clock a test can move."""

    def __init__(self, root, known):
        self.root, self.known = root, known
        self.wall, self.steady = datetime(2027, 1, 6, 9, 0, tzinfo=UTC), 1000.0
        self.running = self.usual = {
            "session": "s" * 16, "adapter": "A", "origin": "live",
            "addresses": (ip_address(HOST),), "secondsLeft": 1800.0,
        }  # fmt: skip
        self.tapped, self.enough, self.others = None, True, False

    def pass_(self, seconds):
        self.wall += timedelta(seconds=seconds)
        self.steady += seconds

    def tap(self, listener):
        self.tapped = listener

    def command(self, permitted=None, change=""):
        paths = [str(p) for p in (HERE, HERE.parent / "professor-demo", HERE.parents[1])]
        script = self.root / "lesson.py"
        script.write_text(WRAPPER.format(paths=paths, known=str(self.known), change=change,
                                         permitted=permitted), encoding="utf-8")  # fmt: skip
        return [sys.executable, "-B", str(script)]

    def make(self, permitted=None, change="", **over):
        permitted = {} if permitted is None else permitted  # None would be the product's own list
        options = {
            "source": lambda: self.running, "tap": self.tap, "reserve": lambda mib: None,
            "room": lambda mib: self.enough, "other": lambda: self.others,
            "command": self.command(permitted, change), "permitted": permitted,
            "now": lambda: self.wall, "clock": lambda: self.steady,
        }  # fmt: skip
        return ai_lesson.Lesson(**(options | over))

    def feed(self, rows, wait=True):
        """Packets as the capture hands them over; the clocks follow them."""
        tap, began = self.tapped, self.steady
        first = None
        for stamp, wire, frame in rows:
            if first is None:
                first = stamp
                self.wall = datetime.fromtimestamp(stamp, UTC)
                self.owner.began = self.wall
                self.owner.until = self.wall + timedelta(seconds=self.owner.left())
            cut = frame[:128]
            tap.offer(stamp, began + stamp - first, cut, endpoints(cut, wire))
            while len(tap.queue) > 5000 and tap.state in ("starting", "running"):
                time.sleep(0.002)
        end = time.monotonic() + 30
        while wait and (tap.queue or tap.busy_since) and tap.state in ("starting", "running"):
            assert time.monotonic() < end
            time.sleep(0.005)
        self.wall = datetime.fromtimestamp(stamp, UTC)

    def open(self, made, token="t", **ask):  # noqa: S107
        code, said = made.start(ASK | ask, token)
        assert (code, said["state"]) == (200, "starting"), said
        self.owner = made
        return said


@pytest.fixture
def world(tmp_path, monkeypatch, raw_models):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    # The packets here follow an invented clock and the session the real one, which would end their
    # last window at once. The marks have a test of their own, and ``lesson_offline clock``.
    monkeypatch.setattr(ai_lesson.LessonSession, "mark", lambda self: None)
    shelf = Shelf(tmp_path)
    monkeypatch.setattr(catalog, "MODELS", shelf.known["models"])
    for name, family in FAMILY.items():
        shelf.put("models", name, raw_models[family], family=family, learned="own_normal")
    made = World(tmp_path, tmp_path / "known.json")
    made.shelf, made.lessons = shelf, []
    build = made.make

    def make(*args, **options):
        made.lessons.append(build(*args, **options))
        return made.lessons[-1]

    made.make = make
    yield made
    for item in made.lessons:
        item.close()


def odd():
    return list(deviation_check.ordinary(5, 900, strange_from=600))


def address(view):
    [only] = view["run"]["addresses"]
    return only


def until(check, seconds=20):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if value := check():
            return value
        time.sleep(0.02)
    raise AssertionError("it did not happen")


# ----------------------------------------------------------------------------- the permission
def test_the_owners_written_decision_is_the_whole_permission():
    """MASTER-15B: three general models, one screen, one end. Nothing else became possible."""
    assert set(lesson.PERMITTED) == set(NAMES)
    assert {p["notAfter"] for p in lesson.PERMITTED.values()} == {"2027-01-07T23:59:59+03:00"}
    text = (HERE.parents[1] / lesson.RULE["file"]).read_text("utf-8")
    assert "**Karar: Evet.**" in text
    assert "7 Ocak 2027 sonuna (23.59" in text
    assert all(lesson.RULE["file"] in p["approval"] for p in lesson.PERMITTED.values())
    assert models.PINNED_MODELS == {}  # no model may raise an alert
    over = datetime.now(UTC) > datetime.fromisoformat(lesson.DECISION["notAfter"])
    for name in NAMES:
        assert lesson.permission(name)[1] == ("model_expired" if over else None)


def test_the_eight_rules_are_those_that_raise_alerts():
    import live_ids

    assert tuple(n for n, d in live_ids.DETECTORS.items() if d["liveAlert"]) == lesson.RULES
    assert len(lesson.RULES) == 8


@pytest.mark.parametrize("line", [
    None, {}, {"approval": "x"}, {"notAfter": LAST}, {"approval": "", "notAfter": LAST},
    {"approval": "x", "notAfter": "2027-01-07T20:59:59"}, {"approval": "x", "notAfter": "soon"},
    {"approval": "x", "notAfter": None}, "yes",
])  # fmt: skip
def test_a_permission_needs_a_decision_and_an_end(world, line):
    known = {"lightgbm": line}
    assert lesson.permission("lightgbm", known) == (None, "not_permitted")
    with pytest.raises(models.ShadowModelError, match="not_permitted"):
        lesson.opened("lightgbm", schema_sha256="x", permitted=known)


def test_an_expired_permission_opens_nothing_and_a_personal_model_has_no_place(world):
    old = allow("lightgbm", last="2020-01-01T00:00:00+00:00")
    assert lesson.permission("lightgbm", old)[1] == "model_expired"
    for name in ("m13-own-1", "m14d-own-2", "median"):
        assert lesson.permission(name, allow(name)) == (None, "not_permitted")
        assert name not in lesson.FACTS


# --------------------------------------------------------------------- without a permitted model
def test_without_a_permitted_model_the_traffic_is_measured_and_no_score_exists(world):
    made = world.make()
    world.open(made)
    world.feed(odd())
    view = made.view("t")
    assert view["state"] == "running"
    assert [m["reason"] for m in view["models"]] == ["not_permitted"] * 3
    own = address(view)
    assert own["lines"] == []
    assert len(own["traffic"]) == view["run"]["counts"]["windows"] >= 85
    assert own["now"]["packets_per_second"] > 0
    assert view["run"]["counts"]["packetsLostByDriver"] is None  # not measured is not zero
    text = json.dumps(view)
    assert '"score": ' not in text
    assert HOST not in text


# ------------------------------------------------------------------------------- the same scores
@pytest.mark.parametrize("names", [*[(n,) for n in NAMES], NAMES])
def test_alone_and_together_every_score_is_that_of_the_recorded_analysis(world, names):
    world.shelf.recording("r", odd())
    catalog.RECORDINGS, before = world.shelf.known["recordings"], catalog.RECORDINGS
    try:
        want = {n: ai_trial_worker.result(n, "r") for n in names}
    finally:
        catalog.RECORDINGS = before
    made = world.make(allow(*names))
    assert world.open(made)["models"] == list(names)
    world.feed(odd())
    view = made.view("t")
    lines = {x["id"]: x for x in address(view)["lines"]}
    assert list(lines) == list(names)
    for name, line in lines.items():
        zero = line["points"][0]["at"]
        got = [(p["at"] - zero, None if p["score"] is None else round(p["score"], 6), p["over"])
               for p in line["points"]]  # fmt: skip
        whole = [(p["at"], p["score"], p["over"]) for p in want[name]["series"]]
        assert got == whole[: len(got)]
        assert len(got) >= len(whole) - 2  # the last windows close only when time goes on
        assert round(line["threshold"], 6) == want[name]["threshold"]
        assert line["scored"] > 60
        assert line["phase"] == "current"
        assert any(p["over"] for p in line["points"])
    told = {m["id"] for m in view["models"] if m["reason"] == "not_permitted"}
    assert told == set(NAMES) - set(names)


def test_a_missing_or_changed_file_costs_only_its_own_model(world):
    made = world.make(allow(*NAMES))
    folder = catalog.folder() / "models"
    (folder / "lightgbm.json").unlink()
    raw = (folder / "autoencoder.json").read_bytes()
    (folder / "autoencoder.json").write_bytes(raw[:-1] + b" ")  # the right size, other bytes
    assert world.open(made)["models"] == ["isolation-forest", "autoencoder"]
    world.feed(odd()[:4000])
    view = made.view("t")
    assert {m["id"]: m["reason"] for m in view["models"]}["lightgbm"] == "not_prepared"
    assert view["run"]["refused"] == {"autoencoder": "file_changed"}
    [line] = address(view)["lines"]
    assert line["id"] == "isolation-forest"
    assert line["scored"] > 0
    made.stop()
    kept = {m["id"]: (m["scored"] > 0, m["refused"]) for m in made.view("t")["last"]["models"]}
    assert kept == {"isolation-forest": (True, None), "autoencoder": (False, "file_changed")}


def test_a_model_that_fails_is_given_up_and_the_others_go_on(world):
    change = """
import ai_shadow_models
real = ai_lesson_worker.Named.evaluate
def evaluate(self, vector):
    if self.id == "lightgbm":
        raise ValueError("private text")
    return real(self, vector)
ai_lesson_worker.Named.evaluate = evaluate
"""
    made = world.make(allow(*NAMES), change)
    world.open(made)
    world.feed(odd()[:6000])
    view = made.view("t")
    phases = {x["id"]: x["phase"] for x in address(view)["lines"]}
    assert phases == {"isolation-forest": "current", "lightgbm": "failed", "autoencoder": "current"}
    assert "private text" not in json.dumps(view)


# --------------------------------------------------------------------------------------- the ends
def opened(world, **options):
    made = world.make(allow(*NAMES), **options)
    world.open(made)
    world.feed(odd()[:3000])
    assert address(made.view("t"))["lines"][0]["scored"] > 0
    return made


def end_time(world, made):
    world.pass_(15 * 60)


def end_wall(world, made):
    world.wall += timedelta(hours=1)


def end_steady(world, made):  # somebody set the clock back
    world.steady += 15 * 60
    world.wall -= timedelta(days=1)


def end_capture(world, made):
    world.running = None


def end_adapter(world, made):
    world.running = world.usual | {"adapter": "B"}


def end_address(world, made):
    world.running = world.usual | {"addresses": (ip_address("10.1.1.1"),)}


def end_session(world, made):
    world.running = world.usual | {"session": "n" * 16}


def end_memory(world, made):
    world.enough = False
    world.steady += ai_lesson.LOOK


def end_button(world, made):
    assert made.stop() == (200, {"state": "closed"})
    assert made.stop()[0] == 200  # a second press does no harm


def end_process(world, made):
    session = made.session
    session.process.kill()
    session.offer(session.last, session.last, b"", None)
    until(lambda: session.state == "failed")


@pytest.mark.parametrize(("end", "why"), [
    (end_time, "time_ended"), (end_wall, "time_ended"), (end_steady, "time_ended"),
    (end_capture, "monitoring_ended"), (end_adapter, "network_changed"),
    (end_address, "network_changed"), (end_session, "network_changed"),
    (end_memory, "resource_pressure"), (end_button, "stopped"), (end_process, "processor_failed"),
])  # fmt: skip
def test_every_end_forgets_the_scores_and_nothing_opens_it_again(world, end, why):
    made = opened(world)
    session = made.session
    end(world, made)
    view = made.view("t")
    assert (view["state"], view["endedBy"], view["run"]) == ("closed", why, None)
    assert world.tapped is None
    assert not session.rows
    assert not session.series
    session._store({"start": 0, "results": []})  # a result that was still under way
    assert not session.rows
    until(lambda: not session.driver.is_alive())
    assert session.process is None
    text = json.dumps(view["last"])
    assert view["last"]["models"][0]["scored"] > 0
    assert 'score"' not in text
    assert "threshold" not in text
    assert [w for w, _ in made.ended()] == [why]
    assert made.ended() == []  # told once
    world.running, world.enough = world.usual, True
    world.pass_(3600)
    assert made.view("t")["state"] == "closed"
    assert made.session is None


def test_it_ends_with_the_earliest_of_time_monitoring_and_permission(world):
    made = world.make(allow(*NAMES))
    world.running = world.usual | {"secondsLeft": 300.0}
    world.open(made, minutes=30)
    assert made.left() == 300
    world.pass_(300)
    assert made.view("t")["endedBy"] == "monitoring_ended"
    world.running = world.usual
    soon = allow(*NAMES) | allow("lightgbm", last=(world.wall + timedelta(seconds=190)).isoformat())
    made = world.make(soon)
    world.open(made)
    world.pass_(190)
    assert made.view("t")["endedBy"] == "model_expired"


def test_it_ends_with_the_sign_in_and_keeps_nothing_for_the_next_one(world):
    made = opened(world)
    made.signed_out(lambda token: True)
    assert made.view("t")["state"] == "running"
    made.signed_out(lambda token: False)
    view = made.view("t")
    assert (view["state"], view["endedBy"], view["last"]) == ("closed", "sign_in_ended", None)


def test_the_summary_is_only_for_its_own_sign_in_even_if_monitoring_ended_first(world):
    made = opened(world)
    end_session(world, made)  # a new sign-in ends the old one's capture a moment before the old one
    assert made.view("t")["last"] is not None
    assert made.view("next")["last"] is None
    made.signed_out(lambda token: True)
    assert made.view("t")["last"] is not None
    made.signed_out({"next"}.__contains__)
    assert made.last is None
    assert made.view("next")["last"] is None


def test_only_the_sign_in_that_opened_it_sees_a_score(world):
    made = opened(world)
    other = made.view("another")
    assert other["state"] == "elsewhere"
    assert {other[k] for k in ("run", "until", "secondsLeft", "last", "endedBy")} == {None}


@pytest.mark.parametrize("body", [
    None, [], {}, {"minutes": 15}, ASK | {"minutes": 20}, ASK | {"minutes": 15.0},
    ASK | {"minutes": True}, ASK | {"acknowledged": "yes"}, ASK | {"acknowledged": False},
    ASK | {"model": "lightgbm"}, ASK | {"file": "x"},
])  # fmt: skip
def test_an_odd_request_opens_nothing(world, body):
    made = world.make(allow(*NAMES))
    assert made.start(body, "t")[0] == 422
    assert made.session is None


def test_what_stands_in_the_way_is_told_and_nothing_starts(world):
    made = world.make(allow(*NAMES))

    def refused():
        code, said = made.start(ASK, "t")
        assert made.session is None
        assert made.view("t")["mayStart"] == said["reason"]
        return code, said["reason"]

    world.running = None
    assert refused() == (409, "monitoring_not_running")
    world.running = world.usual | {"secondsLeft": 170.0}
    assert refused() == (409, "monitoring_ends_soon")
    world.running, world.others = world.usual, True
    assert refused() == (409, "other_analysis_open")
    world.others = False

    def full(mib):
        assert mib == ai_shadow.MEMORY_MIB + ai_lesson.MARGIN_MIB
        raise ValueError("resource_pressure")

    tight = world.make(allow(*NAMES), reserve=full)
    assert tight.start(ASK, "t") == (503, {"error": "resource_pressure"})
    world.open(made)
    assert made.start(ASK, "t") == (409, {"error": "lesson_open"})
    made.close()
    assert made.start(ASK, "t")[0] == 503


# -------------------------------------------------------------------- the rules and the capture
HANG = "ai_lesson_worker.Measured.evaluate = lambda self, v: __import__('time').sleep(60)"
CRASH = "ai_lesson_worker.Measured.evaluate = lambda self, v: __import__('os')._exit(3)"


@pytest.mark.parametrize("trouble", ["runs", "hangs", "crashes", "does not start", "full"])
def test_the_eight_rules_say_the_same_beside_it(world, trouble, monkeypatch):
    records = slow_scan(seconds=120)
    alone = capture_run(records, None, monkeypatch)
    monkeypatch.setattr(ai_shadow, "DEADLINE", 0.5)
    if trouble == "full":
        monkeypatch.setattr(ai_shadow, "QUEUE_ITEMS", 8)
    made = world.make(allow(*NAMES), {"hangs": HANG, "crashes": CRASH}.get(trouble, ""))
    if trouble == "does not start":
        made.command = ["C:\\no-such-program.exe"]
    world.open(made)
    tap, real = world.tapped, Capture._prepare_capture

    def prepare(cap, addresses):
        cap.lesson_tap = tap
        return real(cap, addresses)

    monkeypatch.setattr(Capture, "_prepare_capture", prepare)
    begun = time.monotonic()
    both = capture_run(records, None, monkeypatch)
    assert time.monotonic() - begun < 10
    assert both[1:] == alone[1:]
    assert tap.offered > 0 or trouble == "does not start"
    if trouble in ("hangs", "crashes", "does not start"):
        until(lambda: made.session is None or made.session.state == "failed")
        assert made.view("t")["endedBy"] == "processor_failed"


def test_the_captures_own_place_for_the_listener(monkeypatch):
    cap = Capture(flow_features=False)
    assert cap.lesson_source() is None
    cap.monitored, cap.state, cap.started = tuple(LOCAL), "running", time.monotonic()
    cap.selected = "A"
    source = cap.lesson_source()
    assert source["origin"] == "live"
    assert 0 < source["secondsLeft"] <= cap.limit_seconds
    for purpose in ("benign_measurement", "attack_lab"):
        cap.session = {"purpose": purpose}
        if purpose == "benign_measurement":
            assert cap.lesson_source() is None
    cap.session = None
    seen = []
    cap.lesson_tap = SimpleNamespace(offer=lambda *a: seen.append(a))
    [record] = slow_scan(seconds=1, per_second=1)[:1]
    cap.observe(record, LOCAL, time.monotonic())
    assert len(seen) == 1
    cap.reset()
    assert cap.lesson_tap is None
    assert cap.lesson_source() is None


# ------------------------------------------------------------------------------ what the page says
def row(start, segment=0, reason=None, score=None, **values):
    usual = dict.fromkeys(ai_lesson_worker.SHOWN, 10.0) | {
        "inbound_byte_share": 0.5, "udp_packet_share": 0.1}  # fmt: skip
    return {"start": start, "segment": segment, "packets": 5, "host": 0, "results": [
        {"id": "traffic", "values": usual | values},
        {"id": "m", "score": score, "threshold": 1.0, "reason": reason,
         "state": "abstained" if score is None else "candidate" if score > 1 else "clear"},
    ]}  # fmt: skip


def test_waiting_warming_missing_late_and_failed_are_different_things():
    def said(now, *rows):
        return ai_lesson.line("m", rows, now)["phase"]

    short = row(100, reason="too_few_in_last_minute")
    assert said(111) == "waiting"
    assert said(111, short) == "warming"
    assert said(111, row(100, reason="partial_window")) == "warming"
    assert said(121, row(100, score=0.4), row(110, reason="sensor_loss")) == "missing"
    assert said(111, row(100, score=0.4)) == "current"
    assert said(141, row(100, score=0.4)) == "late"
    assert said(111, row(100, reason="suspended_too_slow")) == "failed"
    line = ai_lesson.line("m", [row(100, score=2.0), row(110, reason="sensor_loss")], 121)
    assert [p["over"] for p in line["points"]] == [True, False]
    assert line["points"][1]["score"] is None


def spoke(detector, begin, end):
    return {"detector": detector, "from": begin, "to": end}


def pair(start, a, b, host=0):
    """Two models of one window; None is no score."""

    def said(name, score):
        return {
            "id": name,
            "score": score,
            "threshold": 1.0,
            "reason": None,
            "state": "abstained" if score is None else "candidate" if score > 1 else "clear",
        }

    return row(start) | {"host": host, "results": [
        *row(start)["results"][:1], said("a", a), said("b", b)]}  # fmt: skip


def test_the_models_are_compared_with_each_other_and_with_the_eight_rules():
    rows = [pair(0, None, None), pair(100, 0.5, 0.5), pair(110, 2.0, 0.5), pair(120, 2.0, 2.0),
            pair(300, 0.5, None), pair(400, 0.5, 2.0)]  # fmt: skip
    spoken = [spoke("dns_anomaly", 105, 105), spoke("dns_anomaly", 20, 20),
              spoke("portscan_behavior", 310, 312)]  # fmt: skip
    said = ai_lesson.compared(["a", "b"], rows, spoken)
    assert (said["together"], said["allOver"], said["noneOver"]) == (4, 1, 1)
    assert said["models"] == [
        {"id": "a", "scored": 5, "over": 2, "alone": 1, "besideRules": 2},
        {"id": "b", "scored": 4, "over": 2, "alone": 1, "besideRules": 1}]  # fmt: skip
    rules = {r["detector"]: r for r in said["rules"]}
    assert list(rules) == list(lesson.RULES)
    dns = rules["dns_anomaly"]
    assert dns["alerts"] == 2  # at 20 s there was no score yet: not judged, and not "missed"
    assert dns["models"] == [
        {"id": "a", "judged": 1, "over": 1}, {"id": "b", "judged": 1, "over": 1}]  # fmt: skip
    assert rules["portscan_behavior"]["models"] == [
        {"id": "a", "judged": 1, "over": 0}, {"id": "b", "judged": 0, "over": 0}]  # fmt: skip
    assert rules["auth_abuse_rate"]["alerts"] == 0
    blind = ai_lesson.compared(["a", "b"], rows, None)  # unreadable is not "no alert"
    assert blind["rules"] is None
    assert {m["besideRules"] for m in blind["models"]} == {None}
    assert ai_lesson.compared([], rows, [])["together"] == 0


def test_on_a_quiet_network_the_clock_ends_the_window():
    clock, sent, wire = [1000.0], [], ai_lesson.shadow.wire
    session = ai_lesson.LessonSession(
        "s", "live", [ip_address("10.0.0.5")], reserve=lambda memory: None, command=["x"],
        clock=lambda: clock[0])  # fmt: skip
    session._send = lambda kind, body: sent.append((kind, wire.ITEM.unpack(body)))
    session.wake.wait(0)
    assert sent == []  # no packet yet: there is no window either
    session.offer(1_700_000_004.0, 1000.0, b"", None)
    clock[0] = 1009.9  # 13.9 s of packet time: a packet of 13.0 may still be on its way
    session.queue.clear()
    session.wake.wait(0)
    assert sent == []
    clock[0] = 1010.1
    session.queue.append(b"x")
    session.wake.wait(0)
    assert sent == []  # something is queued: that will end the window
    session.queue.clear()
    session.wake.wait(0)
    session.wake.wait(0)
    [(kind, item)] = sent  # once, at the moment it was due, and it belongs to no address
    assert (kind, item[0], item[6]) == (b"P", 1_700_000_013.0, wire.OUTSIDE)
    clock[0] = 1020.1
    session.wake.wait(0)
    assert [i[0] for _, i in sent] == [1_700_000_013.0, 1_700_000_023.0]
    session.offer(1_700_000_024.5, 1020.5, b"", None)
    session.queue.clear()
    clock[0] = 1022.0
    session.wake.wait(0)
    assert len(sent) == 2  # a packet has done it
    session.ended.set()
    clock[0] = 1090.0
    session.wake.wait(0)
    assert len(sent) == 2


def test_what_is_usual_needs_enough_measurements():
    assert ai_lesson.usual([row(10 * i) for i in range(5)])["remote_hosts"] is None
    kept = [row(10 * i, remote_hosts=float(i), active_flows=None) for i in range(7)]
    assert ai_lesson.usual(kept)["remote_hosts"] == 3
    assert ai_lesson.usual(kept)["active_flows"] is None


def fake(**over):
    used = {"cpuSeconds": 6.0, "peakMemoryMiB": 25.0}
    given = {"origin": "live", "latency_ms": [100.0] * 40, "skipped": {}, "lost": 0,
             "memory": 384, "resources": lambda: used}  # fmt: skip
    return SimpleNamespace(**(given | over))


def test_each_check_says_what_was_measured_and_nothing_unmeasured_is_good():
    rows = [pair(10 * i, 0.5, 0.5 if i < 5 else None) for i in range(40)]

    def said(made, kept=rows, seconds=600, **more):
        out = ai_lesson.checks(made, kept, {}, ["a", "b"], seconds, **more)
        return {c["id"] + (f":{c['model']}" if c["model"] else ""): c for c in out}

    good = said(fake())
    assert {k: c["state"] for k, c in good.items()} == {
        "source": "ok", "scores:a": "ok", "scores:b": "waiting", "delay": "ok", "queue": "ok",
        "memory": "ok", "cpu": "ok"}  # fmt: skip
    assert (good["scores:a"]["value"], good["scores:a"]["limit"]) == (40, 30)
    assert (good["delay"]["value"], good["cpu"]["value"]) == (3100.0, 0.01)
    assert said(fake(), ended=True)["scores:b"]["state"] == "failed"
    slow = fake(latency_ms=[2500.0] * 40, origin="lab_live", lost=1,
                resources=lambda: {"cpuSeconds": 1200.0, "peakMemoryMiB": 400.0})  # fmt: skip
    bad = {k: c["state"] for k, c in said(slow).items()}
    assert {bad[k] for k in ("source", "delay", "queue", "memory", "cpu")} == {"failed"}
    none = fake(latency_ms=[], resources=lambda: {"cpuSeconds": None, "peakMemoryMiB": None})
    for ended, word in ((False, "waiting"), (True, "unknown")):
        new = {k: c for k, c in said(none, [], 5, ended=ended).items() if ":" not in k}
        assert {c["state"] for k, c in new.items() if k != "source"} == {word}
        assert new["queue"]["value"] is None
    stopped = [pair(0, 0.5, 0.5)]
    stopped[0]["results"][1] |= {"score": None, "reason": "suspended_too_slow"}
    assert said(fake(), stopped)["scores:a"]["state"] == "failed"


def test_a_second_address_does_not_make_a_short_time_long():
    rows = [pair(10 * i, 0.5, 0.5, host=h) for i in range(20) for h in (0, 1)]
    assert ai_lesson.most_scores(rows, "a") == 20


def test_the_drivers_loss_comes_when_monitoring_has_ended(world):
    told = [ai_lesson.WAITING]
    made = opened(world, loss=lambda session: told[0] if session == "s" * 16 else 1 / 0)
    running = {c["id"]: c for c in made.view("t")["run"]["checks"]}
    assert running["driver"]["state"] == "waiting"
    assert running["driver"]["value"] is None
    made.stop()
    assert made.view("t")["last"]["checks"][-1]["state"] == "waiting"
    told[0] = {"state": "measured", "received": 900, "lost": 0}
    made.ended()  # the server's own look, once a second
    told[0] = ai_lesson.UNKNOWN  # another monitoring has begun meanwhile
    last = made.view("t")["last"]
    assert last["driver"] == {"state": "measured", "received": 900, "lost": 0}
    assert last["checks"][-1] == {
        "id": "driver", "model": None, "state": "ok", "value": 0, "limit": 0}  # fmt: skip
    assert len([c for c in last["checks"] if c["id"] == "driver"]) == 1
    assert ai_lesson.driver_check({"state": "measured", "lost": 3})["state"] == "failed"
    assert ai_lesson.driver_check(ai_lesson.UNKNOWN)["state"] == "unknown"


@pytest.mark.parametrize(("words", "reason", "want"), [
    (b"Packets received/dropped on interface 'x': 812/0 (pcap:0/dumpcap:0)", None, (812, 0)),
    (b"Packets received/dropped on interface 'x': 812/7 (pcap:7/dumpcap:0)", None, (812, 7)),
    (b"", None, None), (b"Capturing on 'x'", "stopping", None),
])  # fmt: skip
def test_the_capture_keeps_one_count_of_the_drivers_words(words, reason, want):
    cap, waited = Capture(flow_features=False), []
    cap.own_words = capture.last_words()
    cap.own_words.write(words)
    cap.state = reason or "running"
    session = hashlib.sha256(cap.key).hexdigest()[:16]
    assert cap.loss_of(session)["state"] == "waiting"
    cap._hear_driver(SimpleNamespace(wait=lambda timeout: waited.append(timeout)))
    assert cap.driver_loss == want
    assert len(waited) == (reason is None)  # stopped by hand: there is nothing to wait for
    assert cap.own_words is None
    cap.state = "stopped"
    said = cap.loss_of(session)
    if want is None:
        assert said == ai_lesson.UNKNOWN
    else:
        assert said == {"state": "measured", "received": want[0], "lost": want[1]}
    assert cap.loss_of("another") == ai_lesson.UNKNOWN
    cap.reset()
    assert cap.loss_of(session) == ai_lesson.UNKNOWN


def test_a_quiet_time_is_not_a_lost_window():
    rows = [row(0), row(10), row(40), row(70, segment=1), row(80, segment=1)]
    assert ai_lesson.slots(rows) == {"no_packets": 2, "not_processed": 2}


def test_changes_are_measured_against_this_demonstration_only():
    calm = [row(10 * i) for i in range(7)]
    assert ai_lesson.changed(calm[:6]) is None  # too little to compare with
    assert ai_lesson.changed(calm) == []
    last = row(70, remote_hosts=40.0, udp_packet_share=0.9, active_flows=12.0,
               tcp_attempts_out=None)  # fmt: skip
    said = ai_lesson.changed([*calm, last])
    assert [c["name"] for c in said] == ["udp_packet_share", "remote_hosts"]
    assert said[1] == {"name": "remote_hosts", "value": 40.0, "usual": 10.0}
    assert ai_lesson.changed([*[row(10 * i, remote_hosts=0.0) for i in range(7)],
                              row(70, remote_hosts=0.0)]) == []  # fmt: skip


def test_the_rules_of_the_same_time_stand_apart(world):
    made = opened(world)
    began = made.began.timestamp()
    asked = []

    def rules(session):
        asked.append(session)
        return [{"detector": "portscan_behavior", "from": began - 500, "to": began - 400},
                {"detector": "dns_anomaly", "from": began - 50, "to": began + 20}]  # fmt: skip

    run = made.view("t", rules)["run"]
    assert asked == ["s" * 16]
    assert [r["detector"] for r in run["rules"]] == ["dns_anomaly"]
    assert run["rules"][0]["from"] == run["from"]
    assert made.view("t")["run"]["rules"] is None  # unreadable is not "no alert"


# -------------------------------------------------------------------------------------- the server
def test_only_an_administrator_at_the_computer_and_the_log_holds_no_score(server, world):  # noqa: F811
    srv, req, login, *_ = server
    srv.lesson = world.make(allow(*NAMES))
    admin, csrf = login("admin")
    analyst, analyst_csrf = login("analyst")
    assert req("GET", VIEW)[0] == 401
    assert req("GET", VIEW, cookie=analyst)[0] == 403
    assert req("POST", START, ASK, analyst, analyst_csrf)[0] == 403
    assert req("POST", STOP, None, analyst, analyst_csrf)[0] == 403
    assert req("POST", START, ASK, admin)[0] == 403  # CSRF missing
    assert req("POST", START, ASK | {"minutes": 60}, admin, csrf)[0] == 422
    assert req("GET", VIEW, cookie=admin)[1]["state"] == "closed"
    assert req("POST", START, ASK, admin, csrf)[0] == 200
    world.owner = srv.lesson
    world.feed(odd()[:3000])
    view = req("GET", VIEW, cookie=admin)[1]
    assert address(view)["lines"][0]["scored"] > 0
    assert srv.capture.status()["state"] == "idle"  # it starts no monitoring
    entry = srv.sessions[admin]
    entry[1]["device"] = "tablet"
    assert req("GET", VIEW, cookie=admin)[:2] == (403, {"error": "computer_only"})
    assert req("POST", STOP, None, admin, csrf)[0] == 403
    del entry[1]["device"]
    assert req("POST", STOP, None, admin, csrf)[0] == 200
    assert req("POST", START, ASK, admin, csrf)[0] == 200
    assert req("POST", "/api/v1/auth/logout", None, admin, csrf)[0] == 204
    assert srv.lesson.session is None
    srv.lesson_guard()
    log = [e for e in srv.soc.audit_entries if e["action"].startswith("ml.lesson")]
    said = [(e["actor_type"], e["action"], e["outcome"]) for e in log]
    assert ("analyst", "ml.lesson_start", "denied") in said
    assert said.count(("admin", "ml.lesson_start", "success")) == 2
    assert said.count(("system", "ml.lesson_ended", "success")) == 2
    assert not re.search(r"score|threshold|\d\.\d{3}", json.dumps([e["details"] for e in log]))


def test_a_fault_of_the_guard_closes_it_and_not_the_monitoring(server, world):  # noqa: F811
    srv, *_ = server
    srv.lesson = world.make()
    world.open(srv.lesson)
    srv.lesson.tick = lambda: 1 / 0
    srv.lesson_guard()
    assert srv.lesson.session is None
    assert srv.guard_error is None


def test_a_new_start_of_the_application_finds_it_closed(server):  # noqa: F811
    srv, *_ = server
    assert srv.lesson.permitted is None
    assert srv.lesson.command[1:] == ["-B", str(HERE / "ai_lesson_worker.py")]
    assert srv.lesson.view("t")["state"] == "closed"
    assert srv.lesson.view("t")["mayStart"] == "monitoring_not_running"


# -------------------------------------------------------------------------- what it can never do
def imports(name):
    tree = ast.parse((HERE / name).read_text("utf-8"))
    return {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {
        n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}  # fmt: skip


def test_it_cannot_reach_an_alert_a_file_or_the_eleven_checks():
    plain = {"statistics", "sys", "threading", "time", "collections", "datetime", "itertools",
             "json"}  # fmt: skip
    assert imports("ai_lesson.py") - plain == {
        "ai_lesson_models", "ai_lesson_worker", "ai_shadow"}  # fmt: skip
    assert imports("ai_lesson_models.py") - plain == {
        "ai_deviation", "ai_shadow_models", "ai_trial_catalog", "ai_trial_models"}  # fmt: skip
    for name in ("ai_lesson.py", "ai_lesson_models.py", "ai_lesson_worker.py"):
        source = (HERE / name).read_text("utf-8")
        for word in ("environ", "getenv", "pickle", "open(", "write_", "PINNED_MODELS[", "socket"):
            assert word not in source.replace("def open", ""), (name, word)
        assert name not in ai_research.CODE  # the old evidence is about other files
    for name in ("live_alerts.py", "live_ids.py", "soc_api.py", "ai_research.py", "ai_shadow.py"):
        assert "ai_lesson" not in (HERE / name).read_text("utf-8")
    from build import RUNTIME_MODULES

    assert {"ai_lesson.py", "ai_lesson_models.py", "ai_lesson_worker.py"} <= set(RUNTIME_MODULES)


def test_the_process_asks_for_the_permission_again(world):
    """The second gate: a process that is asked for a model without permission refuses it."""
    made = ai_lesson_worker.evaluators(["lightgbm"], 60, permitted={})
    assert [(e.id, e.task, e.version) for e in made] == [
        ("traffic", "traffic", "1"), ("lightgbm", "refused", "not_permitted")]  # fmt: skip


def test_a_model_stops_in_its_own_process_too(world):
    clock = [0.0]
    _, model = ai_lesson_worker.evaluators(
        ["lightgbm"], 60, permitted=allow("lightgbm"), clock=lambda: clock[0])  # fmt: skip
    clock[0] = 60.0
    assert model.evaluate(None)["reason"] == "permission_ended"


# ------------------------------------------------------------------------------- the real files
def test_the_real_files_open_with_the_reviewed_digest_and_contract():
    from research.ai.features2 import SCHEMA_SHA256

    if not all(catalog.present("models", catalog.MODELS[n]) for n in NAMES):
        pytest.skip("the pinned files are not on this computer")
    for name in NAMES:
        model = lesson.opened(name, schema_sha256=SCHEMA_SHA256, permitted=allow(name))
        assert model.table.family == catalog.MODELS[name]["family"]
        assert "H-2026" in model.id or name == "lightgbm"  # the general ones, no personal one


def test_every_code_has_words_in_both_languages():
    words = (HERE.parents[1] / "apps/web/src/i18n/lesson.ts").read_text("utf-8")
    source = (HERE / "ai_lesson.py").read_text("utf-8")
    ends = set(re.findall(r'_end\("([a-z_]+)"', source)) | {
        "stopped", "time_ended", "monitoring_ended", "model_expired"}  # fmt: skip
    ways = set(re.findall(r'return "([a-z]+_[a-z_]+)"', source)) | {"other_analysis_open"}
    errors = {"lesson_open", "resource_pressure", "closing"}
    reasons = {"not_permitted", "model_expired", "not_prepared", "file_changed"}
    assert {"sign_in_ended", "network_changed", "processor_failed"} <= ends
    assert {"monitoring_not_running", "monitoring_ends_soon"} <= ways
    for code in ends | ways | errors | reasons:
        assert len(re.findall(rf"\b{code}: \"", words)) >= 2, code
