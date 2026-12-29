"""MASTER-15. The lesson demonstration: what the permitted general models say about the traffic of
this computer at this moment, beside what was measured. It decides nothing.

An administrator at the computer opens it for 15 or 30 minutes while a monitoring session runs, and
only that sign-in sees it. It listens to the running session through a bounded queue of its own and
calculates in a process of its own (``ai_lesson_worker``); both are the ones of the shadow path, so
the capture never waits. It ends with its time, one button, the sign-in, the monitoring session, a
permission, a fault or low memory, and forgets everything but a few counts. Nothing opens it again.

It is not the research permission (``ai_research``) and changes neither it nor its eleven checks.
Which model may run is reviewed source with an end: ``ai_lesson_models.PERMITTED``. Without a
permitted model the same page shows the measurements of the live traffic and no score.

MASTER-15B: beside the scores stand counts of agreement (the models with each other, and with the
eight rules at the same time) and checks a person can go through on a real network. Both are counts
of what is on the page; neither says who is right.

This module knows no alert, incident or notification: it is given a reader for the times at which
the eight rules spoke, and nothing it holds is read by anything but its own page."""

import statistics
import sys
import threading
import time
from collections import Counter, deque
from datetime import UTC, datetime, timedelta
from itertools import pairwise

import ai_lesson_models as lesson
import ai_lesson_worker as wire
import ai_shadow as shadow

SCHEMA = "agnobet-lesson-v1"
MINUTES = (15, 30)
SHORTEST = 180.0  # seconds; the first score needs about 100, so a shorter one is not opened
KEEP_WINDOWS = 1500  # half an hour of every address that is ever shown
SHOWN_ADDRESSES = 4
STALE = 30.0  # seconds without a new window: then the page says so
ENOUGH = 30  # scores (five minutes) of a model; fewer are too few to speak of an observation
MARGIN_MIB = 256  # it gives way before the application's own memory limit is near
LOOK = 5.0  # seconds between two looks at the memory
QUIET, SKIPPED = "no_packets", "not_processed"
USUAL_LEAST = 6  # windows of this demonstration before a change against them is told
TIMES, SHARE_STEP = 2.0, 0.2  # a change worth a line: twice or half as much, or 20 points
LAG = 1.0  # seconds a packet may take from the driver to here
DELAY_MS = 5000  # the slowest 5%, as in the seventh check of the research permission
CPU_SETTLES = 60.0  # seconds; before that the start of the process is most of what is measured
UNKNOWN = {"state": "unknown", "received": None, "lost": None}  # what the driver said
WAITING = UNKNOWN | {"state": "waiting"}


class Idle(threading.Event):
    """The wake-up of the thread that empties the queue. It waits only when nothing is queued."""

    def __init__(self, idle):
        super().__init__()
        self.idle = idle

    def wait(self, timeout=None):
        self.idle()
        return super().wait(timeout)


class LessonSession(shadow.ShadowSession):
    """The shadow path's queue, process and limits, with room for half an hour of windows."""

    def __init__(self, *args, **options):
        super().__init__(*args, **options)
        self.rows = deque(maxlen=KEEP_WINDOWS)
        self.wake, self.marked = Idle(self.mark), 0

    def mark(self):
        """A window ends with the first packet after it. On a quiet network that packet may be long
        in coming, and the score with it. Then the clock ends the window: a mark without a packet,
        at the moment the window was due, a second after that moment has passed. It changes no
        measured value and no score (``research.ai.lesson_offline clock``)."""
        if self.last is None or self.drift is None or self.ended.is_set():
            return
        now = self.clock() + self.drift
        due = (now - LAG - shadow.GRACE) // lesson.WINDOW * lesson.WINDOW + shadow.GRACE
        if self.last + self.drift < due and self.marked < due and not self.queue:
            self.marked = due
            mark = shadow.wire.ITEM.pack(due, 0, 0, 0, 0, 0, shadow.wire.OUTSIDE, b"", b"")
            self._send(b"P", mark)

    def wipe(self):
        with self.lock:
            self.rows.clear()
            self.series.clear()

    def seen(self):
        """(windows, models that could not be opened) as they are now."""
        with self.lock:
            rows, about = list(self.rows), self.about or {}
        refused = {e["id"]: e["version"] for e in about.get("evaluators", [])
                   if e.get("task") == "refused"}  # fmt: skip
        return rows, refused


def iso(seconds):
    return datetime.fromtimestamp(seconds, UTC).isoformat()


def told(row, name):
    return next((r for r in row["results"] if r["id"] == name), None)


def slots(rows):
    """Ten-second places without a window, for one address: nothing passed there, or something was
    lost on the way and the windows began anew."""
    out = Counter()
    for before, after in pairwise(rows):
        absent = round((after["start"] - before["start"]) / lesson.WINDOW) - 1
        if absent > 0:
            out[SKIPPED if after["segment"] != before["segment"] else QUIET] += absent
    return out


def phase(point, scored, now):
    """What the last window means for a person: a score of now, or why there is none."""
    if point is None:
        return "waiting"
    if point["reason"] in shadow.SUSPENDED:
        return "failed"
    if now - (point["start"] + lesson.WINDOW) > STALE:
        return "late"
    if point["score"] is not None:
        return "current"
    return "warming" if not scored or point["reason"] == "too_few_in_last_minute" else "missing"


def line(name, rows, now):
    """One model on one address. A window without a score keeps its reason and is never a zero."""
    points, threshold = [], None
    for row in rows:
        said = told(row, name)
        if said is None:
            continue
        threshold = said["threshold"] if said["threshold"] is not None else threshold
        reason = said["reason"] if said["score"] is None else None
        points.append({"start": row["start"], "score": said["score"], "reason": reason,
                       "over": said["state"] == "candidate"})  # fmt: skip
    scored = sum(p["score"] is not None for p in points)
    return {
        "id": name, "threshold": threshold, "scored": scored, "windows": len(points),
        "phase": phase(points[-1] if points else None, scored, now), "points": points,
    }  # fmt: skip


def usual(rows):
    """The middle of this demonstration's own earlier values, for each measurement shown."""
    out = {}
    for name in wire.SHOWN:
        known = [v for r in rows if (v := told(r, "traffic")["values"][name]) is not None]
        out[name] = statistics.median(known) if len(known) >= USUAL_LEAST else None
    return out


def compared(names, rows, spoken):
    """How often the models agreed with each other and stood beside an alert of the rules, on one
    address. A score speaks of the last minute, so an alert belongs to it when the two overlap.
    Counts of what happened at the same time: no side is taken for the truth."""
    scored, over = {n: set() for n in names}, {n: set() for n in names}
    for row in rows:
        for name in names:
            said = told(row, name)
            if said is not None and said["score"] is not None:
                scored[name].add(row["start"])
                if said["state"] == "candidate":
                    over[name].add(row["start"])
    every = set.intersection(*scored.values()) if names else set()
    any_over = {n: set().union(*(over[m] for m in names if m != n)) for n in names}

    def beside(period, windows):
        return {w for w in windows if period["to"] >= w + lesson.WINDOW - lesson.MINUTE
                and period["from"] <= w + lesson.WINDOW}  # fmt: skip

    near = None if spoken is None else {
        n: set().union(*(beside(p, over[n]) for p in spoken)) for n in names}  # fmt: skip
    return {
        "models": [{"id": n, "scored": len(scored[n]), "over": len(over[n]),
                    "alone": len((over[n] & every) - any_over[n]),
                    "besideRules": None if near is None else len(near[n])} for n in names],
        "together": len(every),
        "allOver": sum(all(w in over[n] for n in names) for w in every),
        "noneOver": sum(all(w not in over[n] for n in names) for w in every),
        "rules": None if spoken is None else [{
            "detector": rule, "alerts": len(own := [p for p in spoken if p["detector"] == rule]),
            "models": [{"id": n, "judged": sum(bool(beside(p, scored[n])) for p in own),
                        "over": sum(bool(beside(p, over[n])) for p in own)} for n in names],
        } for rule in lesson.RULES],
    }  # fmt: skip


def most_scores(rows, name):
    """Of one address: a second address (IPv6) must not make too short a time look long enough."""
    by = Counter(r["host"] for r in rows if (said := told(r, name)) and said["score"] is not None)
    return max(by.values(), default=0)


def checks(session, rows, refused, names, seconds, *, ended=False):
    """The short check on a real network, item by item. ``waiting`` may still come, ``unknown`` was
    not measured, ``failed`` was measured and does not hold. Nothing unmeasured counts as good."""
    open_, out = "unknown" if ended else "waiting", []

    def add(name, state, value=None, limit=None, model=None):
        out.append({"id": name, "model": model, "state": state, "value": value, "limit": limit})

    def within(value, limit, enough=True):
        return open_ if value is None or not enough else "ok" if value <= limit else "failed"

    add("source", "ok" if session.origin == "live" else "failed")
    for name in names:
        count = most_scores(rows, name)
        last = next((x for r in reversed(rows) if (x := told(r, name))), None)
        broken = name in refused or (last is not None and last["reason"] in shadow.SUSPENDED)
        state = "ok" if count >= ENOUGH else "failed" if broken or ended else "waiting"
        add("scores", state, count, ENOUGH, name)
    late = shadow.share([x + shadow.GRACE * 1000 for x in session.latency_ms.copy()], 0.95)
    add("delay", within(late, DELAY_MS, len(session.latency_ms) >= ENOUGH), late, DELAY_MS)
    lost = sum(session.skipped.values()) + session.lost
    add("queue", within(lost, 0, bool(rows)), lost if rows else None, 0)
    used = session.resources()
    add("memory", within(used["peakMemoryMiB"], session.memory), used["peakMemoryMiB"],
        session.memory)  # fmt: skip
    cores = None
    if used["cpuSeconds"] is not None and seconds >= CPU_SETTLES:
        cores = round(used["cpuSeconds"] / seconds, 3)
    add("cpu", within(cores, shadow.CPU_CORES), cores, shadow.CPU_CORES)
    return out


def driver_check(told_):
    """The driver's own loss speaks of all of the monitoring session and comes at its end."""
    state = {"waiting": "waiting", "unknown": "unknown"}.get(told_["state"])
    state = state or ("ok" if told_["lost"] == 0 else "failed")
    return {"id": "driver", "model": None, "state": state, "value": told_["lost"], "limit": 0}


def changed(rows):
    """Measured values of the last window that differ clearly from this demonstration's own earlier
    ones. Plain measurements: no model is asked and none is explained by them."""
    if len(rows) <= USUAL_LEAST:
        return None
    last, before = told(rows[-1], "traffic")["values"], rows[:-1]
    out = []
    for name in wire.SHOWN:
        value = last[name]
        known = [v for r in before if (v := told(r, "traffic")["values"][name]) is not None]
        if value is None or len(known) < USUAL_LEAST:
            continue
        usual = statistics.median(known)
        if name.endswith("_share"):
            far = abs(value - usual) / SHARE_STEP
        else:  # one more beside, so that 0 -> 1 is no doubling
            ratio = (value + 1) / (usual + 1)
            far = max(ratio, 1 / ratio) / TIMES
        if far >= 1:
            out.append((far, {"name": name, "value": value, "usual": usual}))
    return [item for _, item in sorted(out, key=lambda x: -x[0])[:3]]


class Lesson:
    """``source``: the capture's running session or None. ``tap``: gives the capture a listener or
    takes it away. ``room``: whether ``reserve`` would still find that much memory. ``other``:
    another live analysis is switched on. ``loss``: what the driver said about a session.
    ``command`` and ``permitted`` are for tests; the server passes neither."""

    def __init__(self, *, source, tap, reserve, room=lambda mib: True, other=lambda: False,
                 loss=lambda session: UNKNOWN, command=None, permitted=None,
                 memory=shadow.MEMORY_MIB,
                 now=lambda: datetime.now(UTC), clock=time.monotonic):  # fmt: skip
        self.source, self.tap, self.reserve, self.room = source, tap, reserve, room
        self.other, self.permitted, self.memory = other, permitted, memory
        self.loss, self.heard = loss, None
        self.command = command or [sys.executable, "-B",
                                   str(shadow.wire.ROOT / "ai_lesson_worker.py")]  # fmt: skip
        self.now, self.clock = now, clock
        self.lock = threading.RLock()
        self.owner = self.session = self.bound = None
        self.until = self.deadline = self.began = self.early = None
        self.names, self.versions, self.looked = [], [], -1e18
        self.ended_by = self.last = self.last_owner = None
        self.unheard = []
        self.closed = False

    # ------------------------------------------------------------------ the two actions
    def why_not(self):
        """The first thing in the way of a start, or None."""
        source = self.source()
        if source is None:
            return "monitoring_not_running"
        if source["secondsLeft"] < SHORTEST:
            return "monitoring_ends_soon"
        return "other_analysis_open" if self.other() else None

    def start(self, body, token):
        """``{"minutes": 15 | 30, "acknowledged": true}``. Starts no monitoring."""
        if type(body) is not dict or set(body) != {"minutes", "acknowledged"}:
            return 422, {"error": "invalid_input"}
        if type(body["minutes"]) is not int or body["minutes"] not in MINUTES:
            return 422, {"error": "invalid_input"}
        if body["acknowledged"] is not True:
            return 422, {"error": "acknowledgement_required"}
        self.tick()
        with self.lock:
            if self.closed:
                return 503, {"error": "closing"}
            if self.session is not None:
                return 409, {"error": "lesson_open"}
            why = self.why_not()
            if why is not None:
                return 409, {"error": "lesson_not_ready", "reason": why}
            source = self.source()
            if source is None:
                return 409, {"error": "lesson_not_ready", "reason": "monitoring_not_running"}
            try:
                self.reserve(self.memory + MARGIN_MIB)
            except (OSError, ValueError):
                return 503, {"error": "resource_pressure"}
            names = [r["id"] for r in lesson.standing(self.permitted) if r["reason"] is None]
            now, asked = self.now(), body["minutes"] * 60
            seconds, early = min((asked, "time_ended"), (source["secondsLeft"], "monitoring_ended"))
            last = lesson.last_moment(names, self.permitted)
            if last is not None and (last - now).total_seconds() < seconds:
                seconds, early = (last - now).total_seconds(), "model_expired"
            if seconds < SHORTEST:
                return 409, {"error": "lesson_not_ready", "reason": early}
            order = sorted(source["addresses"], key=lambda a: (a.version, int(a)))[:64]
            session = LessonSession(
                source["session"], source["origin"], order, reserve=self.reserve,
                command=[*self.command, str(round(seconds, 3)), *names], memory=self.memory,
            )  # fmt: skip
            self.versions = [a.version for a in order]
            self.owner, self.session, self.bound = token, session, self.binding(source)
            self.names, self.early, self.began = names, early, now
            self.until, self.deadline = now + timedelta(seconds=seconds), self.clock() + seconds
            self.ended_by = self.last = None
            session.start()
            self.tap(session)
        return 200, {"state": "starting", "until": self.until.isoformat(), "models": names}

    @staticmethod
    def binding(source):
        return source["session"], source["adapter"], frozenset(source["addresses"])

    def stop(self, why="stopped"):
        with self.lock:
            self._end(why)
        return 200, {"state": "closed"}

    # ------------------------------------------------------------------ the end
    def left(self):
        """Seconds, by the earlier of two clocks: setting the clock back gains nothing."""
        return min(self.deadline - self.clock(), (self.until - self.now()).total_seconds())

    def _end(self, why, fault=None):
        session = self.session
        if session is None:
            return
        self.tap(None)
        lasted = max(1.0, (self.now() - self.began).total_seconds())
        rows, refused = session.seen()
        checked = checks(session, rows, refused, self.names, lasted, ended=True)
        session.cancel()  # what is queued or still under way counts no more
        self.last = self.counts(session, rows, refused) | {"endedBy": why, "fault": fault}
        self.last |= {"checks": checked, "driver": WAITING}
        self.heard = session.session
        self.last_owner = self.owner  # the summary is for this sign-in; the next one never sees it
        session.wipe()
        self.session = self.owner = self.bound = None
        self.until = self.deadline = None
        self.ended_by = why
        self.unheard.append((why, fault))

    def counts(self, session, rows, refused):
        """What stays after the end: how much was seen, and no score, value or time of a window."""
        by = {name: most_scores(rows, name) for name in self.names}
        return {
            "minutes": round((self.now() - self.began).total_seconds() / 60, 1),
            "windows": len({r["start"] for r in rows}), "enough": ENOUGH,
            "models": [{"id": n, "scored": k, "enough": k >= ENOUGH, "refused": refused.get(n)}
                       for n, k in by.items()],
            "observationsLost": sum(session.skipped.values()),
        }  # fmt: skip

    def tick(self):
        """Once a second and before every answer: every end that is not a button."""
        with self.lock:
            session = self.session
            if session is None:
                self._hear()
                return
            source = self.source()
            if self.left() <= 0:
                self._end(self.early)
            elif source is None:
                self._end("monitoring_ended")
            elif self.binding(source) != self.bound:
                self._end("network_changed")
            elif session.state in ("failed", "stopped", "finished"):
                self._end("processor_failed", session.reason or "worker_exit")
            elif self.clock() - self.looked >= LOOK:
                self.looked = self.clock()
                if not self.room(MARGIN_MIB):
                    self._end("resource_pressure")

    def _hear(self):
        """The driver speaks when the whole monitoring session has ended, perhaps much later."""
        if self.heard is not None and self.last is not None:
            said = self.loss(self.heard)
            if said["state"] != "waiting":
                self.last["driver"], self.heard = said, None

    def ended(self):
        """Every end since the last call, for the audit log."""
        self.tick()
        with self.lock:
            out, self.unheard = self.unheard, []
        return out

    def signed_out(self, alive):
        """As in ``ai_shadow``: ``alive`` takes the server's lock and is asked without this one."""
        past = self.last_owner
        if past is not None and not alive(past):  # it ended first, then its sign-in did
            with self.lock:
                if self.last_owner == past:
                    self.last = self.last_owner = None
        owner = self.owner
        if owner is None or alive(owner):
            return
        with self.lock:
            if self.owner == owner:
                self._end("sign_in_ended")
                self.last = None

    def close(self):
        with self.lock:
            self.closed, session = True, self.session
            self._end("closing")
        if session is not None:
            session.join()

    # ------------------------------------------------------------------ the page
    def view(self, token, rules=lambda session: None):
        """Everything for the sign-in that opened it; for another one only that it is open."""
        self.tick()
        with self.lock:
            session, mine = self.session, self.owner == token
            head = {
                "schema": SCHEMA, "effects": "none", "default": "off", "minutes": list(MINUTES),
                "models": lesson.standing(self.permitted), "rule": lesson.RULE,
                "windowSeconds": lesson.WINDOW, "minuteSeconds": lesson.MINUTE,
                "minuteLeast": lesson.LEAST,
                "state": "closed", "mayStart": None, "until": None, "secondsLeft": None,
                "endedBy": None, "last": None, "run": None,
            }  # fmt: skip
            if session is None:
                last = self.last if self.last_owner == token else None
                if last is not None:
                    last = last | {"checks": [*last["checks"], driver_check(last["driver"])]}
                return head | {"mayStart": self.why_not() or "yes", "endedBy": self.ended_by,
                               "last": last}  # fmt: skip
            if not mine:
                return head | {"state": "elsewhere"}
            head |= {
                "state": "running" if session.state == "running" else "starting",
                "until": self.until.isoformat(), "secondsLeft": max(0, int(self.left())),
            }  # fmt: skip
            names, began, now = list(self.names), self.began.timestamp(), self.now().timestamp()
        run = self.run(session, names, began, now, rules(session.session))
        with self.lock:  # it may have ended while the answer was made
            return head | {"run": run} if self.session is session else self.view(token, rules)

    def run(self, session, names, began, now, spoken):
        rows, refused = session.seen()
        by = {}
        for row in rows:
            by.setdefault(row["host"], []).append(row)
        busy = sorted(by, key=lambda h: (-sum(r["packets"] for r in by[h]), h))[:SHOWN_ADDRESSES]
        from_ = began // lesson.WINDOW * lesson.WINDOW
        lines = {h: [line(n, by[h], now) for n in names if n not in refused] for h in busy}
        for item in (x for h in busy for x in lines[h]):
            item["points"] = [{"at": p["start"] - from_, "score": p["score"], "reason": p["reason"],
                               "over": p["over"]} for p in item["points"]]  # fmt: skip
        absent = Counter()
        for own in by.values():
            absent.update(slots(own))
        last = max((r["start"] + lesson.WINDOW for r in rows), default=None)
        beside = None if spoken is None else [p for p in spoken if p["to"] >= from_]
        if spoken is not None:
            spoken = [p | {"from": iso(max(from_, p["from"])), "to": iso(p["to"])} for p in beside]
        here = [n for n in names if n not in refused]
        delay = [x + shadow.GRACE * 1000 for x in session.latency_ms.copy()]
        return {
            "origin": session.origin, "from": iso(from_), "now": iso(now),
            "lastWindow": None if last is None else iso(last),
            "refused": refused, "rules": spoken,
            "addresses": [{
                "n": h + 1, "version": self.versions[h], "lines": lines[h],
                "packets": sum(r["packets"] for r in by[h]),
                "traffic": [{"at": r["start"] - from_, "packets": r["packets"],
                             "rate": told(r, "traffic")["values"]["packets_per_second"]}
                            for r in by[h]],
                "now": told(by[h][-1], "traffic")["values"], "changed": changed(by[h]),
                "usual": usual(by[h][:-1]), "compared": compared(here, by[h], beside),
            } for h in busy],
            "counts": {
                "windows": len({r["start"] for r in rows}), "addressWindows": len(rows),
                "packets": sum(r["packets"] for r in rows), "observations": session.offered,
                "observationsLost": sum(session.skipped.values()) + session.lost,
                "windowsSkipped": absent[SKIPPED], "windowsQuiet": absent[QUIET],
                "packetsLostByDriver": None,  # the driver tells it only when a capture has ended
            },
            "queue": {"depth": len(session.queue), "high": session.high,
                      "capacity": shadow.QUEUE_ITEMS},
            "timing": {"delayMs": {"p50": shadow.share(delay, .5), "p95": shadow.share(delay, .95)},
                       "evaluationMs": {q: shadow.share(session.evaluation_ms.copy(), x)
                                        for q, x in (("p50", .5), ("p95", .95))}},
            "resources": session.resources(),
            "checks": [*checks(session, rows, refused, names, now - began),
                       driver_check(WAITING)],
        }  # fmt: skip
