"""Actual least-privilege mTLS laboratory run, bounded benchmark and restart proof.

All credentials/keys/state stay under the pre-protected, ignored data/phase5b.
Only the separately provisioned fault-test Redis container is restarted.
"""

from __future__ import annotations

import asyncio
import ctypes
import hashlib
import json
import math
import os
import platform
import secrets
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import aiohttp
from aiohttp import web
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from agnobet_api.auth import hash_password
from agnobet_api.auth_models import User
from agnobet_api.config import Settings
from agnobet_api.lab_pki import LaboratoryPKI
from agnobet_api.main import create_app
from agnobet_api.sensor_ingestion_models import SensorBatchReceipt
from agnobet_api.sensor_limits import laboratory_engine
from agnobet_api.sensor_trust import TrustStore
from agnobet_api.telemetry_models import NetworkObservation
from agnobet_ingest.admission import decode_batch
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.fixture import write_fixture
from agnobet_ingest.normalize import NormalizeContext, normalize_zeek
from agnobet_ingest.sensor_delivery import authorize_lab_fixture, relay_once
from agnobet_ingest.sensor_inbox import controlled_laboratory_application
from agnobet_ingest.sensor_lab_cli import (
    config_file,
    consume_delivery_file,
    machine_runtime,
    write_private,
)
from agnobet_ingest.streams import StreamConsumer
from agnobet_schema import Origin
from agnobet_schema.ingestion import SensorBatch

ROOT = Path("data/phase5b")
GOLDEN = Path("apps/ingest/tests/data/golden/zeek")


def distribution(samples: list[float]) -> dict[str, float | int]:
    ordered = sorted(samples)
    return {
        "samples": len(samples),
        "p50_ms": round(statistics.median(samples), 3),
        "p95_ms": round(ordered[max(0, math.ceil(len(ordered) * 0.95) - 1)], 3),
    }


def memory_bytes() -> int | None:
    if os.name != "nt":
        return None

    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            ("faults", ctypes.c_ulong),
            *[
                (name, ctypes.c_size_t)
                for name in (
                    "peak_working_set",
                    "working_set",
                    "peak_paged",
                    "paged",
                    "peak_nonpaged",
                    "nonpaged",
                    "pagefile",
                    "peak_pagefile",
                )
            ],
        ]

    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    current = ctypes.windll.kernel32.GetCurrentProcess
    current.restype = ctypes.c_void_p
    measure = ctypes.windll.psapi.GetProcessMemoryInfo
    measure.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
    measure.restype = ctypes.c_int
    if not measure(current(), ctypes.byref(counters), counters.cb):
        return None
    return int(counters.peak_working_set)


async def seed_accounts(engine: Any) -> dict[str, dict[str, str]]:
    accounts = {}
    now = datetime.now(UTC)
    async with AsyncSession(engine) as session, session.begin():
        for role in ("admin", "analyst"):
            uid, username, password = (
                uuid4(),
                f"phase5b-{role}-{uuid4().hex[:8]}",
                "Qa-" + secrets.token_urlsafe(24),
            )
            session.add(
                User(
                    id=uid,
                    username=username,
                    display_name=f"Phase 5B QA {role}",
                    role=role,
                    password_hash=hash_password(password),
                    is_active=True,
                    created_at=now,
                    updated_at=now,
                    password_changed_at=now,
                )
            )
            accounts[role] = {"id": str(uid), "username": username, "password": password}
    return accounts


async def main() -> None:
    operator = await asyncio.to_thread(config_file, str(ROOT / "laboratory-operator.json"))
    runtime = await asyncio.to_thread(config_file, str(ROOT / "laboratory-runtime.json"))
    oracle = create_async_engine(operator.database_url.get_secret_value(), hide_parameters=True)
    machine = laboratory_engine(runtime.database_url)
    await machine_runtime(machine)
    if runtime.redis_url is None or operator.redis_url is None:
        raise RuntimeError("isolated_redis_missing")
    redis = Redis.from_url(runtime.redis_url.get_secret_value())
    oracle_redis = Redis.from_url(operator.redis_url.get_secret_value())
    accounts = await seed_accounts(oracle)
    api_settings = Settings().model_copy(
        update={
            "env": "test",
            "database_url": operator.database_url,
            "redis_url": operator.redis_url,
            "session_cookie_secure": True,
            "cors_origins": ("https://127.0.0.1",),
        }
    )
    api = create_app(api_settings)
    tag = uuid4().hex[:8]
    private = ROOT / f"audit-pki-{tag}"
    await asyncio.to_thread(private.mkdir)
    pki = await asyncio.to_thread(LaboratoryPKI, private)
    await asyncio.to_thread(pki.save_authority, SecretStr(secrets.token_urlsafe(24)))
    fixture = await asyncio.to_thread(write_fixture, ROOT / f"approved-fixture-{tag}.pcap")
    digest = hashlib.sha256(await asyncio.to_thread(fixture.read_bytes)).hexdigest()
    checks: dict[str, bool] = {}
    async with (
        api.router.lifespan_context(api),
        AsyncClient(
            transport=ASGITransport(app=api),
            base_url="https://127.0.0.1",
            headers={"Origin": "https://127.0.0.1"},
        ) as control,
    ):
        control_response = await control.post(
            "/api/v1/auth/login",
            json={
                "username": accounts["admin"]["username"],
                "password": accounts["admin"]["password"],
            },
        )
        if control_response.status_code != 200:
            raise RuntimeError("isolated_control_login_failed")
        control.headers["X-CSRF-Token"] = control_response.json()["csrf_token"]
        control_response = await control.post(
            "/api/v1/admin/sensors",
            json={
                "name": f"5B Synthetic {tag}",
                "kind": "zeek",
                "mode": "remote",
                "analyst_visible": True,
            },
        )
        if control_response.status_code != 201:
            raise RuntimeError("isolated_sensor_registration_failed")
        sensor = UUID(control_response.json()["id"])
        cert, key, fingerprint = await asyncio.to_thread(pki.leaf, sensor)
        _, _, rotation_fingerprint = await asyncio.to_thread(pki.leaf, sensor)
        control_response = await control.post(
            f"/api/v1/admin/sensors/{sensor}/enrollments", json={"certificate_sha256": fingerprint}
        )
        enrollment = UUID(control_response.json()["enrollment_id"])
        control_response = await control.post(
            f"/api/v1/admin/sensors/{sensor}/enrollments/approve",
            json={"enrollment_id": str(enrollment)},
        )
        checks["admin_approval"] = control_response.status_code == 204
        token = await TrustStore(oracle).issue_ticket(
            sensor, enrollment, UUID(accounts["admin"]["id"])
        )
        await asyncio.to_thread(
            write_private,
            private / "ticket.json",
            {"enrollment_id": str(enrollment), "token": token.get_secret_value()},
        )
    runner = web.AppRunner(controlled_laboratory_application(machine), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 0, ssl_context=pki.server_context).start()
    endpoint = f"https://127.0.0.1:{runner.addresses[0][1]}"
    cpu_start, wall_start = time.process_time(), time.perf_counter()
    validations, admissions, heartbeats = [], [], []
    received_ids = []
    total_events = 0
    try:
        async with aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(ssl=pki.client(cert, key))
        ) as client:
            ticket_bytes = await asyncio.to_thread((private / "ticket.json").read_bytes)
            start = time.perf_counter()
            async with client.post(
                endpoint + "/sensor/v1/enroll",
                data=ticket_bytes,
                headers={"Content-Type": "application/json"},
            ) as response:
                checks["mtls_enrollment_unprivileged_role"] = response.status == 201
                await response.read()
            enrollment_ms = (time.perf_counter() - start) * 1000
            if not checks["mtls_enrollment_unprivileged_role"]:
                raise RuntimeError("laboratory_enrollment_refused")
            ticket_path = private / "ticket.json"
            await asyncio.to_thread(consume_delivery_file, ticket_path, ticket_bytes)
            load_start = time.perf_counter()
            for index in range(20):
                if index:
                    await asyncio.sleep(3.1)
                preview = normalize_zeek(
                    GOLDEN,
                    NormalizeContext(
                        uuid4(), digest, Origin.LAB_SIMULATION, datetime.now(UTC), "9.0.1"
                    ),
                ).events
                if len(preview) > 100:
                    raise RuntimeError("approved_fixture_exceeds_batch_contract")
                run = await authorize_lab_fixture(
                    oracle, UUID(accounts["admin"]["id"]), sensor, fixture, len(preview)
                )
                events = normalize_zeek(
                    GOLDEN,
                    NormalizeContext(
                        run, digest, Origin.LAB_SIMULATION, datetime.now(UTC), "9.0.1"
                    ),
                ).events
                if events[0].source is None:
                    raise RuntimeError("approved_fixture_source_missing")
                body = SensorBatch(
                    schema_version="sensor-batch/1",
                    sensor_id=sensor,
                    run_id=run,
                    engine=events[0].source.engine,
                    events=tuple(
                        event.model_copy(update={"sensor_id": sensor}) for event in events
                    ),
                )
                raw = body.model_dump_json().encode()
                for _sample in range(10):
                    start = time.perf_counter()
                    decode_batch(raw, strict=True)
                    validations.append((time.perf_counter() - start) * 1000)
                start = time.perf_counter()
                async with client.post(
                    endpoint + "/sensor/v1/batches",
                    data=raw,
                    headers={"Content-Type": "application/json"},
                ) as response:
                    if response.status != 202:
                        raise RuntimeError(f"durable_batch_not_accepted_{response.status}")
                    receipt = await response.json()
                    received_ids.append(receipt["receipt_id"])
                admissions.append((time.perf_counter() - start) * 1000)
                total_events += len(events)
            paced_load_seconds = time.perf_counter() - load_start
            async with client.post(
                endpoint + "/sensor/v1/batches",
                data=raw,
                headers={"Content-Type": "application/json"},
            ) as response:
                duplicate = await response.json()
                checks["duplicate_receipt"] = (
                    response.status == 202 and duplicate.get("duplicate") is True
                )
            for sequence in range(5):
                if sequence:
                    await asyncio.sleep(1.05)
                start = time.perf_counter()
                async with client.post(
                    endpoint + "/sensor/v1/heartbeat",
                    json={
                        "sensor_id": str(sensor),
                        "sequence": sequence,
                        "sent_at": datetime.now(UTC).isoformat(),
                    },
                ) as response:
                    if response.status != 200:
                        raise RuntimeError("authenticated_heartbeat_failed")
                    await response.read()
                heartbeats.append((time.perf_counter() - start) * 1000)
        settings = IngestSettings(
            _env_file=None,
            stream=f"agnobet:network-events:lab:audit-{tag}",
            dead_letter_stream=f"agnobet:network-events:lab:audit-{tag}:dlq",
            consumer_group=f"audit-{tag}",
            block_ms=50,
        )
        # Real connection refusal; neither shared Redis nor PostgreSQL is stopped.
        unavailable = Redis.from_url("redis://127.0.0.1:1/6", socket_connect_timeout=0.2)
        try:
            try:
                await relay_once(machine, unavailable, settings)
                checks["redis_outage_propagated"] = False
            except RedisError:
                checks["redis_outage_propagated"] = True
        finally:
            await unavailable.aclose()
        checks["first_relay_queued"] = await relay_once(machine, redis, settings) == "queued"
        before_restart = await redis.xlen(settings.stream)
        restart_start = time.perf_counter()
        restart = await asyncio.create_subprocess_exec(
            "docker",
            "restart",
            "--time",
            "10",
            "agnobet-phase5b-redis-test",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await restart.communicate()
        if restart.returncode:
            raise RuntimeError("isolated_redis_restart_failed")
        for _attempt in range(100):
            try:
                await redis.ping()
                break
            except RedisError:
                await asyncio.sleep(0.1)
        restart_ms = (time.perf_counter() - restart_start) * 1000
        checks["redis_aof_queue_survived_restart"] = before_restart == await redis.xlen(
            settings.stream
        )
        processing_start = time.perf_counter()
        consumer = StreamConsumer(redis, machine, settings)
        await consumer.run(until_idle=True)
        for _iteration in range(100):
            state = await relay_once(machine, redis, settings)
            if state == "idle":
                break
            if state == "queued":
                await StreamConsumer(redis, machine, settings).run(until_idle=True)
        processing_seconds = time.perf_counter() - processing_start
        async with AsyncSession(oracle) as session:
            stored = await session.scalar(
                select(func.count())
                .select_from(NetworkObservation)
                .where(NetworkObservation.sensor_id == sensor)
            )
            processed = await session.scalar(
                select(func.count())
                .select_from(SensorBatchReceipt)
                .where(
                    SensorBatchReceipt.id.in_(received_ids),
                    SensorBatchReceipt.status == "processed",
                )
            )
            checks["no_missing_or_duplicate_observations"] = stored == total_events
            checks["all_receipts_processed"] = processed == 20
            checks["provenance_stays_synthetic"] = (
                await session.scalar(
                    select(func.count())
                    .select_from(NetworkObservation)
                    .where(
                        NetworkObservation.sensor_id == sensor,
                        NetworkObservation.origin != "lab_simulation",
                    )
                )
            ) == 0
        wall_seconds = time.perf_counter() - wall_start
        report = {
            "measured_at": datetime.now(UTC).isoformat(),
            "environment": {
                "os": platform.platform(),
                "python": platform.python_version(),
                "logical_cpus": os.cpu_count(),
                "scope": "loopback, isolated *_test PG, isolated Redis AOF always; "
                "approved synthetic golden Zeek fixture",
            },
            "batch_validation": distribution(validations),
            "durable_acceptance_mtls": distribution(admissions),
            "heartbeat_mtls": distribution(heartbeats),
            "enrollment_mtls_ms": round(enrollment_ms, 3),
            "accepted_batches": 20,
            "events": total_events,
            "events_per_batch": total_events // 20,
            "queue_and_pg_processing_seconds": round(processing_seconds, 3),
            "queue_and_pg_events_per_second": round(total_events / processing_seconds, 2),
            "redis_restart_recovery_ms": round(restart_ms, 3),
            "bounded_run_seconds": round(wall_seconds, 3),
            "paced_load_seconds": round(paced_load_seconds, 3),
            "python_cpu_seconds": round(time.process_time() - cpu_start, 3),
            "python_peak_working_set_bytes": memory_bytes(),
            "checks": checks,
            "production_capacity_claim": False,
            "sustained_production_soak": "NOT TESTED",
        }
        await asyncio.to_thread(
            Path("docs/reports/phase-5b-performance.json").write_text,
            json.dumps(report, indent=2) + "\n",
        )
        await asyncio.to_thread(
            write_private,
            ROOT / f"audit-state-{tag}.json",
            {
                "accounts": accounts,
                "sensor_id": str(sensor),
                "run_tag": tag,
                "rotation_certificate_sha256": rotation_fingerprint,
            },
        )
        # The pointer contains no credential, so the visual harness can locate private state.
        await asyncio.to_thread(
            (ROOT / "audit-latest.json").write_text,
            json.dumps({"state": f"data/phase5b/audit-state-{tag}.json", "sensor_id": str(sensor)}),
        )
        print(
            json.dumps(
                {
                    "checks_passed": sum(checks.values()),
                    "checks_total": len(checks),
                    "events": total_events,
                    "sensor_id": str(sensor),
                    "admission": report["durable_acceptance_mtls"],
                    "processing_events_per_second": report["queue_and_pg_events_per_second"],
                }
            )
        )
        if not all(checks.values()):
            raise RuntimeError("laboratory_acceptance_gate_failed")
    finally:
        await runner.cleanup()
        await redis.aclose()
        await oracle_redis.aclose()
        await machine.dispose()
        await oracle.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        raise SystemExit(
            f"laboratory_audit_failed:{type(exc).__name__};secret_details_suppressed"
        ) from None
