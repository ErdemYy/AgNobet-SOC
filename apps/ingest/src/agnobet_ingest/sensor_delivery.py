"""Inbox-to-existing-Redis relay. Durable rows survive outage, retry and restart."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from pydantic import ValidationError
from redis.asyncio import Redis
from sqlalchemy import exists, func, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.sensor_ingestion_models import SensorBatchReceipt, SensorEventKey, SensorRunGrant
from agnobet_api.sensor_trust import TrustError, _admin, _audit, _sensor
from agnobet_api.telemetry_models import AnalysisRun, NetworkObservation
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.pcap import validate_pcap
from agnobet_ingest.persistence import mark_runs_persisted, observation_row
from agnobet_ingest.streams import BackpressureTimeout, ensure_group, max_group_lag
from agnobet_schema import NetworkEvent
from agnobet_schema.models import AuditOutcome

# One atomic Redis command: capacity check + complete bounded batch. No MAXLEN
# trimming: slow/pending consumers can never lose evidence to automatic eviction.
PUBLISH_LUA = """
local count = tonumber(ARGV[2])
if redis.call('XLEN', KEYS[1]) + count > tonumber(ARGV[1]) then return 0 end
for i=1,count do
  local p = 3+(i-1)*4
  redis.call('XADD', KEYS[1], '*', 'schema_version', ARGV[p],
    'event_id', ARGV[p+1], 'run_id', ARGV[p+2], 'payload', ARGV[p+3])
end
return count
"""


def retry_delay_seconds(attempts: int) -> int:
    """Bounded exponential delay; the five-publication budget remains unchanged."""
    return int(min(300, 30 * 2 ** max(0, min(attempts, 5) - 1)))


async def _run_progress(session: AsyncSession, run_id: UUID) -> None:
    """Recover delivery metadata from receipts/actual rows after a publish crash.

    Unknown publication timestamps stay NULL; historical event times are never
    reconstructed. Counting distinct event keys also avoids retry double counts.
    """
    run = await session.get(AnalysisRun, run_id, with_for_update=True)
    if run is None:
        raise TrustError("run_missing")
    known = await session.scalar(
        select(func.count())
        .select_from(SensorEventKey)
        .join(SensorBatchReceipt, SensorBatchReceipt.id == SensorEventKey.receipt_id)
        .where(
            SensorBatchReceipt.run_id == run_id,
            SensorBatchReceipt.last_published_at.is_not(None)
            | exists(
                select(NetworkObservation.id).where(NetworkObservation.id == SensorEventKey.id)
            ),
        )
    )
    run.published_events = known or 0
    if run.published_events >= run.expected_events and run.status != "persisted":
        run.status = "published"
        unknown = await session.scalar(
            select(func.count())
            .select_from(SensorBatchReceipt)
            .where(
                SensorBatchReceipt.run_id == run_id, SensorBatchReceipt.last_published_at.is_(None)
            )
        )
        if not unknown:
            run.published_at = await session.scalar(
                select(func.max(SensorBatchReceipt.last_published_at)).where(
                    SensorBatchReceipt.run_id == run_id
                )
            )
    await mark_runs_persisted(session, {run_id})


async def authorize_lab_fixture(
    engine: AsyncEngine, actor: UUID, sensor_id: UUID, fixture: Path, event_budget: int
) -> UUID:
    """Trusted local control plane only; never accepts an existing run ID.

    Opening a run does not authenticate future sensor claims or make them real.
    The operator must use the approved synthetic fixture; no capture runs here.
    """
    if not 1 <= event_budget <= 10000:
        raise TrustError("invalid_event_budget")
    info = await asyncio.to_thread(validate_pcap, fixture, max_bytes=64 * 1024 * 1024)
    now, run_id = datetime.now(UTC), uuid4()
    async with AsyncSession(engine) as session, session.begin():
        await _sensor(session, sensor_id)
        await _admin(session, actor)
        session.add(
            AnalysisRun(
                id=run_id,
                status="running",
                classification="lab_fixture",
                origin="lab_simulation",
                pcap_name=info.path.name,
                pcap_sha256=info.sha256,
                pcap_size_bytes=info.size_bytes,
                pcap_format=info.format.value,
                packet_count=info.packet_count,
                started_at=now,
                expected_events=event_budget,
                published_events=0,
                engine_records={},
                normalization={},
            )
        )
        await session.flush()
        session.add(
            SensorRunGrant(
                run_id=run_id,
                sensor_id=sensor_id,
                expires_at=now + timedelta(hours=1),
                event_budget=event_budget,
                accepted_events=0,
            )
        )
        await _audit(session, actor, "sensor.lab_run.authorize", sensor_id)
    return run_id


async def relay_once(engine: AsyncEngine, redis: Redis, settings: IngestSettings) -> str:
    """One bounded receipt, then existing StreamConsumer handles normalization writes.

    Return idle/queued/processed/dead_letter. Redis/DB exceptions propagate:
    callers must report/retry; neither exception is a successful acknowledgement.
    """
    if not settings.stream.startswith(("agnobet:network-events:lab:", "agnobet:test:")):
        raise ValueError("dedicated_laboratory_stream_required")
    async with AsyncSession(engine) as session, session.begin():
        now = datetime.now(UTC)
        missing = exists(
            select(SensorEventKey.id).where(
                SensorEventKey.receipt_id == SensorBatchReceipt.id,
                ~exists(
                    select(NetworkObservation.id).where(NetworkObservation.id == SensorEventKey.id)
                ),
            )
        )
        row = await session.scalar(
            select(SensorBatchReceipt)
            .where(
                SensorBatchReceipt.status == "pending",
                (
                    SensorBatchReceipt.last_published_at.is_(None)
                    | (
                        SensorBatchReceipt.last_published_at
                        < now
                        - (
                            text("INTERVAL '1 second'")
                            * func.least(
                                300,
                                30
                                * func.power(
                                    2,
                                    func.greatest(
                                        0, func.least(5, SensorBatchReceipt.delivery_attempts) - 1
                                    ),
                                ),
                            )
                        )
                    )
                    | ~missing
                ),
            )
            .order_by(SensorBatchReceipt.received_at, SensorBatchReceipt.id)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if row is None:
            return "idle"
        if row.credential_id is None:
            row.status, row.error_code = "dead_letter", "missing_credential_lineage"
            await _audit(session, None, "sensor.batch.dead_letter", row.sensor_id)
            return "dead_letter"
        try:
            events = [NetworkEvent.model_validate(event) for event in row.events]
        except ValidationError:
            row.status, row.error_code = "dead_letter", "stored_contract_violation"
            await _audit(session, None, "sensor.batch.dead_letter", row.sensor_id)
            return "dead_letter"
        stored = (
            await session.scalars(
                select(NetworkObservation).where(
                    NetworkObservation.id.in_([event.id for event in events])
                )
            )
        ).all()
        expected = {event.id: observation_row(event) for event in events}
        for observation in stored:
            for name, value in expected[observation.id].items():
                actual = getattr(observation, name)
                if name in {"src_ip", "dst_ip"}:
                    actual = str(actual)
                if name == "attributes":
                    actual, value = (
                        json.dumps(actual, sort_keys=True),
                        json.dumps(value, sort_keys=True),
                    )
                if actual != value:
                    row.status, row.error_code = "dead_letter", "persisted_evidence_conflict"
                    await _audit(
                        session,
                        None,
                        "sensor.batch.evidence_conflict",
                        row.sensor_id,
                        AuditOutcome.DENIED,
                        reason="persisted_evidence_conflict",
                    )
                    return "dead_letter"
        if len(stored) == len(events):
            row.status, row.processed_at = "processed", now
            await _run_progress(session, row.run_id)
            await _audit(
                session,
                None,
                "sensor.batch.processed",
                row.sensor_id,
                correlation_id=row.id,
                previous_state="pending",
                next_state="processed",
            )
            return "processed"
        if row.delivery_attempts >= 5:
            row.status, row.error_code = "dead_letter", "delivery_attempts_exhausted"
            await _audit(session, None, "sensor.batch.dead_letter", row.sensor_id)
            return "dead_letter"
        await ensure_group(redis, settings)
        if await max_group_lag(redis, settings) >= settings.backpressure_max_lag:
            raise BackpressureTimeout("laboratory_consumer_backpressure")
        args: list[str | int] = [settings.stream_maxlen, len(events)]
        for event in events:
            args.extend(
                [event.schema_version, str(event.id), str(row.run_id), event.model_dump_json()]
            )
        if await redis.eval(PUBLISH_LUA, 1, settings.stream, *args) != len(events):
            raise BackpressureTimeout("laboratory_stream_capacity")
        row.last_published_at = now
        row.delivery_attempts += 1
        await _run_progress(session, row.run_id)
        return "queued"


async def retry_dead_letter(engine: AsyncEngine, actor: UUID, receipt_id: str) -> None:
    async with AsyncSession(engine) as session, session.begin():
        await _admin(session, actor)
        row = await session.get(SensorBatchReceipt, receipt_id, with_for_update=True)
        if row is None or row.status != "dead_letter":
            raise TrustError("retry_refused")
        row.status, row.delivery_attempts = "pending", 0
        if row.last_published_at is not None:
            row.last_published_at = datetime.now(UTC) - timedelta(seconds=31)
        row.error_code = None
        await _audit(
            session,
            actor,
            "sensor.batch.retry",
            row.sensor_id,
            correlation_id=row.id,
            previous_state="dead_letter",
            next_state="pending",
        )
