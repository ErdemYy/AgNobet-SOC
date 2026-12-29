"""MASTER-14D. The recorded playback: one calculation in its own time, steered and owned.

Traffic and models here are invented; the last tests use the real pinned files when this computer
has them."""

import json
import random
import subprocess
import sys
import threading
import time
from itertools import pairwise
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "professor-demo"), str(HERE.parents[1])]

import ai_replay  # noqa: E402
import ai_replay_run  # noqa: E402
import ai_replay_worker as worker  # noqa: E402
import ai_shadow_models  # noqa: E402
import ai_trial_catalog as catalog  # noqa: E402
import ai_trial_models as models  # noqa: E402
import ai_trial_run  # noqa: E402
import ai_trial_worker  # noqa: E402
import pytest  # noqa: E402
from test_ai_trial import HOST, fitted, stays_free  # noqa: E402
from test_ai_trial import Shelf as TrialShelf  # noqa: E402
from test_live_network import server  # noqa: E402, F401 - fixture

from research.ai import deviation_check, deviation_data  # noqa: E402

PATH = "/api/v1/ml/replay"
START, CONTROL = PATH + "/start", PATH + "/control"
ASK = {"recording": "r-odd", "speed": 10}
END = 910  # 900 seconds of traffic that begin inside a ten-second step touch 91 of them
# The process as in the product, with the test's pins and with every use of a network refused.
WRAPPER = """
import json, sys
sys.path[:0] = {paths!r}
def watch(event, args):
    if event.startswith("socket.") or event in ("subprocess.Popen", "os.system"):
        raise RuntimeError(event)
import ai_trial_catalog as catalog
known = json.loads(open({known!r}, encoding="utf-8").read())
catalog.MODELS, catalog.RECORDINGS = known["models"], known["recordings"]
import ai_replay_worker
sys.addaudithook(watch)
ai_replay_worker.main(open(0, "rb", buffering=0, closefd=False))
"""


class Shelf(TrialShelf):
    def command(self):
        script = self.root / "replay.py"
        script.write_text(WRAPPER.format(
            paths=[str(p) for p in (HERE, HERE.parent / "professor-demo", HERE.parents[1])],
            known=str(self.root / "known.json")), encoding="utf-8")  # fmt: skip
        return [sys.executable, "-B", str(script)]

    def recording(self, name, rows, seconds=END):
        path = self.root / "tmp.pcap"
        count = deviation_data.pcap(path, rows)
        return self.put("recordings", name, path.read_bytes(), host=HOST, packets=count,
                        seconds=seconds, malware=None, laidFrom=None)  # fmt: skip


@pytest.fixture(scope="module")
def raw_models():
    return {"m-one": ("robust", fitted("robust")),
            "m-two": ("isolation_forest", fitted("isolation_forest"))}  # fmt: skip


@pytest.fixture
def shelf(tmp_path, monkeypatch, raw_models):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    made = Shelf(tmp_path)
    monkeypatch.setattr(catalog, "MODELS", made.known["models"])
    monkeypatch.setattr(catalog, "RECORDINGS", made.known["recordings"])
    for name, (family, raw) in raw_models.items():
        made.put("models", name, raw, family=family)
    made.recording("r-odd", list(deviation_check.ordinary(5, 900, strange_from=600)))
    return made


class Clock:
    """Time that passes only while somebody waits, and commands at chosen moments of it."""

    def __init__(self, commands=()):
        self.time, self.commands = 0.0, sorted(commands, key=lambda c: c[0])

    def now(self):
        return self.time

    def ask(self, seconds):
        if self.commands and self.commands[0][0] <= self.time + seconds:
            when, what, value = self.commands.pop(0)
            self.time = max(self.time, when)
            return {"do": what, "value": value}
        self.time += seconds
        return None


def played(recording, commands=(), speed=1):
    clock, told = Clock(commands), []

    def tell(message):
        told.append((clock.time, json.loads(json.dumps(message, allow_nan=False))))

    return worker.play(recording, clock.ask, tell, speed=speed, now=clock.now), told, clock


def only(told, kind):
    return [(when, m[kind]) for when, m in told if kind in m]


def plain(model, recording):
    out = ai_trial_worker.result(model, recording)
    return {k: v for k, v in out.items() if k not in ("timing", "model", "recording")}


def runtime(shelf, command=None, **more):
    return ai_replay_run.ReplayRuntime(lambda memory: None, command=command or shelf.command(),
                                       **more)  # fmt: skip


def look(replays, token="a", **asked):  # noqa: S107
    code, view = replays.view(token, **asked)
    assert code == 200
    return view["replay"]


def until(replays, wanted, token="a", seconds=60):  # noqa: S107
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        view = look(replays, token)
        if wanted(view):
            return view
        assert view["state"] in ai_replay_run.ALIVE, view["state"] + " " + str(view["reason"])
        time.sleep(0.02)
    raise AssertionError("it did not come so far")


def ended(replays, token="a", seconds=60):  # noqa: S107
    replays.replays[token].over.wait(seconds)
    return look(replays, token)


# --------------------------------------------------------------------------- one calculation
JOURNEYS = {
    "1x": ((), 1),
    "10x": ((), 10),
    "changing speeds": ([(5, "speed", 5), (20, "speed", 2), (40, "speed", 10)], 1),
    "pauses": ([(3, "pause", None), (900, "play", None), (930, "pause", None),
                (4000, "play", None)], 2),
    "jumps": ([(2, "to", 300), (4, "to", 455), (5, "to", 100), (6, "to", END)], 1),
    "jump while paused": ([(1, "pause", None), (2, "to", 650), (90, "play", None)], 5),
}  # fmt: skip


@pytest.mark.parametrize("journey", JOURNEYS)
def test_speed_pauses_and_jumps_never_change_the_answer(shelf, journey):
    commands, speed = JOURNEYS[journey]
    done, told, _ = played("r-odd", commands, speed)
    for model in catalog.MODELS:
        assert done.answer(model) == plain(model, "r-odd")
    assert done.answer("m-one")["marked"] > 0
    assert only(told, "end")[-1][1]["seconds"] == done.end


def test_a_random_journey_gives_the_same_answer(shelf):
    chance = random.Random(14)  # noqa: S311 - chooses clicks
    whole = {m: plain(m, "r-odd") for m in catalog.MODELS}
    for _ in range(6):
        when, commands = 0.0, []
        for _ in range(12):
            when += chance.uniform(0, 25)
            what = chance.choice(("play", "pause", "speed", "to"))
            value = {"speed": chance.choice(ai_replay.SPEEDS), "to": chance.uniform(0, 900)}
            commands.append((when, what, value.get(what)))
        done, _, _ = played("r-odd", [*commands, (when + 1, "play", None)])
        assert {m: done.answer(m) for m in catalog.MODELS} == whole


def test_the_clock_keeps_time_and_nothing_is_told_before_it(shelf):
    for speed in ai_replay.SPEEDS:
        _, told, clock = played("r-odd", (), speed)
        assert clock.time == pytest.approx(END / speed, abs=0.5)
        for when, window in only(told, "window"):
            assert window["at"] + 10 <= when * speed + 1e-6  # only once its ten seconds are over
        for when, beat in only(told, "clock"):
            assert beat["at"] <= when * speed + 1e-6
        beats = [when for when, _ in only(told, "clock")]
        assert max(b - a for a, b in pairwise(beats)) <= 1.01


def test_a_pause_stands_still_and_a_jump_arrives(shelf):
    _, told, clock = played("r-odd", [(100, "pause", None), (400, "play", None), (450, "to", 700)])
    during = [b["at"] for when, b in only(told, "clock") if 100 < when < 400]
    assert during
    assert set(during) == {100.0}
    assert not [w for when, w in only(told, "window") if 101 < when < 400]
    assert "computing" in {b["state"] for _, b in only(told, "clock")}
    assert clock.time == pytest.approx(
        450 + END - 700, abs=0.5
    )  # 100 + 50 played, then from 700 on


def test_what_is_told_does_not_know_what_comes_later(shelf):
    """The same first part, whatever follows it: with and without the strange end."""
    shelf.recording("r-calm", list(deviation_check.ordinary(5, 900)))
    odd, calm = (
        [m["window"] for _, m in played(r)[1] if "window" in m] for r in ("r-odd", "r-calm")
    )
    # Without the milliseconds: they differ by chance, and once were the only difference at the end.
    before, after = (
        [[w | {"ms": 0, "models": {k: v | {"ms": 0} for k, v in w["models"].items()}} for w in many
          if (w["at"] < 580) == early] for many in (odd, calm)] for early in (True, False)
    )  # fmt: skip
    assert before[0] == before[1]
    assert len(before[0]) > 50
    for name in ("m-one", "m-two"):  # the strange end is seen by each of them, in its scores
        strange, usual = ([w["models"][name]["score"] for w in many] for many in after)
        assert strange != usual


def test_every_model_keeps_its_own_minute_threshold_and_words(shelf):
    done, told, _ = played("r-odd", (), 10)
    limits = {n: m["threshold"] for n, m in only(told, "opened")[0][1].items()}
    assert len(set(limits.values())) == 2
    last = [w["models"] for _, w in only(told, "window") if w["models"]["m-one"]["score"]][-1]
    assert last["m-one"]["score"] != last["m-two"]["score"]
    for name, now in last.items():
        line = done.lines[name]
        seen = [(v, p) for _, v, p in line.lately]
        assert now["contributions"] == ai_replay.ai_explain.tell(line.table, seen)
        assert now["behaviours"] == ai_replay.ai_explain.behaviours(line.table, seen)
        assert now["over"] == (now["score"] > limits[name])


def test_one_model_that_fails_costs_nobody_else_anything(shelf, monkeypatch):
    kind = models.KINDS[models.base.ROBUST_SCHEMA]
    first, calls = kind.score, []

    def score(self, values):
        calls.append(1)
        return first(self, values) if len(calls) < 30 else float("nan")

    whole = plain("m-two", "r-odd")
    monkeypatch.setattr(kind, "score", score)
    done, told, _ = played("r-odd", (), 10)
    assert [m for _, m in only(told, "failed")] == [
        {"model": "m-one", "error": "score_not_finite"}]  # fmt: skip
    assert done.answer("m-two") == whole
    assert only(told, "end")


def test_no_address_port_or_clock_time_is_told(shelf):
    _, told, _ = played("r-odd", (), 10)
    said = json.dumps([m for _, m in told])
    for word in ("10.9.0", "203.0.113", "198.51", str(int(deviation_check.START))[:6]):
        assert word not in said


# --------------------------------------------------------------------------- the process
def test_the_process_and_the_application_give_the_same_numbers(shelf):
    """The real process with its real clock: 900 seconds, steered to the end."""
    replays = runtime(shelf)
    code, begun = replays.start(ASK, "a")
    assert (code, begun["state"]) == (202, "opening")
    until(replays, lambda v: v["at"] > 5)
    assert replays.control({"do": "pause"}, "a")[1]["state"] == "paused"
    still = look(replays)
    time.sleep(0.6)
    assert look(replays)["at"] == still["at"]
    assert replays.control({"do": "speed", "value": 5}, "a")[1] == {
        "state": "paused", "at": still["at"], "speed": 5}  # fmt: skip
    assert replays.control({"do": "to", "value": 400}, "a")[0] == 200
    middle = until(replays, lambda v: v["state"] == "paused" and v["at"] == 400)
    assert middle["windows"][-1]["at"] <= 390
    assert replays.control({"do": "to", "value": 100}, "a") == (409, {"error": "only_forward"})
    assert replays.control({"do": "play"}, "a")[1]["state"] == "playing"
    assert replays.control({"do": "to", "value": END}, "a")[0] == 200
    view = ended(replays)
    assert (view["state"], view["at"], view["seconds"]) == ("completed", END, END)
    for name in catalog.MODELS:
        whole, mine = plain(name, "r-odd"), view["models"][name]
        assert [{"at": w["at"], **w["models"][name]} for w in view["windows"]] == whole["series"]
        kept = [{k: v for k, v in p.items() if k not in ("n", "behaviours")}
                for p in mine["changed"]]  # fmt: skip
        assert kept == whole["unusual"]
        assert (mine["scored"], mine["marked"], mine["threshold"], mine["comparison"]) == (
            whole["scored"], whole["marked"], whole["threshold"], whole["comparison"])  # fmt: skip
        assert view["rules"] == whole["rules"]
        assert mine["scoreMs"]["p50"] > 0
    assert view["quality"]["packets"] == whole["packets"]
    assert 0 < view["timing"]["peakMemoryMiB"] < ai_replay_run.MEMORY_MIB
    assert view["timing"]["windowMs"]["p95"] >= view["timing"]["windowMs"]["p50"] > 0
    assert replays.control({"do": "play"}, "a") == (409, {"error": "nothing_running"})


def test_a_reader_gets_only_what_is_new_and_puts_it_together(shelf):
    replays = runtime(shelf)
    replays.start(ASK, "a")
    replays.control({"do": "to", "value": 700}, "a")
    until(replays, lambda v: v["at"] >= 640)
    windows, periods, name, after = [], {}, "", 0
    for _ in range(400):
        part = look(replays, replay=name, after=str(after))
        assert part["from"] == after
        windows += part["windows"]
        for change in part["models"]["m-one"]["changed"]:
            periods[change["n"]] = change
        name, after = part["id"], part["next"]
        if part["state"] == "completed":
            break
        if part["state"] != "computing" and part["at"] < 880:
            replays.control({"do": "to", "value": 890}, "a")
        time.sleep(0.02)
    whole = look(replays)
    assert whole["state"] == "completed"
    assert windows == whole["windows"]
    assert [periods[i] for i in sorted(periods)] == whole["models"]["m-one"]["changed"]
    assert look(replays, replay=name, after=str(after))["windows"] == []
    assert look(replays, replay="another", after=str(after))["windows"] == whole["windows"]
    for bad in ("-1", "x", "", "1.5", "٣", "9" * 12):
        assert replays.view("a", name, bad) == (422, {"error": "invalid_input"})


def test_the_process_ends_with_its_input_and_opens_no_network(shelf):
    process = subprocess.Popen(shelf.command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,  # noqa: S603
                               cwd=HERE)  # fmt: skip
    process.stdin.write(b'{"recording": "r-odd", "speed": 1}\n')
    process.stdin.flush()
    assert b"opened" in process.stdout.readline()
    out, _ = process.communicate(timeout=20)  # closes the input
    assert json.loads(out.splitlines()[-1]) == {"stopped": True}
    assert process.returncode == 0


@pytest.mark.parametrize("line", [
    b"", b"nonsense", b"[]", b'{"recording": "../x", "speed": 1}',
    b'{"recording": "r-odd", "speed": 3}', b'{"recording": "r-odd", "speed": 1, "path": "x"}',
])  # fmt: skip
def test_the_process_refuses_any_other_first_line(shelf, line):
    done = subprocess.run(shelf.command(), input=line + b"\n", capture_output=True, cwd=HERE,  # noqa: S603
                          timeout=30, check=False)  # fmt: skip
    assert json.loads(done.stdout) == {"error": "invalid_input"}


@pytest.mark.parametrize("line", [
    "x", "[]", '{"do": "fly"}', '{"do": "speed", "value": 3}', '{"do": "to", "value": "9"}',
    '{"do": "to", "value": NaN}',
])  # fmt: skip
def test_the_process_ignores_a_command_it_does_not_know(line):
    assert worker.command(line) is None


# --------------------------------------------------------------------------- the runtime
BEAT = ('print(json.dumps({"clock": {"at": 1.0, "state": state, "speed": 1, "to": None, '
        '"done": n}}), flush=True)')  # fmt: skip
QUIET = f"""
import json, sys
sys.stdin.readline(); state = "playing"; n = 0
print('{{"opened": {{}}}}', flush=True); {BEAT}
for line in sys.stdin:
    asked = json.loads(line); n = asked["n"]
    state = {{"play": "playing", "pause": "paused"}}.get(asked["do"], state); {BEAT}
"""


def test_one_playback_at_a_time_and_only_its_owner_steers_it(shelf):
    replays = runtime(shelf, [sys.executable, "-c", QUIET])
    assert replays.control({"do": "pause"}, "a") == (409, {"error": "nothing_running"})
    assert replays.start(ASK, "a")[0] == 202
    until(replays, lambda v: v["state"] == "playing")
    assert replays.start(ASK, "b") == (409, {"error": "replay_busy"})
    _, other = replays.view("b")
    assert (other["busy"], other["replay"]) == (True, None)
    for command in ({"do": "pause"}, {"do": "stop"}, {"do": "to", "value": 50}):
        assert replays.control(command, "b") == (409, {"error": "nothing_running"})
    assert look(replays)["state"] == "playing"
    assert replays.control({"do": "stop"}, "a") == (200, {"state": "stopped"})
    assert replays.replays["a"].process.poll() is not None
    assert replays.start(ASK, "b")[0] == 202
    replays.close()


@pytest.mark.parametrize("body", [
    None, [], {}, {"recording": "../r-odd"}, {"recording": ["r-odd"]}, {"recording": "r-odd.pcap"},
    ASK | {"speed": 3}, ASK | {"speed": True}, ASK | {"speed": "1"}, ASK | {"path": "C:/x"},
    ASK | {"model": "m-one"},
])  # fmt: skip
def test_a_start_names_a_recording_and_a_speed_and_nothing_else(shelf, body):
    replays = runtime(shelf)
    assert replays.start(body, "a") == (422, {"error": "invalid_input"})
    assert replays.replays == {}


@pytest.mark.parametrize("body", [
    None, [], {}, {"do": "fly"}, {"do": ["play"]}, {"do": "play", "value": 1}, {"do": "speed"},
    {"do": "speed", "value": 3}, {"do": "speed", "value": 1.0}, {"do": "to", "value": -1},
    {"do": "to", "value": END + 1}, {"do": "to", "value": 10**9}, {"do": "to", "value": "50"},
    {"do": "to", "value": True},
])  # fmt: skip
def test_a_wrong_command_is_refused(shelf, body):
    replays = runtime(shelf, [sys.executable, "-c", QUIET])
    replays.start(ASK, "a")
    assert replays.control(body, "a") == (422, {"error": "invalid_input"})
    replays.close()


def test_missing_and_changed_files(shelf, raw_models):
    broken = shelf.put("models", "m-two", raw_models["m-two"][1], family="isolation_forest")
    broken.write_bytes(raw_models["m-two"][1][:-3] + b"9}}")
    replays = runtime(shelf)
    replays.start(ASK, "a")
    replays.control({"do": "to", "value": END}, "a")
    view = ended(replays)  # the other model and the rules went on
    assert view["state"] == "completed"
    assert view["models"]["m-two"]["error"] == "file_changed"
    assert view["models"]["m-two"]["scored"] == 0
    assert view["models"]["m-one"]["scored"] > 50
    recording = shelf.put("recordings", "r-noise", b"not a capture", host=HOST, packets=1,
                          seconds=END)  # fmt: skip
    replays.start({"recording": "r-noise"}, "a")
    view = ended(replays)
    assert (view["state"], view["reason"]) == ("failed", "recording_unreadable")
    recording.unlink()
    assert replays.start({"recording": "r-noise"}, "a") == (409, {"error": "not_prepared"})


@pytest.mark.parametrize(("code", "why"), [
    ("print('nonsense')", "worker_failed"),
    ("print('{\"error\": \"C:/secret\"}')", "worker_failed"),
    ("print('{\"end\": 5}')", "worker_failed"), ("print('[1]')", "worker_failed"),
    ("print('{\"clock\": {\"at\": 1, \"state\": \"flying\", \"speed\": 1, \"to\": null}}')",
     "worker_failed"),
    ("import sys; sys.exit(3)", "worker_failed"), ("x = bytearray(900 * 2**20)", "worker_failed"),
    ("print('x' * 400_000)", "worker_failed"),
])  # fmt: skip
def test_a_process_that_misbehaves_ends_as_a_failed_playback(shelf, code, why):
    replays = runtime(shelf, [sys.executable, "-c", code])
    replays.start(ASK, "a")
    view = ended(replays)
    assert (view["state"], view["reason"]) == ("failed", why)
    assert replays.start(ASK, "a")[0] == 202  # and the next one may start
    replays.close()


@pytest.mark.parametrize(("limit", "why"), [("total", "time_limit"), ("paused", "paused_too_long"),
                                            ("silent", "worker_silent")])  # fmt: skip
def test_nothing_runs_for_ever(shelf, limit, why):
    replays = runtime(shelf, [sys.executable, "-c", QUIET], **{limit: 1.5})
    replays.start(ASK, "a")
    until(replays, lambda v: v["state"] == "playing")
    if limit == "paused":
        assert replays.control({"do": "pause"}, "a")[1]["state"] == "paused"
    view = ended(replays, seconds=20)
    assert (view["state"], view["reason"]) == ("failed", why)


def test_a_killed_process_is_told_and_the_next_one_starts(shelf):
    replays = runtime(shelf)
    replays.start(ASK, "a")
    until(replays, lambda v: v["at"] > 25)
    replays.replays["a"].process.kill()
    view = ended(replays)
    assert (view["state"], view["reason"]) == ("failed", "worker_failed")
    assert view["windows"]  # what had been calculated stays readable
    assert replays.start(ASK, "a")[0] == 202
    until(replays, lambda v: v["state"] == "playing")
    replays.close()


def test_sign_out_and_closing_end_the_process_and_forget_it(shelf):
    replays = runtime(shelf, [sys.executable, "-c", QUIET])
    for end in (lambda: replays.signed_out(lambda token: token != "a"), replays.close):  # noqa: S105
        replays.start(ASK, "a")
        until(replays, lambda v: v["state"] == "playing")
        process = replays.replays["a"].process
        end()
        assert process.wait(10) is not None
        assert look(replays) is None
    assert replays.start(ASK, "a") == (503, {"error": "closing"})


def test_a_sign_out_and_the_guard_never_wait_for_each_other(shelf):
    replays = runtime(shelf)
    replays.replays["a"] = ai_replay_run.Replay("r-odd", 1)
    assert stays_free(replays)


def test_from_the_beginning_again_and_again_leaves_nothing_behind(shelf):
    """Each start replaces the one before: one process, one playback, no thread and no job more."""
    replays = runtime(shelf, [sys.executable, "-c", QUIET])
    replays.start(ASK, "a")
    until(replays, lambda v: v["state"] == "playing")
    threads, processes, names = threading.active_count(), [], set()
    for _ in range(25):
        processes.append(replays.replays["a"].process)
        assert replays.start(ASK, "a")[0] == 202
        view = until(replays, lambda v: v["state"] == "playing")
        names.add(view["id"])
        assert view["windows"] == []
    assert len(names) == 25
    assert all(p.poll() is not None and p.stdin.closed and p.stdout.closed for p in processes)
    assert len(replays.replays) == 1
    time.sleep(0.3)
    assert threading.active_count() <= threads + 1
    replays.close()


def test_a_restart_that_is_refused_ends_nothing(shelf):
    replays = runtime(shelf, [sys.executable, "-c", QUIET])
    replays.start(ASK, "a")
    begun = until(replays, lambda v: v["state"] == "playing")

    def full(memory):
        raise ValueError("resource_pressure")

    replays.reserve = full
    assert replays.start(ASK, "a") == (503, {"error": "resource_pressure"})
    view = look(replays)
    assert (view["id"], view["state"]) == (begun["id"], "playing")
    replays.close()


def test_a_restart_begins_empty_and_ends_with_the_same_numbers(shelf):
    replays, answers = runtime(shelf), []
    for _ in range(2):
        replays.start(ASK, "a")
        replays.control({"do": "to", "value": END}, "a")
        until(replays, lambda v: v["state"] != "opening") if not answers else None
        answers.append(ended(replays)["windows"])
    assert answers[0] == answers[1]
    assert len(answers[0]) == END // 10


def test_a_trial_and_a_playback_leave_each_other_their_memory(shelf):
    asked = []
    trials, replays = None, None
    for_trials, for_replays = ai_replay_run.beside(asked.append, lambda: trials, lambda: replays)
    slow = [sys.executable, "-c", "import sys, time; sys.stdin.readline(); time.sleep(60)"]
    trials = ai_trial_run.TrialRuntime(for_trials, command=slow)
    replays = ai_replay_run.ReplayRuntime(for_replays, command=[sys.executable, "-c", QUIET])
    trials.start({"model": "m-one", "recording": "r-odd"}, "a")
    replays.start(ASK, "a")
    trials.cancel("a")
    assert asked[0] == ai_trial_run.MEMORY_MIB  # nothing ran beside it
    assert 0 < asked[1] - ai_replay_run.MEMORY_MIB <= ai_trial_run.MEMORY_MIB
    trials.close()
    replays.close()

    def full(memory):
        raise ValueError("resource_pressure")

    refused = ai_replay_run.ReplayRuntime(full, command=shelf.command())
    assert refused.start(ASK, "a") == (503, {"error": "resource_pressure"})
    assert refused.replays == {}


# --------------------------------------------------------------------------- the server
def state(srv):
    return (srv.ids.summary(), len(srv.ids.alerts), srv.capture.status()["state"],
            srv.shadow.status()["state"], len(srv.soc.incidents_by_id))  # fmt: skip


def test_the_api_keeps_sessions_roles_and_live_state_apart(shelf, server):  # noqa: F811
    srv, req, login, *_ = server
    srv.replays.command = shelf.command()
    srv.replays.reserve = lambda memory: None  # not what else this computer does just now
    assert req("GET", PATH)[0] == 401
    admin, csrf = login("admin")
    analyst, analyst_csrf = login("analyst")
    before = state(srv)
    for _ in range(3):
        code, view, _ = req("GET", PATH, cookie=analyst)
        assert (code, view["replay"], view["busy"]) == (200, None, False)  # reading starts nothing
    assert "host" not in json.dumps(view)
    assert req("POST", START, ASK, analyst)[0] == 403  # CSRF missing
    assert req("POST", START, ASK, analyst, analyst_csrf, origin="https://evil.example")[0] == 403
    for bad in ({}, ASK | {"path": "C:/x"}, {"recording": "../r"}):
        assert req("POST", START, bad, analyst, analyst_csrf)[0] == 422
    assert srv.replays.replays == {}
    assert req("POST", START, ASK, analyst, analyst_csrf)[0] == 202
    assert req("POST", CONTROL, {"do": "pause"}, analyst)[0] == 403
    assert req("POST", CONTROL, {"do": "to", "value": END}, analyst, analyst_csrf)[0] == 200
    assert req("POST", CONTROL, {"do": "stop"}, admin, csrf)[0] == 409  # not somebody else's
    assert req("POST", START, ASK, admin, csrf)[1]["error"] in ("replay_busy",)
    mine = ended(srv.replays, analyst)
    code, view, _ = req("GET", PATH + f"?replay={mine['id']}&after=80", cookie=analyst)
    assert (view["replay"]["state"], len(view["replay"]["windows"])) == (
        "completed",
        END // 10 - 80,
    )
    assert req("GET", PATH + "?after=x", cookie=analyst)[0] == 422
    assert req("GET", PATH, cookie=admin)[1]["replay"] is None  # another sign-in sees none of it
    assert view["replay"]["models"]["m-one"]["marked"] > 0
    assert state(srv) == before
    assert ai_shadow_models.PINNED_MODELS == {}
    seen = {(e["action"], e["outcome"]) for e in srv.soc.audit_entries if "replay" in e["action"]}
    assert {("ml.replay_start", "success"), ("ml.replay_start", "denied"),
            ("ml.replay_to", "success"), ("ml.replay_stop", "denied")} <= seen  # fmt: skip
    assert req("POST", "/api/v1/auth/logout", {}, analyst, analyst_csrf)[0] == 204
    assert srv.replays.replays == {}


def test_sign_out_stops_a_running_one_and_a_tablet_only_looks(shelf, server):  # noqa: F811
    srv, req, login, *_ = server
    srv.replays.command = shelf.command()
    srv.replays.reserve = lambda memory: None  # not what else this computer does just now
    admin, csrf = login("admin")
    analyst, analyst_csrf = login("analyst")
    assert req("POST", START, ASK, analyst, analyst_csrf)[0] == 202
    until(srv.replays, lambda v: v["state"] == "playing", analyst)
    process = srv.replays.replays[analyst].process
    assert req("POST", "/api/v1/auth/logout", {}, analyst, analyst_csrf)[0] == 204
    assert process.wait(10) is not None
    assert srv.replays.replays == {}
    with srv.lock:
        srv.sessions[admin][1]["device"] = "tablet-1"
    for path, body in ((START, ASK), (CONTROL, {"do": "play"})):
        code, answer, _ = req("POST", path, body, admin, csrf)
        assert (code, answer["error"]) == (403, "computer_only")


# --------------------------------------------------------------------------- the real files
@pytest.mark.parametrize("recording", list(catalog.RECORDINGS))
def test_every_real_model_and_recording_equals_the_trial(recording):
    sample = catalog.RECORDINGS[recording]
    known = [("models", m) for m in catalog.MODELS.values()] + [("recordings", sample)]
    if not all(catalog.present(kind, item) for kind, item in known):
        pytest.skip("the pinned files are not on this computer")
    chance = random.Random(recording)  # noqa: S311 - chooses clicks
    commands = [(5, "speed", 10), (30, "to", chance.randrange(500, 900)), (40, "pause", None),
                (60, "speed", 2), (90, "play", None), (120, "speed", 10),
                (150, "to", chance.randrange(1500, 2400))]  # fmt: skip
    done, told, _ = played(recording, commands)
    assert done.refused == {}
    for model in catalog.MODELS:
        assert done.answer(model) == plain(model, recording)
    said = json.dumps([m for _, m in told])
    assert sample["host"] not in said
    assert max(len(json.dumps(m)) for _, m in told) < ai_replay_run.MAX_LINE / 4
    assert sample["seconds"] - 100 <= done.end <= sample["seconds"]
