"""Deterministic synthetic flow data and a small, real trained artifact.

The data imitates the *shape* of Zeek conn counters (benign request/response
flows vs. unanswered probes and bulk pushes) so the real training, calibration,
evaluation, registry and inference code paths run end to end in seconds. It
says nothing about real detection performance.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from agnobet_ml import features, train
from agnobet_ml.datasets import sha256_file

FEB = 1_424_217_600.0  # 2015-02-18T00:00Z
JAN = 1_421_884_800.0  # 2015-01-22T00:00Z


def flows(n: int, seed: int, attack_share: float = 0.2) -> tuple[pd.DataFrame, np.ndarray]:
    rng = np.random.default_rng(seed)
    y = (rng.random(n) < attack_share).astype("int8")
    op = np.where(y == 1, rng.integers(1, 4, n), rng.integers(2, 40, n))
    rp = np.where(y == 1, rng.integers(0, 2, n), rng.integers(2, 60, n))
    ob = op * np.where(y == 1, rng.integers(40, 60, n), rng.integers(52, 600, n))
    rb = rp * np.where(y == 1, rng.integers(40, 60, n), rng.integers(52, 1500, n))
    dur = np.where(y == 1, rng.exponential(0.01, n), rng.exponential(2.0, n))
    flip = rng.random(n) < 0.05  # label noise: the task must not be trivially separable
    y = np.where(flip, 1 - y, y).astype("int8")
    raw = pd.DataFrame(
        {
            "duration": dur,
            "orig_pkts": op,
            "resp_pkts": rp,
            "orig_ip_bytes": ob,
            "resp_ip_bytes": rb,
            "transport": rng.choice(["tcp", "udp"], n, p=[0.8, 0.2]),
            "service": rng.choice(["http", "dns", "-", "ssl"], n),
            "dst_port": rng.choice([80, 53, 443, 8080, 51515], n),
        }
    )
    return raw, y


def prepared_dir(root: Path, seed: int = 7) -> Path:
    """Write train/valid/calib/test npz + manifest exactly as ``prepare`` does."""
    out = root / "prepared"
    out.mkdir(parents=True, exist_ok=True)
    files, splits = {}, {}
    for i, (name, n) in enumerate(
        (("train", 6000), ("valid", 1500), ("calib", 1500), ("test", 3000))
    ):
        raw, y = flows(n, seed + i)
        x = features.build(features.canonical(raw))
        t0 = JAN if name == "test" else FEB
        path = out / f"{name}.npz"
        np.savez_compressed(
            path,
            X=x,
            y=y,
            cat=y.astype("int16"),
            stime=t0 + np.arange(n, dtype="float64"),
            novel=np.zeros(n, bool),
        )
        files[name] = sha256_file(path)
        splits[name] = {"rows": n, "attack": int(y.sum()), "benign": int(n - y.sum())}
    manifest = {
        "schema": features.SCHEMA,
        "categories": ["none", "probe"],
        "files": files,
        "splits": splits,
    }
    (out / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return out


def fast_config(root: Path) -> Path:
    s = train.CONFIG_PATH.read_text(encoding="utf-8")
    for old, new in (
        ("num_boost_round = 1500", "num_boost_round = 120"),
        ("early_stopping_rounds = 100", "early_stopping_rounds = 20"),
        ("min_data_in_leaf = 200", "min_data_in_leaf = 20"),
        ("bootstrap_samples = 200", "bootstrap_samples = 20"),
        ("shap_sample = 5000", "shap_sample = 300"),
        ("repeat_seeds = [1, 2, 3]", "repeat_seeds = [1]"),
    ):
        assert old in s, old
        s = s.replace(old, new)
    p = root / "fast.toml"
    p.write_text(s, encoding="utf-8")
    return p


def trained_artifact(root: Path, model_id: str = "flow-test-1") -> dict[str, Any]:
    prepared = prepared_dir(root)
    result = train.run("bro", prepared=prepared, cfg_path=fast_config(root))
    models = root / "models"
    saved = train.save(model_id, result, root=models)
    return {"models": models, "model_id": model_id, "report": result["report"], **saved}
