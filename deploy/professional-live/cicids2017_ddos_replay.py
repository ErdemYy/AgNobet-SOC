"""Controlled offline comparison of CICIDS2017 DDoS flow admission settings."""

import argparse
from collections import Counter
from io import TextIOBase
import json
from pathlib import Path
from time import perf_counter

import pcap_features
from cicids2017 import ARCHIVE, CAPTURES, AlignmentAudit, extract, label_time, load_labels, verified
from cicids2017_distrinet import MEMBERS as DISTRI_MEMBERS, read_labels, verified_archive


CASES = {
    "record_order": (False, 256, 30),
    "time_order": (True, 256, 30),
    "capacity_only": (True, 8192, 30),
    "shorter_idle": (True, 8192, 15),
}


class MatchedWindows(TextIOBase):
    def __init__(self):
        self.windows = {}

    def write(self, row):
        match = json.loads(row)
        start = match["start_us"] // 5_000_000 * 5
        self.windows.setdefault(start, Counter())[match["label"]] += 1
        return len(row)


def run(dataset, case, revised=None):
    start = label_time("7/7/2017 3:56", 7)[0]
    stop = label_time("7/7/2017 4:02", 7)[0]
    capture = verified(dataset, *CAPTURES[7])
    if revised is None:
        archive = verified(dataset, *ARCHIVE)
        audit = AlignmentAudit()
        all_labels, _, _ = load_labels(archive, 7, audit)
    else:
        verified_archive(revised)
        audit = AlignmentAudit((DISTRI_MEMBERS[7],))
        all_labels, _ = read_labels(revised, 7, audit)
    labels = {key: rows for key, rows in all_labels.items() if any(
        row[-3] == "DDoS" and start <= row[1] < stop for row in rows
    )}
    del all_labels
    in_range = {key: [row for row in rows if start <= row[1] < stop] for key, rows in labels.items()}
    source_counts = Counter(row[-3] for rows in in_range.values() for row in rows)
    reorder, cap, idle = CASES[case]
    original = pcap_features.MAX_FLOWS, pcap_features.FLOW_TTL
    started = perf_counter()
    observations = MatchedWindows()
    try:
        # This process emits only diagnostics. It never publishes model inputs.
        pcap_features.MAX_FLOWS, pcap_features.FLOW_TTL = cap, idle
        stats, matched = extract(capture, observations, labels, audit, reorder=reorder,
                                 capture_bounds=(start // 1_000_000, stop // 1_000_000))
    finally:
        pcap_features.MAX_FLOWS, pcap_features.FLOW_TTL = original
    classes = audit.summarize(in_range)
    return {"case": case, "publisher": "DistriNet" if revised else "UNB CIC",
            "research_only": True, "elapsed_seconds": round(perf_counter() - started, 2),
            "time_ordered": reorder, "active_limit": cap, "idle_seconds": idle,
            "interval_utc_us": [start, stop], "source_counts": source_counts,
            "stats": stats, "matches": matched, "classes": classes,
            "matched_flow_starts_per_5_second_window": observations.windows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("case", choices=CASES)
    parser.add_argument("--distrinet", type=Path)
    args = parser.parse_args()
    if args.output.exists() or args.output.resolve().is_relative_to(args.dataset.resolve()):
        parser.error("Use a new diagnostic destination outside the dataset")
    result = run(args.dataset, args.case, args.distrinet)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
