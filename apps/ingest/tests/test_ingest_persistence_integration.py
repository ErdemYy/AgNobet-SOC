"""PostgreSQL persistence and migration 0002 against the REAL database."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

import pytest
from sqlalchemy import func, insert, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from agnobet_api.config import Settings
from agnobet_api.telemetry_models import AnalysisRun, NetworkObservation
from agnobet_ingest.persistence import (
    INSERT_CHUNK,
    insert_observations,
    mark_runs_persisted,
    observation_row,
)
from agnobet_schema import Origin

from .conftest import RunFactory, golden_events

pytestmark = pytest.mark.integration

REPO = Path(__file__).resolve().parents[3]


async def _count(db: AsyncEngine, run_id: object) -> int:
    async with AsyncSession(db) as s:
        return int(
            await s.scalar(
                select(func.count())
                .select_from(NetworkObservation)
                .where(NetworkObservation.run_id == run_id)
            )
            or 0
        )


# Latest Alembic revision (0005 = Phase 2C incidents, history, notes, correlation state).
HEAD_REVISION = "0005"


async def test_schema_is_at_head(db: AsyncEngine) -> None:
    async with db.connect() as c:
        assert (await c.scalar(text("select version_num from alembic_version"))) == HEAD_REVISION
        tables = set(
            (
                await c.execute(text("select tablename from pg_tables where schemaname = 'public'"))
            ).scalars()
        )
    assert {
        "audit_events",
        "analysis_runs",
        "network_observations",
        "ingestion_failures",
        "users",
        "user_sessions",
        "sensors",
    } <= tables


async def test_idempotent_insert(db: AsyncEngine, runs: RunFactory) -> None:
    run_id = await runs.create()
    events = golden_events(run_id)
    async with AsyncSession(db) as s, s.begin():
        assert await insert_observations(s, events) == len(events)
    async with AsyncSession(db) as s, s.begin():
        assert await insert_observations(s, events) == 0
    assert await _count(db, run_id) == len(events)


async def test_large_batch_is_chunked(db: AsyncEngine, runs: RunFactory) -> None:
    run_id = await runs.create()
    base = golden_events(run_id)
    many = [
        e.model_copy(
            update={
                "id": uuid4(),
                "source": e.source.model_copy(update={"record_sha256": f"{i:064x}"}),
            }
        )
        for i, e in enumerate(base * 105)
        if e.source is not None
    ]
    assert len(many) > 2 * INSERT_CHUNK
    async with AsyncSession(db) as s, s.begin():
        assert await insert_observations(s, many) == len(many)
    assert await _count(db, run_id) == len(many)


async def test_transaction_rollback(db: AsyncEngine, runs: RunFactory) -> None:
    run_id = await runs.create()

    async def insert_then_fail() -> None:
        async with AsyncSession(db) as s, s.begin():
            await insert_observations(s, golden_events(run_id))
            raise RuntimeError("abort after insert")

    with pytest.raises(RuntimeError, match="abort after insert"):
        await insert_then_fail()
    assert await _count(db, run_id) == 0


async def test_run_tracking(db: AsyncEngine, runs: RunFactory) -> None:
    events = golden_events(uuid4())
    run_id = await runs.create(expected=len(events))
    events = golden_events(run_id)
    async with AsyncSession(db) as s, s.begin():
        await insert_observations(s, events[:10])
        await mark_runs_persisted(s, {run_id})
    async with AsyncSession(db) as s:
        run = await s.get(AnalysisRun, run_id)
        assert run is not None
        assert run.status == "published"
    async with AsyncSession(db) as s, s.begin():
        await insert_observations(s, events[10:])
        await mark_runs_persisted(s, {run_id})
    async with AsyncSession(db) as s:
        run = await s.get(AnalysisRun, run_id)
        assert run is not None
        assert run.status == "persisted"
        assert run.persisted_at is not None


async def test_db_enforces_synthetic_matches_origin(db: AsyncEngine, runs: RunFactory) -> None:
    """Even a buggy writer cannot store lab traffic as non-synthetic."""
    run_id = await runs.create()
    row = observation_row(golden_events(run_id)[0])
    row["is_synthetic"] = False
    with pytest.raises(IntegrityError, match="ck_obs_synthetic"):
        async with AsyncSession(db) as s, s.begin():
            await s.execute(insert(NetworkObservation).values(**row))


@pytest.mark.parametrize(
    ("field", "value", "constraint"),
    [
        ("record_sha256", "NOT-A-HASH", "ck_obs_sha256"),
        ("engine", "snort", "ck_obs_engine"),
        ("line_number", 0, "ck_obs_line"),
        ("transport", "sctp", "ck_obs_transport"),
    ],
)
async def test_source_integrity_constraints(
    db: AsyncEngine, runs: RunFactory, field: str, value: object, constraint: str
) -> None:
    run_id = await runs.create()
    row = observation_row(golden_events(run_id)[0]) | {field: value}
    with pytest.raises(IntegrityError, match=constraint):
        async with AsyncSession(db) as s, s.begin():
            await s.execute(insert(NetworkObservation).values(**row))


async def test_duplicate_source_record_rejected(db: AsyncEngine, runs: RunFactory) -> None:
    run_id = await runs.create()
    first = golden_events(run_id)[0]
    async with AsyncSession(db) as s, s.begin():
        await insert_observations(s, [first])
    clone = observation_row(first) | {"id": uuid4()}
    with pytest.raises(IntegrityError, match="uq_obs_source"):
        async with AsyncSession(db) as s, s.begin():
            await s.execute(insert(NetworkObservation).values(**clone))


async def test_audit_table_still_append_only(db: AsyncEngine) -> None:
    async with db.connect() as conn:
        trans = await conn.begin()
        try:
            await conn.execute(
                text(
                    "insert into audit_events (id, occurred_at, actor_type, actor_id, action,"
                    " outcome, details, schema_version) values (:id, :ts, 'system', 'test',"
                    " 'test.phase1.audit', 'success', '{}'::jsonb, '1.0')"
                ),
                {"id": uuid4(), "ts": datetime.now(UTC)},
            )
            for stmt in ("update audit_events set outcome = 'denied'", "delete from audit_events"):
                nested = await conn.begin_nested()
                with pytest.raises(DBAPIError, match="append-only"):
                    await conn.execute(text(stmt))
                await nested.rollback()
        finally:
            await trans.rollback()


async def test_lab_and_replay_origins(db: AsyncEngine, runs: RunFactory) -> None:
    run_id = await runs.create(origin=Origin.PCAP_REPLAY)
    async with AsyncSession(db) as s, s.begin():
        await insert_observations(s, golden_events(run_id, Origin.PCAP_REPLAY))
    async with AsyncSession(db) as s:
        flags = set(
            (
                await s.execute(
                    select(NetworkObservation.origin, NetworkObservation.is_synthetic)
                    .where(NetworkObservation.run_id == run_id)
                    .distinct()
                )
            ).tuples()
        )
    assert flags == {("pcap_replay", False)}


def _alembic(url: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "AGNOBET_DATABASE_URL": url}
    return subprocess.run(  # noqa: S603 - fixed argv
        [sys.executable, "-m", "alembic", "-c", str(REPO / "apps/api/alembic.ini"), *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


async def test_migration_roundtrip_in_scratch_database(live_settings: Settings) -> None:
    """upgrade head -> downgrade 0001 -> upgrade head on a throwaway database."""
    url = live_settings.database_url.get_secret_value()
    parts = urlsplit(url)
    scratch = f"agnobet_migtest_{uuid4().hex[:8]}"
    scratch_url = urlunsplit(parts._replace(path=f"/{scratch}"))
    admin = create_async_engine(url, isolation_level="AUTOCOMMIT")
    async with admin.connect() as c:
        await c.execute(text(f'create database "{scratch}"'))
    try:
        for step in (("upgrade", "head"), ("downgrade", "0001"), ("upgrade", "head")):
            proc = _alembic(scratch_url, *step)
            assert proc.returncode == 0, proc.stderr[-2000:]
        eng = create_async_engine(scratch_url)
        async with eng.connect() as c:
            assert (
                await c.scalar(text("select version_num from alembic_version"))
            ) == HEAD_REVISION
            trig = await c.scalar(
                text(
                    "select count(*) from pg_trigger where tgrelid = 'audit_events'::regclass"
                    " and not tgisinternal"
                )
            )
            assert trig
            assert trig >= 1
            for table in ("incident_history", "incident_notes"):  # Phase 2C append-only
                n = await c.scalar(
                    text(
                        "select count(*) from pg_trigger where tgrelid = cast(:t as regclass)"
                        " and not tgisinternal"
                    ),
                    {"t": table},
                )
                assert n == 1, table
        await eng.dispose()
    finally:
        async with admin.connect() as c:
            await c.execute(text(f'drop database if exists "{scratch}" with (force)'))
        await admin.dispose()
