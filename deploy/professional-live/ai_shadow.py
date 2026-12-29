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
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter, deque
from datetime import UTC, datetime

import ai_periods as periods
import ai_shadow_worker as wire
import least_privilege
from capture import OPTIONS
from windows_job import API, assign, cpu_seconds, create, limit_cpu, peak_bytes

SCHEMA = "agnobet-shadow-v1"
# The extractor's measured worst case with full tables is 381 MiB, which ends the process.
MEMORY_MIB = 384
# The work is one thread. More than this is a fault and Windows holds it back; below normal priority
# the capture and the rules go first whenever the computer is busy.
CPU_CORES = 1.5
BELOW_NORMAL = 0x4000
QUEUE_ITEMS = 20_000  # about 1 MiB; more than one second at the capture's own packet limit
BATCH = 512
DEADLINE = 7.0  # longest wait for one answer; then the process is ended and the capture goes on
START_DEADLINE = 15.0
DRAIN_SECONDS = 10.0  # after the capture ended
KEEP_ROWS = 360
SHOWN_ROWS = 20
SHOWN_SERIES = 4  # one line for a device and a model; the busiest ones
CLOCK_STEP = 5.0  # packet time and this computer's steady clock may part by this much
MASKS = 65_536
GRACE = 3.0  # the extractor waits this long for answers after a window
LATE_MS = 30_000
SCAN_DETECTOR = "portscan_behavior"
SCAN_TASK = "horizontal_scan"  # the only opinions that can stand beside V1's scan rule
SCHEMA_REASONS = ("feature_schema_mismatch", "input_contract_mismatch", "input_order_mismatch")
SUSPENDED = ("suspended_after_errors", "suspended_too_slow", "permission_ended")
DRIVER = re.compile(r"received/dropped on interface .*: (\d+)/(\d+)")  # dumpcap's last words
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
        research=None,
    ):
        self.session, self.origin, self.command, self.reserve = session, origin, command, reserve
        self.memory, self.clock = memory, clock
        self.research = research  # a permission with an end (``ai_research``), or None
        self.blind = research is not None and research.measuring  # no score is kept or shown
        self.first = self.last = self.driver_lost = None
        self.counted = False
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
        self.series = {}  # (device, model) -> its last windows, for the line over time
        self.spent = None  # processor seconds and peak memory once the process has ended
        self.reasons, self.missing = Counter(), Counter()
        # The seventh check is about the whole hour, not about its last minutes.
        keep = 50_000 if self.blind else KEEP_ROWS
        self.evaluation_ms, self.latency_ms = deque(maxlen=keep), deque(maxlen=keep)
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
            self.first = now if self.first is None else self.first
            self.last = now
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
            start = {"scope": self.scope}
            if self.research is not None:
                raw = self.research.raw
                for at in range(0, len(raw), wire.MAX_MESSAGE):
                    self._send(b"M", raw[at : at + wire.MAX_MESSAGE], START_DEADLINE)
                start["research"] = {"pin": self.research.pin, "seconds": self.research.left()}
            self._send(b"S", json.dumps(start).encode(), START_DEADLINE)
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
            limit_cpu(self.job, CPU_CORES)
            quiet = {"creationflags": OPTIONS["creationflags"] | BELOW_NORMAL}
            self.process = least_privilege.Popen(
                self.command,
                cwd=wire.ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=env,
                **(OPTIONS | {"stdin": subprocess.PIPE} | quiet),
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
        elif message.get("wide"):  # given up by the process itself; it goes on with the next window
            self.gaps["window_too_wide"] += int(message["wide"])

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
            if self.blind:
                self.evaluation_ms.append(row["evaluationMs"])
                if latency is not None and not self.ended.is_set():
                    self.latency_ms.append(latency)
                return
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
            row["evaluatedAt"] = datetime.now(UTC).isoformat()
            self.rows.append(row)
            for r in row["results"]:
                if r["kind"] == "model":
                    key = row["host"], r["id"]
                    self.series.setdefault(key, deque(maxlen=KEEP_ROWS)).append(
                        (
                            row["start"],
                            r["score"],
                            r["threshold"],
                            r["state"],
                            r["reason"],
                            r.get("contributions"),
                        )
                    )

    def _close(self):
        process, job = self.process, self.job
        self.spent = self._usage() or self.spent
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

    def _usage(self):
        """What the process has cost so far, as Windows counts it for the job."""
        job = self.job
        if job is None:
            return None
        cpu, peak = cpu_seconds(job), peak_bytes(job)
        return None if cpu is None or peak is None else (cpu, peak)

    def resources(self):
        cpu, peak = self._usage() or self.spent or (None, None)
        return {
            "cpuSeconds": None if cpu is None else round(cpu, 2),
            "cpuLimitCores": CPU_CORES,
            "peakMemoryMiB": None if peak is None else round(peak / 2**20, 1),
            "memoryLimitMiB": self.memory,
            "priority": "below_normal",
        }

    def heard(self, words):
        """dumpcap's last words, when the capture ended by itself: how many packets the driver
        lost."""
        found = DRIVER.findall(words)
        self.driver_lost = int(found[-1][1]) if found else None

    def cost(self):
        """An ended measuring session in numbers, without any score."""
        cpu, peak = self.spent or (None, None)
        seconds = 0.0 if self.first is None else max(0.0, self.last - self.first)
        lost = sum(self.skipped.values())
        return {
            "finished": self.state == "finished",
            "hours": round(seconds / 3600, 4),
            "windows": self.counts["windows"],
            # After a failure nothing more was judged, whatever had been counted until then.
            "queueLost": max(1, lost) if self.state == "failed" else lost,
            "captureLost": self.driver_lost,
            "latencyP95Ms": share(self.latency_ms, 0.95),
            "peakMemoryMiB": None if peak is None else round(peak / 2**20, 1),
            "cpuCores": None if cpu is None or not seconds else round(cpu / seconds, 4),
        }

    # ------------------------------------------------------------------ the view
    def view(self, v1_windows=None, rule_periods=None):
        with self.lock:
            rows, about = list(self.rows), self.about or {}
            lines = {key: list(points) for key, points in self.series.items()}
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
        out["resources"] = self.resources()
        out["comparison"] = compare(rows, v1_windows)
        out["series"] = [line(key, points, rule_periods) for key, points in busiest(lines)]
        out["rulePeriods"] = None if rule_periods is None else [stamped(p) for p in rule_periods]
        out["latest"] = [public(r) for r in reversed(rows[-SHOWN_ROWS:])]
        return out


def moment(seconds):
    return datetime.fromtimestamp(seconds, UTC).isoformat()


def stamped(period):
    return period | {k: moment(period[k]) for k in ("from", "to")}


def busiest(lines):
    """The lines with the most scores first. The rest is counted in ``coverage`` as before."""
    scores = {key: sum(p[1] is not None for p in points) for key, points in lines.items()}
    return sorted(lines.items(), key=lambda kv: (-scores[kv[0]], kv[0]))[:SHOWN_SERIES]


def line(key, points, rule_periods):
    """One model on one device over time: its scores, and its marks beside the times at which any of
    the eight rules spoke in the same span. A window without a score keeps its reason."""
    device, model = key
    marks = periods.together([(p[0], p[0] + 10, p) for p in points if p[3] == "candidate"])
    mine = []
    for begin, end, windows in marks:
        top = max(windows, key=lambda p: (p[1] is not None, p[1] or 0.0, -p[0]))
        mine.append(
            {
                "from": begin,
                "to": end,
                "windows": len(windows),
                "peak": None if top[1] is None else round(top[1], 6),
                "contributions": top[5] or [],
            }
        )
    first, last = points[0][0], points[-1][0] + 10
    there = None
    if rule_periods is not None:
        there = [p for p in rule_periods if p["to"] >= first and p["from"] <= last]
    return {
        "device": device + 1,
        "id": model,
        "from": moment(first),
        "to": moment(last),
        "windows": len(points),
        "scored": sum(p[1] is not None for p in points),
        "threshold": points[-1][2],
        "points": [
            {
                "at": start - first,
                "score": None if score is None else round(score, 6),
                "reason": reason if score is None else None,
                "over": state == "candidate",
            }
            for start, score, _, state, reason, _ in points
        ],
        "unusual": [stamped(p) for p in mine],
        "besideRules": None if there is None else periods.compare(mine, there),
    }


def public(row):
    return {
        "start": moment(row["start"]),
        "evaluatedAt": row["evaluatedAt"],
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
        states = {x["state"] for x in r["results"] if x.get("task", SCAN_TASK) == SCAN_TASK}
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


def withheld(view):
    """While a permission only measures, the page hears that the model works and nothing else."""
    told = view["diagnosis"]
    if told["stoppedAt"] not in ("model", "schema", "process", "session"):
        layers = [x for x in told["layers"] if x["id"] != "score"]
        layers.append({"id": "score", "state": "blocked", "reason": "scores_withheld"})
        told = {"scoreAvailable": False, "stoppedAt": "score", "reason": "scores_withheld"}
        told["layers"] = layers
    kept = {k: v for k, v in view.items() if k not in WITHHELD}
    return kept | {"session": None, "latest": [], "diagnosis": told}


WITHHELD = ("coverage", "comparison", "series", "rulePeriods")


def diagnose(view, *, pinned, closed_by=None):
    """Why there is, or is not, a model score: one answer for each layer, in the order in which a
    packet meets them. Reads the finished view; changes nothing and asks no process.

    ``ok``, ``waiting`` (nothing is wrong, more observation is needed), ``blocked`` (with a code)
    or ``not_reached`` (an earlier layer stops it, so nothing is known here)."""
    state, session = view["state"], view.get("session")
    layers = []

    def layer(name, status, reason=None):
        layers.append({"id": name, "state": status, "reason": reason})

    if state == "off":
        ended = closed_by in ("sign_in_ended", "time_ended")
        layer("setting", "blocked", "switch_off")
        layer("authorization", *(("blocked", closed_by) if ended else ("not_reached",)))
    else:
        layer("setting", "ok")
        layer("authorization", *(("blocked", "right_ended") if state == "stopped" else ("ok",)))
    if state == "excluded":
        layer("session", "blocked", view["reason"])
    elif state == "waiting":
        layer("session", "waiting", "no_capture_session")
    else:
        layer("session", "ok" if session else "not_reached")
    if state == "failed":
        layer("process", "blocked", view["reason"])
    elif state == "starting":
        layer("process", "waiting", "process_starting")
    else:
        layer("process", "ok" if session and state != "stopped" else "not_reached")

    models = [e for e in view.get("evaluators", []) if e["kind"] == "model"]
    refused = [e["reason"] for e in models if e["state"] == "refused"]
    ready = [e for e in models if e["state"] == "ready"]
    wrong = next((r for r in refused if r in SCHEMA_REASONS), None)
    if ready:
        layer("model", "ok")
        layer("schema", "ok")
    elif not pinned and not refused:
        # Known without a running process: this source names no model at all.
        layer("model", "blocked", "no_approved_candidate")
        layer("schema", "not_reached")
    elif refused:
        layer("model", "ok" if wrong else "blocked", None if wrong else refused[0])
        layer("schema", *(("blocked", wrong) if wrong else ("not_reached",)))
    else:
        layer("model", "not_reached")
        layer("schema", "not_reached")

    rows = [r for w in view.get("latest", []) for r in w["results"] if r["kind"] == "model"]
    quit_ = {r["id"] for r in rows if r["reason"] in SUSPENDED}
    scored = any(r["score"] is not None and r["id"] not in quit_ for r in rows)
    why = Counter(r["reason"] for r in rows if r["state"] == "abstained")
    given_up = next((r for r in SUSPENDED if why.pop(r, 0)), None)
    failed = given_up or next((r["reason"] for r in rows if r["state"] == "error"), None)
    short = why.pop("history_too_short", 0) + why.pop("partial_window", 0)
    if scored:
        layer("windows", "ok")
        layer("data", "ok")
        layer("score", "ok")
    elif not ready:
        for name in ("windows", "data", "score"):
            layer(name, "not_reached")
    elif not rows:
        layer("windows", "waiting", "no_complete_window")
        layer("data", "not_reached")
        layer("score", "not_reached")
    else:
        only_short = short and not why and failed is None
        layer("windows", *(("waiting", "history_too_short") if only_short else ("ok",)))
        gap = why.most_common(1)[0][0] if why else None
        layer("data", *(("blocked", gap) if gap else ("not_reached",) if only_short else ("ok",)))
        layer("score", *(("blocked", failed) if failed else ("not_reached",)))
    first = next((x for x in layers if x["state"] in ("blocked", "waiting")), None)
    return {
        "scoreAvailable": scored,
        "stoppedAt": first["id"] if first and not scored else None,
        "reason": first["reason"] if first and not scored else None,
        "layers": layers,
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
        self.closed_by = None  # what last turned the switch off
        self.grant = None  # a permission with an end for one research model (``ai_research``)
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
            if body["enabled"] and self.grant is not None:
                return 409, {"error": "research_open"}  # it has an owner and an end of its own
            if body["enabled"]:
                self.owner, self.closed_by = token, None
            else:
                self._off("switched_off")
        return 200, {"enabled": self.enabled()}

    def signed_out(self, alive):
        """Called with a test for sign-ins that still hold; the switch and its results end with the
        owner's. ``alive`` takes the server's lock, which a sign-out already holds when it comes
        here; it is asked without this lock, so the two are never held in opposite order."""
        owner = self.owner
        if owner is None or alive(owner):
            return
        with self.lock:
            if self.owner == owner:
                self._off("sign_in_ended")

    def open_research(self, token, grant):
        """From the next session on, one more evaluator. The present session, which began without
        it, ends here, so no line on the page has two beginnings."""
        with self.lock:
            self._drop()
            self.owner, self.grant = token, grant
            self.excluded = self.closed_by = None

    def close_research(self, why):
        """Ends the permission and everything it opened. A second call changes nothing."""
        with self.lock:
            if self.grant is not None:
                self._off(why)

    def collect_research(self):
        """Keeps the numbers of a measuring session once it has ended."""
        with self.lock:
            session, grant = self.current, self.grant
            if session is None or session.counted or not session.blind or grant is None:
                return
            if session.driver.is_alive():
                return
            session.counted = True
            grant.sessions.append(session.cost())

    def driver_words(self):
        """A temporary file for dumpcap's last words, only while a permission measures. Any other
        capture is started exactly as before."""
        grant = self.grant
        if grant is None or not grant.measuring:
            return None
        try:
            return tempfile.TemporaryFile()  # the capture closes it
        except OSError:
            return None

    def _off(self, why):
        self.owner = self.excluded = None
        self.closed_by = why
        self._drop()
        self.grant = None

    def _drop(self):
        self.collect_research()
        session, self.current = self.current, None
        if session is not None:
            session.cancel()

    def begin(self, session, origin, addresses, excluded=None):
        """Called by the capture for each new session; None means that this session is not
        analysed."""
        with self.lock:
            self._drop()
            self.excluded = excluded
            if self.grant is not None and self.grant.over():
                self._off("time_ended")
            if not self.enabled() or excluded or not addresses:
                return None
            self.current = ShadowSession(
                session,
                origin,
                sorted(addresses, key=lambda a: (a.version, int(a)))[:64],
                command=self.command,
                reserve=self.reserve,
                memory=self.memory,
                research=self.grant,
            )
            self.current.start()
            return self.current

    def status(self, v1=None, rules=None):
        """``v1`` gives the start of each window V1's scan rule named in a session, by session id;
        ``rules`` the times at which any of the eight rules raised an alert in it."""
        with self.lock:
            session, enabled, closed_by = self.current, self.enabled(), self.closed_by
            research = self.grant is not None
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
                view = head | {
                    "state": state,
                    "reason": self.excluded if enabled else None,
                    "session": None,
                    "latest": [],
                }
        if session is not None:
            seen = [ask(session.session) if ask is not None else None for ask in (v1, rules)]
            view = head | session.view(*seen)
        pinned = bool(wire.models.PINNED_MODELS) or research
        view |= {"diagnosis": diagnose(view, pinned=pinned, closed_by=closed_by)}
        return withheld(view) if session is not None and session.blind else view

    def close(self):
        with self.lock:
            self.closed = True
            session = self.current
            self._drop()
        if session is not None:
            session.join()
