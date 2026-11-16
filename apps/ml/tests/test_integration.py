"""ML integration on a throw-away database: registration, bounded idempotent
shadow inference with abstention, refusal paths, drift persistence, host
baselines with scopes — and that ML never writes signals or incidents."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_correlator.labdata import LabRun, persist
from agnobet_ml import anomaly, drift, infer, registry, train

from .synth import trained_artifact

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def art(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    return trained_artifact(tmp_path_factory.mktemp("mlint"), f"flow-it-{uuid4().hex[:6]}")


def conn_attrs(
    op: int,
    rp: int,
    ob: int,
    rb: int,
    dur: float | None = 0.4,
    state: str = "SF",
    service: str = "http",
) -> dict[str, Any]:
    a: dict[str, Any] = {
        "conn.orig_pkts": op,
        "conn.resp_pkts": rp,
        "conn.orig_ip_bytes": ob,
        "conn.resp_ip_bytes": rb,
        "conn.conn_state": state,
        "conn.service": service,
    }
    if dur is not None:
        a["conn.duration"] = dur
    return a


async def scalar(db: AsyncEngine, sql: str, **p: Any) -> Any:
    async with db.connect() as c:
        return await c.scalar(text(sql), p)


PERMISSIVE_GATES = {
    "min_test_pr_auc": 0.0,
    "min_test_recall_at_operating": 0.0,
    "max_test_fpr_at_operating": 1.0,
    "parity_min_agreement": 0.99,
}
"""Test-only gate values: they exercise the ``validated`` path of the registry
on a deliberately noisy synthetic model. Production gates live in the config."""


async def register(
    db: AsyncEngine,
    art: dict[str, Any],
    parity: dict[str, Any],
    gates: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg, _ = train.load_cfg()
    async with db.begin() as conn:
        return await registry.register(
            conn,
            art["model_id"],
            name="test",
            parity=parity,
            gates_cfg=gates or cfg["gates"],
            root=art["models"],
        )


async def test_registration_inference_and_refusals(
    db: AsyncEngine, art: dict[str, Any], tmp_path: Path
) -> None:
    # Production gates: the status follows the gate evaluation exactly.
    res = await register(db, art, {"status": "failed"})
    assert res["status"] == "experimental"
    assert "feature_parity" in res["reason"]
    res = await register(db, art, {"status": "by_construction"})
    failed = [k for k, v in res["gates"]["checks"].items() if not v["pass"]]
    assert res["status"] == ("validated" if not failed else "experimental")
    assert "feature_parity" not in failed
    # Gates satisfied (test values) → validated, but still research-only and never active.
    res = await register(db, art, {"status": "by_construction"}, PERMISSIVE_GATES)
    assert res["status"] == "validated"
    assert res["reason"] is None
    mid = art["model_id"]
    async with db.connect() as c:
        row = (
            await c.execute(
                text(
                    "SELECT status, research_only, version_lock, activated_at "
                    "FROM ml_models WHERE id = :m"
                ),
                {"m": mid},
            )
        ).one()
    assert (row.status, row.research_only, row.version_lock, row.activated_at) == (
        "validated",
        True,
        3,
        None,
    )
    assert await scalar(db, "SELECT count(*) FROM ml_model_events WHERE model_id = :m", m=mid) == 3
    assert await scalar(db, "SELECT count(*) FROM ml_evaluations WHERE model_id = :m", m=mid) >= 3
    with pytest.raises(Exception, match="append-only"):
        async with db.begin() as c:
            await c.execute(text("DELETE FROM ml_model_events WHERE model_id = :m"), {"m": mid})

    run = LabRun(f"ml-it-{uuid4().hex[:6]}")
    for i in range(30):
        run.observation(
            f"10.80.0.{i % 5}",
            "10.80.1.1",
            at=i,
            dport=80,
            attrs=conn_attrs(4 + i % 3, 4, 400 + i, 1200 + i),
        )
    run.observation(
        "10.80.0.9", "10.80.1.1", at=40, attrs={"conn.orig_pkts": 3}
    )  # missing counters
    run.observation("10.80.0.9", "10.80.1.1", at=41, attrs=conn_attrs(10**9, 0, 10**12, 0))  # OOD
    run.observation("10.80.0.9", "10.80.1.1", at=42, kind="dns", engine="zeek")  # not a flow
    await persist(db, run)
    signals0 = await scalar(db, "SELECT count(*) FROM detection_signals")
    incidents0 = await scalar(db, "SELECT count(*) FROM incidents")

    s1 = await infer.run(db, mid, batch=7, root=art["models"])
    assert (s1.scored, s1.abstained, s1.research_only) == (30, 2, True)
    assert s1.reasons == {"missing_required": 1, "out_of_distribution": 1}
    assert s1.batches == 5
    s2 = await infer.run(db, mid, root=art["models"])
    assert s2.scored == s2.abstained == 0  # idempotent: one row per (model, observation)
    rows = await scalar(
        db,
        "SELECT count(*) FROM ml_inferences WHERE model_id = :m AND run_id = :r",
        m=mid,
        r=run.id,
    )
    assert rows == 32
    bad = await scalar(
        db,
        "SELECT count(*) FROM ml_inferences WHERE outcome = 'scored' AND "
        "(probability IS NULL OR explanation IS NULL OR NOT research_only "
        "OR NOT is_synthetic)",
    )
    assert bad == 0
    assert await scalar(db, "SELECT count(*) FROM detection_signals") == signals0
    assert await scalar(db, "SELECT count(*) FROM incidents") == incidents0

    # Bounded: max_rows caps work per call.
    more = LabRun(f"ml-it-b-{uuid4().hex[:6]}")
    for i in range(12):
        more.observation("10.81.0.1", "10.81.1.1", at=i, attrs=conn_attrs(5, 5, 500, 900))
    await persist(db, more)
    s3 = await infer.run(db, mid, max_rows=5, root=art["models"])
    assert (s3.scored, s3.stopped) == (5, "max_rows")

    # Tampered artifact → refused before any scoring.
    tampered = tmp_path / "models"
    shutil.copytree(art["models"], tampered)
    (tampered / mid / "calibration.json").write_text(
        json.dumps({"method": "sigmoid", "params": {"a": 1, "b": 9}})
    )
    with pytest.raises(infer.InferenceRefused, match="checksum_mismatch"):
        await infer.run(db, mid, root=tampered)
    with pytest.raises(infer.InferenceRefused, match="model_not_found"):
        await infer.run(db, "no-such-model", root=art["models"])
    async with db.begin() as c:
        await c.execute(text("UPDATE ml_models SET status = 'retired' WHERE id = :m"), {"m": mid})
    with pytest.raises(infer.InferenceRefused, match="model_retired"):
        await infer.run(db, mid, root=art["models"])
    async with db.begin() as c:
        await c.execute(text("UPDATE ml_models SET status = 'validated' WHERE id = :m"), {"m": mid})

    # The database itself refuses an active model that is still research-only.
    with pytest.raises(Exception, match="ck_ml_model_active"):
        async with db.begin() as c:
            await c.execute(
                text("UPDATE ml_models SET status = 'active' WHERE id = :m"), {"m": mid}
            )

    # Drift is persisted per origin and window.
    out = await drift.run(
        db, mid, origin="lab_simulation", report_reference=art["report"]["reference"], min_rows=10
    )
    assert out["rows"] >= 30
    assert out["overall"] in ("stable", "warning", "alert")
    n = await scalar(db, "SELECT count(*) FROM ml_drift WHERE model_id = :m", m=mid)
    assert n == len(out["metrics"])
    none = await drift.run(
        db, mid, origin="live_capture", report_reference=art["report"]["reference"]
    )
    assert none["rows"] == 0
    assert none["overall"] == "insufficient_data"


async def test_host_baseline_scopes_cold_start_and_spike(db: AsyncEngine) -> None:
    cfg = anomaly.load_cfg() | {"shared_hosts": ["10.90.9.0/24"]}
    run = LabRun(f"ml-host-{uuid4().hex[:6]}")
    hours = cfg["min_history"] + 2
    for h in range(hours):
        n = 6 if h < hours - 1 else 120  # last hour: a burst of failed connections
        for k in range(n):
            state = "SF" if h < hours - 1 else "S0"
            run.observation(
                "10.90.0.5",
                f"10.90.1.{k % 4}",
                at=h * 3600 + k,
                dport=80 + (k if h == hours - 1 else 0),
                attrs=conn_attrs(4, 4, 400, 900, state=state),
            )
        run.observation("10.90.9.1", "10.90.1.1", at=h * 3600 + 5, attrs=conn_attrs(4, 4, 400, 900))
    run.observation("10.90.0.6", "10.90.1.1", at=10, attrs=conn_attrs(4, 4, 400, 900))
    await persist(db, run)
    res = await anomaly.run(db, origin="lab_simulation", cfg=cfg)
    assert res["windows"] >= 2 * hours + 1
    async with db.connect() as c:
        fetched = (
            await c.execute(
                text(
                    "SELECT host(host) AS host, window_start, status, anomalous, history_windows, "
                    "deviations, is_synthetic "
                    "FROM ml_host_anomalies WHERE host <<= '10.90.0.0/16'"
                )
            )
        ).all()
    rows = {(r.host, r.window_start): r for r in fetched}
    host5 = sorted((k[1], v) for k, v in rows.items() if k[0] == "10.90.0.5")
    statuses = [v.status for _, v in host5]
    assert statuses[: cfg["min_history"]] == ["insufficient_baseline"] * cfg["min_history"]
    last = host5[-1][1]
    assert last.status == "scored"
    assert last.anomalous is True
    assert last.is_synthetic is True
    assert {"flows", "failed_share"} <= set(last.deviations)
    assert not any(v.anomalous for _, v in host5[:-1])
    assert all(v.status == "excluded_shared" for k, v in rows.items() if k[0] == "10.90.9.1")
    assert [v.status for k, v in rows.items() if k[0] == "10.90.0.6"] == ["insufficient_baseline"]
    # Recomputation is idempotent (same windows, no duplicates).
    await anomaly.run(db, origin="lab_simulation", cfg=cfg)
    dup = await scalar(
        db,
        "SELECT count(*) - count(DISTINCT (scope, host, window_start, method)) "
        "FROM ml_host_anomalies",
    )
    assert dup == 0
    # Scope: lab traffic never shares a baseline with another origin.
    scopes = await scalar(
        db, "SELECT count(DISTINCT scope) FROM ml_host_windows WHERE host = '10.90.0.5'"
    )
    assert scopes == 1
