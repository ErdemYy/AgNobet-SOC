"""Fit and score the fixed CICIDS2017 cross-capture binary experiment."""

import argparse
from collections import Counter, defaultdict
from datetime import UTC, datetime
from hashlib import file_digest
import json
from pathlib import Path

import lightgbm
import numpy as np
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from pcap_features import FEATURES, SCHEMA


MODEL = "cicids2017-binary"
THRESHOLD = 0.5
PARAMETERS = {
    "objective": "binary", "learning_rate": 0.05, "num_leaves": 15,
    "min_data_in_leaf": 30, "deterministic": True, "force_col_wise": True,
    "num_threads": 2, "seed": 2017, "verbosity": -1,
}
ROUNDS = 120
MIN_SUPPORT = 50
MIN_MACRO_F1 = 0.75
MIN_ATTACK_PRECISION_RECALL = 0.70


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def write_json(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, indent=2, allow_nan=False)


def load_day(folder, day):
    path = folder / f"day-{day}.jsonl"
    report = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    if report["schema"] != SCHEMA:
        raise ValueError("Dataset feature schema mismatch")
    with path.open(encoding="utf-8") as source:
        rows = [json.loads(line) for line in source]
    if Counter(row["label"] for row in rows) != report["matched_before_deduplication"]:
        raise ValueError("Dataset alignment evidence mismatch")
    identities = Counter((row["segment"], row["row"]) for row in rows)
    kept = []
    for row in rows:
        if identities[row["segment"], row["row"]] != 1:
            continue
        if row["schema"] != SCHEMA or len(row["values"]) != len(FEATURES):
            raise ValueError("Unexpected model input schema")
        if datetime.fromtimestamp(row["start_us"] / 1e6, UTC).day != day:
            raise ValueError("Unexpected capture day")
        # The original Hulk implementation mostly represents short successful HTTP
        # exchanges, per the corrected CICIDS2017 analysis. Preserve counts only.
        if row["label"] != "DoS Hulk":
            kept.append(row)
    dropped = {
        "reused_publisher_row": sum(n for n in identities.values() if n > 1),
        "dos_hulk_simulation_defect": len(rows) - sum(n for n in identities.values() if n > 1) - len(kept),
        "after_exclusions": dict(Counter(row["label"] for row in kept)),
        "aligned_jsonl_sha256": digest(path),
    }
    features = np.asarray([row["values"] for row in kept], dtype="<f4").reshape(-1, len(FEATURES))
    if np.isinf(features).any() or np.any(features < 0):
        raise ValueError("Invalid model vector")
    labels = np.asarray([row["label"] for row in kept], dtype=str)
    return features, labels, dropped, report


def metrics(truth, prediction):
    if not len(truth):
        return None
    classes = [0, 1]
    precision, recall, f1, support = precision_recall_fscore_support(
        truth, prediction, labels=classes, zero_division=0)
    results = {name: {"precision": float(precision[i]), "recall": float(recall[i]),
                      "f1": float(f1[i]), "support": int(support[i])}
               for i, name in enumerate(("benign", "attack"))}
    return {"classes": results, "macro_f1": float(f1.mean()) if support.min() > 0 else None,
            "matrix_labels": ["benign", "attack"],
            "confusion_matrix": confusion_matrix(truth, prediction, labels=classes).tolist()}


def fold(training, heldout):
    train_x, train_classes = training[:2]
    test_x, test_classes = heldout[:2]
    train_y, test_y = (labels != "BENIGN" for labels in (train_classes, test_classes))
    polarities = defaultdict(set)
    representatives = {}
    for i, (vector, target) in enumerate(zip(train_x, train_y, strict=True)):
        key = vector.tobytes()
        representatives.setdefault(key, i)
        polarities[key].add(bool(target))
    train = [i for key, i in representatives.items() if len(polarities[key]) == 1]
    unique_test = {}
    test_truth = defaultdict(set)
    overlap = 0
    for i, (vector, target) in enumerate(zip(test_x, test_y, strict=True)):
        key = vector.tobytes()
        if key in polarities:
            overlap += 1
            continue
        unique_test.setdefault((key, test_classes[i]), i)
        test_truth[key].add(str(test_classes[i]))
    # Retain repeated test observations for the clean population metric, with
    # a separate result for one representative of each unambiguous vector.
    novel = np.asarray([vector.tobytes() not in polarities for vector in test_x], dtype=bool)
    clean = np.asarray([i for (key, _), i in unique_test.items() if len(test_truth[key]) == 1], dtype=int)
    audit = {"train_unique": len(train), "train_conflicting_vectors": sum(len(v) > 1 for v in polarities.values()),
             "train_classes": dict(Counter(train_classes[train])), "test_exact_train_overlap": overlap,
             "test_novel_classes": dict(Counter(test_classes[novel])),
             "test_conflicting_publisher_classes": sum(len(v) > 1 for v in test_truth.values()),
             "test_unique_classes": dict(Counter(test_classes[clean]))}
    if len(set(train_y[train])) != 2:
        return {"audit": audit, "status": "insufficient_training_classes"}, None
    counts = np.bincount(train_y[train].astype(int), minlength=2)
    weights = len(train) / (2 * counts[train_y[train].astype(int)])
    dataset = lightgbm.Dataset(train_x[train], label=train_y[train].astype(int),
                               weight=weights, feature_name=list(FEATURES))
    model = lightgbm.train(PARAMETERS, dataset, num_boost_round=ROUNDS)
    predictions = model.predict(test_x, num_threads=1) >= THRESHOLD if len(test_x) else np.zeros(0, dtype=bool)
    unique = metrics(test_y[clean], predictions[clean])
    scenario_scores = {}
    for raw in heldout[3]["publisher_classes"]:
        if raw == "BENIGN":
            continue
        selected = (test_classes[clean] == raw) | ~test_y[clean]
        scenario_scores[raw] = metrics(test_y[clean][selected], predictions[clean][selected]) \
            if np.any(test_classes[clean] == raw) else None
    status = "insufficient_independent_support"
    if unique and all(r["support"] >= MIN_SUPPORT for r in unique["classes"].values()):
        status = "passed" if (
            unique["macro_f1"] >= MIN_MACRO_F1
            and min(unique["classes"]["attack"][k] for k in ("precision", "recall")) >= MIN_ATTACK_PRECISION_RECALL
            and all(result is not None and result["classes"]["attack"]["support"] >= MIN_SUPPORT
                    and result["classes"]["attack"]["recall"] >= MIN_ATTACK_PRECISION_RECALL
                    for name, result in scenario_scores.items() if name in ("DDoS", "PortScan"))
        ) else "failed_quality_gate"
    return {"audit": audit, "status": status, "all_aligned": metrics(test_y, predictions),
            "test_without_train_overlap": metrics(test_y[novel], predictions[novel]),
            "test_unique_unambiguous": unique,
            "per_attack_vs_same_benign": scenario_scores}, model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("aligned", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    wednesday, friday = (load_day(args.aligned, day) for day in (5, 7))
    primary, model = fold(wednesday, friday)
    reverse, _ = fold(friday, wednesday)
    capture_support = {
        name: [day for day, source in (("Wednesday", wednesday), ("Friday", friday))
               if source[2]["after_exclusions"].get(name, 0)]
        for name in sorted(wednesday[3]["publisher_classes"].keys() | friday[3]["publisher_classes"].keys())
    }
    report = {
        "source": "CICIDS2017", "schema": SCHEMA, "features": FEATURES,
        "trained_at": datetime.now(UTC).isoformat(), "lightgbm": lightgbm.__version__,
        "parameters": PARAMETERS, "rounds": ROUNDS, "untuned_threshold": THRESHOLD,
        "acceptance": {"minimum_unique_support": MIN_SUPPORT, "macro_f1": MIN_MACRO_F1,
                       "minimum_attack_precision_and_recall": MIN_ATTACK_PRECISION_RECALL,
                       "required_friday_attack_recall": ["DDoS", "PortScan"]},
        "alignment": {"Wednesday": wednesday[3], "Friday": friday[3]},
        "exclusions": {"Wednesday": wednesday[2], "Friday": friday[2]},
        "Wednesday_to_Friday": primary, "Friday_to_Wednesday_supplementary": reverse,
        "multiclass": {"status": "insufficient_disjoint_capture_support", "support_by_class": capture_support},
    }
    if model is not None:
        artifact = args.output / f"{MODEL}.txt"
        model.save_model(artifact)
        report["model_sha256"] = digest(artifact)
    write_json(args.output / "evaluation.json", report)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
