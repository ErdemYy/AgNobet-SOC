"""Deterministic dataset preparation (docs/ml/evaluation-protocol.md).

Two feature sources share the feature contract and the split protocol:

* ``csv``  — UNSW-NB15 CSV records (Argus-derived values). Research
  comparison only: parity with Zeek fails for attack flows.
* ``bro``  — the publisher's hourly Bro ``conn.log`` rows joined 1:1 to the
  CSV ground truth on the 5-tuple and start second; features come from the
  Zeek fields AgNobet reads at runtime. Unmatched Bro rows have no label
  and are excluded (selection effect, documented with the match rate).

Split (no shuffling of flows, no test peeking) — ``capture-holdout-v2``:
the **January capture** (22-23 Jan 2015) is the held-out **test** set. The
**February capture** (18 Feb 2015) is cut into whole **one-hour blocks**
(group-aware: flows of one block never straddle splits); block *i* in time
order goes to validation when ``i % 7 == 4``, to calibration when
``i % 7 == 6``, otherwise to training. (A time-ordered 70/15/15 cut of the
January capture, protocol v1, left validation and calibration without a
single attack — attacks in the matched January data fall in its first two
hours — so it was rejected.) Validation is used for early stopping only; calibration data fits
the calibrator and selects thresholds; the test set is touched once, by
``evaluate``. Preprocessing has no fitted statistics (tree model, contract
features), so nothing can be fitted on test data.

Outputs (``data/ml/prepared/<source>/``): ``<split>.npz`` (``allow_pickle``
never needed: float32 X, int8 y, int16 category, float64 stime) and a
manifest with every count, boundary, duplicate statistic and checksum.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd

from agnobet_ml import features, parity
from agnobet_ml.datasets import DATA_DIR, RAW_DIR, sha256_file

Source = Literal["csv", "bro"]
PERIOD_SPLIT = datetime(2015, 2, 1, tzinfo=UTC).timestamp()
SPLIT_PROTOCOL = "capture-holdout-v2"
BLOCK_SECONDS = 3600
CSV_COLUMNS = (
    "srcip",
    "sport",
    "dstip",
    "dsport",
    "proto",
    "state",
    "dur",
    "sbytes",
    "dbytes",
    "service",
    "spkts",
    "dpkts",
    "stime",
    "ltime",
    "attack_cat",
    "label",
)
CATEGORY_ALIASES = {"backdoors": "Backdoor", "backdoor": "Backdoor"}


def unsw_names(raw: Path) -> list[str]:
    feat = pd.read_csv(raw / "NUSW-NB15_features.csv", encoding="latin-1")
    return [str(n).strip().lower().replace(" ", "") for n in feat["Name"]]


def load_csv(raw: Path) -> tuple[pd.DataFrame, dict[str, int]]:
    names = unsw_names(raw)
    parts = [
        pd.read_csv(
            raw / f"UNSW-NB15_{i}.csv",
            header=None,
            names=names,
            usecols=list(CSV_COLUMNS),
            low_memory=False,
            encoding="latin-1",
        )
        for i in range(1, 5)
    ]
    df = pd.concat(parts, ignore_index=True)
    rejected: Counter[str] = Counter()
    df["stime"] = pd.to_numeric(df["stime"], errors="coerce")
    df["label"] = pd.to_numeric(df["label"], errors="coerce")
    bad = df["stime"].isna() | ~df["label"].isin([0, 1])
    rejected["invalid_time_or_label"] = int(bad.sum())
    df = df[~bad].copy()
    cat = df["attack_cat"].fillna("").astype(str).str.strip()
    cat = cat.map(lambda c: CATEGORY_ALIASES.get(c.lower(), c) if c else "none")
    df["attack_cat"] = cat
    inconsistent = (df["label"] == 1) != (df["attack_cat"] != "none")
    rejected["label_category_inconsistent"] = int(inconsistent.sum())
    df = df[~inconsistent].copy()
    df["label"] = df["label"].astype("int8")
    return df, dict(rejected)


def load_bro(raw: Path, csv: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    manifest = json.loads((raw / "bro" / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    stats = {"hours": 0, "bro_rows": 0, "matched": 0, "csv_rows_in_windows": 0}
    for entry in manifest["files"]:
        bro = parity.read_bro_conn(raw / "bro" / entry["path"])
        t0, t1 = float(bro.ts.min()) - 5, float(bro.ts.max()) + 5
        window = csv[(csv.stime >= t0) & (csv.stime <= t1)]
        m = parity.join(window, bro)
        stats["hours"] += 1
        stats["bro_rows"] += len(bro)
        stats["csv_rows_in_windows"] += len(window)
        stats["matched"] += len(m)
        rows.append(m)
    df = pd.concat(rows, ignore_index=True)
    # A flow can fall in two adjacent hourly windows: keep one copy per key.
    df = df.drop_duplicates(subset="k")
    stats["matched_unique"] = len(df)
    return df, stats


def _row_hash(x: np.ndarray) -> np.ndarray:
    v = np.ascontiguousarray(np.nan_to_num(x, nan=-1.0e30))
    return np.array([hashlib.blake2b(r.tobytes(), digest_size=8).hexdigest() for r in v])


def assign_splits(stime: np.ndarray) -> dict[str, np.ndarray]:
    """``capture-holdout-v2``: row indices per split, each in time order."""
    jan = np.flatnonzero(stime < PERIOD_SPLIT)
    feb = np.flatnonzero(stime >= PERIOD_SPLIT)
    if len(feb):
        block = ((stime[feb] - stime[feb].min()) // BLOCK_SECONDS).astype(int)
        order = {b: i for i, b in enumerate(np.unique(block))}
        pos = np.array([order[b] % 7 for b in block])
    else:
        pos = np.zeros(0, dtype=int)
    splits = {
        "train": feb[(pos != 4) & (pos != 6)],
        "valid": feb[pos == 4],
        "calib": feb[pos == 6],
        "test": jan,
    }
    return {k: v[np.argsort(stime[v], kind="stable")] for k, v in splits.items()}


def prepare(source: Source, raw: Path | None = None, out: Path | None = None) -> dict[str, Any]:
    raw = raw or RAW_DIR / "unsw-nb15"
    out = out or DATA_DIR / "prepared" / source
    out.mkdir(parents=True, exist_ok=True)
    csv, rejected = load_csv(raw)
    extra: dict[str, Any] = {}
    if source == "csv":
        frame = csv
        canon = features.from_unsw(csv)
    else:
        frame, extra = load_bro(raw, csv)
        canon = features.from_bro(frame)
    ok = features.scorable(canon)
    rejected["missing_required_feature"] = int((~ok).sum())
    frame, canon = frame[ok.to_numpy()], canon[ok]
    x = features.build(canon)
    y = frame["label"].to_numpy(dtype="int8")
    stime = frame["stime"].to_numpy(dtype="float64")
    cats = sorted(frame["attack_cat"].unique())
    cat = np.array([cats.index(c) for c in frame["attack_cat"]], dtype="int16")

    splits = assign_splits(stime)
    boundaries = {
        k: [
            datetime.fromtimestamp(float(stime[v].min()), UTC).isoformat(),
            datetime.fromtimestamp(float(stime[v].max()), UTC).isoformat(),
        ]
        for k, v in splits.items()
        if len(v)
    }
    hashes = _row_hash(x)
    train_set = set(hashes[splits["train"]])
    summary: dict[str, Any] = {}
    files: dict[str, str] = {}
    for name, idx in splits.items():
        h = hashes[idx]
        _uniq, counts = np.unique(h, return_counts=True)
        seen = np.isin(h, list(train_set)) if name != "train" else np.ones(len(h), bool)
        path = out / f"{name}.npz"
        np.savez_compressed(
            path,
            X=x[idx],
            y=y[idx],
            cat=cat[idx],
            stime=stime[idx],
            novel=~seen if name != "train" else np.zeros(len(h), bool),
        )
        files[name] = sha256_file(path)
        cat_counts = Counter(cats[c] for c in cat[idx])
        summary[name] = {
            "rows": len(idx),
            "attack": int(y[idx].sum()),
            "benign": int(len(idx) - y[idx].sum()),
            "attack_share": round(float(y[idx].mean()), 5) if len(idx) else 0.0,
            "by_category": dict(sorted(cat_counts.items())),
            "duplicate_rows_within_split": int(counts[counts > 1].sum() - (counts > 1).sum()),
            "rows_with_feature_vector_seen_in_train": None if name == "train" else int(seen.sum()),
        }
    availability = {
        f: round(float(np.isfinite(x[:, i]).mean()), 5) for i, f in enumerate(features.FEATURES)
    }
    # Same feature vector with both labels anywhere in the data (irreducible ambiguity).
    lab = pd.DataFrame({"h": hashes, "y": y})
    conflict = int((lab.groupby("h")["y"].nunique() > 1).sum())
    src_manifest = raw / ("bro/manifest.json" if source == "bro" else "manifest.json")
    manifest = {
        "schema": features.SCHEMA,
        "source": source,
        "created_at": datetime.now(UTC).isoformat(),
        "features": list(features.FEATURES),
        "categorical": list(features.CATEGORICAL),
        "categories": cats,
        "split_protocol": SPLIT_PROTOCOL,
        "split_description": "test = January capture; February capture in 1-hour blocks: "
        "block i%7==4 -> valid, i%7==6 -> calib, else train",
        "boundaries": boundaries,
        "splits": summary,
        "feature_availability": availability,
        "feature_vectors_with_conflicting_labels": conflict,
        "rejected": rejected,
        "source_stats": extra,
        "inputs": {
            "source_manifest": str(src_manifest.relative_to(raw)),
            "source_manifest_sha256": sha256_file(src_manifest),
        },
        "files": files,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def load_split(prepared: Path, name: str) -> dict[str, np.ndarray]:
    with np.load(prepared / f"{name}.npz", allow_pickle=False) as z:
        return {k: z[k] for k in z.files}
