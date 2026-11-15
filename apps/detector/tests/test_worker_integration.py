"""Detection worker against REAL Redis + PostgreSQL (marker ``integration``).

Each test uses its own stream, consumer group, consumer name and analysis
run, and deletes every row it created. Crash points are simulated by raising
from the exact step (commit / XACK), the same effect as a killed process.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from redis.asyncio import Redis
from sqlalchemy import delete, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.config import Settings
from agnobet_api.db import create_engine
from agnobet_api.detection_models import DetectionCheckpoint, DetectionSignalRecord
from agnobet_api.telemetry_models import AnalysisRun
from agnobet_detector import store
from agnobet_detector.config import DetectorSettings, LoadedConfig, load_config
from agnobet_detector.replay import replay_runs
from agnobet_detector.worker import AnotherWorkerActive, DetectionWorker
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.persistence import insert_observations
from agnobet_ingest.streams import StreamConsumer, max_group_lag, publish_events
from agnobet_schema import NetworkEvent

from .conftest import flow

pytestmark = pytest.mark.integration


class Crash(Exception):
    """Stands in for a killed process at a precise point."""


@pytest.fixture
def live() -> Settings:
    if os.environ.get("AGNOBET_SKIP_INTEGRATION") == "1":
        pytest.skip("integration tests disabled via AGNOBET_SKIP_INTEGRATION=1")
    return Settings()


@pytest.fixture
async def db(live: Settings) -> AsyncIterator[AsyncEngine]:
    engine = create_engine(live)
    yield engine
    await engine.dispose()


@pytest.fixture
async def redis(live: Settings) -> AsyncIterator[Redis]:
    client = Redis.from_url(live.redis_url.get_secret_value())
    yield client
    await client.aclose()


class Env:
    def __init__(self, db: AsyncEngine, redis: Redis) -> None:
        tag = uuid4().hex[:10]
        self.db, self.redis, self.tag = db, redis, tag
        self.run_id = uuid4()
        self.settings = DetectorSettings(
            _env_file=None,
            stream=f"agnobet:test:{tag}:events",
            consumer_group=f"det-{tag}",
            consumer_name=f"detector-{tag}",
            dead_letter_stream=f"agnobet:test:{tag}:det-dlq",
            block_ms=20,
            checkpoint_every=1000,
            run_status_poll_seconds=0.01,
            retry_base_seconds=0.001,
            retry_max_seconds=0.01,
        )
        self.ingest = IngestSettings(
            _env_file=None,
            stream=self.settings.stream,
            consumer_group=f"persist-{tag}",
            dead_letter_stream=f"agnobet:test:{tag}:dlq",
        )
        self.loaded: LoadedConfig = load_config()

    def scan(self) -> list[NetworkEvent]:
        return [
            flow(
                "10.30.0.66",
                "10.30.0.80",
                p,
                1 + i * 0.1,
                sport=40000 + i,
                state="REJ",
                run_id=self.run_id,
                salt=self.tag,
            )
            for i, p in enumerate(range(20, 60))
        ]

    async def add_run(self, published: int, status: str = "published") -> None:
        async with AsyncSession(self.db) as s, s.begin():
            s.add(
                AnalysisRun(
                    id=self.run_id,
                    status=status,
                    classification="lab_fixture",
                    origin="lab_simulation",
                    pcap_name="t.pcap",
                    pcap_sha256="1" * 64,
                    pcap_size_bytes=1,
                    pcap_format="pcap",
                    packet_count=1,
                    started_at=datetime.now(UTC),
                    expected_events=published,
                    published_events=published,
                    engine_records={},
                    normalization={},
                )
            )

    async def ingest_run(self, events: list[NetworkEvent], expected: int | None = None) -> None:
        """Publish like ``analyze`` and persist with the REAL Phase 1 consumer
        (its own group), which flips the run to ``persisted``."""
        await self.add_run(len(events) if expected is None else expected)
        assert await publish_events(self.redis, self.ingest, events) == len(events)
        stats = await StreamConsumer(self.redis, self.db, self.ingest).run(until_idle=True)
        assert stats.persisted == len(events)

    def worker(self, **kw: Any) -> DetectionWorker:
        async def no_sleep(_: float) -> None:
            return None

        return DetectionWorker(
            self.redis, self.db, self.settings, self.loaded, sleep=no_sleep, **kw
        )

    async def signals(self) -> list[DetectionSignalRecord]:
        async with AsyncSession(self.db) as s:
            return list(
                (
                    await s.scalars(
                        select(DetectionSignalRecord).where(
                            DetectionSignalRecord.partition == f"run:{self.run_id}"
                        )
                    )
                ).all()
            )

    async def pending(self) -> int:
        info = await self.redis.xpending(self.settings.stream, self.settings.consumer_group)
        return int(info["pending"])

    async def cleanup(self) -> None:
        async with AsyncSession(self.db) as s, s.begin():
            await s.execute(
                delete(DetectionSignalRecord).where(
                    DetectionSignalRecord.partition == f"run:{self.run_id}"
                )
            )
            await s.execute(
                delete(DetectionCheckpoint).where(
                    DetectionCheckpoint.consumer == self.settings.consumer_name
                )
            )
            await s.execute(delete(AnalysisRun).where(AnalysisRun.id == self.run_id))
        await self.redis.delete(
            self.settings.stream, self.settings.dead_letter_stream, self.ingest.dead_letter_stream
        )


@pytest.fixture
async def env(db: AsyncEngine, redis: Redis) -> AsyncIterator[Env]:
    e = Env(db, redis)
    yield e
    await e.cleanup()


async def _drain(env: Env, worker: DetectionWorker) -> None:
    try:
        await worker.run(until_idle=True)
    finally:
        await worker.close()


async def test_end_to_end_signal_from_stream(env: Env) -> None:
    await env.ingest_run(env.scan())
    w = env.worker()
    await _drain(env, w)
    [sig] = await env.signals()
    assert (sig.detector_id, sig.rule, sig.evidence_count) == ("port_scan", "vertical", 40)
    assert sig.is_synthetic is True
    assert w.stats.processed == 40
    assert w.stats.runs_evaluated == 1
    assert w.run_outcomes == {"run_persisted": 1}
    assert await env.pending() == 0
    saved = await store.load_checkpoint(env.db, env.settings.consumer_name)
    assert saved is not None
    assert saved["messages_committed"] == 40


async def test_crash_before_commit_is_redelivered_without_duplicates(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    await env.ingest_run(env.scan())
    real_commit = store.commit

    async def crash(*a: Any, **k: Any) -> Any:
        raise Crash

    monkeypatch.setattr(store, "commit", crash)
    first = env.worker()
    with pytest.raises(Crash):
        await first.run(until_idle=True)
    await first.close()
    assert await env.signals() == []
    assert await env.pending() == 40  # nothing acknowledged

    monkeypatch.setattr(store, "commit", real_commit)
    second = env.worker()
    await _drain(env, second)
    assert len(await env.signals()) == 1
    assert second.stats.processed == 40  # redelivered own pending entries
    assert await env.pending() == 0


async def test_crash_after_commit_before_ack_recognizes_duplicates(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    await env.ingest_run(env.scan())
    first = env.worker()
    real_xack: Callable[..., Any] = env.redis.xack

    async def crash(*a: Any, **k: Any) -> Any:
        raise Crash

    monkeypatch.setattr(env.redis, "xack", crash)
    with pytest.raises(Crash):
        await first.run(until_idle=True)
    await first.close()
    assert len(await env.signals()) == 1  # durable
    assert await env.pending() == 40  # but not acknowledged

    monkeypatch.setattr(env.redis, "xack", real_xack)
    second = env.worker()
    await _drain(env, second)
    assert len(await env.signals()) == 1  # no duplicate
    assert second.stats.already_evaluated == 40  # the run's evaluation was durable
    assert await env.pending() == 0


async def test_database_outage_keeps_work_and_recovers(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    await env.ingest_run(env.scan())
    real_commit = store.commit
    failures = {"n": 0}

    async def flaky(*a: Any, **k: Any) -> Any:
        if failures["n"] < 3:
            failures["n"] += 1
            raise OperationalError("SELECT 1", {}, ConnectionRefusedError("db down"))
        return await real_commit(*a, **k)

    monkeypatch.setattr(store, "commit", flaky)
    w = env.worker()
    await _drain(env, w)
    assert w.stats.transient_errors >= 3
    assert len(await env.signals()) == 1
    assert await env.pending() == 0


async def test_redis_outage_backs_off_without_crashing(env: Env) -> None:
    import asyncio

    stop = asyncio.Event()
    sleeps: list[float] = []

    async def sleep(delay: float) -> None:
        sleeps.append(delay)
        if len(sleeps) >= 4:
            stop.set()

    down = Redis(host="127.0.0.1", port=1, socket_connect_timeout=0.2)
    w = DetectionWorker(down, env.db, env.settings, env.loaded, sleep=sleep)
    try:
        stats = await w.run(stop=stop)
    finally:
        await w.close()
        await down.aclose()
    assert stats.transient_errors >= 4
    assert sleeps == sorted(sleeps)  # exponential (capped) back-off


async def test_poison_and_invalid_entries_are_dead_lettered(env: Env) -> None:
    await env.redis.xgroup_create(
        env.settings.stream, env.settings.consumer_group, id="0", mkstream=True
    )
    await env.redis.xadd(
        env.settings.stream, {"schema_version": "1.1", "event_id": "x", "payload": "{not json"}
    )
    await env.redis.xadd(env.settings.stream, {"schema_version": "9.9", "payload": "{}"})
    w = env.worker()
    await _drain(env, w)
    assert w.stats.dead_lettered == 2
    assert await env.redis.xlen(env.settings.dead_letter_stream) == 2
    assert await env.pending() == 0


async def test_only_one_worker_per_group(env: Env) -> None:
    a, b = env.worker(), env.worker()
    await a.setup()
    try:
        with pytest.raises(AnotherWorkerActive):
            await b.setup()
    finally:
        await a.close()
        await b.close()


async def test_replay_reproduces_the_same_signal_ids(env: Env) -> None:
    await env.add_run(40, status="persisted")
    events = env.scan()
    async with AsyncSession(env.db) as s, s.begin():
        assert await insert_observations(s, events) == 40
    await publish_events(env.redis, env.ingest, events)
    await _drain(env, env.worker())
    [live_signal] = await env.signals()

    result = await replay_runs(env.db, env.loaded, env.settings, [env.run_id])
    assert (result.events, result.signals, result.inserted, result.existing) == (40, 1, 0, 1)
    again = await replay_runs(env.db, env.loaded, env.settings, [env.run_id])
    assert again.inserted == 0
    [after] = await env.signals()
    assert after.id == live_signal.id
    assert after.detected_at == live_signal.detected_at  # the original row is kept


async def test_backpressure_waits_for_the_slowest_group(env: Env) -> None:
    await publish_events(env.redis, env.ingest, env.scan()[:5])
    await env.redis.xgroup_create(env.settings.stream, env.settings.consumer_group, id="0")
    # The persister group reads everything; the detection group reads nothing.
    await env.redis.xreadgroup(env.ingest.consumer_group, "p", {env.settings.stream: ">"}, count=10)
    assert await max_group_lag(env.redis, env.ingest) == 5


async def test_partially_persisted_run_is_evaluated_after_timeout(env: Env) -> None:
    # 41 events expected, 40 persisted: the run never becomes "persisted".
    await env.ingest_run(env.scan(), expected=41)
    now = [0.0]
    w = DetectionWorker(env.redis, env.db, env.settings, env.loaded, clock=lambda: now[0])
    await w.setup()
    try:
        await w.step()
        assert await env.signals() == []
        now[0] = env.settings.run_persist_timeout_seconds + 1
        await w.step()
        assert len(await env.signals()) == 1
        assert w.run_outcomes == {"persist_timeout": 1}
    finally:
        await w.close()


async def test_republished_entries_of_an_evaluated_run_are_ignored(env: Env) -> None:
    events = env.scan()
    await env.ingest_run(events)
    await _drain(env, env.worker())
    await publish_events(env.redis, env.ingest, events)  # e.g. the same publish repeated
    again = env.worker()
    await _drain(env, again)
    assert again.stats.already_evaluated == 40
    assert len(await env.signals()) == 1
    assert await env.pending() == 0


async def test_counts_do_not_drift_after_restart(env: Env) -> None:
    await env.ingest_run(env.scan())
    await _drain(env, env.worker())
    restarted = env.worker()
    await _drain(env, restarted)
    assert restarted.stats.processed == 0
    async with AsyncSession(env.db) as s:
        n = await s.scalar(
            select(func.count())
            .select_from(DetectionSignalRecord)
            .where(DetectionSignalRecord.partition == f"run:{env.run_id}")
        )
    assert n == 1


async def test_live_windows_survive_a_restart_via_checkpoint(env: Env) -> None:
    sensor = uuid4()
    live: dict[str, Any] = {
        "origin": "live_capture",
        "sensor": sensor,
        "run_id": env.run_id,
        "salt": env.tag,
    }
    scan = [
        flow("10.30.0.66", "10.30.0.80", p, 1 + i * 0.1, sport=40000 + i, state="REJ", **live)
        for i, p in enumerate(range(20, 60))
    ]
    await publish_events(env.redis, env.ingest, scan)
    first = env.worker()
    await _drain(env, first)  # window still open: the watermark has not passed it
    saved = await store.load_checkpoint(env.db, env.settings.consumer_name)
    assert saved is not None
    assert f"sensor:{sensor}" in saved["state"]["partitions"]
    assert await env.pending() == 0  # acknowledged: the open window lives in the checkpoint

    later = flow("10.30.0.5", "10.30.0.6", 80, 601, **live)  # moves the watermark
    await publish_events(env.redis, env.ingest, [later])
    second = env.worker()
    await _drain(env, second)
    async with AsyncSession(env.db) as s:
        rows = (
            await s.scalars(
                select(DetectionSignalRecord).where(
                    DetectionSignalRecord.partition == f"sensor:{sensor}"
                )
            )
        ).all()
        assert [(r.rule, r.evidence_count, r.origin) for r in rows] == [("vertical", 40, "derived")]
        await s.execute(
            delete(DetectionSignalRecord).where(
                DetectionSignalRecord.partition == f"sensor:{sensor}"
            )
        )
        await s.commit()
