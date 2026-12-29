"""DETECT-01A. Offline shadow review of DoS/DDoS evidence for one target. No runtime hooks.

The V1 flood detectors in ``deploy/professional-live/live_ids.py`` stay authoritative. This module
re-reads the same packets and keeps apart what V1 folds together: traffic intensity, visibility,
evidence sufficiency, sensor health, visible versus independent sources, repeated SYN packets,
answered connection attempts, a candidate and a verified alarm. Thresholds are copied from V1 at
call time (``Thresholds.from_v1``). Nothing here is tuned to a recording, emits a signal or alarms.
"""

import math
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from ipaddress import ip_address
from typing import Any, Literal

type Record = tuple[float, int, bytes]
type Coverage = Literal["unknown", "incomplete", "both_directions"]
type Attribution = Literal["unverified", "declared_independent"]
type Health = Literal["unknown", "degraded", "healthy"]
type Disposition = Literal["no_candidate", "candidate", "abstain"]
type FloodClass = Literal["none", "dos", "ddos", "flood_unattributed"]

TCP_SYN, TCP_ACK = 0x02, 0x10
MAX_REVERSE = 50_000  # Same order as V1 conversation tables. Overflow is reported, never hidden.
MAX_TUPLES = 65_536
COVERAGES = ("unknown", "incomplete", "both_directions")
ATTRIBUTIONS = ("unverified", "declared_independent")
HEALTHS = ("unknown", "degraded", "healthy")


@dataclass(frozen=True)
class Thresholds:
    """Frozen V1 operating points. Never fitted here."""

    seconds: int
    single_packets: int
    single_attempts: int
    dist_sources: int
    dist_packets: int
    dist_top_share: float
    dist_unsolicited_share: float
    udp_pps: int
    icmp_pps: int
    protocol_share: float
    reply_ratio: float

    @classmethod
    def from_v1(cls, ids: Any) -> "Thresholds":
        single, many, rate = ids.SingleSourceFlood, ids.DistributedFlood, ids.UdpIcmpFlood
        if not single.seconds == many.seconds == rate.seconds:
            raise ValueError("V1 flood windows differ")
        return cls(
            seconds=single.seconds,
            single_packets=single.MIN_PACKETS,
            single_attempts=single.MIN_NEW_CONNECTIONS,
            dist_sources=many.MIN_SOURCES,
            dist_packets=many.MIN_PACKETS,
            dist_top_share=many.MAX_TOP_SHARE,
            dist_unsolicited_share=many.MIN_UNSOLICITED_SHARE,
            udp_pps=rate.MIN_UDP_PPS,
            icmp_pps=rate.MIN_ICMP_PPS,
            protocol_share=rate.MIN_PROTOCOL_SHARE,
            reply_ratio=rate.MAX_REPLY_RATIO,
        )


@dataclass
class _Window:
    inbound: int = 0
    outbound: int = 0
    tcp: int = 0
    udp: int = 0
    icmp: int = 0
    other: int = 0
    syn_raw: int = 0
    udp_prior: int = 0
    udp_unmatched: int = 0
    udp_replies: int = 0
    incomplete: int = 0
    regressions: int = 0
    capacity: bool = False
    syn_tuples: set[tuple[str, int, int]] = field(default_factory=set)
    synack_tuples: set[tuple[str, int, int]] = field(default_factory=set)
    packets: Counter[str] = field(default_factory=Counter)
    syn: Counter[str] = field(default_factory=Counter)
    syn_unique: Counter[str] = field(default_factory=Counter)
    unsolicited: Counter[str] = field(default_factory=Counter)  # SYN + ICMP
    udp_open: Counter[str] = field(default_factory=Counter)  # UDP without a prior reverse tuple


@dataclass(frozen=True)
class WindowReview:
    """One target and one V1-aligned window. Counts, never addresses."""

    start: float
    observed_seconds: float
    complete_window: bool
    # Intensity
    inbound_packets: int
    protocol_packets: dict[str, int]
    # Visibility
    outbound_packets: int
    coverage: Coverage
    # Repeats and connection observations
    syn_raw: int
    syn_unique_tuples: int
    syn_repeats: int
    syn_answered_tuples: int
    # UDP direction evidence
    udp_prior_reverse: int
    udp_unmatched: int
    # Sources
    visible_sources: int
    independent_sources: int | None
    top_source_packets: int
    top_source_syn_raw: int
    top_source_syn_unique: int
    distributed: dict[str, dict[str, float | int | bool]]
    # Quality and health
    incomplete_headers: int
    order_regressions: int
    state_capacity_hit: bool
    sensor_health: Health
    # Decision. A candidate is never a verified alarm in this module.
    disposition: Disposition
    flood_class: FloodClass
    evidence_level: str
    reasons: tuple[str, ...]
    verified_alarm: bool = False
    verification: str = "requires_independent_confirmation"


def _distributed(
    counts: Counter[str], total: int, t: Thresholds
) -> dict[str, dict[str, float | int | bool]]:
    unsolicited = counts.total()
    top = counts.most_common(1)[0][1] if counts else 0
    top_share = top / unsolicited if unsolicited else 0.0
    share = unsolicited / total if total else 0.0
    return {
        "visible_sources": {
            "observed": len(counts),
            "threshold": t.dist_sources,
            "met": len(counts) >= t.dist_sources,
        },
        "unsolicited_packets": {
            "observed": unsolicited,
            "threshold": t.dist_packets,
            "met": unsolicited >= t.dist_packets,
        },
        "top_source_share": {
            "observed": round(top_share, 4),
            "threshold": t.dist_top_share,
            "met": bool(counts) and top_share <= t.dist_top_share,
        },
        "unsolicited_share": {
            "observed": round(share, 4),
            "threshold": t.dist_unsolicited_share,
            "met": share >= t.dist_unsolicited_share,
        },
    }


def _met(conditions: dict[str, dict[str, float | int | bool]]) -> bool:
    return all(bool(c["met"]) for c in conditions.values())


class FloodReview:
    """Streaming form of :func:`review_floods`. Keeps counters, never packets."""

    def __init__(
        self,
        *,
        target: str,
        endpoints: Callable[[bytes, int], Any],
        thresholds: Thresholds,
        interval: tuple[float, float],
        coverage: Coverage = "unknown",
        attribution: Attribution = "unverified",
        health: Health = "unknown",
    ) -> None:
        if coverage not in COVERAGES:
            raise ValueError("unknown coverage declaration")
        if attribution not in ATTRIBUTIONS:
            raise ValueError("unknown attribution declaration")
        if health not in HEALTHS:
            raise ValueError("unknown sensor health")
        low, high = interval
        if not (math.isfinite(low) and math.isfinite(high) and low < high):
            raise ValueError("invalid interval")
        self.host = ip_address(target)
        self.endpoints = endpoints
        self.t = thresholds
        self.low, self.high = low, high
        self.interval = interval
        self.coverage: Coverage = coverage
        self.attribution: Attribution = attribution
        self.health: Health = health
        self.reverse: dict[tuple[str, int, int], float] = {}
        self.windows: dict[int, _Window] = {}
        self.reverse_full = False
        self.previous = -math.inf

    def observe(self, stamp: float, wire: int, frame: bytes) -> None:
        if not math.isfinite(stamp):
            raise ValueError("invalid packet time")
        if not self.low <= stamp < self.high:
            return
        row = self.endpoints(frame, wire)
        if row is None or self.host not in (row.src, row.dst) or row.src == row.dst:
            return
        w = self.windows.setdefault(int(stamp // self.t.seconds), _Window())
        if stamp < self.previous:
            w.regressions += 1
        self.previous = max(self.previous, stamp)
        proto = row.protocol
        if proto in ("TCP", "UDP") and not row.transport_complete:
            w.incomplete += 1
            return
        if row.src == self.host:
            w.outbound += 1
            peer = str(row.dst)
            if proto == "UDP":
                key = (peer, row.dport, row.sport)
                if key not in self.reverse:
                    if len(self.reverse) >= MAX_REVERSE:
                        self.reverse_full = True
                    else:
                        self.reverse[key] = stamp
                if w.udp_open[peer]:
                    w.udp_replies += 1
            elif proto == "TCP" and row.tcp_flags & (TCP_SYN | TCP_ACK) == TCP_SYN | TCP_ACK:
                if len(w.synack_tuples) >= MAX_TUPLES:
                    w.capacity = True
                else:
                    w.synack_tuples.add((peer, row.dport, row.sport))
            return
        src = str(row.src)
        w.inbound += 1
        w.packets[src] += 1
        if proto == "TCP":
            w.tcp += 1
            if row.tcp_flags & (TCP_SYN | TCP_ACK) == TCP_SYN:
                w.syn_raw += 1
                w.syn[src] += 1
                w.unsolicited[src] += 1
                key = (src, row.sport, row.dport)
                if key not in w.syn_tuples:
                    if len(w.syn_tuples) >= MAX_TUPLES:
                        w.capacity = True
                    else:
                        w.syn_tuples.add(key)
                        w.syn_unique[src] += 1
        elif proto == "UDP":
            w.udp += 1
            if self.reverse.get((src, row.sport, row.dport), math.inf) < stamp:
                w.udp_prior += 1
            else:
                w.udp_unmatched += 1
                w.udp_open[src] += 1
        elif proto in ("ICMP", "ICMPv6"):
            w.icmp += 1
            w.unsolicited[src] += 1
        else:
            w.other += 1

    def finish(self) -> list[WindowReview]:
        t = self.t
        first, last = int(self.low // t.seconds), int((self.high - 1e-9) // t.seconds)
        return [
            _decide(
                key * t.seconds,
                self.windows.get(key, _Window()),
                t,
                self.interval,
                self.coverage,
                self.attribution,
                self.health,
                self.reverse_full,
            )
            for key in range(first, last + 1)
        ]


def review_floods(
    records: Iterable[Record],
    *,
    target: str,
    endpoints: Callable[[bytes, int], Any],
    thresholds: Thresholds,
    interval: tuple[float, float],
    coverage: Coverage = "unknown",
    attribution: Attribution = "unverified",
    health: Health = "unknown",
) -> list[WindowReview]:
    """Review every V1 window touching ``interval`` for traffic to and from ``target``.

    ``interval`` is the recording's declared [start, end). ``coverage``, ``attribution`` and
    ``health`` come from provenance and are independent inputs. A healthy sensor cannot supply a
    missing direction, and visible addresses never prove independent senders.
    """
    review = FloodReview(
        target=target,
        endpoints=endpoints,
        thresholds=thresholds,
        interval=interval,
        coverage=coverage,
        attribution=attribution,
        health=health,
    )
    for stamp, wire, frame in records:
        review.observe(stamp, wire, frame)
    return review.finish()


def _decide(
    start: float,
    w: _Window,
    t: Thresholds,
    interval: tuple[float, float],
    coverage: Coverage,
    attribution: Attribution,
    health: Health,
    reverse_full: bool,
) -> WindowReview:
    end = start + t.seconds
    observed = max(0.0, min(end, interval[1]) - max(start, interval[0]))
    complete = observed >= t.seconds
    direction_ok = coverage == "both_directions" and not reverse_full
    verified = w.unsolicited.copy()
    if direction_ok:
        verified.update(w.udp_open)
    everything = w.unsolicited + w.udp_open
    dist_verified = _distributed(verified, w.inbound, t)
    dist_all = _distributed(everything, w.inbound, t)
    top_src, top_packets = w.packets.most_common(1)[0] if w.packets else ("", 0)
    single = top_packets >= t.single_packets and w.syn[top_src] >= t.single_attempts
    distinct = w.syn_unique[top_src] >= t.single_attempts
    floor = t.seconds
    icmp_rate = (
        w.icmp >= t.icmp_pps * floor and w.inbound > 0 and w.icmp / w.inbound >= t.protocol_share
    )
    udp_rate = (
        w.udp_unmatched >= t.udp_pps * floor
        and w.inbound > 0
        and w.udp_unmatched / w.inbound >= t.protocol_share
        and w.udp_replies / w.udp_unmatched <= t.reply_ratio
    )
    quality = []
    if w.incomplete:
        quality.append("incomplete_transport_headers")
    if w.regressions:
        quality.append("time_order_regression")
    if w.capacity:
        quality.append("state_capacity")
    reasons: list[str] = list(quality)
    disposition: Disposition
    flood_class: FloodClass = "none"
    level = "none"

    def by_sources(sources: int) -> FloodClass:
        if sources >= t.dist_sources:
            return "ddos"
        return "dos" if attribution == "declared_independent" else "flood_unattributed"

    if quality:
        disposition = "abstain"
    elif _met(dist_verified):
        disposition, flood_class, level = "candidate", "ddos", "four_distributed_conditions"
        if attribution == "unverified":
            reasons.append("visible_sources_may_be_spoofed")
    elif _met(dist_all):
        disposition = "abstain"
        reasons.append("udp_direction_unverified")
    elif single:
        disposition, flood_class = "candidate", by_sources(1)
        level = "rate_and_distinct_attempts" if distinct else "rate_with_repeated_syn"
        if flood_class == "flood_unattributed":
            reasons.append("nat_may_hide_senders")
    elif icmp_rate:
        disposition, flood_class, level = "candidate", by_sources(len(w.unsolicited)), "icmp_rate"
    elif udp_rate and direction_ok:
        disposition, flood_class, level = "candidate", by_sources(len(w.udp_open)), "udp_rate"
    elif udp_rate:
        disposition = "abstain"
        reasons.append("udp_direction_unverified")
    elif not complete:
        disposition = "abstain"
        reasons.append("partial_window")
    elif health == "degraded":
        disposition = "abstain"
        reasons.append("sensor_degraded")
    else:
        disposition = "no_candidate"
    if disposition == "candidate" and w.syn_raw and len(w.synack_tuples & w.syn_tuples):
        reasons.append("handshakes_answered")
    answered = len(w.synack_tuples & w.syn_tuples)
    return WindowReview(
        start=start,
        observed_seconds=round(observed, 6),
        complete_window=complete,
        inbound_packets=w.inbound,
        protocol_packets={"TCP": w.tcp, "UDP": w.udp, "ICMP": w.icmp, "other": w.other},
        outbound_packets=w.outbound,
        coverage=coverage,
        syn_raw=w.syn_raw,
        syn_unique_tuples=len(w.syn_tuples),
        syn_repeats=w.syn_raw - len(w.syn_tuples),
        syn_answered_tuples=answered,
        udp_prior_reverse=w.udp_prior,
        udp_unmatched=w.udp_unmatched,
        visible_sources=len(w.packets),
        independent_sources=len(w.packets) if attribution == "declared_independent" else None,
        top_source_packets=top_packets,
        top_source_syn_raw=w.syn[top_src],
        top_source_syn_unique=w.syn_unique[top_src],
        distributed=dist_verified,
        incomplete_headers=w.incomplete,
        order_regressions=w.regressions,
        state_capacity_hit=w.capacity or reverse_full,
        sensor_health=health,
        disposition=disposition,
        flood_class=flood_class,
        evidence_level=level,
        reasons=tuple(reasons),
    )
