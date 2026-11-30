"""Fresh install and non-destructive 0007/0008 round-trip on an owned scratch DB."""

from datetime import UTC, datetime
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from agnobet_api.config import Settings
from agnobet_api.readiness import check_database

from .conftest import _alembic

pytestmark = pytest.mark.integration


async def test_sensor_migration_preserves_existing_audit_and_refuses_loss(
    live_settings: Settings,
) -> None:
    url = live_settings.database_url.get_secret_value()
    name = f"agnobet_sensor_migration_{uuid4().hex[:12]}_test"
    target = urlunsplit(urlsplit(url)._replace(path=f"/{name}"))
    control = create_async_engine(url, isolation_level="AUTOCOMMIT")
    engine = create_async_engine(target)
    async with control.connect() as conn:
        await conn.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        _alembic(target, "upgrade", "0007")
        audit_id, sensor_id = uuid4(), uuid4()
        now = datetime.now(UTC)
        async with engine.begin() as conn:
            await conn.execute(
                text("""INSERT INTO audit_events
                (id,schema_version,occurred_at,actor_type,actor_id,action,outcome,details)
                VALUES (:id,'1.0',:now,'system','migration-test','test.migration',
                'success','{}'::jsonb)"""),
                {"id": audit_id, "now": now},
            )
            await conn.execute(
                text("""INSERT INTO sensors
                (id,name,kind,mode,enabled,analyst_visible,registered_at,updated_at)
                VALUES (:id,'Migration sensor','zeek','remote',true,true,:now,:now)"""),
                {"id": sensor_id, "now": now},
            )

        async def snapshot() -> list[str]:
            async with engine.connect() as conn:
                return [
                    str(
                        await conn.scalar(
                            text(f"SELECT jsonb_agg(to_jsonb(t))::text FROM {table} t")  # noqa: S608 - fixed table tuple below
                        )
                    )
                    for table in (
                        "audit_events",
                        "sensors",
                        "network_observations",
                        "analysis_runs",
                    )
                ]

        before = await snapshot()
        _alembic(target, "upgrade", "0011")
        assert (await check_database(engine, "0012", 2, local_development=True)).status == "up"
        assert (await check_database(engine, "0012", 2)).detail == "schema_outdated"
        assert (
            await check_database(engine, "0013", 2, local_development=True)
        ).detail == "schema_outdated"
        for command, revision in [("upgrade", "head"), ("downgrade", "0007"), ("upgrade", "head")]:
            _alembic(target, command, revision)
            assert await snapshot() == before
        async with engine.begin() as conn:
            assert await conn.scalar(text("SELECT version_num FROM alembic_version")) == "0012"
            for statement in [
                "UPDATE audit_events SET outcome='denied'",
                "DELETE FROM audit_events",
            ]:
                savepoint = await conn.begin_nested()
                with pytest.raises(DBAPIError, match="append-only"):
                    await conn.execute(text(statement))
                await savepoint.rollback()
            await conn.execute(
                text("""INSERT INTO sensor_enrollments
                (id,sensor_id,certificate_sha256,created_at,expires_at,credential_expires_at)
                VALUES (:id,:sensor,:cert,:now,CAST(:now AS timestamptz)+interval '10 minutes',
                CAST(:now AS timestamptz)+interval '1 day')"""),
                {"id": uuid4(), "sensor": sensor_id, "cert": "a" * 64, "now": now},
            )
        with pytest.raises(RuntimeError, match="cannot downgrade populated"):
            _alembic(target, "downgrade", "0007")
        assert await snapshot() == before
    finally:
        await engine.dispose()
        async with control.connect() as conn:
            await conn.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
        await control.dispose()
