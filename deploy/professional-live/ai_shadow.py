"""AI-03. The shadow path beside V1: capture -> bounded queue -> own process -> own store ->
read-only view.

Off until an administrator turns it on, and off again when that administrator's sign-in ends or the
product restarts. The capture thread only copies a few header numbers under session-keyed address
masks into a queue; it never waits, and when the queue is full the shadow work is dropped and
counted, never V1's. Results live in memory, belong to one capture session and are read by nothing
except ``status``: no alert, incident, severity, notification or action."""

import contextlib
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from collections import Counter, deque
from datetime import UTC, datetime

import ai_shadow_worker as wire
import least_privilege
from capture import OPTIONS
from windows_job import API, assign, create

SCHEMA = "agnobet-shadow-v1"
# The extractor's measured worst case with full tables is 381 MiB, which ends the process.
MEMORY_MIB = 384
QUEUE_ITEMS = 20_000  # about 1 MiB; more than one second at the capture's own packet limit
BATCH = 512
DEADLINE = 7.0  # longest wait for one answer; then the process is ended and the capture goes on
START_DEADLINE = 15.0
DRAIN_SECONDS = 10.0  # after the capture ended
KEEP_ROWS = 360
SHOWN_ROWS = 20
CLOCK_STEP = 5.0  # packet time and this computer's steady clock may part by this much
MASKS = 65_536
GRACE = 3.0  # the extractor waits this long for answers after a window
LATE_MS = 30_000
SCAN_DETECTOR = "portscan_behavior"
CODES = {name: code for code, name in wire.NAMES.items()}


class ShadowError(ValueError):
    pass


def permute(key, packed):
    """A keyed one-to-one mapping of addresses of one length (four Feistel rounds). Two addresses
    never share a mask, which a shortened hash could not promise, and without the session's key a
    mask says nothing."""
    half = len(packed) // 2
    left, right = packed[:half], packed[half:]
    for i in range(4):
        pad = hashlib.blake2b(bytes((i, len(packed))) + right, key=key, digest_size=half).digest()
        left, right = right, bytes(a ^ b for a, b in zip(left, pad, strict=True))
    return left + right


def share(values, q):
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(q * len(ordered)))], 3) if ordered else None


class ShadowSession:
    """One capture session. ``offer`` runs on the capture thread; everything else on threads of its
    own."""

    def __init__(
        self,
        session,
        origin,
        addresses,
        *,
        command,
        reserve,
        memory=MEMORY_MIB,
        clock=time.monotonic,
    ):
        self.session, self.origin, self.command, self.reserve = session, origin, command, reserve
        self.memory, self.clock = memory, clock
        self.key = os.urandom(32)
        self.masks = {4: {}, 6: {}}
        self.local = {ip.version: set() for ip in addresses} | {4: set(), 6: set()}
        for ip in addresses:
            self.local[ip.version].add(int(ip))
        self.scope = [permute(self.key, ip.packed).hex() for ip in addresses]
        self.queue, self.high, self.full = deque(), 0, False
        self.lost, self.pending = (
            0,
            None,
        )  # observations not handed over since the last gap mark, and why
        self.skipped, self.gaps = Counter(), Counter()
        self.offered = self.taken = 0
        self.drift = None  # packet time minus steady time
        self.wake, self.ended, self.cancelled = (
            threading.Event(),
            threading.Event(),
            threading.Event(),
        )
        self.lock = threading.Lock()  # results only; the capture thread never takes it
        self.state, self.reason, self.about = "starting", None, None
        self.rows, self.counts = deque(maxlen=KEEP_ROWS), Counter()
        self.reasons, self.missing = Counter(), Counter()
        self.evaluation_ms, self.latency_ms = deque(maxlen=KEEP_ROWS), deque(maxlen=KEEP_ROWS)
        self.started_at = datetime.now(UTC)
        self.process = self.job = None
        self.answer = threading.Condition()
        self.answers = deque()
        self.busy_since = None
        self.driver = threading.Thread(target=self._drive, name="shadow-driver", daemon=True)
        self.guard = threading.Thread(target=self._watch, name="shadow-guard", daemon=True)

    # ------------------------------------------------------------------ the capture thread
    def offer(self, stamp, now, frame, row):
        """One record as the sensor decoded it. Never waits, never raises."""
        try:
            if (
                self.ended.is_set()
                or self.cancelled.is_set()
                or self.state in ("failed", "stopped")
            ):
                return
            self.offered += 1
            drift = stamp - now
            if self.drift is None:
                self.drift = drift
            elif abs(drift - self.drift) > CLOCK_STEP:
                self.drift, self.pending = drift, "time_inconsistent"
                self.lost += 1
            if len(self.queue) >= (QUEUE_ITEMS // 2 if self.full else QUEUE_ITEMS):
                self.full, self.pending = True, "queue_full"
                self.lost += 1
                self.skipped["queue_full"] += 1
                return
            self.full = False
            if self.pending is not None:
                self.queue.append((self.lost, self.pending))
                self.lost, self.pending = 0, None
            self.queue.append(self._item(stamp, frame, row))
            self.taken += 1
            self.high = max(self.high, len(self.queue))
        except Exception:  # whatever happens here is the shadow's problem, never the capture's
            self.lost, self.pending = self.lost + 1, "observation_error"
            self.skipped["observation_error"] += 1

    def _item(self, stamp, frame, row):
        if row is None:
            unreadable = len(frame) >= 14 and frame[12:14] in (b"\x08\x00", b"\x86\xdd")
            return wire.ITEM.pack(
                stamp,
                0,
                0,
                0,
                0,
                0,
                wire.NO_HEADER | (wire.UNREADABLE if unreadable else 0),
                b"",
                b"",
            )
        src, dst, sport, dport, proto, size, flags, _, whole = row
        a, b, version = int(src), int(dst), src.version
        local = self.local[version]
        if a not in local and b not in local:
            return wire.ITEM.pack(stamp, 0, 0, 0, 0, 0, wire.OUTSIDE, b"", b"")
        marks = wire.V6 if version == 6 else 0
        if sport is not None and dport is not None:
            marks |= wire.PORTS
        if size is not None:
            marks |= wire.SIZE
        if flags is not None:
            marks |= wire.FLAGS
        if whole:
            marks |= wire.WHOLE
        code = CODES.get(proto)
        return wire.ITEM.pack(
            stamp,
            size or 0,
            sport or 0,
            dport or 0,
            int(proto[3:]) if code is None else code,
            flags or 0,
            marks,
            self._mask(version, a, src),
            self._mask(version, b, dst),
        )

    def _mask(self, version, number, address):
        known = self.masks[version]
        mask = known.get(number)
        if mask is None:
            if len(known) >= MASKS:
                known.clear()  # the mapping is computed, so a forgotten entry comes back the same
            mask = known[number] = permute(self.key, address.packed)
        return mask

    # ------------------------------------------------------------------ life cycle
    def start(self):
        self.driver.start()
        self.guard.start()

    def finish(self):
        """The capture ended: what is queued may still be judged, for a bounded time."""
        self.ended.set()
        self.wake.set()

    def cancel(self):
        """The right to these results ended: nothing queued or late counts any more."""
        self.cancelled.set()
        self.ended.set()
        self.wake.set()
        self._kill()

    def join(self, timeout=5):
        for thread in (self.driver, self.guard):
            if thread.is_alive() and thread is not threading.current_thread():
                thread.join(timeout)

    def _kill(self):
        process = self.process
        if process is not None:
            with contextlib.suppress(OSError):
                process.kill()
        with self.answer:
            self.answer.notify_all()

    def _watch(self):
        """A process that stops answering is ended here, also while the driver is blocked writing to
        it."""
        while self.driver.is_alive():
            since = self.busy_since
            if since is not None and self.clock() - since[0] > since[1]:
                self.busy_since = None
                self._fail("worker_timeout")
                self._kill()
            self.driver.join(0.25)

    def _fail(self, code):
        with self.lock:
            if self.state not in ("failed", "stopped"):
                self.state, self.reason = "failed", code

    def _drive(self):
        try:
            self._open()
            self._send(b"S", json.dumps({"scope": self.scope}).encode(), START_DEADLINE)
            with self.lock:
                self.state = "running"
            closing = None
            while not self.cancelled.is_set():
                if not self.queue:
                    if self.ended.is_set():
                        break
                    self.wake.wait(0.1)
                    continue
                if self.ended.is_set():
                    closing = closing or self.clock() + DRAIN_SECONDS
                    if self.clock() > closing:
                        left = len(self.queue)
                        self.queue.clear()
                        self.skipped["not_judged_before_close"] += left
                        self._send(b"G", left.to_bytes(4, "little"))
                        break
                self._batch()
            if not self.cancelled.is_set():
                self._send(b"F", b"")
                with self.lock:
                    self.state = "finished"
        except ShadowError as exc:
            self._fail(str(exc))
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            self._fail("worker_exit")
        finally:
            if self.cancelled.is_set():
                with self.lock:
                    self.state, self.reason = "stopped", self.reason
            self.skipped["not_judged_after_failure"] += len(self.queue)
            self.queue.clear()
            self.masks[4].clear()
            self.masks[6].clear()
            self._close()

    def _batch(self):
        items = []
        while self.queue and len(items) < BATCH:
            item = self.queue.popleft()
            if isinstance(item, tuple):
                if items:
                    self._send(b"P", b"".join(items))
                    items = []
                self.gaps[item[1]] += 1
                self._send(b"G", min(item[0], 2**32 - 1).to_bytes(4, "little"))
            else:
                items.append(item)
        if items:
            self._send(b"P", b"".join(items))

    # ------------------------------------------------------------------ the process
    def _open(self):
        try:
            self.reserve(self.memory)
        except (OSError, ValueError) as exc:
            raise ShadowError("resource_pressure") from exc
        env = os.environ | {"PYTHONDONTWRITEBYTECODE": "1"}
        try:
            self.job = create(self.memory)
            self.process = least_privilege.Popen(
                self.command,
                cwd=wire.ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=env,
                **(OPTIONS | {"stdin": subprocess.PIPE}),
            )
            assign(self.job, int(self.process._handle))
        except OSError as exc:
            raise ShadowError("worker_start_failed") from exc
        threading.Thread(
            target=self._read, args=(self.process.stdout,), name="shadow-reader", daemon=True
        ).start()

    def _read(self, pipe):
        try:
            while line := pipe.readline(65_537):
                message = json.loads(line) if len(line) <= 65_536 and line.endswith(b"\n") else None
                if not isinstance(message, dict):
                    break
                if "window" in message:
                    self._store(message["window"])
                    continue
                with self.answer:
                    self.answers.append(message)
                    self.answer.notify_all()
        except (OSError, ValueError, KeyError, TypeError):
            pass
        finally:
            with self.answer:
                self.answers.append(None)
                self.answer.notify_all()

    def _send(self, kind, body, deadline=DEADLINE):
        """One message and its answer. One at a time, so the process can never fall behind
        unseen."""
        if self.cancelled.is_set():
            raise ShadowError("cancelled")
        self.busy_since = self.clock(), deadline
        try:
            self.process.stdin.write(wire.HEAD.pack(kind, len(body)) + body)
            self.process.stdin.flush()
            with self.answer:
                self.answer.wait_for(lambda: self.answers or self.cancelled.is_set(), deadline + 1)
                message = self.answers.popleft() if self.answers else None
        except (OSError, ValueError) as exc:
            raise ShadowError("worker_exit") from exc
        finally:
            self.busy_since = None
        if message is None:
            raise ShadowError("worker_exit")
        if "error" in message:
            raise ShadowError("worker_error")
        if kind == b"S":
            with self.lock:
                self.about = message["ready"]
        elif message.get("ack") != kind.decode():
            raise ShadowError("worker_protocol")

    def _store(self, row):
        """Late answers of an ended right are dropped here, whatever the process still had to
        say."""
        latency = None
        if self.drift is not None:
            latency = max(0.0, (self.clock() + self.drift - row["start"] - 10 - GRACE) * 1000)
        with self.lock:
            if self.cancelled.is_set():
                return
            self.counts["windows"] += 1
            for r in row["results"]:
                self.counts[r["state"]] += 1
                if r["state"] in ("abstained", "error"):
                    self.reasons[r["reason"]] += 1
            self.missing.update(row["missing"].keys())
            self.evaluation_ms.append(row["evaluationMs"])
            if latency is not None and not self.ended.is_set():
                self.latency_ms.append(latency)
            row["latencyMs"] = None if latency is None else round(latency, 1)
            row["late"] = latency is not None and latency > LATE_MS
            self.rows.append(row)

    def _close(self):
        process, job = self.process, self.job
        self.process = self.job = None
        if job is not None:
            API.CloseHandle(job)
        if process is not None:
            try:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=2)
            except (OSError, subprocess.SubprocessError):
                pass
            for pipe in (process.stdin, process.stdout):
                with contextlib.suppress(OSError):
                    pipe.close()

    # ------------------------------------------------------------------ the view
    def view(self, v1_windows=None):
        with self.lock:
            rows, about = list(self.rows), self.about or {}
            out = {
                "state": self.state,
                "reason": self.reason,
                "session": {
                    "id": self.session,
                    "origin": self.origin,
                    "startedAt": self.started_at.isoformat(),
                },
                "featureSchema": about.get("schema"),
                "featureSchemaSha256": about.get("schemaSha256"),
                "featureCount": about.get("features"),
                "evaluators": about.get("evaluators", []),
                "coverage": {
                    "observations": self.offered,
                    "accepted": self.taken,
                    "skipped": dict(self.skipped),
                    "gaps": dict(self.gaps),
                    "windows": self.counts["windows"],
                    "candidate": self.counts["candidate"],
                    "clear": self.counts["clear"],
                    "abstained": self.counts["abstained"],
                    "error": self.counts["error"],
                    "reasons": dict(self.reasons),
                    "missing": dict(self.missing.most_common(12)),
                },
                "timing": {
                    "evaluationMs": {
                        "p50": share(self.evaluation_ms, 0.5),
                        "p95": share(self.evaluation_ms, 0.95),
                        "max": share(self.evaluation_ms, 1),
                    },
                    "latencyMs": {
                        "p50": share(self.latency_ms, 0.5),
                        "p95": share(self.latency_ms, 0.95),
                        "max": share(self.latency_ms, 1),
                    },
                },
            }
        out["queue"] = {
            "capacity": QUEUE_ITEMS,
            "depth": len(self.queue),
            "high": self.high,
            "full": self.full,
        }
        out["comparison"] = compare(rows, v1_windows)
        out["latest"] = [public(r) for r in reversed(rows[-SHOWN_ROWS:])]
        return out


def public(row):
    return {
        "start": datetime.fromtimestamp(row["start"], UTC).isoformat(),
        "device": row["host"] + 1,
        "segment": row["segment"],
        "quality": {
            "flags": row["flags"],
            "coveredSeconds": row["coveredSeconds"],
            "packets": row["packets"],
        },
        "missing": len(row["missing"]),
        "results": row["results"],
        "evaluationMs": row["evaluationMs"],
        "latencyMs": row["latencyMs"],
        "late": row["late"],
    }


def compare(rows, v1_windows):
    """Windows in which the shadow named a scan candidate beside those in which V1's scan rule did.
    Only counts; neither side is called right, and windows the shadow did not judge are left out of
    the difference."""
    if v1_windows is None:
        return None
    judged, shadow = set(), set()
    for r in rows:
        states = {x["state"] for x in r["results"]}
        if states & {"candidate", "clear"}:
            judged.add(r["start"])
        if "candidate" in states:
            shadow.add(r["start"])
    v1 = {w for w in v1_windows if w in judged}
    return {
        "detector": SCAN_DETECTOR,
        "judged": len(judged),
        "both": len(shadow & v1),
        "shadowOnly": len(shadow - v1),
        "v1Only": len(v1 - shadow),
        "v1NotJudged": len(set(v1_windows) - judged),
    }


class ShadowAnalysis:
    """The switch and the current session. ``command`` is a parameter for tests; the server never
    passes one."""

    def __init__(self, reserve, *, command=None, memory=MEMORY_MIB):
        self.reserve, self.memory = reserve, memory
        self.command = command or [sys.executable, "-B", str(wire.ROOT / "ai_shadow_worker.py")]
        self.lock = threading.RLock()
        self.owner = None  # the sign-in that turned it on; the switch ends with it
        self.current = None
        self.excluded = None  # why the running capture is not analysed
        self.closed = False

    def enabled(self):
        return self.owner is not None and not self.closed

    def switch(self, body, token):
        """``{"enabled": true, "acknowledged": true}`` or ``{"enabled": false}``. Takes effect with
        the next capture."""
        if not isinstance(body, dict) or not isinstance(body.get("enabled"), bool):
            return 422, {"error": "invalid_input"}
        if body["enabled"]:
            if set(body) != {"enabled", "acknowledged"} or body["acknowledged"] is not True:
                return 422, {"error": "acknowledgement_required"}
        elif set(body) != {"enabled"}:
            return 422, {"error": "invalid_input"}
        with self.lock:
            if body["enabled"]:
                self.owner = token
            else:
                self._off()
        return 200, {"enabled": self.enabled()}

    def signed_out(self, alive):
        """Called with a test for sign-ins that still hold; the switch and its results end with the
        owner's."""
        with self.lock:
            if self.owner is not None and not alive(self.owner):
                self._off()

    def _off(self):
        self.owner = self.excluded = None
        self._drop()

    def _drop(self):
        session, self.current = self.current, None
        if session is not None:
            session.cancel()

    def begin(self, session, origin, addresses, excluded=None):
        """Called by the capture for each new session; None means that this session is not
        analysed."""
        with self.lock:
            self._drop()
            self.excluded = excluded
            if not self.enabled() or excluded or not addresses:
                return None
            self.current = ShadowSession(
                session,
                origin,
                sorted(addresses, key=lambda a: (a.version, int(a)))[:64],
                command=self.command,
                reserve=self.reserve,
                memory=self.memory,
            )
            self.current.start()
            return self.current

    def status(self, v1=None):
        """``v1`` gives the start of each window V1's scan rule named in a session, by session
        id."""
        with self.lock:
            session, enabled = self.current, self.enabled()
            head = {
                "schema": SCHEMA,
                "supported": True,
                "edition": "windows",
                "enabled": enabled,
                "default": "off",
                "effects": "none",
                "memoryLimitMiB": self.memory,
            }
            if session is None:
                state = "off" if not enabled else "excluded" if self.excluded else "waiting"
                return head | {
                    "state": state,
                    "reason": self.excluded if enabled else None,
                    "session": None,
                    "latest": [],
                }
        return head | session.view(v1(session.session) if v1 is not None else None)

    def close(self):
        with self.lock:
            self.closed = True
            session = self.current
            self._drop()
        if session is not None:
            session.join()
