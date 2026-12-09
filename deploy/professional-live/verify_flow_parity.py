"""Compare header observations with archived Zeek conn from the identical fixture."""

import hashlib
import ipaddress
import json
import math
from pathlib import Path
import sys
from datetime import UTC, datetime

from capture import Capture, FLOW_TTL, SNAPLEN, TCP_FIN, TCP_RST, TCP_SYN, endpoints, packet_records

BASE = Path(__file__).resolve().parents[2] / "data"
RUN = BASE / "runs" / "596049a42fd34173b3c3377437254190"
FIXTURE = BASE / "fixtures" / "agnobet-lab-fixture.pcap"
PCAP_SHA = "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c"
CONN_SHA = "f5f9ab7dc5bd1ec3c7f9ac878bc23d7f0eac97cddc1355d91ec464ad303a916d"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify():
    pcap = digest(FIXTURE)
    if pcap != PCAP_SHA or pcap != digest(RUN / "input" / "capture.pcap"):
        raise ValueError("PCAP identity mismatch")
    historical = RUN / "zeek" / "conn.log"
    if digest(historical) != CONN_SHA:
        raise ValueError("Archived reference identity mismatch")
    reference = [json.loads(line) for line in historical.read_text(encoding="utf-8").splitlines()]
    capture = Capture()
    with FIXTURE.open("rb") as stream:
        records = [row for row in packet_records(stream, 65535) if row is not None]
    if len(records) > 256:
        raise ValueError("unexpected fixture size")
    scoped = {packet[0] for _, wire, data in records if (packet := endpoints(data[:SNAPLEN], wire))}
    scoped.update(packet[1] for _, wire, data in records if (packet := endpoints(data[:SNAPLEN], wire)))
    for timestamp, wire, data in records:
        capture.observe((timestamp, wire, data[:SNAPLEN]), scoped, timestamp)

    def peer(raw):
        return capture.masked(ipaddress.ip_address(raw), True)

    fields = ("orig_pkts", "resp_pkts", "orig_ip_bytes", "resp_ip_bytes", "observed_duration_s",
              "close_adjusted_duration_s", "transport", "dst_port", "origin_direction",
              "tcp_syn_fin_rst", "service", "conn_state")
    matches = dict.fromkeys(fields, 0)
    misses = dict.fromkeys(fields, 0)
    unavailable = dict.fromkeys(fields, 0)
    comparisons = []
    for row in reference:
        src = [peer(row["id.orig_h"]), row["id.orig_p"]]
        dst = [peer(row["id.resp_h"]), row["id.resp_p"]]
        proto = row["proto"].upper()
        observed = capture.flows.get((proto, *sorted((tuple(src), tuple(dst)))))
        if not observed:
            continue
        item = observed[1]
        flow = item["flow"]
        tcp = flow.get("tcp")
        duration = row.get("duration")
        adjusted = flow["durationSeconds"] if proto == "UDP" else tcp["durationThroughCloseSeconds"]
        if tcp and tcp["completeHeaders"]:
            flags = tuple(tuple(bool(tcp[key] & bit) for bit in (TCP_SYN, TCP_FIN, TCP_RST))
                          for key in ("originFlags", "responseFlags"))
            history = row.get("history", "")
            expected_flags = tuple(tuple(flag in history for flag in direction)
                                   for direction in ("SFR", "hfr"))
            flag_match = flags == expected_flags
        else:
            flag_match = None
        exact = {
            "orig_pkts": flow["originPackets"] == row.get("orig_pkts"),
            "resp_pkts": flow["responsePackets"] == row.get("resp_pkts"),
            "orig_ip_bytes": flow["originIpBytes"] == row.get("orig_ip_bytes"),
            "resp_ip_bytes": flow["responseIpBytes"] == row.get("resp_ip_bytes"),
            "observed_duration_s": math.isclose(flow["durationSeconds"], duration, abs_tol=2e-6)
            if duration is not None else None,
            "close_adjusted_duration_s": math.isclose(adjusted, duration, abs_tol=2e-6)
            if adjusted is not None and duration is not None else None,
            "transport": item["protocol"] == proto,
            "dst_port": flow["responder"][1] == row["id.resp_p"],
            "origin_direction": flow["origin"] == src and flow["responder"] == dst,
            "tcp_syn_fin_rst": flag_match, "service": None, "conn_state": None,
        }
        for name, passed in exact.items():
            (unavailable if passed is None else matches if passed else misses)[name] += 1
        comparisons.append({
            "reference_uid": row["uid"], "protocol": proto,
            "reference_duration_s": duration, "observed_duration_s": flow["durationSeconds"],
            "close_adjusted_duration_s": adjusted, "reference_service": row.get("service"),
            "reference_conn_state": row.get("conn_state"), "fields": exact,
        })
    if not comparisons:
        raise ValueError("no comparable flows")
    return {"time": datetime.now(UTC).isoformat(), "source": "archived_lab_fixture", "pcap_sha256": pcap,
            "reference_conn_sha256": CONN_SHA, "packets": len(records), "candidate_flows": len(capture.flows),
            "reference_flows": len(reference), "paired_flows": len(comparisons), "duration_tolerance_seconds": 2e-6,
            "matches": matches, "mismatches": misses, "unavailable": unavailable, "comparisons": comparisons,
            "flow_idle_seconds": FLOW_TTL, "unpaired_reference_protocols": sorted(
                row["proto"] for row in reference if row["uid"] not in {pair["reference_uid"] for pair in comparisons}),
            "grouping": "first observed direction; bounded idle expiry; no Zeek transport state or service analyzer",
            "service": "unavailable_from_header_observations", "conn_state": "not_inferred",
            "integration": "BLOCKED_FEATURE_SCHEMA_MISMATCH"}


if __name__ == "__main__":
    with Path(sys.argv[1]).open("x", encoding="utf-8") as result:
        json.dump(verify(), result, indent=2)
