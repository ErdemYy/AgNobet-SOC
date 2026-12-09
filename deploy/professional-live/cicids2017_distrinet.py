"""Align the pinned DistriNet 2021 relabeling to the unchanged PCAP flow contract."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import UTC, datetime, timedelta, timezone
from hashlib import file_digest
from io import TextIOWrapper
from ipaddress import ip_address
import json
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

import pcap_features
from cicids2017 import AlignmentAudit, CAPTURES, SCOPE, extract, label_time as unb_time, tuple_key, verified
from pcap_features import MICROSECONDS, SCHEMA


ARCHIVE_BYTES = 333_841_436
ARCHIVE_SHA256 = "4d535da19795d85376ae1397d161329e3b06fc47d9a5a68cd9be2cd7ecee0f2a"
MEMBERS = {5: "Wednesday-WorkingHours.csv", 7: "Friday-WorkingHours.csv"}
SUMMER_TIME = timezone(timedelta(hours=2))


def verified_archive(path):
    with path.open("rb") as stream:
        if path.stat().st_size != ARCHIVE_BYTES or stream.read(4) != b"PK\x03\x04":
            raise ValueError("DistriNet ZIP identity mismatch")
        stream.seek(0)
        if file_digest(stream, "sha256").hexdigest() != ARCHIVE_SHA256:
            raise ValueError("DistriNet archive differs from the locally verified copy")


def label_time(value, day):
    date, clock, period = value.split()
    dd, month, year = map(int, date.split("/"))
    hour, minute, second = map(int, clock.split(":"))
    if (dd, month, year) != (day, 7, 2017) or period not in ("AM", "PM") or not 1 <= hour <= 12:
        raise ValueError("Unexpected DistriNet timestamp")
    date = datetime(year, month, dd, hour % 12 + 12 * (period == "PM"), minute, second, tzinfo=SUMMER_TIME)
    if date.astimezone(UTC).day != day:
        raise ValueError("DistriNet time falls outside its capture day")
    return int(date.timestamp()) * MICROSECONDS


def read_labels(path, day, audit):
    member = MEMBERS[day]
    labels, totals = defaultdict(list), Counter()
    invalid = set()
    addresses = {}
    with ZipFile(path) as archive:
        entry = archive.getinfo(member)
        if entry.file_size > 300_000_000:
            raise ValueError("Unexpected DistriNet label member size")
        with archive.open(entry) as stream:
            reader = csv.reader(TextIOWrapper(stream, encoding="utf-8-sig", newline=""))
            columns = next(reader)
            fields = ("Flow ID", "Src IP", "Src Port", "Dst IP", "Dst Port", "Protocol", "Timestamp",
                      "Flow Duration", "Total Fwd Packet", "Total Bwd packets", "Label")
            indices = [columns.index(field) for field in fields]
            for line, data in enumerate(reader, 2):
                if line > 800_000 or len(data) != len(columns):
                    raise ValueError("DistriNet CSV row is invalid")
                identity, src, sport, dst, dport, proto, stamp, dur, fwd, bwd, label = (data[i].strip() for i in indices)
                totals[label] += 1
                if proto not in ("6", "17"):
                    audit.exclusions[label]["unsupported_protocol"] += 1
                    continue
                for address in (src, dst):
                    if address not in addresses:
                        addresses[address] = ip_address(address)
                src_ip, dst_ip = addresses[src], addresses[dst]
                if src_ip.version != 4 or dst_ip.version != 4 or (src_ip not in SCOPE and dst_ip not in SCOPE):
                    audit.exclusions[label]["outside_scope"] += 1
                    continue
                origin, responder = (int(src_ip), int(sport)), (int(dst_ip), int(dport))
                key = tuple_key("TCP" if proto == "6" else "UDP", origin, responder)
                forward = f"{src}-{dst}-{sport}-{dport}-{proto}"
                reverse = f"{dst}-{src}-{dport}-{sport}-{proto}"
                duration, forward_count, back_count = int(dur), int(fwd), int(bwd)
                if (identity not in (forward, reverse) or min(duration, forward_count, back_count) < 0
                        or not (0 <= origin[1] <= 65535 and 0 <= responder[1] <= 65535)):
                    audit.exclusions[label]["invalid_identity_or_measurement"] += 1
                    invalid.add(key)
                    continue
                start = label_time(stamp, day)
                labels[key].append((origin, start, start + MICROSECONDS, duration, forward_count, back_count,
                                    label, member, line))
    for key in invalid:
        for row in labels.pop(key, ()):
            audit.exclusions[row[-3]]["same_tuple_as_invalid_row"] += 1
    return labels, totals


def run(dataset, archive, output, day, *, research_holdout=False):
    capture = verified(dataset, *CAPTURES[day])
    verified_archive(archive)
    audit = AlignmentAudit((MEMBERS[day],))
    labels, totals = read_labels(archive, day, audit)
    print(f"Verified {capture.name}; read {sum(totals.values()):,} DistriNet rows", flush=True)
    destination = output / f"day-{day}.jsonl"
    proof = destination.with_suffix(".json")
    if destination.exists() or proof.exists():
        raise FileExistsError(destination)
    pending = destination.with_suffix(".partial")
    started = perf_counter()
    bounds = None
    cap = pcap_features.MAX_FLOWS
    if research_holdout:
        bounds = tuple(unb_time(f"7/7/2017 {clock}", 7)[0] // MICROSECONDS for clock in ("3:41", "4:02"))
    try:
        if research_holdout:
            pcap_features.MAX_FLOWS = 8192
        with pending.open("x", encoding="utf-8") as stream:
            stats, matched = extract(capture, stream, labels, audit, reorder=True, capture_bounds=bounds)
    finally:
        pcap_features.MAX_FLOWS = cap
    pending.rename(destination)
    report = {"source": "DistriNet WTMC2021 archive updated 2021-11-24", "archive_sha256": ARCHIVE_SHA256,
              "capture": CAPTURES[day], "source_member": MEMBERS[day], "schema": SCHEMA,
              "elapsed_seconds": round(perf_counter() - started, 2), "publisher_classes": totals,
              "research_only": research_holdout, "active_flow_limit": 8192 if research_holdout else cap,
              "capture_bounds_utc_seconds": bounds,
              "alignment": stats, "matched_before_deduplication": matched,
              "publisher_rows_by_class": audit.summarize(labels)}
    with proof.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
    print(json.dumps({"day": day, "elapsed_seconds": report["elapsed_seconds"], "matched": matched}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("day", type=int, choices=CAPTURES)
    parser.add_argument("--research-holdout", action="store_true", help="Use the isolated Friday research replay")
    args = parser.parse_args()
    if args.research_holdout and args.day != 7:
        parser.error("The high-capacity research holdout is defined only for Friday")
    if args.output.resolve().is_relative_to(args.dataset.resolve()):
        parser.error("Use a dedicated output directory outside the capture dataset")
    args.output.mkdir(parents=True, exist_ok=True)
    run(args.dataset, args.archive, args.output, args.day, research_holdout=args.research_holdout)
