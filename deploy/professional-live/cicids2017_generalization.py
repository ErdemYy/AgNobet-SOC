"""Chronological, campaign-disjoint open-domain evaluation of aligned CIC flows."""

import argparse
from collections import Counter
import csv
from datetime import UTC, datetime
from io import TextIOWrapper
import json
from pathlib import Path
from zipfile import ZipFile

import lightgbm
import numpy as np
from sklearn.linear_model import LogisticRegression

from capture import MAX_SECONDS
from cicids2017 import ARCHIVE, MEMBERS, label_time, tuple_key, verified
from pcap_features import FEATURES, MICROSECONDS, SCHEMA
from train_cicids2017 import MIN_SUPPORT, PARAMETERS, ROUNDS, digest, metrics, write_json


PHASES = ("train", "validation", "calibration", "test")
CAMPAIGNS = {
    "train": {"DoS slowloris"},
    "validation": {"DoS Slowhttptest"},
    "calibration": {"DoS GoldenEye", "Heartbleed"},
    "test": {"Bot", "PortScan", "DDoS"},
}
BOUNDARIES = [label_time(f"5/7/2017 {clock}", 5)[0] for clock in ("10:13", "11:10")]
FRIDAY_BOUNDARIES = [label_time(f"7/7/2017 {clock}", 7)[0] for clock in ("1:00", "3:40")]
DDoS_CAMPAIGNS = {
    "train": set().union(*(CAMPAIGNS[phase] for phase in PHASES[:-1])),
    "validation": {"Bot"},
    "calibration": {"PortScan"},
    "test": {"DDoS"},
}
PORTSCAN_CAMPAIGNS = {phase: {"PortScan"} for phase in PHASES}
PORTSCAN_BOUNDARIES = [label_time(f"7/7/2017 {clock}", 7)[0]
                       for clock in ("2:08", "2:45", "3:05", "3:40")]
EMBARGO = MAX_SECONDS * MICROSECONDS
MAX_VALIDATION_FPR = 0.01


def assign_phase(day, start, stop, *, ddos_holdout=False):
    if ddos_holdout:
        if day == 5:
            return "train"
        boundaries = FRIDAY_BOUNDARIES
        phases = PHASES[1:]
    else:
        if day == 7:
            return "test"
        boundaries = BOUNDARIES
        phases = PHASES[:-1]
    if stop < boundaries[0] - EMBARGO:
        return phases[0]
    if start >= boundaries[0] + EMBARGO and stop < boundaries[1] - EMBARGO:
        return phases[1]
    if start >= boundaries[1] + EMBARGO:
        return phases[2]
    return None


def assign_portscan_phase(day, start, stop):
    if day != 7:
        return None
    for i, boundary in enumerate(PORTSCAN_BOUNDARIES):
        if stop < boundary - EMBARGO and (i == 0 or start >= PORTSCAN_BOUNDARIES[i - 1] + EMBARGO):
            return PHASES[i]
    return None


def load_aligned(folder, days=(5, 7)):
    rows, hashes = [], {}
    for day in days:
        path = folder / f"day-{day}.jsonl"
        evidence = json.loads(path.with_suffix(".json").read_bytes())
        if evidence["schema"] != SCHEMA:
            raise ValueError("Unexpected alignment schema")
        with path.open(encoding="utf-8") as stream:
            current = [json.loads(line) for line in stream]
        if Counter(row["label"] for row in current) != evidence["matched_before_deduplication"]:
            raise ValueError("Aligned row count does not match the audit")
        hashes[path.name] = digest(path)
        start_of_day = int(datetime(2017, 7, day, tzinfo=UTC).timestamp()) * MICROSECONDS
        for row in current:
            if (row["segment"] not in MEMBERS[day]
                    or not start_of_day <= row["start_us"] <= row["end_us"] < start_of_day + 86400 * MICROSECONDS
                    or row["end_us"] - row["start_us"] > EMBARGO):
                raise ValueError("Unexpected source member or time range")
            row["day"] = day
        rows.extend(current)
    return rows, hashes


def publisher_tuples(archive, wanted):
    keys = {}
    with ZipFile(archive) as bundle:
        for segment, ids in wanted.items():
            member = f"TrafficLabelling /{segment}.pcap_ISCX.csv"
            with bundle.open(member) as stream:
                reader = csv.reader(TextIOWrapper(stream, encoding="latin1", newline=""))
                columns = [name.strip() for name in next(reader)]
                fields = ["Protocol", "Source IP", "Source Port", "Destination IP", "Destination Port", "Label"]
                indices = [columns.index(field) for field in fields]
                for line, row in enumerate(reader, 2):
                    if line not in ids:
                        continue
                    protocol, src, sport, dst, dport, label = (row[i].strip() for i in indices)
                    if label != ids[line]:
                        raise ValueError("Publisher row label differs from aligned label")
                    keys[segment, line] = tuple_key(protocol, (src, int(sport)), (dst, int(dport)))
    if len(keys) != sum(map(len, wanted.values())):
        raise ValueError("Aligned publisher identities are incomplete")
    return keys


def split(rows, publisher_keys, *, campaigns=CAMPAIGNS, previously_scored=()):
    support_before = {phase: Counter() for phase in PHASES}
    drops = {phase: Counter() for phase in PHASES}
    groups, vectors = {}, {}
    identities = Counter((row["segment"], row["row"]) for row in rows)
    kept = {phase: [] for phase in PHASES}
    embargo = 0
    by_phase = {phase: [] for phase in PHASES}
    scored_rows = {(row["segment"], row["row"]) for row in previously_scored}
    scored_vectors = {np.asarray(row["values"], dtype="<f4").tobytes() for row in previously_scored}
    for row in rows:
        phase = row["phase"]
        if phase is None:
            embargo += 1
        else:
            by_phase[phase].append(row)
    for phase in PHASES:
        batch = sorted(by_phase[phase], key=lambda row: (row["start_us"], row["segment"], row["row"]))
        valid = []
        for row in batch:
            label = row["label"]
            support_before[phase][label] += 1
            identity = (row["segment"], row["row"])
            if identities[identity] != 1:
                drops[phase]["reused_publisher_row"] += 1
                continue
            if label != "BENIGN" and label not in campaigns[phase]:
                drops[phase]["outside_assigned_campaign_or_hulk_excluded"] += 1
                continue
            vector = np.asarray(row["values"], dtype="<f4")
            if row["schema"] != SCHEMA or vector.shape != (len(FEATURES),) or np.isinf(vector).any() or (vector < 0).any():
                raise ValueError("Invalid aligned feature vector")
            key = vector.tobytes()
            if phase == "test" and (identity in scored_rows or key in scored_vectors):
                drops[phase]["previously_scored_friday_row_or_vector"] += 1
                continue
            valid.append((label, vector, key, publisher_keys[identity]))
        vector_labels = {}
        emitted = set()
        for label, _, key, _ in valid:
            vector_labels.setdefault(key, set()).add(label)
        for label, vector, key, group in valid:
            # Assign all eligible keys to their earliest phase, including dropped rows.
            earlier_group = groups.setdefault(group, phase) != phase
            earlier_vector = vectors.setdefault(key, phase) != phase
            if earlier_group:
                drops[phase]["five_tuple_overlap"] += 1
            elif earlier_vector:
                drops[phase]["float32_vector_overlap"] += 1
            elif len(vector_labels[key]) != 1:
                drops[phase]["conflicting_feature_labels"] += 1
            elif key in emitted:
                drops[phase]["repeated_vector_within_phase"] += 1
            else:
                kept[phase].append((label, vector))
                emitted.add(key)
    partitions = {phase: (
        np.asarray([v for _, v in batch], dtype="<f4").reshape(-1, len(FEATURES)),
        np.asarray([label for label, _ in batch], dtype=str),
    ) for phase, batch in kept.items()}
    audit = {"support_before_filters": support_before, "excluded_at_phase_boundaries": embargo,
             "exclusions": drops, "support": {phase: Counter(batch[1]) for phase, batch in partitions.items()}}
    return partitions, audit


def score(truth, prediction):
    summary = metrics(truth, prediction)
    if summary:
        (tn, fp), _ = summary["confusion_matrix"]
        summary["false_positive_rate"] = fp / (tn + fp) if tn + fp else None
    return summary


def evaluate(partitions, campaigns=CAMPAIGNS, *, scoped_artifact=None):
    support = {phase: (int(sum(y == "BENIGN")), int(sum(y != "BENIGN")))
               for phase, (_, y) in partitions.items()}
    if any(min(support[phase]) == 0 for phase in PHASES[:-1]):
        return {"status": "insufficient_independent_support", "binary_support": support}
    x_train, raw_train = partitions["train"]
    x_valid, raw_valid = partitions["validation"]
    y_train, y_valid = raw_train != "BENIGN", raw_valid != "BENIGN"
    inverse_frequency = len(y_train) / (2 * np.bincount(y_train.astype(int))[y_train.astype(int)])
    trials = []
    candidates = []
    for name, power in (("unweighted", 0), ("sqrt_balanced", 0.5), ("balanced", 1)):
        data = lightgbm.Dataset(x_train, label=y_train.astype(int), weight=inverse_frequency ** power,
                                feature_name=list(FEATURES))
        model = lightgbm.train(PARAMETERS, data, num_boost_round=ROUNDS)
        p = model.predict(x_valid, num_threads=1)
        priority, threshold, validation = None, None, None
        for cut in np.linspace(0.01, 0.99, 99):
            result = score(y_valid, p >= cut)
            attack = result["classes"]["attack"]
            if result["false_positive_rate"] <= MAX_VALIDATION_FPR and attack["recall"] > 0:
                rank = (attack["recall"], attack["f1"], -result["false_positive_rate"])
                if priority is None or rank > priority:
                    priority, threshold, validation = rank, float(cut), result
        trials.append({"weight": name, "fixed_0_50_validation": score(y_valid, p >= 0.5),
                       "selected_threshold": threshold, "selected_threshold_validation": validation})
        if priority is not None:
            candidates.append((priority, threshold, model, name))
    if not candidates:
        return {"status": "no_threshold_with_positive_recall_within_validation_fpr", "validation_trials": trials}
    _, threshold, model, name = max(candidates, key=lambda item: item[0])
    x_cal, raw_cal = partitions["calibration"]
    calibrator = LogisticRegression().fit(model.predict(x_cal, raw_score=True, num_threads=1).reshape(-1, 1),
                                          raw_cal != "BENIGN")
    if calibrator.coef_[0, 0] <= 0:
        return {"status": "calibration_does_not_preserve_score_order", "validation_trials": trials}
    margin_threshold = np.log(threshold / (1 - threshold))
    calibrated_threshold = float(calibrator.predict_proba([[margin_threshold]])[0, 1])
    if min(support["test"]) == 0:
        return {"status": "independent_test_lacks_both_classes", "validation_trials": trials,
                "selected_weights": name, "calibrated_operating_threshold": calibrated_threshold}
    x_test, raw_test = partitions["test"]
    prediction = model.predict(x_test, raw_score=True, num_threads=1) >= margin_threshold
    y_test = raw_test != "BENIGN"
    scenarios = {}
    for label in sorted(campaigns["test"]):
        mask = ~y_test | (raw_test == label)
        scenarios[label] = score(y_test[mask], prediction[mask]) if (raw_test == label).any() else None
    test = score(y_test, prediction)
    output = {"status": "open_domain_research_evaluation", "validation_trials": trials,
              "selected_weights": name, "calibrated_operating_threshold": calibrated_threshold,
              "below_historical_live_support_floor": [phase for phase in PHASES if min(support[phase]) < MIN_SUPPORT],
              "test": test, "unseen_attack_vs_benign": scenarios}
    if scoped_artifact is not None:
        output["status"] = "same_capture_portscan_research_evaluation"
        output["portscan_vs_benign"] = output.pop("unseen_attack_vs_benign")["PortScan"]
        attack = test["classes"]["attack"]
        if (min(support["test"]) >= MIN_SUPPORT and test["macro_f1"] >= 0.75
                and min(attack["precision"], attack["recall"]) >= 0.70
                and test["false_positive_rate"] <= MAX_VALIDATION_FPR):
            with scoped_artifact.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(model.model_to_string())
            output["research_artifact"] = {
                "file": scoped_artifact.name, "sha256": digest(scoped_artifact),
                "feature_order": FEATURES, "uncalibrated_margin_threshold": float(margin_threshold),
                "platt_coefficient": float(calibrator.coef_[0, 0]), "platt_intercept": float(calibrator.intercept_[0]),
            }
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("aligned", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--previously-scored-friday", required=True, type=Path)
    parser.add_argument("--portscan", action="store_true", help="Run the separate same-capture PortScan benchmark")
    args = parser.parse_args()
    if args.report.exists():
        raise FileExistsError(args.report)
    rows, hashes = load_aligned(args.aligned, days=(7,) if args.portscan else (5, 7))
    wanted = {}
    for row in rows:
        wanted.setdefault(row["segment"], {})[row["row"]] = row["label"]
    archive = verified(args.dataset, *ARCHIVE)
    with args.previously_scored_friday.open(encoding="utf-8") as stream:
        previous = [json.loads(line) for line in stream]
    if not previous or any(row["segment"] not in MEMBERS[7] or row["schema"] != SCHEMA for row in previous):
        raise ValueError("Prior Friday evaluation inventory is invalid")
    keys = publisher_tuples(archive, wanted)
    if args.portscan:
        for row in rows:
            row["phase"] = assign_portscan_phase(row["day"], row["start_us"], row["end_us"])
        partitions, audit = split(rows, keys, campaigns=PORTSCAN_CAMPAIGNS, previously_scored=previous)
        result = evaluate(partitions, PORTSCAN_CAMPAIGNS, scoped_artifact=args.report.with_suffix(".model.txt"))
        write_json(args.report, {"schema": SCHEMA, "aligned_sha256": hashes, "protocol": "Friday PortScan runs",
                                 "prior_friday_scored_inventory_sha256": digest(args.previously_scored_friday),
                                 "embargo_seconds": MAX_SECONDS, "validation_fpr_limit": MAX_VALIDATION_FPR,
                                 "boundaries_utc_us": PORTSCAN_BOUNDARIES, "split": audit,
                                 "evaluation": result, "live_eligible": False})
        return
    plans = {}
    selected = None
    for protocol, campaigns, ddos_holdout in (
            ("Wednesday development, Friday open domain", CAMPAIGNS, False),
            ("Wednesday train, Friday Bot validation and PortScan calibration, DDoS holdout", DDoS_CAMPAIGNS, True)):
        for row in rows:
            row["phase"] = assign_phase(row["day"], row["start_us"], row["end_us"], ddos_holdout=ddos_holdout)
        partitions, audit = split(rows, keys, campaigns=campaigns, previously_scored=previous)
        plans[protocol] = {"planned_attack_campaigns": {phase: sorted(names) for phase, names in campaigns.items()},
                           "split": audit}
        if selected is None and all(
            audit["support"][phase]["BENIGN"] and sum(
                n for label, n in audit["support"][phase].items() if label != "BENIGN")
            for phase in PHASES[:-1]
        ):
            selected = (protocol, partitions, campaigns)
    result = evaluate(selected[1], selected[2]) if selected else {"status": "insufficient_independent_development_support"}
    write_json(args.report, {"schema": SCHEMA, "aligned_sha256": hashes,
                             "protocol": selected[0] if selected else None, "plans": plans,
                             "prior_friday_scored_inventory_sha256": digest(args.previously_scored_friday),
                             "embargo_seconds": MAX_SECONDS,
                             "historical_live_minimum_binary_support_per_phase": MIN_SUPPORT,
                             "validation_fpr_limit": MAX_VALIDATION_FPR, "evaluation": result, "live_eligible": False})


if __name__ == "__main__":
    main()
