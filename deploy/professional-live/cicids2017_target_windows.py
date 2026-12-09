"""Bounded target-window features for passive, offline packet replay."""

import argparse
from collections import Counter
from dataclasses import dataclass, field
import json
from pathlib import Path
import subprocess

from capture import SNAPLEN, WIRESHARK, endpoints, packet_records
from cicids2017 import CAPTURES, SCOPE, label_time, order_capture_records, verified
from cicids2017_fanin import OBSERVATIONS, WINDOW_SECONDS


MAX_TARGETS = 32
MAX_IDENTITIES_PER_TARGET = 4096


def add_identity(identities, value, limit):
    if len(identities) >= limit and value not in identities:
        return False
    identities.add(value)
    return True


@dataclass(slots=True)
class WindowTarget:
    protocols: Counter = field(default_factory=Counter)
    sources: set = field(default_factory=set)
    flows: set = field(default_factory=set)
    source_limit_hit: bool = False
    flow_limit_hit: bool = False
    incomplete_headers: int = 0

    def observe(self, header, limit):
        protocol = header.protocol if header.protocol in ("TCP", "UDP", "ICMP", "ICMPv6") else "other"
        self.protocols[protocol] += 1
        if not self.source_limit_hit:
            self.source_limit_hit = not add_identity(self.sources, header.src, limit)
        if protocol in ("TCP", "UDP"):
            if not header.transport_complete or header.sport is None or header.dport is None:
                self.incomplete_headers += 1
            elif not self.flow_limit_hit:
                flow = (header.src, header.sport, header.dport, protocol)
                self.flow_limit_hit = not add_identity(self.flows, flow, limit)


class TargetWindowStream:
    """Keep a single event-time window. Output carries no raw endpoint addresses."""

    def __init__(self, targets, limit=MAX_IDENTITIES_PER_TARGET):
        if not 1 <= len(targets) <= MAX_TARGETS or not 1 <= limit <= MAX_IDENTITIES_PER_TARGET:
            raise ValueError("Invalid window resource budget")
        self.targets = {value: f"target-{index}" for index, value in enumerate(sorted(targets, key=str), 1)}
        self.limit = limit
        self.bucket = None
        self.last_timestamp = None
        self.current = {}

    def flush(self):
        total = sum(state.protocols.total() for state in self.current.values())
        rows = []
        for target, state in self.current.items():
            count = state.protocols.total()
            flow_count = None if state.flow_limit_hit or state.incomplete_headers else len(state.flows)
            rows.append({
                "start_utc": self.bucket, "target": self.targets[target], "packets": count,
                "packets_per_second": count / WINDOW_SECONDS, "monitored_destination_fraction": count / total,
                "protocol_packets": dict(state.protocols), "incomplete_transport_headers": state.incomplete_headers,
                "distinct_inbound_tuples": flow_count,
                "visibly_distinct_sources": None if state.source_limit_hit else len(state.sources),
                "source_limit_hit": state.source_limit_hit, "flow_limit_hit": state.flow_limit_hit,
            })
        self.current.clear()
        return rows

    def push(self, record):
        stamp, wire, frame = record
        return self.push_header(stamp, endpoints(frame[:SNAPLEN], wire))

    def push_header(self, stamp, header):
        if self.last_timestamp is not None and stamp < self.last_timestamp:
            raise ValueError("Out-of-order window stream")
        self.last_timestamp = stamp
        bucket = int(stamp) // WINDOW_SECONDS * WINDOW_SECONDS
        closed = self.flush() if self.bucket is not None and bucket != self.bucket else []
        self.bucket = bucket
        if header is not None and header.dst in self.targets:
            if header.dst not in self.current:
                self.current[header.dst] = WindowTarget()
            self.current[header.dst].observe(header, self.limit)
        return closed


def windows(records, targets):
    state = TargetWindowStream(targets)
    for record in records:
        if record is not None:
            yield from state.push(record)
    yield from state.flush()


def replay(path, start, stop, *, clip=True):
    args = [WIRESHARK / "editcap.exe", "-F", "pcap", "-A", str(start), "-B", str(stop)]
    if clip:
        args.extend(("-s", str(SNAPLEN)))
    args.extend((path, "-"))
    with subprocess.Popen(args, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as child:
        try:
            records = packet_records(child.stdout, snaplen_limit=262_144)
            yield from windows(order_capture_records(records, Counter()), SCOPE)
        except BaseException:
            child.kill()
            raise
        if child.wait() != 0:
            raise ValueError("PCAP conversion failed")


def run(dataset):
    captures = {day: verified(dataset, *CAPTURES[day]) for day in (5, 7)}
    results = {}
    for context, day, lower, upper in OBSERVATIONS:
        start, stop = [label_time(f"{day}/7/2017 {clock}", day)[0] // 1_000_000 for clock in (lower, upper)]
        rows = list(replay(captures[day], start, stop))
        # Verify the same feature rows from the original link-layer frames.
        if rows != list(replay(captures[day], start, stop, clip=False)):
            raise ValueError("Target-window snaplen parity failure")
        results[context] = {"interval_utc": [start, stop], "full_vs_128_byte_parity": "PASS",
                            "observations": rows}
    return {"source": "offline_replay", "window_seconds": WINDOW_SECONDS,
            "target_count": len(SCOPE), "max_targets": MAX_TARGETS,
            "max_identities_per_target": MAX_IDENTITIES_PER_TARGET, "observations_without_labels": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists() or args.output.resolve().is_relative_to(args.dataset.resolve()):
        parser.error("Use a new evidence destination outside the dataset")
    observations = run(args.dataset)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(observations, output, indent=2, allow_nan=False)
