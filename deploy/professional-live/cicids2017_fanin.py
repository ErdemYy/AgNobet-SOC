"""Offline target-window observations for assessing visible source diversity."""

import argparse
from collections import Counter
from ipaddress import ip_address
import json
from pathlib import Path
import subprocess

from capture import SNAPLEN, WIRESHARK, endpoints, packet_records
from cicids2017 import CAPTURES, label_time, order_capture_records, verified


WINDOW_SECONDS = 5
MAX_IDENTITIES = 32_768
OBSERVATIONS = (
    ("Wednesday DoS scenario context", 5, "9:50", "9:56"),
    ("Friday reference context", 7, "3:36", "3:40"),
    ("Friday DDoS scenario context", 7, "3:56", "4:02"),
)


def summarize(records, target, start, stop):
    windows = {}
    for record in records:
        if record is None:
            continue
        stamp, wire, frame = record
        bucket = int(stamp) // WINDOW_SECONDS * WINDOW_SECONDS
        if not start <= bucket < stop:
            raise ValueError("Window input outside the verified interval")
        header = endpoints(frame[:SNAPLEN], wire)
        if header is None or header.dst != target or header.protocol not in ("TCP", "UDP"):
            continue
        counts, sources, flows = windows.setdefault(bucket, (Counter(), set(), set()))
        counts["transport_packets"] += 1
        if not header.transport_complete or header.sport is None or header.dport is None:
            counts["incomplete_headers"] += 1
            continue
        sources.add(header.src)
        flows.add((header.src, header.sport, header.dport, header.protocol))
        if len(flows) > MAX_IDENTITIES:
            raise ValueError("Target window identity budget exceeded")
    return [
        {"start_utc": bucket, "packets": counts["transport_packets"],
         "packets_per_second": counts["transport_packets"] / WINDOW_SECONDS,
         "incomplete_headers": counts["incomplete_headers"], "visible_sources": len(sources),
         "distinct_inbound_tuples": len(flows)}
        for bucket, (counts, sources, flows) in sorted(windows.items())
    ]


def run(dataset):
    captures = {day: verified(dataset, *CAPTURES[day]) for day in (5, 7)}
    output = {}
    # The published victim is used only to select the observed target, not to assign labels.
    target = ip_address("192.168.10.50")
    for context, day, lower, upper in OBSERVATIONS:
        start, stop = [label_time(f"{day}/7/2017 {clock}", day)[0] // 1_000_000 for clock in (lower, upper)]
        args = [WIRESHARK / "editcap.exe", "-F", "pcap", "-s", str(SNAPLEN),
                "-A", str(start), "-B", str(stop), captures[day], "-"]
        with subprocess.Popen(args, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as reader:
            try:
                records = packet_records(reader.stdout, snaplen_limit=262_144)
                rows = summarize(order_capture_records(records, Counter()), target, start, stop)
            except BaseException:
                reader.kill()
                raise
            if reader.wait() != 0:
                raise ValueError("PCAP conversion failed")
        output[context] = {"interval_utc": [start, stop], "windows": rows}
    return {"kind": "offline_window_observations_without_classification", "window_seconds": WINDOW_SECONDS,
            "target": "published_internal_victim", "observations": output}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists() or args.output.resolve().is_relative_to(args.dataset.resolve()):
        parser.error("Use a new diagnostic destination outside the dataset")
    result = run(args.dataset)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
