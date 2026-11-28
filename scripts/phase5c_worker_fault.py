"""Real OS consumer crash/restart on an explicitly owned synthetic namespace."""

# ruff: noqa: ASYNC240
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from uuid import uuid4

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from agnobet_api.audit import write_audit
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.streams import StreamConsumer, ensure_group
from agnobet_schema.models import ActorType, AuditOutcome
from scripts.phase5c_validate import environment, state


async def claim_and_crash() -> None:
    # Only this fault-test child uses hard exit. No hook is added to runtime code.
    from agnobet_ingest.streams import Message

    class CrashBeforePersist(StreamConsumer):
        async def process(self, messages: list[Message]) -> None:
            os._exit(23)

    profile = state()
    settings = IngestSettings()
    if not settings.stream.startswith(f"agnobet:test:phase5c-worker:{profile['tag']}:"):
        raise ValueError("owned_fault_namespace_required")
    redis = Redis.from_url(profile["redis_url"])
    engine = create_async_engine(profile["database_url"], hide_parameters=True)
    await CrashBeforePersist(redis, engine, settings, name="crashed-os-worker").step()
    raise RuntimeError("fault_worker_did_not_claim_a_message")


async def main() -> None:
    profile = state()
    engine = create_async_engine(profile["database_url"], hide_parameters=True)
    redis = Redis.from_url(profile["redis_url"])
    tag = uuid4().hex[:8]
    stream = f"agnobet:test:phase5c-worker:{profile['tag']}:{tag}"
    settings = IngestSettings(
        _env_file=None,
        stream=stream,
        dead_letter_stream=stream + ":dlq",
        consumer_group="phase5c-os-worker",
        reclaim_idle_ms=10,
        block_ms=10,
    )
    try:
        async with engine.connect() as connection:
            row = (
                await connection.execute(
                    text(
                        "SELECT id,events FROM sensor_batch_receipts "
                        "WHERE sensor_id=CAST(:sensor AS uuid) "
                        "AND status='processed' ORDER BY received_at LIMIT 1"
                    ),
                    {"sensor": profile["sensor_id"]},
                )
            ).one()
            event = row.events[0]
            before = await connection.scalar(text("SELECT count(*) FROM network_observations"))
        await ensure_group(redis, settings)
        await redis.xadd(
            stream,
            {
                "schema_version": event["schema_version"],
                "event_id": event["id"],
                "run_id": event["source"]["run_id"],
                "payload": json.dumps(event),
            },
        )
        env = {
            **environment(profile),
            "AGNOBET_STREAM": stream,
            "AGNOBET_DEAD_LETTER_STREAM": stream + ":dlq",
            "AGNOBET_CONSUMER_GROUP": settings.consumer_group,
            "AGNOBET_RECLAIM_IDLE_MS": "10",
            "AGNOBET_BLOCK_MS": "10",
        }
        child = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "scripts.phase5c_worker_fault",
            "--claim-and-crash",
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await child.communicate()
        if child.returncode != 23:
            raise RuntimeError("fault_worker_exit_not_observed")
        pending_before = int((await redis.xpending(stream, settings.consumer_group))["pending"])
        worker = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "agnobet_ingest.cli",
            "consume",
            "--until-idle",
            "--name",
            "replacement-os-worker",
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await worker.communicate()
        pending_after = int((await redis.xpending(stream, settings.consumer_group))["pending"])
        async with engine.connect() as connection:
            after = await connection.scalar(text("SELECT count(*) FROM network_observations"))
        if worker.returncode or pending_before != 1 or pending_after != 0 or before != after:
            raise RuntimeError("worker_recovery_integrity_failed")
        await write_audit(
            engine,
            action="operations.worker.recovery_probe",
            outcome=AuditOutcome.SUCCESS,
            actor_type=ActorType.SYSTEM,
            actor_id="phase5c-fault-driver",
            target_type="recovery_probe",
            target_id=tag,
            request_id=tag,
            details={"before_pending": 1, "after_pending": 0, "duplicate_logical_records": 0},
        )
        report = {
            "status": "PASS",
            "child_exit": 23,
            "replacement_worker_exit": 0,
            "pending_before": pending_before,
            "pending_after": pending_after,
            "observations_before": before,
            "observations_after": after,
            "duplicate_logical_records": 0,
            "audit": "PASS",
            "scope": "Ayni canonical sentetik olayin OS crash sonrasi tekrar teslimi",
        }
        Path("docs/reports/phase-5c-worker-crash.json").write_text(json.dumps(report, indent=2))
        print(json.dumps(report))
    finally:
        await redis.aclose()
        await engine.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(claim_and_crash() if "--claim-and-crash" in sys.argv else main())
    except Exception:
        raise SystemExit("worker_fault_probe_failed_secret_details_suppressed") from None
