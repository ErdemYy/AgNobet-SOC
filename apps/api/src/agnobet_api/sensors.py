"""Sensor registry (Phase 2A): persisted inventory and lifecycle.

Status is **derived from evidence** on every read, never stored:

==============  ==========================================================
``disabled``    ``enabled`` is false (administrative state wins).
``error``       offline-PCAP sensor whose most recent analysis run reported
                its engine as failed / timed out / unavailable, and no data
                has been persisted since that run started.
``active``      observations attributed to the sensor were persisted within
                ``sensor_active_window_minutes``.
``inactive``    observations exist, but none inside that window.
``registered``  no observation has ever been attributed to the sensor.
==============  ==========================================================

The traffic status is separate from the authenticated laboratory heartbeat.
Analysts only see sensors marked ``analyst_visible``.
"""

from __future__ import annotations

import ipaddress
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from agnobet_api.audit import audit_request
from agnobet_api.auth import CurrentAdmin, CurrentUser, Principal, require_user
from agnobet_api.auth_models import SensorRecord
from agnobet_api.certificate_lifecycle import CertificateStatus, certificate_status
from agnobet_api.sensor_connection import connection_state
from agnobet_api.sensor_connection_models import SensorHeartbeat
from agnobet_api.sensor_ids import offline_sensor_id
from agnobet_api.sensor_trust import trust_state
from agnobet_api.sensor_trust_models import SensorCredential, SensorEnrollment
from agnobet_api.telemetry_models import AnalysisRun, NetworkObservation
from agnobet_schema.models import AuditOutcome, Hostname

SensorStatus = Literal["registered", "active", "inactive", "disabled", "error"]
Kind = Literal["suricata", "zeek"]
Mode = Literal["offline_pcap", "remote"]
Capability = Literal["offline_pcap", "lab_mtls", "lab_heartbeat", "lab_batch"]
SensorName = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9 ._-]{1,63}$")
]
Version = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$")
]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
ENGINE_FAILURES = ("failed", "timed_out", "unavailable")
SOURCE_RUNS = 50  # newest analysed runs looked at for the start of a lost connection log


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _cidr(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        return str(ipaddress.ip_network(value.strip(), strict=True))
    except ValueError as exc:
        raise ValueError("network_scope must be a CIDR network, e.g. 10.20.0.0/16") from exc


class SensorCreate(_Strict):
    name: SensorName
    kind: Kind
    mode: Mode
    engine_version: Version | None = None
    config_version: Version | None = None
    description: Description | None = None
    hostname: Hostname | None = None
    network_scope: str | None = None
    enabled: bool = True
    analyst_visible: bool = True

    @field_validator("network_scope")
    @classmethod
    def _scope(cls, value: str | None) -> str | None:
        return _cidr(value)

    @field_validator("hostname", mode="before")
    @classmethod
    def _host_case(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class SensorUpdate(_Strict):
    """Only these fields can change; id, kind, mode and timestamps cannot."""

    name: SensorName | None = None
    engine_version: Version | None = None
    config_version: Version | None = None
    description: Description | None = None
    hostname: Hostname | None = None
    network_scope: str | None = None
    enabled: bool | None = None
    analyst_visible: bool | None = None
    expected_updated_at: AwareDatetime | None = None

    @field_validator("name", "enabled", "analyst_visible")
    @classmethod
    def _not_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("field cannot be null")
        return value

    @field_validator("network_scope")
    @classmethod
    def _scope(cls, value: str | None) -> str | None:
        return _cidr(value)

    @field_validator("hostname", mode="before")
    @classmethod
    def _host_case(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value


class SourceHealth(BaseModel):
    """Whether the connection log could be read. Not the sensor's own status, not an alarm."""

    source: Literal["connection_log"] = "connection_log"
    state: Literal["disabled", "not_configured", "waiting", "ok", "missing", "unreadable",
                   "incomplete"]  # fmt: skip
    warning: bool
    since: datetime | None = None
    last_ok_at: datetime | None = None


class SensorOut(BaseModel):
    id: UUID
    name: str
    kind: str
    mode: str
    status: SensorStatus
    status_reason: str
    enabled: bool
    analyst_visible: bool
    engine_version: str | None
    config_version: str | None
    description: str | None
    hostname: str | None
    network_scope: str | None
    registered_at: datetime
    updated_at: datetime
    last_activity_at: datetime | None
    """When data attributed to this sensor was last persisted (evidence of activity)."""
    last_traffic_at: datetime | None
    """Newest traffic timestamp seen by the engine (may be old for recorded PCAPs)."""
    observation_count: int
    capabilities: list[Capability]
    trust_state: str
    connection_state: str
    certificate_state: Literal[
        "valid", "expiring_soon", "expired", "revoked", "not_verified", "unknown"
    ]
    last_authenticated_heartbeat_at: datetime | None
    active_window_minutes: int
    source_health: SourceHealth | None = None


class SensorList(BaseModel):
    items: list[SensorOut]
    active_window_minutes: int


async def _evidence(
    session: AsyncSession, ids: list[UUID]
) -> dict[UUID, tuple[datetime | None, datetime | None, int]]:
    if not ids:
        return {}
    obs = NetworkObservation
    rows = await session.execute(
        select(obs.sensor_id, func.max(obs.persisted_at), func.max(obs.observed_at), func.count())
        .where(obs.sensor_id.in_(ids))
        .group_by(obs.sensor_id)
    )
    return {r[0]: (r[1], r[2], int(r[3])) for r in rows}


async def _last_engine_failure(session: AsyncSession, kind: str) -> datetime | None:
    status_col = AnalysisRun.suricata_status if kind == "suricata" else AnalysisRun.zeek_status
    latest = (
        await session.execute(
            select(AnalysisRun.started_at, status_col)
            .where(status_col.is_not(None))
            .order_by(AnalysisRun.started_at.desc())
            .limit(1)
        )
    ).first()
    if latest is not None and latest[1] in ENGINE_FAILURES:
        started: datetime = latest[0]
        return started
    return None


def source_state(
    engine_records: dict[str, Any] | None, normalization: dict[str, Any] | None
) -> str:
    """What one analysed run says about its Zeek connection log.

    Runs stored before the normaliser named lost logs have no ``source_gaps``; for them the engine's
    own line counts are the only witness: other protocols without any connection record mean a loss.
    """
    done = (normalization or {}).get("zeek") or {}
    lines = (engine_records or {}).get("zeek") or {}
    gap = (done.get("source_gaps") or {}).get("conn")
    if gap in ("missing", "unreadable", "incomplete"):
        return str(gap)
    if lines.get("conn.log") or any(
        n.startswith(("conn-", "conn.")) and c for n, c in lines.items()
    ):
        return "ok"
    others = any(lines.get(f"{name}.log") for name in ("dns", "http", "ssh", "ssl"))
    return "missing" if others else "waiting"


async def _source_health(session: AsyncSession, enabled: bool) -> SourceHealth:
    """From the newest analysed runs. Several bad runs in a row are one outage with one start."""
    if not enabled:
        return SourceHealth(state="disabled", warning=False)
    rows = await session.execute(
        select(AnalysisRun.analyzed_at, AnalysisRun.engine_records, AnalysisRun.normalization)
        .where(AnalysisRun.zeek_status == "succeeded", AnalysisRun.analyzed_at.is_not(None),
               AnalysisRun.normalization.has_key("zeek"))
        .order_by(AnalysisRun.analyzed_at.desc())
        .limit(SOURCE_RUNS)
    )  # fmt: skip
    return summarize_source([(at, source_state(lines, done)) for at, lines, done in rows])


def summarize_source(runs: list[tuple[datetime, str]]) -> SourceHealth:
    """``runs`` newest first."""
    if not runs:
        return SourceHealth(state="not_configured", warning=False)
    state = runs[0][1]
    faults = ("missing", "unreadable", "incomplete")
    since = None
    if state in faults:
        for at, other in runs:
            if other == "ok":
                break
            if other in faults:
                since = at
    return SourceHealth.model_validate(
        {"state": state, "warning": state in faults, "since": since,
         "last_ok_at": next((at for at, other in runs if other == "ok"), None)}
    )  # fmt: skip


def derive_status(
    record: SensorRecord,
    last_activity: datetime | None,
    failure_at: datetime | None,
    now: datetime,
    window: timedelta,
) -> tuple[SensorStatus, str]:
    if not record.enabled:
        return "disabled", "administratively_disabled"
    if failure_at is not None and (last_activity is None or last_activity < failure_at):
        return "error", "last_analysis_engine_failed"
    if last_activity is None:
        reason = "no_ingestion_path" if record.mode == "remote" else "no_data_yet"
        return "registered", reason
    if now - last_activity <= window:
        return "active", "recent_data"
    return "inactive", "no_recent_data"


async def _render(
    request: Request, session: AsyncSession, records: list[SensorRecord]
) -> list[SensorOut]:
    settings = request.app.state.settings
    window = timedelta(minutes=settings.sensor_active_window_minutes)
    now = datetime.now(UTC)
    evidence = await _evidence(session, [r.id for r in records])
    failures = {
        kind: await _last_engine_failure(session, kind)
        for kind in {r.kind for r in records if r.mode == "offline_pcap"}
    }
    zeek = next((r for r in records if r.mode == "offline_pcap" and r.kind == "zeek"), None)
    source = await _source_health(session, zeek.enabled) if zeek else None
    remote_ids = [r.id for r in records if r.mode == "remote"]
    enrollments: dict[UUID, SensorEnrollment] = {}
    credentials: dict[UUID, SensorCredential] = {}
    heartbeats: dict[UUID, SensorHeartbeat] = {}
    if remote_ids:
        enrollment = SensorEnrollment
        credential = SensorCredential
        enrollments = {
            row.sensor_id: row
            for row in await session.scalars(
                select(enrollment)
                .where(enrollment.sensor_id.in_(remote_ids))
                .distinct(enrollment.sensor_id)
                .order_by(enrollment.sensor_id, enrollment.created_at.desc(), enrollment.id.desc())
            )
        }
        credentials = {
            row.sensor_id: row
            for row in await session.scalars(
                select(credential)
                .where(credential.sensor_id.in_(remote_ids))
                .distinct(credential.sensor_id)
                .order_by(credential.sensor_id, credential.prepared_at.desc(), credential.id.desc())
            )
        }
        heartbeats = {
            row.sensor_id: row
            for row in await session.scalars(
                select(SensorHeartbeat).where(SensorHeartbeat.sensor_id.in_(remote_ids))
            )
        }
    out = []
    for r in records:
        last_activity, last_traffic, count = evidence.get(r.id, (None, None, 0))
        failure = failures.get(r.kind) if r.mode == "offline_pcap" else None
        status, reason = derive_status(r, last_activity, failure, now, window)
        bound_credential = credentials.get(r.id)
        heartbeat = heartbeats.get(r.id)
        cert: CertificateStatus = certificate_status(
            bound_credential, now, settings.certificate_expiry_warning_seconds
        )
        out.append(
            SensorOut(
                id=r.id,
                name=r.name,
                kind=r.kind,
                mode=r.mode,
                status=status,
                status_reason=reason,
                enabled=r.enabled,
                analyst_visible=r.analyst_visible,
                engine_version=r.engine_version,
                config_version=r.config_version,
                description=r.description,
                hostname=r.hostname,
                network_scope=str(r.network_scope) if r.network_scope else None,
                registered_at=r.registered_at,
                updated_at=r.updated_at,
                last_activity_at=last_activity,
                last_traffic_at=last_traffic,
                observation_count=count,
                capabilities=["offline_pcap"]
                if r.mode == "offline_pcap"
                else ["lab_mtls", "lab_heartbeat", "lab_batch"],
                trust_state=trust_state(r, enrollments.get(r.id), bound_credential, now),
                connection_state=connection_state(
                    heartbeat, bound_credential if r.enabled else None, now
                ),
                certificate_state=cert.state,
                last_authenticated_heartbeat_at=heartbeat.received_at if heartbeat else None,
                active_window_minutes=settings.sensor_active_window_minutes,
                source_health=source if zeek is not None and r.id == zeek.id else None,
            )
        )
    return out


def visible_to(principal: Principal) -> list[ColumnElement[bool]]:
    """SQL conditions restricting sensors to what ``principal`` may see."""
    return [] if principal.is_admin else [SensorRecord.analyst_visible.is_(True)]


# --------------------------------------------------------------------------- routes

router = APIRouter(prefix="/api/v1", tags=["sensors"], dependencies=[Depends(require_user)])


@router.get("/sensors", response_model=SensorList)
async def list_sensors(request: Request, principal: CurrentUser) -> SensorList:
    async with AsyncSession(request.app.state.engine) as session:
        records = list(
            (
                await session.scalars(
                    select(SensorRecord).where(*visible_to(principal)).order_by(SensorRecord.name)
                )
            ).all()
        )
        items = await _render(request, session, records)
    return SensorList(
        items=items, active_window_minutes=request.app.state.settings.sensor_active_window_minutes
    )


@router.get("/sensors/{sensor_id}", response_model=SensorOut)
async def get_sensor(request: Request, sensor_id: UUID, principal: CurrentUser) -> SensorOut:
    async with AsyncSession(request.app.state.engine) as session:
        record = await session.scalar(
            select(SensorRecord).where(SensorRecord.id == sensor_id, *visible_to(principal))
        )
        if record is None:
            raise HTTPException(status_code=404, detail="not_found")
        [item] = await _render(request, session, [record])
    return item


@router.post("/admin/sensors", response_model=SensorOut, status_code=201)
async def register_sensor(
    request: Request, body: SensorCreate, admin: CurrentAdmin, response: Response
) -> SensorOut:
    now = datetime.now(UTC)
    # Offline-PCAP sensors reuse the deterministic id stamped on their
    # observations; remote sensors get a random id (inventory only).
    sensor_id = offline_sensor_id(body.kind) if body.mode == "offline_pcap" else uuid4()
    record = SensorRecord(
        id=sensor_id,
        registered_at=now,
        updated_at=now,
        registered_by=admin.user_id,
        **body.model_dump(),
    )
    try:
        async with AsyncSession(request.app.state.engine) as session, session.begin():
            session.add(record)
            await session.flush()
            await audit_request(
                request, "sensor.register", AuditOutcome.SUCCESS,
                target_type="sensor", target_id=str(sensor_id),
                details={"kind": body.kind, "mode": body.mode, "name": body.name},
                transaction=session,
            )  # fmt: skip
            [item] = await _render(request, session, [record])
    except IntegrityError as exc:
        await audit_request(
            request, "sensor.register", AuditOutcome.FAILURE,
            target_type="sensor", details={"reason": "conflict", "kind": body.kind,
                                           "mode": body.mode},
        )  # fmt: skip
        raise HTTPException(status_code=409, detail="sensor_conflict") from exc
    response.headers["Location"] = f"/api/v1/sensors/{sensor_id}"
    return item


@router.patch("/admin/sensors/{sensor_id}", response_model=SensorOut)
async def update_sensor(
    request: Request, sensor_id: UUID, body: SensorUpdate, admin: CurrentAdmin
) -> SensorOut:
    changes = body.model_dump(exclude_unset=True, exclude={"expected_updated_at"})
    if not changes:
        raise HTTPException(status_code=422, detail="no_changes")
    try:
        async with AsyncSession(request.app.state.engine) as session, session.begin():
            record = await session.get(SensorRecord, sensor_id, with_for_update=True)
            if record is None:
                raise HTTPException(status_code=404, detail="not_found")
            if (
                body.expected_updated_at is not None
                and record.updated_at != body.expected_updated_at
            ):
                raise HTTPException(status_code=409, detail="sensor_changed")
            for key, value in changes.items():
                setattr(record, key, value)
            record.updated_at = max(
                datetime.now(UTC), record.updated_at + timedelta(microseconds=1)
            )
            await session.flush()
            await audit_request(
                request, "sensor.update", AuditOutcome.SUCCESS,
                target_type="sensor", target_id=str(sensor_id),
                details={f"changed.{k}": True for k in sorted(changes)},
                transaction=session,
            )  # fmt: skip
            [item] = await _render(request, session, [record])
    except IntegrityError as exc:
        raise HTTPException(status_code=409, detail="sensor_conflict") from exc
    return item
