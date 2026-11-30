"""ML API on a throw-away database with a real (synthetic-data) trained model:
session/RBAC/CSRF gates, sensor scope of inferences and host anomalies, no
artifact path disclosure, and the activation gates (refusal codes, optimistic
locking, artifact integrity, one active model per kind, audit)."""

from __future__ import annotations

import json
import secrets
import shutil
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.auth import hash_password
from agnobet_api.auth_models import SensorRecord, User
from agnobet_api.config import Settings
from agnobet_api.main import create_app
from agnobet_api.sensor_ids import offline_sensor_id
from agnobet_correlator.labdata import LabRun, persist
from agnobet_ml import anomaly, drift, infer, registry, train

from .synth import trained_artifact

pytestmark = pytest.mark.integration
B = "/api/v1/ml"
ORIGIN = "http://127.0.0.1:3000"
HIDDEN = UUID("00000000-0000-4000-8000-00000000a1df")
PERMISSIVE_GATES = {
    "min_test_pr_auc": 0.0,
    "min_test_recall_at_operating": 0.0,
    "max_test_fpr_at_operating": 1.0,
    "parity_min_agreement": 0.99,
}


def attrs(op: int, rp: int, state: str = "SF") -> dict[str, Any]:
    return {
        "conn.orig_pkts": op,
        "conn.resp_pkts": rp,
        "conn.orig_ip_bytes": 100 * op,
        "conn.resp_ip_bytes": 300 * rp,
        "conn.duration": 0.3,
        "conn.conn_state": state,
        "conn.service": "http",
    }


@pytest.fixture(scope="module")
async def env(scratch_url: str, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """Two registered models (one validated, one experimental), inferences and
    host windows on a visible and a hidden sensor."""
    from sqlalchemy.ext.asyncio import create_async_engine

    root = tmp_path_factory.mktemp("mlapi")
    art = trained_artifact(root / "a", f"flow-api-{uuid4().hex[:6]}")
    models = art["models"]
    other = trained_artifact(root / "b", f"flow-api-x-{uuid4().hex[:6]}")
    shutil.copytree(other["models"] / other["model_id"], models / other["model_id"])
    db = create_async_engine(scratch_url)
    now = datetime.now(UTC)
    async with AsyncSession(db) as s, s.begin():
        for sid, visible in ((offline_sensor_id("zeek"), True), (HIDDEN, False)):
            if await s.get(SensorRecord, sid) is None:
                s.add(
                    SensorRecord(
                        id=sid,
                        name=f"zeek-{sid.hex[:6]}",
                        kind="zeek",
                        mode="offline_pcap" if visible else "remote",
                        enabled=True,
                        analyst_visible=visible,
                        registered_at=now,
                    )
                )
    cfg, _ = train.load_cfg()
    async with db.begin() as c:
        await registry.register(
            c,
            art["model_id"],
            name="api",
            parity={"status": "by_construction"},
            gates_cfg=PERMISSIVE_GATES,
            root=models,
        )
        await registry.register(
            c,
            other["model_id"],
            name="api-x",
            parity={"status": "failed"},
            gates_cfg=cfg["gates"],
            root=models,
        )
    vis, hid = LabRun(f"mlapi-v-{uuid4().hex[:6]}"), LabRun(f"mlapi-h-{uuid4().hex[:6]}")
    for i in range(20):
        vis.observation("10.95.0.1", "10.95.1.1", at=i * 60, dport=80, attrs=attrs(4, 4))
        hid.observation("10.96.0.1", "10.96.1.1", at=i * 60, dport=80, attrs=attrs(4, 4))
    vis.observation("10.95.0.1", "10.95.1.1", at=5000, attrs={"conn.orig_pkts": 3})  # abstains
    for o in hid.observations:
        o["sensor_id"] = HIDDEN
    await persist(db, vis)
    await persist(db, hid)
    await infer.run(db, art["model_id"], root=models)
    await drift.run(
        db,
        art["model_id"],
        origin="lab_simulation",
        report_reference=art["report"]["reference"],
        min_rows=10,
    )
    await anomaly.run(db, origin="lab_simulation")
    async with db.connect() as c:
        hidden_inf = await c.scalar(
            text("SELECT id FROM ml_inferences WHERE sensor_id = :s AND model_id = :m LIMIT 1"),
            {"s": HIDDEN, "m": art["model_id"]},
        )
        visible_inf = await c.scalar(
            text("SELECT id FROM ml_inferences WHERE run_id = :r AND outcome = 'scored' LIMIT 1"),
            {"r": vis.id},
        )
    await db.dispose()
    return {
        "url": scratch_url,
        "models": models,
        "mid": art["model_id"],
        "xid": other["model_id"],
        "hidden_inf": hidden_inf,
        "visible_inf": visible_inf,
        "vis_run": vis.id,
        "hid_run": hid.id,
    }


class Kit:
    def __init__(self, settings: Settings) -> None:
        self.app = create_app(settings)
        self.clients: list[AsyncClient] = []

    def client(self, csrf_origin: bool = True) -> AsyncClient:
        c = AsyncClient(
            transport=ASGITransport(app=self.app, client=("127.0.0.1", 50000)),
            base_url="https://127.0.0.1",
            headers={"Origin": ORIGIN} if csrf_origin else {},
        )
        self.clients.append(c)
        return c

    async def login(self, role: str) -> AsyncClient:
        name, pw = f"{role}-{uuid4().hex[:10]}", "Pw-" + secrets.token_urlsafe(18)
        now = datetime.now(UTC)
        async with AsyncSession(self.app.state.engine) as s, s.begin():
            s.add(
                User(
                    id=uuid4(),
                    username=name,
                    display_name=name,
                    role=role,
                    password_hash=hash_password(pw),
                    is_active=True,
                    created_at=now,
                    updated_at=now,
                    password_changed_at=now,
                )
            )
        c = self.client()
        r = await c.post("/api/v1/auth/login", json={"username": name, "password": pw})
        assert r.status_code == 200, r.text
        c.headers["X-CSRF-Token"] = r.json()["csrf_token"]
        return c


@pytest.fixture
async def kit(env: dict[str, Any]) -> AsyncIterator[Kit]:
    live = Settings()
    k = Kit(
        live.model_copy(
            update={
                "env": "test",
                "database_url": SecretStr(env["url"]),
                "cors_origins": (ORIGIN,),
                "session_cookie_secure": True,
                "ml_models_dir": env["models"],
            }
        )
    )
    async with k.app.router.lifespan_context(k.app):
        yield k
        for c in k.clients:
            await c.aclose()


async def test_every_route_requires_a_session(kit: Kit, env: dict[str, Any]) -> None:
    anon = kit.client()
    for path in (
        "/health",
        "/models",
        f"/models/{env['mid']}",
        "/evaluations",
        "/inferences",
        f"/inferences/{uuid4()}",
        "/drift",
        "/anomalies",
    ):
        assert (await anon.get(B + path)).status_code == 401, path
    body = {"reason": "test", "expected_version": 1}
    for action in ("activate", "retire"):
        assert (await anon.post(f"{B}/models/{env['mid']}/{action}", json=body)).status_code in (
            401,
            403,
        )


async def test_reads_and_no_artifact_path_disclosure(kit: Kit, env: dict[str, Any]) -> None:
    c = await kit.login("analyst")
    h = (await c.get(f"{B}/health")).json()
    assert h["operational_inference"] == "disabled"
    assert h["active_model"] is None
    assert h["signals_from_ml"] == "not_implemented"
    assert set(h["limitations"]) == {"en", "tr"}
    items = {m["id"]: m for m in (await c.get(f"{B}/models")).json()["items"]}
    assert items[env["mid"]]["status"] == "validated"
    assert items[env["mid"]]["research_only"]
    assert items[env["xid"]]["status"] == "experimental"
    r = await c.get(f"{B}/models/{env['mid']}")
    assert r.status_code == 200
    d = r.json()
    assert "runtime_evaluation_missing" in d["activation_blockers"]
    assert "artifact_integrity_failed" not in d["activation_blockers"]
    assert d["artifact_verified"] is True
    assert d["has_visible_inferences"] is True
    assert set(d["artifact_files"]) == {"model.txt", "calibration.json", "report.json"}
    for leak in (str(env["models"]), env["models"].as_posix(), "model_str", "tree\n"):
        assert leak not in r.text
    x = (await c.get(f"{B}/models/{env['xid']}")).json()
    assert {"model_not_validated", "parity_not_verified"} <= set(x["activation_blockers"])
    assert (await c.get(f"{B}/models/no-such-model")).status_code == 404
    assert (await c.get(f"{B}/models/{'a' * 65}")).status_code == 404
    ev = (await c.get(f"{B}/evaluations", params={"model_id": env["mid"]})).json()["items"]
    assert {"valid", "calib", "test", "baselines"} <= {e["split"] for e in ev}
    test = next(e for e in ev if e["split"] == "test")["metrics"]
    assert set(test["at"]["operating"]["confusion"]) == {"tp", "fp", "fn", "tn"}
    assert (await c.get(f"{B}/evaluations", params={"model_id": "BAD ID"})).status_code == 422
    dr = (await c.get(f"{B}/drift", params={"model_id": env["mid"]})).json()
    assert dr["items"]
    assert dr["overall"] in ("stable", "warning", "alert", "insufficient_data")


async def test_inference_and_anomaly_sensor_scope(kit: Kit, env: dict[str, Any]) -> None:
    analyst, admin = await kit.login("analyst"), await kit.login("admin")
    q = {"model_id": env["mid"], "limit": 100}
    a_rows = (await analyst.get(f"{B}/inferences", params=q)).json()["items"]
    adm = (await admin.get(f"{B}/inferences", params=q)).json()
    assert a_rows
    assert all(r["sensor_id"] != str(HIDDEN) for r in a_rows)
    assert any(r["sensor_id"] == str(HIDDEN) for r in adm["items"])
    assert {r["run_id"] for r in a_rows} >= {str(env["vis_run"])}
    assert str(env["hid_run"]) not in {r["run_id"] for r in a_rows}
    assert (await analyst.get(f"{B}/inferences/{env['hidden_inf']}")).status_code == 404
    assert (await admin.get(f"{B}/inferences/{env['hidden_inf']}")).status_code == 200
    det = (await analyst.get(f"{B}/inferences/{env['visible_inf']}")).json()
    assert det["research_only"]
    assert det["outcome"] == "scored"
    assert det["explanation"]["method"] == "treeshap_pred_contrib"
    assert det["explanation"]["top"]
    assert det["model_version"]
    assert det["observation_linked"] is True
    assert det["explanation"]["space"] == "raw_margin"
    related = (
        await analyst.get(f"{B}/inferences", params={"observation_id": det["observation_id"]})
    ).json()
    assert {item["id"] for item in related["items"]} == {str(env["visible_inf"])}
    hidden = (await admin.get(f"{B}/inferences/{env['hidden_inf']}")).json()
    unseen = (
        await analyst.get(f"{B}/inferences", params={"observation_id": hidden["observation_id"]})
    ).json()
    assert unseen["total"] == 0
    health = (await analyst.get(f"{B}/health")).json()
    assert health["explained_rows"] == sum(row["outcome"] == "scored" for row in a_rows)
    assert health["last_anomaly_at"] is not None
    ab = (await analyst.get(f"{B}/inferences", params=q | {"outcome": "abstained"})).json()
    assert ab["total"] >= 1
    assert all(r["probability"] is None for r in ab["items"])
    bad = await analyst.get(
        f"{B}/inferences", params={"since": "2026-01-02T00:00:00Z", "until": "2026-01-01T00:00:00Z"}
    )
    assert bad.status_code == 422
    assert (await analyst.get(f"{B}/inferences", params={"limit": 101})).status_code == 422
    an_a = (await analyst.get(f"{B}/anomalies", params={"limit": 100})).json()["items"]
    an_x = (await admin.get(f"{B}/anomalies", params={"limit": 100})).json()["items"]
    assert not any(r["host"] == "10.96.0.1" for r in an_a)
    assert any(r["host"] == "10.96.0.1" for r in an_x)
    assert any(r["host"] == "10.95.0.1" for r in an_a)
    normal = (await analyst.get(f"{B}/anomalies", params={"anomalous": "false"})).json()
    assert all(row["status"] == "scored" for row in normal["items"])


async def _version(c: AsyncClient, mid: str) -> int:
    return int((await c.get(f"{B}/models/{mid}")).json()["version_lock"])


async def _audit(db: AsyncEngine, action: str, target: str) -> list[str]:
    async with db.connect() as c:
        return list(
            (
                await c.execute(
                    text(
                        "SELECT outcome FROM audit_events WHERE action = :a AND target_id = :t "
                        "ORDER BY occurred_at"
                    ),
                    {"a": action, "t": target},
                )
            ).scalars()
        )


async def test_activation_gates_rbac_csrf_and_audit(kit: Kit, env: dict[str, Any]) -> None:
    analyst, admin = await kit.login("analyst"), await kit.login("admin")
    mid, xid = env["mid"], env["xid"]
    url = f"{B}/models/{mid}/activate"
    v = await _version(admin, mid)
    body = {"reason": "integration test", "expected_version": v}
    assert (await analyst.post(url, json=body)).status_code == 403
    no_csrf = kit.client()
    no_csrf.cookies = admin.cookies
    assert (await no_csrf.post(url, json=body)).status_code == 403
    assert (await admin.post(url, json={"reason": "x", "expected_version": v})).status_code == 422
    r = await admin.post(url, json=body)  # no runtime evaluation → refused
    assert r.status_code == 409
    assert r.json()["error"] == "activation_refused"
    r = await admin.post(url, json=body | {"expected_version": v + 7})
    assert r.status_code == 409
    assert r.json()["error"] == "model_conflict"
    r = await admin.post(
        f"{B}/models/{xid}/activate",
        json={"reason": "integration test", "expected_version": await _version(admin, xid)},
    )
    assert r.status_code == 409
    assert r.json()["error"] == "activation_refused"
    engine = kit.app.state.engine
    assert (await _audit(engine, "ml.model.activate", mid))[-2:] == ["failure", "failure"]

    # Test-only: simulate the (not yet implemented) passed runtime evaluation.
    async with engine.begin() as c:
        await c.execute(
            text("UPDATE ml_models SET runtime_evaluation = CAST(:r AS jsonb) WHERE id = :m"),
            {"r": json.dumps({"passed": True, "note": "test fixture"}), "m": mid},
        )
    # A tampered artifact still blocks activation.
    cal = Path(env["models"]) / mid / "calibration.json"
    original = cal.read_bytes()
    cal.write_bytes(original + b" ")
    try:
        d = (await admin.get(f"{B}/models/{mid}")).json()
        assert d["activation_blockers"] == ["artifact_integrity_failed"]
        r = await admin.post(url, json=body)
        assert r.status_code == 409
        assert r.json()["error"] == "activation_refused"
    finally:
        cal.write_bytes(original)
    assert (await admin.get(f"{B}/models/{mid}")).json()["activation_blockers"] == []
    r = await admin.post(url, json=body)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "active"
    assert r.json()["version_lock"] == v + 1
    h = (await analyst.get(f"{B}/health")).json()
    assert h["active_model"] == mid
    assert h["operational_inference"] == "enabled"
    assert (await admin.post(url, json=body | {"expected_version": v + 1})).json()[
        "error"
    ] == "invalid_transition"
    retire = f"{B}/models/{mid}/retire"
    assert (await analyst.post(retire, json=body | {"expected_version": v + 1})).status_code == 403
    r = await admin.post(retire, json={"reason": "end of test", "expected_version": v + 1})
    assert r.status_code == 200
    assert r.json()["status"] == "retired"
    r = await admin.post(retire, json={"reason": "end of test", "expected_version": v + 2})
    assert r.status_code == 409
    assert r.json()["error"] == "invalid_transition"
    async with engine.connect() as c:
        row = (
            await c.execute(
                text("SELECT status, research_only FROM ml_models WHERE id = :m"), {"m": mid}
            )
        ).one()
        acts = list(
            (
                await c.execute(
                    text(
                        "SELECT action FROM ml_model_events WHERE model_id = :m "
                        "AND actor_type = 'user' ORDER BY id"
                    ),
                    {"m": mid},
                )
            ).scalars()
        )
    assert (row.status, row.research_only) == ("retired", True)
    assert acts == ["activate", "retire"]
    assert (await _audit(engine, "ml.model.activate", mid))[-2:] == ["success", "failure"]
    assert (await _audit(engine, "ml.model.retire", mid))[-2:] == ["success", "failure"]
