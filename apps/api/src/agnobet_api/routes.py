"""HTTP routes: health probes and safe system information."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel

from agnobet_api import __version__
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


CapabilityStatus = Literal["implemented", "planned"]


class Capability(BaseModel):
    id: str
    status: CapabilityStatus


class SystemInfo(BaseModel):
    name: Literal["AgNobet"]
    version: str
    api_version: Literal["v1"]
    schema_version: str
    environment: str
    capabilities: list[Capability]


# Single source of truth for what the platform can actually do. Only flip a
# capability to "implemented" when it works end-to-end and is tested.
CAPABILITIES: tuple[Capability, ...] = (
    Capability(id="health_checks", status="implemented"),
    Capability(id="data_contracts_v1", status="implemented"),
    Capability(id="audit_log_persistence", status="implemented"),
    Capability(id="authentication", status="planned"),
    Capability(id="sensor_registration", status="planned"),
    # Phase 1: offline analysis of explicitly selected PCAP files only.
    Capability(id="offline_pcap_analysis", status="implemented"),
    Capability(id="suricata_integration", status="implemented"),
    Capability(id="zeek_integration", status="implemented"),
    Capability(id="telemetry_read_api", status="implemented"),
    # Live capture from network interfaces is not implemented.
    Capability(id="traffic_ingestion", status="planned"),
    Capability(id="behavioral_detection", status="planned"),
    Capability(id="threat_intel_enrichment", status="planned"),
    Capability(id="ml_anomaly_signals", status="planned"),
    Capability(id="incident_correlation", status="implemented"),  # Phase 2C (ADR-006)
    Capability(id="response_actions", status="planned"),
)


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
    """Readiness: PostgreSQL reachable with schema at head, and Redis answering PING."""
    state = request.app.state
    timeout = state.settings.dependency_timeout_seconds
    db, rd = await asyncio.gather(
        check_database(state.engine, state.expected_revision, timeout),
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


@api_router.get("/system/info", response_model=SystemInfo)
async def system_info(request: Request) -> SystemInfo:
    """Non-sensitive build and capability information."""
    return SystemInfo(
        name="AgNobet",
        version=__version__,
        api_version="v1",
        schema_version=SCHEMA_VERSION,
        environment=request.app.state.settings.env,
        capabilities=list(CAPABILITIES),
    )
