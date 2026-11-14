"""PostgreSQL writes for the ingestion pipeline.

All inserts of observations are idempotent: the primary key is the
deterministic event id and conflicts are ignored, so Redis' at-least-once
redelivery can never create duplicate rows.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.telemetry_models import AnalysisRun, IngestionFailure, NetworkObservation
from agnobet_schema import NetworkEvent

INSERT_CHUNK = 1000
"""Rows per INSERT: 1000 x 27 columns stays below the 32767-parameter limit."""


def observation_row(event: NetworkEvent) -> dict[str, Any]:
    src = event.source
    if src is None:  # guaranteed by schema 1.1; defensive for 1.0 payloads
        raise ValueError("event has no source record")
    return {
        "id": event.id,
        "run_id": src.run_id,
        "schema_version": event.schema_version,
        "kind": event.kind.value,
        "engine": src.engine.value,
        "engine_version": src.engine_version,
        "engine_event_type": src.engine_event_type,
        "engine_record_id": src.engine_record_id,
        "log_file": src.log_file,
        "line_number": src.line_number,
        "record_sha256": src.record_sha256,
        "ruleset": src.ruleset,
        "observed_at": event.observed_at,
        "ingested_at": event.ingested_at,
        "sensor_id": event.sensor_id,
        "origin": event.provenance.origin.value,
        "is_synthetic": event.provenance.is_synthetic,
        "producer": event.provenance.producer,
        "producer_version": event.provenance.producer_version,
        "src_ip": str(event.src_ip),
        "dst_ip": str(event.dst_ip),
        "src_port": event.src_port,
        "dst_port": event.dst_port,
        "transport": event.transport.value,
        "app_protocol": event.app_protocol,
        "community_id": event.community_id,
        "attributes": dict(event.attributes),
    }


async def insert_observations(session: AsyncSession, events: list[NetworkEvent]) -> int:
    """Insert events, ignoring ones already stored. Returns rows actually inserted."""
    inserted = 0
    # PostgreSQL accepts at most 32767 bind parameters per statement.
    for start in range(0, len(events), INSERT_CHUNK):
        chunk = events[start : start + INSERT_CHUNK]
        stmt = (
            insert(NetworkObservation)
            .values([observation_row(e) for e in chunk])
            .on_conflict_do_nothing()
            .returning(NetworkObservation.id)
        )
        inserted += len((await session.execute(stmt)).all())
    return inserted


async def record_failure(
    session: AsyncSession,
    *,
    stage: str,
    error_code: str,
    stream_message_id: str | None = None,
    run_id: UUID | None = None,
    event_id: UUID | None = None,
    record_sha256: str | None = None,
    delivery_count: int | None = None,
) -> None:
    stmt = (
        insert(IngestionFailure)
        .values(
            occurred_at=datetime.now(UTC),
            stage=stage,
            error_code=error_code[:64],
            stream_message_id=stream_message_id,
            run_id=run_id,
            event_id=event_id,
            record_sha256=record_sha256,
            delivery_count=delivery_count,
        )
        .on_conflict_do_nothing(index_elements=["stream_message_id", "stage"])
    )
    await session.execute(stmt)


async def mark_runs_persisted(session: AsyncSession, run_ids: set[UUID]) -> None:
    """Flip runs to ``persisted`` once every published event is stored."""
    for run_id in run_ids:
        stored = await session.scalar(
            select(func.count())
            .select_from(NetworkObservation)
            .where(NetworkObservation.run_id == run_id)
        )
        await session.execute(
            update(AnalysisRun)
            .where(
                AnalysisRun.id == run_id,
                AnalysisRun.status == "published",
                AnalysisRun.expected_events <= (stored or 0),
            )
            .values(status="persisted", persisted_at=datetime.now(UTC))
        )
