"""Measure connection and time groups without using them as campaign IDs."""

import argparse
from collections import Counter
from ipaddress import ip_address
import json
from pathlib import Path
import struct

from cicids2017 import SCOPE, tuple_key
from cicids2017_distrinet import verified_archive
from cicids2017_distrinet_evaluate import publisher_keys, read_flows
from train_cicids2017 import digest, write_json


def audit(rows, keys, label):
    positives = [row for row in rows if row["label"] == label]
    if not positives:
        raise ValueError("Expected recovered positive evidence")
    intervals = sorted((row["start_us"], row["end_us"]) for row in positives)
    endpoints, families, tuples, hosts, tcp_controls = set(), set(), set(), set(), set()
    vectors = Counter()
    starts_60, starts_300 = Counter(), Counter()
    for row in positives:
        proto, first, second = keys[row["segment"], row["row"]]
        key = tuple_key(proto, first, second)
        tuples.add(key)
        endpoints.add(tuple(sorted((first[0], second[0]))))
        for local, peer in ((first, second), (second, first)):
            if ip_address(local[0]) in SCOPE:
                hosts.add(local[0])
                families.add((proto, local[0], peer[0], peer[1]))
                tcp_controls.add((row["start_us"] // 60_000_000, local[0], proto))
        vectors[float_vector(row["values"])] += 1
        starts_60[row["start_us"] // 60_000_000] += 1
        starts_300[row["start_us"] // 300_000_000] += 1
    controls, same_vector = 0, 0
    for row in rows:
        if row["label"] != "BENIGN":
            continue
        proto, first, second = keys[row["segment"], row["row"]]
        minute = row["start_us"] // 60_000_000
        if any((minute, endpoint[0], proto) in tcp_controls for endpoint in (first, second)):
            controls += 1
            same_vector += float_vector(row["values"]) in vectors
    separated = 0
    covered_until = None
    for start, stop in intervals:
        if covered_until is None or start - covered_until > 60_000_000:
            separated += 1
        covered_until = max(covered_until or stop, stop)
    return {"label": label, "matched_rows": len(positives), "first_start_us": intervals[0][0],
            "last_end_us": max(end for _, end in intervals), "unique_unordered_tuple": len(tuples),
            "unique_peer_ip_pairs": len(endpoints), "local_host_count": len(hosts),
            "unique_local_peer_transport_port_families": len(families),
            "distinct_float32_vectors": len(vectors), "time_bins_60s": starts_60,
            "time_bins_300s": starts_300, "activity_groups_separated_by_over_60s": separated,
            "same_minute_host_transport_benign_rows": controls, "control_rows_with_positive_vector": same_vector}


def float_vector(values):
    return struct.pack(f"<{len(values)}f", *(float("nan") if value is None else value for value in values))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    archive = args.evidence / "dataset.zip"
    verified_archive(archive)
    result = {}
    for label, folder, campaign in (("Bot", "distrinet-aligned", "Friday Bot/Ares"),
                                    ("DDoS", "ddos-holdout-research", "Friday DDoS")):
        directory = args.evidence / folder
        rows = [row for row in read_flows(directory, 7) if row["label"] in (label, "BENIGN")]
        keys = publisher_keys(archive, rows, revised=True)
        result[label] = audit(rows, keys, label) | {"published_campaign": campaign,
            "supported_independent_campaigns": 1, "dedicated_model_status": "BLOCKED",
            "aligned_sha256": digest(directory / "day-7.jsonl")}
    write_json(args.output, result)
