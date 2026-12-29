"""AI-01. One versioned feature extractor for live capture and offline replay. Research only.

Unit: one local host and one 10 s tumbling window on packet time (aligned with the V1 rules).
Input: the sensor's own records ``(timestamp, wire length, frame prefix up to 128 bytes)`` decoded
by the sensor's own header parser, which the caller injects. Training from a recording and
inference on a capture therefore run the same code on the same view of a packet.

A value that the capture cannot support is ``None`` with a reason in ``missing``; it is never
replaced by zero. Zero means "observed, and there was none". Addresses, port numbers, clock time,
labels and data set names never enter the vector: the window start and the opaque host index are
metadata for grouping. Data quality is reported beside the vector and is not a model input, since
it describes the capture and would identify the data set.

Nothing here emits a signal, raises an alarm or is imported by the product.
"""

import hashlib
import json
import math
from collections import Counter, OrderedDict, deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from statistics import median
from typing import Any

SCHEMA = "agnobet-live-window-v1"
SNAPLEN = 128
WINDOW_SECONDS = 10
GRACE_SECONDS = 3  # a connection attempt may be answered shortly after its window ends
FLOW_TTL_SECONDS = 30  # same idle limit as the sensor's flow table
REGRESSION_SECONDS = 1.0  # same tolerance as V1
BASELINE_MIN, BASELINE_MAX = 12, 60  # windows: 2 to 10 minutes of the host's own recent past
SCALE_FLOOR = 0.25  # in log1p units; keeps a constant baseline from giving an infinite score
MAX_HOSTS = 64
MAX_FLOWS = 120_000
MAX_STATE = 200_000  # distinct peers and ports held by all open windows together
US = 1_000_000
SYN, ACK, RST, FIN = 0x02, 0x10, 0x04, 0x01
type Record = tuple[float, int, bytes]
type Decoder = Callable[[bytes, int], Any]


@dataclass(frozen=True)
class Spec:
    name: str
    group: str
    unit: str


SPECS = tuple(
    Spec(*row)
    for row in (
        ("packets_per_second", "volume", "1/s"),
        ("ip_bytes_per_second", "volume", "B/s"),
        ("mean_ip_packet_bytes", "volume", "B"),
        ("peak_second_packet_share", "volume", "share"),
        ("inbound_packet_share", "direction", "share"),
        ("inbound_byte_share", "direction", "share"),
        ("tcp_packet_share", "protocol", "share"),
        ("udp_packet_share", "protocol", "share"),
        ("icmp_packet_share", "protocol", "share"),
        ("iat_mean_ms", "timing", "ms"),
        ("iat_cv", "timing", "ratio"),
        ("iat_max_ms", "timing", "ms"),
        ("active_flows", "flow", "count"),
        ("packets_per_flow", "flow", "ratio"),
        ("new_flow_share", "flow", "share"),
        ("flow_age_mean_s", "flow", "s"),
        ("flow_age_max_s", "flow", "s"),
        ("tcp_attempts_out", "connection", "count"),
        ("tcp_attempts_in", "connection", "count"),
        ("syn_repeat_share", "connection", "share"),
        ("tcp_reset_packet_share", "connection", "share"),
        ("attempts_out_refused_share", "failure", "share"),
        ("attempts_out_unanswered_share", "failure", "share"),
        ("attempts_in_refused_share", "failure", "share"),
        ("attempts_in_unanswered_share", "failure", "share"),
        ("remote_hosts", "diversity", "count"),
        ("remote_hosts_contacted", "diversity", "count"),
        ("remote_ports_contacted", "diversity", "count"),
        ("local_ports_targeted", "diversity", "count"),
        ("top_remote_packet_share", "diversity", "share"),
        ("remote_host_entropy_bits", "diversity", "bit"),
        ("log_packets_vs_previous", "change", "ln ratio"),
        ("log_bytes_vs_previous", "change", "ln ratio"),
        ("z_packets", "deviation", "robust z"),
        ("z_bytes", "deviation", "robust z"),
        ("z_remote_hosts", "deviation", "robust z"),
        ("z_tcp_attempts", "deviation", "robust z"),
    )
)
FEATURES = tuple(s.name for s in SPECS)
_CONSTANTS = {
    "snaplen": SNAPLEN,
    "window": WINDOW_SECONDS,
    "grace": GRACE_SECONDS,
    "flowTtl": FLOW_TTL_SECONDS,
    "baseline": [BASELINE_MIN, BASELINE_MAX],
    "scaleFloor": SCALE_FLOOR,
    "maxFlows": MAX_FLOWS,
    "maxState": MAX_STATE,
}
# A model must store this digest and refuse vectors with another one.
SCHEMA_SHA256 = hashlib.sha256(
    json.dumps(
        [SCHEMA, [[s.name, s.group, s.unit] for s in SPECS], _CONSTANTS],
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
).hexdigest()


class FeatureError(ValueError):
    pass


@dataclass(frozen=True)
class WindowVector:
    host: int  # opaque index inside this capture; for grouping only
    start: int  # UTC epoch seconds of the window; for grouping and splitting only
    values: tuple[float | None, ...]
    missing: dict[str, str]
    quality: dict[str, Any]
    schema: str = SCHEMA
    schema_sha256: str = SCHEMA_SHA256

    def row(self) -> list[float]:
        """Model input in FEATURES order. Missing is NaN, never zero."""
        return [math.nan if v is None else v for v in self.values]

    def named(self) -> dict[str, float | None]:
        return dict(zip(FEATURES, self.values, strict=True))


@dataclass(slots=True)
class _Flow:
    origin: Any
    first: int
    last: int
    start_observed: bool
    attempt: int | None = None  # window index of the initial SYN
    outcome: str | None = None  # answered | refused
    closed: bool = False


@dataclass(slots=True)
class _Host:
    packets: list[int] = field(default_factory=lambda: [0, 0])  # outbound, inbound
    size: list[int] = field(default_factory=lambda: [0, 0])
    no_length: int = 0
    protocols: Counter[str] = field(default_factory=Counter)
    transport: int = 0
    incomplete: int = 0
    seconds: Counter[int] = field(default_factory=Counter)
    last: int | None = None
    gaps: int = 0
    gap_mean: float = 0.0
    gap_m2: float = 0.0
    gap_max: int = 0
    syn: int = 0
    syn_repeat: int = 0
    resets: int = 0
    attempts: list[int] = field(default_factory=lambda: [0, 0])
    answered: list[int] = field(default_factory=lambda: [0, 0])
    refused: list[int] = field(default_factory=lambda: [0, 0])
    remotes: Counter[Any] = field(default_factory=Counter)
    contacted: set[Any] = field(default_factory=set)
    ports_out: set[Any] = field(default_factory=set)
    ports_in: set[Any] = field(default_factory=set)
    # flow key -> (first seen, start observed); the age at the window's last packet of the flow
    flows: dict[Any, tuple[int, int, bool]] = field(default_factory=dict)
    capped: bool = False


@dataclass(slots=True)
class _Window:
    records: int = 0
    undecodable: int = 0
    regressions: int = 0
    evicted: int = 0
    lost: int = 0
    items: int = 0
    hosts: dict[int, _Host] = field(default_factory=dict)


class FeatureWindows:
    """Feed records in capture order; closed windows come back as vectors."""

    def __init__(self, scope: Iterable[Any], decode: Decoder) -> None:
        ordered = sorted(set(scope), key=lambda ip: (ip.version, int(ip)))
        if not 0 < len(ordered) <= MAX_HOSTS:
            raise FeatureError("local address scope must hold 1 to 64 addresses")
        self.scope = {ip: n for n, ip in enumerate(ordered)}
        self.decode = decode
        self.windows: OrderedDict[int, _Window] = OrderedDict()
        self.flows: OrderedDict[Any, _Flow] = OrderedDict()
        self.history: dict[int, deque[dict[str, float | None]]] = {}
        self.previous: dict[int, tuple[int, dict[str, float | None]]] = {}
        self.seen = {n: [False, False] for n in self.scope.values()}
        self.first: int | None = None
        self.last: int | None = None
        self.state = 0
        self.loss_reported = False
        self.finished = False
        self.stats: Counter[str] = Counter()

    # ------------------------------------------------------------------ input
    def feed(self, record: Record) -> list[WindowVector]:
        stamp, wire, frame = record
        frame = frame[:SNAPLEN]
        header = self.decode(frame, wire)
        ip_frame = len(frame) >= 14 and frame[12:14] in (b"\x08\x00", b"\x86\xdd")
        return self.feed_header(stamp, header, undecodable=header is None and ip_frame)

    def report_loss(self, records: int) -> None:
        """Records the sensor says it lost since the last call. Without a call, loss is unknown."""
        if records < 0:
            raise FeatureError("negative loss")
        self.loss_reported = True
        for window in self.windows.values():
            window.lost += records

    def feed_header(
        self, stamp: float, header: Any, *, undecodable: bool = False
    ) -> list[WindowVector]:
        if self.finished:
            raise FeatureError("feature stream closed")
        if not math.isfinite(stamp) or stamp < 0:
            raise FeatureError("invalid timestamp")
        now, regressed = round(stamp * US), False
        if self.last is not None and now < self.last:
            regressed = self.last - now > REGRESSION_SECONDS * US
            now = self.last  # never move windows backwards
        self.first = now if self.first is None else self.first
        self.last = now
        out = self._advance(now)
        index = now // (WINDOW_SECONDS * US)
        window = self.windows.setdefault(index, _Window())
        window.records += 1
        window.regressions += regressed
        window.undecodable += undecodable
        self._expire(now)
        if header is None:
            self.stats["not_ip_or_undecodable"] += 1
            return out
        source, target = self.scope.get(header.src), self.scope.get(header.dst)
        if source is None and target is None:
            self.stats["outside_scope"] += 1
            return out
        self.stats["packets"] += 1
        flow, repeat = self._flow(now, index, window, header)
        for host, side in ((source, 0), (target, 1)):
            if host is not None and not (side == 1 and host == source):
                self._count(window, host, side, now, header, flow, repeat)
        return out

    def finish(self) -> list[WindowVector]:
        if self.finished:
            raise FeatureError("feature stream closed")
        self.finished = True
        out = []
        while self.windows:
            out += self._close()
        return out

    # ------------------------------------------------------------------ state
    def _expire(self, now: int) -> None:
        while self.flows:
            oldest = next(iter(self.flows.values()))
            if now - oldest.last < FLOW_TTL_SECONDS * US:
                break
            self.flows.popitem(last=False)

    def _flow(
        self, now: int, index: int, window: _Window, h: Any
    ) -> tuple[tuple[Any, _Flow] | None, bool]:
        if h.sport is None or h.dport is None or h.protocol not in ("TCP", "UDP"):
            return None, False
        a, b = (h.src, h.sport), (h.dst, h.dport)
        key = (h.protocol, *sorted((a, b), key=lambda e: (e[0].version, int(e[0]), e[1])))
        flags = h.tcp_flags if h.protocol == "TCP" else None
        initial = flags is not None and flags & (SYN | ACK | RST | FIN) == SYN
        flow = self.flows.pop(key, None)
        repeat = False
        if flow is not None and initial:
            if flow.closed or flow.origin != a:
                flow = None  # the port pair was reused for a new connection
            else:
                repeat = flow.attempt is not None  # retransmission, also after a refusal
                if not repeat:
                    flow = None
        if flow is None:
            if len(self.flows) >= MAX_FLOWS:
                self.flows.popitem(last=False)
                window.evicted += 1
            warm = self.first is not None and now - self.first >= FLOW_TTL_SECONDS * US
            opened_by_peer = flags is not None and flags & (SYN | ACK) == SYN | ACK
            flow = _Flow(
                b if opened_by_peer else a,
                now,
                now,
                initial if h.protocol == "TCP" else warm,
                index if initial else None,
            )
            if initial:
                self._attempt(window, a, b, "attempts")
        elif (
            flags is not None
            and a != flow.origin
            and flow.attempt is not None
            and flow.outcome is None
            and (flags & (SYN | ACK) == SYN | ACK or flags & RST)
        ):
            flow.outcome = "refused" if flags & RST else "answered"
            began = self.windows.get(flow.attempt)
            if began is not None:
                self._attempt(began, b, a, flow.outcome)
        if flags is not None and flags & (RST | FIN) and flow.outcome != "refused":
            flow.closed = True
        flow.last = now
        self.flows[key] = flow
        return (key, flow), repeat

    def _attempt(self, window: _Window, client: Any, server: Any, what: str) -> None:
        for (ip, _), side in ((client, 0), (server, 1)):
            host = self.scope.get(ip)
            if host is not None:
                getattr(window.hosts.setdefault(host, _Host()), what)[side] += 1

    def _reserve(self, window: _Window, host: _Host) -> bool:
        if self.state >= MAX_STATE:
            host.capped = True
            return False
        self.state += 1
        window.items += 1
        return True

    def _count(
        self,
        window: _Window,
        number: int,
        side: int,
        now: int,
        h: Any,
        found: tuple[Any, _Flow] | None,
        repeat: bool,
    ) -> None:
        s = window.hosts.setdefault(number, _Host())
        self.seen[number][side] = True
        s.packets[side] += 1
        if h.ip_bytes is None:
            s.no_length += 1
        else:
            s.size[side] += h.ip_bytes
        s.protocols["ICMP" if h.protocol == "ICMPv6" else h.protocol] += 1
        s.seconds[now // US] += 1
        if s.last is not None:
            gap = now - s.last
            s.gaps += 1
            delta = gap - s.gap_mean
            s.gap_mean += delta / s.gaps
            s.gap_m2 += delta * (gap - s.gap_mean)
            s.gap_max = max(s.gap_max, gap)
        s.last = now
        remote, port, local_port = (
            (h.dst, h.dport, h.sport) if side == 0 else (h.src, h.sport, h.dport)
        )
        if remote in s.remotes or self._reserve(window, s):
            s.remotes[remote] += 1
        if h.protocol in ("TCP", "UDP"):
            s.transport += 1
            s.incomplete += not h.transport_complete
        if h.tcp_flags is not None:
            s.resets += bool(h.tcp_flags & RST)
            if h.tcp_flags & (SYN | ACK | RST | FIN) == SYN:
                s.syn += 1
                s.syn_repeat += repeat
        if found is None:
            return
        key, flow = found
        if key in s.flows or self._reserve(window, s):
            s.flows[key] = (flow.first, now, flow.start_observed)
        if not flow.start_observed:
            return
        ours = self.scope.get(flow.origin[0]) == number
        if ours and (side == 0 or h.src != h.dst):
            entry = (h.protocol, port)
            if remote not in s.contacted and self._reserve(window, s):
                s.contacted.add(remote)
            if entry not in s.ports_out and self._reserve(window, s):
                s.ports_out.add(entry)
        elif not ours:
            entry = (h.protocol, local_port)
            if entry not in s.ports_in and self._reserve(window, s):
                s.ports_in.add(entry)

    # ------------------------------------------------------------------ closing
    def _advance(self, now: int) -> list[WindowVector]:
        out: list[WindowVector] = []
        while self.windows:
            index = next(iter(self.windows))
            if now < ((index + 1) * WINDOW_SECONDS + GRACE_SECONDS) * US:
                break
            out += self._close()
        return out

    def _close(self) -> list[WindowVector]:
        index, window = self.windows.popitem(last=False)
        self.state -= window.items
        assert self.first is not None  # noqa: S101 - set by feed_header
        assert self.last is not None  # noqa: S101 - set by feed_header
        begin, end = index * WINDOW_SECONDS * US, (index + 1) * WINDOW_SECONDS * US
        covered = (min(end, self.last) - max(begin, self.first)) / US
        partial = self.first > begin or self.last < end
        out = []
        for host in sorted(set(window.hosts) | set(self.history)):
            s = window.hosts.get(host)
            active = s is not None and sum(s.packets) > 0
            if s is not None and active:
                out.append(self._vector(index, host, window, s, covered, partial))
            # An idle host in a window in which the sensor did record traffic is an observed zero.
            totals: dict[str, float | None] = dict.fromkeys(
                ("packets", "bytes", "remotes", "attempts"), 0.0
            )
            if s is not None and active:
                totals = {
                    "packets": float(sum(s.packets)),
                    "bytes": None if s.no_length else float(sum(s.size)),
                    "remotes": None if s.capped else float(len(s.remotes)),
                    "attempts": None if window.evicted else float(sum(s.attempts)),
                }
            if not partial:
                self.history.setdefault(host, deque(maxlen=BASELINE_MAX)).append(totals)
                self.previous[host] = index, totals
        return out

    def _vector(
        self, index: int, host: int, window: _Window, s: _Host, covered: float, partial: bool
    ) -> WindowVector:
        values: dict[str, float | None] = {}
        missing: dict[str, str] = {}

        def put(name: str, value: Callable[[], float], *blocked: tuple[Any, str]) -> None:
            reason = next((why for hit, why in blocked if hit), None)
            values[name] = None if reason else float(value())
            if reason:
                missing[name] = reason

        packets, size = sum(s.packets), sum(s.size)
        tcp = s.protocols["TCP"]
        short = (covered < 1, "covered_time_too_short")
        no_length = (s.no_length > 0, "ip_length_missing")
        regressed = (window.regressions > 0, "timestamp_regression")
        put("packets_per_second", lambda: packets / covered, short)
        put("ip_bytes_per_second", lambda: size / covered, short, no_length)
        put("mean_ip_packet_bytes", lambda: size / packets, no_length)
        put(
            "peak_second_packet_share",
            lambda: max(s.seconds.values()) / packets,
            regressed,
            (partial, "partial_window"),
        )
        put("inbound_packet_share", lambda: s.packets[1] / packets)
        put("inbound_byte_share", lambda: s.size[1] / size, no_length)
        put("tcp_packet_share", lambda: tcp / packets)
        put("udp_packet_share", lambda: s.protocols["UDP"] / packets)
        put("icmp_packet_share", lambda: s.protocols["ICMP"] / packets)
        few = (s.gaps < 2, "fewer_than_three_packets")
        put("iat_mean_ms", lambda: s.gap_mean / 1000, regressed, few)
        put(
            "iat_cv",
            lambda: math.sqrt(s.gap_m2 / s.gaps) / s.gap_mean,
            regressed,
            few,
            (s.gap_mean == 0, "all_packets_at_one_time"),
        )
        put("iat_max_ms", lambda: s.gap_max / 1000, regressed, few)

        capped = (s.capped or window.evicted > 0, "state_capacity")
        ages = [(last - first) / US for first, last, known in s.flows.values() if known]
        begin = index * WINDOW_SECONDS * US
        fresh = sum(1 for first, _, known in s.flows.values() if known and first >= begin)
        assert self.first is not None  # noqa: S101 - set by feed_header
        cold = (begin - self.first < FLOW_TTL_SECONDS * US, "flow_warmup")
        none = (not s.flows, "no_tcp_or_udp_flow")
        put("active_flows", lambda: len(s.flows), capped)
        put("packets_per_flow", lambda: s.transport / len(s.flows), capped, none)
        put("new_flow_share", lambda: fresh / len(s.flows), capped, cold, none)
        unknown = (not ages, "no_flow_with_observed_start")
        put("flow_age_mean_s", lambda: sum(ages) / len(ages), capped, cold, none, unknown)
        put("flow_age_max_s", lambda: max(ages), capped, cold, none, unknown)

        out, inn = s.attempts
        incomplete = (s.incomplete > 0 and tcp > 0, "transport_header_incomplete")
        put("tcp_attempts_out", lambda: out, capped, incomplete)
        put("tcp_attempts_in", lambda: inn, capped, incomplete)
        put("syn_repeat_share", lambda: s.syn_repeat / s.syn, capped, (not s.syn, "no_syn"))
        put("tcp_reset_packet_share", lambda: s.resets / tcp, incomplete, (not tcp, "no_tcp"))
        for side, total in ((0, out), (1, inn)):
            name = "attempts_out" if side == 0 else "attempts_in"
            blocked = (
                capped,
                incomplete,
                (not total, "no_connection_attempt"),
                # A one-way view cannot tell an unanswered attempt from an unseen answer.
                (not self.seen[host][1 - side], "reverse_direction_not_seen"),
                (partial, "partial_window"),
            )
            refused, answered = s.refused[side], s.answered[side]
            put(f"{name}_refused_share", lambda r=refused, t=total: r / t, *blocked)  # type: ignore[misc]
            put(
                f"{name}_unanswered_share",
                lambda r=refused, a=answered, t=total: (t - a - r) / t,  # type: ignore[misc]
                *blocked,
            )

        put("remote_hosts", lambda: len(s.remotes), capped)
        put("remote_hosts_contacted", lambda: len(s.contacted), capped, cold)
        put("remote_ports_contacted", lambda: len(s.ports_out), capped, cold)
        put("local_ports_targeted", lambda: len(s.ports_in), capped, cold)
        put("top_remote_packet_share", lambda: max(s.remotes.values()) / packets, capped)
        put(
            "remote_host_entropy_bits",
            lambda: -sum(n / packets * math.log2(n / packets) for n in s.remotes.values()) + 0.0,
            capped,
        )

        before = self.previous.get(host)
        gap = (before is None or before[0] != index - 1, "previous_window_not_observed")
        part = (partial, "partial_window")
        prior = before[1] if before else {}
        for name, key, now, block in (
            ("log_packets_vs_previous", "packets", packets, None),
            ("log_bytes_vs_previous", "bytes", size, no_length),
        ):
            old = prior.get(key)
            put(
                name,
                lambda n=now, o=old: math.log((n + 1) / (o + 1)),  # type: ignore[misc]
                part,
                gap,
                *([block] if block else []),
                (old is None, "previous_value_missing"),
            )
        history = self.history.get(host, ())
        for name, key, count, block in (
            ("z_packets", "packets", packets, None),
            ("z_bytes", "bytes", size, no_length),
            ("z_remote_hosts", "remotes", len(s.remotes), capped),
            ("z_tcp_attempts", "attempts", out + inn, capped),
        ):
            past = [math.log1p(v) for w in history if (v := w[key]) is not None]
            put(
                name,
                lambda p=past, n=count: _robust_z(p, math.log1p(n)),  # type: ignore[misc]
                part,
                *([block] if block else []),
                (len(past) < BASELINE_MIN, "baseline_warmup"),
            )

        unseen = sum(1 for *_, known in s.flows.values() if not known)
        share = s.incomplete / s.transport if s.transport else 0.0
        flags = [
            name
            for hit, name in (
                (partial, "partial_window"),
                (window.regressions, "timestamp_regression"),
                (capped[0], "state_capacity"),
                (window.lost, "sensor_loss"),
                (window.undecodable, "undecodable_ip_header"),
                (s.incomplete, "incomplete_transport_header"),
                (s.no_length, "ip_length_missing"),
            )
            if hit
        ]
        quality = {
            "status": "degraded" if flags else "ok",
            "flags": flags,
            "coveredSeconds": round(covered, 6),
            "packets": packets,
            "incompleteTransportShare": round(share, 6),
            "flowStartUnobservedShare": round(unseen / len(s.flows), 6) if s.flows else None,
            "bothDirectionsSeen": all(self.seen[host]),
            "baselineWindows": len(history),
            "lostRecords": window.lost if self.loss_reported else None,  # None: not reported
        }
        return WindowVector(
            host,
            index * WINDOW_SECONDS,
            tuple(values[name] for name in FEATURES),
            missing,
            quality,
        )


def _robust_z(past: list[float], now: float) -> float:
    centre = median(past)
    spread = 1.4826 * median(abs(x - centre) for x in past)
    return (now - centre) / max(SCALE_FLOOR, spread)
