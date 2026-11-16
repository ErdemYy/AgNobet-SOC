"""Phase 3B ML chain through the REAL pipeline (markers ``integration`` + ``engines``).

Lab PCAP (synthetic, committed generator) → real Suricata 8.0.8 / Zeek 9.0.1
→ NetworkEvents → Redis Streams → PostgreSQL ``network_observations`` →
feature contract → bounded shadow inference (+ TreeSHAP) → persisted
``ml_inferences`` → host baselines → authenticated FastAPI.

Two models: a small model trained here on synthetic data (always available)
and, when it exists locally, the real UNSW-NB15 Zeek-field model
``flow-bro-2026.11.1`` (git-ignored artifact; skipped part if absent). Both
stay research-only; ML must not create signals or incidents. Expected counts
derive from the engines' output for this capture, never from the model.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from pydantic import SecretStr
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_api.config import Settings
from agnobet_correlator.scenario import write_scenario
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.pipeline import Classification, analyze_pcap
from agnobet_ingest.streams import StreamConsumer
from agnobet_ml import anomaly, features, infer, registry, train
from agnobet_ml.cli import parity_for

from .synth import trained_artifact
from .test_api import ORIGIN, Kit

pytestmark = [pytest.mark.integration, pytest.mark.engines]
REAL_MODEL = "flow-bro-2026.11.1"


async def q(db: AsyncEngine, sql: str, **p: Any) -> list[Any]:
    async with db.connect() as c:
        return list((await c.execute(text(sql), p)).all())


async def test_ml_chain_through_real_engines(
    db: AsyncEngine, scratch_url: str, tmp_path: Path
) -> None:
    tag = uuid4().hex[:10]
    redis = Redis.from_url(Settings().redis_url.get_secret_value())
    ingest = IngestSettings(
        _env_file=None,
        data_dir=tmp_path / "data",
        stream=f"agnobet:test:{tag}:events",
        consumer_group=f"persist-{tag}",
        dead_letter_stream=f"agnobet:test:{tag}:dlq",
    )
    try:
        out = await analyze_pcap(
            write_scenario(tmp_path / "ml.pcap"),
            Classification.LAB_FIXTURE,
            settings=ingest,
            db=db,
            redis=redis,
        )
        assert out.status == "published"
        await StreamConsumer(redis, db, ingest).run(until_idle=True)
    finally:
        await redis.delete(ingest.stream, ingest.dead_letter_stream)
        await redis.aclose()
    run_id = out.run_id
    conn = await q(
        db,
        "SELECT id, origin, is_synthetic FROM network_observations WHERE run_id = :r "
        "AND engine = 'zeek' AND kind = 'flow' AND engine_event_type = 'conn'",
        r=run_id,
    )
    assert len(conn) >= 10, "real Zeek produced no conn flows"
    assert {(c.origin, c.is_synthetic) for c in conn} == {("lab_simulation", True)}
    obs_ids = {c.id for c in conn}
    signals0 = (await q(db, "SELECT count(*) AS n FROM detection_signals"))[0].n
    incidents0 = (await q(db, "SELECT count(*) AS n FROM incidents"))[0].n

    art = trained_artifact(tmp_path / "m", f"flow-e2e-{tag[:6]}")
    models = art["models"]
    cfg, _ = train.load_cfg()
    async with db.begin() as c:
        reg = await registry.register(
            c,
            art["model_id"],
            name="e2e",
            parity={"status": "by_construction"},
            gates_cfg=cfg["gates"],
            root=models,
        )
    assert reg["status"] in ("experimental", "validated")
    t0 = time.perf_counter()
    s = await infer.run(db, art["model_id"], batch=16, root=models)
    secs = time.perf_counter() - t0
    assert s.research_only
    assert s.errors == 0
    assert s.scored + s.abstained == len(conn)  # every engine conn flow, exactly once
    assert set(s.reasons) <= {"missing_required", "out_of_distribution"}
    rows = await q(
        db,
        "SELECT observation_id, run_id, origin, is_synthetic, research_only, outcome, "
        "explanation, model_artifact_sha256, feature_schema FROM ml_inferences "
        "WHERE model_id = :m",
        m=art["model_id"],
    )
    assert {r.observation_id for r in rows} == obs_ids  # observation references preserved
    assert all(r.run_id == run_id and r.origin == "lab_simulation" and r.is_synthetic for r in rows)
    assert all(r.research_only and r.feature_schema == features.SCHEMA for r in rows)
    assert {r.model_artifact_sha256 for r in rows} == {art["artifact_sha256"]}
    scored = [r for r in rows if r.outcome == "scored"]
    assert scored, "no engine flow was scorable"
    for r in scored:
        top = r.explanation["top"]
        assert 1 <= len(top) <= infer.TOP_K
        assert {t["feature"] for t in top} <= set(features.FEATURES)

    real: dict[str, Any] | None = None
    if (train.MODELS_DIR / REAL_MODEL / "manifest.json").exists():
        async with db.begin() as c:
            rr = await registry.register(
                c, REAL_MODEL, name=REAL_MODEL, parity=parity_for("bro"), gates_cfg=cfg["gates"]
            )
        rs = await infer.run(db, REAL_MODEL)
        assert rs.research_only
        assert rs.scored + rs.abstained == len(conn)
        assert rr["status"] != "active"
        probs = [
            r.p
            for r in await q(
                db,
                "SELECT probability AS p FROM ml_inferences WHERE model_id = :m "
                "AND outcome = 'scored'",
                m=REAL_MODEL,
            )
        ]
        real = {
            "status": rr["status"],
            "reason": rr["reason"],
            **{
                k: v
                for k, v in rs.as_dict().items()
                if k in ("scored", "abstained", "reasons", "seconds")
            },
        }
        real["above_operating"] = int(
            (
                await q(
                    db,
                    "SELECT count(*) AS n FROM ml_inferences WHERE model_id = :m "
                    "AND above_threshold",
                    m=REAL_MODEL,
                )
            )[0].n
        )
        real["max_probability"] = max(probs) if probs else None

    # ML never becomes a signal or an incident.
    assert (await q(db, "SELECT count(*) AS n FROM detection_signals"))[0].n == signals0
    assert (await q(db, "SELECT count(*) AS n FROM incidents"))[0].n == incidents0

    # Host baselines: one short capture is cold start for every host, never "anomalous".
    res = await anomaly.run(db, origin="lab_simulation")
    assert res["windows"] >= 1
    assert res["anomalous"] == 0
    assert res["insufficient_baseline"] + res["excluded_shared"] == res["windows"]

    # Authenticated API returns the persisted records with provenance and explanation.
    k = Kit(
        Settings().model_copy(
            update={
                "env": "test",
                "database_url": SecretStr(scratch_url),
                "cors_origins": (ORIGIN,),
                "session_cookie_secure": True,
                "ml_models_dir": models,
            }
        )
    )
    async with k.app.router.lifespan_context(k.app):
        try:
            admin = await k.login("admin")
            page = (
                await admin.get(
                    "/api/v1/ml/inferences",
                    params={"model_id": art["model_id"], "outcome": "scored", "limit": 5},
                )
            ).json()
            assert page["total"] == len(scored)
            d = (await admin.get(f"/api/v1/ml/inferences/{page['items'][0]['id']}")).json()
            assert d["origin"] == "lab_simulation"
            assert d["is_synthetic"]
            assert d["research_only"]
            assert d["explanation"]["top"]
            assert d["run_id"] == str(run_id)
            assert (await admin.get("/api/v1/ml/health")).json()[
                "operational_inference"
            ] == "disabled"
        finally:
            for cl in k.clients:
                await cl.aclose()
    print(
        "ML_E2E",
        json.dumps(
            {
                "engine_conn_flows": len(conn),
                "synthetic_model": s.as_dict(),
                "synthetic_infer_seconds": round(secs, 3),
                "real_model": real,
                "host_windows": res,
            },
            default=str,
        ),
    )
