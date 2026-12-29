"""Incident case-management API (Phase 2C, ADR-006).

Access policy (same gates as telemetry and detections, because incidents are
derived from them):

1. ``AGNOBET_TELEMETRY_ACCESS`` (``disabled`` → 503, non-loopback → 403);
2. a valid session (401); unsafe methods also need the trusted ``Origin`` and
   the session-bound CSRF token (403);
3. object scope: admins see every incident; analysts only incidents whose
   *every* contributing sensor is ``analyst_visible`` (deny by default). An
   incident outside the scope answers 404 on every route — detail, timeline,
   evidence and every mutation — and is excluded from lists, counts and
   summaries, so ids and totals leak nothing;
4. per-action authorization (:mod:`agnobet_api.incident_lifecycle`).

Concurrency: every mutation names the ``expected_version`` it was based on.
The row is locked (``FOR UPDATE``) and the version compared; a mismatch
answers ``409 incident_conflict`` instead of overwriting another analyst's
(or the correlator's) change. Every mutation appends to ``incident_history``
in the same transaction and is written to the audit trail (success, denied
and failed attempts alike). Note bodies never enter the audit trail.

An incident is an investigation case, not proof of compromise, and nothing
here performs or implies containment.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import AfterValidator, BaseModel, ConfigDict, Field
from sqlalchemy import ColumnElement, Uuid, any_, case, func, literal, literal_column, select
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api import incident_lifecycle as lc
from agnobet_api.audit import audit_request
from agnobet_api.auth import CurrentUser, Principal, require_user
from agnobet_api.auth_models import SensorRecord, User
from agnobet_api.detection_models import DetectionSignalRecord
from agnobet_api.detections import signal_scope
from agnobet_api.incident_models import (
    CorrelationState,
    IncidentEntity,
    IncidentHistory,
    IncidentNote,
    IncidentRecord,
    IncidentSignal,
)
from agnobet_api.telemetry import require_local_access, scope
from agnobet_api.telemetry_models import AnalysisRun, NetworkObservation
from agnobet_schema.common import UtcDatetime
from agnobet_schema.models import AuditOutcome

I = IncidentRecord  # noqa: E741 - table alias
S = DetectionSignalRecord
IS = IncidentSignal
H = IncidentHistory
MAX_PAGE = 100
MAX_OFFSET = 10_000
MAX_BODY_BYTES = 16 * 1024
MAX_TIMELINE = 2000
MAX_OBSERVATIONS_PER_SIGNAL = 50
CORRELATOR_ACTIVE_SECONDS = 300
SEVERITY_RANK = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}

StatusName = Literal["new", "triaged", "investigating", "resolved", "closed"]
SeverityName = Literal["info", "low", "medium", "high", "critical"]
DispositionName = Literal["true_positive", "false_positive", "benign_authorized", "inconclusive"]
RuleName = Literal[
    "recon_to_ssh",
    "recon_to_suspicious_comm",
    "ssh_to_beacon",
    "dns_tunnel_to_outbound",
    "dga_to_beacon",
    "repeated_activity",
]
DetectorName = Literal[
    "port_scan",
    "ssh_bruteforce",
    "beaconing",
    "dns_tunneling",
    "dga",
    "outbound_transfer",
    "ids_signature",
]

_CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u2028\u2029\u202a-\u202e\u2066-\u2069]")


def _clean(value: str) -> str:
    """Analyst text: stored verbatim (rendered as text only, never as HTML), but
    control characters and bidirectional overrides are rejected, and newlines
    normalized."""
    if _CONTROL.search(value):
        raise ValueError("control characters are not allowed")
    text = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        raise ValueError("must not be empty")
    return text


NoteText = Annotated[str, Field(min_length=1, max_length=4000), AfterValidator(_clean)]
ReasonText = Annotated[str, Field(min_length=1, max_length=1000), AfterValidator(_clean)]


async def limit_body(request: Request) -> None:
    """Reject oversized bodies before JSON parsing (all incident writes are small)."""
    declared = request.headers.get("content-length")
    if declared is not None and (not declared.isdigit() or int(declared) > MAX_BODY_BYTES):
        raise HTTPException(status_code=413, detail="payload_too_large")
    if len(await request.body()) > MAX_BODY_BYTES:
        raise HTTPException(status_code=413, detail="payload_too_large")


router = APIRouter(
    prefix="/api/v1/incidents",
    tags=["incidents"],
    dependencies=[Depends(require_local_access), Depends(require_user)],
)


# --------------------------------------------------------------------------- models


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AssignIn(_In):
    expected_version: int = Field(ge=1)
    assignee_id: UUID | None


class TransitionIn(_In):
    expected_version: int = Field(ge=1)
    to_status: StatusName
    reason: ReasonText | None = None


class DispositionIn(_In):
    expected_version: int = Field(ge=1)
    disposition: DispositionName
    reason: ReasonText


class SeverityIn(_In):
    expected_version: int = Field(ge=1)
    severity: SeverityName | None
    """``None`` reverts to the computed severity."""
    reason: ReasonText


class NoteIn(_In):
    client_request_id: UUID
    """Idempotency key: retrying the same request returns the same note."""
    body: NoteText


class UserRef(BaseModel):
    id: UUID
    display_name: str
    role: str


class IncidentItem(BaseModel):
    id: UUID
    title_en: str
    title_tr: str
    status: str
    severity: str
    computed_severity: str
    severity_overridden: bool
    risk_score: float
    evidence_strength: float
    score_basis: Literal["heuristic"]
    rule_id: str
    rules: list[str]
    detectors: list[str]
    anchor_ip: str
    first_observed_at: datetime
    last_observed_at: datetime
    created_at: datetime
    updated_at: datetime
    assignee: UserRef | None
    signal_count: int
    disposition: str | None
    mitre_techniques: list[str]
    origin: str
    is_synthetic: bool
    version: int


class IncidentPage(BaseModel):
    items: list[IncidentItem]
    total: int
    limit: int
    offset: int


class EntityOut(BaseModel):
    kind: str
    value: str
    role: str


class MemberSignal(BaseModel):
    id: UUID
    detector: str
    rule: str
    title_en: str
    title_tr: str
    severity: str
    confidence: float
    src_ip: str
    dst_ip: str | None
    dst_port: int | None
    domain: str | None
    first_observed_at: datetime
    last_observed_at: datetime
    detected_at: datetime
    evidence_count: int
    mitre_techniques: list[str]
    role: str
    rule_id: str | None
    relation: str | None
    partner_signal_id: UUID | None
    duplicate_of: UUID | None
    independence: float
    attached_at: datetime


class Allowed(BaseModel):
    transitions: list[str]
    resolve_requires_disposition: bool
    assign: Literal["any", "claim", "release"] | None
    disposition: bool
    severity: bool
    note: bool


class IncidentDetail(IncidentItem):
    summary_en: str
    summary_tr: str
    rule_version: str
    config_version: str
    score_breakdown: dict[str, Any]
    severity_override: str | None
    entities: list[EntityOut]
    signals: list[MemberSignal]
    duplicate_count: int
    related_incident_id: UUID | None
    disposition_by: UserRef | None
    disposition_at: datetime | None
    closure_reason: str | None
    resolved_at: datetime | None
    closed_at: datetime | None
    allowed: Allowed


class TimelineEntry(BaseModel):
    kind: str
    """``observations`` | ``signal_detected`` | a history action | ``note``."""
    time: datetime
    time_basis: Literal["event", "processing", "analyst"]
    """event = traffic time (sensor clock); processing = when AgNobet derived it;
    analyst = when a person acted."""
    end_time: datetime | None = None
    actor: UserRef | None = None
    actor_type: str | None = None
    signal_id: UUID | None = None
    from_status: str | None = None
    to_status: str | None = None
    version: int | None = None
    details: dict[str, Any] = Field(default_factory=dict)
    note_id: UUID | None = None
    body: str | None = None


class Timeline(BaseModel):
    incident_id: UUID
    entries: list[TimelineEntry]
    truncated: bool
    users: list[UserRef]
    """Display names of the users this incident's history refers to (actors and
    assignees) — nobody else."""


class ObservationOut(BaseModel):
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
    sensor_id: UUID
    log_file: str
    line_number: int
    record_sha256: str


class EvidenceSignal(MemberSignal):
    run_ids: list[UUID]
    sensor_ids: list[UUID]
    producer: str
    producer_version: str
    config_version: str
    observations: list[ObservationOut]
    observations_listed: int
    observations_unavailable: int


class RunOut(BaseModel):
    id: UUID
    pcap_name: str
    pcap_sha256: str
    classification: str
    origin: str
    suricata_version: str | None
    zeek_version: str | None
    analyzed_at: datetime | None
    persisted_at: datetime | None


class SensorOut(BaseModel):
    id: UUID
    name: str
    kind: str


class Evidence(BaseModel):
    incident_id: UUID
    chain: list[str]
    runs: list[RunOut]
    sensors: list[SensorOut]
    signals: list[EvidenceSignal]


class RecentChange(BaseModel):
    incident_id: UUID
    title_en: str
    title_tr: str
    action: str
    actor_type: str
    occurred_at: datetime


class CorrelatorStatus(BaseModel):
    state: Literal["active", "idle", "never_run"]
    last_heartbeat_at: datetime | None
    config_version: str | None


class Summary(BaseModel):
    total: int
    open: int
    by_status: dict[str, int]
    by_severity: dict[str, int]
    open_by_severity: dict[str, int]
    by_origin: dict[str, int]
    assigned_to_me: int
    unassigned_open: int
    recent_changes: list[RecentChange]
    correlator: CorrelatorStatus


class Assignees(BaseModel):
    items: list[UserRef]


class NoteOut(BaseModel):
    id: UUID
    incident_id: UUID
    author: UserRef
    body: str
    created_at: datetime
    created: bool
    """False when the request id was already used (idempotent retry)."""


# --------------------------------------------------------------------------- helpers


def incident_scope(principal: Principal) -> list[ColumnElement[bool]]:
    if principal.is_admin:
        return []
    visible = (
        select(func.coalesce(func.array_agg(SensorRecord.id), literal_column("'{}'::uuid[]")))
        .where(SensorRecord.analyst_visible.is_(True))
        .scalar_subquery()
    )
    return [func.cardinality(I.sensor_ids) > 0, I.sensor_ids.contained_by(visible)]


def _session(request: Request) -> AsyncSession:
    return AsyncSession(request.app.state.engine)


def _unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(status_code=503, detail="incidents_unavailable")


async def _users(session: AsyncSession, ids: set[UUID]) -> dict[UUID, UserRef]:
    if not ids:
        return {}
    rows = (
        await session.execute(
            select(User.id, User.display_name, User.role).where(User.id.in_(list(ids)))
        )
    ).all()
    return {r[0]: UserRef(id=r[0], display_name=r[1], role=r[2]) for r in rows}


def _item(r: IncidentRecord, users: dict[UUID, UserRef]) -> dict[str, Any]:
    return {
        "id": r.id,
        "title_en": r.title_en,
        "title_tr": r.title_tr,
        "status": r.status,
        "severity": r.severity,
        "computed_severity": r.computed_severity,
        "severity_overridden": r.severity_override is not None,
        "risk_score": r.risk_score,
        "evidence_strength": r.evidence_strength,
        "score_basis": "heuristic",
        "rule_id": r.rule_id,
        "rules": list(r.rules),
        "detectors": list(r.detectors),
        "anchor_ip": str(r.anchor_ip),
        "first_observed_at": r.first_observed_at,
        "last_observed_at": r.last_observed_at,
        "created_at": r.created_at,
        "updated_at": r.updated_at,
        "assignee": users.get(r.assignee_id) if r.assignee_id else None,
        "signal_count": r.signal_count,
        "disposition": r.disposition,
        "mitre_techniques": list(r.mitre_techniques),
        "origin": r.origin,
        "is_synthetic": r.is_synthetic,
        "version": r.version,
    }


async def _visible(
    session: AsyncSession, principal: Principal, incident_id: UUID
) -> IncidentRecord:
    row = await session.scalar(select(I).where(I.id == incident_id, *incident_scope(principal)))
    if row is None:
        raise HTTPException(status_code=404, detail="not_found")
    return row


# --------------------------------------------------------------------------- reads


@router.get("", response_model=IncidentPage)
async def list_incidents(
    request: Request,
    principal: CurrentUser,
    status: Annotated[list[StatusName] | None, Query()] = None,
    severity: Annotated[list[SeverityName] | None, Query()] = None,
    assignee: Annotated[str | None, Query(pattern=r"^(me|unassigned|[0-9a-fA-F-]{36})$")] = None,
    rule: RuleName | None = None,
    detector: DetectorName | None = None,
    signal_id: UUID | None = None,
    origin: Literal["derived", "lab_simulation"] | None = None,
    since: UtcDatetime | None = None,
    until: UtcDatetime | None = None,
    sort: Literal["last_observed_at", "risk_score", "severity", "created_at", "updated_at"] = (
        "last_observed_at"
    ),
    order: Literal["asc", "desc"] = "desc",
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 25,
    offset: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
) -> IncidentPage:
    """Incidents whose observed span overlaps ``[since, until]`` (event time).
    Sort keys are a fixed allow-list; ties break on ``id`` (stable paging)."""
    if since and until and since > until:
        raise HTTPException(status_code=422, detail="invalid_time_range")
    conds = incident_scope(principal)
    if status:
        conds.append(I.status.in_(status))
    if severity:
        conds.append(I.severity.in_(severity))
    if assignee == "me":
        conds.append(I.assignee_id == principal.user_id)
    elif assignee == "unassigned":
        conds.append(I.assignee_id.is_(None))
    elif assignee:
        try:
            conds.append(I.assignee_id == UUID(assignee))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="validation_error") from exc
    if rule:
        conds.append(I.rules.contains([rule]))
    if detector:
        conds.append(I.detectors.contains([detector]))
    if signal_id:
        conds.append(
            select(IS.incident_id)
            .join(S, S.id == IS.signal_id)
            .where(IS.incident_id == I.id, IS.signal_id == signal_id, *signal_scope(principal))
            .exists()
        )
    if origin:
        conds.append(I.origin == origin)
    if since:
        conds.append(I.last_observed_at >= since)
    if until:
        conds.append(I.first_observed_at <= until)
    key = {
        "last_observed_at": I.last_observed_at,
        "risk_score": I.risk_score,
        "severity": case(SEVERITY_RANK, value=I.severity, else_=0),
        "created_at": I.created_at,
        "updated_at": I.updated_at,
    }[sort]
    ordering = [key.desc(), I.id.desc()] if order == "desc" else [key.asc(), I.id.asc()]
    try:
        async with _session(request) as session:
            total = int(
                await session.scalar(select(func.count()).select_from(I).where(*conds)) or 0
            )
            rows = (
                await session.scalars(
                    select(I).where(*conds).order_by(*ordering).limit(limit).offset(offset)
                )
            ).all()
            users = await _users(session, {r.assignee_id for r in rows if r.assignee_id})
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return IncidentPage(
        items=[IncidentItem(**_item(r, users)) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/summary", response_model=Summary)
async def summary(request: Request, principal: CurrentUser) -> Summary:
    conds = incident_scope(principal)
    is_open = I.status.in_(sorted(lc.OPEN))
    try:
        async with _session(request) as session:

            async def grouped(col: Any, *extra: ColumnElement[bool]) -> dict[str, int]:
                rows = (
                    await session.execute(
                        select(col, func.count()).where(*conds, *extra).group_by(col)
                    )
                ).all()
                return {str(k): int(v) for k, v in rows}

            by_status = await grouped(I.status)
            by_severity = await grouped(I.severity)
            open_sev = await grouped(I.severity, is_open)
            by_origin = await grouped(I.origin)
            mine = int(
                await session.scalar(
                    select(func.count())
                    .select_from(I)
                    .where(*conds, is_open, I.assignee_id == principal.user_id)
                )
                or 0
            )
            unassigned = int(
                await session.scalar(
                    select(func.count())
                    .select_from(I)
                    .where(*conds, is_open, I.assignee_id.is_(None))
                )
                or 0
            )
            recent = (
                await session.execute(
                    select(I.id, I.title_en, I.title_tr, H.action, H.actor_type, H.occurred_at)
                    .join(H, H.incident_id == I.id)
                    .where(*conds)
                    .order_by(H.occurred_at.desc(), H.id.desc())
                    .limit(10)
                )
            ).all()
            state = (
                await session.execute(
                    select(CorrelationState.updated_at, CorrelationState.config_version)
                    .order_by(CorrelationState.updated_at.desc())
                    .limit(1)
                )
            ).first()
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    if state is None:
        corr = CorrelatorStatus(state="never_run", last_heartbeat_at=None, config_version=None)
    else:
        fresh = datetime.now(UTC) - state[0] <= timedelta(seconds=CORRELATOR_ACTIVE_SECONDS)
        corr = CorrelatorStatus(
            state="active" if fresh else "idle", last_heartbeat_at=state[0], config_version=state[1]
        )
    statuses = ("new", "triaged", "investigating", "resolved", "closed")
    return Summary(
        total=sum(by_status.values()),
        open=sum(by_status.get(s, 0) for s in lc.OPEN),
        by_status={s: by_status.get(s, 0) for s in statuses},
        by_severity={k: by_severity.get(k, 0) for k in SEVERITY_RANK},
        open_by_severity={k: open_sev.get(k, 0) for k in SEVERITY_RANK},
        by_origin={k: by_origin.get(k, 0) for k in ("derived", "lab_simulation")},
        assigned_to_me=mine,
        unassigned_open=unassigned,
        recent_changes=[
            RecentChange(
                incident_id=r[0],
                title_en=r[1],
                title_tr=r[2],
                action=r[3],
                actor_type=r[4],
                occurred_at=r[5],
            )
            for r in recent
        ],
        correlator=corr,
    )


@router.get("/assignees", response_model=Assignees)
async def assignees(request: Request, principal: CurrentUser) -> Assignees:
    """Admins may assign any active user; analysts only themselves (the user
    directory is not disclosed to analysts)."""
    try:
        async with _session(request) as session:
            stmt = select(User.id, User.display_name, User.role).where(User.is_active.is_(True))
            if not principal.is_admin:
                stmt = stmt.where(User.id == principal.user_id)
            rows = (await session.execute(stmt.order_by(User.display_name, User.id))).all()
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return Assignees(items=[UserRef(id=r[0], display_name=r[1], role=r[2]) for r in rows])


def _member(sig: DetectionSignalRecord, m: IncidentSignal) -> dict[str, Any]:
    return {
        "id": sig.id,
        "detector": sig.detector_id,
        "rule": sig.rule,
        "title_en": sig.title_en,
        "title_tr": sig.title_tr,
        "severity": sig.severity,
        "confidence": sig.confidence,
        "src_ip": str(sig.src_ip),
        "dst_ip": str(sig.dst_ip) if sig.dst_ip is not None else None,
        "dst_port": sig.dst_port,
        "domain": sig.domain,
        "first_observed_at": sig.first_observed_at,
        "last_observed_at": sig.last_observed_at,
        "detected_at": sig.detected_at,
        "evidence_count": sig.evidence_count,
        "mitre_techniques": list(sig.mitre_techniques),
        "role": m.role,
        "rule_id": m.rule_id,
        "relation": m.relation,
        "partner_signal_id": m.partner_signal_id,
        "duplicate_of": m.duplicate_of,
        "independence": m.independence,
        "attached_at": m.attached_at,
    }


async def _members(
    session: AsyncSession, incident_id: UUID
) -> list[tuple[DetectionSignalRecord, IncidentSignal]]:
    rows = (
        await session.execute(
            select(S, IS)
            .join(IS, IS.signal_id == S.id)
            .where(IS.incident_id == incident_id)
            .order_by(S.first_observed_at, S.id)
        )
    ).all()
    return [(r[0], r[1]) for r in rows]


async def _detail(
    session: AsyncSession, principal: Principal, row: IncidentRecord
) -> IncidentDetail:
    members = await _members(session, row.id)
    entities = (
        await session.scalars(
            select(IncidentEntity)
            .where(IncidentEntity.incident_id == row.id)
            .order_by(IncidentEntity.role, IncidentEntity.kind, IncidentEntity.value)
        )
    ).all()
    users = await _users(session, {u for u in (row.assignee_id, row.disposition_by) if u})
    related = None
    if row.related_incident_id is not None:
        rel = await session.scalar(
            select(I.id).where(I.id == row.related_incident_id, *incident_scope(principal))
        )
        related = rel
    actor = str(principal.user_id)
    return IncidentDetail(
        **_item(row, users),
        summary_en=row.summary_en,
        summary_tr=row.summary_tr,
        rule_version=row.rule_version,
        config_version=row.config_version,
        score_breakdown=row.score_breakdown,
        severity_override=row.severity_override,
        entities=[EntityOut(kind=e.kind, value=e.value, role=e.role) for e in entities],
        signals=[MemberSignal(**_member(s, m)) for s, m in members],
        duplicate_count=sum(1 for _, m in members if m.role == "duplicate"),
        related_incident_id=related,
        disposition_by=users.get(row.disposition_by) if row.disposition_by else None,
        disposition_at=row.disposition_at,
        closure_reason=row.closure_reason,
        resolved_at=row.resolved_at,
        closed_at=row.closed_at,
        allowed=Allowed.model_validate(
            lc.allowed_actions(
                row.status,
                is_admin=principal.is_admin,
                actor_id=actor,
                assignee=str(row.assignee_id) if row.assignee_id else None,
                has_disposition=row.disposition is not None,
            )
        ),
    )


@router.get("/{incident_id}", response_model=IncidentDetail)
async def get_incident(
    request: Request, principal: CurrentUser, incident_id: UUID
) -> IncidentDetail:
    try:
        async with _session(request) as session:
            row = await _visible(session, principal, incident_id)
            return await _detail(session, principal, row)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc


@router.get("/{incident_id}/timeline", response_model=Timeline)
async def timeline(request: Request, principal: CurrentUser, incident_id: UUID) -> Timeline:
    """Observation spans (event time), detection times (processing time),
    correlation and score changes (processing time), analyst actions and notes
    (analyst time). Only recorded facts; nothing is inferred."""
    try:
        async with _session(request) as session:
            row = await _visible(session, principal, incident_id)
            members = await _members(session, row.id)
            hist = (
                await session.scalars(
                    select(H)
                    .where(H.incident_id == row.id)
                    .order_by(H.occurred_at, H.id)
                    .limit(MAX_TIMELINE)
                )
            ).all()
            notes = (
                await session.scalars(
                    select(IncidentNote)
                    .where(IncidentNote.incident_id == row.id)
                    .order_by(IncidentNote.created_at, IncidentNote.id)
                    .limit(MAX_TIMELINE)
                )
            ).all()
            ids: set[UUID] = {n.author_id for n in notes}
            for h in hist:
                refs = [h.actor_id] if h.actor_type == "user" else []
                refs += [str(h.details.get(k) or "") for k in ("from_assignee", "to_assignee")]
                for ref in refs:
                    try:
                        ids.add(UUID(ref))
                    except ValueError:
                        continue
            users = await _users(session, ids)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    entries: list[TimelineEntry] = []
    for sig, m in members:
        if m.role == "duplicate":
            continue
        common = {"signal_id": sig.id, "details": {
            "detector": sig.detector_id, "rule": sig.rule, "role": m.role,
            "title_en": sig.title_en, "title_tr": sig.title_tr,
            "evidence_count": sig.evidence_count, "src_ip": str(sig.src_ip),
            "dst_ip": str(sig.dst_ip) if sig.dst_ip is not None else None,
        }}  # fmt: skip
        entries.append(
            TimelineEntry(
                kind="observations",
                time=sig.first_observed_at,
                end_time=sig.last_observed_at,
                time_basis="event",
                **common,
            )
        )
        entries.append(
            TimelineEntry(
                kind="signal_detected", time=sig.detected_at, time_basis="processing", **common
            )
        )
    for h in hist:
        user = None
        if h.actor_type == "user":
            try:
                user = users.get(UUID(h.actor_id))
            except ValueError:
                user = None
        entries.append(
            TimelineEntry(
                kind=h.action,
                time=h.occurred_at,
                time_basis="analyst" if h.actor_type == "user" else "processing",
                actor=user,
                actor_type=h.actor_type,
                from_status=h.from_status,
                to_status=h.to_status,
                version=h.version,
                details=h.details,
            )
        )
    for n in notes:
        entries.append(
            TimelineEntry(
                kind="note",
                time=n.created_at,
                time_basis="analyst",
                actor=users.get(n.author_id),
                actor_type="user",
                note_id=n.id,
                body=n.body,
            )
        )
    order = {"event": 0, "processing": 1, "analyst": 2}
    entries.sort(key=lambda e: (e.time, order[e.time_basis]))
    return Timeline(
        incident_id=row.id,
        entries=entries,
        truncated=len(hist) >= MAX_TIMELINE or len(notes) >= MAX_TIMELINE,
        users=sorted(users.values(), key=lambda u: (u.display_name, str(u.id))),
    )


@router.get("/{incident_id}/evidence", response_model=Evidence)
async def evidence(request: Request, principal: CurrentUser, incident_id: UUID) -> Evidence:
    """PCAP / sensor → engine record → NetworkEvent → DetectionSignal → incident."""
    try:
        async with _session(request) as session:
            row = await _visible(session, principal, incident_id)
            members = await _members(session, row.id)
            O = NetworkObservation  # noqa: E741, N806
            out: list[EvidenceSignal] = []
            run_ids: set[UUID] = set()
            sensor_ids: set[UUID] = set()
            # One UUID array keeps the bind count fixed even for many members.
            wanted = {e for sig, _ in members for e in sig.event_ids}
            by_id = (
                {
                    o.id: o
                    for o in (
                        await session.scalars(
                            select(O).where(
                                O.id == any_(literal(list(wanted), ARRAY(Uuid))),
                                *scope(principal),
                            )
                        )
                    ).all()
                }
                if wanted
                else {}
            )
            for sig, m in members:
                listed = list(sig.event_ids)
                found = sorted(
                    (by_id[e] for e in set(listed) if e in by_id),
                    key=lambda o: (o.observed_at, str(o.id)),
                )
                obs = found[:MAX_OBSERVATIONS_PER_SIGNAL]
                present = len(found)
                run_ids |= set(sig.run_ids)
                sensor_ids |= set(sig.sensor_ids)
                out.append(
                    EvidenceSignal(
                        **_member(sig, m),
                        run_ids=list(sig.run_ids),
                        sensor_ids=list(sig.sensor_ids),
                        producer=sig.producer,
                        producer_version=sig.producer_version,
                        config_version=sig.config_version,
                        observations=[
                            ObservationOut(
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
                                sensor_id=o.sensor_id,
                                log_file=o.log_file,
                                line_number=o.line_number,
                                record_sha256=o.record_sha256,
                            )
                            for o in obs
                        ],
                        observations_listed=len(listed),
                        observations_unavailable=len(listed) - present,
                    )
                )
            runs = (
                await session.scalars(
                    select(AnalysisRun)
                    .where(AnalysisRun.id.in_(list(run_ids)))
                    .order_by(AnalysisRun.started_at)
                )
            ).all()
            sensors = (
                await session.scalars(
                    select(SensorRecord)
                    .where(SensorRecord.id.in_(list(sensor_ids)))
                    .order_by(SensorRecord.name)
                )
            ).all()
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return Evidence(
        incident_id=row.id,
        chain=["pcap", "engine_record", "network_event", "detection_signal", "incident"],
        runs=[
            RunOut(
                id=r.id,
                pcap_name=r.pcap_name,
                pcap_sha256=r.pcap_sha256,
                classification=r.classification,
                origin=r.origin,
                suricata_version=r.suricata_version,
                zeek_version=r.zeek_version,
                analyzed_at=r.analyzed_at,
                persisted_at=r.persisted_at,
            )
            for r in runs
        ],
        sensors=[SensorOut(id=s.id, name=s.name, kind=s.kind) for s in sensors],
        signals=out,
    )


# --------------------------------------------------------------------------- writes


class _Mutation:
    """Locks the visible incident row, checks the version, applies a change,
    bumps the version and appends history — all in one transaction — then
    writes the audit record (also for denied and failed attempts)."""

    def __init__(
        self, request: Request, principal: Principal, incident_id: UUID, action: str
    ) -> None:
        self.request = request
        self.principal = principal
        self.incident_id = incident_id
        self.action = action
        self.audit: dict[str, Any] = {}

    async def fail(self, status: int, code: str) -> HTTPException:
        outcome = AuditOutcome.DENIED if status in {403, 404} else AuditOutcome.FAILURE
        await audit_request(
            self.request,
            f"incident.{self.action}",
            outcome,
            target_type="incident",
            target_id=str(self.incident_id),
            details=_audit_safe({"reason": code, **self.audit}),
        )
        return HTTPException(status_code=status, detail=code)

    async def locked(self, session: AsyncSession, expected: int | None) -> IncidentRecord:
        row = await session.scalar(
            select(I)
            .where(I.id == self.incident_id, *incident_scope(self.principal))
            .with_for_update()
        )
        if row is None:
            raise await self.fail(404, "not_found")
        if expected is not None and row.version != expected:
            self.audit["expected_version"] = expected
            self.audit["current_version"] = row.version
            raise await self.fail(409, "incident_conflict")
        return row

    def history(
        self,
        session: AsyncSession,
        row: IncidentRecord,
        now: datetime,
        details: dict[str, Any],
        *,
        from_status: str | None = None,
        to_status: str | None = None,
        action: str | None = None,
    ) -> None:
        session.add(
            IncidentHistory(
                incident_id=row.id,
                occurred_at=now,
                actor_type="user",
                actor_id=str(self.principal.user_id),
                action=action or self.action,
                from_status=from_status,
                to_status=to_status,
                version=row.version,
                request_id=getattr(self.request.state, "request_id", None),
                details=details,
            )
        )

    async def success(self) -> None:
        await audit_request(
            self.request,
            f"incident.{self.action}",
            AuditOutcome.SUCCESS,
            target_type="incident",
            target_id=str(self.incident_id),
            details=_audit_safe(self.audit),
        )


def _audit_safe(details: dict[str, Any]) -> dict[str, str | int | float | bool]:
    """Audit attributes are flat scalars; absent values are omitted."""
    return {k: v for k, v in details.items() if isinstance(v, str | int | float | bool)}


def _bump(row: IncidentRecord, now: datetime) -> None:
    row.version += 1
    row.updated_at = now


async def _respond(request: Request, principal: Principal, incident_id: UUID) -> IncidentDetail:
    async with _session(request) as session:
        row = await _visible(session, principal, incident_id)
        return await _detail(session, principal, row)


WRITE = [Depends(limit_body)]


@router.post("/{incident_id}/assign", response_model=IncidentDetail, dependencies=WRITE)
async def assign(
    request: Request, principal: CurrentUser, incident_id: UUID, body: AssignIn
) -> IncidentDetail:
    mut = _Mutation(request, principal, incident_id, "assign")
    now = datetime.now(UTC)
    try:
        async with _session(request) as session, session.begin():
            row = await mut.locked(session, body.expected_version)
            current = str(row.assignee_id) if row.assignee_id else None
            new = str(body.assignee_id) if body.assignee_id else None
            mut.audit.update({"from_assignee": current, "to_assignee": new})
            err = lc.check_assign(
                row.status,
                actor_is_admin=principal.is_admin,
                actor_id=str(principal.user_id),
                current=current,
                new=new,
            )
            if err:
                raise await mut.fail(403 if err == "not_assignee" else 409, err)
            if body.assignee_id is not None:
                ok = await session.scalar(
                    select(User.id).where(User.id == body.assignee_id, User.is_active.is_(True))
                )
                if ok is None:
                    raise await mut.fail(422, "assignee_invalid")
            row.assignee_id = body.assignee_id
            _bump(row, now)
            mut.history(session, row, now, {"from_assignee": current, "to_assignee": new},
                        action="assigned" if new else "unassigned")  # fmt: skip
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    await mut.success()
    return await _respond(request, principal, incident_id)


@router.post("/{incident_id}/transition", response_model=IncidentDetail, dependencies=WRITE)
async def transition(
    request: Request, principal: CurrentUser, incident_id: UUID, body: TransitionIn
) -> IncidentDetail:
    mut = _Mutation(request, principal, incident_id, "transition")
    now = datetime.now(UTC)
    try:
        async with _session(request) as session, session.begin():
            row = await mut.locked(session, body.expected_version)
            current = row.status
            mut.audit.update({"from_status": current, "to_status": body.to_status})
            err = lc.check_transition(
                current,
                body.to_status,
                is_admin=principal.is_admin,
                is_assignee=row.assignee_id == principal.user_id,
                has_disposition=row.disposition is not None,
                has_reason=body.reason is not None,
            )
            if err:
                status = {"forbidden": 403, "not_assignee": 403, "reason_required": 422}.get(
                    err, 409
                )
                raise await mut.fail(status, err)
            details: dict[str, Any] = {"reason": body.reason}
            row.status = body.to_status
            if body.to_status == "resolved":
                row.resolved_at = now
            if body.to_status == "closed":
                row.closure_reason = body.reason
                row.closed_at = now
            if lc.is_reopen(current, body.to_status):
                details["reopened"] = True
                details["previous_disposition"] = row.disposition
                row.disposition = None
                row.disposition_by = None
                row.disposition_at = None
                row.closure_reason = None
                row.resolved_at = None
                row.closed_at = None
            _bump(row, now)
            action = "reopened" if details.get("reopened") else "status_changed"
            mut.history(
                session,
                row,
                now,
                details,
                from_status=current,
                to_status=body.to_status,
                action=action,
            )
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    await mut.success()
    return await _respond(request, principal, incident_id)


@router.post("/{incident_id}/disposition", response_model=IncidentDetail, dependencies=WRITE)
async def disposition(
    request: Request, principal: CurrentUser, incident_id: UUID, body: DispositionIn
) -> IncidentDetail:
    mut = _Mutation(request, principal, incident_id, "disposition")
    now = datetime.now(UTC)
    try:
        async with _session(request) as session, session.begin():
            row = await mut.locked(session, body.expected_version)
            mut.audit.update({"from": row.disposition, "to": body.disposition})
            err = lc.can_work(
                row.status,
                is_admin=principal.is_admin,
                is_assignee=row.assignee_id == principal.user_id,
            )
            if err:
                raise await mut.fail(403 if err == "not_assignee" else 409, err)
            if row.disposition == body.disposition:
                raise await mut.fail(409, "no_changes")
            previous = row.disposition
            row.disposition = body.disposition
            row.disposition_by = principal.user_id
            row.disposition_at = now
            _bump(row, now)
            mut.history(session, row, now, {"from": previous, "to": body.disposition,
                        "reason": body.reason}, action="disposition_set")  # fmt: skip
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    await mut.success()
    return await _respond(request, principal, incident_id)


@router.post("/{incident_id}/severity", response_model=IncidentDetail, dependencies=WRITE)
async def set_severity(
    request: Request, principal: CurrentUser, incident_id: UUID, body: SeverityIn
) -> IncidentDetail:
    mut = _Mutation(request, principal, incident_id, "severity")
    now = datetime.now(UTC)
    try:
        async with _session(request) as session, session.begin():
            row = await mut.locked(session, body.expected_version)
            mut.audit.update({"from": row.severity, "override": body.severity})
            err = lc.can_work(
                row.status,
                is_admin=principal.is_admin,
                is_assignee=row.assignee_id == principal.user_id,
            )
            if err:
                raise await mut.fail(403 if err == "not_assignee" else 409, err)
            if row.severity_override == body.severity:
                raise await mut.fail(409, "no_changes")
            before = row.severity
            row.severity_override = body.severity
            row.severity = body.severity or row.computed_severity
            _bump(row, now)
            mut.history(session, row, now, {"from": before, "to": row.severity,
                        "override": body.severity, "computed": row.computed_severity,
                        "reason": body.reason}, action="severity_changed")  # fmt: skip
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    await mut.success()
    return await _respond(request, principal, incident_id)


@router.post("/{incident_id}/notes", response_model=NoteOut, status_code=201, dependencies=WRITE)
async def add_note(
    request: Request, principal: CurrentUser, incident_id: UUID, body: NoteIn, response: Response
) -> NoteOut:
    mut = _Mutation(request, principal, incident_id, "note.add")
    now = datetime.now(UTC)
    try:
        async with _session(request) as session, session.begin():
            row = await mut.locked(session, None)
            existing = await session.scalar(
                select(IncidentNote).where(
                    IncidentNote.incident_id == row.id,
                    IncidentNote.client_request_id == body.client_request_id,
                )
            )
            if existing is not None:
                if existing.body != body.body or existing.author_id != principal.user_id:
                    raise await mut.fail(409, "note_conflict")
                note, created = existing, False
            else:
                note = IncidentNote(
                    id=uuid4(),
                    incident_id=row.id,
                    author_id=principal.user_id,
                    body=body.body,
                    client_request_id=body.client_request_id,
                    created_at=now,
                )
                session.add(note)
                mut.history(session, row, now, {"note_id": str(note.id), "length": len(body.body)},
                            action="note_added")  # fmt: skip
                created = True
            mut.audit.update(
                {"note_id": str(note.id), "length": len(body.body), "created": created}
            )
            author = UserRef(
                id=principal.user_id, display_name=principal.display_name, role=principal.role
            )
            out = NoteOut(
                id=note.id,
                incident_id=row.id,
                author=author,
                body=note.body,
                created_at=note.created_at,
                created=created,
            )
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    if created:
        await mut.success()
    else:
        response.status_code = 200
    return out
