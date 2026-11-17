"""Bounded evidence pages for abstract topology; no geolocation inference."""

from __future__ import annotations

import ipaddress
from datetime import datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import any_, literal, select, text, tuple_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.auth import CurrentUser, require_user
from agnobet_api.auth_models import SensorRecord
from agnobet_api.detection_models import DetectionSignalRecord as S
from agnobet_api.detections import signal_scope
from agnobet_api.incident_models import IncidentRecord as I
from agnobet_api.incident_models import IncidentSignal
from agnobet_api.incidents import incident_scope
from agnobet_api.intel_models import IntelIndicator, IntelMatch
from agnobet_api.telemetry import (
    ProtoParam,
    _decode_cursor,
    _encode_cursor,
    require_local_access,
    scope,
)
from agnobet_api.telemetry_models import NetworkObservation as O
from agnobet_schema.common import UtcDatetime

router = APIRouter(
    prefix="/api/v1/visualization",
    tags=["visualization"],
    dependencies=[Depends(require_local_access), Depends(require_user)],
)
Severity = Literal["info", "low", "medium", "high", "critical"]


def address_class(ip: str, synthetic: bool) -> str:
    if synthetic:
        return "laboratory"
    address = ipaddress.ip_address(ip)
    if address.is_global:
        return "public_unknown"
    private = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")
    return "private" if any(address in ipaddress.ip_network(n) for n in private) else "reserved"


class Observation(BaseModel):
    id: UUID
    run_id: UUID
    sensor_id: UUID
    origin: str
    is_synthetic: bool
    observed_at: datetime
    src_ip: str
    dst_ip: str
    src_class: str
    dst_class: str
    src_port: int | None
    dst_port: int | None
    transport: str
    protocol: str
    engine: str
    kind: str
    log_file: str
    line_number: int
    record_sha256: str


class Signal(BaseModel):
    id: UUID
    severity: Severity
    title_tr: str
    title_en: str
    event_ids: list[UUID]


class Incident(BaseModel):
    id: UUID
    severity: Severity
    risk_score: float
    title_tr: str
    title_en: str
    signal_ids: list[UUID]


class Match(BaseModel):
    id: UUID
    observation_id: UUID
    indicator_id: UUID
    value: str
    field: str
    status: str
    providers: list[str]


class EvidencePage(BaseModel):
    observations: list[Observation]
    signals: list[Signal]
    incidents: list[Incident]
    matches: list[Match]
    next_cursor: str | None
    limit: int
    context_limited: bool
    geography: Literal["unavailable"] = "unavailable"


@router.get("/observations", response_model=EvidencePage)
async def observations(
    request: Request,
    principal: CurrentUser,
    sensor_id: UUID | None = None,
    incident_id: UUID | None = None,
    protocol: ProtoParam = None,
    severity: Severity | None = None,
    since: UtcDatetime | None = None,
    until: UtcDatetime | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 250,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
) -> EvidencePage:
    if since and until and (since > until or until - since > timedelta(days=366)):
        raise HTTPException(422, "invalid_time_range")
    conds = scope(principal)
    if sensor_id:
        conds.append(O.sensor_id == sensor_id)
    if protocol:
        conds.append((O.transport == protocol) | (O.app_protocol == protocol))
    if since:
        conds.append(O.observed_at >= since)
    if until:
        conds.append(O.observed_at <= until)
    if cursor:
        stamp, event_id = _decode_cursor(cursor)
        conds.append(tuple_(O.observed_at, O.id) < tuple_(literal(stamp), literal(event_id)))
    try:
        async with AsyncSession(request.app.state.engine) as session:
            await session.execute(text("SET LOCAL statement_timeout = '2000ms'"))
            if incident_id:
                incident = await session.scalar(
                    select(I).where(I.id == incident_id, *incident_scope(principal))
                )
                if incident is None:
                    raise HTTPException(404, "not_found")
                membership = (
                    select(S.id)
                    .join(IncidentSignal, IncidentSignal.signal_id == S.id)
                    .where(
                        IncidentSignal.incident_id == incident_id,
                        O.id == any_(S.event_ids),
                        *signal_scope(principal),
                    )
                    .exists()
                )
                conds.append(membership)
            if severity:
                conds.append(
                    select(S.id)
                    .where(
                        O.id == any_(S.event_ids),
                        S.severity == severity,
                        *signal_scope(principal),
                    )
                    .exists()
                )
            rows = list(
                (
                    await session.scalars(
                        select(O)
                        .where(*conds)
                        .order_by(O.observed_at.desc(), O.id.desc())
                        .limit(limit + 1)
                    )
                ).all()
            )
            more = len(rows) > limit
            rows = rows[:limit]
            ids = {r.id for r in rows}
            signals = (
                list(
                    (
                        await session.scalars(
                            select(S)
                            .where(
                                S.event_ids.overlap(list(ids)),
                                *signal_scope(principal),
                            )
                            .order_by(S.id)
                            .limit(257)
                        )
                    ).all()
                )
                if ids
                else []
            )
            signal_ids = [s.id for s in signals[:256]]
            incident_rows = (
                (
                    await session.execute(
                        select(I, IncidentSignal.signal_id)
                        .join(
                            IncidentSignal,
                            IncidentSignal.incident_id == I.id,
                        )
                        .where(IncidentSignal.signal_id.in_(signal_ids), *incident_scope(principal))
                        .order_by(I.id, IncidentSignal.signal_id)
                        .limit(513)
                    )
                ).all()
                if signal_ids
                else []
            )
            match_rows = (
                (
                    await session.execute(
                        select(IntelMatch, IntelIndicator.value)
                        .join(
                            IntelIndicator,
                            IntelIndicator.id == IntelMatch.indicator_id,
                        )
                        .where(
                            IntelMatch.observation_id.in_(ids),
                            *(
                                []
                                if principal.is_admin
                                else [
                                    IntelMatch.sensor_id.in_(
                                        select(SensorRecord.id).where(
                                            SensorRecord.analyst_visible.is_(True)
                                        )
                                    )
                                ]
                            ),
                        )
                        .order_by(IntelMatch.id)
                        .limit(513)
                    )
                ).all()
                if ids
                else []
            )
    except SQLAlchemyError as exc:
        raise HTTPException(503, "visualization_unavailable") from exc
    cases: dict[UUID, Incident] = {}
    for case, sid in incident_rows[:512]:
        if case.id not in cases:
            cases[case.id] = Incident(
                id=case.id,
                severity=case.severity,
                risk_score=case.risk_score,
                title_tr=case.title_tr,
                title_en=case.title_en,
                signal_ids=[],
            )
        cases[case.id].signal_ids.append(sid)
    return EvidencePage(
        observations=[
            Observation(
                **{
                    k: getattr(r, k)
                    for k in (
                        "id",
                        "run_id",
                        "sensor_id",
                        "origin",
                        "is_synthetic",
                        "observed_at",
                        "src_port",
                        "dst_port",
                        "transport",
                        "engine",
                        "kind",
                        "log_file",
                        "line_number",
                        "record_sha256",
                    )
                },
                src_ip=str(r.src_ip),
                dst_ip=str(r.dst_ip),
                protocol=r.app_protocol or r.transport,
                src_class=address_class(str(r.src_ip), r.is_synthetic),
                dst_class=address_class(str(r.dst_ip), r.is_synthetic),
            )
            for r in rows
        ],
        signals=[
            Signal(
                id=s.id,
                severity=s.severity,
                title_tr=s.title_tr,
                title_en=s.title_en,
                event_ids=sorted(ids.intersection(s.event_ids)),
            )
            for s in signals[:256]
        ],
        incidents=list(cases.values()),
        matches=[
            Match(
                id=m.id,
                observation_id=m.observation_id,
                indicator_id=m.indicator_id,
                value=value,
                field=m.field,
                status=m.status,
                providers=m.providers,
            )
            for m, value in match_rows[:512]
        ],
        next_cursor=_encode_cursor(rows[-1].observed_at, rows[-1].id) if more else None,
        limit=limit,
        context_limited=len(signals) > 256 or len(incident_rows) > 512 or len(match_rows) > 512,
    )
