"""Drift and health monitoring of inference windows (ADR-008 §9).

Population Stability Index of each feature and of the calibrated score
against the training reference stored in the model report (decile bins
from the training split; score bins on calibration probabilities):

    PSI = Σ (a_i - e_i) · ln(a_i / e_i),  shares floored at 1e-4.

Thresholds: < 0.10 stable, 0.10-0.25 warning, ≥ 0.25 alert (conventional
values; ADR-008). Also recorded: abstention rate, missing-duration rate and
the share of scores above the operating threshold. Fewer than
``min_rows`` inferences → ``insufficient_data`` (no number is reported as
if it were meaningful). Drift never changes a model or its status — it is
evidence for a human reviewer.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import numpy as np
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_api.ml_models import MLDrift, MLModel
from agnobet_ml import features

WARN, ALERT = 0.10, 0.25
FLOOR = 1e-4
MIN_ROWS = 200


def psi(expected: list[float], actual: list[float]) -> float:
    e = np.maximum(np.asarray(expected, dtype="float64"), FLOOR)
    a = np.maximum(np.asarray(actual, dtype="float64"), FLOOR)
    return float(np.sum((a - e) * np.log(a / e)))


def _bin_shares(values: np.ndarray, edges: list[float]) -> list[float]:
    bins = np.concatenate(([-np.inf], np.asarray(edges, dtype="float64"), [np.inf]))
    counts = np.histogram(values, bins=bins)[0]
    return [float(v) for v in counts / max(1, counts.sum())]


def status(value: float | None, rows: int, min_rows: int = MIN_ROWS) -> str:
    if value is None or rows < min_rows:
        return "insufficient_data"
    return "alert" if value >= ALERT else ("warning" if value >= WARN else "stable")


def measure(
    reference: dict[str, Any], inferences: list[dict[str, Any]], min_rows: int = MIN_ROWS
) -> list[dict[str, Any]]:
    """``inferences``: rows with ``outcome``, ``features``, ``probability``, ``above_threshold``."""
    scored = [r for r in inferences if r["outcome"] == "scored"]
    n_all, n = len(inferences), len(scored)
    out: list[dict[str, Any]] = []
    for name in features.NUMERIC:
        ref = reference["numeric"][name]
        vals = np.array(
            [r["features"].get(name) for r in scored if r["features"].get(name) is not None],
            dtype="float64",
        )
        v = (
            psi(ref["share"], _bin_shares(vals, ref["edges"]))
            if len(vals) and ref["edges"]
            else None
        )
        out.append({"metric": "psi", "feature": name, "value": v, "rows": len(vals)})
    for name in features.CATEGORICAL:
        ref = reference["categorical"][name]
        vocab = list(ref)
        codes = [r["features"].get(name) for r in scored]
        actual = [sum(1 for c in codes if c == i) / max(1, n) for i in range(len(vocab))]
        out.append(
            {
                "metric": "psi",
                "feature": name,
                "value": psi(list(ref.values()), actual) if n else None,
                "rows": n,
            }
        )
    probs = np.array([r["probability"] for r in scored], dtype="float64")
    sref = reference["score"]
    out.append(
        {
            "metric": "psi_score",
            "feature": None,
            "value": psi(sref["share"], _bin_shares(probs, sref["edges"])) if n else None,
            "rows": n,
        }
    )
    out.append(
        {
            "metric": "abstention_rate",
            "feature": None,
            "value": (n_all - n) / n_all if n_all else None,
            "rows": n_all,
        }
    )
    out.append(
        {
            "metric": "missing_duration_rate",
            "feature": None,
            "value": sum(1 for r in scored if r["features"].get("duration_s") is None) / n
            if n
            else None,
            "rows": n,
        }
    )
    out.append(
        {
            "metric": "above_threshold_rate",
            "feature": None,
            "value": sum(1 for r in scored if r["above_threshold"]) / n if n else None,
            "rows": n,
        }
    )
    for r in out:
        if r["metric"] in ("psi", "psi_score"):
            r |= {"warn": WARN, "alert": ALERT, "status": status(r["value"], r["rows"], min_rows)}
        else:
            r |= {
                "warn": None,
                "alert": None,
                "status": "insufficient_data"
                if r["value"] is None or r["rows"] < min_rows
                else "stable",
            }
        if r["value"] is not None:
            r["value"] = round(float(r["value"]), 6)
    return out


async def run(
    db: AsyncEngine,
    model_id: str,
    *,
    origin: str,
    report_reference: dict[str, Any],
    since: datetime | None = None,
    until: datetime | None = None,
    max_rows: int = 200_000,
    min_rows: int = MIN_ROWS,
) -> dict[str, Any]:
    """Measure one window of one origin (never mixes synthetic and real traffic)."""
    async with db.connect() as conn:
        if (await conn.scalar(select(MLModel.id).where(MLModel.id == model_id))) is None:
            raise LookupError("model_not_found")
        rows = [
            dict(r._mapping)
            for r in await conn.execute(
                text(
                    """SELECT outcome, features, probability, above_threshold, observed_at
               FROM ml_inferences WHERE model_id = :m AND origin = :o
                 AND (CAST(:s AS timestamptz) IS NULL OR observed_at >= :s)
                 AND (CAST(:u AS timestamptz) IS NULL OR observed_at < :u)
               ORDER BY observed_at DESC LIMIT :n"""
                ),
                {"m": model_id, "o": origin, "s": since, "u": until, "n": max_rows},
            )
        ]
    result = measure(report_reference, rows, min_rows)
    now = datetime.now(UTC)
    w0 = min((r["observed_at"] for r in rows), default=since or now)
    w1 = max((r["observed_at"] for r in rows), default=until or now)
    async with db.begin() as conn:
        await conn.execute(
            insert(MLDrift).values(
                [
                    {
                        "model_id": model_id,
                        "computed_at": now,
                        "window_start": w0,
                        "window_end": w1,
                        "origin": origin,
                        **{
                            k: r[k]
                            for k in (
                                "rows",
                                "metric",
                                "feature",
                                "value",
                                "warn",
                                "alert",
                                "status",
                            )
                        },
                    }
                    for r in result
                ]
            )
        )
    worst = max(
        (r for r in result if r["metric"] in ("psi", "psi_score")),
        key=lambda r: {"insufficient_data": 0, "stable": 1, "warning": 2, "alert": 3}[r["status"]],
    )
    return {
        "model_id": model_id,
        "origin": origin,
        "rows": len(rows),
        "window_start": w0,
        "window_end": w1,
        "overall": worst["status"],
        "metrics": result,
    }
