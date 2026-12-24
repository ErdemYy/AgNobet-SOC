"""C2 beaconing and botnet membership.

Regular connections are common: updates, time sync, monitoring. ``assess_beacon`` uses the product's
own numbers (``Beacon``): 8 starts are 7 intervals, and fewer is no answer. ``assess_botnet`` is an
offline contract for several devices and sources; one sign on one device never becomes membership.
"""

import statistics
from collections import defaultdict
from collections.abc import Sequence
from itertools import pairwise
from typing import Any

from research.coverage import contract as c
from research.detection.release_parity import module

DECLARED = ("update", "time_sync", "monitoring", "backup", "messaging")
BEACON = ("client", "peer", "starts", "observedSeconds", "declaredService")
SIGN = ("device", "kind", "source", "peer", "start", "end")
KINDS = ("periodic_connection", "missing_name_burst", "shared_unusual_peer", "endpoint_alert",
         "reputation_listing")  # fmt: skip
SOURCES = ("network_sensor", "resolver_log", "endpoint_agent", "reputation_list")
TOGETHER_SECONDS = 24 * 3600.0  # signs further apart are not joined; an assumption


def assess_beacon(record: Any) -> c.Assessment:
    row = c.exact(record, BEACON)
    c.tag(row["client"])
    c.tag(row["peer"])
    rule = module("live_ids", None).Beacon
    declared = c.optional(row, "declaredService", lambda v: c.choice(v, DECLARED))
    starts = [c.number(s) for s in row["starts"]]
    if starts != sorted(starts):
        raise c.InputError("starts_not_in_order")
    span = c.number(row["observedSeconds"])
    values: dict[str, Any] = {
        "starts": len(starts), "startsNeeded": rule.MIN_STARTS,
        "intervals": max(0, len(starts) - 1), "intervalsNeeded": rule.MIN_STARTS - 1,
        "observedSeconds": span, "meanInterval": None, "variation": None,
    }  # fmt: skip
    if len(starts) < rule.MIN_STARTS:
        return c.insufficient("c2_beacon", "enough_connection_starts", **values)
    gaps = [b - a for a, b in pairwise(starts)]
    mean = statistics.fmean(gaps)
    variation = statistics.pstdev(gaps) / mean if mean else None
    values |= {
        "meanInterval": round(mean, 3),
        "variation": None if variation is None else round(variation, 4),
    }
    regular = (
        variation is not None
        and variation <= rule.MAX_CV
        and rule.MIN_PERIOD <= mean <= rule.MAX_PERIOD
    )
    if not regular:
        return c.Assessment("c2_beacon", "nothing_seen", ("not_regular",), values=values)
    if declared is not None:
        return c.Assessment("c2_beacon", "expected", (f"declared_{declared}",), values=values)
    reasons = ("regular_connection", "regular_is_not_proof_of_control")
    return c.Assessment("c2_beacon", "indicator", reasons, values=values)


def assess_botnet(signs: Sequence[Any], *, devices_in_view: int) -> c.Assessment:
    """Several devices, the same peer, at least two independent sources, close in time."""
    rows = []
    for raw in signs:
        row = c.exact(raw, SIGN)
        start, end = c.moment(row["start"]), c.moment(row["end"])
        if end < start:
            raise c.InputError("time_not_utc")
        rows.append((c.tag(row["device"]), c.choice(row["kind"], KINDS),
                     c.choice(row["source"], SOURCES), c.tag(row["peer"]), start, end))  # fmt: skip
    values: dict[str, Any] = {"signs": len(rows), "devicesInView": c.count(devices_in_view),
                              "membership": None}  # fmt: skip
    if devices_in_view < 2:
        return c.insufficient("botnet", "several_devices", **values)
    if len({r[2] for r in rows}) < 2 and rows:
        return c.insufficient("botnet", "second_independent_source", **values)
    if not rows:
        return c.Assessment("botnet", "nothing_seen", values=values)
    groups = defaultdict(list)
    for r in rows:
        groups[r[3]].append(r)
    best: tuple[int, int] = (0, 0)
    for group in groups.values():
        group.sort(key=lambda r: r[4])
        for i, first in enumerate(group):
            near = [r for r in group[i:] if r[4] - first[4] <= TOGETHER_SECONDS]
            best = max(best, (min(2, len({r[2] for r in near})), len({r[0] for r in near})))
    values |= {"sourcesOnOnePeer": best[0], "devicesOnOnePeer": best[1]}
    if best[0] >= 2 and best[1] >= 2:
        reasons = ("devices_and_sources_agree_on_one_peer", "membership_needs_endpoint_evidence")
        return c.Assessment("botnet", "corroborated", reasons, values=values)
    return c.Assessment("botnet", "indicator", ("signs_do_not_meet",), values=values)
