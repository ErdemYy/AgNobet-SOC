"""Shared fixtures for agnobet-ingest tests.

Integration fixtures use the REAL PostgreSQL and Redis from ``docker compose``
(settings from the environment / ``.env``). Every test gets its own stream,
dead-letter stream and consumer group names, and every database row it creates
is deleted afterwards (analysis runs cascade to their observations), so tests
never touch the operator's real telemetry.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from redis.asyncio import Redis
from sqlalchemy import delete, or_
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from agnobet_api.config import Settings
from agnobet_api.db import create_engine
from agnobet_api.telemetry_models import AnalysisRun, IngestionFailure
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.normalize import NormalizeContext, normalize_suricata, normalize_zeek
from agnobet_ingest.persistence import stream_message_key
from agnobet_schema import NetworkEvent, Origin

GOLDEN = Path(__file__).parent / "data" / "golden"
PCAP_SHA = "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c"


@pytest.fixture
def live_settings() -> Settings:
    if os.environ.get("AGNOBET_SKIP_INTEGRATION") == "1":
        pytest.skip("integration tests disabled via AGNOBET_SKIP_INTEGRATION=1")
    try:
        return Settings()
    except Exception as exc:
        pytest.fail(f"integration settings invalid ({type(exc).__name__}); see .env.example")


@pytest.fixture
def ingest_settings(tmp_path: Path) -> IngestSettings:
    tag = uuid4().hex[:12]
    return IngestSettings(
        _env_file=None,
        data_dir=tmp_path / "data",
        stream=f"agnobet:test:{tag}:events",
        dead_letter_stream=f"agnobet:test:{tag}:dlq",
        consumer_group=f"test-{tag}",
        block_ms=50,
        reclaim_idle_ms=50,
        max_deliveries=3,
        retry_base_seconds=0.01,
        retry_max_seconds=0.05,
        backpressure_max_lag=100,
        backpressure_wait_seconds=1.0,
    )


@pytest.fixture
async def db(live_settings: Settings) -> AsyncIterator[AsyncEngine]:
    engine = create_engine(live_settings)
    yield engine
    await engine.dispose()


@pytest.fixture
async def redis(live_settings: Settings, ingest_settings: IngestSettings) -> AsyncIterator[Redis]:
    client = Redis.from_url(live_settings.redis_url.get_secret_value())
    yield client
    await client.delete(ingest_settings.stream, ingest_settings.dead_letter_stream)
    await client.aclose()


class RunFactory:
    """Creates analysis_runs rows and removes them (and dependants) at teardown."""

    def __init__(self, db: AsyncEngine, settings: IngestSettings) -> None:
        self.db = db
        self.settings = settings
        self.ids: list[UUID] = []
        self.message_ids: set[str] = set()

    def failure_key(self, message_id: str) -> str:
        return stream_message_key(self.settings.stream_namespace, self.settings.stream, message_id)

    async def create(self, *, origin: Origin = Origin.LAB_SIMULATION, expected: int = 0) -> UUID:
        run_id = uuid4()
        self.ids.append(run_id)
        async with AsyncSession(self.db) as s, s.begin():
            s.add(
                AnalysisRun(
                    id=run_id,
                    status="published",
                    classification="lab_fixture"
                    if origin is Origin.LAB_SIMULATION
                    else "authorized_capture",
                    origin=origin.value,
                    pcap_name="test.pcap",
                    pcap_sha256=PCAP_SHA,
                    pcap_size_bytes=3136,
                    pcap_format="pcap",
                    packet_count=36,
                    started_at=datetime.now(UTC),
                    expected_events=expected,
                    published_events=expected,
                    engine_records={},
                    normalization={},
                )
            )
        return run_id

    async def cleanup(self) -> None:
        conds: list[ColumnElement[bool]] = []
        if self.ids:
            conds.append(IngestionFailure.run_id.in_(self.ids))
        if self.message_ids:
            # Failures of entries that carried no run id (e.g. trimmed entries).
            conds.append(
                IngestionFailure.run_id.is_(None)
                & IngestionFailure.stream_message_id.in_(
                    [self.failure_key(message_id) for message_id in self.message_ids]
                )
            )
        if not conds:
            return
        async with AsyncSession(self.db) as s, s.begin():
            await s.execute(delete(IngestionFailure).where(or_(*conds)))
            if self.ids:
                await s.execute(delete(AnalysisRun).where(AnalysisRun.id.in_(self.ids)))


@pytest.fixture
async def runs(db: AsyncEngine, ingest_settings: IngestSettings) -> AsyncIterator[RunFactory]:
    factory = RunFactory(db, ingest_settings)
    yield factory
    await factory.cleanup()


def golden_events(run_id: UUID, origin: Origin = Origin.LAB_SIMULATION) -> list[NetworkEvent]:
    """NetworkEvents normalised from the genuine golden engine output."""
    now = datetime.now(UTC)
    sur = normalize_suricata(
        GOLDEN / "suricata" / "eve.json",
        NormalizeContext(run_id, PCAP_SHA, origin, now, "8.0.8", "agnobet-local-fixture-v1"),
    )
    zk = normalize_zeek(GOLDEN / "zeek", NormalizeContext(run_id, PCAP_SHA, origin, now, "9.0.1"))
    return sur.events + zk.events


# ----------------------------------------------------------------- typed redis replies


def _txt(value: Any) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


async def entries(redis: Redis, stream: str) -> list[tuple[str, dict[str, str]]]:
    """All entries of ``stream`` with decoded ids and fields."""
    raw: Any = await redis.xrange(stream)
    return [(_txt(mid), {_txt(k): _txt(v) for k, v in fields.items()}) for mid, fields in raw]


async def read_as(redis: Redis, group: str, consumer: str, stream: str) -> list[str]:
    """XREADGROUP new entries as ``consumer`` without acknowledging; returns ids."""
    raw: Any = await redis.xreadgroup(group, consumer, {stream: ">"}, count=1000)
    return [_txt(mid) for _, messages in raw or [] for mid, _ in messages]
