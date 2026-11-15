"""Correlation worker: consumes *persisted* detection signals from PostgreSQL.

Why PostgreSQL and not a Redis stream (ADR-006 §5): the detection worker
already commits every signal durably in ``detection_signals``. Publishing it
again to a stream would be a dual write (signal committed, publish lost, or
the reverse) needing its own outbox. Instead, the signal table *is* the
outbox: the correlator selects signals without a ``correlation_processed``
row (an anti-join, so commit order and late inserts cannot be skipped the
way a timestamp cursor could), and processes each one in its own
transaction that also writes the marker. Commit = acknowledgement.

* Restart / crash: uncommitted work is rolled back; unmarked signals are
  selected again. Nothing is acknowledged before it is durable.
* Database interruption: transient errors back off exponentially; the
  in-flight signal is retried.
* One active worker (PostgreSQL advisory lock) keeps incident decisions
  serial and deterministic.
* No unbounded in-memory state: each signal's context is read from the
  database; batches are bounded by ``batch_size``.
* Latency: a signal is correlated within ``poll_seconds`` of its commit while
  the worker is idle (no wake-up channel; documented trade-off).
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agnobet_api.incident_models import CorrelationState
from agnobet_correlator import store
from agnobet_correlator.config import CorrelatorSettings, LoadedConfig
from agnobet_correlator.entities import EntityResolver
from agnobet_ingest.streams import TRANSIENT_DB_ERRORS

log = logging.getLogger("agnobet.correlator.worker")
LOCK_NAME = "agnobet-correlator"


class AnotherWorkerActive(Exception):
    """The advisory lock is held by another correlation worker."""


@dataclass(slots=True)
class WorkerStats:
    processed: int = 0
    transient_errors: int = 0
    reconsidered: int = 0
    outcomes: dict[str, int] = field(default_factory=dict)
    incidents_touched: int = 0
    latency_ms_max: float = 0.0
    """Largest commit-to-correlation delay seen (``detection_signals.created_at`` → now)."""

    def dump(self) -> dict[str, Any]:
        return {
            "processed": self.processed,
            "transient_errors": self.transient_errors,
            "reconsidered": self.reconsidered,
            "outcomes": dict(sorted(self.outcomes.items())),
            "incidents_touched": self.incidents_touched,
            "latency_ms_max": round(self.latency_ms_max, 1),
        }


def lock_key() -> int:
    return int.from_bytes(hashlib.sha256(LOCK_NAME.encode()).digest()[:8], "big") >> 1


def transient(exc: BaseException) -> bool:
    if isinstance(exc, ConnectionError | OSError | TimeoutError):
        return True
    if isinstance(exc, DBAPIError) and exc.connection_invalidated:
        return True
    return isinstance(exc, TRANSIENT_DB_ERRORS)


class CorrelationWorker:
    def __init__(
        self,
        db: AsyncEngine,
        settings: CorrelatorSettings,
        loaded: LoadedConfig,
        *,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        before_commit: Callable[[Any], Awaitable[None]] | None = None,
    ) -> None:
        self.db = db
        self.settings = settings
        self.loaded = loaded
        self.resolver = EntityResolver(loaded.config.entity)
        self.sleep = sleep
        self.clock = clock
        self.before_commit = before_commit
        """Test hook: runs inside the transaction just before commit (crash injection)."""
        self.stats = WorkerStats()
        self._lock_conn: AsyncConnection | None = None
        self._failures = 0

    # ---- lock ---------------------------------------------------------------

    async def acquire(self) -> None:
        if self._lock_conn is not None and not self._lock_conn.invalidated:
            return
        if self._lock_conn is not None:
            await self._lock_conn.invalidate()
            await self._lock_conn.close()
            self._lock_conn = None
        conn = await self.db.connect()
        got = await conn.scalar(text("SELECT pg_try_advisory_lock(:k)"), {"k": lock_key()})
        if not got:
            await conn.close()
            raise AnotherWorkerActive("another correlation worker holds the lock")
        self._lock_conn = conn

    async def close(self) -> None:
        conn, self._lock_conn = self._lock_conn, None
        if conn is None:
            return
        try:
            if not conn.invalidated:
                await conn.scalar(text("SELECT pg_advisory_unlock(:k)"), {"k": lock_key()})
        except Exception:
            log.warning("advisory unlock failed; discarding the connection")
        finally:
            await conn.invalidate()
            await conn.close()

    # ---- processing ---------------------------------------------------------

    async def _one(self, row: Any, *, replay: bool = False) -> store.Result:
        for attempt in range(3):
            try:
                async with self.db.begin() as conn:
                    scopes = await store.scope_domains(conn, [row])
                    now = self.clock()
                    result = await store.process_signal(
                        conn, row, scopes[row.id], self.loaded, self.resolver, now, replay=replay
                    )
                    if self.before_commit is not None:
                        await self.before_commit(row)
                return result
            except store.Reconsider:
                self.stats.reconsidered += 1
                if attempt == 2:
                    raise
        raise AssertionError("unreachable")  # pragma: no cover

    def _record(self, row: Any, result: store.Result) -> None:
        self.stats.processed += 1
        self.stats.outcomes[result.outcome] = self.stats.outcomes.get(result.outcome, 0) + 1
        if result.outcome in {"created", "attached", "closed_related"}:
            self.stats.incidents_touched += 1
        created = getattr(row, "created_at", None)
        if isinstance(created, datetime):
            delay = (self.clock() - created).total_seconds() * 1000
            self.stats.latency_ms_max = max(self.stats.latency_ms_max, delay)

    async def step(self) -> int:
        await self.acquire()
        async with self.db.connect() as conn:
            rows = await store.fetch_unprocessed(conn, self.settings.batch_size)
        for row in rows:
            result = await self._one(row)
            self._record(row, result)
        return len(rows)

    async def heartbeat(self) -> None:
        values = {
            "consumer": self.settings.consumer_name,
            "config_version": self.loaded.config.config_version,
            "config_sha256": self.loaded.sha256,
            "stats": self.stats.dump(),
            "updated_at": self.clock(),
        }
        async with self.db.begin() as conn:
            await conn.execute(
                insert(CorrelationState)
                .values(values)
                .on_conflict_do_update(
                    index_elements=["consumer"],
                    set_={k: v for k, v in values.items() if k != "consumer"},
                )
            )

    async def run(
        self, *, until_idle: bool = False, stop: asyncio.Event | None = None
    ) -> WorkerStats:
        last_beat = -1e18
        while not (stop and stop.is_set()):
            try:
                handled = await self.step()
                self._failures = 0
                if handled == 0 or time.monotonic() - last_beat > 30:
                    await self.heartbeat()
                    last_beat = time.monotonic()
                if handled == 0:
                    if until_idle:
                        break
                    await self.sleep(self.settings.poll_seconds)
            except AnotherWorkerActive:
                raise
            except Exception as exc:
                if not transient(exc):
                    raise
                await self._backoff(exc)
        return self.stats

    async def replay(self, rows: list[Any], *, dry_run: bool) -> list[store.Result]:
        """Re-evaluate already processed signals (controlled replay). Idempotent:
        existing incidents and memberships are found, not duplicated. ``dry_run``
        evaluates inside a transaction that is rolled back."""
        await self.acquire()
        out: list[store.Result] = []
        for row in rows:
            if dry_run:
                async with self.db.connect() as conn:
                    trans = await conn.begin()
                    try:
                        scopes = await store.scope_domains(conn, [row])
                        out.append(
                            await store.process_signal(
                                conn,
                                row,
                                scopes[row.id],
                                self.loaded,
                                self.resolver,
                                self.clock(),
                                replay=True,
                            )
                        )
                    finally:
                        await trans.rollback()
            else:
                out.append(await self._one(row, replay=True))
        return out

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
