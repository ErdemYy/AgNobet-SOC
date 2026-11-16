"""Training, calibration, threshold selection and held-out evaluation.

Protocol (docs/ml/evaluation-protocol.md):

1. LightGBM is fitted on *train*, early-stopped on *valid*.
2. Calibrators (Platt/sigmoid on the raw margin, isotonic) are fitted on
   *calib*; the method is chosen by 2-fold Brier score inside *calib*.
3. Thresholds are chosen on calibrated *calib* scores: the high-precision
   point (precision ≥ target) when reachable, else max-F1.
4. *test* (a different capture day) is scored once with the frozen model,
   calibrator and threshold. Bootstrap intervals and seed variation describe
   uncertainty; baselines (majority, unanswered-flow rule, best single-feature
   stump fitted on train) show what the model adds.

Artifacts contain no pickle: LightGBM's text model, calibrator parameters
and metrics as JSON, all SHA-256-hashed in a manifest.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    precision_recall_curve,
    roc_auc_score,
)

from agnobet_api.config import REPO_ROOT
from agnobet_ml import features
from agnobet_ml.datasets import DATA_DIR, sha256_file
from agnobet_ml.prepare import load_split

CONFIG_PATH = REPO_ROOT / "apps" / "ml" / "config" / "flow-classifier.toml"
MODELS_DIR = DATA_DIR / "models"


def load_cfg(path: Path = CONFIG_PATH) -> tuple[dict[str, Any], str]:
    raw = path.read_bytes()
    return tomllib.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


def predict(booster: lgb.Booster, x: np.ndarray, **kwargs: Any) -> np.ndarray:
    """``Booster.predict`` as a float64 array (LightGBM's declared return type is
    a union that includes sparse/list outputs, which dense input never yields)."""
    return np.asarray(booster.predict(x, **kwargs), dtype="float64")


# --------------------------------------------------------------------------- calibration


@dataclass(frozen=True, slots=True)
class Calibrator:
    method: str
    params: dict[str, Any]

    def apply(self, margin: np.ndarray) -> np.ndarray:
        if self.method == "sigmoid":
            z = self.params["a"] * margin + self.params["b"]
            return np.asarray(1.0 / (1.0 + np.exp(-z)), dtype="float64")
        x = np.asarray(self.params["x"], dtype="float64")
        y = np.asarray(self.params["y"], dtype="float64")
        return np.asarray(np.interp(margin, x, y, left=y[0], right=y[-1]), dtype="float64")

    def to_json(self) -> dict[str, Any]:
        return {"method": self.method, "params": self.params}

    @staticmethod
    def from_json(d: dict[str, Any]) -> Calibrator:
        if d.get("method") not in ("sigmoid", "isotonic"):
            raise ValueError("unknown calibration method")
        return Calibrator(str(d["method"]), dict(d["params"]))


def fit_calibrator(method: str, margin: np.ndarray, y: np.ndarray) -> Calibrator:
    if method == "sigmoid":
        lr = LogisticRegression(C=1e6, max_iter=1000).fit(margin.reshape(-1, 1), y)
        return Calibrator("sigmoid", {"a": float(lr.coef_[0][0]), "b": float(lr.intercept_[0])})
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(margin, y)
    return Calibrator(
        "isotonic", {"x": iso.X_thresholds_.tolist(), "y": iso.y_thresholds_.tolist()}
    )


def choose_calibrator(
    methods: list[str], margin: np.ndarray, y: np.ndarray, seed: int
) -> tuple[Calibrator, dict[str, float]]:
    rng = np.random.default_rng(seed)
    fold = rng.integers(0, 2, len(y))
    scores: dict[str, float] = {}
    for m in methods:
        briers = []
        for k in (0, 1):
            tr, te = fold != k, fold == k
            c = fit_calibrator(m, margin[tr], y[tr])
            briers.append(brier_score_loss(y[te], c.apply(margin[te])))
        scores[m] = round(float(np.mean(briers)), 6)
    best = min(scores, key=lambda k: scores[k])
    return fit_calibrator(best, margin, y), scores


# --------------------------------------------------------------------------- metrics


def reliability(y: np.ndarray, p: np.ndarray, bins: int) -> tuple[float, list[dict[str, float]]]:
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    out, ece = [], 0.0
    for b in range(bins):
        m = idx == b
        if not m.any():
            continue
        conf, acc = float(p[m].mean()), float(y[m].mean())
        ece += m.mean() * abs(conf - acc)
        out.append(
            {
                "bin_low": float(edges[b]),
                "bin_high": float(edges[b + 1]),
                "count": int(m.sum()),
                "mean_predicted": round(conf, 5),
                "observed_rate": round(acc, 5),
            }
        )
    return round(float(ece), 6), out


def at_threshold(y: np.ndarray, p: np.ndarray, t: float) -> dict[str, Any]:
    pred = p >= t
    tp = int((pred & (y == 1)).sum())
    fp = int((pred & (y == 0)).sum())
    fn = int((~pred & (y == 1)).sum())
    tn = int((~pred & (y == 0)).sum())
    pos, neg = tp + fn, tn + fp

    def f1(pr: float, rc: float) -> float:
        return 2 * pr * rc / (pr + rc) if pr + rc else 0.0

    p1, r1 = (tp / (tp + fp) if tp + fp else 0.0), (tp / pos if pos else 0.0)
    p0, r0 = (tn / (tn + fn) if tn + fn else 0.0), (tn / neg if neg else 0.0)
    f1a, f1b = f1(p1, r1), f1(p0, r0)
    n = pos + neg
    return {
        "threshold": round(float(t), 6),
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "per_class": {
            "attack": {
                "precision": round(p1, 5),
                "recall": round(r1, 5),
                "f1": round(f1a, 5),
                "support": pos,
            },
            "benign": {
                "precision": round(p0, 5),
                "recall": round(r0, 5),
                "f1": round(f1b, 5),
                "support": neg,
            },
        },
        "macro_f1": round((f1a + f1b) / 2, 5),
        "weighted_f1": round((f1a * pos + f1b * neg) / n, 5) if n else 0.0,
        "fpr": round(fp / neg, 6) if neg else 0.0,
        "fnr": round(fn / pos, 6) if pos else 0.0,
    }


def alert_budget(op: dict[str, Any], cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Expected alerts/day and precision under ASSUMED traffic and prevalence."""
    tpr = op["per_class"]["attack"]["recall"]
    fpr = op["fpr"]
    n = cfg["alert_budget"]["flows_per_day"]
    out = []
    for prev in cfg["alert_budget"]["attack_prevalences"]:
        tp, fp = tpr * prev * n, fpr * (1 - prev) * n
        out.append(
            {
                "assumed_flows_per_day": n,
                "assumed_attack_prevalence": prev,
                "expected_alerts_per_day": round(tp + fp),
                "expected_false_alerts_per_day": round(fp),
                "precision_at_assumed_prevalence": round(tp / (tp + fp), 4) if tp + fp else 0.0,
            }
        )
    return out


def evaluate(
    y: np.ndarray, p: np.ndarray, thresholds: dict[str, float], cfg: dict[str, Any]
) -> dict[str, Any]:
    ece, curve = reliability(y, p, cfg["calibration"]["reliability_bins"])
    both = len(np.unique(y)) == 2
    res: dict[str, Any] = {
        "rows": len(y),
        "attack_share": round(float(y.mean()), 5),
        "pr_auc": round(float(average_precision_score(y, p)), 5) if both else None,
        "roc_auc": round(float(roc_auc_score(y, p)), 5) if both else None,
        "brier": round(float(brier_score_loss(y, p)), 6),
        "ece": ece,
        "reliability": curve,
        "at": {name: at_threshold(y, p, t) for name, t in thresholds.items()},
    }
    res["alert_budget"] = (
        alert_budget(res["at"]["operating"], cfg) if "operating" in res["at"] else []
    )
    return res


def bootstrap(
    y: np.ndarray, p: np.ndarray, t: float, n: int, seed: int, cap: int = 400_000
) -> dict[str, list[float]]:
    rng = np.random.default_rng(seed)
    stats: dict[str, list[float]] = {"pr_auc": [], "f1": [], "precision": [], "recall": []}
    size = min(len(y), cap)
    for _ in range(n):
        i = rng.integers(0, len(y), size)
        yy, pp = y[i], p[i]
        if len(np.unique(yy)) < 2:
            continue
        stats["pr_auc"].append(float(average_precision_score(yy, pp)))
        a = at_threshold(yy, pp, t)["per_class"]["attack"]
        stats["f1"].append(a["f1"])
        stats["precision"].append(a["precision"])
        stats["recall"].append(a["recall"])
    return {
        k: [round(float(np.percentile(v, 2.5)), 5), round(float(np.percentile(v, 97.5)), 5)]
        for k, v in stats.items()
        if v
    }


def select_thresholds(y: np.ndarray, p: np.ndarray, target: float) -> dict[str, Any]:
    prec, rec, thr = precision_recall_curve(y, p)
    f1 = np.where(prec + rec > 0, 2 * prec * rec / np.maximum(prec + rec, 1e-12), 0)[:-1]
    best = int(np.argmax(f1))
    out: dict[str, Any] = {"max_f1": float(thr[best])}
    ok = np.flatnonzero((prec[:-1] >= target) & (rec[:-1] > 0))
    if len(ok):
        out["high_precision"] = float(thr[ok[0]])
    out["operating"] = out.get("high_precision", out["max_f1"])
    out["operating_rule"] = "high_precision" if "high_precision" in out else "max_f1"
    return out


# --------------------------------------------------------------------------- baselines


def baselines(tr: dict[str, np.ndarray], te: dict[str, np.ndarray]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    y = te["y"].astype(int)
    out["majority_class"] = at_threshold(y, np.zeros(len(y)), 0.5)
    resp = features.FEATURES.index("resp_pkts")
    out["rule_unanswered_flow"] = at_threshold(y, (te["X"][:, resp] == 0).astype(float), 0.5)
    best: tuple[float, int, float, int] = (-1.0, 0, 0.0, 1)
    ytr = tr["y"].astype(int)
    for j in range(len(features.NUMERIC)):
        col = tr["X"][:, j]
        fin = np.isfinite(col)
        for q in np.nanquantile(col[fin], np.linspace(0.05, 0.95, 19)) if fin.any() else []:
            for sign in (1, -1):
                pred = (sign * np.nan_to_num(col, nan=-np.inf * sign) >= sign * q).astype(float)
                f = at_threshold(ytr, pred, 0.5)["per_class"]["attack"]["f1"]
                if f > best[0]:
                    best = (f, j, float(q), sign)
    _, j, q, sign = best
    col = te["X"][:, j]
    pred = (sign * np.nan_to_num(col, nan=-np.inf * sign) >= sign * q).astype(float)
    stump = at_threshold(y, pred, 0.5)
    stump["rule"] = f"{features.NUMERIC[j]} {'>=' if sign > 0 else '<='} {q:.6g} (fitted on train)"
    out["single_feature_stump"] = stump
    return out


# --------------------------------------------------------------------------- drift reference


def reference(x: np.ndarray, scores: np.ndarray) -> dict[str, Any]:
    ref: dict[str, Any] = {"numeric": {}, "categorical": {}, "score": {}}
    for j, name in enumerate(features.NUMERIC):
        col = x[:, j]
        fin = col[np.isfinite(col)]
        edges = np.unique(np.quantile(fin, np.linspace(0, 1, 11))) if len(fin) else np.array([0.0])
        counts = (
            np.histogram(fin, bins=np.concatenate(([-np.inf], edges[1:-1], [np.inf])))[0]
            if len(edges) > 1
            else np.array([len(fin)])
        )
        ref["numeric"][name] = {
            "edges": edges[1:-1].tolist(),
            "share": (counts / max(1, counts.sum())).round(6).tolist(),
            "missing_share": round(float(1 - len(fin) / max(1, len(col))), 6),
            "min": float(fin.min()) if len(fin) else None,
            "max": float(fin.max()) if len(fin) else None,
        }
    for k, name in enumerate(features.CATEGORICAL):
        col = x[:, len(features.NUMERIC) + k]
        vocab = {
            "transport": features.TRANSPORTS,
            "service": features.SERVICES,
            "dst_port_class": features.PORT_CLASSES,
        }[name]
        ref["categorical"][name] = {
            v: round(float((col == i).mean()), 6) for i, v in enumerate(vocab)
        }
    edges = np.linspace(0, 1, 11)
    ref["score"] = {
        "edges": edges[1:-1].tolist(),
        "share": (np.histogram(scores, bins=edges)[0] / max(1, len(scores))).round(6).tolist(),
    }
    return ref


# --------------------------------------------------------------------------- training


def _weight(y: np.ndarray, cap: float) -> float:
    pos = max(1, int(y.sum()))
    return float(min(cap, (len(y) - pos) / pos))


def fit(
    tr: dict[str, np.ndarray], va: dict[str, np.ndarray], cfg: dict[str, Any], seed: int
) -> tuple[lgb.Booster, dict[str, Any]]:
    c = cfg["lightgbm"]
    params = {
        "objective": c["objective"],
        "learning_rate": c["learning_rate"],
        "num_leaves": c["num_leaves"],
        "min_data_in_leaf": c["min_data_in_leaf"],
        "feature_fraction": c["feature_fraction"],
        "bagging_fraction": c["bagging_fraction"],
        "bagging_freq": c["bagging_freq"],
        "lambda_l2": c["lambda_l2"],
        "max_bin": c["max_bin"],
        "num_threads": c["num_threads"],
        "seed": seed,
        "deterministic": True,
        "force_row_wise": True,
        "verbosity": -1,
        "scale_pos_weight": _weight(tr["y"], c["max_positive_weight"]),
        "metric": "average_precision",
    }
    cat_idx = [features.FEATURES.index(n) for n in features.CATEGORICAL]
    dtr = lgb.Dataset(
        tr["X"],
        tr["y"],
        feature_name=list(features.FEATURES),
        categorical_feature=cat_idx,
        free_raw_data=True,
    )
    dva = lgb.Dataset(va["X"], va["y"], reference=dtr)
    t0 = time.perf_counter()
    booster = lgb.train(
        params,
        dtr,
        num_boost_round=c["num_boost_round"],
        valid_sets=[dva],
        callbacks=[lgb.early_stopping(c["early_stopping_rounds"], verbose=False)],
    )
    return booster, {
        "params": params,
        "best_iteration": booster.best_iteration,
        "train_seconds": round(time.perf_counter() - t0, 2),
    }


def explain_global(booster: lgb.Booster, x: np.ndarray) -> dict[str, Any]:
    t0 = time.perf_counter()
    contrib = predict(booster, x, pred_contrib=True)  # TreeSHAP, last column = expected value
    secs = time.perf_counter() - t0
    mean_abs = np.abs(contrib[:, :-1]).mean(axis=0)
    gain = booster.feature_importance(importance_type="gain")
    order = np.argsort(-mean_abs)
    return {
        "method": "lightgbm TreeSHAP (pred_contrib) on held-out test sample",
        "rows": len(x),
        "seconds": round(secs, 3),
        "per_row_ms": round(secs / max(1, len(x)) * 1000, 4),
        "mean_abs_shap": {features.FEATURES[i]: round(float(mean_abs[i]), 6) for i in order},
        "gain": {features.FEATURES[i]: round(float(gain[i]), 2) for i in np.argsort(-gain)},
    }


def latency(booster: lgb.Booster, x: np.ndarray) -> dict[str, float]:
    one = x[:1]
    t = []
    for _ in range(200):
        t0 = time.perf_counter()
        predict(booster, one, raw_score=True)
        t.append((time.perf_counter() - t0) * 1000)
    batch = x[: min(10_000, len(x))]
    t0 = time.perf_counter()
    predict(booster, batch, raw_score=True)
    bsec = time.perf_counter() - t0
    return {
        "single_row_ms_p50": round(float(np.median(t)), 4),
        "single_row_ms_p95": round(float(np.percentile(t, 95)), 4),
        "batch_rows": len(batch),
        "batch_rows_per_s": round(len(batch) / bsec),
    }


def _peak_rss_mib() -> float | None:
    """Peak working set of this process (Windows K32GetProcessMemoryInfo, else
    ru_maxrss). ``None`` when unavailable — never a guess."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        try:
            pmc = PMC()
            pmc.cb = ctypes.sizeof(PMC)
            k32 = ctypes.WinDLL("kernel32")
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            k32.K32GetProcessMemoryInfo.argtypes = [
                wintypes.HANDLE,
                ctypes.POINTER(PMC),
                wintypes.DWORD,
            ]
            if k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb):
                return round(float(pmc.PeakWorkingSetSize) / 2**20, 1)
        except (OSError, AttributeError):
            pass
        return None
    try:
        import resource

        return round(float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) / 1024, 1)
    except (ImportError, OSError):
        return None


def run(
    source: str, *, prepared: Path | None = None, cfg_path: Path = CONFIG_PATH
) -> dict[str, Any]:
    cfg, cfg_sha = load_cfg(cfg_path)
    prepared = prepared or DATA_DIR / "prepared" / source
    pman = json.loads((prepared / "manifest.json").read_text(encoding="utf-8"))
    tr, va, ca, te = (load_split(prepared, s) for s in ("train", "valid", "calib", "test"))
    seed = int(cfg["seed"])
    booster, info = fit(tr, va, cfg, seed)
    m_ca = predict(booster, ca["X"], raw_score=True)
    cal, cal_scores = choose_calibrator(
        cfg["calibration"]["methods"], m_ca, ca["y"].astype(int), seed
    )
    p_ca = cal.apply(m_ca)
    th = select_thresholds(ca["y"].astype(int), p_ca, cfg["thresholds"]["target_precision"])
    thresholds = {k: v for k, v in th.items() if k in ("max_f1", "high_precision", "operating")}
    m_te = predict(booster, te["X"], raw_score=True)
    p_te = cal.apply(m_te)
    y_te = te["y"].astype(int)
    raw_p = 1 / (1 + np.exp(-m_te))
    test = evaluate(y_te, p_te, thresholds, cfg)
    test["uncalibrated"] = {
        "brier": round(float(brier_score_loss(y_te, raw_p)), 6),
        "ece": reliability(y_te, raw_p, cfg["calibration"]["reliability_bins"])[0],
    }
    test["bootstrap_95"] = bootstrap(
        y_te, p_te, thresholds["operating"], cfg["evaluation"]["bootstrap_samples"], seed
    )
    cats = pman["categories"]
    op = thresholds["operating"]
    test["recall_by_category"] = {
        cats[c]: {
            "support": int((te["cat"] == c).sum()),
            "recall" if cats[c] != "none" else "benign_specificity": round(
                float(((p_te >= op) == (cats[c] != "none"))[te["cat"] == c].mean()), 5
            ),
        }
        for c in np.unique(te["cat"])
    }
    novel = te["novel"].astype(bool)
    test["novel_feature_vectors_only"] = (
        evaluate(y_te[novel], p_te[novel], thresholds, cfg) if novel.any() else None
    )
    calib_eval = evaluate(ca["y"].astype(int), p_ca, thresholds, cfg)
    valid_eval = evaluate(
        va["y"].astype(int), cal.apply(predict(booster, va["X"], raw_score=True)), thresholds, cfg
    )
    seeds = []
    for s in cfg["evaluation"]["repeat_seeds"]:
        b2, _ = fit(tr, va, cfg, s)
        seeds.append(
            round(float(average_precision_score(y_te, predict(b2, te["X"], raw_score=True))), 5)
        )
    rng = np.random.default_rng(seed)
    sample = te["X"][
        rng.choice(len(te["X"]), min(cfg["evaluation"]["shap_sample"], len(te["X"])), replace=False)
    ]
    report = {
        "schema": features.SCHEMA,
        "source": source,
        "config_version": cfg["config_version"],
        "config_sha256": cfg_sha,
        "trained_at": datetime.now(UTC).isoformat(),
        "training": info | {"peak_working_set_mib": _peak_rss_mib(), "cpu_count": os.cpu_count()},
        "calibration": {"chosen": cal.method, "two_fold_brier_on_calib": cal_scores},
        "thresholds": th,
        "baselines_on_test": baselines(tr, te),
        "valid": valid_eval,
        "calib": calib_eval,
        "test": test,
        "seed_variation_test_pr_auc": {
            "seeds": cfg["evaluation"]["repeat_seeds"],
            "pr_auc": seeds,
            "spread": round(max(seeds) - min(seeds), 5) if seeds else None,
        },
        "explanations": explain_global(booster, sample),
        "latency": latency(booster, te["X"]),
        "dataset": {
            "manifest_sha256": sha256_file(prepared / "manifest.json"),
            "files": pman["files"],
            "splits": {
                k: {kk: v[kk] for kk in ("rows", "attack", "benign")}
                for k, v in pman["splits"].items()
            },
        },
        "reference": reference(tr["X"], p_ca),
    }
    return {"booster": booster, "calibrator": cal, "report": report}


def save(model_id: str, result: dict[str, Any], root: Path = MODELS_DIR) -> dict[str, Any]:
    d = root / model_id
    d.mkdir(parents=True, exist_ok=True)
    (d / "model.txt").write_text(result["booster"].model_to_string(), encoding="utf-8")
    (d / "calibration.json").write_text(
        json.dumps(result["calibrator"].to_json()), encoding="utf-8"
    )
    (d / "report.json").write_text(
        json.dumps(result["report"], indent=2, default=str), encoding="utf-8"
    )
    files = {n: sha256_file(d / n) for n in ("model.txt", "calibration.json", "report.json")}
    manifest = {"model_id": model_id, "schema": features.SCHEMA, "files": files}
    (d / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    artifact = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    return {"dir": str(d), "files": files, "artifact_sha256": artifact}
