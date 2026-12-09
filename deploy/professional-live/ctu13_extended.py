"""CTU-13-Extended PCAPNG + binetflow alignment and agnobet-pcap-flow-v1 extraction."""

import bz2
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import ipaddress
import json
from pathlib import Path
import struct
import time

import capture
from pcap_features import FEATURES, MICROSECONDS, SCHEMA, ActiveFlow, CompletedFlow, FlowExtractor

CEST = timezone(timedelta(hours=2))


def read_pcapng(stream):
    """Stream Enhanced Packet Blocks (EPB) from a PCAPNG stream."""
    interfaces = []
    while True:
        hdr = stream.read(8)
        if not hdr or len(hdr) < 8:
            break
        btype, blen = struct.unpack("<II", hdr)
        body_len = blen - 12
        if body_len < 0:
            raise ValueError(f"Invalid PCAPNG block length: {blen}")
        body = stream.read(body_len)
        trailer = stream.read(4)
        if len(body) != body_len or len(trailer) != 4:
            break
        if btype == 0x0A0D0D0A:
            interfaces.clear()
        elif btype == 0x00000001:
            link_type, _, snaplen = struct.unpack("<HHI", body[:8])
            tsresol = 1e-6
            pos = 8
            while pos + 4 <= len(body):
                opt_code, opt_len = struct.unpack("<HH", body[pos:pos + 4])
                pos += 4
                if opt_code == 0:
                    break
                opt_val = body[pos:pos + opt_len]
                pos += (opt_len + 3) & ~3
                if opt_code == 9 and opt_len == 1:
                    b = opt_val[0]
                    tsresol = (2.0 ** -(b & 0x7F)) if (b & 0x80) else (10.0 ** -b)
            interfaces.append((link_type, snaplen, tsresol))
        elif btype == 0x00000006:
            iface_id, ts_high, ts_low, cap_len, orig_len = struct.unpack("<IIIII", body[:20])
            link_type, _, tsresol = interfaces[iface_id]
            if link_type != 1:
                continue
            ts = ((ts_high << 32) | ts_low) * tsresol
            yield ts, orig_len, body[20:20 + cap_len]


def endpoints_ctu13_base_tcp(frame, wire):
    """Same header decoder as capture.endpoints, accepting 20-byte TCP base header when CTU-13 truncated TCP options."""
    row = capture.endpoints(frame, wire)
    if row is not None and (row.protocol != "TCP" or row.transport_complete):
        return row
    if len(frame) < 14:
        return row
    kind = int.from_bytes(frame[12:14], "big")
    at = 14
    for _ in range(2):
        if kind not in (0x8100, 0x88A8) or len(frame) < at + 4:
            break
        kind = int.from_bytes(frame[at + 2:at + 4], "big")
        at += 4
    segment = frame[at:]
    if kind != 0x0800 or len(segment) < 20 or (segment[0] >> 4) != 4:
        return row
    offset = (segment[0] & 15) * 4
    end = int.from_bytes(segment[2:4], "big")
    if not 20 <= offset <= end:
        return row
    flags_and_offset = int.from_bytes(segment[6:8], "big")
    if flags_and_offset & 0x3FFF or end > wire - at:
        return row
    code = segment[9]
    if code != 6:
        return row
    l4 = segment[offset:end]
    if len(l4) < 20:
        return row
    header_size = (l4[12] >> 4) * 4
    segment_size = end - offset
    if not 20 <= header_size <= segment_size:
        return row
    sport, dport = struct.unpack("!HH", l4[:4])
    tcp_flags = l4[13]
    tcp_payload = segment_size - header_size
    return capture.PacketHeaders(
        ipaddress.ip_address(segment[12:16]),
        ipaddress.ip_address(segment[16:20]),
        sport, dport, "TCP", end, tcp_flags, tcp_payload, True,
    )


def classify_ctu13_label(raw_label):
    if "Botnet" in raw_label:
        sub = "Botnet-CC" if ("CC" in raw_label or "C&C" in raw_label) else "Botnet-Other"
        return "Botnet", sub
    if "Normal" in raw_label:
        return "Normal", "Normal"
    if "Background" in raw_label:
        return "Background", "Background"
    return "Other", raw_label


def parse_binetflow_verified(path):
    """Load verified Normal and Botnet TCP/UDP rows plus full label taxonomy counts."""
    taxonomy = Counter()
    proto_taxonomy = Counter()
    by_tuple = defaultdict(list)
    monitored_ips = set()
    total_rows = 0

    with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            total_rows += 1
            cls, sub = classify_ctu13_label(row["Label"])
            taxonomy[sub] += 1
            proto = row["Proto"].strip().lower()
            if cls not in ("Normal", "Botnet"):
                continue
            proto_taxonomy[(cls, proto)] += 1
            if proto not in ("tcp", "udp"):
                continue
            try:
                src_ip = ipaddress.ip_address(row["SrcAddr"].strip())
                dst_ip = ipaddress.ip_address(row["DstAddr"].strip())
                sport = int(row["Sport"], 0)
                dport = int(row["Dport"], 0)
                dt = datetime.strptime(row["StartTime"].strip(), "%Y/%m/%d %H:%M:%S.%f").replace(tzinfo=CEST)
                start_s = dt.timestamp()
                dur_s = float(row["Dur"])
                tot_pkts = int(row["TotPkts"])
                tot_bytes = int(row["TotBytes"])
            except (ValueError, KeyError):
                taxonomy["parse_skipped"] += 1
                continue
            if not (0 <= sport <= 65535 and 0 <= dport <= 65535):
                continue
            if str(src_ip).startswith("147.32."):
                monitored_ips.add(src_ip)
            if str(dst_ip).startswith("147.32."):
                monitored_ips.add(dst_ip)
            p_upper = "TCP" if proto == "tcp" else "UDP"
            key = (p_upper, *sorted(((src_ip, sport), (dst_ip, dport))))
            by_tuple[key].append((start_s, dur_s, tot_pkts, tot_bytes, cls, sub))

    for rows in by_tuple.values():
        rows.sort(key=lambda item: item[0])

    return {
        "total_rows": total_rows,
        "taxonomy": dict(taxonomy),
        "proto_taxonomy": {f"{k[0]}:{k[1]}": v for k, v in proto_taxonomy.items()},
        "monitored_ips": monitored_ips,
        "by_tuple": by_tuple,
    }


class ResearchFlowExtractor(FlowExtractor):
    """FlowExtractor with configurable active flow cap for offline research replay."""

    def __init__(self, capture_id, addresses, max_flows=8192):
        super().__init__(capture_id, addresses)
        self.max_flows = max_flows

    def feed_header(self, stamp, header):
        if self.finished:
            raise ValueError("feature_stream_closed")
        self.stats["records"] += 1
        if header is None or (header.src not in self.addresses and header.dst not in self.addresses):
            self.stats["outside_scope_or_unsupported_link_payload"] += 1
            return
        stamp_us = round(stamp * MICROSECONDS)
        if self.last_us is not None and stamp_us < self.last_us:
            self.stats["nonmonotonic_skipped"] += 1
            return
        self.last_us = stamp_us
        if header.sport is None or header.dport is None:
            self.stats["unkeyed_ip_packets"] += 1
            return
        while self.active:
            oldest = next(iter(self.active.values()))
            if stamp_us - oldest.last < capture.FLOW_TTL * MICROSECONDS:
                break
            _, expired = self.active.popitem(last=False)
            yield expired.complete(self.capture_id, "idle_timeout")
        origin = (header.src, header.sport)
        responder = (header.dst, header.dport)
        if origin == responder:
            self.stats["indistinguishable_direction"] += 1
            return
        direction = (header.protocol, origin, responder)
        key = (header.protocol, *sorted((origin, responder)))
        flow = self.active.pop(key, None)
        if flow is None:
            if len(self.active) >= self.max_flows:
                _, evicted = self.active.popitem(last=False)
                self.stats["capacity_evicted"] += 1
                yield evicted.complete(self.capture_id, "capture_boundary")
            initial_syn = (
                header.tcp_flags is not None
                and header.tcp_flags & (capture.TCP_SYN | capture.TCP_ACK | capture.TCP_RST | capture.TCP_FIN) == capture.TCP_SYN
            )
            flow = ActiveFlow(direction, stamp_us, stamp_us, initial_syn)
        reason = flow.add(header, direction, stamp_us)
        if reason:
            yield flow.complete(self.capture_id, reason)
        else:
            self.active[key] = flow


def match_flow(flow, by_tuple):
    proto, origin, responder = flow.direction
    key = (proto, *sorted((origin, responder)))
    candidates = by_tuple.get(key)
    if not candidates:
        return None, None, "no_tuple_candidate"
    start_s = flow.start_us / MICROSECONDS
    dur_s = (flow.end_us - flow.start_us) / MICROSECONDS
    pkts = flow.values[3] + flow.values[4]
    matched_classes = set()
    matched_subs = set()
    for b_start, b_dur, b_pkts, _b_bytes, cls, sub in candidates:
        if abs(start_s - b_start) <= 2.0 and b_pkts == pkts and abs(dur_s - b_dur) <= 2.0:
            matched_classes.add(cls)
            matched_subs.add(sub)
    if not matched_classes:
        # Check looser timing/packet diagnostic without accepting
        near = [c for c in candidates if abs(start_s - c[0]) <= 2.0]
        return None, None, "packet_or_dur_mismatch" if near else "time_mismatch"
    if len(matched_classes) > 1:
        return None, None, "label_conflict"
    cls = next(iter(matched_classes))
    sub = "Botnet-CC" if "Botnet-CC" in matched_subs else next(iter(matched_subs))
    return cls, sub, "exact"


def extract_scenario(scenario_id, family, pcap_path, binetflow_path, out_jsonl, *, strict_endpoints=False, max_flows=8192):
    t0 = time.monotonic()
    bf = parse_binetflow_verified(binetflow_path)
    monitored = bf["monitored_ips"]
    by_tuple = bf["by_tuple"]
    extractor = ResearchFlowExtractor(f"ctu13-sc{scenario_id:02d}", monitored, max_flows=max_flows)
    decoder = capture.endpoints if strict_endpoints else endpoints_ctu13_base_tcp

    counts = Counter()
    matched_labels = Counter()
    matched_subs = Counter()
    end_reasons = Counter()
    abstentions = Counter()
    written = 0

    def handle_flow(cf):
        nonlocal written
        if cf.values is None:
            abstentions[cf.abstention or cf.end_reason] += 1
            return
        end_reasons[cf.end_reason] += 1
        cls, sub, status = match_flow(cf, by_tuple)
        counts["match_" + status] += 1
        if status == "exact":
            matched_labels[cls] += 1
            matched_subs[sub] += 1
            proto, origin, responder = cf.direction
            tuple_key = hashlib.sha256(
                f"{proto}:{sorted((str(origin), str(responder)))}".encode("ascii")
            ).hexdigest()[:24]
            row = {
                "scenario": scenario_id,
                "family": family,
                "label": cls,
                "sublabel": sub,
                "schema": SCHEMA,
                "start_us": cf.start_us,
                "end_us": cf.end_us,
                "end_reason": cf.end_reason,
                "tuple_hash": tuple_key,
                "values": list(cf.values),
            }
            out_fh.write(json.dumps(row, allow_nan=False) + "\n")
            written += 1

    monitored_v4 = frozenset(ip.packed for ip in monitored if ip.version == 4)
    monitored_v6 = frozenset(ip.packed for ip in monitored if ip.version == 6)

    with out_jsonl.open("w", encoding="utf-8") as out_fh, bz2.open(pcap_path, "rb") as stream:
        for stamp, wire, frame in read_pcapng(stream):
            counts["pcap_packets"] += 1
            # Fast-path IP scope filter before constructing full PacketHeaders objects
            if len(frame) >= 34 and frame[12:14] == b"\x08\x00":
                if frame[26:30] not in monitored_v4 and frame[30:34] not in monitored_v4:
                    counts["outside_monitored_ips"] += 1
                    continue
            elif len(frame) >= 54 and frame[12:14] == b"\x86\xdd":
                if frame[22:38] not in monitored_v6 and frame[38:54] not in monitored_v6:
                    counts["outside_monitored_ips"] += 1
                    continue
            header = decoder(frame[:128], wire)
            if header is None:
                counts["non_ip_packets"] += 1
                continue
            if header.src not in monitored and header.dst not in monitored:
                counts["outside_monitored_ips"] += 1
                continue
            counts["in_scope_packets"] += 1
            for cf in extractor.feed_header(stamp, header):
                handle_flow(cf)
        for cf in extractor.finish():
            handle_flow(cf)

    elapsed = round(time.monotonic() - t0, 2)
    return {
        "scenario": scenario_id,
        "family": family,
        "mode": "strict_endpoints" if strict_endpoints else "ctu13_base_tcp_header",
        "max_flows": max_flows,
        "elapsed_seconds": elapsed,
        "monitored_ip_count": len(monitored),
        "binetflow_total_rows": bf["total_rows"],
        "binetflow_taxonomy": bf["taxonomy"],
        "binetflow_proto_taxonomy": bf["proto_taxonomy"],
        "pcap_counts": dict(counts),
        "extractor_stats": dict(extractor.stats),
        "completed_end_reasons": dict(end_reasons),
        "abstentions": dict(abstentions),
        "matched_labels": dict(matched_labels),
        "matched_sublabels": dict(matched_subs),
        "written_rows": written,
    }
