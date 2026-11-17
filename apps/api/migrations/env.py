"""Alembic environment (async, online mode only)."""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import text
from sqlalchemy.engine import Connection

from agnobet_api import (  # noqa: F401 - registers tables
    auth_models,
    detection_models,
    incident_models,
    intel_models,
    ml_models,
    sensor_connection_models,
    sensor_ingestion_models,
    sensor_trust_models,
    telemetry_models,
)
from agnobet_api.config import get_settings
from agnobet_api.db import Base, create_engine

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    # Explicit migration control plane, never an API/worker runtime engine.
    engine = create_engine(get_settings(), enforce_runtime_identity=False)
    async with engine.connect() as connection:
        role = context.get_x_argument(as_dictionary=True).get("role")
        if role is not None:
            if role != "agnobet_owner_v1":
                raise ValueError("unsupported_migration_owner")
            await connection.execute(text("SET ROLE agnobet_owner_v1"))
            await connection.commit()
        await connection.run_sync(_run)
    await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline SQL generation is not supported; run against a database.")

asyncio.run(run_migrations_online())
