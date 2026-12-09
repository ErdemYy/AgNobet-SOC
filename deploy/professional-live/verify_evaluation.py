"""Recompute both frozen evaluations using the non-redistributed local splits."""

import hashlib
import json
from pathlib import Path
import sys
import time
from datetime import UTC, datetime
from uuid import uuid4

import lightgbm
import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from agnobet_ml.prepare import PERIOD_SPLIT, _row_hash, assign_splits, load_split
from agnobet_ml.train import Calibrator, at_threshold
from model_lab import FEATURES, PINS, SCHEMA, model_text, verified


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def replay_labelled(model_id, booster, cal, test, categories, model_hash, test_hash, threshold):
    """Choose fixed test rows by label and source order before consulting scores."""
    cases = (("benign", "none", 0), ("negative_control", "none", -1),
             ("dos", "DoS", 0), ("reconnaissance", "Reconnaissance", 0))
    rows = []
    for case, label, rank in cases:
        candidates = np.flatnonzero(test["cat"] == categories.index(label))
        if len(candidates) < (2 if rank == -1 else 1):
            raise ValueError(f"Missing held-out lab fixture: {label}")
        index = int(candidates[rank])
        vector = test["X"][index:index + 1]
        identity = f"{SCHEMA}:{test_hash}:{index}:{label}".encode("ascii")
        fixture_hash = hashlib.sha256(identity + vector.astype("<f4", copy=False).tobytes()).hexdigest()
        start = time.perf_counter()
        score = float(cal.apply(booster.predict(vector, raw_score=True, num_threads=1))[0])
        elapsed = (time.perf_counter() - start) * 1000
        expected = "attack" if test["y"][index] == 1 else "benign"
        if expected != ("benign" if label == "none" else "attack") or not 0 <= score <= 1:
            raise ValueError("Invalid held-out label or score")
        actual = "attack" if score >= threshold else "benign"
        rows.append({
            "id": str(uuid4()), "time": datetime.now(UTC).isoformat(), "case": case,
            "source": "unsw_nb15_january_held_out", "schema": SCHEMA, "model": model_id,
            "modelSha256": model_hash, "testSha256": test_hash, "fixtureSha256": fixture_hash,
            "datasetLabel": "Normal" if label == "none" else label,
            "expected": expected, "observed": actual, "probability": score,
            "calibration": cal.method, "threshold": threshold, "elapsedMs": round(elapsed, 4),
            "passed": expected == actual,
        })
    return rows


def evaluate(data, model_id):
    raw, report, pins, artifact = verified(model_id, data / "models")
    root = data / "prepared" / report["source"]
    dataset = report["dataset"]
    if digest(root / "manifest.json") != dataset["manifest_sha256"]:
        raise ValueError("Dataset manifest mismatch")
    manifest = json.loads((root / "manifest.json").read_bytes())
    raw_manifest = data / "raw" / "unsw-nb15" / manifest["inputs"]["source_manifest"]
    if digest(raw_manifest) != manifest["inputs"]["source_manifest_sha256"]:
        raise ValueError("Dataset source manifest mismatch")
    if tuple(manifest["features"]) != FEATURES or manifest["files"] != dataset["files"]:
        raise ValueError("Prepared schema or file manifest mismatch")

    splits = {}
    for split, file_hash in dataset["files"].items():
        if digest(root / (split + ".npz")) != file_hash:
            raise ValueError("Prepared split checksum mismatch")
        splits[split] = load_split(root, split)
    names = ("train", "valid", "calib", "test")
    stime = np.concatenate([splits[s]["stime"] for s in names])
    split_ids = np.concatenate([np.full(len(splits[s]["stime"]), i) for i, s in enumerate(names)])
    for i, (name, indices) in enumerate(assign_splits(stime).items()):
        if name != names[i] or not np.array_equal(np.sort(indices), np.flatnonzero(split_ids == i)):
            raise ValueError("Capture split mismatch")
    test = splits["test"]
    if test["stime"].max() >= PERIOD_SPLIT or any(splits[s]["stime"].min() < PERIOD_SPLIT for s in names[:3]):
        raise ValueError("Capture period overlap")
    groups = {name: _row_hash(splits[name]["X"]) for name in names}
    test_hashes = groups["test"]
    overlaps = {name: int(np.isin(test_hashes, np.unique(groups[name])).sum()) for name in names[:3]}
    contaminated = np.isin(test_hashes, np.unique(np.concatenate([groups[s] for s in names[:3]])))
    _, first, count = np.unique(test_hashes, return_index=True, return_counts=True)
    clean = first[(count == 1) & ~contaminated[first]]
    booster = lightgbm.Booster(model_str=model_text(raw), params={"num_threads": 2})
    if tuple(booster.feature_name()) != FEATURES:
        raise ValueError("Booster feature names mismatch")
    cal = Calibrator.from_json(json.loads(raw["calibration.json"]))
    scores = np.concatenate([
        cal.apply(booster.predict(test["X"][i:i + 16384], raw_score=True, num_threads=2))
        for i in range(0, len(test["y"]), 16384)
    ])
    threshold = report["thresholds"]["operating"]

    def metrics(y, p):
        both = len(np.unique(y)) == 2
        measured = at_threshold(y, p, threshold)
        matrix = measured["confusion"]
        return measured | {
            "rows": len(y), "roc_auc": round(float(roc_auc_score(y, p)), 5) if both else None,
            "pr_auc": round(float(average_precision_score(y, p)), 5) if both else None,
            "accuracy": (matrix["tp"] + matrix["tn"]) / len(y),
            "balanced_accuracy": sum(row["recall"] for row in measured["per_class"].values()) / 2 if both else None,
            "macro_f1": sum(row["f1"] for row in measured["per_class"].values()) / 2 if both else None,
            "brier_score": float(brier_score_loss(y, p)),
        }

    full = metrics(test["y"], scores)
    by_label = {}
    for code, name in enumerate(manifest["categories"]):
        subset = test["cat"] == code
        count = int(subset.sum())
        is_attack = test["y"][subset] == 1
        predicted = scores[subset] >= threshold
        by_label[name] = {"support": count, "observedAttack": int(predicted.sum()),
                          "observedBenign": count - int(predicted.sum()),
                          "binaryCorrect": int((predicted == is_attack).sum())}
    archived = report["test"]
    if any(full[key] != archived[key] for key in ("rows", "roc_auc", "pr_auc")) or (
        full["confusion"] != archived["at"]["operating"]["confusion"]
    ):
        raise ValueError("Recomputed metrics differ from frozen report")
    return {"verified_at": datetime.now(UTC).isoformat(), "model_sha256": pins["model.txt"],
            "artifact_sha256": artifact, "dataset_manifest_sha256": dataset["manifest_sha256"],
            "test_sha256": dataset["files"]["test"], "split_protocol": manifest["split_protocol"],
            "boundaries": manifest["boundaries"], "test_rows_seen_in": overlaps,
            "test_rows_seen_in_any_fit_split": int(contaminated.sum()),
            "test_duplicate_vectors": len(test_hashes) - len(first),
            "full": full, "unique_unseen_features": metrics(test["y"][clean], scores[clean]),
            "label_binary_outcomes": by_label,
            "labelled_replays": replay_labelled(model_id, booster, cal, test, manifest["categories"],
                                               pins["model.txt"], dataset["files"]["test"], threshold)}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("verify_evaluation.py DATA_ML OUTPUT_JSON")
    result = {model: evaluate(Path(sys.argv[1]), model) for model in PINS}
    with Path(sys.argv[2]).open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, allow_nan=False)
