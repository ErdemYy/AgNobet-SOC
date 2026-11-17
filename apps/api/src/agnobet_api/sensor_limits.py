"""Fail-closed laboratory policy v1; independent of browser and machine auth."""

from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

LAB_POLICY_VERSION = "sensor-laboratory/1"
LAB_STORAGE_LIMIT_BYTES = 256 * 1024 * 1024


class LaboratoryUnavailable(ValueError):
    """A fixed operational refusal, never an authentication success."""


def laboratory_engine(url: SecretStr) -> AsyncEngine:
    return create_async_engine(
        url.get_secret_value(),
        hide_parameters=True,
        pool_size=4,
        max_overflow=4,
        pool_timeout=1,
        pool_pre_ping=True,
        connect_args={"timeout": 2, "command_timeout": 3},
    )


async def laboratory_limits(session: AsyncSession) -> None:
    await session.execute(text("SET LOCAL statement_timeout = '2000ms'"))
    await session.execute(text("SET LOCAL lock_timeout = '1000ms'"))
    await session.execute(text("SET LOCAL synchronous_commit = 'on'"))
    durable = await session.scalar(
        text(
            "SELECT current_setting('fsync') = 'on' AND current_setting('full_page_writes') = 'on'"
        )
    )
    if durable is not True:
        raise LaboratoryUnavailable("database_durability_not_safe")
    size = await session.scalar(text("SELECT pg_database_size(current_database())"))
    if size is None or size >= LAB_STORAGE_LIMIT_BYTES:
        raise LaboratoryUnavailable("laboratory_storage_limit")
