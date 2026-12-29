"""Data exfiltration and unusual behaviour: how much, compared with what.

Content is never seen, so "sensitive data left" cannot be said. An activity may be declared by one
word from a fixed list; free text is refused, because an explanation can itself reveal something.
``assess_behaviour`` waits until it has a real baseline and always shows which one it used.
"""

import statistics
from collections.abc import Sequence
from datetime import UTC, datetime
from itertools import pairwise
from typing import Any

from research.coverage import contract as c
from research.detection.release_parity import module

UPLOAD = ("start", "seconds", "device", "peer", "peerExternal", "outBytes", "inBytes",
          "bothDirections", "declared")  # fmt: skip
DECLARED = ("backup", "video_upload", "file_share", "software_release")
ROLES = ("workstation", "server", "camera", "printer", "phone", "other")
WINDOW = ("start", "role", "value", "quality")
# Engineering assumptions, chosen before any data; not validated values.
MIN_DAYS = 14  # two of every weekday
MIN_COMPARABLE = 8  # windows of the same hour block and day type
MIN_GOOD_SHARE = 0.9
MAX_GAP_DAYS = 3
FAR = 6.0  # robust distances (median absolute deviation) from the median


def assess_upload(record: Any) -> c.Assessment:
    row = c.exact(record, UPLOAD)
    c.moment(row["start"])
    c.tag(row["device"])
    c.tag(row["peer"])
    rule = module("live_ids", None).OutboundVolume
    out, back = c.count(row["outBytes"]), c.optional(row, "inBytes", c.count)
    declared = c.optional(row, "declared", lambda v: c.choice(v, DECLARED))
    values: dict[str, Any] = {"outBytes": out, "inBytes": back, "ratio": None, "contentSeen": False}
    if c.count(row["seconds"]) != rule.seconds:
        return c.insufficient("exfiltration", "complete_window", **values)
    if back is None or not c.flag(row["bothDirections"]):
        # Half a conversation always looks one-sided.
        return c.insufficient("exfiltration", "both_directions", **values)
    ratio = out / max(back, 1)
    values["ratio"] = round(ratio, 2)
    heavy = out >= rule.MIN_BYTES and ratio >= rule.MIN_RATIO and c.flag(row["peerExternal"])
    if not heavy:
        return c.Assessment("exfiltration", "nothing_seen", values=values)
    if declared is not None:
        return c.Assessment("exfiltration", "expected", (f"declared_{declared}",), values=values)
    reasons = ("large_one_sided_upload", "content_and_permission_unknown")
    return c.Assessment("exfiltration", "indicator", reasons, values=values)


def _slot(at: float) -> tuple[bool, int]:
    when = datetime.fromtimestamp(at, UTC)
    return when.weekday() >= 5, when.hour // 4


def assess_behaviour(history: Sequence[Any], current: Any) -> c.Assessment:
    """One window against the same device role, day type and four-hour block (UTC)."""
    now = c.exact(current, WINDOW)
    at, role = c.moment(now["start"]), c.choice(now["role"], ROLES)
    rows = []
    for raw in history:
        h = c.exact(raw, WINDOW)
        c.choice(h["role"], ROLES)
        rows.append((c.moment(h["start"]), h["role"], c.optional(h, "value", c.number),
                     c.choice(h["quality"], ("ok", "degraded")) == "ok"))  # fmt: skip
    if any(r[0] >= at for r in rows):
        raise c.InputError("history_is_not_older")  # the future must not explain the present
    same = [r for r in rows if r[1] == role]
    good = [(when, value) for when, _, value, ok in same if ok and value is not None]
    days = sorted({int(when // 86400) for when, _ in good})
    gap = max((b - a for a, b in pairwise(days)), default=0)
    like = [value for when, value in good if _slot(when) == _slot(at)]
    values: dict[str, Any] = {
        "daysNeeded": MIN_DAYS, "days": len(days), "comparableWindows": len(like),
        "comparableNeeded": MIN_COMPARABLE, "goodShare": None, "baseline": None, "distance": None,
        "slot": {"weekend": _slot(at)[0], "hourBlockUtc": _slot(at)[1] * 4},
    }  # fmt: skip
    missing = []
    if same:
        values["goodShare"] = round(len(good) / len(same), 4)
    if len(days) < MIN_DAYS or gap > MAX_GAP_DAYS:
        missing.append("two_weeks_of_history")
    if same and len(good) / len(same) < MIN_GOOD_SHARE:
        missing.append("reliable_measurements")
    if len(like) < MIN_COMPARABLE:
        missing.append("same_time_of_day_and_week")
    if now["quality"] != "ok" or now["value"] is None:
        missing.append("a_reliable_current_value")
    if missing:
        return c.insufficient("unusual_behaviour", *missing, **values)
    middle = statistics.median(like)
    spread = statistics.median([abs(v - middle) for v in like])
    values["baseline"] = {"median": middle, "medianDeviation": spread, "windows": len(like),
                          "lowest": min(like), "highest": max(like)}  # fmt: skip
    value = c.number(now["value"])
    if spread == 0:
        # Every earlier value was the same: a distance in units of zero has no meaning.
        same_value = value == middle
        if same_value:
            return c.Assessment("unusual_behaviour", "nothing_seen", values=values)
        return c.insufficient("unusual_behaviour", "variation_in_the_history", **values)
    distance = abs(value - middle) / spread
    values["distance"] = round(distance, 2)
    if distance < FAR:
        return c.Assessment("unusual_behaviour", "nothing_seen", values=values)
    reasons = ("far_from_its_own_past", "different_is_not_harmful")
    return c.Assessment("unusual_behaviour", "indicator", reasons, values=values)
