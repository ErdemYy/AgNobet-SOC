"""Real dependency readiness checks.

Each check talks to the actual dependency with a hard timeout. Failure details
are logged by exception *type* only; responses expose a coarse status, never
driver messages, hosts or credentials.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from alembic.config import Config
from alembic.script import ScriptDirectory
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_api.log import get_logger

log = get_logger("readiness")

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"

CheckStatus = Literal["up", "down", "degraded"]


@dataclass(frozen=True, slots=True)
class CheckResult:
    status: CheckStatus
    latency_ms: float | None
    detail: str | None = None
    """Short, fixed, non-sensitive reason code (e.g. ``timeout``, ``schema_outdated``)."""


def expected_schema_revision() -> str | None:
    script = ScriptDirectory.from_config(Config(str(ALEMBIC_INI)))
    return script.get_current_head()


async def _timed(name: str, fn: Callable[[], Awaitable[str | None]], limit_s: float) -> CheckResult:
    start = time.perf_counter()
    try:
        detail = await asyncio.wait_for(fn(), timeout=limit_s)
    except TimeoutError:
        log.warning("dependency check timed out", extra={"dependency": name})
        return CheckResult("down", None, "timeout")
    except Exception as exc:  # classified and logged without the driver message
        log.warning(
            "dependency check failed",
            extra={"dependency": name, "error_type": type(exc).__name__},
        )
        return CheckResult("down", None, "unreachable")
    latency = round((time.perf_counter() - start) * 1000, 1)
    if detail is not None:
        return CheckResult("degraded", latency, detail)
    return CheckResult("up", latency)


async def check_database(
    engine: AsyncEngine,
    expected_revision: str | None,
    limit_s: float,
    *,
    local_development: bool = False,
) -> CheckResult:
    async def run() -> str | None:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
            try:
                current = await conn.scalar(text("SELECT version_num FROM alembic_version"))
            except ProgrammingError:
                return "schema_missing"
        # 0012 only adds an index. A local 0011 database can serve every query
        # during review, before the operator applies the performance migration.
        index_pending = local_development and (current, expected_revision) == ("0011", "0012")
        if expected_revision is not None and current != expected_revision and not index_pending:
            return "schema_outdated"
        return None

    return await _timed("database", run, limit_s)


async def check_redis(client: Redis, limit_s: float) -> CheckResult:
    async def run() -> str | None:
        pong = await client.ping()
        return None if pong else "no_pong"

    return await _timed("redis", run, limit_s)
