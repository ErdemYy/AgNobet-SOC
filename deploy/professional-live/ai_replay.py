"""MASTER-14D. One stored recording played in its own time: every ready model and the eight rules.

The packets are read once, in their order, and none before the playback clock has come to it. What
is told at a moment is calculated from the packets up to that moment; there is no prepared answer
and nothing to look up. Speed, pauses and jumps change when a packet is read, never what is
calculated: at the end each model has exactly the answer of ``ai_trial.analyse`` (a test compares
them).

This module is the calculation and the clock. It opens no file, no process and no network, and knows
no alert, session or live path. What it tells holds offsets, counts, codes and measured values: no
address, port, name or clock time of the recording."""

import math
import time
from collections import Counter

import ai_explain
import ai_trial
import ai_trial_models as models
from ai_periods import compare, together

SPEEDS = (1, 2, 5, 10)
WINDOW = ai_trial.WINDOW
BEAT, BEAT_PAUSED = 0.5, 5.0  # seconds between two signs of life
LEAST = 0.001
LOOK = 64  # packets read between two looks at the commands while nothing is waited for


class Pace:
    """The playback clock: lets each packet through when its time has come.

    ``ask(seconds)`` gives the next command or None after so long; ``now`` is a clock in seconds.
    Both are given, so a test can play 45 minutes in no time. ``position`` is the moment up to which
    everything has been read, so it can never run ahead of what is told."""

    def __init__(self, ask, *, speed=1, now=time.perf_counter, tell=lambda clock: None):
        self.ask, self.now, self.tell = ask, now, tell
        self.speed, self.playing, self.target = speed, True, None
        self.zero = None  # start of the first ten seconds
        self.next = 0.0  # time of the packet that waits; everything before it has been read
        self.anchor, self.anchored = 0.0, now()
        self.position, self.count, self.done = 0.0, 0, 0
        self.waited, self.told = 0.0, -math.inf

    # --------------------------------------------------------------------------------- the clock
    def _virtual(self):
        if self.target is not None:
            return self.target
        run = (self.now() - self.anchored) * self.speed if self.playing else 0.0
        return self.anchor + run

    def _come(self):
        """How far the playback has come: as far as the clock, and never past an unread packet."""
        self.position = max(self.position, min(self._virtual(), self.next))

    def _hold(self):
        self.anchor, self.anchored = self.position, self.now()

    def state(self):
        if self.target is not None:
            return "computing"
        return "playing" if self.playing else "paused"

    def beat(self, always=False):
        now = self.now()
        if always or now - self.told >= (BEAT if self.state() != "paused" else BEAT_PAUSED):
            self.told = now
            at = math.floor(self.position * 100) / 100  # rounded back, never ahead
            self.tell({"at": at, "state": self.state(), "speed": self.speed,
                       "to": self.target, "done": self.done})  # fmt: skip

    def obey(self, command):
        """One command. A jump goes forward only; what is behind has been told already."""
        what, value = command["do"], command.get("value")
        self._come()
        if what == "stop":
            raise ai_trial.Stopped
        if what == "to":
            if value > self.position:
                self.target = float(value)
        else:
            self.target = None if what == "pause" else self.target
            if self.target is None:
                self._hold()
            if what == "speed":
                self.speed = value
            else:
                self.playing = what == "play"
        self.done = command.get("n", self.done)
        self.beat(always=True)

    def reach(self, at):
        """Returns when the clock has come to ``at`` (seconds from the first ten)."""
        self.count += 1
        self.next = max(self.next, at)
        while True:
            virtual = self._virtual()
            due = at <= virtual
            if due and self.count % LOOK:
                break
            self._come()
            wait = 0.0
            if not due:
                if self.target is not None:  # the jump has arrived
                    self.target = None
                    self._hold()
                    self.beat(always=True)
                    continue
                wait = BEAT_PAUSED
                if self.playing:  # never so short that adding it to the clock changes nothing
                    wait = min(BEAT, max(LEAST, (at - virtual) / self.speed))
            begun = self.now()
            command = self.ask(wait)
            if wait:
                self.waited += self.now() - begun
            if command is not None:
                self.obey(command)
                continue
            self.beat()
            if due:
                break

    def rows(self, records):
        for record in records:
            if self.zero is None:
                self.zero = math.floor(record[0] / WINDOW) * WINDOW
            self.reach(record[0] - self.zero)
            yield record
        if self.zero is not None:  # the last ten seconds are over when the clock says so
            self.count = -1  # look at the commands once more, whatever was read before
            self.reach((math.floor(self.next / WINDOW) + 1) * WINDOW)


class Line:
    """One model with its own minute, threshold and marks; nothing is shared with another one."""

    def __init__(self, table):
        self.table, self.minute = table, models.Minute()
        self.lately = []  # (start, values, parts) of the windows the minute is the mean of
        self.points, self.spent, self.why = [], [], Counter()
        self.ready, self.marks, self.details, self.told = None, [], {}, {}
        self.periods = []

    def window(self, vector, zero):
        """The same steps, in the same order, as ``ai_trial.analyse`` takes for one window."""
        begun = time.perf_counter()
        table, start = self.table, vector.start
        values, reason = table.row(vector.named(), vector.missing, vector.quality["flags"])
        mean = None
        if values is not None:
            score = table.score(values)
            if score is None:
                reason = "too_few_usable_inputs"
            elif not math.isfinite(score):
                raise models.DeviationError("score_not_finite")
            else:
                mean = self.minute.add(start, score)
                self.lately = [w for w in self.lately if w[0] > start - models.KEEP_SECONDS]
                self.lately.append((start, values, ai_explain.parts(table, values)))
                reason = ai_trial.WARMING if mean is None else None
        over = mean is not None and mean > table.threshold
        if reason is not None:
            self.why[reason] += 1
        elif self.ready is None:
            self.ready = start
        contributions = behaviours = None
        if mean is not None:
            heard = [(v, p) for _, v, p in self.lately]
            contributions = ai_explain.tell(table, heard)
            behaviours = ai_explain.behaviours(table, heard)
        if over:
            self.details[start] = (score, values)
            self.told[start] = (contributions, behaviours)
            self.marks.append((start, start + WINDOW, (start, mean)))
            self._mark(zero)
        self.points.append((start, mean, reason, over))
        self.spent.append((time.perf_counter() - begun) * 1000)
        out = {"score": None if mean is None else round(mean, 6), "reason": reason, "over": over,
               "ms": round(self.spent[-1], 3)}  # fmt: skip
        if mean is not None:
            out |= {"contributions": contributions, "behaviours": behaviours}
        return out

    def _mark(self, zero):
        """Marks only ever touch the last period, so only that one is made anew."""
        joined = together(self.marks)
        begin, end, items = joined[-1]
        strongest = max((self.details[at][0], at) for at, _ in items)[1]
        highest = max(items, key=lambda i: (i[1], -i[0]))[0]
        contributions, behaviours = self.told[highest]
        period = {
            "from": begin - zero, "to": end - zero, "windows": len(items),
            "peak": round(max(mean for _, mean in items), 6),
            "drivers": models.drivers(self.table, self.details[strongest][1]),
            "contributions": contributions, "behaviours": behaviours,
        }  # fmt: skip
        self.periods[len(joined) - 1 :] = [period]


class Playback:
    """All models and the rules over one recording. ``tell`` gets every message at the moment it
    was calculated."""

    def __init__(self, host, tables, tell, *, refused=()):
        self.tell, self.rules = tell, ai_trial.Rules(host)
        self.host, self.lines = host, {name: Line(table) for name, table in tables.items()}
        self.refused = dict(refused)
        self.packets, self.inside, self.last = 0, Counter(), 0
        self.zero = self.end = None
        self.heard, self.said, self.windows = 0, {}, 0
        tell({"opened": {name: {"threshold": round(line.table.threshold, 6)}
                         for name, line in self.lines.items()}
              | {name: {"error": why} for name, why in self.refused.items()}})  # fmt: skip

    def _seen(self, record):
        self.packets += 1
        self.last = max(self.last, record[0])
        self.inside[int(self.last // WINDOW)] += 1
        self.rules.observe(record)

    def spoken(self, seconds):
        return ai_trial.rule_periods(self.rules.signals, self.zero, seconds)

    def summary(self, seconds):
        signals = self.rules.signals
        return {
            "checked": len(ai_trial.RULES), "periods": self.spoken(seconds),
            "signals": len(signals), "alerts": sum(s["decision"] == "alerted" for s in signals),
            "keptBack": sum(s["decision"] not in ai_trial.SPOKEN for s in signals),
            "errors": self.rules.errors,
        }  # fmt: skip

    def _seconds(self):
        """How far the recording has been read, for the ends of periods: never past the present."""
        return max(self.end or 0, math.ceil(self.last - self.zero))

    def listen(self, clock=None):
        """The clock's sign of life; a rule that has spoken since is told with it."""
        if self.zero is not None and len(self.rules.signals) != self.heard:
            self._beside(self._seconds())
        if clock is not None:
            self.tell({"clock": clock})

    def _beside(self, seconds, always=False):
        self.heard = len(self.rules.signals)
        summary = self.summary(seconds)
        if always or summary != self.said.get(None):
            self.said[None] = summary
            self.tell({"rules": summary})
        for name, line in self.lines.items():
            found = compare(line.periods, summary["periods"])
            if always or found != self.said.get(name):
                self.said[name] = found
                self.tell({"beside": {"model": name} | found})

    def _window(self, vector, busy):
        if self.zero is None:
            self.zero = vector.start
        self.windows += 1
        self.end = vector.start + WINDOW - self.zero
        _, unusable = models.row(vector.named(), vector.missing, vector.quality["flags"])
        out, marks = {}, []
        for name, line in list(self.lines.items()):
            try:
                out[name] = line.window(vector, self.zero)
            except Exception as exc:  # one model's fault is told; the others and the rules go on
                del self.lines[name]
                code = str(exc) if isinstance(exc, models.DeviationError) else "model_failed"
                self.refused[name] = code
                self.tell({"failed": {"model": name, "error": code}})
                continue
            if out[name]["over"]:
                n = len(line.periods) - 1
                marks.append({"model": name, "n": n, "period": line.periods[n]})
        index = vector.start // WINDOW
        for old in [i for i in self.inside if i < index]:
            del self.inside[old]
        self.tell({"window": {
            "at": vector.start - self.zero, "packets": self.inside.pop(index, 0),
            "unusable": unusable, "ms": round(busy(), 3), "models": out, "marks": marks,
        }})  # fmt: skip
        self._beside(self._seconds())

    def run(self, rows, pace):
        begun, before = time.perf_counter(), [0.0]

        def busy():
            """Milliseconds of work since the last window, without the time that was waited."""
            total = time.perf_counter() - begun - pace.waited
            spent, before[0] = max(0.0, total - before[0]), total
            return spent * 1000

        for vector in ai_trial.windows(pace.rows(rows), self.host, self._seen):
            self._window(vector, busy)
        self.rules.finish()
        if self.zero is None:
            raise models.DeviationError("recording_has_no_window")
        self._beside(self.end, always=True)
        self.tell({"end": {"seconds": self.end, "packets": self.packets, "windows": self.windows}})

    def answer(self, name):
        """This model's result in the words of ``ai_trial.analyse``, without its timing."""
        line, spoken = self.lines[name], self.summary(self.end)
        periods = [{k: v for k, v in p.items() if k != "behaviours"} for p in line.periods]
        return {
            "schema": ai_trial.SCHEMA, "seconds": self.end, "packets": self.packets,
            "windows": len(line.points), "scored": sum(p[1] is not None for p in line.points),
            "marked": len(line.marks), "notScored": dict(sorted(line.why.items())),
            "threshold": round(line.table.threshold, 6),
            "series": [{"at": at - self.zero, "score": None if mean is None else round(mean, 6),
                        "reason": reason, "over": over} for at, mean, reason, over in line.points],
            "unusual": periods, "rules": spoken, "comparison": compare(periods, spoken["periods"]),
        }  # fmt: skip
