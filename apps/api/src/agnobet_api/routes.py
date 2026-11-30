"""HTTP routes: health probes and safe system information."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_api import __version__
from agnobet_api.capabilities import Capability, Probe, resolve
from agnobet_api.readiness import CheckResult, CheckStatus, check_database, check_redis
from agnobet_schema import SCHEMA_VERSION

health_router = APIRouter(prefix="/health", tags=["health"])
api_router = APIRouter(prefix="/api/v1", tags=["system"])


class LiveResponse(BaseModel):
    status: Literal["alive"]
    checked_at: datetime


class DependencyStatus(BaseModel):
    status: CheckStatus
    latency_ms: float | None
    detail: str | None


class ReadyResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    checked_at: datetime
    checks: dict[Literal["database", "redis"], DependencyStatus]


class SystemInfo(BaseModel):
    name: Literal["AgNobet"]
    version: str
    api_version: Literal["v1"]
    schema_version: str
    environment: str
    capabilities: list[Capability]


def _dep(result: CheckResult) -> DependencyStatus:
    return DependencyStatus(
        status=result.status, latency_ms=result.latency_ms, detail=result.detail
    )


@health_router.get("/live", response_model=LiveResponse)
async def live() -> LiveResponse:
    """Process liveness. Does not touch dependencies."""
    return LiveResponse(status="alive", checked_at=datetime.now(UTC))


@health_router.get(
    "/ready",
    response_model=ReadyResponse,
    responses={503: {"model": ReadyResponse, "description": "A dependency is not ready"}},
)
async def ready(request: Request, response: Response) -> ReadyResponse:
    """Readiness: PostgreSQL reachable with a compatible schema, Redis answering PING."""
    state = request.app.state
    timeout = state.settings.dependency_timeout_seconds
    db, rd = await asyncio.gather(
        check_database(
            state.engine,
            state.expected_revision,
            timeout,
            local_development=state.settings.env == "development",
        ),
        check_redis(state.redis, timeout),
    )
    ok = db.status == "up" and rd.status == "up"
    if not ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    response.headers["Cache-Control"] = "no-store"
    return ReadyResponse(
        status="ready" if ok else "not_ready",
        checked_at=datetime.now(UTC),
        checks={"database": _dep(db), "redis": _dep(rd)},
    )


async def _intel_enabled(engine: AsyncEngine, limit_s: float) -> int | None:
    async def run() -> int:
        async with engine.connect() as conn:
            return int(
                await conn.scalar(text("SELECT count(*) FROM intel_providers WHERE enabled")) or 0
            )

    try:
        return await asyncio.wait_for(run(), timeout=limit_s)
    except (SQLAlchemyError, OSError, TimeoutError):
        return None


async def probe(request: Request) -> Probe:
    state = request.app.state
    timeout = state.settings.dependency_timeout_seconds
    db, rd = await asyncio.gather(
        check_database(
            state.engine,
            state.expected_revision,
            timeout,
            local_development=state.settings.env == "development",
        ),
        check_redis(state.redis, timeout),
    )
    db_ok = db.status == "up"
    return Probe(
        deps={"database": db_ok, "redis": rd.status == "up"},
        telemetry_access=state.settings.telemetry_access,
        intel_providers_enabled=await _intel_enabled(state.engine, timeout) if db_ok else None,
    )


@api_router.get("/system/info", response_model=SystemInfo)
async def system_info(request: Request) -> SystemInfo:
    """Non-sensitive build and capability information. Capability states are
    derived per request from configuration and live dependency checks
    (``agnobet_api.capabilities``)."""
    return SystemInfo(
        name="AgNobet",
        version=__version__,
        api_version="v1",
        schema_version=SCHEMA_VERSION,
        environment=request.app.state.settings.env,
        capabilities=resolve(await probe(request)),
    )
