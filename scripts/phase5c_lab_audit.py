"""Bounded synthetic mTLS/PG/Redis recovery measurement on Phase 5C resources."""

# Operator-only local IO; never expose this driver through an application route.
# ruff: noqa: ASYNC240
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import platform
import secrets
import statistics
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import aiohttp
from aiohttp import web
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from agnobet_api.auth import hash_password
from agnobet_api.auth_models import User
from agnobet_api.config import Settings
from agnobet_api.lab_pki import LaboratoryPKI
from agnobet_api.main import create_app
from agnobet_api.sensor_ingestion_models import SensorBatchReceipt
from agnobet_api.sensor_trust import TrustStore
from agnobet_api.telemetry_models import NetworkObservation
from agnobet_ingest.admission import decode_batch
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.fixture import write_fixture
from agnobet_ingest.normalize import NormalizeContext, normalize_zeek
from agnobet_ingest.sensor_delivery import authorize_lab_fixture, relay_once
from agnobet_ingest.sensor_inbox import controlled_laboratory_application
from agnobet_ingest.streams import StreamConsumer, ensure_group
from agnobet_schema import Origin
from agnobet_schema.ingestion import SensorBatch
from scripts.phase5b_lab_audit import memory_bytes
from scripts.phase5c_validate import state


def check(condition: object) -> None:
    if not condition:
        raise RuntimeError("measurement_invariant_failed")


def distribution(values: list[float]) -> dict[str, float | int]:
    ordered = sorted(values)
    return {
        "samples": len(values),
        "p50_ms": round(statistics.median(values), 3),
        "p95_ms": round(ordered[math.ceil(len(values) * 0.95) - 1], 3),
        "p99_ms": round(ordered[math.ceil(len(values) * 0.99) - 1], 3),
    }


async def main() -> None:
    profile = state()
    folder = Path(profile["folder"]) / f"measurement-{uuid4().hex[:8]}"
    folder.mkdir()
    engine = create_async_engine(profile["database_url"], hide_parameters=True)
    redis = Redis.from_url(profile["redis_url"])
    tag = uuid4().hex[:8]
    settings = IngestSettings(
        _env_file=None,
        stream=f"agnobet:network-events:lab:phase5c-{tag}",
        dead_letter_stream=f"agnobet:network-events:lab:phase5c-{tag}:dlq",
        consumer_group=f"phase5c-{tag}",
        block_ms=10,
        reclaim_idle_ms=10,
    )
    start, cpu_start = time.perf_counter(), time.process_time()
    pki_root = folder / "pki"
    pki_root.mkdir()
    pki = LaboratoryPKI(pki_root)
    api_settings = Settings(
        _env_file=None,
        env="test",
        database_url=SecretStr(profile["database_url"]),
        redis_url=SecretStr(profile["redis_url"]),
        cors_origins=("https://127.0.0.1",),
    )
    actor, username, password = uuid4(), f"phase5c-admin-{tag}", "Qa-" + secrets.token_urlsafe(24)
    now = datetime.now(UTC)
    async with AsyncSession(engine) as session, session.begin():
        session.add(
            User(
                id=actor,
                username=username,
                display_name="Phase 5C QA",
                role="admin",
                password_hash=hash_password(password),
                is_active=True,
                created_at=now,
                updated_at=now,
                password_changed_at=now,
            )
        )
    app = create_app(api_settings)
    runner = web.AppRunner(controlled_laboratory_application(engine), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 0, ssl_context=pki.server_context).start()
    endpoint = f"https://127.0.0.1:{runner.addresses[0][1]}"
    try:
        async with (
            app.router.lifespan_context(app),
            AsyncClient(
                transport=ASGITransport(app),
                base_url="https://127.0.0.1",
                headers={"Origin": "https://127.0.0.1"},
            ) as control,
        ):
            login = await control.post(
                "/api/v1/auth/login", json={"username": username, "password": password}
            )
            check(login.status_code == 200)
            control.headers["X-CSRF-Token"] = login.json()["csrf_token"]
            registered = await control.post(
                "/api/v1/admin/sensors",
                json={
                    "name": f"phase5c-measured-{tag}",
                    "kind": "zeek",
                    "mode": "remote",
                },
            )
            check(registered.status_code == 201)
            sensor = UUID(registered.json()["id"])
            cert, key, fingerprint = pki.leaf(sensor)
            store = TrustStore(engine)
            eid = await store.prepare(sensor, actor, fingerprint)
            await store.approve(sensor, eid, actor)
            ticket = await store.issue_ticket(sensor, eid, actor)
            async with aiohttp.ClientSession(
                connector=aiohttp.TCPConnector(ssl=pki.client(cert, key))
            ) as client:
                response = await client.post(
                    endpoint + "/sensor/v1/enroll",
                    json={
                        "enrollment_id": str(eid),
                        "token": ticket.get_secret_value(),
                    },
                )
                check(response.status == 201)
                await response.read()
                heartbeat_times = []
                for sequence in range(5):
                    if sequence:
                        await asyncio.sleep(1.05)
                    tick = time.perf_counter()
                    response = await client.post(
                        endpoint + "/sensor/v1/heartbeat",
                        json={
                            "sensor_id": str(sensor),
                            "sequence": sequence,
                            "sent_at": datetime.now(UTC).isoformat(),
                        },
                    )
                    check(response.status == 200)
                    await response.read()
                    heartbeat_times.append((time.perf_counter() - tick) * 1000)
                fixture = write_fixture(folder / "approved-synthetic.pcap")
                digest = hashlib.sha256(fixture.read_bytes()).hexdigest()
                acceptance: list[float] = []
                ids: set[UUID] = set()
                bodies: list[bytes] = []
                size_before = 0
                async with engine.connect() as connection:
                    size_before = int(
                        await connection.scalar(text("SELECT pg_database_size(current_database())"))
                        or 0
                    )
                for _ in range(20):
                    run = await authorize_lab_fixture(engine, actor, sensor, fixture, 11)
                    context = NormalizeContext(
                        run, digest, Origin.LAB_SIMULATION, datetime.now(UTC), "9.0.1"
                    )
                    events = tuple(
                        e.model_copy(update={"sensor_id": sensor})
                        for e in normalize_zeek(
                            Path("apps/ingest/tests/data/golden/zeek"), context
                        ).events
                    )
                    ids.update(event.id for event in events)
                    raw = (
                        SensorBatch(
                            schema_version="sensor-batch/1",
                            sensor_id=sensor,
                            run_id=run,
                            engine="zeek",
                            events=events,
                        )
                        .model_dump_json()
                        .encode()
                    )
                    bodies.append(raw)
                    tick = time.perf_counter()
                    response = await client.post(
                        endpoint + "/sensor/v1/batches",
                        data=raw,
                        headers={"Content-Type": "application/json"},
                    )
                    check(response.status == 202)
                    await response.read()
                    acceptance.append((time.perf_counter() - tick) * 1000)
                # Response-loss replay: discard the first response above, retry the exact body.
                replay = await client.post(
                    endpoint + "/sensor/v1/batches",
                    data=bodies[0],
                    headers={"Content-Type": "application/json"},
                )
                check(replay.status == 202)
                await replay.read()
            validation = []
            for _ in range(200):
                tick = time.perf_counter()
                decode_batch(bodies[0])
                validation.append((time.perf_counter() - tick) * 1000)
            # Publish one receipt, leave it in Redis pending, then restart the owned
            # Redis container. No shared Redis/PostgreSQL process is touched.
            check(await relay_once(engine, redis, settings) == "queued")
            await ensure_group(redis, settings)
            claimed = await redis.xreadgroup(
                settings.consumer_group, "crashed-worker", {settings.stream: ">"}, count=11
            )
            check(claimed)
            inspect = await asyncio.to_thread(
                subprocess.check_output, ["docker", "inspect", profile["container"]]
            )
            info = json.loads(inspect)[0]
            check(info["Config"]["Labels"]["agnobet.phase5c"] == profile["tag"])
            tick = time.perf_counter()
            restart = await asyncio.create_subprocess_exec(
                "docker",
                "restart",
                profile["container"],
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await restart.communicate()
            check(restart.returncode == 0)
            for _ in range(100):
                try:
                    await redis.ping()
                    break
                except (RedisError, OSError):
                    await asyncio.sleep(0.1)
            else:
                raise RuntimeError("owned_redis_recovery_failed")
            recovery_ms = (time.perf_counter() - tick) * 1000
            retained_pending = int(
                (await redis.xpending(settings.stream, settings.consumer_group))["pending"]
            )
            check(retained_pending == 11)
            tick = time.perf_counter()
            consumer = StreamConsumer(redis, engine, settings, name="replacement-worker")
            for _ in range(60):
                await relay_once(engine, redis, settings)
                await consumer.run(until_idle=True)
            processing_seconds = time.perf_counter() - tick
            async with AsyncSession(engine) as session:
                count = await session.scalar(
                    select(func.count())
                    .select_from(NetworkObservation)
                    .where(NetworkObservation.id.in_(ids))
                )
                processed = await session.scalar(
                    select(func.count())
                    .select_from(SensorBatchReceipt)
                    .where(
                        SensorBatchReceipt.sensor_id == sensor,
                        SensorBatchReceipt.status == "processed",
                    )
                )
                size_after = int(
                    await session.scalar(text("SELECT pg_database_size(current_database())")) or 0
                )
            check(count == len(ids) == 220)
            check(processed == 20)
            report = {
                "status": "PASS",
                "measured_at": datetime.now(UTC).isoformat(),
                "os": platform.platform(),
                "logical_cpus": os.cpu_count(),
                "python": platform.python_version(),
                "fixture": "20 synthetic runs, 11 events/batch; sequential loopback mTLS",
                "batch_validation": distribution(validation),
                "durable_acceptance": distribution(acceptance),
                "heartbeat": distribution(heartbeat_times),
                "redis_restart_ms": round(recovery_ms, 3),
                "retained_redis_pending": retained_pending,
                "processed_receipts": processed,
                "unique_events": count,
                "duplicate_logical_records": 0,
                "replay_requests": 1,
                "worker_recovery": (
                    "abandoned Redis PEL consumer + new StreamConsumer instance; "
                    "OS worker crash NOT TESTED"
                ),
                "processing_seconds": round(processing_seconds, 3),
                "throughput_events_s": round(220 / processing_seconds, 2),
                "storage_growth_bytes": size_after - size_before,
                "driver_cpu_seconds": round(time.process_time() - cpu_start, 3),
                "driver_peak_working_set_bytes": memory_bytes(),
                "elapsed_seconds": round(time.perf_counter() - start, 3),
                "not_tested": [
                    "host power loss",
                    "PG server restart",
                    "WAN",
                    "long soak",
                    "pure DB transaction latency",
                    "container CPU/RSS",
                ],
            }
            Path("docs/reports/phase-5c-performance.json").write_text(json.dumps(report, indent=2))
            profile["sensor_id"] = str(sensor)
            Path("data/phase5c/latest.json").write_text(json.dumps(profile))
            print(
                json.dumps(
                    {
                        k: report[k]
                        for k in (
                            "status",
                            "unique_events",
                            "processed_receipts",
                            "redis_restart_ms",
                        )
                    }
                )
            )
    finally:
        await runner.cleanup()
        await redis.aclose()
        await engine.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception:
        raise SystemExit("phase5c_measurement_failed_secret_details_suppressed") from None
