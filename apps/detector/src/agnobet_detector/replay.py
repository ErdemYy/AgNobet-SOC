"""Replay: re-evaluate persisted observations from PostgreSQL.

PostgreSQL holds the source of truth (``network_observations``). Replaying a
run rebuilds each NetworkEvent from its row and feeds it to a *fresh* engine
with the same partition key (``run:<id>``) and window alignment as the live
worker, then finalizes. Signal ids are deterministic, so replaying a run the
worker has already processed inserts nothing new (reported as ``existing``).
Replay never touches the worker's checkpoint.

Use it to (re)analyze observations persisted before the detector existed, to
verify idempotency, or to evaluate a changed configuration. A new
``config_version`` produces new, separately attributable signal ids.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_api.telemetry_models import AnalysisRun, NetworkObservation
from agnobet_detector import store
from agnobet_detector.config import DetectorSettings, LoadedConfig
from agnobet_detector.engine import Engine, LateRecord, SignalOut
from agnobet_schema import NetworkEvent

Obs = NetworkObservation


@dataclass(frozen=True, slots=True)
class ReplayResult:
    runs: int
    events: int
    duplicates: int
    signals: int
    inserted: int
    existing: int
    late: int


def event_from_row(row: Any, pcap_sha256: str) -> NetworkEvent:
    return NetworkEvent.model_validate(
        {
            "schema_version": row.schema_version,
            "id": row.id,
            "kind": row.kind,
            "sensor_id": row.sensor_id,
            "observed_at": row.observed_at,
            "ingested_at": row.ingested_at,
            "provenance": {
                "origin": row.origin,
                "producer": row.producer,
                "producer_version": row.producer_version,
                "produced_at": row.ingested_at,
            },
            "src_ip": str(row.src_ip),
            "dst_ip": str(row.dst_ip),
            "src_port": row.src_port,
            "dst_port": row.dst_port,
            "transport": row.transport,
            "app_protocol": row.app_protocol,
            "community_id": row.community_id,
            "attributes": row.attributes,
            "source": {
                "engine": row.engine,
                "engine_version": row.engine_version,
                "engine_event_type": row.engine_event_type,
                "engine_record_id": row.engine_record_id,
                "run_id": row.run_id,
                "log_file": row.log_file,
                "line_number": row.line_number,
                "record_sha256": row.record_sha256,
                "pcap_sha256": pcap_sha256,
                "ruleset": row.ruleset,
            },
        }
    )


async def iter_run_events(db: AsyncEngine, run_id: UUID) -> AsyncIterator[NetworkEvent]:
    async with db.connect() as conn:
        pcap = await conn.scalar(select(AnalysisRun.pcap_sha256).where(AnalysisRun.id == run_id))
        if pcap is None:
            raise LookupError(f"analysis run {run_id} not found")
        table = Obs.__table__
        result = await conn.stream(
            select(table)
            .where(table.c.run_id == run_id)
            .order_by(table.c.observed_at, table.c.id)
            .execution_options(yield_per=1000)
        )
        async for row in result:
            yield event_from_row(row, str(pcap))


@dataclass(frozen=True, slots=True)
class RunEvaluation:
    run_id: UUID
    events: int
    duplicates: int
    signals: list[SignalOut]
    late: list[LateRecord]


async def evaluate_run(
    db: AsyncEngine, loaded: LoadedConfig, settings: DetectorSettings, run_id: UUID
) -> RunEvaluation:
    """Evaluate one recording from its persisted observations (nothing is written).

    This is the single code path for offline recordings: the live worker calls
    it when a run is persisted, and ``replay`` calls it on demand, so both
    produce identical signals by construction. Window state lives only for the
    duration of the evaluation.
    """
    engine = Engine(loaded, settings)
    events = 0
    async for event in iter_run_events(db, run_id):
        engine.process(event)
        events += 1
    engine.finish()
    signals, late = engine.take()
    return RunEvaluation(run_id, events, engine.stats.duplicates, signals, late)


async def replay_runs(
    db: AsyncEngine,
    loaded: LoadedConfig,
    settings: DetectorSettings,
    run_ids: list[UUID],
    *,
    persist: bool = True,
) -> ReplayResult:
    evaluations = [await evaluate_run(db, loaded, settings, r) for r in run_ids]
    signals = [s for e in evaluations for s in e.signals]
    late = [x for e in evaluations for x in e.late]
    inserted = existing = 0
    if persist and evaluations:
        result = await store.commit(
            db,
            Engine(loaded, settings),
            consumer="replay",
            signals=signals,
            late=late,
            messages_committed=0,
            checkpoint=False,
        )
        inserted, existing = result.inserted, result.existing
    return ReplayResult(
        runs=len(run_ids),
        events=sum(e.events for e in evaluations),
        duplicates=sum(e.duplicates for e in evaluations),
        signals=len(signals),
        inserted=inserted,
        existing=existing,
        late=len(late),
    )
