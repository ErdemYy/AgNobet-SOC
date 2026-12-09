"""Redis Streams transport for NetworkEvents.

Delivery semantics: **at-least-once**. A message is acknowledged (XACK) only
after its effect is durable in PostgreSQL (or it was dead-lettered). Crashes
between commit and XACK cause redelivery. Observation IDs are idempotent only
when the durable content matches.

Message fields: ``schema_version``, ``event_id``, ``run_id``, ``payload``
(NetworkEvent JSON). No raw packet data is ever placed on the stream.

Retention: entries are trimmed with ``MAXLEN ~ stream_maxlen``. The publisher
applies back-pressure (waits) while the consumer group lag exceeds
``backpressure_max_lag`` (< ``stream_maxlen``), so unread entries are not trimmed.

Recovery: on every loop the consumer (1) retries its own pending entries
(re-read without XCLAIM while backing off from a transient outage, so outages
do not consume the delivery budget),
(2) reclaims entries idle longer than ``reclaim_idle_ms`` from crashed
consumers via XPENDING + XCLAIM, then (3) reads new entries. Entries delivered
more than ``max_deliveries`` times are dead-lettered instead of retried forever.
"""

from __future__ import annotations

import asyncio
import json
import logging
import socket
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from pydantic import ValidationError
from redis.asyncio import Redis
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import RedisError, ResponseError
from redis.exceptions import TimeoutError as RedisTimeoutError
from sqlalchemy.exc import DBAPIError, IntegrityError, InterfaceError, OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_ingest.config import IngestSettings
from agnobet_ingest.persistence import (
    ObservationConflict,
    insert_observations,
    mark_runs_persisted,
    record_failure,
    record_observation_conflict,
    stream_message_key,
)
from agnobet_schema import NetworkEvent

log = logging.getLogger("agnobet.ingest.streams")

SUPPORTED_SCHEMA_VERSIONS = {"1.1"}
PUBLISH_CHUNK = 500

# Redis serializes the check, append and ACK. The PEL entry identifies an
# outstanding delivery by source stream, group and message ID. A lost reply
# cannot cause a second append on retry after the script completed.
# Lua does not roll back on command errors. Check ACK permissions and the
# group's existence before the first write. A rejected XADD aborts before ACK.
_DEAD_LETTER = """
local source, target = KEYS[1], KEYS[2]
local group, id, limit = ARGV[1], ARGV[2], ARGV[3]
if source == target then
    return redis.error_reply('ERR DLQ must differ from the source stream')
end
local pending = redis.call('XPENDING', source, group, id, id, 1)
if #pending == 0 then return 0 end
if not redis.acl_check_cmd('XACK', source, group, id) then
    return redis.error_reply('NOPERM DLQ handoff requires source XACK permission')
end
redis.call('XADD', target, 'MAXLEN', '~', limit, '*',
    'source_stream', source, 'source_group', group, 'original_id', id,
    unpack(ARGV, 4))
return redis.call('XACK', source, group, id)
"""

# XCLAIM on Redis 7+ removes PEL entries when the payload has been trimmed.
# Keep those entries pending until the failure record and DLQ handoff succeed.
_CLAIM_PRESENT = """
local stream = KEYS[1]
local present, missing = {}, {}
for i = 4, #ARGV do
    local id = ARGV[i]
    if #redis.call('XRANGE', stream, id, id, 'COUNT', 1) == 0 then
        missing[#missing + 1] = id
    else
        present[#present + 1] = id
    end
end
local claimed = {}
if #present > 0 then
    claimed = redis.call('XCLAIM', stream, ARGV[1], ARGV[2], ARGV[3], unpack(present))
end
return {claimed, missing}
"""


class BackpressureTimeout(Exception):
    """Consumers did not catch up within the configured wait."""


# --------------------------------------------------------------------------- group


async def ensure_group(redis: Redis, settings: IngestSettings) -> None:
    """Create the consumer group at the stream start (idempotent)."""
    try:
        await redis.xgroup_create(settings.stream, settings.consumer_group, id="0", mkstream=True)
    except ResponseError as exc:
        if "BUSYGROUP" not in str(exc):
            raise


async def group_lag(redis: Redis, settings: IngestSettings) -> int:
    """Entries not yet delivered to the group (falls back to XLEN)."""
    try:
        groups = await redis.xinfo_groups(settings.stream)
    except ResponseError:
        return 0
    for g in groups:
        if _s(g.get("name")) == settings.consumer_group:
            lag = g.get("lag")
            if isinstance(lag, int):
                return lag
    return int(await redis.xlen(settings.stream))


async def max_group_lag(redis: Redis, settings: IngestSettings) -> int:
    """Largest lag over *all* consumer groups of the stream (Phase 2B).

    The persister and the detection worker read the same stream through
    separate groups. Back-pressure must wait for the slowest of them:
    otherwise ``MAXLEN`` trimming could silently drop entries a lagging group
    has not read yet. A stopped detector therefore eventually blocks
    publishing (``BackpressureTimeout``, fail loud); ``agnobet-detect detach``
    removes its group when detection is intentionally disabled.
    """
    try:
        groups = await redis.xinfo_groups(settings.stream)
    except ResponseError:
        return 0
    if not groups:
        return 0
    worst = 0
    length: int | None = None
    for g in groups:
        lag = g.get("lag")
        if not isinstance(lag, int):  # unknown after deletions/trimming: assume worst case
            if length is None:
                length = int(await redis.xlen(settings.stream))
            lag = length
        worst = max(worst, lag)
    return worst


def _s(value: Any) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


Message = tuple[str, dict[Any, Any]]


def _split_messages(raw: Any) -> tuple[list[Message], list[str]]:
    """Normalise a redis-py ``[(id, fields), ...]`` reply into (messages, ids of
    entries whose data is gone). Redis reports trimmed/deleted entries that are
    still pending with ``None`` fields."""
    out: list[Message] = []
    missing: list[str] = []
    for entry in raw or []:
        message_id, fields = entry
        if isinstance(fields, dict) and fields:
            out.append((_s(message_id), fields))
        else:
            missing.append(_s(message_id))
    return out, missing


def _messages(raw: Any) -> list[Message]:
    return _split_messages(raw)[0]


# --------------------------------------------------------------------------- publish


async def publish_events(
    redis: Redis, settings: IngestSettings, events: Iterable[NetworkEvent]
) -> int:
    """XADD every event (bounded stream). Raises RedisError / BackpressureTimeout."""
    await ensure_group(redis, settings)
    batch: list[NetworkEvent] = []
    published = 0

    async def flush() -> None:
        nonlocal published
        waited = 0.0
        while await max_group_lag(redis, settings) >= settings.backpressure_max_lag:
            if waited >= settings.backpressure_wait_seconds:
                raise BackpressureTimeout("consumer group lag stayed above the limit")
            await asyncio.sleep(0.5)
            waited += 0.5
        pipe = redis.pipeline(transaction=False)
        for event in batch:
            src = event.source
            pipe.xadd(
                settings.stream,
                {
                    "schema_version": event.schema_version,
                    "event_id": str(event.id),
                    "run_id": str(src.run_id) if src else "",
                    "payload": event.model_dump_json(),
                },
                maxlen=settings.stream_maxlen,
                approximate=True,
            )
        await pipe.execute()
        published += len(batch)
        batch.clear()

    for event in events:
        batch.append(event)
        if len(batch) >= PUBLISH_CHUNK:
            await flush()
    if batch:
        await flush()
    return published


# --------------------------------------------------------------------------- consume


@dataclass(slots=True)
class ConsumerStats:
    delivered: int = 0
    persisted: int = 0
    duplicates: int = 0
    dead_lettered: int = 0
    reclaimed: int = 0
    transient_errors: int = 0
    batches: int = 0


@dataclass(slots=True)
class _Decoded:
    message_id: str
    event: NetworkEvent | None = None
    error_stage: str | None = None
    error_code: str | None = None
    run_id: UUID | None = None
    event_id: UUID | None = None
    deliveries: int | None = None
    content_conflict: ObservationConflict | None = None


def _uuid(value: str | None) -> UUID | None:
    try:
        return UUID(value) if value else None
    except ValueError:
        return None


def decode_message(message_id: str, fields: dict[Any, Any]) -> _Decoded:
    """Validate one stream entry. Never raises; failures are classified."""
    f = {_s(k): _s(v) for k, v in fields.items()}
    out = _Decoded(message_id, run_id=_uuid(f.get("run_id")), event_id=_uuid(f.get("event_id")))
    if f.get("schema_version") not in SUPPORTED_SCHEMA_VERSIONS:
        out.error_stage, out.error_code = "decode", "unsupported_schema_version"
        return out
    payload = f.get("payload")
    if not payload:
        out.error_stage, out.error_code = "decode", "missing_payload"
        return out
    try:
        json.loads(payload)
    except json.JSONDecodeError:
        out.error_stage, out.error_code = "decode", "invalid_json"
        return out
    try:
        out.event = NetworkEvent.model_validate_json(payload)
    except ValidationError:
        out.error_stage, out.error_code = "validate", "contract_violation"
        return out
    if (
        out.event.source is None
        or str(out.event.id) != f.get("event_id")
        or out.event.source.run_id != out.run_id
        or out.event.source.schema_version != out.event.schema_version
    ):
        out.event = None
        out.error_stage, out.error_code = "validate", "envelope_mismatch"
    return out


TRANSIENT_DB_ERRORS = (OperationalError, InterfaceError, OSError, ConnectionError, TimeoutError)


def _is_transient(exc: BaseException) -> bool:
    if isinstance(exc, IntegrityError):
        return False
    if isinstance(exc, DBAPIError) and exc.connection_invalidated:
        return True
    return isinstance(exc, TRANSIENT_DB_ERRORS)


@dataclass
class StreamConsumer:
    redis: Redis
    engine: AsyncEngine
    settings: IngestSettings
    name: str = field(default_factory=lambda: f"{socket.gethostname()}-{uuid4().hex[:8]}")
    stats: ConsumerStats = field(default_factory=ConsumerStats)
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
    _failures: int = 0
    _in_backoff: bool = False

    # ---- dead letter -------------------------------------------------------

    async def _dead_letter(self, items: list[_Decoded]) -> None:
        if not items:
            return
        pending = [
            (
                d,
                stream_message_key(
                    self.settings.stream_namespace, self.settings.stream, d.message_id
                ),
            )
            for d in items
        ]
        async with AsyncSession(self.engine) as session, session.begin():
            for d, source_key in pending:
                await record_failure(
                    session,
                    stage=d.error_stage or "retry",
                    error_code=d.error_code or "unknown",
                    stream_message_id=source_key,
                    run_id=d.run_id,
                    event_id=d.event_id,
                    record_sha256=d.event.source.record_sha256
                    if d.event and d.event.source
                    else None,
                    delivery_count=d.deliveries,
                )
                if d.content_conflict is not None:
                    if d.event_id is None:
                        raise ValueError("content conflict is missing its event ID")
                    await record_observation_conflict(
                        session, source_key, d.event_id, d.content_conflict
                    )
        moved = 0
        for d, source_key in pending:
            acknowledged = int(
                await self.redis.eval(
                    _DEAD_LETTER,
                    2,
                    self.settings.stream,
                    self.settings.dead_letter_stream,
                    self.settings.consumer_group,
                    d.message_id,
                    str(self.settings.dead_letter_maxlen),
                    "source_namespace",
                    self.settings.stream_namespace,
                    "source_message_key",
                    source_key,
                    "stage",
                    d.error_stage or "retry",
                    "error_code",
                    d.error_code or "unknown",
                    "run_id",
                    str(d.run_id or ""),
                    "event_id",
                    str(d.event_id or ""),
                    "deliveries",
                    str(d.deliveries or ""),
                    "occurred_at",
                    datetime.now(UTC).isoformat(),
                )
            )
            moved += acknowledged
            self.stats.dead_lettered += acknowledged
        if moved:
            log.warning(
                "messages dead-lettered",
                extra={"count": moved, "codes": sorted({d.error_code or "" for d in items})},
            )

    # ---- persistence -------------------------------------------------------

    async def _persist(self, good: list[_Decoded]) -> list[_Decoded]:
        """Insert valid events in one transaction. On a constraint violation,
        retry one by one (savepoints) to isolate poison messages. Returns the
        messages that must be dead-lettered. Transient errors propagate."""
        events = [d.event for d in good if d.event is not None]
        try:
            async with AsyncSession(self.engine) as session, session.begin():
                inserted = await insert_observations(session, events)
                await mark_runs_persisted(session, {e.source.run_id for e in events if e.source})
            self.stats.persisted += inserted
            self.stats.duplicates += len(events) - inserted
            return []
        except (IntegrityError, ObservationConflict):
            pass
        poison: list[_Decoded] = []
        persisted, duplicates = 0, 0
        async with AsyncSession(self.engine) as session, session.begin():
            for d in good:
                if d.event is None:
                    continue
                try:
                    async with session.begin_nested():
                        n = await insert_observations(session, [d.event])
                    persisted += n
                    duplicates += 1 - n
                except IntegrityError:
                    d.error_stage, d.error_code = "persist", "constraint_violation"
                    poison.append(d)
                except ObservationConflict as exc:
                    d.error_stage, d.error_code = "persist", str(exc)
                    d.content_conflict = exc
                    poison.append(d)
            bad_ids = {d.message_id for d in poison}
            await mark_runs_persisted(
                session,
                {
                    d.event.source.run_id
                    for d in good
                    if d.event and d.event.source and d.message_id not in bad_ids
                },
            )
        self.stats.persisted += persisted
        self.stats.duplicates += duplicates
        return poison

    async def process(self, messages: list[Message]) -> None:
        """Validate, persist, dead-letter and acknowledge one batch."""
        if not messages:
            return
        self.stats.batches += 1
        self.stats.delivered += len(messages)
        decoded = [decode_message(_s(mid), fields) for mid, fields in messages]
        bad = [d for d in decoded if d.event is None]
        good = [d for d in decoded if d.event is not None]
        poison = await self._persist(good) if good else []
        await self._dead_letter(bad + poison)
        poison_ids = {d.message_id for d in poison}
        ok_ids = [d.message_id for d in good if d.message_id not in poison_ids]
        if ok_ids:
            await self.redis.xack(self.settings.stream, self.settings.consumer_group, *ok_ids)

    # ---- pending / reclaim ---------------------------------------------------

    async def _pending(self, *, own: bool) -> list[tuple[str, int]]:
        kwargs: dict[str, Any] = {"min": "-", "max": "+", "count": self.settings.batch_size}
        if own:
            kwargs["consumername"] = self.name
        else:
            kwargs["idle"] = self.settings.reclaim_idle_ms
        entries = await self.redis.xpending_range(
            self.settings.stream, self.settings.consumer_group, **kwargs
        )
        out = []
        for e in entries:
            if not own and _s(e["consumer"]) == self.name:
                continue
            out.append((_s(e["message_id"]), int(e["times_delivered"])))
        return out

    async def _fetch(
        self, ids: list[str], min_idle: int, *, claim: bool
    ) -> tuple[list[Message], list[str]]:
        """Load pending entries. ``claim=True`` uses XCLAIM (takes ownership and
        increments the delivery counter); ``claim=False`` re-reads entries this
        consumer already owns with XRANGE, which does not count as a delivery."""
        if claim:
            rows, missing = await self.redis.eval(
                _CLAIM_PRESENT,
                1,
                self.settings.stream,
                self.settings.consumer_group,
                self.name,
                str(min_idle),
                *ids,
            )
            claimed: list[Message] = []
            for mid, fields in rows:
                values = iter(fields)
                claimed.append((_s(mid), dict(zip(values, values, strict=True))))
            return claimed, [_s(mid) for mid in missing]
        pipe = self.redis.pipeline(transaction=False)
        for own_id in ids:
            pipe.xrange(self.settings.stream, own_id, own_id)
        rows = await pipe.execute()
        return _split_messages(
            [found[0] if found else (i, None) for i, found in zip(ids, rows, strict=True)]
        )

    async def _retry(
        self, pending: list[tuple[str, int]], min_idle: int, *, claim: bool = True
    ) -> int:
        if not pending:
            return 0
        exhausted = [(m, n) for m, n in pending if n >= self.settings.max_deliveries]
        retry = [m for m, n in pending if n < self.settings.max_deliveries]
        if exhausted:
            dead = []
            for mid, n in exhausted:
                rows = _messages(await self.redis.xrange(self.settings.stream, mid, mid))
                d = decode_message(mid, rows[0][1]) if rows else _Decoded(mid)
                d.event, d.deliveries = None, n
                d.error_stage, d.error_code = "retry", "max_deliveries_exceeded"
                dead.append(d)
            await self._dead_letter(dead)
        if not retry:
            return len(exhausted)
        claimed, missing = await self._fetch(retry, min_idle, claim=claim)
        # Pending entries whose data was trimmed can never be processed: record
        # and acknowledge them instead of leaving them in the PEL forever.
        await self._dead_letter(
            [_Decoded(m, error_stage="retry", error_code="entry_missing") for m in missing]
        )
        await self.process(claimed)
        return len(exhausted) + len(claimed) + len(missing)

    # ---- main loop -------------------------------------------------------------

    async def step(self) -> int:
        """One consumer iteration. Returns the number of entries handled."""
        # While backing off from a transient dependency failure, own pending
        # entries are re-read without XCLAIM so an outage does not exhaust their
        # delivery budget (which would dead-letter valid events). After a
        # restart (or a successful step) XCLAIM counts the redelivery, so a
        # message that keeps crashing the consumer still reaches max_deliveries.
        handled = await self._retry(await self._pending(own=True), 0, claim=not self._in_backoff)
        others = await self._pending(own=False)
        if others:
            n = await self._retry(others, self.settings.reclaim_idle_ms)
            self.stats.reclaimed += n
            handled += n
        resp: Any = await self.redis.xreadgroup(
            self.settings.consumer_group,
            self.name,
            {self.settings.stream: ">"},
            count=self.settings.batch_size,
            block=self.settings.block_ms,
        )
        deliveries = resp or []
        if any(_s(stream) != self.settings.stream for stream, _ in deliveries):
            raise ResponseError("unexpected stream in consumer group read")
        for _, raw in deliveries:
            messages, missing = _split_messages(raw)
            await self._dead_letter(
                [_Decoded(m, error_stage="decode", error_code="entry_missing") for m in missing]
            )
            await self.process(messages)
            handled += len(messages) + len(missing)
        return handled

    async def run(
        self, *, until_idle: bool = False, stop: asyncio.Event | None = None
    ) -> ConsumerStats:
        group_ready = False
        while not (stop and stop.is_set()):
            try:
                if not group_ready:  # inside the loop: a Redis outage at start is retried
                    await ensure_group(self.redis, self.settings)
                    group_ready = True
                handled = await self.step()
                self._failures, self._in_backoff = 0, False
                if until_idle and handled == 0:
                    break
            except (RedisConnectionError, RedisTimeoutError, RedisError) as exc:
                await self._backoff("redis", exc)
            except Exception as exc:
                if not _is_transient(exc):
                    raise
                await self._backoff("database", exc)
        return self.stats

    async def _backoff(self, dependency: str, exc: BaseException) -> None:
        self._failures += 1
        self._in_backoff = True
        self.stats.transient_errors += 1
        delay = min(
            self.settings.retry_max_seconds,
            self.settings.retry_base_seconds * 2 ** (self._failures - 1),
        )
        log.warning(
            "transient dependency failure; backing off",
            extra={"dependency": dependency, "error_type": type(exc).__name__, "delay_s": delay},
        )
        await self.sleep(delay)
