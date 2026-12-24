"""Read-only detection signals API (Phase 2B, ADR-005).

Access policy: identical to telemetry, because signals are derived from it.

1. ``AGNOBET_TELEMETRY_ACCESS`` (``disabled`` → 503, non-loopback → 403);
2. a valid session (401);
3. scope: admins see every signal; analysts only signals whose *every*
   contributing sensor is registered with ``analyst_visible`` (deny by
   default; anything else answers 404). Detector configuration (including
   allow-lists) is admin-only.

Signals are hypotheses, never incidents. There is no write endpoint and no
review lifecycle in this phase. Responses contain normalized metadata,
bounded metrics and pointers to the evidence observations, never raw
payloads.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import ColumnElement, case, func, literal_column, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.auth import CurrentUser, Principal, require_user
from agnobet_api.auth_models import SensorRecord
from agnobet_api.detection_models import DetectionCheckpoint, DetectionSignalRecord, DetectorRecord
from agnobet_api.telemetry import IpParam, require_local_access, scope
from agnobet_api.telemetry_models import NetworkObservation
from agnobet_schema.common import UtcDatetime
from agnobet_schema.detectors import DETECTOR_CATALOG

S = DetectionSignalRecord
MAX_PAGE = 200
MAX_OFFSET = 10_000
WORKER_ACTIVE_SECONDS = 300

DetectorId = Literal[
    "port_scan",
    "ssh_bruteforce",
    "beaconing",
    "dns_tunneling",
    "dga",
    "outbound_transfer",
    "ids_signature",
]
SeverityName = Literal["info", "low", "medium", "high", "critical"]
SEVERITY_RANK = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}

router = APIRouter(
    prefix="/api/v1/detections",
    tags=["detections"],
    dependencies=[Depends(require_local_access), Depends(require_user)],
)


# --------------------------------------------------------------------------- models


class SignalItem(BaseModel):
    id: UUID
    detector: str
    detector_version: str
    rule: str
    title_en: str
    title_tr: str
    severity: str
    confidence: float
    confidence_basis: Literal["heuristic"]
    src_ip: str
    dst_ip: str | None
    dst_port: int | None
    domain: str | None
    entity_kind: str
    window_start: datetime
    window_end: datetime
    detected_at: datetime
    evidence_count: int
    mitre_techniques: list[str]
    origin: str
    is_synthetic: bool
    review_status: str
    """Always ``unreviewed`` in Phase 2B (no incident workflow)."""


class SignalPage(BaseModel):
    items: list[SignalItem]
    total: int
    limit: int
    offset: int


class EvidenceItem(BaseModel):
    id: UUID
    observed_at: datetime
    engine: str
    kind: str
    engine_event_type: str
    transport: str
    src_ip: str
    src_port: int | None
    dst_ip: str
    dst_port: int | None
    app_protocol: str | None
    run_id: UUID
    log_file: str
    line_number: int
    record_sha256: str


class SignalDetail(SignalItem):
    config_version: str
    producer: str
    producer_version: str
    run_ids: list[UUID]
    sensor_ids: list[UUID]
    first_observed_at: datetime
    last_observed_at: datetime
    context: dict[str, Any]
    """BehavioralContext: conditions, metrics, bilingual title/explanation, ATT&CK."""
    evidence: list[EvidenceItem]
    evidence_listed: int
    """Event ids stored on the signal (capped); ``evidence_count`` is the total."""
    evidence_unavailable: int
    """Listed observations no longer present (their analysis run was deleted)."""


class Range(BaseModel):
    first_window_start: datetime | None
    last_window_end: datetime | None
    last_detected_at: datetime | None


class Summary(BaseModel):
    total: int
    by_severity: dict[str, int]
    by_detector: dict[str, int]
    by_origin: dict[str, int]
    synthetic: int
    recent_detectors: list[str]
    """Detectors with signals detected in the last 24 h."""
    range: Range


class DetectorStatus(BaseModel):
    id: str
    version: str
    name: dict[str, str]
    description: dict[str, str]
    telemetry: list[str]
    rules: list[str]
    techniques: list[str]
    status: Literal["enabled", "disabled", "not_deployed"]
    """``not_deployed``: no worker has registered this detector yet."""
    config_version: str | None
    config_sha256: str | None
    config: dict[str, Any] | None
    """Thresholds and allow-lists; admins only (``None`` for analysts)."""
    windows_evaluated: int
    signals_emitted: int
    late_observations: int
    overflow: int
    signals_visible: int
    last_signal_at: datetime | None
    updated_at: datetime | None


class WorkerStatus(BaseModel):
    state: Literal["active", "idle", "never_run"]
    last_checkpoint_at: datetime | None
    messages_committed: int | None


class DetectorCatalog(BaseModel):
    detectors: list[DetectorStatus]
    worker: WorkerStatus


# --------------------------------------------------------------------------- helpers


def signal_scope(principal: Principal) -> list[ColumnElement[bool]]:
    if principal.is_admin:
        return []
    visible = (
        select(func.coalesce(func.array_agg(SensorRecord.id), literal_column("'{}'::uuid[]")))
        .where(SensorRecord.analyst_visible.is_(True))
        .scalar_subquery()
    )
    return [func.cardinality(S.sensor_ids) > 0, S.sensor_ids.contained_by(visible)]


def _item(r: DetectionSignalRecord) -> dict[str, Any]:
    return {
        "id": r.id,
        "detector": r.detector_id,
        "detector_version": r.detector_version,
        "rule": r.rule,
        "title_en": r.title_en,
        "title_tr": r.title_tr,
        "severity": r.severity,
        "confidence": r.confidence,
        "confidence_basis": "heuristic",
        "src_ip": str(r.src_ip),
        "dst_ip": str(r.dst_ip) if r.dst_ip is not None else None,
        "dst_port": r.dst_port,
        "domain": r.domain,
        "entity_kind": r.entity_kind,
        "window_start": r.window_start,
        "window_end": r.window_end,
        "detected_at": r.detected_at,
        "evidence_count": r.evidence_count,
        "mitre_techniques": list(r.mitre_techniques),
        "origin": r.origin,
        "is_synthetic": r.is_synthetic,
        "review_status": r.review_status,
    }


def _session(request: Request) -> AsyncSession:
    return AsyncSession(request.app.state.engine)


def _unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(status_code=503, detail="detections_unavailable")


# --------------------------------------------------------------------------- routes


@router.get("/signals", response_model=SignalPage)
async def list_signals(
    request: Request,
    principal: CurrentUser,
    detector: DetectorId | None = None,
    severity: Annotated[list[SeverityName] | None, Query()] = None,
    origin: Literal["derived", "lab_simulation"] | None = None,
    src_ip: IpParam = None,
    event_id: UUID | None = None,
    since: UtcDatetime | None = None,
    until: UtcDatetime | None = None,
    sort: Literal["window_end", "detected_at", "severity", "confidence"] = "window_end",
    order: Literal["asc", "desc"] = "desc",
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 50,
    offset: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
) -> SignalPage:
    """Signals overlapping ``[since, until]`` (event time), filtered and sorted.
    Sort keys are a fixed allow-list; ties break on ``id`` for a stable order."""
    if since and until and since > until:
        raise HTTPException(status_code=422, detail="invalid_time_range")
    conds = signal_scope(principal)
    if detector:
        conds.append(S.detector_id == detector)
    if severity:
        conds.append(S.severity.in_(severity))
    if origin:
        conds.append(S.origin == origin)
    if src_ip:
        conds.append(S.src_ip == src_ip)
    if event_id:
        obs = NetworkObservation
        conds.extend(
            (
                S.event_ids.contains([event_id]),
                select(obs.id).where(obs.id == event_id, *scope(principal)).exists(),
            )
        )
    if since:
        conds.append(S.window_end > since)
    if until:
        conds.append(S.window_start <= until)
    rank = case(SEVERITY_RANK, value=S.severity, else_=0)
    key = {
        "window_end": S.window_end,
        "detected_at": S.detected_at,
        "severity": rank,
        "confidence": S.confidence,
    }[sort]
    ordering = [key.desc(), S.id.desc()] if order == "desc" else [key.asc(), S.id.asc()]
    try:
        async with _session(request) as session:
            total = int(
                await session.scalar(select(func.count()).select_from(S).where(*conds)) or 0
            )
            rows = (
                await session.scalars(
                    select(S).where(*conds).order_by(*ordering).limit(limit).offset(offset)
                )
            ).all()
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return SignalPage(
        items=[SignalItem(**_item(r)) for r in rows], total=total, limit=limit, offset=offset
    )


@router.get("/signals/{signal_id}", response_model=SignalDetail)
async def get_signal(request: Request, principal: CurrentUser, signal_id: UUID) -> SignalDetail:
    try:
        async with _session(request) as session:
            r = await session.scalar(select(S).where(S.id == signal_id, *signal_scope(principal)))
            if r is None:
                raise HTTPException(status_code=404, detail="not_found")
            Obs = NetworkObservation  # noqa: N806 - short alias for the query below
            obs = (
                await session.scalars(
                    select(Obs)
                    .where(Obs.id.in_(list(r.event_ids)), *scope(principal))
                    .order_by(Obs.observed_at, Obs.id)
                )
            ).all()
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    evidence = [
        EvidenceItem(
            id=o.id,
            observed_at=o.observed_at,
            engine=o.engine,
            kind=o.kind,
            engine_event_type=o.engine_event_type,
            transport=o.transport,
            src_ip=str(o.src_ip),
            src_port=o.src_port,
            dst_ip=str(o.dst_ip),
            dst_port=o.dst_port,
            app_protocol=o.app_protocol,
            run_id=o.run_id,
            log_file=o.log_file,
            line_number=o.line_number,
            record_sha256=o.record_sha256,
        )
        for o in obs
    ]
    return SignalDetail(
        **_item(r),
        config_version=r.config_version,
        producer=r.producer,
        producer_version=r.producer_version,
        run_ids=list(r.run_ids),
        sensor_ids=list(r.sensor_ids),
        first_observed_at=r.first_observed_at,
        last_observed_at=r.last_observed_at,
        context=r.context,
        evidence=evidence,
        evidence_listed=len(r.event_ids),
        evidence_unavailable=len(r.event_ids) - len(evidence),
    )


@router.get("/summary", response_model=Summary)
async def summary(request: Request, principal: CurrentUser) -> Summary:
    conds = signal_scope(principal)
    since = datetime.now(UTC) - timedelta(hours=24)
    try:
        async with _session(request) as session:

            async def grouped(col: Any) -> dict[str, int]:
                rows = (
                    await session.execute(select(col, func.count()).where(*conds).group_by(col))
                ).all()
                return {str(k): int(v) for k, v in rows}

            by_severity = await grouped(S.severity)
            by_detector = await grouped(S.detector_id)
            by_origin = await grouped(S.origin)
            span = (
                await session.execute(
                    select(
                        func.min(S.window_start), func.max(S.window_end), func.max(S.detected_at)
                    ).where(*conds)
                )
            ).one()
            recent = (
                await session.scalars(
                    select(S.detector_id)
                    .where(*conds, S.detected_at >= since)
                    .group_by(S.detector_id)
                    .order_by(S.detector_id)
                )
            ).all()
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return Summary(
        total=sum(by_severity.values()),
        by_severity={k: by_severity.get(k, 0) for k in SEVERITY_RANK},
        by_detector={d["id"]: by_detector.get(d["id"], 0) for d in DETECTOR_CATALOG},
        by_origin={k: by_origin.get(k, 0) for k in ("derived", "lab_simulation")},
        synthetic=by_origin.get("lab_simulation", 0),
        recent_detectors=list(recent),
        range=Range(first_window_start=span[0], last_window_end=span[1], last_detected_at=span[2]),
    )


@router.get("/detectors", response_model=DetectorCatalog)
async def detectors(request: Request, principal: CurrentUser) -> DetectorCatalog:
    conds = signal_scope(principal)
    try:
        async with _session(request) as session:
            records = {
                r.detector_id: r for r in (await session.scalars(select(DetectorRecord))).all()
            }
            counts = {
                str(k): (int(n), last)
                for k, n, last in (
                    await session.execute(
                        select(S.detector_id, func.count(), func.max(S.detected_at))
                        .where(*conds)
                        .group_by(S.detector_id)
                    )
                ).all()
            }
            cp = (
                await session.execute(
                    select(DetectionCheckpoint.updated_at, DetectionCheckpoint.messages_committed)
                    .where(DetectionCheckpoint.consumer.not_in(["replay"]))
                    .order_by(DetectionCheckpoint.updated_at.desc())
                    .limit(1)
                )
            ).first()
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    out: list[DetectorStatus] = []
    for d in DETECTOR_CATALOG:
        rec = records.get(d["id"])
        n, last = counts.get(d["id"], (0, None))
        out.append(
            DetectorStatus(
                id=d["id"],
                version=d["version"],
                name=dict(d["name"]),
                description=dict(d["description"]),
                telemetry=d["telemetry"],
                rules=d["rules"],
                techniques=d["techniques"],
                status="not_deployed"
                if rec is None
                else ("enabled" if rec.enabled else "disabled"),
                config_version=rec.config_version if rec else None,
                config_sha256=rec.config_sha256 if rec else None,
                config=rec.config if rec and principal.is_admin else None,
                windows_evaluated=rec.windows_evaluated if rec else 0,
                signals_emitted=rec.signals_emitted if rec else 0,
                late_observations=rec.late_observations if rec else 0,
                overflow=rec.entity_overflow if rec else 0,
                signals_visible=n,
                last_signal_at=last,
                updated_at=rec.updated_at if rec else None,
            )
        )
    if cp is None:
        worker = WorkerStatus(state="never_run", last_checkpoint_at=None, messages_committed=None)
    else:
        fresh = datetime.now(UTC) - cp[0] <= timedelta(seconds=WORKER_ACTIVE_SECONDS)
        worker = WorkerStatus(
            state="active" if fresh else "idle",
            last_checkpoint_at=cp[0],
            messages_committed=int(cp[1]),
        )
    return DetectorCatalog(detectors=out, worker=worker)
