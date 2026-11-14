"""Integration tests against real PostgreSQL and Redis (``docker compose up -d``
and ``uv run alembic -c apps/api/alembic.ini upgrade head`` first).

Database writes happen inside a transaction that is always rolled back, so the
append-only audit table is never polluted by test rows.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.config import Settings
from agnobet_api.db import create_engine, get_audit_event, record_audit_event
from agnobet_api.main import create_app
from agnobet_schema import AuditEvent
from agnobet_schema.models import ActorType, AuditOutcome

pytestmark = pytest.mark.integration


@pytest.fixture
async def engine(live_settings: Settings) -> AsyncIterator[AsyncEngine]:
    eng = create_engine(live_settings)
    yield eng
    await eng.dispose()


def _event() -> AuditEvent:
    return AuditEvent(
        id=uuid4(),
        occurred_at=datetime.now(UTC),
        actor_type=ActorType.SYSTEM,
        actor_id="integration-test",
        action="test.persistence.check",
        outcome=AuditOutcome.SUCCESS,
        details={"phase": 0, "synthetic": True},
    )


async def test_audit_event_roundtrip(engine: AsyncEngine) -> None:
    async with engine.connect() as conn:
        trans = await conn.begin()
        try:
            session = AsyncSession(bind=conn)
            ev = _event()
            await record_audit_event(session, ev)
            loaded = await get_audit_event(session, ev.id)
            assert loaded == ev
        finally:
            await trans.rollback()


async def test_audit_table_is_append_only(engine: AsyncEngine) -> None:
    async with engine.connect() as conn:
        trans = await conn.begin()
        try:
            session = AsyncSession(bind=conn)
            ev = _event()
            await record_audit_event(session, ev)
            with pytest.raises(DBAPIError, match="append-only"):
                await conn.execute(
                    text("UPDATE audit_events SET outcome = 'denied' WHERE id = :id"),
                    {"id": ev.id},
                )
        finally:
            await trans.rollback()


async def test_redis_ping(live_settings: Settings) -> None:
    client = Redis.from_url(live_settings.redis_url.get_secret_value())
    try:
        assert await client.ping() is True
    finally:
        await client.aclose()


async def test_ready_endpoint_with_real_dependencies(live_settings: Settings) -> None:
    app = create_app(live_settings)
    transport = ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=transport, base_url="http://127.0.0.1") as c,
    ):
        r = await c.get("/health/ready")
    assert r.status_code == 200, r.json()
    body = r.json()
    assert body["status"] == "ready"
    assert body["checks"]["database"]["status"] == "up"
    assert body["checks"]["redis"]["status"] == "up"
