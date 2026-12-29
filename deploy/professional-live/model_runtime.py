"""A single lazily initialized Windows model process under a bounded job."""

from collections import deque
from datetime import UTC, datetime
import json
import os
from queue import Empty, Full, Queue
import subprocess
import sys
import threading
import time

from capture import OPTIONS
import least_privilege
from model_lab import ModelError, ROOT
from windows_job import API, assign, create

MEMORY_MIB = 256
DEADLINE = 7
IDLE_SECONDS = 20
STAGES = frozenset(("integrity", "dependencies", "load", "prediction", "explanation", "serialization"))


class RuntimeFailure(ValueError):
    def __init__(self, code, stage, detail=None):
        super().__init__(code)
        self.stage = stage
        self.detail = detail


def read_messages(pipe, queue):
    try:
        while line := pipe.readline(65537):
            if len(line) > 65536 or not line.endswith(b"\n"):
                break
            queue.put_nowait(line)
    except (OSError, ValueError, Full):
        pass
    finally:
        try:
            queue.put_nowait(None)
        except Full:
            # A full pipe queue is a protocol violation. The request deadline
            # still bounds the caller, which then discards this worker.
            pass


class ModelRuntime:
    def __init__(self):
        self.lock = threading.Lock()
        self.events = deque(maxlen=16)
        self.closed = False
        self.state = "cold"
        self.process = self.job = self.messages = None
        self.last_use = 0.0

    def record(self, status, stage, started, detail=None):
        self.events.append({"status": status, "stage": stage, "detail": detail,
                            "time": datetime.now(UTC).isoformat(),
                            "durationMs": round((time.monotonic() - started) * 1000, 1)})

    def status(self):
        return {"state": self.state, "memoryMiB": MEMORY_MIB, "deadlineSeconds": DEADLINE,
                "recent": list(self.events.copy())[-8:]}

    def _start(self):
        try:
            self.job = create(MEMORY_MIB)
        except OSError as exc:
            raise RuntimeFailure("model_job_failed", "job", exc.winerror if hasattr(exc, "winerror") else None) from exc
        try:
            options = OPTIONS | {"stdin": subprocess.PIPE}
            env = os.environ | {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
            self.process = least_privilege.Popen([sys.executable, "-B", str(ROOT / "model_worker.py")], cwd=ROOT,
                                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, **options)
        except OSError as exc:
            raise RuntimeFailure("model_spawn_failed", "spawn") from exc
        try:
            assign(self.job, int(self.process._handle))
        except OSError as exc:
            raise RuntimeFailure("model_job_failed", "assign") from exc
        self.messages = Queue(maxsize=16)
        threading.Thread(target=read_messages, args=(self.process.stdout, self.messages), daemon=True).start()

    def _discard(self) -> None:
        process, job = self.process, self.job
        self.process = self.job = self.messages = None
        if job is not None:
            API.CloseHandle(job)
        if process is not None:
            try:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=2)
            finally:
                try:
                    process.stdin.close()
                finally:
                    process.stdout.close()

    def expire_idle(self):
        if self.lock.acquire(blocking=False):
            try:
                if self.process is not None and time.monotonic() - self.last_use >= IDLE_SECONDS:
                    self._discard()
                    self.state = "cold"
            finally:
                self.lock.release()

    def release(self):
        """Gives the memory of a model back that nobody is using; a running one ends by itself."""
        if self.lock.acquire(blocking=False):
            try:
                if self.process is not None:
                    self._discard()
                    self.state = "cold"
            finally:
                self.lock.release()

    def close(self) -> None:
        self.closed = True
        with self.lock:
            self._discard()
            self.state = "closed"

    def run(self, body, reserve):
        if not self.lock.acquire(blocking=False):
            raise ModelError("model_busy")
        try:
            started = time.monotonic()
            stage = "admission"
            if self.closed:
                raise RuntimeFailure("model_closed", stage)
            warm = self.process is not None and self.process.poll() is None
            try:
                reserve(0 if warm else MEMORY_MIB)
            except (OSError, ValueError) as exc:
                self.record("model_resource_pressure", stage, started)
                if warm:
                    self._discard()
                self.state = "cold"
                raise RuntimeFailure("model_resource_pressure", stage) from exc
            try:
                self.state = "running"
                if not warm:
                    self._discard()
                    self._start()
                stage = "request"
                self.process.stdin.write(json.dumps(body).encode("utf-8") + b"\n")
                self.process.stdin.flush()
                for _ in range(len(STAGES) + 1):
                    raw = self.messages.get(timeout=max(0, DEADLINE - (time.monotonic() - started)))
                    if raw is None:
                        raise RuntimeFailure("model_worker_exit", stage, self.process.poll())
                    message = json.loads(raw)
                    next_stage = message.get("stage")
                    if next_stage in STAGES:
                        stage = next_stage
                    elif "error" in message:
                        raise RuntimeFailure(message["error"], message.get("failedStage", stage))
                    elif isinstance(message.get("result"), dict):
                        result = message["result"]
                        self.state = "ready"
                        self.last_use = time.monotonic()
                        self.record("completed", stage, started)
                        return result | {"inferenceStatus": "completed", "workerMs": round((self.last_use - started) * 1000, 1)}
                raise RuntimeFailure("model_protocol_error", stage)
            except Empty as exc:
                failure = RuntimeFailure("model_timeout", stage)
                raise self._failed(failure, started) from exc
            except RuntimeFailure as exc:
                raise self._failed(exc, started)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                failure = RuntimeFailure("model_protocol_error", stage)
                raise self._failed(failure, started) from exc
        finally:
            self.lock.release()

    def _failed(self, failure, started):
        self.record(str(failure), failure.stage, started, failure.detail)
        self.state = "failed"
        self._discard()
        return failure
