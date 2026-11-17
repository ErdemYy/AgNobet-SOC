"""Alembic environment (async, online mode only)."""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.engine import Connection

from agnobet_api import (  # noqa: F401 - registers tables
    auth_models,
    detection_models,
    incident_models,
    intel_models,
    ml_models,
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
    engine = create_engine(get_settings())
    async with engine.connect() as connection:
        await connection.run_sync(_run)
    await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline SQL generation is not supported; run against a database.")

asyncio.run(run_migrations_online())
