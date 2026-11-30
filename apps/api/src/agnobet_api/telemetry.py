"""Read-only telemetry API (Phase 1).

Access policy (Phase 2A, ADR-004) — all of these apply, in this order:

1. ``AGNOBET_TELEMETRY_ACCESS``: ``disabled`` answers ``503 telemetry_disabled``
   (production is required to use it in this phase); ``local_only`` (default)
   serves loopback peers only (``403 local_access_only`` otherwise).
2. A valid session is required (``401 not_authenticated`` / ``session_expired``).
3. Scope: admins see all observations; analysts only observations from
   sensors registered with ``analyst_visible`` (deny by default — data from
   unregistered or hidden sensors is invisible to them and answers 404).

Responses never include raw packet payloads or raw engine lines; they expose
normalised fields, bounded attributes and the pointer to the engine record.
"""

from __future__ import annotations

import base64
import ipaddress
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import AfterValidator, BaseModel
from redis.exceptions import RedisError, ResponseError
from sqlalchemy import DateTime, Select, Uuid, and_, func, literal, or_, select, tuple_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from agnobet_api.auth import CurrentUser, Principal, require_user
from agnobet_api.auth_models import SensorRecord
from agnobet_api.log import get_logger
from agnobet_api.telemetry_models import AnalysisRun, NetworkObservation
from agnobet_schema.common import UtcDatetime

log = get_logger("telemetry")

MAX_PAGE = 200


def require_local_access(request: Request) -> None:
    settings = request.app.state.settings
    if settings.telemetry_access == "disabled":
        raise HTTPException(status_code=503, detail="telemetry_disabled")
    host = request.client.host if request.client else ""
    try:
        loopback = ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback = False
    if not loopback:
        raise HTTPException(status_code=403, detail="local_access_only")


router = APIRouter(
    prefix="/api/v1/telemetry",
    tags=["telemetry"],
    dependencies=[Depends(require_local_access), Depends(require_user)],
)

Engine = Literal["suricata", "zeek"]
Kind = Literal["flow", "dns", "http", "tls", "ssh", "ids_alert", "other"]
Transport = Literal["tcp", "udp", "icmp", "other"]


def _ip(value: str | None) -> str | None:
    if value is None:
        return None
    return str(ipaddress.ip_address(value.strip()))


IpParam = Annotated[str | None, AfterValidator(_ip)]
ProtoParam = Annotated[str | None, Query(pattern=r"^[a-z0-9][a-z0-9_.-]{0,63}$")]


# --------------------------------------------------------------------------- models


class EventItem(BaseModel):
    id: UUID
    observed_at: datetime
    engine: str
    kind: str
    engine_event_type: str
    app_protocol: str | None
    transport: str
    src_ip: str
    src_port: int | None
    dst_ip: str
    dst_port: int | None
    run_id: UUID
    origin: str
    is_synthetic: bool
    alert_signature: str | None
    alert_category: str | None


class EventPage(BaseModel):
    items: list[EventItem]
    next_cursor: str | None
    limit: int


class SourceRef(BaseModel):
    engine: str
    engine_version: str
    engine_event_type: str
    engine_record_id: str | None
    run_id: UUID
    log_file: str
    line_number: int
    record_sha256: str
    ruleset: str | None
    evidence_path: str
    """Relative path of the raw engine log inside the run directory."""


class ProvenanceOut(BaseModel):
    origin: str
    is_synthetic: bool
    producer: str
    producer_version: str | None
    sensor_id: UUID
    ingested_at: datetime
    persisted_at: datetime


class EventDetail(EventItem):
    schema_version: str
    community_id: str | None
    attributes: dict[str, Any]
    source: SourceRef
    provenance: ProvenanceOut
    pcap_name: str
    pcap_sha256: str


class RunItem(BaseModel):
    id: UUID
    status: str
    classification: str
    origin: str
    pcap_name: str
    pcap_sha256: str
    pcap_size_bytes: int
    pcap_format: str
    packet_count: int
    started_at: datetime
    analyzed_at: datetime | None
    published_at: datetime | None
    persisted_at: datetime | None
    suricata_version: str | None
    zeek_version: str | None
    suricata_status: str | None
    zeek_status: str | None
    ruleset: str | None
    expected_events: int
    published_events: int
    persisted_events: int
    error_code: str | None


class RunDetail(RunItem):
    suricata_exit_code: int | None
    zeek_exit_code: int | None
    engine_records: dict[str, Any]
    normalization: dict[str, Any]


class RunPage(BaseModel):
    items: list[RunItem]
    total: int
    limit: int
    offset: int


class Summary(BaseModel):
    total_events: int
    synthetic_events: int
    by_engine: dict[str, int]
    by_kind: dict[str, int]
    by_app_protocol: dict[str, int]
    first_observed_at: datetime | None
    last_observed_at: datetime | None
    runs_total: int
    last_run: RunItem | None


class StreamState(BaseModel):
    reachable: bool
    length: int | None
    lag: int | None
    pending: int | None
    consumers: int | None
    dead_letter_length: int | None


class TelemetryHealth(BaseModel):
    state: Literal["connected", "degraded", "disconnected", "no_data"]
    database: Literal["up", "down"]
    stream: StreamState
    total_events: int | None
    last_persisted_at: datetime | None
    mode: Literal["offline_pcap"]
    """Phase 1 only analyses recorded PCAPs; there is no live capture."""


# --------------------------------------------------------------------------- helpers


def scope(principal: Principal) -> list[ColumnElement[bool]]:
    """Observation filter for ``principal`` (empty = unrestricted)."""
    if principal.is_admin:
        return []
    visible = select(SensorRecord.id).where(SensorRecord.analyst_visible.is_(True))
    return [NetworkObservation.sensor_id.in_(visible)]


def _session(request: Request) -> AsyncSession:
    return AsyncSession(request.app.state.engine)


def _encode_cursor(ts: datetime, event_id: UUID) -> str:
    return base64.urlsafe_b64encode(f"{ts.isoformat()}|{event_id}".encode()).decode()


def _decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        ts, eid = raw.split("|", 1)
        parsed = datetime.fromisoformat(ts)
        if parsed.tzinfo is None:
            raise ValueError
        return parsed, UUID(eid)
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=422, detail="invalid_cursor") from exc


def _item(row: NetworkObservation) -> EventItem:
    attrs = row.attributes or {}
    sig, cat = attrs.get("alert.signature"), attrs.get("alert.category")
    return EventItem(
        id=row.id,
        observed_at=row.observed_at,
        engine=row.engine,
        kind=row.kind,
        engine_event_type=row.engine_event_type,
        app_protocol=row.app_protocol,
        transport=row.transport,
        src_ip=str(row.src_ip),
        src_port=row.src_port,
        dst_ip=str(row.dst_ip),
        dst_port=row.dst_port,
        run_id=row.run_id,
        origin=row.origin,
        is_synthetic=row.is_synthetic,
        alert_signature=sig if isinstance(sig, str) else None,
        alert_category=cat if isinstance(cat, str) else None,
    )


def _run_item(run: AnalysisRun, persisted: int, cls: type[RunItem] = RunItem) -> RunItem:
    data = {f: getattr(run, f) for f in cls.model_fields if f != "persisted_events"}
    return cls(**data, persisted_events=persisted)


async def _persisted_counts(session: AsyncSession, run_ids: list[UUID]) -> dict[UUID, int]:
    if not run_ids:
        return {}
    rows = await session.execute(
        select(NetworkObservation.run_id, func.count())
        .where(NetworkObservation.run_id.in_(run_ids))
        .group_by(NetworkObservation.run_id)
    )
    return {r[0]: r[1] for r in rows}


# --------------------------------------------------------------------------- routes


@router.get("/events", response_model=EventPage)
async def list_events(
    request: Request,
    principal: CurrentUser,
    engine: Engine | None = None,
    kind: Kind | None = None,
    transport: Transport | None = None,
    app_protocol: ProtoParam = None,
    run_id: UUID | None = None,
    ip: IpParam = None,
    since: UtcDatetime | None = None,
    until: UtcDatetime | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 50,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
) -> EventPage:
    """Observations, newest first (stable order: observed_at DESC, id DESC)."""
    if since and until and since > until:
        raise HTTPException(status_code=422, detail="invalid_time_range")
    stmt: Select[tuple[NetworkObservation]] = select(NetworkObservation)
    conds = scope(principal)
    if engine:
        conds.append(NetworkObservation.engine == engine)
    if kind:
        conds.append(NetworkObservation.kind == kind)
    if transport:
        conds.append(NetworkObservation.transport == transport)
    if app_protocol:
        conds.append(NetworkObservation.app_protocol == app_protocol)
    if run_id:
        conds.append(NetworkObservation.run_id == run_id)
    if ip:
        conds.append(or_(NetworkObservation.src_ip == ip, NetworkObservation.dst_ip == ip))
    if since:
        conds.append(NetworkObservation.observed_at >= since)
    if until:
        conds.append(NetworkObservation.observed_at <= until)
    if cursor:
        ts, eid = _decode_cursor(cursor)
        conds.append(
            tuple_(NetworkObservation.observed_at, NetworkObservation.id)
            < tuple_(literal(ts, DateTime(timezone=True)), literal(eid, Uuid()))
        )
    if conds:
        stmt = stmt.where(and_(*conds))
    stmt = stmt.order_by(NetworkObservation.observed_at.desc(), NetworkObservation.id.desc()).limit(
        limit + 1
    )
    async with _session(request) as session:
        rows = list((await session.scalars(stmt)).all())
    more = len(rows) > limit
    rows = rows[:limit]
    next_cursor = _encode_cursor(rows[-1].observed_at, rows[-1].id) if more and rows else None
    return EventPage(items=[_item(r) for r in rows], next_cursor=next_cursor, limit=limit)


@router.get("/events/{event_id}", response_model=EventDetail)
async def get_event(request: Request, event_id: UUID, principal: CurrentUser) -> EventDetail:
    async with _session(request) as session:
        row = await session.scalar(
            select(NetworkObservation).where(NetworkObservation.id == event_id, *scope(principal))
        )
        if row is None:
            raise HTTPException(status_code=404, detail="not_found")
        run = await session.get(AnalysisRun, row.run_id)
    assert run is not None  # FK guarantees it  # noqa: S101
    base = _item(row).model_dump()
    return EventDetail(
        **base,
        schema_version=row.schema_version,
        community_id=row.community_id,
        attributes=row.attributes,
        source=SourceRef(
            engine=row.engine,
            engine_version=row.engine_version,
            engine_event_type=row.engine_event_type,
            engine_record_id=row.engine_record_id,
            run_id=row.run_id,
            log_file=row.log_file,
            line_number=row.line_number,
            record_sha256=row.record_sha256,
            ruleset=row.ruleset,
            evidence_path=f"runs/{row.run_id.hex}/{row.engine}/{row.log_file}",
        ),
        provenance=ProvenanceOut(
            origin=row.origin,
            is_synthetic=row.is_synthetic,
            producer=row.producer,
            producer_version=row.producer_version,
            sensor_id=row.sensor_id,
            ingested_at=row.ingested_at,
            persisted_at=row.persisted_at,
        ),
        pcap_name=run.pcap_name,
        pcap_sha256=run.pcap_sha256,
    )


@router.get("/runs", response_model=RunPage)
async def list_runs(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> RunPage:
    async with _session(request) as session:
        total = await session.scalar(select(func.count()).select_from(AnalysisRun)) or 0
        runs = list(
            (
                await session.scalars(
                    select(AnalysisRun)
                    .order_by(AnalysisRun.started_at.desc(), AnalysisRun.id.desc())
                    .limit(limit)
                    .offset(offset)
                )
            ).all()
        )
        counts = await _persisted_counts(session, [r.id for r in runs])
    return RunPage(
        items=[_run_item(r, counts.get(r.id, 0)) for r in runs],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/runs/{run_id}", response_model=RunDetail)
async def get_run(request: Request, run_id: UUID) -> RunDetail:
    async with _session(request) as session:
        run = await session.get(AnalysisRun, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="not_found")
        counts = await _persisted_counts(session, [run_id])
    item = _run_item(run, counts.get(run_id, 0), RunDetail)
    assert isinstance(item, RunDetail)  # noqa: S101
    return item


@router.get("/summary", response_model=Summary)
async def summary(request: Request, principal: CurrentUser) -> Summary:
    obs = NetworkObservation
    conds = scope(principal)
    # GROUPING sets a bit for each omitted column (engine, kind, protocol).
    by_engine, by_kind, by_protocol, all_events = 0b011, 0b101, 0b110, 0b111
    grouping = func.grouping(obs.engine, obs.kind, obs.app_protocol)
    count = func.count()
    aggregates = (
        select(
            grouping.label("grouping"),
            obs.engine,
            obs.kind,
            obs.app_protocol,
            count.label("total"),
            func.count().filter(obs.is_synthetic).label("synthetic"),
            func.min(obs.observed_at).label("first"),
            func.max(obs.observed_at).label("last"),
            func.row_number()
            .over(partition_by=grouping, order_by=(count.desc(), obs.app_protocol))
            .label("rank"),
        )
        .where(*conds)
        .group_by(
            func.grouping_sets(
                tuple_(obs.engine), tuple_(obs.kind), tuple_(obs.app_protocol), tuple_()
            )
        )
        .having(obs.app_protocol.is_not(None) | (grouping != by_protocol))
        .subquery()
    )
    async with _session(request) as session:
        rows = (
            await session.execute(
                select(aggregates).where(
                    (aggregates.c.grouping != by_protocol) | (aggregates.c.rank <= 10)
                )
            )
        ).all()
        runs_total = await session.scalar(select(func.count()).select_from(AnalysisRun)) or 0
        last_run = await session.scalar(
            select(AnalysisRun).order_by(AnalysisRun.started_at.desc()).limit(1)
        )
        counts = await _persisted_counts(session, [last_run.id] if last_run else [])
    totals = next(r for r in rows if r.grouping == all_events)
    return Summary(
        total_events=totals.total,
        synthetic_events=totals.synthetic,
        by_engine={r.engine: r.total for r in rows if r.grouping == by_engine},
        by_kind={r.kind: r.total for r in rows if r.grouping == by_kind},
        by_app_protocol={r.app_protocol: r.total for r in rows if r.grouping == by_protocol},
        first_observed_at=totals.first,
        last_observed_at=totals.last,
        runs_total=runs_total,
        last_run=_run_item(last_run, counts.get(last_run.id, 0)) if last_run else None,
    )


@router.get("/health", response_model=TelemetryHealth)
async def telemetry_health(request: Request, principal: CurrentUser) -> TelemetryHealth:
    """Pipeline state from real dependency reads (never assumed)."""
    state = request.app.state
    settings = state.settings
    db_up, total, last_persisted = True, None, None
    try:
        async with _session(request) as session:
            conds = scope(principal)
            total = (
                await session.scalar(
                    select(func.count()).select_from(NetworkObservation).where(*conds)
                )
                or 0
            )
            last_persisted = await session.scalar(
                select(func.max(NetworkObservation.persisted_at)).where(*conds)
            )
    except (SQLAlchemyError, OSError) as exc:
        db_up = False
        log.warning("telemetry db read failed", extra={"error_type": type(exc).__name__})

    stream = StreamState(
        reachable=False, length=None, lag=None, pending=None, consumers=None,
        dead_letter_length=None,
    )  # fmt: skip
    try:
        r = state.redis
        stream.length = int(await r.xlen(settings.stream))
        stream.dead_letter_length = int(await r.xlen(settings.dead_letter_stream))
        try:
            for g in await r.xinfo_groups(settings.stream):
                name = g.get("name")
                if (name.decode() if isinstance(name, bytes) else name) == settings.consumer_group:
                    stream.pending = int(g.get("pending", 0))
                    stream.consumers = int(g.get("consumers", 0))
                    lag = g.get("lag")
                    stream.lag = int(lag) if lag is not None else None
        except ResponseError:
            pass  # stream does not exist yet: nothing was ever published
        stream.reachable = True
    except (RedisError, OSError) as exc:
        log.warning("telemetry redis read failed", extra={"error_type": type(exc).__name__})

    if not db_up:
        overall: Literal["connected", "degraded", "disconnected", "no_data"] = "disconnected"
    elif not stream.reachable:
        overall = "degraded"
    elif not total:
        overall = "no_data"
    else:
        overall = "connected"
    return TelemetryHealth(
        state=overall,
        database="up" if db_up else "down",
        stream=stream,
        total_events=total,
        last_persisted_at=last_persisted,
        mode="offline_pcap",
    )
