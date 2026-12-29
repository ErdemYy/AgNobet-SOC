"""MASTER-13. One stored recording through a trained model and the eight rules, side by side.

The packets are read once. The rules see what a live capture would give them, in a pipeline and an
alert book that live only in this object; the model sees the 10 s windows of the product's own
extractor. Nothing here opens a network, writes a file, or knows an alert, a session or the live
path. The answer holds offsets, counts, codes and measured values: no address, port, name or clock
time.

The command line (``research/ai/trials.py``), the application's worker (``ai_trial_worker.py``) and
the experiment call this same code."""

import math
import secrets
import time
from collections import Counter
from datetime import datetime
from ipaddress import ip_address

import ai_explain
import ai_trial_models as models
from ai_periods import JOIN, compare, meets, together  # noqa: F401 - part of this module's names
from capture import endpoints
from live_alerts import AlertEngine
from live_ids import LiveIdsPipeline, hmac_mask

SCHEMA = "agnobet-model-trial-v1"
WINDOW = 10
RULES = (
    "portscan_behavior",
    "auth_abuse_rate",
    "beacon_periodicity",
    "dns_anomaly",
    "outbound_volume",
    "single_source_flood",
    "udp_icmp_flood",
    "distributed_flood",
)
SPOKEN = ("alerted", "merged")  # what a user would have seen as an alert or as part of one
WARMING = "too_few_in_last_minute"
STEP = 2_000  # packets between two looks at "stop"


class Stopped(Exception):
    pass


class Rules:
    """V1's eight detectors and its alert book, with packet time as the clock."""

    def __init__(self, host):
        self.clock, self.signals, self.errors = 0.0, [], 0
        self.book = AlertEngine(None, clock=lambda: self.clock)
        self.pipe = LiveIdsPipeline(
            source="offline_replay",
            mask=hmac_mask(secrets.token_bytes(32)),
            evidence={},
            local=[host],
            sink=self._signal,
        )

    def _signal(self, signal):
        window = signal["window"]
        begin, end = (datetime.fromisoformat(window[k]).timestamp() for k in ("start", "end"))
        decision = self.book.ingest(signal)["decision"]
        self.signals.append(
            {"detector": signal["detector"], "from": begin, "to": end, "decision": decision}
        )

    def observe(self, record):
        self.clock = max(self.clock, record[0])
        try:
            self.pipe.observe(record)
        except (ValueError, KeyError, OSError):
            self.errors += 1  # as in the capture: one unreadable packet does not end the session

    def finish(self):
        self.pipe.finish()
        return self.signals


def windows(rows, host, seen=lambda record: None):
    """The product extractor's v2 windows; ``seen`` gets every record on its way."""
    from research.ai.fast import FastWindows

    def passing():
        for record in rows:
            seen(record)
            yield record

    made = FastWindows([ip_address(host)], endpoints)
    for _, vector in made.run(passing()):
        yield vector
    for _, vector in made.finish_pairs():
        yield vector


def rule_periods(signals, zero, seconds):
    """One line for each detector and period in which it spoke: ``from`` and ``to`` are the moments
    of its signals, ``since`` is where the evidence of the first one begins. The evidence of a rule
    for regular connections can reach back for hours; what a model marks somewhere in those hours
    was not said by the rule. A signal kept back (shadow, abstention, rate limit) is counted
    elsewhere, not shown as an alert."""
    out = []
    for name in RULES:
        marks = [
            (s["to"] - zero, s["to"] - zero, s)
            for s in signals
            if s["detector"] == name and s["decision"] in SPOKEN
        ]
        for begin, end, spoken in together(marks):
            out.append(
                {
                    "detector": name,
                    "since": max(0, math.floor(min(s["from"] for s in spoken) - zero)),
                    "from": min(seconds, max(0, math.floor(begin))),
                    "to": min(seconds, math.ceil(end)),
                    "signals": len(spoken),
                    "alerts": sum(s["decision"] == "alerted" for s in spoken),
                }
            )
    return sorted(out, key=lambda p: (p["from"], p["detector"]))


def middle(values, q):
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(q * len(ordered)))], 4) if ordered else None


def analyse(rows, host, table, *, progress=lambda packets: None, stopped=lambda: False):
    """Everything the page and the command line show about one model and one recording."""
    begun = time.perf_counter()
    rules, minute = Rules(host), models.Minute()
    count = 0
    first = last = None

    def seen(record):
        nonlocal count, first, last
        count += 1
        first = record[0] if first is None else first
        last = record[0]
        rules.observe(record)
        if count % STEP == 0:
            if stopped():
                raise Stopped
            progress(count)

    points, spent, why = [], [], Counter()
    details, lately, minutes = {}, [], {}  # ``minutes``: the windows a marked score is the mean of
    ready = None
    for vector in windows(rows, host, seen):
        clock = time.perf_counter()
        values, reason = table.row(vector.named(), vector.missing, vector.quality["flags"])
        mean = None
        if values is not None:
            score = table.score(values)
            if score is None:
                reason = "too_few_usable_inputs"
            elif not math.isfinite(score):
                raise models.DeviationError("score_not_finite")
            else:
                mean = minute.add(vector.start, score)
                lately = [w for w in lately if w[0] > vector.start - models.KEEP_SECONDS]
                lately.append((vector.start, values))
                reason = WARMING if mean is None else None
        spent.append((time.perf_counter() - clock) * 1000)
        over = mean is not None and mean > table.threshold
        if reason is not None:
            why[reason] += 1
        elif ready is None:
            ready = vector.start
        if over:
            details[vector.start] = (score, values)
            minutes[vector.start] = [v for _, v in lately]
        points.append((vector.start, mean, reason, over))
    signals = rules.finish()
    if not points:
        raise models.DeviationError("recording_has_no_window")
    zero = points[0][0]
    seconds = points[-1][0] + WINDOW - zero
    unusual = []
    marks = [(at, at + WINDOW, (at, mean)) for at, mean, _, over in points if over]
    for begin, end, items in together(marks):
        strongest = max((details[at][0], at) for at, _ in items)[1]
        highest = max(items, key=lambda i: (i[1], -i[0]))[0]
        unusual.append(
            {
                "from": begin - zero,
                "to": end - zero,
                "windows": len(items),
                "peak": round(max(mean for _, mean in items), 6),
                "drivers": models.drivers(table, details[strongest][1]),
                "contributions": ai_explain.tell(
                    table, [(v, ai_explain.parts(table, v)) for v in minutes[highest]]
                ),
            }
        )
    spoken = rule_periods(signals, zero, seconds)
    scored = sum(mean is not None for _, mean, _, _ in points)
    return {
        "schema": SCHEMA,
        "seconds": seconds,
        "packets": count,
        "windows": len(points),
        "scored": scored,
        "marked": len(marks),
        "notScored": dict(sorted(why.items())),
        "threshold": round(table.threshold, 6),
        "series": [
            {
                "at": at - zero,
                "score": None if mean is None else round(mean, 6),
                "reason": reason,
                "over": over,
            }
            for at, mean, reason, over in points
        ],
        "unusual": unusual,
        "rules": {
            "checked": len(RULES),
            "periods": spoken,
            "signals": len(signals),
            "alerts": sum(s["decision"] == "alerted" for s in signals),
            "keptBack": sum(s["decision"] not in SPOKEN for s in signals),
            "errors": rules.errors,
        },
        "comparison": compare(unusual, spoken),
        "timing": {
            "firstScoreAfterSeconds": None if ready is None else ready + WINDOW - zero,
            "scoreMs": {"p50": middle(spent, 0.5), "p95": middle(spent, 0.95)},
            "totalMs": round((time.perf_counter() - begun) * 1000, 1),
        },
    }
