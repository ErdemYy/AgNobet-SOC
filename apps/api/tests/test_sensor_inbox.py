"""Atomic durable acceptance and actual Redis delivery in isolated resources."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from ipaddress import ip_network
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from aiohttp import web
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.lab_pki import LaboratoryPKI
from agnobet_api.sensor_ingestion_models import (
    SensorBatchReceipt,
    SensorIngestionCounter,
    SensorRunGrant,
)
from agnobet_api.sensor_tls import VerifiedPeer
from agnobet_api.sensor_trust_models import SensorCredential
from agnobet_api.telemetry_models import NetworkObservation
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.fixture import write_fixture
from agnobet_ingest.normalize import NormalizeContext, normalize_zeek
from agnobet_ingest.sensor_delivery import authorize_lab_fixture, relay_once
from agnobet_ingest.sensor_inbox import (
    AdmissionRefused,
    accept_batch,
    controlled_laboratory_application,
)
from agnobet_ingest.streams import StreamConsumer
from agnobet_schema import Origin
from agnobet_schema.ingestion import SensorBatch

from .conftest import AuthKit
from .test_sensor_connection import enrolled

pytestmark = pytest.mark.integration


@pytest.fixture
def pki(tmp_path: Path) -> LaboratoryPKI:
    return LaboratoryPKI(tmp_path)


@pytest.fixture
async def controlled_endpoint(kit: AuthKit, pki: LaboratoryPKI) -> AsyncIterator[str]:
    runner = web.AppRunner(controlled_laboratory_application(kit.app.state.engine), access_log=None)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0, ssl_context=pki.server_context)
    await site.start()
    try:
        yield f"https://127.0.0.1:{runner.addresses[0][1]}"
    finally:
        await runner.cleanup()


async def payload(
    kit: AuthKit, sensor: UUID, actor: UUID, tmp_path: Path, *, budget: int = 100
) -> tuple[dict[str, Any], VerifiedPeer]:
    fixture = write_fixture(tmp_path / "approved-synthetic.pcap")
    run = await authorize_lab_fixture(kit.app.state.engine, actor, sensor, fixture, budget)
    import hashlib

    context = NormalizeContext(
        run,
        hashlib.sha256(fixture.read_bytes()).hexdigest(),
        Origin.LAB_SIMULATION,
        datetime.now(UTC),
        "9.0.1",
    )
    golden = Path(__file__).parent.parent.parent / "ingest/tests/data/golden/zeek"
    events = normalize_zeek(golden, context).events
    first = events[0].model_copy(update={"sensor_id": sensor})
    assert first.source
    body = SensorBatch(
        schema_version="sensor-batch/1",
        sensor_id=sensor,
        run_id=run,
        engine=first.source.engine,
        events=(first,),
    ).model_dump(mode="json")
    async with AsyncSession(kit.app.state.engine) as session:
        credential = await session.scalar(
            select(SensorCredential).where(SensorCredential.sensor_id == sensor)
        )
        assert credential
        peer = VerifiedPeer(sensor, credential.certificate_sha256, credential.expires_at)
    return body, peer


@pytest.mark.parametrize(
    "fault", ["redis_refusal", "partial_redis_write", "consumer_before_metadata"]
)
async def test_actual_tls_durable_acceptance_duplicate_restart_and_redis_recovery(
    kit: AuthKit,
    pki: LaboratoryPKI,
    controlled_endpoint: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fault: str,
) -> None:
    sensor, actor, client = await enrolled(kit, pki, controlled_endpoint)
    body, peer = await payload(kit, sensor, actor, tmp_path, budget=1)
    async with client:
        async with client.post(controlled_endpoint + "/sensor/v1/batches", json=body) as response:
            assert response.status == 202
            accepted = await response.json()
        duplicate = await accept_batch(kit.app.state.engine, peer, json.dumps(body).encode())
        assert duplicate["duplicate"] is True
        assert duplicate["receipt_id"] == accepted["receipt_id"]
    tag = uuid4().hex[:12]
    settings = IngestSettings(
        _env_file=None,
        stream=f"agnobet:test:{tag}:events",
        dead_letter_stream=f"agnobet:test:{tag}:dlq",
        consumer_group=f"test-{tag}",
        block_ms=20,
    )
    unavailable = Redis.from_url("redis://127.0.0.1:1/0", socket_connect_timeout=0.2)
    try:
        with pytest.raises(RedisError):
            await relay_once(kit.app.state.engine, unavailable, settings)
    finally:
        await unavailable.aclose()
    redis = Redis.from_url(kit.settings.redis_url.get_secret_value())
    try:
        if fault in {"partial_redis_write", "consumer_before_metadata"}:
            from agnobet_ingest.sensor_delivery import PUBLISH_LUA

            with monkeypatch.context() as partial:
                partial.setattr(
                    "agnobet_ingest.sensor_delivery.PUBLISH_LUA",
                    PUBLISH_LUA.replace(
                        "return count", "return redis.error_reply('injected_after_write')"
                    ),
                )
                with pytest.raises(RedisError):
                    await relay_once(kit.app.state.engine, redis, settings)
        # A new relay/consumer instance simulates a process restart after outage.
        if fault == "consumer_before_metadata":
            await StreamConsumer(redis, kit.app.state.engine, settings).run(until_idle=True)
        else:
            assert await relay_once(kit.app.state.engine, redis, settings) == "queued"
            consumer = StreamConsumer(redis, kit.app.state.engine, settings)
            await consumer.run(until_idle=True)
        assert await relay_once(kit.app.state.engine, redis, settings) == "processed"
        async with AsyncSession(kit.app.state.engine) as session:
            assert (
                await session.scalar(
                    select(func.count())
                    .select_from(NetworkObservation)
                    .where(NetworkObservation.sensor_id == sensor)
                )
                == 1
            )
            receipt = await session.get(SensorBatchReceipt, accepted["receipt_id"])
            assert receipt
            assert receipt.processed_at
            from agnobet_api.telemetry_models import AnalysisRun

            completed = await session.get(AnalysisRun, receipt.run_id)
            assert completed
            assert completed.status == "persisted"
            assert receipt.events[0]["provenance"]["origin"] == "lab_simulation"
            assert receipt.events[0]["ingested_at"] == receipt.received_at.isoformat().replace(
                "+00:00", "Z"
            )
    finally:
        await redis.delete(settings.stream, settings.dead_letter_stream)
        await redis.aclose()


async def test_dead_letter_retention_and_authorized_recovery(
    kit: AuthKit, pki: LaboratoryPKI, controlled_endpoint: str, tmp_path: Path
) -> None:
    from agnobet_api.sensor_trust import TrustError
    from agnobet_ingest.sensor_delivery import retry_dead_letter

    sensor, actor, client = await enrolled(kit, pki, controlled_endpoint)
    await client.close()
    body, peer = await payload(kit, sensor, actor, tmp_path)
    receipt = await accept_batch(kit.app.state.engine, peer, json.dumps(body).encode())
    redis = Redis.from_url(kit.settings.redis_url.get_secret_value())
    tag = uuid4().hex[:8]
    settings = IngestSettings(
        _env_file=None,
        stream=f"agnobet:test:{tag}:events",
        dead_letter_stream=f"agnobet:test:{tag}:dlq",
        consumer_group=f"test-{tag}",
        block_ms=20,
    )
    try:
        async with AsyncSession(kit.app.state.engine) as session, session.begin():
            row = await session.get(SensorBatchReceipt, receipt["receipt_id"])
            assert row
            original = row.events
            row.events = [{**row.events[0], "schema_version": "unsupported"}]
        assert await relay_once(kit.app.state.engine, redis, settings) == "dead_letter"
        with pytest.raises(TrustError):
            await retry_dead_letter(kit.app.state.engine, uuid4(), str(receipt["receipt_id"]))
        async with AsyncSession(kit.app.state.engine) as session, session.begin():
            row = await session.get(SensorBatchReceipt, receipt["receipt_id"])
            assert row
            assert row.events
            row.events = original
        await retry_dead_letter(kit.app.state.engine, actor, str(receipt["receipt_id"]))
        assert await relay_once(kit.app.state.engine, redis, settings) == "queued"
        await StreamConsumer(redis, kit.app.state.engine, settings).run(until_idle=True)
        assert await relay_once(kit.app.state.engine, redis, settings) == "processed"
    finally:
        await redis.delete(settings.stream, settings.dead_letter_stream)
        await redis.aclose()


async def test_conflicting_persistent_evidence_is_quarantined_without_overwrite(
    kit: AuthKit, pki: LaboratoryPKI, controlled_endpoint: str, tmp_path: Path
) -> None:
    from agnobet_ingest.persistence import insert_observations
    from agnobet_schema import NetworkEvent

    sensor, actor, client = await enrolled(kit, pki, controlled_endpoint)
    await client.close()
    body, peer = await payload(kit, sensor, actor, tmp_path, budget=1)
    accepted = await accept_batch(kit.app.state.engine, peer, json.dumps(body).encode())
    async with AsyncSession(kit.app.state.engine) as session, session.begin():
        receipt = await session.get(SensorBatchReceipt, accepted["receipt_id"])
        assert receipt
        event = NetworkEvent.model_validate(receipt.events[0]).model_copy(
            update={"dst_port": 12345}
        )
        await insert_observations(session, [event])
    tag = uuid4().hex[:8]
    settings = IngestSettings(
        _env_file=None,
        stream=f"agnobet:test:{tag}:events",
        dead_letter_stream=f"agnobet:test:{tag}:dlq",
    )
    redis = Redis.from_url(kit.settings.redis_url.get_secret_value())
    try:
        assert await relay_once(kit.app.state.engine, redis, settings) == "dead_letter"
        async with AsyncSession(kit.app.state.engine) as session:
            receipt = await session.get(SensorBatchReceipt, accepted["receipt_id"])
            assert receipt
            assert receipt.error_code == "persisted_evidence_conflict"
            observation = await session.get(NetworkObservation, event.id)
            assert observation
            assert observation.dst_port == 12345
    finally:
        await redis.aclose()


@pytest.mark.parametrize(
    "case",
    [
        "sensor",
        "origin",
        "unsupported",
        "oversized",
        "depth",
        "malformed",
        "duplicate_keys",
        "event_identity",
        "future_time",
        "scope",
        "typed_source",
    ],
)
async def test_ingestion_refusals(
    kit: AuthKit, pki: LaboratoryPKI, controlled_endpoint: str, tmp_path: Path, case: str
) -> None:
    sensor, actor, client = await enrolled(kit, pki, controlled_endpoint)
    await client.close()
    body, peer = await payload(kit, sensor, actor, tmp_path)
    expected = 422
    if case == "sensor":
        body["sensor_id"] = str(uuid4())
        expected = 403
    elif case == "origin":
        body["events"][0]["provenance"]["origin"] = "pcap_replay"
    elif case == "unsupported":
        body["schema_version"] = "sensor-batch/2"
    elif case == "event_identity":
        body["events"][0]["id"] = str(uuid4())
    elif case == "typed_source":
        body["events"][0]["source"]["line_number"] = "1"
    elif case == "future_time":
        future = (datetime.now(UTC) + timedelta(hours=1)).isoformat()
        body["events"][0]["observed_at"] = future
        body["events"][0]["ingested_at"] = future
    elif case == "scope":
        from agnobet_api.auth_models import SensorRecord

        async with AsyncSession(kit.app.state.engine) as session, session.begin():
            registered = await session.get(SensorRecord, sensor)
            assert registered
            registered.network_scope = ip_network("192.0.2.0/24")
    raw = json.dumps(body).encode()
    if case == "oversized":
        raw, expected = b" " * (128 * 1024 + 1), 413
    elif case == "depth":
        raw = b"[" * 17 + b"0" + b"]" * 17
    elif case == "malformed":
        raw = b"not json"
    elif case == "duplicate_keys":
        raw = b'{"schema_version":"sensor-batch/1","schema_version":"sensor-batch/1"}'
    with pytest.raises(AdmissionRefused) as error:
        await accept_batch(kit.app.state.engine, peer, raw)
    assert error.value.status == expected
    async with AsyncSession(kit.app.state.engine) as session:
        counter = await session.get(SensorIngestionCounter, sensor)
        assert counter
        assert counter.rejected_batches == 1
        assert (
            await session.scalar(
                select(func.count())
                .select_from(SensorBatchReceipt)
                .where(SensorBatchReceipt.sensor_id == sensor)
            )
            == 0
        )


async def test_http_exact_size_boundary_and_storage_fail_closed(
    kit: AuthKit,
    pki: LaboratoryPKI,
    controlled_endpoint: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sensor, actor, client = await enrolled(kit, pki, controlled_endpoint)
    body, _ = await payload(kit, sensor, actor, tmp_path)
    raw = json.dumps(body).encode()
    exact = raw + b" " * (128 * 1024 - len(raw))
    async with client:
        for payload_bytes, expected in ((exact, 202), (exact + b" ", 413)):
            async with client.post(
                controlled_endpoint + "/sensor/v1/batches",
                data=payload_bytes,
                headers={"Content-Type": "application/json"},
            ) as response:
                assert response.status == expected
        async with client.post(controlled_endpoint + "/unregistered-path", json=body) as response:
            assert response.status == 404
        with monkeypatch.context() as storage:
            storage.setattr("agnobet_api.sensor_limits.LAB_STORAGE_LIMIT_BYTES", 0)
            async with client.post(
                controlled_endpoint + "/sensor/v1/batches", json=body
            ) as response:
                assert response.status == 503
        original = AsyncSession.scalar

        async def unsafe(self: AsyncSession, statement: Any, *args: Any, **kwargs: Any) -> Any:
            if "current_setting" in str(statement):
                return False
            return await original(self, statement, *args, **kwargs)

        with monkeypatch.context() as durability:
            durability.setattr(AsyncSession, "scalar", unsafe)
            async with client.post(
                controlled_endpoint + "/sensor/v1/batches", json=body
            ) as response:
                assert response.status == 503
                assert (await response.json())["error"] == "database_durability_not_safe"


async def test_concurrent_duplicate_and_conflicting_partial_batch(
    kit: AuthKit, pki: LaboratoryPKI, controlled_endpoint: str, tmp_path: Path
) -> None:
    sensor, actor, client = await enrolled(kit, pki, controlled_endpoint)
    await client.close()
    body, peer = await payload(kit, sensor, actor, tmp_path)
    raw = json.dumps(body).encode()
    receipts = await asyncio.gather(
        *(accept_batch(kit.app.state.engine, peer, raw) for _ in range(4))
    )
    assert sum(receipt["duplicate"] is False for receipt in receipts) == 1
    body["events"][0]["dst_port"] = 12345
    with pytest.raises(AdmissionRefused, match="event_identity_conflict"):
        await accept_batch(kit.app.state.engine, peer, json.dumps(body).encode())


async def test_audit_failure_rolls_back_whole_admission(
    kit: AuthKit,
    pki: LaboratoryPKI,
    controlled_endpoint: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sensor, actor, client = await enrolled(kit, pki, controlled_endpoint)
    body, _ = await payload(kit, sensor, actor, tmp_path)

    async def fail(*args: object, **kwargs: object) -> None:
        raise SQLAlchemyError("isolated_fault")

    monkeypatch.setattr("agnobet_ingest.sensor_inbox._audit", fail)
    async with (
        client,
        client.post(controlled_endpoint + "/sensor/v1/batches", json=body) as response,
    ):
        assert response.status == 503
    async with AsyncSession(kit.app.state.engine) as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(SensorBatchReceipt)
                .where(SensorBatchReceipt.sensor_id == sensor)
            )
            == 0
        )
        grant = await session.get(SensorRunGrant, UUID(body["run_id"]))
        assert grant
        assert grant.accepted_events == 0
        assert await session.get(SensorIngestionCounter, sensor) is None


@pytest.mark.parametrize("limit", ["rate", "queue", "quota", "partial_batch"])
async def test_atomic_limits_and_partial_failure(
    kit: AuthKit,
    pki: LaboratoryPKI,
    controlled_endpoint: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    limit: str,
) -> None:
    sensor, actor, client = await enrolled(kit, pki, controlled_endpoint)
    await client.close()
    body, peer = await payload(kit, sensor, actor, tmp_path, budget=1 if limit == "quota" else 100)
    if limit == "partial_batch":
        body["events"].append({**body["events"][0], "id": str(uuid4())})
        with pytest.raises(AdmissionRefused):
            await accept_batch(kit.app.state.engine, peer, json.dumps(body).encode())
        return
    if limit == "rate":
        monkeypatch.setattr("agnobet_ingest.sensor_inbox.MAX_REQUESTS_PER_MINUTE", 1)
    if limit == "queue":
        monkeypatch.setattr("agnobet_ingest.sensor_inbox.MAX_SENSOR_PENDING", 1)
    await accept_batch(kit.app.state.engine, peer, json.dumps(body).encode())
    if limit != "rate":
        # A second genuine golden source record for the same authorized run.
        context = NormalizeContext(
            UUID(body["run_id"]),
            body["events"][0]["source"]["pcap_sha256"],
            Origin.LAB_SIMULATION,
            datetime.now(UTC),
            "9.0.1",
        )
        golden = Path(__file__).parent.parent.parent / "ingest/tests/data/golden/zeek"
        event = normalize_zeek(golden, context).events[1].model_copy(update={"sensor_id": sensor})
        body["events"] = [event.model_dump(mode="json")]
    with pytest.raises(AdmissionRefused) as error:
        await accept_batch(kit.app.state.engine, peer, json.dumps(body).encode())
    assert error.value.status == (503 if limit == "queue" else 429)
    async with AsyncSession(kit.app.state.engine) as session:
        counter = await session.get(SensorIngestionCounter, sensor)
        assert counter
        assert counter.accepted_batches == 1
        assert counter.rejected_batches == 1
