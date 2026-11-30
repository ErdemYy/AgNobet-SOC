"""Authorization: deny by default, ADMIN vs ANALYST, escalation attempts, sensor
registry, telemetry protection, audit history, security headers."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.auth import PUBLIC_ROUTES
from agnobet_api.auth_models import SensorRecord, User
from agnobet_api.db import AuditEventRecord
from agnobet_api.main import create_app
from agnobet_api.sensor_ids import offline_sensor_id
from agnobet_api.telemetry_models import AnalysisRun, NetworkObservation

from .conftest import UNREACHABLE, AuthKit

pytestmark = pytest.mark.integration

TELEMETRY = [
    "/api/v1/telemetry/events",
    f"/api/v1/telemetry/events/{uuid4()}",
    "/api/v1/telemetry/runs",
    f"/api/v1/telemetry/runs/{uuid4()}",
    "/api/v1/telemetry/summary",
    "/api/v1/telemetry/health",
]
ADMIN_GETS = [
    "/api/v1/admin/users",
    "/api/v1/admin/audit",
    f"/api/v1/admin/users/{uuid4()}/sessions",
]


def _routes() -> set[tuple[str, str]]:
    """Every effective (method, path) of the app, from its OpenAPI model."""
    spec = create_app(UNREACHABLE).openapi()
    return {(m.upper(), path) for path, ops in spec["paths"].items() for m in ops}


async def test_every_non_public_route_requires_a_session(kit: AuthKit) -> None:
    """Deny by default: walks *all* registered routes, so a future endpoint that
    forgets its auth dependency fails this test."""
    anon = kit.client()
    checked = 0
    for method, path in sorted(_routes() - PUBLIC_ROUTES):
        url = path.replace("{event_id}", str(uuid4())).replace("{run_id}", str(uuid4()))
        url = url.replace("{sensor_id}", str(uuid4())).replace("{user_id}", str(uuid4()))
        r = await anon.request(method, url, json={})
        assert r.status_code == 401, (method, path, r.status_code, r.text)
        checked += 1
    assert checked >= 15


def test_public_routes_exist() -> None:
    assert PUBLIC_ROUTES.issubset(_routes())


@pytest.mark.parametrize("path", TELEMETRY)
async def test_telemetry_rejects_unauthenticated_localhost(kit: AuthKit, path: str) -> None:
    r = await kit.client().get(path)
    assert r.status_code == 401
    assert r.json() == {"error": "not_authenticated"}


@pytest.mark.parametrize("path", ADMIN_GETS)
async def test_analyst_cannot_use_admin_routes(kit: AuthKit, path: str) -> None:
    analyst = await kit.login("analyst")
    r = await analyst.get(path)
    assert r.status_code == 403
    assert r.json() == {"error": "forbidden"}


async def test_analyst_write_attempts_are_forbidden_and_audited(kit: AuthKit) -> None:
    analyst = await kit.login("analyst")
    me = (await analyst.get("/api/v1/auth/session")).json()["user"]
    attempts = [
        ("POST", "/api/v1/admin/users", {"username": "x-evil", "display_name": "x",
                                         "role": "admin", "password": kit.password()}),
        ("PATCH", f"/api/v1/admin/users/{me['id']}", {"role": "admin"}),
        ("POST", f"/api/v1/admin/users/{me['id']}/password", {"password": kit.password()}),
        ("POST", "/api/v1/admin/sensors", {"name": "rogue", "kind": "zeek", "mode": "remote"}),
        ("PATCH", f"/api/v1/admin/sensors/{uuid4()}", {"enabled": False}),
    ]  # fmt: skip
    for method, url, body in attempts:
        r = await analyst.request(method, url, json=body)
        assert r.status_code == 403, (url, r.text)
    # Still an analyst.
    assert (await analyst.get("/api/v1/auth/session")).json()["user"]["role"] == "analyst"
    async with AsyncSession(kit.app.state.engine) as s:
        denied = (
            await s.scalars(
                select(AuditEventRecord).where(
                    AuditEventRecord.action == "access.denied",
                    AuditEventRecord.actor_id == me["id"],
                )
            )
        ).all()
    assert len(denied) == len(attempts)


async def test_payload_cannot_smuggle_privileges(kit: AuthKit) -> None:
    admin = await kit.login("admin")
    name = f"smuggle-{uuid4().hex[:6]}"
    base = {"username": name, "display_name": "S", "role": "analyst", "password": kit.password()}
    for extra in ({"is_active": False}, {"password_hash": "$argon2id$x"}, {"id": str(uuid4())}):
        r = await admin.post("/api/v1/admin/users", json=base | extra)
        assert r.status_code == 422
    r = await admin.post("/api/v1/admin/users", json=base | {"role": "superuser"})
    assert r.status_code == 422
    uid = (await admin.post("/api/v1/admin/users", json=base)).json()["id"]
    for patch in ({"username": "renamed"}, {"password_hash": "x"}, {"role": "root"}):
        assert (await admin.patch(f"/api/v1/admin/users/{uid}", json=patch)).status_code == 422


# --------------------------------------------------------------------------- users


async def test_admin_user_lifecycle(kit: AuthKit) -> None:
    admin = await kit.login("admin")
    name = f"newbie-{uuid4().hex[:6]}"
    pw = kit.password()
    r = await admin.post(
        "/api/v1/admin/users",
        json={"username": name, "display_name": "New Analyst", "role": "analyst", "password": pw},
    )
    assert r.status_code == 201
    uid = r.json()["id"]
    assert (await admin.post("/api/v1/admin/users", json={
        "username": name, "display_name": "Dup", "role": "analyst", "password": kit.password(),
    })).json() == {"error": "username_taken"}  # fmt: skip

    user = kit.client()
    login = await user.post("/api/v1/auth/login", json={"username": name, "password": pw})
    assert login.status_code == 200
    assert (await user.get("/api/v1/admin/users")).status_code == 403

    # Promotion revokes existing sessions (they carried the old role).
    r = await admin.patch(f"/api/v1/admin/users/{uid}", json={"role": "admin"})
    assert r.status_code == 200
    assert r.json()["role"] == "admin"
    assert (await user.get("/api/v1/auth/session")).status_code == 401
    relog = await user.post("/api/v1/auth/login", json={"username": name, "password": pw})
    user.headers["X-CSRF-Token"] = relog.json()["csrf_token"]
    assert (await user.get("/api/v1/admin/users")).status_code == 200

    # Password reset revokes sessions; the old password stops working.
    new_pw = kit.password()
    r = await admin.post(f"/api/v1/admin/users/{uid}/password", json={"password": new_pw})
    assert r.status_code == 204
    assert (await user.get("/api/v1/auth/session")).status_code == 401
    fresh = kit.client(peer="127.0.20.1")
    assert (
        await fresh.post("/api/v1/auth/login", json={"username": name, "password": pw})
    ).status_code == 401
    assert (
        await fresh.post("/api/v1/auth/login", json={"username": name, "password": new_pw})
    ).status_code == 200

    # Deactivation ends access.
    assert (
        await admin.patch(f"/api/v1/admin/users/{uid}", json={"is_active": False})
    ).status_code == 200
    assert (await fresh.get("/api/v1/auth/session")).status_code == 401

    async with AsyncSession(kit.app.state.engine) as s:
        actions = set(
            (
                await s.scalars(
                    select(AuditEventRecord.action).where(AuditEventRecord.target_id == uid)
                )
            ).all()
        )
    assert {"user.create", "user.update", "user.password.reset", "auth.login"} <= actions


@pytest.mark.parametrize(
    ("password", "code"),
    [
        ("short", "password_too_short"),
        ("aaaaaaaaaaaaaaaa", "password_too_common"),
        ("password1234", "password_too_common"),
    ],
)
async def test_password_policy(kit: AuthKit, password: str, code: str) -> None:
    admin = await kit.login("admin")
    r = await admin.post(
        "/api/v1/admin/users",
        json={"username": f"weak-{uuid4().hex[:6]}", "display_name": "W", "role": "analyst",
              "password": password},
    )  # fmt: skip
    assert r.status_code == 422
    assert r.json() == {"error": code}


async def test_password_may_not_contain_username(kit: AuthKit) -> None:
    admin = await kit.login("admin")
    name = f"named-{uuid4().hex[:6]}"
    r = await admin.post(
        "/api/v1/admin/users",
        json={
            "username": name,
            "display_name": "N",
            "role": "analyst",
            "password": f"{name}-Long1",
        },
    )
    assert r.json() == {"error": "password_contains_username"}


async def test_last_admin_cannot_be_removed(kit: AuthKit) -> None:
    admin = await kit.login("admin")
    # Deactivate every other admin so this one is the last.
    users = (await admin.get("/api/v1/admin/users")).json()["items"]
    me = (await admin.get("/api/v1/auth/session")).json()["user"]["id"]
    async with AsyncSession(kit.app.state.engine) as s, s.begin():
        for u in users:
            if u["role"] == "admin" and u["id"] != me:
                row = await s.get(User, u["id"])
                assert row is not None
                row.is_active = False
    assert (await admin.patch(f"/api/v1/admin/users/{me}", json={"role": "analyst"})).json() == {
        "error": "last_admin"
    }
    assert (await admin.patch(f"/api/v1/admin/users/{me}", json={"is_active": False})).json() == {
        "error": "last_admin"
    }
    assert (await admin.get("/api/v1/auth/session")).json()["user"]["role"] == "admin"


# --------------------------------------------------------------------------- sensors


async def test_sensor_registry_admin_and_analyst(kit: AuthKit) -> None:
    admin = await kit.login("admin")
    analyst = await kit.login("analyst")
    r = await admin.post(
        "/api/v1/admin/sensors",
        json={"name": f"edge-{uuid4().hex[:6]}", "kind": "suricata", "mode": "remote",
              "hostname": "Sensor-01.Lab.Test", "network_scope": "10.20.0.0/16",
              "engine_version": "8.0.8", "config_version": "agnobet-suricata-config-v1",
              "analyst_visible": False},
    )  # fmt: skip
    assert r.status_code == 201, r.text
    hidden = r.json()
    assert hidden["status"] == "registered"
    assert hidden["status_reason"] == "no_ingestion_path"  # never shown as connected
    assert hidden["hostname"] == "sensor-01.lab.test"
    assert hidden["network_scope"] == "10.20.0.0/16"
    assert hidden["capabilities"] == ["lab_mtls", "lab_heartbeat", "lab_batch"]
    assert hidden["connection_state"] == "not_measured"
    assert hidden["trust_state"] == "unprepared"
    sid = hidden["id"]

    # Analysts cannot see hidden sensors: 404, not 403 (existence not revealed).
    assert (await analyst.get(f"/api/v1/sensors/{sid}")).status_code == 404
    assert sid not in {s["id"] for s in (await analyst.get("/api/v1/sensors")).json()["items"]}

    r = await admin.patch(f"/api/v1/admin/sensors/{sid}", json={"analyst_visible": True})
    assert r.status_code == 200
    seen = await analyst.get(f"/api/v1/sensors/{sid}")
    assert seen.status_code == 200
    assert seen.json()["status"] == "registered"

    r = await admin.patch(f"/api/v1/admin/sensors/{sid}", json={"enabled": False})
    assert r.json()["status"] == "disabled"
    for bad in ({"kind": "zeek"}, {"mode": "offline_pcap"}, {"id": str(uuid4())},
                {"network_scope": "10.20.0.1/16"}, {"name": "../../etc"}):  # fmt: skip
        assert (await admin.patch(f"/api/v1/admin/sensors/{sid}", json=bad)).status_code == 422


async def test_sensor_update_precondition_and_audit_share_registry_commit(kit: AuthKit) -> None:
    admin = await kit.login("admin")
    created = await admin.post(
        "/api/v1/admin/sensors",
        json={"name": f"Lab {uuid4().hex[:8]}", "kind": "zeek", "mode": "remote"},
    )
    assert created.status_code == 201
    sensor = created.json()
    path = f"/api/v1/admin/sensors/{sensor['id']}"
    assert (await admin.patch(path, json={"enabled": None})).status_code == 422
    requests = await asyncio.gather(
        *(
            admin.patch(
                path, json={"description": text, "expected_updated_at": sensor["updated_at"]}
            )
            for text in ("Lab update A", "Lab update B")
        )
    )
    assert sorted(response.status_code for response in requests) == [200, 409]
    committed = next(response.json() for response in requests if response.status_code == 200)
    assert next(response.json() for response in requests if response.status_code == 409) == {
        "error": "sensor_changed"
    }
    async with AsyncSession(kit.app.state.engine) as session:
        row = await session.get(SensorRecord, UUID(sensor["id"]))
        actions = await session.scalars(
            select(AuditEventRecord.action).where(AuditEventRecord.target_id == sensor["id"])
        )
        assert row is not None
        assert row.description == committed["description"]
        assert sorted(actions) == ["sensor.register", "sensor.update"]


async def test_offline_sensor_status_derives_from_real_evidence(kit: AuthKit) -> None:
    admin = await kit.login("admin")
    r = await admin.post(
        "/api/v1/admin/sensors",
        json={"name": "Local Zeek offline", "kind": "zeek", "mode": "offline_pcap"},
    )
    assert r.status_code == 201
    s = r.json()
    assert s["id"] == str(offline_sensor_id("zeek"))
    assert s["status"] == "registered"
    assert s["observation_count"] == 0
    assert s["capabilities"] == ["offline_pcap"]
    assert s["trust_state"] == "local_offline"
    # A second offline sensor for the same engine is a conflict.
    dup = await admin.post(
        "/api/v1/admin/sensors", json={"name": "Zeek again", "kind": "zeek", "mode": "offline_pcap"}
    )
    assert dup.json() == {"error": "sensor_conflict"}

    # Real evidence: persist one observation attributed to this sensor.
    run_id, now = uuid4(), datetime.now(UTC)
    async with AsyncSession(kit.app.state.engine) as db, db.begin():
        db.add(AnalysisRun(
            id=run_id, status="persisted", classification="lab_fixture", origin="lab_simulation",
            pcap_name="t.pcap", pcap_sha256="a" * 64, pcap_size_bytes=1, pcap_format="pcap",
            packet_count=1, started_at=now, engine_records={}, normalization={},
            zeek_status="succeeded",
        ))  # fmt: skip
        await db.flush()
        db.add(NetworkObservation(
            id=uuid4(), run_id=run_id, schema_version="1.1", kind="flow", engine="zeek",
            engine_version="9.0.1", engine_event_type="conn", log_file="conn.log",
            line_number=1, record_sha256="b" * 64, observed_at=now, ingested_at=now,
            sensor_id=offline_sensor_id("zeek"), origin="lab_simulation", is_synthetic=True,
            producer="zeek-offline", src_ip="10.0.0.1", dst_ip="10.0.0.2", transport="tcp",
            attributes={},
        ))  # fmt: skip
    s = (await admin.get(f"/api/v1/sensors/{s['id']}")).json()
    assert s["status"] == "active"
    assert s["observation_count"] == 1
    assert s["last_activity_at"] is not None

    # The newest analysis run reports a Zeek failure after that data → error.
    async with AsyncSession(kit.app.state.engine) as db, db.begin():
        db.add(AnalysisRun(
            id=uuid4(), status="failed", classification="lab_fixture", origin="lab_simulation",
            pcap_name="t2.pcap", pcap_sha256="c" * 64, pcap_size_bytes=1, pcap_format="pcap",
            packet_count=1, started_at=datetime.now(UTC), engine_records={}, normalization={},
            zeek_status="failed",
        ))  # fmt: skip
    s = (await admin.get(f"/api/v1/sensors/{s['id']}")).json()
    assert s["status"] == "error"
    assert s["status_reason"] == "last_analysis_engine_failed"


# --------------------------------------------------------------------------- telemetry scope


async def test_analyst_telemetry_scope_follows_sensor_visibility(kit: AuthKit) -> None:
    admin = await kit.login("admin")
    analyst = await kit.login("analyst")
    sur = offline_sensor_id("suricata")
    run_id, now = uuid4(), datetime.now(UTC)
    async with AsyncSession(kit.app.state.engine) as db, db.begin():
        db.add(AnalysisRun(
            id=run_id, status="persisted", classification="lab_fixture", origin="lab_simulation",
            pcap_name="s.pcap", pcap_sha256="d" * 64, pcap_size_bytes=1, pcap_format="pcap",
            packet_count=1, started_at=now, engine_records={}, normalization={},
        ))  # fmt: skip
        await db.flush()
        event_id = uuid4()
        db.add(NetworkObservation(
            id=event_id, run_id=run_id, schema_version="1.1", kind="ids_alert", engine="suricata",
            engine_version="8.0.8", engine_event_type="alert", log_file="eve.json",
            line_number=3, record_sha256="e" * 64, observed_at=now, ingested_at=now,
            sensor_id=sur, origin="lab_simulation", is_synthetic=True,
            producer="suricata-offline", src_ip="10.0.0.1", dst_ip="10.0.0.2", transport="tcp",
            attributes={},
        ))  # fmt: skip

    def ids(page: dict[str, list[dict[str, str]]]) -> set[str]:
        return {i["id"] for i in page["items"]}

    url = f"/api/v1/telemetry/events?run_id={run_id}"
    # Unregistered sensor: admins see it, analysts do not (deny by default).
    assert str(event_id) in ids((await admin.get(url)).json())
    assert not ids((await analyst.get(url)).json())
    assert (await analyst.get(f"/api/v1/telemetry/events/{event_id}")).status_code == 404

    r = await admin.post(
        "/api/v1/admin/sensors",
        json={"name": "Local Suricata offline", "kind": "suricata", "mode": "offline_pcap",
              "analyst_visible": True},
    )  # fmt: skip
    assert r.status_code == 201
    assert str(event_id) in ids((await analyst.get(url)).json())
    assert (await analyst.get(f"/api/v1/telemetry/events/{event_id}")).status_code == 200

    await admin.patch(f"/api/v1/admin/sensors/{sur}", json={"analyst_visible": False})
    assert not ids((await analyst.get(url)).json())


async def test_local_only_still_applies_to_authenticated_users(kit: AuthKit) -> None:
    remote = await kit.login("admin", peer="203.0.113.9")
    r = await remote.get("/api/v1/telemetry/summary")
    assert r.status_code == 403
    assert r.json() == {"error": "local_access_only"}


@pytest.mark.parametrize(
    ("query", "error"),
    [
        ("cursor=@@@", "invalid_cursor"),
        ("since=2026-02-01T00:00:00Z&until=2026-01-01T00:00:00Z", "invalid_time_range"),
        ("engine=snort", "validation_error"),
        ("limit=1000", "validation_error"),
        ("ip=not-an-ip", "validation_error"),
        ("since=2026-01-01T00:00:00", "validation_error"),
    ],
)
async def test_telemetry_query_validation(kit: AuthKit, query: str, error: str) -> None:
    analyst = await kit.login("analyst")
    r = await analyst.get(f"/api/v1/telemetry/events?{query}")
    assert r.status_code == 422
    assert r.json()["error"] == error


# --------------------------------------------------------------------------- audit + headers


async def test_audit_history_is_admin_only_and_filterable(kit: AuthKit) -> None:
    admin = await kit.login("admin")
    page = (await admin.get("/api/v1/admin/audit?action=auth&limit=5")).json()
    assert page["items"]
    assert all(i["action"].startswith("auth.") for i in page["items"])
    assert page["total"] >= len(page["items"])
    times = [i["occurred_at"] for i in page["items"]]
    assert times == sorted(times, reverse=True)
    assert (await admin.get("/api/v1/admin/audit?action=DROP%20TABLE")).status_code == 422


async def test_security_headers_on_api(kit: AuthKit) -> None:
    analyst = await kit.login("analyst")
    r = await analyst.get("/api/v1/telemetry/summary")
    assert r.headers["content-security-policy"].startswith("default-src 'none'")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "access-control-allow-credentials" not in r.headers
