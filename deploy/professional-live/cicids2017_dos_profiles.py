"""Compare DoS replay admission and TCP closure without exporting model inputs."""

import argparse
from collections import Counter
import json
from pathlib import Path
from time import perf_counter

import pcap_features
from cicids2017 import AlignmentAudit, CAPTURES, extract, label_time, verified
from cicids2017_distrinet import MEMBERS, read_labels, verified_archive


PROFILES = {"live_limits": (256, False), "research_capacity": (8192, False), "research_mutual_fin": (8192, True)}
SLICES = (("9:53", "9:59"), ("10:15", "10:21"), ("10:43", "10:49"),
          ("11:11", "11:17"), ("3:12", "3:18"))


class CountOutcomes:
    def __init__(self):
        self.ids = set()

    def write(self, value):
        row = json.loads(value)
        self.ids.add((row["segment"], row["row"]))
        return len(value)


def mutual_fin(original):
    def add(flow, header, direction, stamp):
        reason = original(flow, header, direction, stamp)
        if reason is None and flow.fin_mask == 3 and header.tcp_flags is not None:
            return "tcp_mutual_fin_research"
        return reason
    return add


def run(dataset, archive, profile):
    verified_archive(archive)
    capture = verified(dataset, *CAPTURES[5])
    intervals = tuple(tuple(label_time(f"5/7/2017 {clock}", 5)[0] // 1_000_000 for clock in pair)
                      for pair in SLICES)
    audit = AlignmentAudit((MEMBERS[5],))
    labels, _ = read_labels(archive, 5, audit)
    source = {key: rows for key, entries in labels.items()
              if (rows := [row for row in entries if any(low <= row[1] // 1_000_000 < high
                                                        for low, high in intervals)])}
    # Retain other rows on the selected tuples so competing labels can still veto a match.
    selected = {key: labels[key] for key in source}
    del labels
    cap, alternative = PROFILES[profile]
    previous_cap = pcap_features.MAX_FLOWS
    previous_add = pcap_features.ActiveFlow.add
    started = perf_counter()
    outcome = CountOutcomes()
    try:
        pcap_features.MAX_FLOWS = cap
        if alternative:
            pcap_features.ActiveFlow.add = mutual_fin(previous_add)
        stats, matched = extract(capture, outcome, selected, audit, reorder=True,
                                 capture_bounds=(intervals[0][0], intervals[-1][1]), capture_regions=intervals)
    finally:
        pcap_features.ActiveFlow.add = previous_add
        pcap_features.MAX_FLOWS = previous_cap
    return {"profile": profile, "research_only": True, "separate_samples_utc_seconds": intervals,
            "max_active_flows": cap, "close_at_second_fin": alternative, "rows_exported": False,
            "elapsed_seconds": round(perf_counter() - started, 2), "capture_md5": CAPTURES[5][1],
            "source_counts": Counter(row[-3] for rows in source.values() for row in rows),
            "distinct_exact_source_rows": Counter(row[-3] for rows in source.values() for row in rows
                                                   if row[-2:] in outcome.ids),
            "stats": stats, "emitted_counts": matched, "classes": audit.summarize(source)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("profile", choices=PROFILES)
    args = parser.parse_args()
    if args.output.exists() or args.output.resolve().is_relative_to(args.dataset.resolve()):
        parser.error("Use a new diagnostic destination outside the dataset")
    result = run(args.dataset, args.archive, args.profile)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
