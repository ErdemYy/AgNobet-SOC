"""Host behaviour baseline (ADR-008 §8): per-host hourly windows, robust z.

Anomalous ≠ malicious. A deviation is a statement about *this host's own
history in this scope*, nothing more; it never creates a signal or incident
in Phase 3B.

* **Scope** = ``origin/sensor``: synthetic lab traffic, replays and live
  sensors are baselined separately and never mixed.
* **Window features** (from Zeek ``conn`` observations, source host):
  flows, distinct destinations, distinct destination ports, IP bytes sent,
  IP bytes received, share of unanswered/failed connections.
* **Robust z** per feature on ``log1p`` values (counts, bytes) or raw values
  (``failed_share``, bounded to [0, 1]) against the median/MAD of up
  to ``history_max`` prior *clean* windows (windows already judged anomalous
  are excluded, so an attack does not become its own baseline).
* **Cold start**: fewer than ``min_history`` clean prior windows →
  ``insufficient_baseline`` (no score, not anomalous).
* **Shared addresses** (configured NAT/proxy CIDRs) → ``excluded_shared``.

Isolation Forest was evaluated as an alternative on a synthetic benchmark
(:func:`benchmark`); see docs/ml/evaluation-protocol.md for the result and
why robust z is the default.
"""

from __future__ import annotations

import ipaddress
import math
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import numpy as np
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_api.config import REPO_ROOT
from agnobet_api.ml_models import MLHostAnomaly, MLHostWindow

CONFIG_PATH = REPO_ROOT / "apps" / "ml" / "config" / "host-anomaly.toml"
FEATURES = (
    "flows",
    "distinct_dst",
    "distinct_dst_ports",
    "orig_ip_bytes",
    "resp_ip_bytes",
    "failed_share",
)
FAILED_STATES = ("S0", "REJ", "RSTOS0", "RSTRH", "SH", "SHR", "OTH")


def load_cfg(path: Path = CONFIG_PATH) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


_WINDOWS = text(
    """
    SELECT origin, sensor_id, src_ip AS host,
           to_timestamp(floor(extract(epoch FROM observed_at) / :w) * :w) AS window_start,
           count(*) AS flows,
           count(DISTINCT dst_ip) AS distinct_dst,
           count(DISTINCT dst_port) AS distinct_dst_ports,
           coalesce(sum(CASE WHEN jsonb_typeof(attributes->'conn.orig_ip_bytes') = 'number'
                             THEN (attributes->>'conn.orig_ip_bytes')::double precision END), 0)
               AS orig_ip_bytes,
           coalesce(sum(CASE WHEN jsonb_typeof(attributes->'conn.resp_ip_bytes') = 'number'
                             THEN (attributes->>'conn.resp_ip_bytes')::double precision END), 0)
               AS resp_ip_bytes,
           avg(CASE WHEN attributes->>'conn.conn_state'
                         IN ('S0', 'REJ', 'RSTOS0', 'RSTRH', 'SH', 'SHR', 'OTH')
                    THEN 1.0 ELSE 0.0 END) AS failed_share
    FROM network_observations
    WHERE engine = 'zeek' AND kind = 'flow' AND engine_event_type = 'conn'
      AND (CAST(:origin AS text) IS NULL OR origin = :origin)
    GROUP BY 1, 2, 3, 4
    ORDER BY 4, 1, 2, 3
    """
)
# FAILED_STATES above must match the IN (...) list in the query.


SHARES = tuple(i for i, f in enumerate(FEATURES) if f.endswith("_share"))
"""Bounded [0, 1] features: scored on their raw scale. Under ``log1p`` a share
can move at most ln 2 ≈ 0.69, which against the count MAD floor can never
reach the z threshold (a burst of failed connections would be invisible)."""


def _transform(v: np.ndarray) -> np.ndarray:
    out = np.log1p(v)
    out[..., SHARES] = v[..., SHARES]
    return out


def _untransform(v: np.ndarray) -> np.ndarray:
    out = np.expm1(v)
    out[..., SHARES] = v[..., SHARES]
    return out


def _floors(cfg: dict[str, Any]) -> np.ndarray:
    f = np.full(len(FEATURES), float(cfg["mad_floor"]))
    f[list(SHARES)] = float(cfg["share_mad_floor"])
    return f


def robust_z(history: np.ndarray, x: np.ndarray, mad_floor: float | np.ndarray) -> np.ndarray:
    """``history``: (n, f) transformed values (``log1p`` for counts and bytes,
    raw for shares); ``x``: (f,). 0.6745·(x-median)/MAD, MAD floored per feature."""
    med = np.median(history, axis=0)
    mad = np.maximum(np.median(np.abs(history - med), axis=0), mad_floor)
    return np.asarray(0.6745 * (x - med) / mad, dtype="float64")


def judge(
    history: list[dict[str, float]], window: dict[str, float], cfg: dict[str, Any]
) -> dict[str, Any]:
    if len(history) < cfg["min_history"]:
        return {
            "status": "insufficient_baseline",
            "score": None,
            "anomalous": False,
            "deviations": {},
        }
    h = _transform(np.array([[w[f] for f in FEATURES] for w in history], dtype="float64"))
    x = _transform(np.array([window[f] for f in FEATURES], dtype="float64"))
    z = robust_z(h, x, _floors(cfg))
    over = {
        f: round(float(z[i]), 3) for i, f in enumerate(FEATURES) if abs(z[i]) >= cfg["z_threshold"]
    }
    med = _untransform(np.median(h, axis=0))
    return {
        "status": "scored",
        "score": round(float(np.max(np.abs(z))), 4),
        "anomalous": len(over) >= cfg["min_features"],
        "deviations": {
            f: {"z": over[f], "value": window[f], "baseline_median": round(float(med[i]), 3)}
            for i, f in enumerate(FEATURES)
            if f in over
        },
    }


def _shared(host: Any, nets: list[ipaddress.IPv4Network | ipaddress.IPv6Network]) -> bool:
    ip = ipaddress.ip_address(str(host))
    return any(ip.version == n.version and ip in n for n in nets)


async def run(
    db: AsyncEngine, *, origin: str | None = None, cfg: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Recompute windows and judgements (idempotent; deterministic order)."""
    cfg = cfg or load_cfg()
    nets = [ipaddress.ip_network(c, strict=False) for c in cfg.get("shared_hosts", [])]
    w = int(cfg["window_seconds"])
    async with db.connect() as conn:
        rows = [dict(r._mapping) for r in await conn.execute(_WINDOWS, {"w": w, "origin": origin})]
    by_key: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for r in rows:
        r["scope"] = f"{r['origin']}/{r['sensor_id']}"
        r["failed_share"] = float(r["failed_share"] or 0.0)
        for f in ("flows", "distinct_dst", "distinct_dst_ports", "orig_ip_bytes", "resp_ip_bytes"):
            r[f] = float(r[f] or 0.0)
        by_key.setdefault((r["scope"], str(r["host"])), []).append(r)
    now = datetime.now(UTC)
    counts = {
        "windows": 0,
        "scored": 0,
        "anomalous": 0,
        "insufficient_baseline": 0,
        "excluded_shared": 0,
    }
    windows, anomalies = [], []
    for (scope, host), ws in by_key.items():
        ws.sort(key=lambda r: r["window_start"])
        clean: list[dict[str, Any]] = []
        shared = _shared(host, nets)
        for r in ws:
            hist_n = min(len(clean), cfg["history_max"])
            j: dict[str, Any]
            if shared:
                j = {
                    "status": "excluded_shared",
                    "score": None,
                    "anomalous": False,
                    "deviations": {},
                }
            else:
                j = judge(clean[-cfg["history_max"] :], r, cfg)
            counts["windows"] += 1
            counts[j["status"]] += 1
            counts["anomalous"] += j["anomalous"]
            if not j["anomalous"] and not shared:
                clean.append(r)
            ws_start = r["window_start"].astimezone(UTC)
            ws_end = datetime.fromtimestamp(ws_start.timestamp() + w, UTC)
            feats = {f: r[f] for f in FEATURES}
            windows.append(
                {
                    "scope": scope,
                    "host": host,
                    "window_start": ws_start,
                    "window_end": ws_end,
                    "observations": int(r["flows"]),
                    "features": feats,
                    "anomalous": j["anomalous"],
                    "origin": r["origin"],
                    "sensor_ids": [r["sensor_id"]],
                    "updated_at": now,
                }
            )
            anomalies.append(
                {
                    "id": uuid4(),
                    "scope": scope,
                    "host": host,
                    "window_start": ws_start,
                    "window_end": ws_end,
                    "method": cfg["method"],
                    "config_version": cfg["config_version"],
                    "status": j["status"],
                    "score": j["score"],
                    "anomalous": j["anomalous"],
                    "history_windows": hist_n,
                    "deviations": j["deviations"] | {"features": feats},
                    "origin": r["origin"],
                    "is_synthetic": r["origin"] == "lab_simulation",
                    "sensor_ids": [r["sensor_id"]],
                    "computed_at": now,
                }
            )
    async with db.begin() as conn:
        for i in range(0, len(windows), 1000):
            stmt = insert(MLHostWindow).values(windows[i : i + 1000])
            await conn.execute(
                stmt.on_conflict_do_update(
                    index_elements=["scope", "host", "window_start"],
                    set_={
                        k: stmt.excluded[k]
                        for k in (
                            "window_end",
                            "observations",
                            "features",
                            "anomalous",
                            "origin",
                            "sensor_ids",
                            "updated_at",
                        )
                    },
                )
            )
            stmt2 = insert(MLHostAnomaly).values(anomalies[i : i + 1000])
            await conn.execute(
                stmt2.on_conflict_do_update(
                    constraint="uq_ml_host_anomaly",
                    set_={
                        k: stmt2.excluded[k]
                        for k in (
                            "window_end",
                            "config_version",
                            "status",
                            "score",
                            "anomalous",
                            "history_windows",
                            "deviations",
                            "sensor_ids",
                            "computed_at",
                        )
                    },
                )
            )
    return counts | {"config_version": cfg["config_version"], "method": cfg["method"]}


# --------------------------------------------------------------------------- benchmark


def _synthetic(
    seed: int, hosts: int = 60, windows: int = 96, rate: float = 0.02
) -> tuple[np.ndarray, np.ndarray]:
    """(hosts, windows, features) host behaviour with per-host scale and diurnal
    cycle; injected anomalies: port scan, bulk transfer, failure burst."""
    rng = np.random.default_rng(seed)
    scale = rng.lognormal(0, 1.0, (hosts, 1))
    hour = np.arange(windows) % 24
    diurnal = 1 + 0.6 * np.sin((hour - 6) / 24 * 2 * math.pi)
    flows = rng.poisson(np.maximum(1, 40 * scale * diurnal)).astype(float)
    dst = np.minimum(flows, rng.poisson(np.maximum(1, 6 * scale * diurnal)))
    ports = np.minimum(flows, rng.poisson(np.maximum(1, 3 * scale**0.5)))
    ob = flows * rng.lognormal(7, 0.4, flows.shape)
    rb = flows * rng.lognormal(8, 0.5, flows.shape)
    fail = rng.beta(1, 30, flows.shape)
    x = np.stack([flows, dst, ports, ob, rb, fail], axis=-1)
    y = np.zeros((hosts, windows), dtype=bool)
    for h in range(hosts):
        for t in range(24, windows):  # anomalies only after a day of history
            if rng.random() < rate:
                y[h, t] = True
                kind = rng.integers(0, 3)
                if kind == 0:
                    x[h, t, 0] += 400
                    x[h, t, 2] += 300
                    x[h, t, 5] = 0.9
                elif kind == 1:
                    x[h, t, 3] *= 80
                else:
                    x[h, t, 0] *= 6
                    x[h, t, 5] = 0.7
    return x, y


def _prf(pred: np.ndarray, y: np.ndarray) -> dict[str, float]:
    tp = int((pred & y).sum())
    fp = int((pred & ~y).sum())
    fn = int((~pred & y).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(p, 4),
        "recall": round(r, 4),
        "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0,
    }


def benchmark(
    cfg: dict[str, Any] | None = None, seeds: tuple[int, ...] = (1, 2, 3)
) -> dict[str, Any]:
    """Robust z (per-host history) vs Isolation Forest (global, fitted on the
    first day) on synthetic windows scored after day one. Synthetic only — it
    shows mechanism behaviour, not real-world detection rates."""
    from sklearn.ensemble import IsolationForest

    cfg = cfg or load_cfg()
    res: dict[str, list[dict[str, float]]] = {"robust_z": [], "isolation_forest": []}
    for s in seeds:
        x, y = _synthetic(s)
        hosts, windows, _ = x.shape
        pz = np.zeros_like(y)
        for h in range(hosts):
            clean: list[dict[str, float]] = []
            for t in range(windows):
                wv = {f: float(x[h, t, i]) for i, f in enumerate(FEATURES)}
                j = judge(clean[-cfg["history_max"] :], wv, cfg)
                pz[h, t] = j["anomalous"]
                if not j["anomalous"]:
                    clean.append(wv)
        lx = np.log1p(x)
        iso = IsolationForest(n_estimators=200, contamination=0.02, random_state=s)
        iso.fit(lx[:, :24].reshape(-1, x.shape[2]))
        pi = (iso.predict(lx.reshape(-1, x.shape[2])) == -1).reshape(y.shape)
        mask = np.zeros_like(y)
        mask[:, 24:] = True
        res["robust_z"].append(_prf(pz[mask], y[mask]))
        res["isolation_forest"].append(_prf(pi[mask], y[mask]))
    return {
        "seeds": list(seeds),
        "per_seed": res,
        "mean_f1": {k: round(float(np.mean([r["f1"] for r in v])), 4) for k, v in res.items()},
        "mean_precision": {
            k: round(float(np.mean([r["precision"] for r in v])), 4) for k, v in res.items()
        },
        "mean_recall": {
            k: round(float(np.mean([r["recall"] for r in v])), 4) for k, v in res.items()
        },
        "config_version": cfg["config_version"],
        "note": "synthetic benchmark; not evidence of real-world detection performance",
    }
