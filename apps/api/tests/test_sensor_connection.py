"""Real loopback OpenSSL handshakes and PostgreSQL identity transactions."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import aiohttp
import pytest
from aiohttp import web
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from agnobet_api.lab_pki import LaboratoryPKI
from agnobet_api.sensor_connection import connection_state, laboratory_application
from agnobet_api.sensor_connection_models import SensorHeartbeat
from agnobet_api.sensor_trust_models import SensorCredential

from .conftest import AuthKit
from .test_sensor_operations import identity

pytestmark = pytest.mark.integration


@pytest.fixture
def pki(tmp_path: Path) -> LaboratoryPKI:
    return LaboratoryPKI(tmp_path)


@pytest.fixture
async def endpoint(kit: AuthKit, pki: LaboratoryPKI) -> AsyncIterator[str]:
    app = laboratory_application(kit.app.state.engine, isolated_database_acknowledged=True)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0, ssl_context=pki.server_context)
    await site.start()
    port = runner.addresses[0][1]
    try:
        yield f"https://127.0.0.1:{port}"
    finally:
        await runner.cleanup()


async def enrolled(
    kit: AuthKit, pki: LaboratoryPKI, endpoint: str
) -> tuple[UUID, UUID, aiohttp.ClientSession]:
    store, sensor, actor = await identity(kit)
    cert, key, fingerprint = pki.leaf(sensor)
    eid = await store.prepare(sensor, actor, fingerprint)
    await store.approve(sensor, eid, actor)
    token = await store.issue_ticket(sensor, eid, actor)
    client = aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=pki.client(cert, key)))
    response = await client.post(
        endpoint + "/sensor/v1/enroll",
        json={
            "enrollment_id": str(eid),
            "token": token.get_secret_value(),
        },
    )
    assert response.status == 201
    await response.read()
    return sensor, actor, client


async def test_enrollment_heartbeat_and_closed_admission(
    kit: AuthKit, pki: LaboratoryPKI, endpoint: str
) -> None:
    sensor, _, client = await enrolled(kit, pki, endpoint)
    async with client:
        body = {"sensor_id": str(sensor), "sequence": 1, "sent_at": datetime.now(UTC).isoformat()}
        async with client.post(endpoint + "/sensor/v1/heartbeat", json=body) as response:
            assert response.status == 200
            assert "received_at" in await response.json()
        async with client.post(endpoint + "/sensor/v1/heartbeat", json=body) as response:
            assert response.status == 409
        async with client.post(endpoint + "/sensor/v1/batches", json={}) as response:
            assert response.status == 503
            assert (await response.json())["error"] == "durable_admission_not_enabled"
    async with AsyncSession(kit.app.state.engine) as session:
        evidence = await session.get(SensorHeartbeat, sensor)
        credential = await session.scalar(
            select(SensorCredential).where(SensorCredential.sensor_id == sensor)
        )
        assert credential
        assert credential.authenticated_at
        assert evidence
        assert connection_state(evidence, credential, datetime.now(UTC)) == "verified_recent"
        assert (
            connection_state(evidence, credential, datetime.now(UTC) + timedelta(seconds=91))
            == "stale"
        )


@pytest.mark.parametrize(
    "case",
    [
        "no_cert",
        "untrusted",
        "wrong_server_ca",
        "expired",
        "not_yet_valid",
        "missing_client_auth",
        "unenrolled",
        "wrong_sensor",
        "revoked",
        "forged_time",
        "extra_field",
    ],
)
async def test_connection_refusals(
    kit: AuthKit, pki: LaboratoryPKI, endpoint: str, tmp_path: Path, case: str
) -> None:
    sensor, actor, enrolled_client = await enrolled(kit, pki, endpoint)
    body = {"sensor_id": str(sensor), "sequence": 1, "sent_at": datetime.now(UTC).isoformat()}
    client = enrolled_client
    tls_cases = {
        "no_cert",
        "untrusted",
        "wrong_server_ca",
        "expired",
        "not_yet_valid",
        "missing_client_auth",
    }
    if case in tls_cases | {"unenrolled"}:
        await enrolled_client.close()
        if case == "no_cert":
            context = pki.client()
        else:
            issuer = pki
            if case == "untrusted":
                other = tmp_path / "other"
                other.mkdir()
                issuer = LaboratoryPKI(other)
            cert, key, _ = issuer.leaf(
                sensor,
                expired=case == "expired",
                not_yet_valid=case == "not_yet_valid",
                client_auth=case != "missing_client_auth",
            )
            context = pki.client(cert, key)
            if case == "wrong_server_ca":
                other = tmp_path / "wrong-server-trust"
                other.mkdir()
                context = LaboratoryPKI(other).client(cert, key)
        client = aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=context))
    elif case == "wrong_sensor":
        body["sensor_id"] = str(uuid4())
    elif case == "revoked":
        from agnobet_api.sensor_trust import TrustStore

        await TrustStore(kit.app.state.engine).revoke(sensor, actor)
    elif case == "forged_time":
        body["sent_at"] = (datetime.now(UTC) + timedelta(hours=1)).isoformat()
    else:
        body["trusted_origin"] = "real"
    async with client:
        if case in tls_cases:
            with pytest.raises(aiohttp.ClientError):
                async with client.post(endpoint + "/sensor/v1/heartbeat", json=body):
                    pytest.fail("invalid TLS identity reached HTTP")
        else:
            async with client.post(
                endpoint + "/sensor/v1/heartbeat",
                json=body,
                headers={"X-Client-Cert": "forged", "X-Sensor-ID": str(sensor)},
            ) as response:
                assert response.status == (422 if case in {"extra_field", "forged_time"} else 403)


def test_default_and_development_database_are_refused() -> None:
    engine = create_async_engine("postgresql+asyncpg://unused@127.0.0.1/agnobet")
    with pytest.raises(ValueError, match="isolated_laboratory"):
        laboratory_application(engine)
    with pytest.raises(ValueError, match="isolated_laboratory"):
        laboratory_application(engine, isolated_database_acknowledged=True)


async def test_never_connected_without_heartbeat() -> None:
    assert connection_state(None, None, datetime.now(UTC)) == "not_measured"


async def test_expired_ticket_over_actual_tls(
    kit: AuthKit, pki: LaboratoryPKI, endpoint: str
) -> None:
    from agnobet_api.sensor_trust_models import SensorEnrollment

    store, sensor, actor = await identity(kit)
    cert, key, fingerprint = pki.leaf(sensor)
    enrollment = await store.prepare(sensor, actor, fingerprint)
    await store.approve(sensor, enrollment, actor)
    token = await store.issue_ticket(sensor, enrollment, actor)
    async with AsyncSession(store.engine) as session, session.begin():
        row = await session.get(SensorEnrollment, enrollment)
        assert row
        row.created_at = datetime.now(UTC) - timedelta(hours=1)
        row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    async with (
        aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=pki.client(cert, key))) as client,
        client.post(
            endpoint + "/sensor/v1/enroll",
            json={"enrollment_id": str(enrollment), "token": token.get_secret_value()},
        ) as response,
    ):
        assert response.status == 403


async def test_verified_lineage_blocks_destructive_downgrade(
    kit: AuthKit, pki: LaboratoryPKI, endpoint: str
) -> None:
    from sqlalchemy import text

    from .conftest import _alembic

    _, _, client = await enrolled(kit, pki, endpoint)
    await client.close()
    with pytest.raises(RuntimeError, match="Refusing to discard TLS lineage"):
        _alembic(kit.settings.database_url.get_secret_value(), "downgrade", "0010")
    async with kit.app.state.engine.connect() as connection:
        assert await connection.scalar(text("SELECT version_num FROM alembic_version")) == "0011"


async def test_forwarded_headers_cannot_replace_actual_tls(
    kit: AuthKit, pki: LaboratoryPKI, endpoint: str
) -> None:
    sensor, _, secure = await enrolled(kit, pki, endpoint)
    await secure.close()
    runner = web.AppRunner(
        laboratory_application(kit.app.state.engine, isolated_database_acknowledged=True),
        access_log=None,
    )
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 0).start()
    try:
        async with (
            aiohttp.ClientSession() as client,
            client.post(
                f"http://127.0.0.1:{runner.addresses[0][1]}/sensor/v1/heartbeat",
                headers={"X-SSL-Client-Verify": "SUCCESS", "X-Sensor-ID": str(sensor)},
                json={
                    "sensor_id": str(sensor),
                    "sequence": 1,
                    "sent_at": datetime.now(UTC).isoformat(),
                },
            ) as response,
        ):
            assert response.status == 403
    finally:
        await runner.cleanup()


@pytest.mark.parametrize("changed", [False, True])
def test_temporary_secret_delivery_is_consumed_without_removing_changed_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, changed: bool
) -> None:
    from agnobet_ingest.sensor_lab_cli import consume_delivery_file, write_private

    root = tmp_path / "data/phase5b"
    root.mkdir(parents=True)
    LaboratoryPKI(root)
    monkeypatch.setattr("agnobet_ingest.sensor_lab_cli.REPO_ROOT", tmp_path)
    path = root / "delivery.json"
    write_private(path, {"enrollment_id": str(uuid4()), "token": "non-sensitive-consumption-test"})
    original = path.read_bytes()
    if changed:
        path.write_bytes(b"changed-file-must-stay")
        with pytest.raises(ValueError, match="not_removed"):
            consume_delivery_file(path, original)
        assert path.exists()
    else:
        consume_delivery_file(path, original)
        assert not path.exists()


async def test_runtime_engine_refuses_operator_identity(kit: AuthKit) -> None:
    from sqlalchemy.exc import OperationalError

    from agnobet_api.db import create_engine

    engine = create_engine(kit.settings.model_copy(update={"env": "development"}))
    try:
        with pytest.raises(OperationalError, match="runtime_privileged_role_refused"):
            async with engine.connect():
                pytest.fail("operator identity reached runtime")
    finally:
        await engine.dispose()


async def test_actual_tls_enrollment_race_and_rotation(
    kit: AuthKit, pki: LaboratoryPKI, endpoint: str
) -> None:
    store, sensor, actor = await identity(kit)
    old_cert, old_key, fingerprint = pki.leaf(sensor)
    enrollment = await store.prepare(sensor, actor, fingerprint)
    await store.approve(sensor, enrollment, actor)
    token = await store.issue_ticket(sensor, enrollment, actor)
    async with aiohttp.ClientSession(
        connector=aiohttp.TCPConnector(ssl=pki.client(old_cert, old_key))
    ) as old:

        async def redeem() -> int:
            async with old.post(
                endpoint + "/sensor/v1/enroll",
                json={
                    "enrollment_id": str(enrollment),
                    "token": token.get_secret_value(),
                },
            ) as response:
                await response.read()
                return response.status

        assert sorted(await asyncio.gather(redeem(), redeem())) == [201, 403]
        new_cert, new_key, fingerprint = pki.leaf(sensor)
        second = await store.prepare(sensor, actor, fingerprint)
        await store.approve(sensor, second, actor)
        rotated = await store.issue_ticket(sensor, second, actor)
        async with aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(ssl=pki.client(new_cert, new_key))
        ) as new:
            async with new.post(
                endpoint + "/sensor/v1/enroll",
                json={"enrollment_id": str(second), "token": rotated.get_secret_value()},
            ) as response:
                assert response.status == 201
            beat = {
                "sensor_id": str(sensor),
                "sequence": 0,
                "sent_at": datetime.now(UTC).isoformat(),
            }
            async with old.post(endpoint + "/sensor/v1/heartbeat", json=beat) as response:
                assert response.status == 403
            async with new.post(endpoint + "/sensor/v1/heartbeat", json=beat) as response:
                assert response.status == 200


async def test_heartbeat_timeout_recovery_and_clock_separation(
    kit: AuthKit, pki: LaboratoryPKI, endpoint: str
) -> None:
    sensor, _, client = await enrolled(kit, pki, endpoint)
    async with client:
        beat = {"sensor_id": str(sensor), "sequence": 5, "sent_at": datetime.now(UTC).isoformat()}
        async with client.post(endpoint + "/sensor/v1/heartbeat", json=beat) as response:
            assert response.status == 200
        async with AsyncSession(kit.app.state.engine) as session, session.begin():
            evidence = await session.get(SensorHeartbeat, sensor)
            assert evidence
            evidence.received_at = datetime.now(UTC) - timedelta(seconds=91)
        beat["sequence"] = 6
        async with client.post(endpoint + "/sensor/v1/heartbeat", json=beat) as response:
            assert response.status == 200
            received = datetime.fromisoformat((await response.json())["received_at"])
            assert abs(datetime.now(UTC) - received) < timedelta(seconds=2)


async def test_tls_database_outage_never_acknowledges(pki: LaboratoryPKI) -> None:
    engine = create_async_engine("postgresql+asyncpg://unused@127.0.0.1:1/agnobet_unavailable_test")
    runner = web.AppRunner(
        laboratory_application(engine, isolated_database_acknowledged=True), access_log=None
    )
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 0, ssl_context=pki.server_context).start()
    cert, key, _ = pki.leaf(uuid4())
    try:
        async with (
            aiohttp.ClientSession(
                connector=aiohttp.TCPConnector(ssl=pki.client(cert, key))
            ) as client,
            client.post(
                f"https://127.0.0.1:{runner.addresses[0][1]}/sensor/v1/batches", json={}
            ) as response,
        ):
            assert response.status == 503
    finally:
        await runner.cleanup()
        await engine.dispose()
