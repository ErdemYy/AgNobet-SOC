"""Shared packet-time feature extraction for local PCAP and Dumpcap streams."""

from collections import Counter, OrderedDict
from dataclasses import dataclass, field
from hashlib import sha256
import json

from capture import (
    FLOW_TTL, MAX_FLOWS, MAX_SECONDS, SNAPLEN, TCP_ACK, TCP_FIN, TCP_RST, TCP_SYN,
    endpoints, packet_records,
)

SCHEMA = "agnobet-pcap-flow-v1"
MICROSECONDS = 1_000_000
FLAGS = (TCP_SYN, TCP_FIN, TCP_RST, TCP_ACK)
FEATURES = (
    "transport", "destination_port_class", "duration_us",
    "forward_packets", "reverse_packets", "forward_ip_bytes", "reverse_ip_bytes",
    "min_ip_packet_bytes", "max_ip_packet_bytes", "mean_ip_packet_bytes",
    "packets_per_second", "ip_bytes_per_second", "syn_packets", "fin_packets",
    "rst_packets", "ack_packets",
)


class FeatureStreamError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class CompletedFlow:
    capture_id: str
    direction: tuple
    start_us: int
    end_us: int
    end_reason: str
    abstention: str | None
    values: tuple | None

    @property
    def feature_sha256(self):
        if self.values is None:
            return None
        payload = json.dumps([SCHEMA, self.values], separators=(",", ":"), allow_nan=False)
        return sha256(payload.encode("ascii")).hexdigest()


@dataclass(slots=True)
class ActiveFlow:
    direction: tuple
    first: int
    last: int
    initial_syn: bool
    packets: list[int] = field(default_factory=lambda: [0, 0])
    ip_bytes: list[int] = field(default_factory=lambda: [0, 0])
    flags: list[int] = field(default_factory=lambda: [0] * len(FLAGS))
    minimum: int = 262_145
    maximum: int = 0
    fin_mask: int = 0
    last_fin_side: int | None = None
    incomplete: bool = False

    def add(self, header, direction, stamp):
        self.last = stamp
        side = int(direction != self.direction)
        self.packets[side] += 1
        if not header.transport_complete or header.ip_bytes is None:
            self.incomplete = True
            return None
        self.ip_bytes[side] += header.ip_bytes
        self.minimum = min(self.minimum, header.ip_bytes)
        self.maximum = max(self.maximum, header.ip_bytes)
        flags = header.tcp_flags
        if flags is None:
            return None
        for i, flag in enumerate(FLAGS):
            self.flags[i] += bool(flags & flag)
        if flags & TCP_RST:
            return "tcp_rst_observed"
        if flags & TCP_FIN:
            self.fin_mask |= 1 << side
            self.last_fin_side = side
        if self.fin_mask == 3 and self.last_fin_side != side and flags == TCP_ACK and header.tcp_payload == 0:
            return "tcp_fin_ack_observed"
        return None

    def complete(self, capture_id, reason):
        transport, _, responder = self.direction
        duration = self.last - self.first
        abstention = None
        if self.incomplete:
            abstention = "missing_transport_or_ip_length"
        elif transport == "TCP" and not self.initial_syn:
            abstention = "tcp_open_not_observed"
        elif reason == "capture_boundary":
            abstention = "capture_boundary"
        elif duration > MAX_SECONDS * MICROSECONDS:
            abstention = "outside_capture_duration"
        if abstention:
            return CompletedFlow(capture_id, self.direction, self.first, self.last, reason, abstention, None)
        port = responder[1]
        port_class = 0 if port < 1024 else 1 if port < 49152 else 2
        packets, size = sum(self.packets), sum(self.ip_bytes)
        seconds = duration / MICROSECONDS
        vector = (
            6 if transport == "TCP" else 17, port_class, duration,
            *self.packets, *self.ip_bytes, self.minimum, self.maximum, size / packets,
            packets / seconds if seconds else None, size / seconds if seconds else None,
            *(self.flags if transport == "TCP" else [None] * len(FLAGS)),
        )
        return CompletedFlow(capture_id, self.direction, self.first, self.last, reason, None, vector)


class FlowExtractor:
    """Events advance with scoped packet timestamps. A failed session cannot resume."""

    def __init__(self, capture_id, addresses):
        self.capture_id = capture_id
        self.addresses = frozenset(addresses)
        if not capture_id or not self.addresses:
            raise ValueError("capture identity and local address scope required")
        self.active = OrderedDict()
        self.stats = Counter()
        self.last_us = None
        self.finished = False

    def feed(self, record):
        stamp, wire, frame = record
        yield from self.feed_header(stamp, endpoints(frame[:SNAPLEN], wire))

    def feed_header(self, stamp, header):
        if self.finished:
            raise FeatureStreamError("feature_stream_closed")
        self.stats["records"] += 1
        if header is None or (header.src not in self.addresses and header.dst not in self.addresses):
            self.stats["outside_scope_or_unsupported_link_payload"] += 1
            return
        stamp_us = round(stamp * MICROSECONDS)
        if self.last_us is not None and stamp_us < self.last_us:
            self.abort("nonmonotonic_packet_time")
        self.last_us = stamp_us
        if header.protocol in ("TCP", "UDP") and (header.sport is None or header.dport is None):
            self.abort("unkeyed_transport_packet")
        if header.protocol == "IP-44":
            self.abort("unsupported_ipv6_fragment")
        while self.active:
            oldest = next(iter(self.active.values()))
            if stamp_us - oldest.last < FLOW_TTL * MICROSECONDS:
                break
            _, expired = self.active.popitem(last=False)
            yield expired.complete(self.capture_id, "idle_timeout")
        if header.sport is None or header.dport is None:
            self.stats["unkeyed_ip_packets"] += 1
            return
        origin = (header.src, header.sport)
        responder = (header.dst, header.dport)
        if origin == responder:
            self.stats["indistinguishable_direction"] += 1
            return
        direction = (header.protocol, origin, responder)
        key = (header.protocol, *sorted((origin, responder)))
        flow = self.active.pop(key, None)
        if flow is None:
            if len(self.active) >= MAX_FLOWS:
                self.abort("feature_flow_capacity")
            initial_syn = (header.tcp_flags is not None
                           and header.tcp_flags & (TCP_SYN | TCP_ACK | TCP_RST | TCP_FIN) == TCP_SYN)
            flow = ActiveFlow(direction, stamp_us, stamp_us, initial_syn)
        reason = flow.add(header, direction, stamp_us)
        if reason:
            yield flow.complete(self.capture_id, reason)
        else:
            self.active[key] = flow

    def abort(self, reason):
        self.finished = True
        self.active.clear()
        raise FeatureStreamError(reason)

    def finish(self):
        if self.finished:
            raise FeatureStreamError("feature_stream_closed")
        self.finished = True
        while self.active:
            _, flow = self.active.popitem(last=False)
            yield flow.complete(self.capture_id, "capture_boundary")


def extract_stream(stream, extractor, *, snaplen_limit=SNAPLEN):
    """Read a PCAP file or pipe using the same envelope and feature decoder."""
    for record in packet_records(stream, snaplen_limit):
        if record is not None:
            yield from extractor.feed(record)
    yield from extractor.finish()
