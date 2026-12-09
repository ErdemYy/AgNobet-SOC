"""PostgreSQL writes for the ingestion pipeline."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.db import AuditEventRecord
from agnobet_api.telemetry_models import AnalysisRun, IngestionFailure, NetworkObservation
from agnobet_schema import AuditEvent, NetworkEvent
from agnobet_schema.models import ActorType, AuditOutcome

INSERT_CHUNK = 1000
"""Rows per INSERT: 1000 x 27 columns stays below the 32767-parameter limit."""


class ObservationConflict(ValueError):
    def __init__(self, expected: str, received: str) -> None:
        super().__init__("observation_content_conflict")
        self.expected = expected
        self.received = received


def _digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("ascii")).hexdigest()


def stream_message_key(namespace: str, stream: str, message_id: str) -> str:
    """Scope the exact Redis key and ID. Legacy message IDs contain a hyphen."""
    return _digest(["agnobet:redis-source-message:v1", namespace, stream, message_id])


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


def observation_fingerprint(row: dict[str, Any], pcap_sha256: str) -> str:
    """Hash the durable event projection and the capture identity from its run."""
    content = {name: value for name, value in row.items() if name != "ingested_at"}
    for name in ("id", "run_id", "sensor_id", "src_ip", "dst_ip"):
        content[name] = str(content[name])
    content["observed_at"] = content["observed_at"].astimezone(UTC).isoformat()
    attributes = {}
    for name, value in content["attributes"].items():
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            # JSONB may return 1e20 as an integer and may preserve a decimal
            # scale. Compare the decimal value while keeping booleans distinct.
            number = Decimal(str(value))
            text = format(number, "f") if number else "0"
            value = ["number", text.rstrip("0").rstrip(".") if "." in text else text]
        attributes[name] = value
    content["attributes"] = attributes
    return _digest(["agnobet:observation-content:v1", pcap_sha256, content])


async def insert_observations(session: AsyncSession, events: list[NetworkEvent]) -> int:
    """Insert events or verify exact durable content on replay.

    Call within a transaction or savepoint. A conflict requires rollback.
    """
    inserted = 0
    # PostgreSQL accepts at most 32767 bind parameters per statement.
    for start in range(0, len(events), INSERT_CHUNK):
        chunk = events[start : start + INSERT_CHUNK]
        rows = [observation_row(event) for event in chunk]
        stmt = (
            insert(NetworkObservation)
            .values(rows)
            .on_conflict_do_nothing(index_elements=[NetworkObservation.id])
            .returning(NetworkObservation.id)
        )
        inserted += len((await session.execute(stmt)).all())
        # READ COMMITTED gets a fresh snapshot after the unique index has
        # resolved competing inserts. Compare every input, including repeat
        # IDs within the same statement, against the row that actually won.
        table = NetworkObservation.__table__
        stored = (
            await session.execute(
                select(*(table.c[name] for name in rows[0]), AnalysisRun.pcap_sha256)
                .join(AnalysisRun, AnalysisRun.id == table.c.run_id)
                .where(table.c.id.in_({event.id for event in chunk}))
            )
        ).mappings()
        existing = {}
        for result in stored:
            values = dict(result)
            pcap_sha256 = values.pop("pcap_sha256")
            existing[values["id"]] = observation_fingerprint(values, pcap_sha256)
        for event, row in zip(chunk, rows, strict=True):
            if event.source is None:
                raise ValueError("event has no source record")
            received = observation_fingerprint(row, event.source.pcap_sha256)
            if existing[event.id] != received:
                raise ObservationConflict(existing[event.id], received)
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


async def record_observation_conflict(
    session: AsyncSession, source_key: str, event_id: UUID, conflict: ObservationConflict
) -> None:
    event = AuditEvent(
        id=uuid5(NAMESPACE_URL, f"agnobet:observation-content-conflict:v1:{source_key}"),
        occurred_at=datetime.now(UTC),
        actor_type=ActorType.SERVICE,
        actor_id="agnobet-ingest",
        action="ingest.observation.content_conflict",
        target_type="observation",
        target_id=str(event_id),
        outcome=AuditOutcome.DENIED,
        details={
            "source_message_key": source_key,
            "expected_sha256": conflict.expected,
            "received_sha256": conflict.received,
        },
    )
    await session.execute(
        insert(AuditEventRecord)
        .values(event.model_dump(mode="python"))
        .on_conflict_do_nothing(index_elements=[AuditEventRecord.id])
    )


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
