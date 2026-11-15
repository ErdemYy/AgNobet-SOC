"""Detection worker: Redis Streams consumer group ``detectors``.

It consumes the same stream as the Phase 1 persister through its own
consumer group, so observation persistence and detection are independent. A
detector failure can never block or erase stored observations.

Two kinds of input (ADR-005):

* **Offline recordings** (``pcap_replay`` / ``lab_simulation``) are finite and
  already persisted by the Phase 1 persister. Their stream entries are only
  *triggers*: the worker notes the run and acknowledges the entries. When
  the run is ``persisted``, it evaluates the whole run once from PostgreSQL
  with :func:`replay.evaluate_run`, the same code path as ``agnobet-detect
  replay``, so live and replayed results are identical by construction. No
  window state of a recording is ever checkpointed. A run that is never
  fully persisted is evaluated from what was stored after
  ``run_persist_timeout_seconds`` without activity (``persist_timeout``).
* **Live sensors** stream into the in-memory engine (event-time watermark).

Exactly-once *effect* on top of at-least-once delivery:

* Every ``checkpoint_every`` messages (and whenever the stream is idle or
  signals are ready), :func:`store.commit` writes signals + late records +
  state (live windows, pending and evaluated run ids) in **one** PostgreSQL
  transaction. Only then are the entries XACKed.
* Crash before the commit: the entries stay pending, the previous checkpoint is
  restored, and the entries are redelivered, giving the same state and the
  same deterministic signal ids. Crash after the commit but before XACK: the
  redelivered entries are recognized as duplicates (event ids in the state).
* Own pending entries are re-read only at startup. While running they are
  simply "processed, awaiting checkpoint". Stale entries of *other* consumer
  names are reclaimed only when nothing is uncommitted.
* Poison entries (delivered more than ``max_deliveries`` times, i.e. they
  repeatedly crashed the worker), undecodable entries and per-event processing
  errors go to the detection dead-letter stream and are acknowledged with the
  next checkpoint.
* Transient Redis/PostgreSQL failures back off exponentially without losing
  in-memory work, and the checkpoint is retried.
* A PostgreSQL advisory lock allows one active worker per consumer group
  (detector state cannot be split across workers).
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from redis.asyncio import Redis
from redis.exceptions import RedisError, ResponseError
from redis.typing import StreamIdT
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agnobet_detector import store
from agnobet_detector.config import DetectorSettings, LoadedConfig
from agnobet_detector.engine import Engine, LateRecord, SignalOut
from agnobet_detector.observations import OFFLINE_ORIGINS
from agnobet_detector.replay import evaluate_run
from agnobet_ingest.streams import TRANSIENT_DB_ERRORS, decode_message

log = logging.getLogger("agnobet.detector.worker")

Message = tuple[str, dict[Any, Any]]


class AnotherWorkerActive(Exception):
    """The advisory lock is held by another detection worker."""


class StateMismatch(Exception):
    """The stored checkpoint does not match the running configuration."""


@dataclass(slots=True)
class WorkerStats:
    delivered: int = 0
    processed: int = 0
    duplicates: int = 0
    dead_lettered: int = 0
    reclaimed: int = 0
    checkpoints: int = 0
    signals_inserted: int = 0
    signals_existing: int = 0
    late_recorded: int = 0
    transient_errors: int = 0
    runs_evaluated: int = 0
    already_evaluated: int = 0
    """Entries of a recording that was already evaluated (redelivery or re-publish)."""

    def dump(self) -> dict[str, int]:
        return {k: getattr(self, k) for k in self.__slots__}


def _s(value: Any) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


def _lock_key(group: str) -> int:
    # Stable 63-bit key from the group name (hashtext is not stable across versions).
    return (
        int.from_bytes(hashlib.sha256(f"agnobet-detector:{group}".encode()).digest()[:8], "big")
        >> 1
    )


def _transient(exc: BaseException) -> bool:
    if isinstance(exc, RedisError | ConnectionError | OSError | TimeoutError):
        return True
    if isinstance(exc, DBAPIError) and exc.connection_invalidated:
        return True
    return isinstance(exc, TRANSIENT_DB_ERRORS)


class DetectionWorker:
    def __init__(
        self,
        redis: Redis,
        db: AsyncEngine,
        settings: DetectorSettings,
        loaded: LoadedConfig,
        *,
        discard_state: bool = False,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.redis = redis
        self.db = db
        self.settings = settings
        self.engine = Engine(loaded, settings, clock=clock)
        self.discard_state = discard_state
        self.sleep = sleep
        self.clock = clock
        self.stats = WorkerStats()
        self._uncommitted: list[str] = []
        self._to_ack: list[str] = []
        """Entries of a durable checkpoint whose XACK failed (retried next time)."""
        self._unsaved_signals: list[SignalOut] = []
        self._unsaved_late: list[LateRecord] = []
        self._messages_committed = 0
        self._startup_done = False
        self._lock_conn: AsyncConnection | None = None
        self._failures = 0
        self._last_poll = -1e18
        self._ready = False
        self.loaded = loaded
        self._runs: OrderedDict[str, float] = OrderedDict()
        """Recordings seen on the stream, waiting to be persisted -> last activity."""
        self._evaluated: OrderedDict[str, None] = OrderedDict()
        self.run_outcomes: dict[str, int] = {}

    # ---- setup -------------------------------------------------------------

    async def _ensure_group(self) -> None:
        try:
            await self.redis.xgroup_create(
                self.settings.stream, self.settings.consumer_group, id="0", mkstream=True
            )
        except ResponseError as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    async def _acquire_lock(self) -> None:
        if self._lock_conn is not None and not self._lock_conn.invalidated:
            return
        if self._lock_conn is not None:  # the lock connection died: its session lock is gone
            await self._lock_conn.invalidate()
            await self._lock_conn.close()
            self._lock_conn = None
        conn = await self.db.connect()
        got = await conn.scalar(
            text("SELECT pg_try_advisory_lock(:k)"), {"k": _lock_key(self.settings.consumer_group)}
        )
        if not got:
            await conn.close()
            raise AnotherWorkerActive("another detection worker holds the lock for this group")
        self._lock_conn = conn

    async def setup(self) -> None:
        await self._acquire_lock()
        await self._ensure_group()
        await store.register_detectors(self.db, self.engine)
        saved = await store.load_checkpoint(self.db, self.settings.consumer_name)
        if saved is not None:
            try:
                self.engine.load(saved["state"])
            except (ValueError, KeyError, TypeError) as exc:
                if not self.discard_state:
                    raise StateMismatch(str(exc)) from exc
                log.warning("discarding incompatible detector state", extra={"error": str(exc)})
            else:
                self._messages_committed = int(saved["messages_committed"])
                extra = saved["state"].get("worker", {})
                now = self.clock()
                self._runs = OrderedDict((r, now) for r in extra.get("pending_runs", []))
                self._evaluated = OrderedDict((r, None) for r in extra.get("evaluated_runs", []))
                self.run_outcomes = dict(extra.get("run_outcomes", {}))
        self._ready = True

    def worker_state(self) -> dict[str, Any]:
        return {
            "pending_runs": list(self._runs),
            "evaluated_runs": list(self._evaluated),
            "run_outcomes": dict(self.run_outcomes),
        }

    def _count(self, outcome: str) -> None:
        self.run_outcomes[outcome] = self.run_outcomes.get(outcome, 0) + 1

    async def close(self) -> None:
        """Release the advisory lock. Session-level locks survive a return to the
        connection pool, so unlock explicitly and discard the physical connection."""
        conn, self._lock_conn = self._lock_conn, None
        if conn is None:
            return
        try:
            if not conn.invalidated:
                await conn.scalar(
                    text("SELECT pg_advisory_unlock(:k)"),
                    {"k": _lock_key(self.settings.consumer_group)},
                )
        except Exception:
            log.warning("advisory unlock failed; discarding the connection")
        finally:
            await conn.invalidate()
            await conn.close()

    # ---- stream helpers ----------------------------------------------------

    async def _deliveries(self, ids: list[str]) -> dict[str, int]:
        if not ids:
            return {}
        entries = await self.redis.xpending_range(
            self.settings.stream,
            self.settings.consumer_group,
            min=ids[0],
            max=ids[-1],
            count=len(ids) + 10,
            consumername=self.settings.consumer_name,
        )
        return {_s(e["message_id"]): int(e["times_delivered"]) for e in entries}

    async def _dead_letter(
        self, message_id: str, stage: str, code: str, fields: dict[str, str]
    ) -> None:
        await self.redis.xadd(
            self.settings.dead_letter_stream,
            {
                "original_id": message_id,
                "stage": stage,
                "error_code": code[:64],
                "event_id": fields.get("event_id", "")[:64],
                "run_id": fields.get("run_id", "")[:64],
                "occurred_at": datetime.now(UTC).isoformat(),
            },
            maxlen=self.settings.dead_letter_maxlen,
            approximate=True,
        )
        self.stats.dead_lettered += 1
        self._uncommitted.append(message_id)

    async def _handle(
        self, messages: list[Message], deliveries: dict[str, int] | None = None
    ) -> None:
        for message_id, raw in messages:
            self.stats.delivered += 1
            fields = {_s(k): _s(v) for k, v in raw.items()} if raw else {}
            if deliveries and deliveries.get(message_id, 0) > self.settings.max_deliveries:
                await self._dead_letter(message_id, "retry", "max_deliveries_exceeded", fields)
                continue
            if not raw:
                await self._dead_letter(message_id, "decode", "entry_missing", fields)
                continue
            decoded = decode_message(message_id, raw)
            if decoded.event is None:
                await self._dead_letter(
                    message_id,
                    decoded.error_stage or "decode",
                    decoded.error_code or "invalid",
                    fields,
                )
                continue
            event = decoded.event
            if event.provenance.origin in OFFLINE_ORIGINS and event.source is not None:
                run = str(event.source.run_id)
                if run in self._evaluated:
                    self.stats.already_evaluated += 1
                elif run in self._runs or len(self._runs) < self.settings.max_pending_runs:
                    self._runs[run] = self.clock()
                    self._runs.move_to_end(run)
                else:  # bounded; the run stays persisted and can be replayed explicitly
                    self._count("pending_overflow")
                self.stats.processed += 1
                self._uncommitted.append(message_id)
                continue
            try:
                outcome = self.engine.process(event)
            except Exception as exc:  # a detector bug must not stop detection for everything else
                log.exception("detector processing failed", extra={"message_id": message_id})
                await self._dead_letter(message_id, "detect", type(exc).__name__, fields)
                continue
            if outcome == "duplicate":
                self.stats.duplicates += 1
            self.stats.processed += 1
            self._uncommitted.append(message_id)

    @staticmethod
    def _split(raw: Any) -> list[Message]:
        out: list[Message] = []
        for _stream, entries in raw or []:
            for message_id, fields in entries:
                out.append((_s(message_id), fields if isinstance(fields, dict) else {}))
        return out

    async def _read_own_pending(self) -> int:
        """Startup: entries delivered to this consumer but not committed before a restart."""
        raw: Any = await self.redis.xreadgroup(
            self.settings.consumer_group,
            self.settings.consumer_name,
            {self.settings.stream: "0"},
            count=self.settings.batch_size,
        )
        messages = [m for m in self._split(raw) if m[0] not in set(self._uncommitted)]
        if not messages:
            self._startup_done = True
            return 0
        await self._handle(messages, await self._deliveries([m for m, _ in messages]))
        return len(messages)

    async def _reclaim(self) -> int:
        entries = await self.redis.xpending_range(
            self.settings.stream,
            self.settings.consumer_group,
            min="-",
            max="+",
            count=self.settings.batch_size,
            idle=self.settings.reclaim_idle_ms,
        )
        theirs = [e for e in entries if _s(e["consumer"]) != self.settings.consumer_name]
        if not theirs:
            return 0
        ids: list[StreamIdT] = [_s(e["message_id"]) for e in theirs]
        counts = {_s(e["message_id"]): int(e["times_delivered"]) + 1 for e in theirs}
        raw: Any = await self.redis.xclaim(
            self.settings.stream,
            self.settings.consumer_group,
            self.settings.consumer_name,
            self.settings.reclaim_idle_ms,
            ids,
        )
        claimed: list[Message] = []
        for entry in raw or []:
            message_id, fields = entry
            claimed.append((_s(message_id), fields if isinstance(fields, dict) else {}))
        await self._handle(claimed, counts)
        self.stats.reclaimed += len(claimed)
        return len(claimed)

    # ---- checkpoint --------------------------------------------------------

    async def _poll_runs(self, force: bool) -> None:
        now = self.clock()
        poll_due = now - self._last_poll >= self.settings.run_status_poll_seconds
        if self._runs and (force or poll_due):
            self._last_poll = now
            statuses = await store.run_statuses(self.db, list(self._runs))
            for run, last in list(self._runs.items()):
                status = statuses.get(run, (None, 0))[0]
                idle = now - last >= self.settings.run_persist_timeout_seconds
                if status == "persisted":
                    await self._evaluate(run, "run_persisted")
                elif status == "failed":
                    await self._evaluate(run, "run_failed")
                elif idle and status is not None:
                    await self._evaluate(run, "persist_timeout")
                elif idle:  # no analysis_runs row: nothing persisted to evaluate
                    self._finish_run(run, "run_unknown")
        self.engine.flush_idle()

    async def _evaluate(self, run: str, outcome: str) -> None:
        result = await evaluate_run(self.db, self.loaded, self.settings, UUID(run))
        self._unsaved_signals += result.signals
        self._unsaved_late += result.late
        self.stats.runs_evaluated += 1
        self._finish_run(run, outcome)

    def _finish_run(self, run: str, outcome: str) -> None:
        self._runs.pop(run, None)
        self._evaluated[run] = None
        while len(self._evaluated) > self.settings.max_evaluated_runs:
            self._evaluated.popitem(last=False)
        self._count(outcome)

    async def checkpoint(self, *, idle: bool) -> bool:
        await self._ack()
        await self._poll_runs(force=idle)
        signals, late = self.engine.take()
        self._unsaved_signals += signals
        self._unsaved_late += late
        due = (
            len(self._uncommitted) >= self.settings.checkpoint_every
            or bool(self._unsaved_signals)
            or (idle and bool(self._uncommitted or self._unsaved_late))
        )
        if not due:
            return False
        await self._acquire_lock()
        result = await store.commit(
            self.db,
            self.engine,
            consumer=self.settings.consumer_name,
            signals=self._unsaved_signals,
            late=self._unsaved_late,
            messages_committed=self._messages_committed + len(self._uncommitted),
            worker_state=self.worker_state(),
        )
        self.stats.checkpoints += 1
        self.stats.signals_inserted += result.inserted
        self.stats.signals_existing += result.existing
        self.stats.late_recorded += result.late
        self._messages_committed += len(self._uncommitted)
        self._unsaved_signals, self._unsaved_late = [], []
        self._to_ack += self._uncommitted
        self._uncommitted = []
        await self._ack()
        return True

    async def _ack(self) -> None:
        """Acknowledge durable entries. On failure they are kept and retried; if the
        worker dies first, they are redelivered and recognized as duplicates."""
        while self._to_ack:
            chunk = self._to_ack[:1000]
            await self.redis.xack(self.settings.stream, self.settings.consumer_group, *chunk)
            del self._to_ack[: len(chunk)]

    # ---- loop -------------------------------------------------------------

    async def step(self) -> int:
        if not self._ready:
            await self.setup()
        if not self._startup_done:
            handled = await self._read_own_pending()
            if handled:
                await self.checkpoint(idle=False)
                return handled
        handled = 0
        if not self._uncommitted:
            handled += await self._reclaim()
        raw: Any = await self.redis.xreadgroup(
            self.settings.consumer_group,
            self.settings.consumer_name,
            {self.settings.stream: ">"},
            count=self.settings.batch_size,
            block=self.settings.block_ms,
        )
        messages = self._split(raw)
        await self._handle(messages)
        handled += len(messages)
        await self.checkpoint(idle=handled == 0)
        return handled

    async def run(
        self, *, until_idle: bool = False, stop: asyncio.Event | None = None
    ) -> WorkerStats:
        """Process until stopped. ``until_idle`` returns once the stream is drained,
        every pending recording has been evaluated and everything is committed."""
        while not (stop and stop.is_set()):
            try:
                handled = await self.step()
                self._failures = 0
                # Live sensor partitions stay open by design (watermark-driven), so
                # "idle" means: stream drained, no recording pending, all committed.
                if until_idle and handled == 0 and not self._runs:
                    await self.checkpoint(idle=True)
                    if not self._uncommitted and not self._unsaved_signals:
                        break
            except (AnotherWorkerActive, StateMismatch, store.StateTooLarge):
                raise
            except Exception as exc:
                if not _transient(exc):
                    raise
                await self._backoff(exc)
        return self.stats

    async def _backoff(self, exc: BaseException) -> None:
        self._failures += 1
        self.stats.transient_errors += 1
        delay = min(
            self.settings.retry_max_seconds,
            self.settings.retry_base_seconds * 2 ** (self._failures - 1),
        )
        log.warning(
            "transient dependency failure; backing off",
            extra={"error_type": type(exc).__name__, "delay_s": delay},
        )
        await self.sleep(delay)
