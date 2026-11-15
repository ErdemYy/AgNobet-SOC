"""PostgreSQL persistence for the detection worker.

:func:`commit` is the single durable step of a checkpoint. In **one**
transaction it writes:

1. new signals, ``ON CONFLICT (id) DO NOTHING`` (deterministic ids, so replay
   and redelivery cannot duplicate);
2. late-observation records (``ON CONFLICT DO NOTHING``);
3. the engine state (``detection_checkpoints``, upsert);
4. detector counters, written as absolute values from the state, so a
   retried commit is idempotent.

Only after it commits does the worker acknowledge the stream entries. A crash
anywhere before that leaves the entries pending and the old checkpoint in
place, so restore + redelivery reproduces exactly the same result.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agnobet_api.detection_models import (
    DetectionCheckpoint,
    DetectionSignalRecord,
    DetectorRecord,
    LateObservation,
)
from agnobet_api.telemetry_models import AnalysisRun
from agnobet_detector.engine import STATE_VERSION, Engine, LateRecord, SignalOut

MAX_STATE_BYTES = 64 * 1024 * 1024
"""Refuse to checkpoint more than this (the per-detector caps should keep state far below)."""


class StateTooLarge(Exception):
    """The engine state exceeded MAX_STATE_BYTES; raise the caps' alarm instead of truncating."""


@dataclass(frozen=True, slots=True)
class CommitResult:
    inserted: int
    existing: int
    late: int


async def _insert_signals(conn: AsyncConnection, signals: list[SignalOut]) -> int:
    if not signals:
        return 0
    stmt = (
        insert(DetectionSignalRecord)
        .values([s.row for s in signals])
        .on_conflict_do_nothing(index_elements=["id"])
        .returning(DetectionSignalRecord.id)
    )
    return len((await conn.execute(stmt)).all())


async def _insert_late(conn: AsyncConnection, late: list[LateRecord], now: datetime) -> None:
    if not late:
        return
    rows = [
        {
            "detector_id": r.detector_id,
            "event_id": UUID(r.event_id),
            "partition": r.partition,
            "observed_at": r.observed_at,
            "reason": r.reason,
            "recorded_at": now,
        }
        for r in late
    ]
    await conn.execute(insert(LateObservation).values(rows).on_conflict_do_nothing())


async def commit(
    db: AsyncEngine,
    engine: Engine,
    *,
    consumer: str,
    signals: list[SignalOut],
    late: list[LateRecord],
    messages_committed: int,
    checkpoint: bool = True,
    worker_state: dict[str, Any] | None = None,
) -> CommitResult:
    now = datetime.now(UTC)
    state = engine.dump()
    if worker_state is not None:
        state["worker"] = worker_state
    if checkpoint and len(json.dumps(state)) > MAX_STATE_BYTES:
        raise StateTooLarge("detector state exceeds the checkpoint size limit")
    async with db.begin() as conn:
        inserted = await _insert_signals(conn, signals)
        await _insert_late(conn, late, now)
        if checkpoint:
            values = {
                "consumer": consumer,
                "state_version": STATE_VERSION,
                "config_version": engine.config.config_version,
                "state": state,
                "stats": engine.stats.dump(),
                "messages_committed": messages_committed,
                "updated_at": now,
            }
            await conn.execute(
                insert(DetectionCheckpoint)
                .values(values)
                .on_conflict_do_update(
                    index_elements=["consumer"],
                    set_={k: v for k, v in values.items() if k != "consumer"},
                )
            )
            for det in engine.detectors:
                s = det.stats
                await conn.execute(
                    update(DetectorRecord)
                    .where(DetectorRecord.detector_id == det.detector_id)
                    .values(
                        windows_evaluated=s.windows_evaluated,
                        signals_emitted=s.signals,
                        late_observations=s.late,
                        entity_overflow=s.entity_overflow + s.record_overflow,
                        updated_at=now,
                    )
                )
    return CommitResult(inserted=inserted, existing=len(signals) - inserted, late=len(late))


async def load_checkpoint(db: AsyncEngine, consumer: str) -> dict[str, Any] | None:
    async with db.connect() as conn:
        row = (
            await conn.execute(
                select(DetectionCheckpoint.state, DetectionCheckpoint.messages_committed).where(
                    DetectionCheckpoint.consumer == consumer
                )
            )
        ).first()
    if row is None:
        return None
    return {"state": row[0], "messages_committed": int(row[1])}


async def delete_checkpoint(db: AsyncEngine, consumer: str) -> None:
    async with db.begin() as conn:
        await conn.execute(
            delete(DetectionCheckpoint).where(DetectionCheckpoint.consumer == consumer)
        )


async def register_detectors(db: AsyncEngine, engine: Engine) -> None:
    """Record the configuration this worker runs (counters are preserved)."""
    now = datetime.now(UTC)
    loaded = engine.loaded
    async with db.begin() as conn:
        for det in engine.detectors:
            cfg = det.cfg.model_dump(mode="json")
            values = {
                "detector_id": det.detector_id,
                "detector_version": det.version,
                "config_version": loaded.config.config_version,
                "config_sha256": loaded.sha256,
                "config": cfg,
                "enabled": True,
                "updated_at": now,
            }
            await conn.execute(
                insert(DetectorRecord)
                .values(values)
                .on_conflict_do_update(
                    index_elements=["detector_id"],
                    set_={k: v for k, v in values.items() if k != "detector_id"},
                )
            )


async def run_statuses(db: AsyncEngine, run_ids: list[str]) -> dict[str, tuple[str, int]]:
    if not run_ids:
        return {}
    async with db.connect() as conn:
        rows = (
            await conn.execute(
                select(AnalysisRun.id, AnalysisRun.status, AnalysisRun.published_events).where(
                    AnalysisRun.id.in_([UUID(r) for r in run_ids])
                )
            )
        ).all()
    return {str(r[0]): (str(r[1]), int(r[2] or 0)) for r in rows}
