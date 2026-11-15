"""Intelligence worker: refreshes providers and matches indicators.

One :meth:`IntelWorker.cycle`:

1. sync the provider registry from configuration (keys present → configured);
2. run refreshes queued by admins (``POST …/refresh``) and, in scheduled mode,
   providers whose ``refresh_interval_seconds`` elapsed (documented
   scheduler: ``agnobet-intel run``; one-shot: ``agnobet-intel refresh``);
3. expire provider-dated records;
4. match (new observations + retro-hunt of changed indicators), withdraw
   matches without active sources, emit justified signals — in **one**
   transaction together with the watermarks, so a crash or database outage
   rolls the step back and the next cycle repeats it (idempotent ids);
5. heartbeat.

The API never makes outbound connections; only this worker does.
A PostgreSQL advisory lock allows one worker.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agnobet_api.intel_models import IntelProvider, IntelState
from agnobet_ingest.streams import TRANSIENT_DB_ERRORS
from agnobet_intel import matcher, signals, store
from agnobet_intel.config import IntelSettings, LoadedConfig
from agnobet_intel.fetch import SafeFetcher
from agnobet_intel.refresh import Outcome, due, run_refresh

log = logging.getLogger("agnobet.intel.worker")


class AnotherWorkerActive(Exception):
    pass


def lock_key() -> int:
    return int.from_bytes(hashlib.sha256(b"agnobet-intel").digest()[:8], "big") >> 1


def transient(exc: BaseException) -> bool:
    if isinstance(exc, ConnectionError | OSError | TimeoutError):
        return True
    if isinstance(exc, DBAPIError) and exc.connection_invalidated:
        return True
    return isinstance(exc, TRANSIENT_DB_ERRORS)


@dataclass(slots=True)
class CycleStats:
    refreshes: list[dict[str, Any]] = field(default_factory=list)
    expired: int = 0
    match: dict[str, int] = field(default_factory=dict)
    signals_inserted: int = 0
    matches_linked: int = 0

    def dump(self) -> dict[str, Any]:
        return {
            "refreshes": self.refreshes,
            "expired": self.expired,
            "match": self.match,
            "signals_inserted": self.signals_inserted,
            "matches_linked": self.matches_linked,
        }


class IntelWorker:
    def __init__(
        self,
        db: AsyncEngine,
        settings: IntelSettings,
        loaded: LoadedConfig,
        *,
        fetcher: SafeFetcher | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        before_commit: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        self.db = db
        self.settings = settings
        self.loaded = loaded
        self.fetcher = fetcher or SafeFetcher(settings)
        self.sleep = sleep
        self.before_commit = before_commit
        """Test hook inside the matching transaction (crash injection)."""
        self._lock: AsyncConnection | None = None
        self._failures = 0

    async def acquire(self) -> None:
        if self._lock is not None and not self._lock.invalidated:
            return
        conn = await self.db.connect()
        if not await conn.scalar(text("SELECT pg_try_advisory_lock(:k)"), {"k": lock_key()}):
            await conn.close()
            raise AnotherWorkerActive("another intel worker holds the lock")
        self._lock = conn

    async def close(self) -> None:
        conn, self._lock = self._lock, None
        if conn is None:
            return
        try:
            if not conn.invalidated:
                await conn.scalar(text("SELECT pg_advisory_unlock(:k)"), {"k": lock_key()})
        finally:
            await conn.invalidate()
            await conn.close()

    async def refresh(self, provider_id: str, trigger: str = "cli") -> Outcome:
        async with self.db.begin() as conn:
            await store.sync_providers(conn, self.loaded, self.settings)
            rid = await store.queue_refresh(conn, provider_id, trigger, None)
        return await run_refresh(
            self.db, self.loaded, self.settings, self.fetcher, rid, provider_id
        )

    async def run_queued(self, *, scheduled: bool) -> list[Outcome]:
        async with self.db.begin() as conn:
            await store.sync_providers(conn, self.loaded, self.settings)
            claimed = await store.claim_queued(conn)
            for rid, _ in claimed:
                await store.start(conn, rid)
            if scheduled:
                now = datetime.now(UTC)
                rows = (await conn.execute(select(IntelProvider.__table__))).all()
                busy = {pid for _, pid in claimed}
                for row in rows:
                    if row.id not in busy and due(row, now):
                        claimed.append(
                            (await store.queue_refresh(conn, row.id, "schedule", None), row.id)
                        )
        outs = []
        for rid, pid in claimed:
            outs.append(
                await run_refresh(self.db, self.loaded, self.settings, self.fetcher, rid, pid)
            )
        return outs

    async def match(self, *, full: bool = False) -> CycleStats:
        """``full`` ignores the watermarks (complete, idempotent re-scan)."""
        stats = CycleStats()
        cfg = self.loaded.config
        now = datetime.now(UTC)
        async with self.db.begin() as conn:
            stats.expired = await store.sweep_expired(conn, now)
            state = (
                await conn.execute(
                    select(IntelState.__table__).where(
                        IntelState.consumer == self.settings.consumer_name
                    )
                )
            ).first()
            ms = await matcher.match(
                conn,
                now=now,
                min_sources=cfg.matching.min_active_sources,
                observations_since=None if full or not state else state.observation_watermark,
                indicators_since=None if full or not state else state.indicator_watermark,
                overlap=timedelta(seconds=cfg.matching.observation_overlap_seconds),
            )
            stats.match = ms.dump()
            stats.signals_inserted, stats.matches_linked = await signals.emit(
                conn, cfg, cfg.config_version
            )
            obs_wm = await conn.scalar(text("SELECT max(persisted_at) FROM network_observations"))
            values = {
                "consumer": self.settings.consumer_name,
                "observation_watermark": obs_wm or (state.observation_watermark if state else None),
                "indicator_watermark": now,
                "config_version": cfg.config_version,
                "stats": stats.dump(),
                "updated_at": now,
            }
            await conn.execute(
                insert(IntelState)
                .values(values)
                .on_conflict_do_update(
                    index_elements=["consumer"],
                    set_={k: v for k, v in values.items() if k != "consumer"},
                )
            )
            if self.before_commit is not None:
                await self.before_commit()
        return stats

    async def cycle(self, *, scheduled: bool) -> CycleStats:
        await self.acquire()
        outs = await self.run_queued(scheduled=scheduled)
        stats = await self.match()
        stats.refreshes = [
            {"provider": o.provider_id, "status": o.status, "error": o.error_code, **o.counts}
            for o in outs
        ]
        return stats

    async def run(self, *, once: bool = False, stop: asyncio.Event | None = None) -> CycleStats:
        last = CycleStats()
        while not (stop and stop.is_set()):
            try:
                last = await self.cycle(scheduled=True)
                self._failures = 0
                if once:
                    break
                await self.sleep(self.settings.poll_seconds)
            except AnotherWorkerActive:
                raise
            except Exception as exc:
                if not transient(exc):
                    raise
                self._failures += 1
                delay = min(
                    self.settings.retry_max_seconds,
                    self.settings.retry_base_seconds * 2 ** (self._failures - 1),
                )
                log.warning(
                    "transient failure; backing off", extra={"error_type": type(exc).__name__}
                )
                await self.sleep(delay)
        return last
