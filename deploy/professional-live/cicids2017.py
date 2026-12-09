"""Read the verified CICIDS2017 Wednesday/Friday inputs and align completed flows."""

import argparse
from array import array
from collections import Counter, defaultdict
import csv
from datetime import UTC, datetime, timedelta
from hashlib import file_digest
from heapq import heappop, heappush
from io import TextIOWrapper
from ipaddress import ip_address
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

from capture import MAX_PACKETS, MAX_SECONDS, SNAPLEN, WIRESHARK, endpoints, packet_records
from pcap_features import FlowExtractor, FeatureStreamError, MICROSECONDS, SCHEMA


ARCHIVE = ("GeneratedLabelledFlows.zip", "5ca3f8f69e3514950681615824149973")
CAPTURES = {
    5: ("Wednesday-workingHours.pcap", "a8c9cd0ea22e3df6acc1c5972f38f0bf"),
    7: ("Friday-WorkingHours.pcap", "7366c552425956e610bd69f57feb7e7a"),
}
SCOPE = frozenset(ip_address("192.168.10." + str(host))
                  for host in (3, 5, 8, 9, 12, 14, 15, 16, 17, 19, 25, 50, 51))
MEMBERS = {
    5: ("Wednesday-workingHours",),
    7: ("Friday-WorkingHours-Morning", "Friday-WorkingHours-Afternoon-PortScan",
        "Friday-WorkingHours-Afternoon-DDos"),
}

OBSERVED, DIRECTED, CAPACITY, CLOCK, HEADER, PACKET_LIMIT, ABSTAIN, SHAPE, CONFLICT, AMBIGUOUS, ACCEPTED = (
    1 << i for i in range(11)
)
EVENTS = {
    OBSERVED: "tuple_packet_in_start_bucket", DIRECTED: "directed_packet_in_start_bucket",
    CAPACITY: "window_flow_capacity", CLOCK: "window_packet_time_regression",
    HEADER: "window_unkeyed_or_fragment", PACKET_LIMIT: "window_packet_limit",
    ABSTAIN: "overlapping_extractor_abstention", SHAPE: "different_duration_or_counts",
    CONFLICT: "overlapping_conflicting_label", AMBIGUOUS: "multiple_exact_publisher_rows",
    ACCEPTED: "accepted_window",
}
ENDING_FLAGS = {"tcp_fin_ack_observed": 1 << 11, "tcp_rst_observed": 1 << 12,
                "idle_timeout": 1 << 13, "capture_boundary": 1 << 14}
EVENTS.update({flag: f"overlapping_{name}" for name, flag in ENDING_FLAGS.items()})
WINDOW_FAILURES = {
    "feature_flow_capacity": CAPACITY, "nonmonotonic_packet_time": CLOCK,
    "unkeyed_transport_packet": HEADER, "unsupported_ipv6_fragment": HEADER,
    "capture_packet_limit": PACKET_LIMIT,
}
OFFLINE_REORDER_US = MICROSECONDS
OFFLINE_REORDER_PACKETS = MAX_PACKETS


def order_capture_records(records, stats):
    """Stable offline timestamp ordering with a one-second watermark and hard buffer cap."""
    pending = []
    highest = None
    for index, record in enumerate(records):
        if record is None:
            yield None
            continue
        stamp = round(record[0] * MICROSECONDS)
        if highest is None or stamp > highest:
            highest = stamp
        elif stamp < highest:
            delay = highest - stamp
            stats["offline_input_packets_behind_watermark"] += 1
            stats["offline_maximum_disorder_us"] = max(stats["offline_maximum_disorder_us"], delay)
            if delay > OFFLINE_REORDER_US:
                raise ValueError(f"Offline packet disorder exceeded the one-second bound ({delay} us)")
        watermark = highest - OFFLINE_REORDER_US
        while pending and pending[0][0] < watermark:
            yield heappop(pending)[2]
        if len(pending) >= OFFLINE_REORDER_PACKETS:
            raise ValueError("Offline timestamp buffer exceeded its packet limit")
        heappush(pending, (stamp, index, record))
        stats["offline_peak_reorder_buffer_packets"] = max(stats["offline_peak_reorder_buffer_packets"], len(pending))
    while pending:
        yield heappop(pending)[2]


class AlignmentAudit:
    def __init__(self, members=None):
        if members is None:
            members = [member for daily in MEMBERS.values() for member in daily]
        self.flags = {member: array("H", [0]) * 800_001 for member in members}
        self.exclusions = defaultdict(Counter)

    def mark(self, row, flag):
        segment, line = row[-2:]
        self.flags[segment][line] |= flag

    def summarize(self, rows):
        counts = defaultdict(Counter, self.exclusions)
        for entries in rows.values():
            for row in entries:
                label, segment, line = row[-3:]
                mask = self.flags[segment][line]
                counts[label]["valid_in_scope"] += 1
                if row[3] >= MAX_SECONDS * MICROSECONDS:
                    counts[label]["publisher_duration_at_least_60s"] += 1
                for flag, reason in EVENTS.items():
                    if mask & flag:
                        counts[label][reason] += 1
        return counts


def verified(root, filename, expected):
    matches = list(root.rglob(filename))
    if len(matches) != 1:
        raise ValueError(f"Expected one {filename}, found {len(matches)}")
    path = matches[0]
    sidecar = path.with_suffix(".md5").read_text(encoding="ascii").split()
    with path.open("rb") as stream:
        magic = stream.read(4)
        stream.seek(0)
        actual = file_digest(stream, "md5").hexdigest()
    expected_magic = b"PK\x03\x04" if filename.endswith(".zip") else b"\x0a\x0d\x0d\x0a"
    if sidecar != [expected, filename] or actual != expected or magic != expected_magic:
        raise ValueError(f"Integrity or file format check failed for {filename}")
    return path


def scope_host(first, second):
    # For internal-to-internal flows use only one observation, chosen by address.
    return min(first, second) if first in SCOPE and second in SCOPE else first if first in SCOPE else second


def tuple_key(protocol, first, second):
    return (protocol, *sorted((first, second)))


def label_time(timestamp, day):
    date, clock = timestamp.strip().split()
    raw_day, month, year = map(int, date.split("/"))
    hour, minute, *seconds = map(int, clock.split(":"))
    if (raw_day, month, year) != (day, 7, 2017) or not 1 <= hour <= 12 or len(seconds) > 1:
        raise ValueError("Unsupported publisher date format")
    # Publication daytime and observed PCAP start anchors fix the 12-hour clock.
    if hour <= 5:
        hour += 12
    if not 8 <= hour <= 17:
        raise ValueError("Publisher time lies outside verified daytime range")
    dt = datetime(year, month, day, hour, minute, seconds[0] if seconds else 0, tzinfo=UTC)
    start = int((dt + timedelta(hours=3)).timestamp()) * MICROSECONDS
    return start, (1 if seconds else 60) * MICROSECONDS


def load_labels(path, day, audit):
    rows = defaultdict(list)
    counts, exclusions = Counter(), Counter()
    invalid_keys = set()
    addresses = {}
    with ZipFile(path) as archive:
        for segment in MEMBERS[day]:
            member = archive.getinfo(f"TrafficLabelling /{segment}.pcap_ISCX.csv")
            if member.file_size > 300_000_000:
                raise ValueError("Unexpected label member size")
            with archive.open(member) as stream:
                reader = csv.reader(TextIOWrapper(stream, encoding="latin1", newline=""))
                columns = [name.strip() for name in next(reader)]
                fields = ("Flow ID", "Source IP", "Source Port", "Destination IP", "Destination Port",
                          "Protocol", "Timestamp", "Flow Duration", "Total Fwd Packets",
                          "Total Backward Packets", "Label")
                indices = [columns.index(field) for field in fields]
                for line, row in enumerate(reader, 2):
                    if line > 800_000:
                        raise ValueError("Unexpected label row count")
                    flow_id, src, sport, dst, dport, proto, stamp, duration, fwd, rev, label = (
                        row[i].strip() for i in indices
                    )
                    counts[label] += 1
                    forward_id = f"{src}-{dst}-{sport}-{dport}-{proto}"
                    reverse_id = f"{dst}-{src}-{dport}-{sport}-{proto}"
                    if flow_id not in (forward_id, reverse_id):
                        audit.exclusions[label]["inconsistent_publisher_flow_id"] += 1
                    if proto not in ("6", "17"):
                        audit.exclusions[label]["unsupported_protocol"] += 1
                        continue
                    if src not in addresses:
                        addresses[src] = ip_address(src)
                    if dst not in addresses:
                        addresses[dst] = ip_address(dst)
                    src, dst = addresses[src], addresses[dst]
                    if src.version != 4 or dst.version != 4 or (src not in SCOPE and dst not in SCOPE):
                        audit.exclusions[label]["outside_scope"] += 1
                        continue
                    origin, responder = (int(src), int(sport)), (int(dst), int(dport))
                    start, resolution = label_time(stamp, day)
                    duration, fwd, rev = int(duration), int(fwd), int(rev)
                    protocol = "TCP" if proto == "6" else "UDP"
                    key = tuple_key(protocol, origin, responder)
                    if (min(duration, fwd, rev) < 0 or not all(0 <= port <= 65535 for port in (origin[1], responder[1]))
                            or flow_id not in (forward_id, reverse_id)):
                        exclusions["invalid_publisher_measurement_or_identity"] += 1
                        audit.exclusions[label]["invalid_publisher_measurement_or_identity"] += 1
                        invalid_keys.add(key)
                        continue
                    rows[key].append((origin, start, start + resolution, duration, fwd, rev, label, segment, line))
    for key in invalid_keys:
        removed = rows.pop(key, ())
        exclusions["same_tuple_as_invalid_row"] += len(removed)
        for row in removed:
            audit.exclusions[row[-3]]["same_tuple_as_invalid_row"] += 1
    return rows, counts, exclusions


def match_flow(flow, rows, stats, audit=None):
    protocol, (src, sport), (dst, dport) = flow.direction
    origin = (int(src), sport)
    key = tuple_key(protocol, origin, (int(dst), dport))
    candidates = [row for row in rows.get(key, ())
                  if row[1] <= flow.end_us and row[2] + row[3] > flow.start_us]
    ending = ENDING_FLAGS.get(flow.end_reason)
    if audit and ending:
        for row in candidates:
            audit.mark(row, ending)
    if flow.abstention:
        stats[flow.abstention] += 1
        if audit:
            for row in candidates:
                audit.mark(row, ABSTAIN)
        return None
    if not candidates:
        stats["no_temporal_overlap"] += 1
        return None
    directed = [row for row in candidates if row[0] == origin and row[1] <= flow.start_us < row[2]]
    exact = [row for row in directed if row[3] == flow.end_us - flow.start_us and row[4:6] == flow.values[3:5]]
    if not exact:
        if not directed:
            stats["start_or_direction_mismatch"] += 1
            return None
        stats["duration_or_packet_count_mismatch"] += 1
        if audit:
            for row in directed:
                audit.mark(row, SHAPE)
        return None
    if len({row[-3] for row in candidates}) > 1:
        stats["conflicting_overlap"] += 1
        if audit:
            for row in candidates:
                audit.mark(row, CONFLICT)
        return None
    if len(exact) != 1:
        stats["ambiguous_overlap"] += 1
        if audit:
            for row in exact:
                audit.mark(row, AMBIGUOUS)
        return None
    _, _, _, _, _, _, label, segment, line = exact[0]
    if len(candidates) > 1:
        stats["resolved_same_label_overlap"] += 1
    return {"label": label, "segment": segment, "row": line, "start_us": flow.start_us,
            "end_us": flow.end_us, "values": flow.values, "schema": SCHEMA}


def extract(path, output, labels, audit, *, reorder=False, capture_bounds=None, capture_regions=()):
    """Run independent host-scoped, 60-second sessions with the live limits."""
    stats, matched = Counter(), Counter()
    windows = {}
    last_stamp = None
    window = None

    def flush(host_sessions):
        for extractor, pending, seen, failure in host_sessions.values():
            if extractor.finished:
                for label_row in seen.values():
                    audit.mark(label_row, failure[0])
                continue
            for flow in extractor.finish():
                match_flow(flow, labels, stats, audit)
            for row in pending:
                output.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")
                matched[row["label"]] += 1
                audit.mark((row["segment"], row["row"]), ACCEPTED)

    args = [WIRESHARK / "editcap.exe", "-F", "pcap", "-s", str(SNAPLEN)]
    if capture_bounds is not None:
        start, stop = capture_bounds
        if type(start) is not int or type(stop) is not int or stop <= start:
            raise ValueError("Invalid replay interval")
        args.extend(("-A", str(start), "-B", str(stop)))
    args.extend((path, "-"))
    with subprocess.Popen(args, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as reader:
        try:
            records = packet_records(reader.stdout, snaplen_limit=262_144)
            if capture_regions:
                records = (record for record in records if record is None
                           or any(start <= record[0] < stop for start, stop in capture_regions))
            if reorder:
                records = order_capture_records(records, stats)
            for record in records:
                if record is None:
                    continue
                stamp, wire, frame = record
                if len(frame) > SNAPLEN:
                    raise ValueError("PCAP conversion exceeded the live header budget")
                stats["pcap_packets"] += 1
                if last_stamp is not None and stamp < last_stamp:
                    stats["pcap_time_regressions"] += 1
                last_stamp = stamp
                current = int(stamp) // MAX_SECONDS
                if window is None or current > window:
                    window = current
                    for old in tuple(windows):
                        if old < window - 1:
                            flush(windows.pop(old))
                if current < window - 1:
                    raise ValueError("A packet arrived after its capture window was closed")
                header = endpoints(frame, wire)
                if header is None or (header.src not in SCOPE and header.dst not in SCOPE):
                    continue
                host_sessions = windows.setdefault(current, {})
                owner = scope_host(header.src, header.dst)
                relevant = ()
                if header.src.version == header.dst.version == 4 and header.sport is not None and header.dport is not None:
                    origin = (int(header.src), header.sport)
                    key = tuple_key(header.protocol, origin, (int(header.dst), header.dport))
                    relevant = labels.get(key, ())
                for host in (header.src,) if header.src == header.dst else (header.src, header.dst):
                    if host not in SCOPE:
                        continue
                    if host not in host_sessions:
                        host_sessions[host] = FlowExtractor(path.stem, (host,)), [], {}, []
                    extractor, pending, seen, failure = host_sessions[host]
                    if host == owner and relevant:
                        stamp_us = round(stamp * MICROSECONDS)
                        for published in relevant:
                            if published[1] <= stamp_us < published[2]:
                                audit.mark(published, OBSERVED | (DIRECTED if published[0] == origin else 0))
                                seen[published[-2:]] = published
                    if extractor.finished:
                        continue
                    try:
                        if extractor.stats["records"] >= MAX_PACKETS:
                            extractor.abort("capture_packet_limit")
                        for flow in extractor.feed_header(stamp, header):
                            _, (origin, _), (responder, _) = flow.direction
                            if host != scope_host(origin, responder):
                                continue
                            row = match_flow(flow, labels, stats, audit)
                            if row is not None:
                                pending.append(row)
                    except FeatureStreamError as exc:
                        stats[str(exc)] += 1
                        failure.append(WINDOW_FAILURES[str(exc)])
                        stats["discarded_window_matches"] += len(pending)
                        pending.clear()
            for host_sessions in windows.values():
                flush(host_sessions)
        except BaseException:
            reader.kill()
            raise
        if reader.wait() != 0:
            raise ValueError("PCAPNG conversion failed")
    return stats, matched


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("day", type=int, choices=CAPTURES)
    parser.add_argument("--reorder-offline", action="store_true")
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(args.dataset.resolve()):
        parser.error("Output must be outside the input dataset")
    args.output.mkdir(parents=True, exist_ok=True)
    archive = verified(args.dataset, *ARCHIVE)
    capture = verified(args.dataset, *CAPTURES[args.day])
    audit = AlignmentAudit()
    rows, counts, exclusions = load_labels(archive, args.day, audit)
    print(f"Verified {capture.name}; loaded {sum(counts.values()):,} publisher rows", flush=True)
    destination = args.output / f"day-{args.day}.jsonl"
    pending = destination.with_suffix(".partial")
    with pending.open("x", encoding="utf-8") as stream:
        stats, matched = extract(capture, stream, rows, audit, reorder=args.reorder_offline)
    if destination.exists():
        raise FileExistsError(destination)
    pending.rename(destination)
    report = {"capture": CAPTURES[args.day], "labels": ARCHIVE, "schema": SCHEMA,
              "publisher_classes": counts, "excluded_publisher_rows": exclusions,
              "alignment": stats, "matched_before_deduplication": matched,
              "publisher_rows_by_class": audit.summarize(rows),
              "packet_order": "bounded_stable_timestamp_order" if args.reorder_offline else "capture_record_order"}
    with destination.with_suffix(".json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
