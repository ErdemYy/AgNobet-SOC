"""MASTER-14D. The recorded playback for signed-in people: one limited process at a time.

A person starts it and steers it (play, pause, speed, jump forward, stop). What the process tells is
kept in memory for the sign-in that started it, and goes when that sign-in ends, when it starts
another playback and when the application closes. As ``ai_trial_run``, this module knows no alert,
incident, capture or shadow object, so a playback cannot reach the live path."""

import contextlib
import json
import os
import secrets
import subprocess
import sys
import threading
import time
from collections import Counter

import ai_trial_catalog as catalog
import least_privilege
from ai_replay import SPEEDS
from ai_trial import WINDOW, middle
from ai_trial_run import REASONS as TRIAL_REASONS
from ai_trial_run import RUNNING as TRIAL_RUNNING
from capture import OPTIONS
from windows_job import API, assign, create, peak_bytes

SCHEMA = "agnobet-replay-v1"
MEMORY_MIB = 160  # three times the 49 MiB that the largest of the five recordings took
TOTAL, PAUSED, SILENT = 2 * 3600, 30 * 60, 60  # seconds: a whole playback, one pause, no word
MAX_LINE = 256 * 1024
ANSWER = 2.0  # seconds to wait until the process has taken a command
ALIVE = ("opening", "playing", "paused", "computing")
REASONS = TRIAL_REASONS | {"paused_too_long", "time_limit", "worker_silent"}
COMMANDS = {"play": False, "pause": False, "stop": False, "speed": True, "to": True}
CURSOR = 100_000


def owed(item, memory):
    """MiB that a running process may still take of what was reserved for it."""
    if item is None:
        return 0
    with item.lock:
        peak = peak_bytes(item.job) if item.job else None
    return max(0, memory - round((peak or 0) / 2**20))


class Replay:
    """What one playback has told so far. Bounded by the ten-second windows of its recording."""

    def __init__(self, recording, speed):
        self.id, self.recording = secrets.token_hex(8), recording
        self.sample = catalog.RECORDINGS[recording]
        self.seconds = self.sample["seconds"]
        self.most = self.seconds // WINDOW + 2
        self.state, self.reason = "opening", None
        self.clock = {"at": 0.0, "speed": speed, "to": None}
        self.models, self.windows, self.present = {}, [], None
        self.periods = {}  # model -> [(number of windows when it last changed, period)]
        self.beside, self.rules = {}, None
        self.spent, self.costs = [], {}
        self.begun = self.heard = time.monotonic()
        self.paused = self.ended = self.peak = None
        self.sent = self.taken = 0
        self.process = self.job = self.stopped = None
        self.lock = threading.RLock()
        self.news = threading.Condition(self.lock)
        self.over = threading.Event()

    # ------------------------------------------------------------------------------- the end
    def stop(self, why):
        with self.lock:
            if self.state not in ALIVE:
                return False
            self.stopped = self.stopped or why
            self._end()
            return True

    def _end(self):
        """Closing the job ends the process and everything it could have started."""
        job, self.job = self.job, None
        if job is not None:
            API.CloseHandle(job)

    # ------------------------------------------------------------------------------- what is told
    def take(self, message):
        """One message of the process. True when it was the last one."""
        with self.news:
            self.heard = time.monotonic()
            [(kind, value)] = message.items()
            if kind == "clock":
                self._clock(value)
            elif kind == "opened":
                self.models = {n: value[n] for n in catalog.MODELS if n in value}
                for name in self.models:
                    self.periods[name], self.costs[name] = [], []
            elif kind == "window":
                self._window(value)
            elif kind == "rules":
                self.rules = value
            elif kind == "beside":
                self.beside[value.pop("model")] = value
            elif kind == "failed":
                self.models[value["model"]] |= {"error": self._code(value["error"])}
            elif kind == "end":
                self.seconds = int(value["seconds"])
                self.clock |= {"at": float(self.seconds), "to": None}
                return True
            elif kind == "error":
                self.reason = self._code(value)
                return True
            elif kind != "stopped":
                raise ValueError
            return False

    @staticmethod
    def _code(value):
        return value if value in REASONS else "worker_failed"

    def _clock(self, value):
        self.clock = {"at": float(value["at"]), "speed": value["speed"], "to": value["to"]}
        state = value["state"]
        if state not in ALIVE:
            raise ValueError
        if state != "paused":
            self.paused = None
        elif self.paused is None:
            self.paused = time.monotonic()
        self.state = state
        self.taken = int(value["done"])
        self.news.notify_all()

    def _window(self, value):
        if len(self.windows) >= self.most:
            raise ValueError
        models = value["models"]
        self.present = {"at": value["at"], "models": models}
        self.windows.append({
            "at": value["at"], "packets": value["packets"], "unusable": value["unusable"],
            "models": {n: {k: m[k] for k in ("score", "reason", "over")}
                       for n, m in models.items()},
        })  # fmt: skip
        self.spent.append(value["ms"])
        for name, told in models.items():
            self.costs[name].append(told["ms"])
        for mark in value["marks"]:
            self.periods[mark["model"]][mark["n"] :] = [(len(self.windows), mark["period"])]
        self.peak = peak_bytes(self.job) if self.job else self.peak

    # ------------------------------------------------------------------------------- the commands
    def send(self, what, value):
        with self.news:
            if self.state not in ALIVE or self.process is None or self.stopped:
                return 409, {"error": "nothing_running"}
            if what == "to" and value <= self.clock["at"]:
                return 409, {"error": "only_forward"}
            if self.sent - self.taken > 20:
                return 409, {"error": "replay_busy"}
            self.sent += 1
            line = json.dumps({"do": what, "value": value, "n": self.sent}).encode() + b"\n"
            try:
                self.process.stdin.write(line)
                self.process.stdin.flush()
            except (OSError, ValueError):
                return 409, {"error": "nothing_running"}
            number = self.sent
            self.news.wait_for(lambda: self.taken >= number or self.state not in ALIVE, ANSWER)
            return 200, {"state": self.state, "at": self.clock["at"], "speed": self.clock["speed"]}

    # ------------------------------------------------------------------------------- for the page
    def view(self, after):
        """Everything small, and of what grows only what came after ``after`` windows."""
        with self.lock:
            return {
                "id": self.id, "recording": self.recording, "state": self.state,
                "reason": self.reason if self.state == "failed" else None,
                "seconds": self.seconds, **self.clock, "from": after, "next": len(self.windows),
                "windows": self.windows[after:],
                "models": {name: self._model(name, after) for name in self.models},
                "now": self.present, "rules": self.rules,
                "quality": {
                    "windows": len(self.windows),
                    "usable": sum(w["unusable"] is None for w in self.windows),
                    "unusable": dict(Counter(
                        w["unusable"] for w in self.windows if w["unusable"] is not None)),
                    "packets": sum(w["packets"] for w in self.windows),
                },
                "timing": {
                    "windowMs": self._middle(self.spent),
                    "elapsed": round((self.ended or time.monotonic()) - self.begun, 1),
                    "peakMemoryMiB": round(self.peak / 2**20) if self.peak else None,
                },
            }  # fmt: skip

    @staticmethod
    def _middle(values):
        return {"p50": middle(values, 0.5), "p95": middle(values, 0.95)}

    def _model(self, name, after):
        points = [w["models"][name] for w in self.windows if name in w["models"]]
        periods = self.periods[name]
        return {
            "threshold": self.models[name].get("threshold"),
            "error": self.models[name].get("error"),
            "scored": sum(p["score"] is not None for p in points),
            "marked": sum(p["over"] for p in points),
            "periods": len(periods),
            "changed": [{"n": i} | p for i, (when, p) in enumerate(periods) if when > after],
            "comparison": self.beside.get(name), "scoreMs": self._middle(self.costs[name]),
        }  # fmt: skip


class ReplayRuntime:
    def __init__(self, reserve, *, command=None, memory=MEMORY_MIB, total=TOTAL, paused=PAUSED,
                 silent=SILENT):  # fmt: skip
        self.reserve, self.memory = reserve, memory
        self.total, self.paused, self.silent = total, paused, silent
        self.command = command or [sys.executable, "-B", str(catalog.ROOT / "ai_replay_worker.py")]
        self.lock = threading.Lock()
        self.replays = {}  # sign-in token -> its one playback
        self.closed = False

    # ------------------------------------------------------------------------------- the actions
    def start(self, body, token):
        """Also "from the beginning": this sign-in's own playback gives way to the new one."""
        if (
            not isinstance(body, dict)
            or set(body) not in ({"recording"}, {"recording", "speed"})
            or not isinstance(body["recording"], str)
            or body["recording"] not in catalog.RECORDINGS
            or not self._speed(body.get("speed", 1))
        ):
            return 422, {"error": "invalid_input"}
        with self.lock:
            if self.closed:
                return 503, {"error": "closing"}
            mine = self.replays.get(token)
            if any(r.state in ALIVE for r in self.replays.values() if r is not mine):
                return 409, {"error": "replay_busy"}
            if not catalog.present("recordings", catalog.RECORDINGS[body["recording"]]) or not any(
                catalog.present("models", m) for m in catalog.MODELS.values()
            ):
                return 409, {"error": "not_prepared"}
            running = mine if mine is not None and mine.state in ALIVE else None
            try:  # asked first: a start that is refused must not have ended what was playing
                self.reserve(owed(running, self.memory) if running else self.memory)
            except (OSError, ValueError):
                return 503, {"error": "resource_pressure"}
            if running and running.stop("stopped") and not running.over.wait(10):
                return 409, {"error": "replay_busy"}
            replay = self.replays[token] = Replay(body["recording"], body.get("speed", 1))
            for work in (self._drive, self._watch):
                threading.Thread(target=work, args=(replay,), name="replay", daemon=True).start()
        return 202, {"id": replay.id, "recording": replay.recording, "state": replay.state}

    @staticmethod
    def _speed(value):
        return type(value) is int and value in SPEEDS

    def control(self, body, token):
        if (
            not isinstance(body, dict)
            or not isinstance(body.get("do"), str)
            or body["do"] not in COMMANDS
            or set(body) != ({"do", "value"} if COMMANDS[body["do"]] else {"do"})
        ):
            return 422, {"error": "invalid_input"}
        what, value = body["do"], body.get("value")
        with self.lock:
            replay = self.replays.get(token)
        if what == "speed" and not self._speed(value):
            return 422, {"error": "invalid_input"}
        if what == "to" and (type(value) is not int or not 0 <= value <= CURSOR):
            return 422, {"error": "invalid_input"}
        if replay is None:
            return 409, {"error": "nothing_running"}
        if what == "to" and value > replay.seconds:
            return 422, {"error": "invalid_input"}
        if what != "stop":
            return replay.send(what, value)
        if not replay.stop("stopped"):
            return 409, {"error": "nothing_running"}
        replay.over.wait(10)
        return 200, {"state": replay.state}

    def running(self):
        """The playback that runs now, whoever it belongs to. Asked while a trial is being started,
        so without this lock: two starts would otherwise wait for each other."""
        return next((r for r in list(self.replays.values()) if r.state in ALIVE), None)

    def shed(self):
        """Memory is running out: a running playback gives way."""
        for replay in list(self.replays.values()):
            replay.stop("resource_pressure")

    def signed_out(self, alive):
        """As in ``ai_trial_run``: ``alive`` takes the server's lock, so it is asked without this
        one and the two are never held in opposite order."""
        with self.lock:
            tokens = list(self.replays)
        ended = [token for token in tokens if not alive(token)]
        with self.lock:
            gone = [self.replays.pop(token) for token in ended if token in self.replays]
        for replay in gone:
            replay.stop("stopped")

    def close(self):
        self.closed = True
        self.signed_out(lambda token: False)

    def view(self, token, replay="", after="0"):
        """Reading starts nothing and shows nobody else's playback, only that one is running."""
        if not (after.isascii() and after.isdigit() and int(after[:7]) <= CURSOR):
            return 422, {"error": "invalid_input"}
        with self.lock:
            mine = self.replays.get(token)
            busy = any(r.state in ALIVE for r in self.replays.values() if r is not mine)
        told = None
        if mine is not None:  # a cursor of another playback means nothing here
            told = mine.view(min(int(after), len(mine.windows)) if replay == mine.id else 0)
        return 200, catalog.public() | {
            "schema": SCHEMA, "busy": busy, "replay": told, "speeds": list(SPEEDS),
            "limits": {"memoryMiB": self.memory, "seconds": self.total,
                       "pausedSeconds": self.paused, "atOnce": 1},
        }  # fmt: skip

    # ------------------------------------------------------------------------------- the process
    def _watch(self, replay):
        """Ends what nobody listens to any more: too long in all, paused too long, or silent."""
        every = min(1.0, self.total / 4, self.paused / 4, self.silent / 4)
        while not replay.over.wait(every):
            now = time.monotonic()
            with replay.lock:
                paused, heard = replay.paused, replay.heard
            if now - replay.begun > self.total:
                replay.stop("time_limit")
            elif paused is not None and now - paused > self.paused:
                replay.stop("paused_too_long")
            elif now - heard > self.silent:
                replay.stop("worker_silent")

    def _drive(self, replay):
        done, reason = False, None
        try:
            process = self._open(replay)
            while not done and (line := process.stdout.readline(MAX_LINE + 1)):
                if len(line) > MAX_LINE or not line.endswith(b"\n"):
                    raise ValueError
                done = replay.take(json.loads(line))
            reason = replay.reason if done else "worker_failed"
        except OSError:
            reason = "worker_start_failed" if replay.process is None else "worker_failed"
        except (ValueError, KeyError, TypeError, AttributeError):
            reason = "worker_failed"
        finally:
            self._finish(replay, reason)

    def _open(self, replay):
        env = os.environ | {"PYTHONDONTWRITEBYTECODE": "1", "OPENBLAS_NUM_THREADS": "1"}
        asked = {"recording": replay.recording, "speed": replay.clock["speed"]}
        with replay.lock:
            if replay.stopped:
                raise OSError
            replay.job = create(self.memory)
            process = least_privilege.Popen(
                self.command, cwd=catalog.ROOT, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                env=env, **(OPTIONS | {"stdin": subprocess.PIPE}),
            )  # fmt: skip
            replay.process = process
            assign(replay.job, int(process._handle))
            process.stdin.write(json.dumps(asked).encode() + b"\n")
            process.stdin.flush()
            return process

    @staticmethod
    def _finish(replay, reason):
        with replay.news:
            if replay.job:
                replay.peak = peak_bytes(replay.job) or replay.peak
            replay._end()
            process = replay.process
            if replay.stopped == "stopped":
                state, reason = "stopped", None
            elif replay.stopped:
                state, reason = "failed", replay.stopped
            else:
                state = "failed" if reason else "completed"
            replay.reason, replay.ended = reason, time.monotonic()
            replay.state = state  # last, as in the trials
            replay.news.notify_all()
        if process is not None:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=5)
            for pipe in (process.stdin, process.stdout):
                with contextlib.suppress(OSError):  # what was still to be written has no reader
                    pipe.close()
        replay.over.set()


def beside(reserve, trials, replays):
    """Two ``reserve`` functions that count what the other kind of analysis may still take. Each is
    called under its own runtime's lock and takes no other one."""

    def for_trials(memory):
        reserve(memory + owed(replays().running(), replays().memory))

    def for_replays(memory):
        every = list(trials().trials.values())
        running = next((t for t in every if t.state == TRIAL_RUNNING), None)
        reserve(memory + owed(running, trials().memory))

    return for_trials, for_replays
