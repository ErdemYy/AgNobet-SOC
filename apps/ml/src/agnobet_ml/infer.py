"""Bounded research/shadow inference over persisted Zeek ``conn`` observations.

* Reads ``network_observations`` (engine ``zeek``, kind ``flow``, event type
  ``conn``) that have no inference for the model yet (anti-join), in time
  order, in bounded batches with a wall-clock deadline and a per-statement
  timeout. Idempotent: one row per (model, observation).
* The model is loaded through :func:`registry.load`, i.e. only after every
  artifact checksum matched the registry.
* **Abstention** instead of guessing: a required counter missing →
  ``missing_required``; two or more numeric features outside the training
  range → ``out_of_distribution``. Abstained rows carry no score.
* Explanations: per-row TreeSHAP contributions (LightGBM ``pred_contrib``,
  raw-margin space), top-k only.
* Rows are ``research_only`` unless the model is ``active`` (which requires
  an explicit admin activation). In Phase 3B **no inference becomes a
  detection signal or an incident** — that wiring does not exist.
"""

from __future__ import annotations

import asyncio
import math
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import numpy as np
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.ml_models import MLInference, MLModel
from agnobet_ml import features, registry
from agnobet_ml.train import MODELS_DIR, predict

RUNNABLE = ("experimental", "validated", "active")
OOD_ABSTAIN_MIN = 2
TOP_K = 5
MAX_BATCH = 2000

_PENDING = text(
    """
    SELECT o.id, o.run_id, o.sensor_id, o.origin, o.is_synthetic, o.src_ip, o.dst_ip,
           o.dst_port, o.transport, o.observed_at, o.attributes
    FROM network_observations o
    WHERE o.engine = 'zeek' AND o.kind = 'flow' AND o.engine_event_type = 'conn'
      AND NOT EXISTS (SELECT 1 FROM ml_inferences i
                      WHERE i.model_id = :model AND i.observation_id = o.id)
    ORDER BY o.observed_at, o.id
    LIMIT :limit
    """
)


class InferenceRefused(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass
class RunStats:
    model_id: str
    research_only: bool
    scored: int = 0
    abstained: int = 0
    errors: int = 0
    batches: int = 0
    stopped: str = "idle"
    seconds: float = 0.0
    reasons: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


def _num(v: Any) -> float | None:
    f = float(v)
    return None if math.isnan(f) else round(f, 6)


def score(model: registry.LoadedModel, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pure scoring of observation-shaped rows (see :func:`features.from_zeek_conn`)."""
    if not rows:
        return []
    canon = features.from_zeek_conn(rows)
    ok = features.scorable(canon).to_numpy()
    x = features.build(canon)
    ref = model.reference["numeric"]
    out: list[dict[str, Any]] = []
    for i in range(len(rows)):
        fv = {name: _num(x[i, j]) for j, name in enumerate(features.FEATURES)}
        missing = [c for c in features.REQUIRED[:4] if math.isnan(canon.iloc[i][c])]
        ood = [
            n
            for n in features.NUMERIC
            if fv[n] is not None
            and ref[n]["min"] is not None
            and not ref[n]["min"] <= fv[n] <= ref[n]["max"]
        ]
        reason = None
        if not ok[i]:
            reason = "missing_required"
        elif len(ood) >= OOD_ABSTAIN_MIN:
            reason = "out_of_distribution"
        out.append({"features": fv, "missing": missing, "ood": ood, "reason": reason})
    idx = [i for i, r in enumerate(out) if r["reason"] is None]
    if idx:
        xs = x[idx]
        margin = predict(model.booster, xs, raw_score=True)
        prob = np.clip(model.calibrator.apply(margin), 0.0, 1.0)
        contrib = predict(model.booster, xs, pred_contrib=True)
        op = float(model.thresholds["operating"])
        for k, i in enumerate(idx):
            c = contrib[k]
            top = np.argsort(-np.abs(c[:-1]))[:TOP_K]
            out[i] |= {
                "raw_score": float(margin[k]),
                "probability": round(float(prob[k]), 6),
                "above_threshold": bool(prob[k] >= op),
                "explanation": {
                    "method": "treeshap_pred_contrib",
                    "space": "raw_margin",
                    "base_value": round(float(c[-1]), 6),
                    "top": [
                        {
                            "feature": features.FEATURES[j],
                            "value": out[i]["features"][features.FEATURES[j]],
                            "contribution": round(float(c[j]), 6),
                        }
                        for j in top
                    ],
                },
            }
    return out


async def run(
    db: AsyncEngine,
    model_id: str,
    *,
    batch: int = 500,
    max_rows: int = 50_000,
    deadline_s: float = 300.0,
    statement_timeout_ms: int = 30_000,
    root: Path = MODELS_DIR,
) -> RunStats:
    batch = max(1, min(batch, MAX_BATCH))
    async with AsyncSession(db) as session:
        m = await session.get(MLModel, model_id)
    if m is None:
        raise InferenceRefused("model_not_found")
    if m.status not in RUNNABLE:
        raise InferenceRefused(f"model_{m.status}")
    if m.kind != "classifier" or m.feature_schema != features.SCHEMA:
        raise InferenceRefused("feature_schema_mismatch")
    try:
        model = registry.load(model_id, m.artifact_files, m.artifact_sha256, root)
    except registry.IntegrityError as e:
        raise InferenceRefused(e.code) from e
    research_only = m.status != "active" or m.research_only
    stats = RunStats(model_id, research_only)
    t0 = time.monotonic()
    done = 0
    while True:
        if time.monotonic() - t0 > deadline_s:
            stats.stopped = "deadline"
            break
        if done >= max_rows:
            stats.stopped = "max_rows"
            break
        n = min(batch, max_rows - done)
        async with db.begin() as conn:
            await conn.execute(text(f"SET LOCAL statement_timeout = {int(statement_timeout_ms)}"))
            rows = [
                dict(r._mapping)
                for r in await conn.execute(_PENDING, {"model": model_id, "limit": n})
            ]
            if not rows:
                break
            results = await asyncio.to_thread(score, model, rows)
            now = datetime.now(UTC)
            values = []
            for r, s in zip(rows, results, strict=True):
                scored = s["reason"] is None
                stats.scored += scored
                stats.abstained += not scored
                if not scored:
                    stats.reasons[s["reason"]] = stats.reasons.get(s["reason"], 0) + 1
                values.append(
                    {
                        "id": uuid4(),
                        "model_id": model_id,
                        "observation_id": r["id"],
                        "run_id": r["run_id"],
                        "sensor_id": r["sensor_id"],
                        "origin": r["origin"],
                        "is_synthetic": r["is_synthetic"],
                        "src_ip": r["src_ip"],
                        "dst_ip": r["dst_ip"],
                        "dst_port": r["dst_port"],
                        "observed_at": r["observed_at"],
                        "inferred_at": now,
                        "outcome": "scored" if scored else "abstained",
                        "reason": s["reason"],
                        "raw_score": s.get("raw_score"),
                        "probability": s.get("probability"),
                        "calibrated": scored,
                        "above_threshold": s.get("above_threshold"),
                        "research_only": research_only,
                        "missing_features": s["missing"],
                        "ood_features": s["ood"],
                        "features": s["features"],
                        "explanation": s.get("explanation"),
                        "explanation_status": "computed" if scored else "not_applicable",
                        "feature_schema": features.SCHEMA,
                        "model_artifact_sha256": m.artifact_sha256,
                    }
                )
            await conn.execute(
                insert(MLInference)
                .values(values)
                .on_conflict_do_nothing(constraint="uq_ml_inference")
            )
        done += len(rows)
        stats.batches += 1
        if len(rows) < n:
            break
    stats.seconds = round(time.monotonic() - t0, 3)
    return stats
