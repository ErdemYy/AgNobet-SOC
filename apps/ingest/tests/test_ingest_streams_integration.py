"""Redis Streams -> PostgreSQL pipeline against the REAL services.

Requires ``docker compose up -d`` and ``alembic upgrade head``. Each test uses
its own stream / group names and deletes its rows afterwards (see conftest).
"""

from __future__ import annotations

import asyncio
import json
from uuid import uuid4

import pytest
from pydantic import SecretStr
from redis.asyncio import Redis
from redis.exceptions import RedisError, ResponseError
from redis.exceptions import TimeoutError as RedisTimeout
from redis.typing import EncodableT, FieldT
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.config import Settings
from agnobet_api.db import create_engine
from agnobet_api.telemetry_models import AnalysisRun, IngestionFailure, NetworkObservation
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.streams import (
    BackpressureTimeout,
    StreamConsumer,
    decode_message,
    ensure_group,
    publish_events,
)

from .conftest import RunFactory, entries, golden_events, read_as

pytestmark = pytest.mark.integration

EXPECTED = 24  # 13 Suricata + 11 Zeek events from the genuine golden output


async def _stored(db: AsyncEngine, run_id: object) -> int:
    async with AsyncSession(db) as s:
        return int(
            await s.scalar(
                select(func.count())
                .select_from(NetworkObservation)
                .where(NetworkObservation.run_id == run_id)
            )
            or 0
        )


async def _pending(redis: Redis, cfg: IngestSettings) -> int:
    info = await redis.xpending(cfg.stream, cfg.consumer_group)
    return int(info["pending"])


async def _failures(db: AsyncEngine, **where: object) -> list[IngestionFailure]:
    async with AsyncSession(db) as s:
        stmt = select(IngestionFailure)
        for k, v in where.items():
            stmt = stmt.where(getattr(IngestionFailure, k) == v)
        return list((await s.scalars(stmt)).all())


async def test_publish_consume_ack_persist(
    db: AsyncEngine, redis: Redis, ingest_settings: IngestSettings, runs: RunFactory
) -> None:
    run_id = await runs.create(expected=EXPECTED)
    events = golden_events(run_id)
    assert await publish_events(redis, ingest_settings, events) == EXPECTED
    assert await redis.xlen(ingest_settings.stream) == EXPECTED

    # The stream carries the envelope plus the validated 1.1 payload only.
    (_, fields), *_ = await entries(redis, ingest_settings.stream)
    assert set(fields) == {"schema_version", "event_id", "run_id", "payload"}
    assert fields["schema_version"] == "1.1"
    assert fields["run_id"] == str(run_id)

    consumer = StreamConsumer(redis, db, ingest_settings)
    stats = await consumer.run(until_idle=True)
    assert (stats.delivered, stats.persisted, stats.duplicates) == (EXPECTED, EXPECTED, 0)
    assert stats.dead_lettered == 0
    assert await _pending(redis, ingest_settings) == 0  # acknowledged
    assert await _stored(db, run_id) == EXPECTED

    async with AsyncSession(db) as s:
        run = await s.get(AnalysisRun, run_id)
        rows = (
            await s.scalars(select(NetworkObservation).where(NetworkObservation.run_id == run_id))
        ).all()
    assert run is not None
    assert run.status == "persisted"
    assert run.persisted_at is not None
    by_id = {e.id: e for e in events}
    for row in rows:
        ev = by_id[row.id]
        assert ev.source is not None
        assert row.record_sha256 == ev.source.record_sha256
        assert (row.log_file, row.line_number) == (ev.source.log_file, ev.source.line_number)
        assert row.origin == "lab_simulation"
        assert row.is_synthetic is True
        assert row.engine == ev.source.engine.value


async def test_duplicate_delivery_is_idempotent(
    db: AsyncEngine, redis: Redis, ingest_settings: IngestSettings, runs: RunFactory
) -> None:
    run_id = await runs.create(expected=EXPECTED)
    events = golden_events(run_id)
    await publish_events(redis, ingest_settings, events)
    await publish_events(redis, ingest_settings, events)  # at-least-once: sent twice
    stats = await StreamConsumer(redis, db, ingest_settings).run(until_idle=True)
    assert stats.delivered == 2 * EXPECTED
    assert stats.persisted == EXPECTED
    assert stats.duplicates == EXPECTED
    assert await _stored(db, run_id) == EXPECTED
    assert await _pending(redis, ingest_settings) == 0


async def test_no_ack_without_persistence_then_recovery(
    db: AsyncEngine,
    redis: Redis,
    ingest_settings: IngestSettings,
    runs: RunFactory,
    live_settings: Settings,
) -> None:
    """DB down: nothing is acknowledged and nothing is dead-lettered, however many
    retries happen. When the DB is back the same consumer name recovers its
    pending entries and persists them."""
    run_id = await runs.create(expected=EXPECTED)
    await publish_events(redis, ingest_settings, golden_events(run_id))

    broken = create_engine(
        live_settings.model_copy(
            update={"database_url": SecretStr("postgresql+asyncpg://u:p@127.0.0.1:1/none")}
        )
    )
    stop = asyncio.Event()
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)
        if len(sleeps) >= 6:  # well beyond max_deliveries (3)
            stop.set()

    try:
        down = StreamConsumer(redis, broken, ingest_settings, name="c-recover", sleep=fake_sleep)
        stats = await down.run(stop=stop)
    finally:
        await broken.dispose()
    assert stats.transient_errors == 6
    assert stats.persisted == 0
    assert sleeps == sorted(sleeps)  # exponential backoff (capped)
    assert await _pending(redis, ingest_settings) == EXPECTED  # still pending, not acked
    assert await redis.xlen(ingest_settings.dead_letter_stream) == 0

    up = StreamConsumer(redis, db, ingest_settings, name="c-recover")
    stats = await up.run(until_idle=True)
    assert stats.persisted == EXPECTED
    assert stats.dead_lettered == 0
    assert await _pending(redis, ingest_settings) == 0
    assert await _stored(db, run_id) == EXPECTED


async def test_reclaims_entries_of_a_crashed_consumer(
    db: AsyncEngine, redis: Redis, ingest_settings: IngestSettings, runs: RunFactory
) -> None:
    run_id = await runs.create(expected=EXPECTED)
    await publish_events(redis, ingest_settings, golden_events(run_id))
    # "crashed" consumer reads but never acknowledges.
    await read_as(redis, ingest_settings.consumer_group, "crashed", ingest_settings.stream)
    assert await _pending(redis, ingest_settings) == EXPECTED
    await asyncio.sleep(ingest_settings.reclaim_idle_ms / 1000 + 0.1)

    stats = await StreamConsumer(redis, db, ingest_settings, name="rescuer").run(until_idle=True)
    assert stats.reclaimed == EXPECTED
    assert stats.persisted == EXPECTED
    assert await _pending(redis, ingest_settings) == 0


async def test_retry_limit_dead_letters(
    db: AsyncEngine, redis: Redis, ingest_settings: IngestSettings, runs: RunFactory
) -> None:
    run_id = await runs.create(expected=1)
    [event] = golden_events(run_id)[:1]
    await publish_events(redis, ingest_settings, [event])
    [mid] = await read_as(redis, ingest_settings.consumer_group, "poison-1", ingest_settings.stream)
    for i in range(ingest_settings.max_deliveries):  # each XCLAIM is one more delivery
        await redis.xclaim(
            ingest_settings.stream, ingest_settings.consumer_group, f"poison-{i + 2}", 0, [mid]
        )
    await asyncio.sleep(ingest_settings.reclaim_idle_ms / 1000 + 0.1)

    stats = await StreamConsumer(redis, db, ingest_settings).run(until_idle=True)
    assert stats.dead_lettered == 1
    assert stats.persisted == 0
    assert await _pending(redis, ingest_settings) == 0
    [(_, dlq)] = await entries(redis, ingest_settings.dead_letter_stream)
    assert dlq["error_code"] == "max_deliveries_exceeded"
    assert dlq["original_id"] == mid
    assert dlq["event_id"] == str(event.id)
    [failure] = await _failures(db, run_id=run_id)
    assert failure.stage == "retry"
    assert failure.delivery_count == ingest_settings.max_deliveries + 1


@pytest.mark.parametrize(
    ("fields", "code"),
    [
        ({"schema_version": "9.9", "payload": "{}"}, "unsupported_schema_version"),
        ({"schema_version": "1.1"}, "missing_payload"),
        ({"schema_version": "1.1", "payload": "{not json"}, "invalid_json"),
        ({"schema_version": "1.1", "payload": '{"id": "x"}'}, "contract_violation"),
    ],
)
async def test_invalid_messages_are_dead_lettered(
    db: AsyncEngine,
    redis: Redis,
    ingest_settings: IngestSettings,
    runs: RunFactory,
    fields: dict[str, str],
    code: str,
) -> None:
    run_id = await runs.create()
    await ensure_group(redis, ingest_settings)
    entry: dict[FieldT, EncodableT] = {"run_id": str(run_id)}
    entry.update(fields)
    await redis.xadd(ingest_settings.stream, entry)
    [(mid, _)] = await entries(redis, ingest_settings.stream)
    stats = await StreamConsumer(redis, db, ingest_settings).run(until_idle=True)
    assert stats.dead_lettered == 1
    assert stats.persisted == 0
    assert await _pending(redis, ingest_settings) == 0
    [failure] = await _failures(db, run_id=run_id)
    assert failure.error_code == code
    assert failure.stream_message_id == runs.failure_key(mid)


async def test_envelope_mismatch_rejected(
    db: AsyncEngine, redis: Redis, ingest_settings: IngestSettings, runs: RunFactory
) -> None:
    run_id = await runs.create()
    [event] = golden_events(run_id)[:1]
    payload = event.model_dump_json()
    d = decode_message(
        "1-0", {"schema_version": "1.1", "event_id": str(uuid4()), "payload": payload}
    )
    assert d.event is None
    assert d.error_code == "envelope_mismatch"


async def test_constraint_violation_isolates_poison(
    db: AsyncEngine, redis: Redis, ingest_settings: IngestSettings, runs: RunFactory
) -> None:
    """An event whose run does not exist violates the FK: only that message is
    dead-lettered; the rest of the batch is persisted."""
    run_id = await runs.create(expected=EXPECTED)
    good = golden_events(run_id)
    orphan_run = uuid4()
    runs.ids.append(orphan_run)  # failure rows with this run id are cleaned up too
    [orphan] = golden_events(orphan_run)[:1]
    await publish_events(redis, ingest_settings, [*good[:5], orphan, *good[5:]])
    stats = await StreamConsumer(redis, db, ingest_settings).run(until_idle=True)
    assert stats.persisted == EXPECTED
    assert stats.dead_lettered == 1
    [failure] = await _failures(db, run_id=orphan_run)
    assert failure.stage == "persist"
    assert failure.error_code == "constraint_violation"
    assert await _pending(redis, ingest_settings) == 0


async def test_trimmed_pending_entry_is_not_stuck(
    db: AsyncEngine, redis: Redis, ingest_settings: IngestSettings, runs: RunFactory
) -> None:
    run_id = await runs.create(expected=1)
    await publish_events(redis, ingest_settings, golden_events(run_id)[:1])
    [mid] = await read_as(redis, ingest_settings.consumer_group, "gone", ingest_settings.stream)
    runs.message_ids.add(mid)
    await redis.xdel(ingest_settings.stream, mid)  # data gone, PEL entry remains
    await asyncio.sleep(ingest_settings.reclaim_idle_ms / 1000 + 0.1)
    stats = await StreamConsumer(redis, db, ingest_settings).run(until_idle=True)
    assert stats.dead_lettered == 1
    assert await _pending(redis, ingest_settings) == 0
    [failure] = await _failures(db, stream_message_id=runs.failure_key(mid))
    assert failure.error_code == "entry_missing"


async def test_trimmed_pending_survives_rejected_dlq_write(
    db: AsyncEngine, redis: Redis, ingest_settings: IngestSettings, runs: RunFactory
) -> None:
    await ensure_group(redis, ingest_settings)
    await redis.xadd(ingest_settings.stream, {"schema_version": "unsupported"})
    [mid] = await read_as(redis, ingest_settings.consumer_group, "gone", ingest_settings.stream)
    runs.message_ids.add(mid)
    await redis.xdel(ingest_settings.stream, mid)
    await redis.set(ingest_settings.dead_letter_stream, "wrong_type")
    await asyncio.sleep(ingest_settings.reclaim_idle_ms / 1000 + 0.1)
    worker = StreamConsumer(redis, db, ingest_settings, name="qa-reclaimer")
    with pytest.raises(ResponseError, match="WRONGTYPE"):
        await worker.step()
    assert await _pending(redis, ingest_settings) == 1
    [failure] = await _failures(db, stream_message_id=runs.failure_key(mid))
    assert failure.error_code == "entry_missing"

    await redis.delete(ingest_settings.dead_letter_stream)
    recovery = StreamConsumer(redis, db, ingest_settings, name="qa-restart")
    assert (await recovery.run(until_idle=True)).dead_lettered == 1
    assert await _pending(redis, ingest_settings) == 0
    [(_, entry)] = await entries(redis, ingest_settings.dead_letter_stream)
    assert (entry["source_stream"], entry["source_group"], entry["original_id"]) == (
        ingest_settings.stream,
        ingest_settings.consumer_group,
        mid,
    )
    assert entry["source_message_key"] == runs.failure_key(mid)
    assert len(await _failures(db, stream_message_id=runs.failure_key(mid))) == 1


async def test_dlq_reply_lost_after_redis_execution(
    db: AsyncEngine,
    redis: Redis,
    ingest_settings: IngestSettings,
    runs: RunFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_id = await runs.create()
    await ensure_group(redis, ingest_settings)
    fields = {"schema_version": "unsupported", "run_id": str(run_id)}
    await redis.xadd(
        ingest_settings.stream, {"schema_version": "unsupported", "run_id": str(run_id)}
    )
    [mid] = await read_as(redis, ingest_settings.consumer_group, "gone", ingest_settings.stream)
    real_eval = redis.eval

    async def lose_reply(*args: str, **kwargs: str) -> None:
        await real_eval(*args, **kwargs)  # type: ignore[arg-type]
        raise RedisTimeout("reply lost after Redis execution")

    worker = StreamConsumer(redis, db, ingest_settings, name="qa-original")
    with monkeypatch.context() as fault:
        fault.setattr(redis, "eval", lose_reply)
        with pytest.raises(RedisTimeout, match="reply lost"):
            await worker.process([(mid, fields)])

    assert await _pending(redis, ingest_settings) == 0
    recovery = StreamConsumer(redis, db, ingest_settings, name="qa-restart")
    await recovery.process([(mid, fields)])  # stale delivery from the earlier read
    assert await redis.xlen(ingest_settings.dead_letter_stream) == 1
    assert len(await _failures(db, run_id=run_id)) == 1


async def test_backpressure(
    db: AsyncEngine, redis: Redis, ingest_settings: IngestSettings, runs: RunFactory
) -> None:
    run_id = await runs.create()
    events = golden_events(run_id)
    many = [e.model_copy(update={"id": uuid4()}) for e in events * 5]  # 120 >= lag limit 100
    await publish_events(redis, ingest_settings, many)
    with pytest.raises(BackpressureTimeout):
        await publish_events(redis, ingest_settings, events[:1])
    assert await redis.xlen(ingest_settings.stream) == len(many)  # nothing more was added


async def test_redis_outage(
    db: AsyncEngine, ingest_settings: IngestSettings, runs: RunFactory
) -> None:
    run_id = await runs.create()
    dead = Redis.from_url("redis://127.0.0.1:1/0", socket_connect_timeout=0.5)
    try:
        with pytest.raises(RedisError):
            await publish_events(dead, ingest_settings, golden_events(run_id)[:1])
        stop = asyncio.Event()
        sleeps: list[float] = []

        async def fake_sleep(delay: float) -> None:
            sleeps.append(delay)
            if len(sleeps) >= 3:
                stop.set()

        consumer = StreamConsumer(dead, db, ingest_settings, sleep=fake_sleep)
        stats = await consumer.run(stop=stop)  # backs off instead of crashing
        assert stats.transient_errors == 3
        assert stats.persisted == 0
        assert sleeps == [0.01, 0.02, 0.04]
    finally:
        await dead.aclose()


def test_payload_never_contains_raw_packets() -> None:
    from uuid import UUID

    for ev in golden_events(UUID(int=7)):
        body = json.loads(ev.model_dump_json())
        flat = json.dumps(body).lower()
        assert "payload_printable" not in flat
        assert '"packet"' not in flat
