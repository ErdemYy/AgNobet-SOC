"""Phase 5A trust core and local control plane against an isolated database."""

from __future__ import annotations

import asyncio
import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from pydantic import SecretStr, ValidationError
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from agnobet_api.auth_models import SensorRecord, User
from agnobet_api.config import Settings
from agnobet_api.db import AuditEventRecord
from agnobet_api.sensor_trust import TrustError, TrustStore, trust_state
from agnobet_api.sensor_trust_models import SensorCredential, SensorEnrollment
from agnobet_api.telemetry_models import AnalysisRun, NetworkObservation

from .conftest import UNREACHABLE, AuthKit

pytestmark = pytest.mark.integration
CERT = hashlib.sha256(b"non-sensitive-test-certificate-metadata").hexdigest()


async def identity(kit: AuthKit) -> tuple[TrustStore, UUID, UUID]:
    name, _ = await kit.user("admin")
    now = datetime.now(UTC)
    async with AsyncSession(kit.app.state.engine) as session, session.begin():
        actor = await session.scalar(select(User.id).where(User.username == name))
        assert actor
        sensor = SensorRecord(
            id=uuid4(),
            name=f"Trust-{uuid4().hex[:10]}",
            kind="zeek",
            mode="remote",
            enabled=True,
            analyst_visible=True,
            registered_at=now,
            updated_at=now,
        )
        session.add(sensor)
        return TrustStore(kit.app.state.engine), sensor.id, actor


async def ticket(kit: AuthKit) -> tuple[TrustStore, UUID, UUID, UUID, SecretStr]:
    store, sensor, actor = await identity(kit)
    enrollment = await store.prepare(sensor, actor, uuid4().hex * 2)
    await store.approve(sensor, enrollment, actor)
    token = await store.issue_ticket(sensor, enrollment, actor)
    return store, sensor, actor, enrollment, token


async def fingerprint(kit: AuthKit, enrollment: UUID) -> str:
    async with AsyncSession(kit.app.state.engine) as session:
        row = await session.get(SensorEnrollment, enrollment)
        assert row
        return row.certificate_sha256


async def test_token_hash_and_no_credential_in_audit(kit: AuthKit) -> None:
    store, sensor, actor, enrollment, token = await ticket(kit)
    raw = token.get_secret_value()
    assert raw not in repr(token)
    async with AsyncSession(kit.app.state.engine) as session:
        row = await session.get(SensorEnrollment, enrollment)
        assert row
        assert row.token_sha256 == hashlib.sha256(raw.encode()).hexdigest()
        audit = (
            await session.scalars(
                select(AuditEventRecord).where(AuditEventRecord.target_id == str(sensor))
            )
        ).all()
        assert len(audit) == 3
        assert all(raw not in str(r.details) for r in audit)
    with pytest.raises(TrustError):
        await store.issue_ticket(sensor, enrollment, actor)


async def test_single_use_concurrent_replay_and_restart(kit: AuthKit) -> None:
    store, sensor, _, enrollment, token = await ticket(kit)
    cert = await fingerprint(kit, enrollment)
    # Independent service instances simulate retries/restart; DB lock is authoritative.
    results = await asyncio.gather(
        store.redeem(sensor, enrollment, token, cert),
        TrustStore(store.engine).redeem(sensor, enrollment, token, cert),
        return_exceptions=True,
    )
    assert sum(isinstance(r, UUID) for r in results) == 1
    assert sum(isinstance(r, TrustError) for r in results) == 1
    async with AsyncSession(store.engine) as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(SensorCredential)
                .where(SensorCredential.sensor_id == sensor)
            )
            == 1
        )


@pytest.mark.parametrize(
    "case",
    [
        "unapproved",
        "expired",
        "revoked",
        "disabled",
        "wrong_sensor",
        "wrong_certificate",
        "non_ascii_certificate",
        "wrong_token",
    ],
)
async def test_enrollment_refusals(kit: AuthKit, case: str) -> None:
    store, sensor, actor = await identity(kit)
    enrollment = await store.prepare(sensor, actor, CERT)
    if case == "unapproved":
        with pytest.raises(TrustError):
            await store.issue_ticket(sensor, enrollment, actor)
        return
    await store.approve(sensor, enrollment, actor)
    token = await store.issue_ticket(sensor, enrollment, actor)
    if case == "revoked":
        await store.revoke(sensor, actor)
    elif case in {"expired", "disabled"}:
        async with AsyncSession(store.engine) as session, session.begin():
            if case == "disabled":
                row = await session.get(SensorRecord, sensor)
                assert row
                row.enabled = False
            else:
                request = await session.get(SensorEnrollment, enrollment)
                assert request
                request.created_at = datetime.now(UTC) - timedelta(hours=1)
                request.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    with pytest.raises(TrustError):
        await store.redeem(
            uuid4() if case == "wrong_sensor" else sensor,
            enrollment,
            SecretStr("x" * 43) if case == "wrong_token" else token,
            "Ğ" * 64
            if case == "non_ascii_certificate"
            else "f" * 64
            if case == "wrong_certificate"
            else CERT,
        )


async def test_rotation_revokes_old_binding_and_sensor_revocation(kit: AuthKit) -> None:
    cert = uuid4().hex * 2
    store, sensor, actor, enrollment, token = await ticket(kit)
    old = await store.redeem(sensor, enrollment, token, await fingerprint(kit, enrollment))
    second = await store.prepare(sensor, actor, cert)
    await store.approve(sensor, second, actor)
    token2 = await store.issue_ticket(sensor, second, actor)
    new = await store.redeem(sensor, second, token2, cert)
    async with AsyncSession(store.engine) as session:
        old_row, new_row = (
            await session.get(SensorCredential, old),
            await session.get(SensorCredential, new),
        )
        assert old_row
        assert old_row.revoked_at
        assert new_row
        assert new_row.revoked_at is None
    await store.revoke(sensor, actor)
    async with AsyncSession(store.engine) as session:
        assert (await session.get(SensorCredential, new)).revoked_at  # type: ignore[union-attr]
    with pytest.raises(TrustError):
        await store.redeem(sensor, second, token2, cert)


async def test_preparation_requires_current_admin_and_remote_sensor(kit: AuthKit) -> None:
    store, sensor, actor = await identity(kit)
    async with AsyncSession(store.engine) as session, session.begin():
        user = await session.get(User, actor)
        assert user
        user.is_active = False
    with pytest.raises(TrustError, match="forbidden"):
        await store.prepare(sensor, actor, CERT)


async def test_audit_failure_rolls_back_preparation(
    kit: AuthKit, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, sensor, actor = await identity(kit)

    async def fail(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("isolated-audit-failure")

    monkeypatch.setattr("agnobet_api.sensor_trust._audit", fail)
    with pytest.raises(RuntimeError):
        await store.prepare(sensor, actor, CERT)
    async with AsyncSession(store.engine) as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(SensorEnrollment)
                .where(SensorEnrollment.sensor_id == sensor)
            )
            == 0
        )


async def test_http_control_plane_scope_csrf_and_no_secrets(kit: AuthKit) -> None:
    admin, analyst = await kit.login("admin"), await kit.login("analyst")
    response = await admin.post(
        "/api/v1/admin/sensors",
        json={
            "name": f"Remote-{uuid4().hex[:8]}",
            "kind": "zeek",
            "mode": "remote",
            "analyst_visible": False,
        },
    )
    sensor = response.json()["id"]
    root = f"/api/v1/admin/sensors/{sensor}"
    assert (await analyst.get(f"/api/v1/sensors/{sensor}/operations")).status_code == 404
    assert (
        await analyst.post(root + "/enrollments", json={"certificate_sha256": CERT})
    ).status_code == 403
    csrf = admin.headers.pop("X-CSRF-Token")
    assert (
        await admin.post(root + "/enrollments", json={"certificate_sha256": CERT})
    ).status_code == 403
    admin.headers["X-CSRF-Token"] = csrf
    prepared = await admin.post(root + "/enrollments", json={"certificate_sha256": CERT})
    assert prepared.status_code == 201
    enrollment = prepared.json()["enrollment_id"]
    assert set(prepared.json()) == {"enrollment_id"}
    assert (
        await admin.post(root + "/enrollments/approve", json={"enrollment_id": enrollment})
    ).status_code == 204
    details = (await admin.get(f"/api/v1/sensors/{sensor}/operations")).json()
    assert details["trust_state"] == "approved"
    assert details["last_authenticated_heartbeat_at"] is None
    assert details["remote_ingestion_enabled"] is False
    assert "token" not in str(details)
    assert (await admin.post(root + "/credentials/revoke")).status_code == 204
    assert (await admin.get(f"/api/v1/sensors/{sensor}/operations")).json()[
        "trust_state"
    ] == "revoked"


async def test_nonloopback_and_analyst_operations_forbidden(kit: AuthKit) -> None:
    remote = await kit.login("admin", peer="203.0.113.5")
    assert (await remote.get("/api/v1/admin/operations")).status_code == 403
    analyst = await kit.login("analyst")
    assert (await analyst.get("/api/v1/admin/operations")).status_code == 403
    assert (await analyst.post("/api/v1/admin/operations/retention/preview")).status_code == 403


async def test_redis_outage_is_visible_no_fake_heartbeat(kit: AuthKit) -> None:
    admin = await kit.login("admin")
    original = kit.app.state.redis
    redis = Redis.from_url("redis://127.0.0.1:1/4", socket_connect_timeout=0.1)
    kit.app.state.redis = redis
    try:
        result = (await admin.get("/api/v1/admin/operations")).json()
        assert result["pipeline"]["stream"]["reachable"] is False
        assert result["remote_ingestion_enabled"] is False
    finally:
        kit.app.state.redis = original
        await redis.aclose()


async def test_database_outage_does_not_issue_a_ticket() -> None:
    engine = create_async_engine(
        "postgresql+asyncpg://u:p@127.0.0.1:1/unreachable", connect_args={"timeout": 0.1}
    )
    try:
        with pytest.raises((SQLAlchemyError, OSError)):
            await TrustStore(engine).issue_ticket(uuid4(), uuid4(), uuid4())
    finally:
        await engine.dispose()


async def test_retention_is_bounded_deterministic_and_keeps_records(kit: AuthKit) -> None:
    admin = await kit.login("admin")
    now, run_id = datetime.now(UTC) - timedelta(days=365), uuid4()
    async with AsyncSession(kit.app.state.engine) as session, session.begin():
        session.add(
            AnalysisRun(
                id=run_id,
                status="persisted",
                classification="lab_fixture",
                origin="lab_simulation",
                pcap_name="test.pcap",
                pcap_sha256="a" * 64,
                pcap_size_bytes=1,
                pcap_format="pcap",
                packet_count=1,
                started_at=now,
            )
        )
        await session.flush()
        session.add_all(
            [
                NetworkObservation(
                    id=uuid4(),
                    run_id=run_id,
                    schema_version="1.1",
                    kind="flow",
                    engine="zeek",
                    engine_version="9",
                    engine_event_type="conn",
                    log_file="conn.log",
                    line_number=i + 1,
                    record_sha256=f"{i:064x}",
                    observed_at=now,
                    ingested_at=now,
                    persisted_at=now,
                    sensor_id=uuid4(),
                    origin="lab_simulation",
                    is_synthetic=True,
                    producer="zeek-offline",
                    src_ip="10.0.0.1",
                    dst_ip="10.0.0.2",
                    transport="tcp",
                    attributes={},
                )
                for i in range(55)
            ]
        )
    one = (await admin.post("/api/v1/admin/operations/retention/preview")).json()
    two = (await admin.post("/api/v1/admin/operations/retention/preview")).json()
    assert len(one["candidates"]) == 50
    assert one["truncated"] is True
    assert one["candidates"] == two["candidates"]
    assert all(not row["eligible_for_deletion"] for row in one["candidates"])
    async with AsyncSession(kit.app.state.engine) as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(NetworkObservation)
                .where(NetworkObservation.run_id == run_id)
            )
            == 55
        )


@pytest.mark.parametrize("field", ["remote_ingestion_enabled", "destructive_cleanup_enabled"])
def test_dangerous_modes_cannot_be_enabled(field: str) -> None:
    data = UNREACHABLE.model_dump()
    data[field] = True
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **data)


def test_prepared_state_is_not_connection_or_activity() -> None:
    now = datetime.now(UTC)
    sensor = SensorRecord(id=uuid4(), mode="remote", enabled=True)
    credential = SensorCredential(id=uuid4(), expires_at=now + timedelta(hours=1))
    assert trust_state(sensor, None, credential, now) == "credential_prepared"
    assert trust_state(sensor, None, credential, now + timedelta(hours=2)) == "expired"


@pytest.mark.parametrize("field", ["remote_ingestion_enabled", "destructive_cleanup_enabled"])
def test_explicit_false_environment_is_supported(
    field: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = UNREACHABLE.model_dump()
    data.pop(field)
    monkeypatch.setenv("AGNOBET_" + field.upper(), "false")
    assert getattr(Settings(_env_file=None, **data), field) is False


@pytest.mark.parametrize(("ratio", "expected"), [(0.9, "near_budget"), (1.1, "over_budget")])
async def test_storage_threshold_reporting(
    kit: AuthKit, monkeypatch: pytest.MonkeyPatch, ratio: float, expected: str
) -> None:
    admin = await kit.login("admin")
    original = AsyncSession.scalar

    async def sampled_size(self: AsyncSession, statement: Any, *args: Any, **kwargs: Any) -> Any:
        if "pg_database_size" in str(statement):
            return int(kit.app.state.settings.storage_database_budget_bytes * ratio)
        return await original(self, statement, *args, **kwargs)

    monkeypatch.setattr(AsyncSession, "scalar", sampled_size)
    response = await admin.get("/api/v1/admin/operations")
    assert response.status_code == 200
    assert response.json()["storage_state"] == expected
    assert response.json()["cleanup_enabled"] is False
