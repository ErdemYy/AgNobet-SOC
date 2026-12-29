"""MASTER-13. Model trials for signed-in people: one limited process at a time, answers in memory.

A trial is started by a person and reads one pinned recording with one pinned model. It cannot
reach the live path: this module knows no alert, incident, capture or shadow object. An answer
belongs to the sign-in that asked for it and goes when that sign-in ends, when its owner stops it
or starts another one, and when the application closes."""

import json
import os
import secrets
import subprocess
import sys
import threading
import time

import ai_trial_catalog as catalog
import least_privilege
from capture import OPTIONS
from windows_job import API, assign, create, peak_bytes

SCHEMA = "agnobet-model-trials-v1"
MEMORY_MIB = 384
DEADLINE = 90  # seconds for one trial
MAX_LINE = 512 * 1024
RUNNING = "running"
# What may come back as a reason; anything else is told as a failed process.
REASONS = frozenset((
    "invalid_input", "not_prepared", "file_changed", "recording_unreadable",
    "recording_has_no_window", "out_of_memory", "worker_start_failed",
    "model_family_mismatch", "model_format_invalid", "model_structure_invalid",
    "feature_schema_mismatch", "input_contract_mismatch", "input_order_mismatch",
    "score_not_finite",
))  # fmt: skip


class Trial:
    def __init__(self, model, recording):
        self.id = secrets.token_hex(8)
        self.model, self.recording = model, recording
        self.state, self.reason, self.result = RUNNING, None, None
        self.packets = 0
        self.begun, self.ended = time.monotonic(), None
        self.process = self.job = None
        self.stopped = None  # why it was ended from outside: "cancelled" or "trial_timeout"
        self.lock = threading.Lock()

    def stop(self, why):
        with self.lock:
            if self.state != RUNNING:
                return False
            self.stopped = self.stopped or why
            self._end()
            return True

    def _end(self):
        """Closing the job ends the process and everything it could have started."""
        job, self.job = self.job, None
        if job is not None:
            API.CloseHandle(job)

    def view(self):
        whole = catalog.RECORDINGS[self.recording]["packets"]
        state = self.state  # read once and first; `_finish` writes it last
        return {
            "id": self.id, "model": self.model, "recording": self.recording, "state": state,
            "reason": self.reason if state == "failed" else None,
            "result": self.result if state == "completed" else None,
            "progress": round(min(1.0, self.packets / max(1, whole)), 3),
            "seconds": round((self.ended or time.monotonic()) - self.begun, 1),
        }  # fmt: skip


class TrialRuntime:
    def __init__(self, reserve, *, command=None, memory=MEMORY_MIB, deadline=DEADLINE):
        self.reserve, self.memory, self.deadline = reserve, memory, deadline
        self.command = command or [sys.executable, "-B", str(catalog.ROOT / "ai_trial_worker.py")]
        self.lock = threading.Lock()
        self.trials = {}  # sign-in token -> its one trial
        self.closed = False

    # ------------------------------------------------------------------------------- the actions
    def start(self, body, token):
        if (
            not isinstance(body, dict)
            or set(body) != {"model", "recording"}
            or not all(isinstance(v, str) for v in body.values())
            or body["model"] not in catalog.MODELS
            or body["recording"] not in catalog.RECORDINGS
        ):
            return 422, {"error": "invalid_input"}
        with self.lock:
            if self.closed:
                return 503, {"error": "closing"}
            if any(t.state == RUNNING for t in self.trials.values()):
                return 409, {"error": "trial_busy"}
            if not (
                catalog.present("models", catalog.MODELS[body["model"]])
                and catalog.present("recordings", catalog.RECORDINGS[body["recording"]])
            ):
                return 409, {"error": "not_prepared"}
            try:
                self.reserve(self.memory)
            except (OSError, ValueError):
                return 503, {"error": "resource_pressure"}
            trial = self.trials[token] = Trial(**body)
            threading.Thread(
                target=self._drive, args=(trial,), name="model-trial", daemon=True
            ).start()
        return 202, trial.view()

    def cancel(self, token):
        with self.lock:
            trial = self.trials.get(token)
        if trial is None or not trial.stop("cancelled"):
            return 409, {"error": "nothing_running"}
        return 200, {"stopping": True}

    def shed(self):
        """Memory is running out: a running trial gives way."""
        for trial in list(self.trials.values()):
            trial.stop("resource_pressure")

    def signed_out(self, alive):
        """``alive`` takes the server's lock, and a sign-out already holds that one when it comes
        here. So it is asked without this lock: the two are never held in opposite order."""
        with self.lock:
            tokens = list(self.trials)
        ended = [token for token in tokens if not alive(token)]
        with self.lock:
            gone = [self.trials.pop(token) for token in ended if token in self.trials]
        for trial in gone:
            trial.stop("cancelled")

    def close(self):
        self.closed = True
        self.signed_out(lambda token: False)

    def view(self, token):
        """Reading starts nothing and shows nobody else's trial, only that one is running."""
        with self.lock:
            mine = self.trials.get(token)
            busy = any(t.state == RUNNING for t in self.trials.values() if t is not mine)
        return catalog.public() | {
            "schema": SCHEMA, "busy": busy, "trial": mine.view() if mine else None,
            "limits": {"memoryMiB": self.memory, "seconds": self.deadline, "atOnce": 1},
        }  # fmt: skip

    # ------------------------------------------------------------------------------- the process
    def _drive(self, trial):
        reason, result = None, None
        timer = threading.Timer(self.deadline, trial.stop, args=("trial_timeout",))
        timer.daemon = True
        try:
            process = self._open(trial)
            timer.start()
            asked = {"model": trial.model, "recording": trial.recording}
            process.stdin.write(json.dumps(asked).encode() + b"\n")
            process.stdin.close()
            while line := process.stdout.readline(MAX_LINE + 1):
                if len(line) > MAX_LINE or not line.endswith(b"\n"):
                    break
                message = json.loads(line)
                if "packets" in message:
                    trial.packets = int(message["packets"])
                else:
                    result, reason = message.get("result"), message.get("error")
                    break
            if result is not None:
                peak = peak_bytes(trial.job) if trial.job else None
                result["timing"]["peakMemoryMiB"] = round(peak / 2**20) if peak else None
        except OSError:
            reason = "worker_start_failed" if trial.process is None else "worker_failed"
        except (ValueError, KeyError, TypeError):
            result, reason = None, "worker_failed"
        finally:
            timer.cancel()
            self._finish(trial, result, reason)

    def _open(self, trial):
        env = os.environ | {"PYTHONDONTWRITEBYTECODE": "1", "OPENBLAS_NUM_THREADS": "1"}
        with trial.lock:
            if trial.stopped:
                raise OSError
            trial.job = create(self.memory)
            trial.process = least_privilege.Popen(
                self.command, cwd=catalog.ROOT, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                env=env, **(OPTIONS | {"stdin": subprocess.PIPE}),
            )  # fmt: skip
            assign(trial.job, int(trial.process._handle))
            return trial.process

    @staticmethod
    def _finish(trial, result, reason):
        with trial.lock:
            trial._end()
            process = trial.process
            if trial.stopped == "cancelled":  # what was stopped shows no answer, even a late one
                state, result, reason = "cancelled", None, None
            elif result is not None:
                state = "completed"
            else:
                state = "failed"
                reason = trial.stopped or (reason if reason in REASONS else "worker_failed")
            trial.result, trial.reason, trial.ended = result, reason, time.monotonic()
            trial.state = state  # last: a reader without this lock never sees an end half told
        if process is not None:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=5)
            process.stdout.close()
