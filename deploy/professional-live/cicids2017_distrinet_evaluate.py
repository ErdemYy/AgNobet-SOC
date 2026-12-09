"""Compare exact original/revised labels and preflight campaign-disjoint evaluation."""

import argparse
from collections import Counter, defaultdict
import csv
from io import TextIOWrapper
import json
from pathlib import Path
from zipfile import ZipFile

import lightgbm
import numpy as np

from cicids2017 import ARCHIVE, tuple_key, verified
from cicids2017_distrinet import verified_archive
from cicids2017_generalization import CAMPAIGNS, DDoS_CAMPAIGNS, PHASES, assign_phase, evaluate, score, split
from pcap_features import FEATURES, SCHEMA
from train_cicids2017 import digest, write_json


def read_flows(directory, day):
    path = directory / f"day-{day}.jsonl"
    source_report = json.loads(path.with_suffix(".json").read_bytes())
    if source_report["schema"] != SCHEMA:
        raise ValueError("Unexpected alignment evidence")
    with path.open(encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream]
    if Counter(row["label"] for row in rows) != source_report["matched_before_deduplication"]:
        raise ValueError("Row count disagrees with alignment evidence")
    return rows


def publisher_keys(path, rows, *, revised):
    wanted = defaultdict(dict)
    for row in rows:
        wanted[row["segment"]][row["row"]] = row["label"]
    keys = {}
    with ZipFile(path) as archive:
        for segment, identities in wanted.items():
            member = segment if revised else f"TrafficLabelling /{segment}.pcap_ISCX.csv"
            with archive.open(member) as stream:
                reader = csv.reader(TextIOWrapper(stream, encoding="utf-8-sig" if revised else "latin1", newline=""))
                header = [name.strip() for name in next(reader)]
                fields = ("Src IP", "Src Port", "Dst IP", "Dst Port") if revised else (
                    "Source IP", "Source Port", "Destination IP", "Destination Port")
                indices = [header.index(name) for name in ("Protocol", *fields, "Label")]
                for line, data in enumerate(reader, 2):
                    if line not in identities:
                        continue
                    proto, src, sport, dst, dport, name = (data[i].strip() for i in indices)
                    if name != identities[line]:
                        raise ValueError("Publisher row changed after alignment")
                    keys[segment, line] = (proto, (src, int(sport)), (dst, int(dport)))
    if len(keys) != sum(map(len, wanted.values())):
        raise ValueError("Missing publisher identity")
    return keys


def compare_rows(original, updated, original_keys, updated_keys):
    def groups(rows, keys):
        output = defaultdict(list)
        for row in rows:
            direct = keys[row["segment"], row["row"]]
            output[direct, row["start_us"], row["end_us"], tuple(row["values"])].append(row)
        return output

    old = groups(original, original_keys)
    new = groups(updated, updated_keys)
    transitions = defaultdict(Counter)
    exclusions = defaultdict(Counter)
    usable = []
    used = Counter((row["segment"], row["row"]) for row in updated)
    for identity, rows in new.items():
        predecessors = old.get(identity, ())
        if len(rows) != 1 or len(predecessors) > 1:
            for row in rows:
                exclusions[row["label"]]["ambiguous_physical_identity"] += 1
            continue
        row = rows[0]
        original_label = predecessors[0]["label"] if predecessors else None
        revised_label = row["label"]
        if original_label is not None:
            transitions[original_label][revised_label] += 1
        if original_label is not None and original_label.casefold() != revised_label.casefold():
            exclusions[revised_label]["conflicting_exact_original_label"] += 1
        elif used[row["segment"], row["row"]] != 1:
            exclusions[revised_label]["reused_revised_publisher_row"] += 1
        elif revised_label.endswith(" - Attempted") or revised_label == "DoS Hulk":
            exclusions[revised_label]["excluded_from_effective_attack_experiment"] += 1
        else:
            usable.append(row)
    return usable, transitions, exclusions


def frozen_binary_test(directory, usable, groups, exposed, training_groups):
    artifact = directory / "cicids2017-binary.txt"
    evidence = json.loads((directory / "evaluation.json").read_bytes())
    fingerprint = digest(artifact)
    if fingerprint != evidence["model_sha256"] or evidence["schema"] != SCHEMA:
        raise ValueError("Frozen binary model identity mismatch")
    reserved = {np.asarray(row["values"], dtype="<f4").tobytes() for row in exposed}
    unique = defaultdict(list)
    exclusions = Counter()
    for row in usable:
        if row["day"] != 7:
            continue
        key = np.asarray(row["values"], dtype="<f4").tobytes()
        if key in reserved:
            exclusions["previous_vector"] += 1
        elif groups[row["segment"], row["row"]] in training_groups:
            exclusions["previous_training_tuple"] += 1
        else:
            unique[key].append(row)
    test = [bucket[0] for bucket in unique.values() if len({row["label"] for row in bucket}) == 1]
    raw = np.asarray([row["label"] for row in test], dtype=str)
    y = raw != "BENIGN"
    threshold = evidence["untuned_threshold"]
    result = {"model_sha256": fingerprint, "threshold": threshold, "support": Counter(raw), "exclusions": exclusions}
    if len(set(y)) != 2:
        return result | {"status": "insufficient_novel_test_support"}
    model = lightgbm.Booster(model_file=str(artifact))
    if tuple(model.feature_name()) != FEATURES:
        raise ValueError("Binary model feature order differs from replay")
    vectors = np.asarray([row["values"] for row in test], dtype="<f4")
    prediction = model.predict(vectors, num_threads=1) >= threshold
    per_attack = {}
    for label in sorted(CAMPAIGNS["test"]):
        mask = raw == label
        per_attack[label] = score(y[mask | ~y], prediction[mask | ~y]) if mask.any() else None
    return result | {"status": "frozen_open_domain_test", "metrics": score(y, prediction), "per_attack": per_attack}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("old", type=Path)
    parser.add_argument("aligned", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--binary-baseline", type=Path)
    parser.add_argument("--research-ddos-holdout", type=Path)
    args = parser.parse_args()
    if args.report.exists():
        raise FileExistsError(args.report)
    original_zip = verified(args.dataset, *ARCHIVE)
    verified_archive(args.archive)
    support, evidence, previous, exposed, usable, groups = {}, {}, [], [], [], {}
    training_groups = set()
    for day in (5, 7):
        before, after = (read_flows(source, day) for source in (args.old, args.aligned))
        if day == 7:
            # Conservatively reserve the full previous Friday alignment, including prior test rows.
            previous = before
        old_keys = publisher_keys(original_zip, before, revised=False)
        exposed.extend(before)
        if day == 5:
            training_groups.update(tuple_key(*key) for key in old_keys.values())
        new_keys = publisher_keys(args.archive, after, revised=True)
        kept, changes, exclusions = compare_rows(before, after, old_keys, new_keys)
        for row in kept:
            row["day"] = day
        usable.extend(kept)
        groups.update({identity: tuple_key(*key) for identity, key in new_keys.items()})
        support[day] = Counter(row["label"] for row in kept)
        evidence[day] = {"shared_exact_flows_by_label_pair": changes, "excluded_by_reason_and_class": exclusions,
                         "original_sha256": digest(args.old / f"day-{day}.jsonl"),
                         "revised_sha256": digest(args.aligned / f"day-{day}.jsonl")}
    research, research_evidence = [], None
    if args.research_ddos_holdout:
        source_proof = json.loads((args.research_ddos_holdout / "day-7.json").read_bytes())
        if source_proof.get("research_only") is not True or source_proof.get("active_flow_limit") != 8192:
            raise ValueError("The supplied holdout is not the isolated DDoS replay")
        captured = read_flows(args.research_ddos_holdout, 7)
        research_keys = publisher_keys(args.archive, captured, revised=True)
        # These rows can replace the late Friday test only. They never enter development.
        reconciled, relabels, removed = compare_rows(previous, captured, old_keys, research_keys)
        research = [row | {"day": 7, "phase": "test"} for row in reconciled if row["label"] in ("DDoS", "BENIGN")]
        groups.update({identity: tuple_key(*key) for identity, key in research_keys.items()})
        research_evidence = {"research_only": True, "source": source_proof["capture_bounds_utc_seconds"],
                             "aligned_sha256": digest(args.research_ddos_holdout / "day-7.jsonl"),
                             "usable_by_class": Counter(row["label"] for row in research),
                             "shared_exact_flows_by_label_pair": relabels, "excluded": removed}
    plans, selected = {}, None
    for name, campaigns, ddos in (("Wednesday development, Friday open domain", CAMPAIGNS, False),
                                   ("Friday Bot validation, PortScan calibration, DDoS test", DDoS_CAMPAIGNS, True)):
        for row in usable:
            row["phase"] = assign_phase(row["day"], row["start_us"], row["end_us"], ddos_holdout=ddos)
        inputs = [row for row in usable if row["phase"] != "test"] + research if ddos and research else usable
        partitions, audit = split(inputs, groups, campaigns=campaigns, previously_scored=previous)
        plans[name] = audit
        if selected is None and all(
            counts["BENIGN"] and sum(n for label, n in counts.items() if label != "BENIGN")
            for counts in (audit["support"][phase] for phase in PHASES[:-1])
        ):
            selected = name, partitions, campaigns
    result = evaluate(selected[1], selected[2]) if selected else {"status": "insufficient_independent_development_support"}
    overlap = (support[5].keys() & support[7].keys()) - {"BENIGN"}
    baseline = frozen_binary_test(args.binary_baseline, usable, groups, exposed, training_groups) \
        if args.binary_baseline else {"status": "not_requested"}
    if research_evidence is not None and args.binary_baseline:
        research_evidence["frozen_binary_test"] = frozen_binary_test(
            args.binary_baseline, research, groups, exposed, training_groups)
    write_json(args.report, {"schema": SCHEMA, "comparison": evidence, "usable_by_class": support,
                             "attack_classes_shared_between_days": sorted(overlap),
                             "plans": plans, "selected_protocol": selected[0] if selected else None,
                             "evaluation": result, "frozen_binary_baseline": baseline,
                             "research_ddos_holdout": research_evidence, "live_eligible": False})


if __name__ == "__main__":
    main()
