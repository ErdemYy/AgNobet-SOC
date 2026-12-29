"""Offline diagnostics for one target and one bounded replay window. No runtime hooks."""

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from ipaddress import ip_address
from typing import Any, Literal

type Record = tuple[float, int, bytes]
type Coverage = Literal["unknown", "incomplete", "both_directions"]


@dataclass(frozen=True)
class UdpReview:
    inbound: int
    prior_reverse: int
    incomplete_headers: int
    evidence: str
    disposition: Literal["abstain", "prior_contact"]


def review_udp(
    records: Iterable[Record],
    *,
    target: str,
    start: float,
    seconds: int,
    endpoints: Callable[[bytes, int], Any],
    coverage: Coverage = "unknown",
) -> UdpReview:
    """Review supplied history and [start, end). Coverage comes from fixture provenance.

    Match a reverse address/port tuple strictly before each inbound datagram. A match
    indicates observed contact only. No inference of intent, sensor health or packet loss.
    """
    if coverage not in ("unknown", "incomplete", "both_directions"):
        raise ValueError("unknown coverage declaration")
    if not math.isfinite(start) or type(seconds) is not int or seconds <= 0:
        raise ValueError("invalid window")
    host = ip_address(target)
    first: dict[tuple[str, int, int], float] = {}
    inbound = prior = incomplete = 0
    reverse_seen = ambiguous = False
    previous = -math.inf
    for stamp, wire, frame in records:
        if not math.isfinite(stamp):
            raise ValueError("invalid packet time")
        if stamp >= start + seconds:
            continue
        ambiguous |= stamp < previous
        previous = stamp
        row = endpoints(frame, wire)
        if row is None or row.protocol != "UDP" or host not in (row.src, row.dst):
            continue
        if not row.transport_complete:
            incomplete += 1
            continue
        if row.src == row.dst:
            ambiguous = True
        elif row.src == host:
            reverse_seen = True
            first.setdefault((str(row.dst), row.dport, row.sport), stamp)
        elif stamp >= start:
            inbound += 1
            key = (str(row.src), row.sport, row.dport)
            if first.get(key, math.inf) < stamp:
                prior += 1

    if incomplete:
        evidence = "incomplete_headers"
    elif ambiguous:
        evidence = "ambiguous_order"
    elif not inbound:
        evidence = "no_inbound"
    elif prior == inbound:
        evidence = "prior_reverse_observed"
    elif prior:
        evidence = "partial_reverse"
    elif reverse_seen:
        evidence = "unmatched_reverse"
    else:
        evidence = "one_way_observed"
    # Conservative counterfactual for an offline review, never an AlertEngine decision.
    # Even full two-way visibility cannot establish that a one-way stream is malicious.
    matched = coverage == "both_directions" and evidence == "prior_reverse_observed"
    return UdpReview(
        inbound, prior, incomplete, evidence, "prior_contact" if matched else "abstain"
    )
