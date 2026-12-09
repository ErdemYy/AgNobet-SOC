"""Scenario-disjoint Botnet/Normal training and evaluation on CTU-13-Extended agnobet-pcap-flow-v1."""

from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import time

import lightgbm as lgb
import numpy as np
from scipy.optimize import minimize

from pcap_features import FEATURES, SCHEMA

SCENARIOS = [
    (1, "Neris", "scenario-01-neris.jsonl"),
    (8, "Murlo", "scenario-08-murlo.jsonl"),
    (10, "Rbot", "scenario-10-rbot.jsonl"),
    (13, "Virut", "scenario-13-virut.jsonl"),
]


def load_scenario_rows(path):
    rows = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            row = json.loads(line)
            vec = np.array([np.nan if v is None else float(v) for v in row["values"]], dtype=np.float32)
            vec_bytes = vec.tobytes()
            rows.append({
                "scenario": row["scenario"],
                "family": row["family"],
                "y": 1 if row["label"] == "Botnet" else 0,
                "sublabel": row["sublabel"],
                "tuple_hash": row["tuple_hash"],
                "vec": vec,
                "vec_bytes": vec_bytes,
            })
    return rows


def deduplicate_splits(train_rows, val_rows, test_rows):
    """Remove within-split and cross-split float32 vector duplicates and tuple overlaps."""
    seen_vecs = set()
    seen_tuples = set()
    stats = {}

    def clean(rows, name, check_tuples=False):
        kept = []
        dup_vec = 0
        dup_tuple = 0
        for r in rows:
            if check_tuples and r["tuple_hash"] in seen_tuples:
                dup_tuple += 1
                continue
            if r["vec_bytes"] in seen_vecs:
                dup_vec += 1
                continue
            seen_vecs.add(r["vec_bytes"])
            seen_tuples.add(r["tuple_hash"])
            kept.append(r)
        stats[name] = {
            "raw": len(rows),
            "kept": len(kept),
            "dropped_vec_dup": dup_vec,
            "dropped_tuple_overlap": dup_tuple,
            "normal": sum(1 for r in kept if r["y"] == 0),
            "botnet": sum(1 for r in kept if r["y"] == 1),
            "botnet_cc": sum(1 for r in kept if r["sublabel"] == "Botnet-CC"),
        }
        return kept

    tr = clean(train_rows, "train", check_tuples=False)
    va = clean(val_rows, "validation", check_tuples=True)
    te = clean(test_rows, "test", check_tuples=True)
    return tr, va, te, stats


def to_xy(rows):
    X = np.vstack([r["vec"] for r in rows]).astype(np.float32)
    y = np.array([r["y"] for r in rows], dtype=np.int32)
    return X, y


def metrics_at(y_true, scores, threshold):
    pred = (scores >= threshold).astype(np.int32)
    tn = int(((y_true == 0) & (pred == 0)).sum())
    fp = int(((y_true == 0) & (pred == 1)).sum())
    fn = int(((y_true == 1) & (pred == 0)).sum())
    tp = int(((y_true == 1) & (pred == 1)).sum())
    prec_1 = tp / (tp + fp) if (tp + fp) else 0.0
    rec_1 = tp / (tp + fn) if (tp + fn) else 0.0
    f1_1 = 2 * prec_1 * rec_1 / (prec_1 + rec_1) if (prec_1 + rec_1) else 0.0
    prec_0 = tn / (tn + fn) if (tn + fn) else 0.0
    rec_0 = tn / (tn + fp) if (tn + fp) else 0.0
    f1_0 = 2 * prec_0 * rec_0 / (prec_0 + rec_0) if (prec_0 + rec_0) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    return {
        "threshold": float(threshold),
        "confusion_matrix": [[tn, fp], [fn, tp]],
        "benign": {"precision": prec_0, "recall": rec_0, "f1": f1_0, "support": tn + fp},
        "botnet": {"precision": prec_1, "recall": rec_1, "f1": f1_1, "support": tp + fn},
        "macro_f1": (f1_0 + f1_1) / 2.0,
        "fpr": fpr,
    }


def roc_auc(y_true, scores):
    pos = y_true == 1
    neg = y_true == 0
    n_pos, n_neg = int(pos.sum()), int(neg.sum())
    if n_pos == 0 or n_neg == 0:
        return None
    order = np.argsort(scores, kind="mergesort")
    ranks = np.empty_like(order, dtype=np.float64)
    ranks[order] = np.arange(1, len(scores) + 1)
    # Handle ties
    s_sorted = scores[order]
    i = 0
    while i < len(s_sorted):
        j = i + 1
        while j < len(s_sorted) and s_sorted[j] == s_sorted[i]:
            j += 1
        if j - i > 1:
            ranks[order[i:j]] = (i + 1 + j) / 2.0
        i = j
    return float((ranks[pos].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def fit_platt(margins, y_true):
    y = y_true.astype(np.float64)
    m = margins.astype(np.float64)

    def loss(params):
        a, b = params
        z = np.clip(a * m + b, -50, 50)
        return float(np.mean(np.logaddexp(0.0, z) - y * z) + 1e-4 * (a * a + b * b))

    res = minimize(loss, x0=np.array([1.0, 0.0]), method="BFGS")
    a, b = float(res.x[0]), float(res.x[1])
    return a, b


def apply_platt(margins, a, b):
    return 1.0 / (1.0 + np.exp(-np.clip(a * margins + b, -50, 50)))


def select_threshold(y_val, scores, fpr_cap=0.01):
    candidates = np.unique(np.quantile(scores, np.linspace(0.01, 0.999, 250)))
    best_under_cap = None
    best_macro = None
    for t in candidates:
        m = metrics_at(y_val, scores, t)
        if best_macro is None or m["macro_f1"] > best_macro["macro_f1"]:
            best_macro = m
        if m["fpr"] <= fpr_cap:
            if best_under_cap is None or (m["botnet"]["f1"], m["botnet"]["recall"]) > (
                best_under_cap["botnet"]["f1"], best_under_cap["botnet"]["recall"]
            ):
                best_under_cap = m
    return best_under_cap, best_macro


def fit_logistic_baseline(X_tr, y_tr):
    # Impute NaNs using train medians + add missingness indicators, standardize on train
    medians = np.nanmedian(X_tr, axis=0)
    medians = np.where(np.isnan(medians), 0.0, medians)

    def transform(X):
        isnan = np.isnan(X).astype(np.float64)
        filled = np.where(np.isnan(X), medians, X).astype(np.float64)
        filled = np.log1p(np.maximum(filled, 0.0))
        return np.hstack([filled, isnan])

    Z_tr = transform(X_tr)
    mean = Z_tr.mean(axis=0)
    std = Z_tr.std(axis=0)
    std = np.where(std < 1e-8, 1.0, std)
    Z_tr = (Z_tr - mean) / std

    n_pos = max(1, int((y_tr == 1).sum()))
    n_neg = max(1, int((y_tr == 0).sum()))
    w_pos = len(y_tr) / (2.0 * n_pos)
    w_neg = len(y_tr) / (2.0 * n_neg)
    weights = np.where(y_tr == 1, w_pos, w_neg)
    y = y_tr.astype(np.float64)

    def obj_and_grad(params):
        w, b = params[:-1], params[-1]
        z = np.clip(Z_tr @ w + b, -40, 40)
        p = 1.0 / (1.0 + np.exp(-z))
        loss = np.mean(weights * (np.logaddexp(0.0, z) - y * z)) + 0.01 * np.sum(w * w)
        diff = weights * (p - y) / len(y)
        grad_w = Z_tr.T @ diff + 0.02 * w
        grad_b = np.sum(diff)
        return float(loss), np.append(grad_w, grad_b)

    res = minimize(obj_and_grad, np.zeros(Z_tr.shape[1] + 1), jac=True, method="L-BFGS-B", options={"maxiter": 200})
    w, b = res.x[:-1], res.x[-1]

    def predict_margin(X):
        Z = (transform(X) - mean) / std
        return Z @ w + b

    return predict_margin


def fit_lightgbm(X_tr, y_tr, mode="unweighted"):
    n_pos = max(1, int((y_tr == 1).sum()))
    n_neg = max(1, int((y_tr == 0).sum()))
    ratio = n_neg / n_pos
    spw = 1.0 if mode == "unweighted" else math.sqrt(ratio) if mode == "sqrt_balanced" else ratio
    ds = lgb.Dataset(X_tr, label=y_tr, feature_name=list(FEATURES), free_raw_data=False)
    params = {
        "objective": "binary",
        "boosting_type": "gbdt",
        "learning_rate": 0.05,
        "num_leaves": 31,
        "min_data_in_leaf": 20,
        "feature_fraction": 0.9,
        "scale_pos_weight": spw,
        "seed": 42,
        "num_threads": 2,
        "verbose": -1,
    }
    return lgb.train(params, ds, num_boost_round=150)


def run_split(name, train_rows, val_rows, test_rows, save_model_dir=None):
    tr, va, te, split_stats = deduplicate_splits(train_rows, val_rows, test_rows)
    X_tr, y_tr = to_xy(tr)
    X_va, y_va = to_xy(va)
    X_te, y_te = to_xy(te)

    # 1. Logistic Regression Baseline
    lr_pred = fit_logistic_baseline(X_tr, y_tr)
    lr_va = lr_pred(X_va)
    lr_te = lr_pred(X_te)
    lr_cap, lr_macro = select_threshold(y_va, lr_va, fpr_cap=0.01)
    lr_result = {
        "val_auc": roc_auc(y_va, lr_va),
        "test_auc": roc_auc(y_te, lr_te),
        "val_at_fpr1": lr_cap,
        "test_at_val_fpr1": metrics_at(y_te, lr_te, lr_cap["threshold"]) if lr_cap else None,
        "val_at_best_macro": lr_macro,
        "test_at_val_best_macro": metrics_at(y_te, lr_te, lr_macro["threshold"]) if lr_macro else None,
    }

    # 2. LightGBM Candidates
    lgb_trials = {}
    best_mode = None
    best_booster = None
    best_key = (-1.0, -1.0)
    for mode in ("unweighted", "sqrt_balanced", "balanced"):
        booster = fit_lightgbm(X_tr, y_tr, mode=mode)
        va_m = booster.predict(X_va, raw_score=True, num_threads=1)
        val_cap, val_macro = select_threshold(y_va, va_m, fpr_cap=0.01)
        val_auc = roc_auc(y_va, va_m)
        lgb_trials[mode] = {
            "val_auc": val_auc,
            "val_at_fpr1": val_cap,
            "val_at_best_macro": val_macro,
        }
        score_key = (val_cap["botnet"]["f1"] if val_cap else 0.0, val_auc or 0.0)
        if score_key > best_key:
            best_key = score_key
            best_mode = mode
            best_booster = booster

    va_margin = best_booster.predict(X_va, raw_score=True, num_threads=1)
    te_margin = best_booster.predict(X_te, raw_score=True, num_threads=1)
    platt_a, platt_b = fit_platt(va_margin, y_va)
    va_prob = apply_platt(va_margin, platt_a, platt_b)
    te_prob = apply_platt(te_margin, platt_a, platt_b)
    val_cap, val_macro = select_threshold(y_va, va_prob, fpr_cap=0.01)
    test_fpr1 = metrics_at(y_te, te_prob, val_cap["threshold"]) if val_cap else None
    test_macro = metrics_at(y_te, te_prob, val_macro["threshold"]) if val_macro else None

    # Breakdown Botnet-CC vs Botnet-Other on test
    cc_idx = np.array([r["sublabel"] == "Botnet-CC" for r in te])
    other_idx = np.array([r["sublabel"] == "Botnet-Other" for r in te])
    t_op = val_cap["threshold"] if val_cap else val_macro["threshold"]
    sub_recall = {
        "Botnet-CC": {
            "support": int(cc_idx.sum()),
            "detected": int((te_prob[cc_idx] >= t_op).sum()) if cc_idx.any() else 0,
        },
        "Botnet-Other": {
            "support": int(other_idx.sum()),
            "detected": int((te_prob[other_idx] >= t_op).sum()) if other_idx.any() else 0,
        },
    }

    artifact_info = None
    if save_model_dir is not None:
        model_path = save_model_dir / f"{name}.model.txt"
        model_str = best_booster.model_to_string()
        model_path.write_text(model_str, encoding="utf-8")
        model_sha = hashlib.sha256(model_path.read_bytes()).hexdigest()
        # Verify reload + exact offline replay parity
        reloaded = lgb.Booster(model_str=model_path.read_text(encoding="utf-8"))
        replay_margin = reloaded.predict(X_te[:min(256, len(X_te))], raw_score=True, num_threads=1)
        max_diff = float(np.max(np.abs(replay_margin - te_margin[:min(256, len(X_te))])))
        artifact_info = {
            "file": str(model_path),
            "sha256": model_sha,
            "platt_a": platt_a,
            "platt_b": platt_b,
            "operating_threshold_fpr1": val_cap["threshold"] if val_cap else None,
            "offline_replay_max_margin_diff": max_diff,
            "offline_replay_parity": "PASS" if max_diff < 1e-9 else "FAIL",
        }

    return {
        "split": name,
        "schema": SCHEMA,
        "features": list(FEATURES),
        "support": split_stats,
        "baseline_logistic": lr_result,
        "lightgbm_selected_mode": best_mode,
        "lightgbm_validation_trials": lgb_trials,
        "lightgbm_test_auc": roc_auc(y_te, te_prob),
        "lightgbm_test_at_val_fpr1": test_fpr1,
        "lightgbm_test_at_val_best_macro": test_macro,
        "lightgbm_test_sublabel_recall": sub_recall,
        "artifact": artifact_info,
    }


def main():
    import os
    root = Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / "professional-soc-live" / "ctu13-extended-pilot-20261207"
    aligned = root / "aligned"
    models_dir = root / "models"
    models_dir.mkdir(exist_ok=True)

    by_sc = {}
    for sc, fam, fname in SCENARIOS:
        by_sc[sc] = load_scenario_rows(aligned / fname)

    results = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "experiments": []}

    # 1. Primary split: Train=[1(Neris), 13(Virut)], Val=[8(Murlo)], Test=[10(Rbot)]
    results["experiments"].append(
        run_split("primary_train_neris_virut_val_murlo_test_rbot", by_sc[1] + by_sc[13], by_sc[8], by_sc[10], save_model_dir=models_dir)
    )

    # 2. Leave-One-Family-Out (remaining 3 held-out families)
    lofo_configs = [
        ("lofo_test_neris", by_sc[8] + by_sc[13], by_sc[10], by_sc[1]),
        ("lofo_test_murlo", by_sc[1] + by_sc[10], by_sc[13], by_sc[8]),
        ("lofo_test_virut", by_sc[1] + by_sc[8], by_sc[10], by_sc[13]),
    ]
    for name, tr, va, te in lofo_configs:
        results["experiments"].append(run_split(name, tr, va, te))

    out_path = root / "evaluation-results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    for exp in results["experiments"]:
        print(f"\n=== {exp['split']} ===")
        print("Support:", exp["support"])
        print("LR test AUC:", exp["baseline_logistic"]["test_auc"],
              "F1@FPR<=1%:", (exp["baseline_logistic"]["test_at_val_fpr1"] or {}).get("botnet", {}).get("f1"),
              "FPR:", (exp["baseline_logistic"]["test_at_val_fpr1"] or {}).get("fpr"))
        t1 = exp["lightgbm_test_at_val_fpr1"]
        tm = exp["lightgbm_test_at_val_best_macro"]
        print("LGB mode:", exp["lightgbm_selected_mode"], "test AUC:", exp["lightgbm_test_auc"])
        if t1:
            print("LGB Test @ val FPR<=1%:", t1["botnet"], "macroF1:", round(t1["macro_f1"], 4), "FPR:", round(t1["fpr"], 5), "CM:", t1["confusion_matrix"])
        if tm:
            print("LGB Test @ val bestMacro:", tm["botnet"], "macroF1:", round(tm["macro_f1"], 4), "FPR:", round(tm["fpr"], 5), "CM:", tm["confusion_matrix"])
        print("Sublabel recall:", exp["lightgbm_test_sublabel_recall"])


if __name__ == "__main__":
    main()
