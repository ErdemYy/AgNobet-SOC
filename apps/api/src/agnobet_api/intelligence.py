"""Threat-intelligence API (Phase 3A, ADR-007).

Gates: loopback + telemetry access mode, a session (401), CSRF on POST.

* Indicators, sources and the KEV catalog come from external feeds, not from
  sensors: every authenticated user may read them. Per-indicator *match*
  counts are computed only over observations the user may see.
* Matches are telemetry-derived: admins see all; analysts only matches whose
  observation comes from an ``analyst_visible`` sensor (deny by default).
  Out-of-scope matches are invisible in lists, counts and summaries. A
  related signal id is returned only when the user may see that signal.
* Providers: status and licensing for everyone; the URL, configuration
  version, conditional-request validators and the refresh history with its
  error and rejection details are admin-only. API keys are never stored, so
  they can never be returned.
* ``POST /providers/{id}/refresh`` (admin) only **queues** a refresh; the
  intel worker (``agnobet-intel run`` / ``refresh``) performs it. The API
  process never makes outbound connections.

A match is evidence that an observed value equals a listed value — context,
never a confirmed compromise. Nothing here blocks anything.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import AfterValidator, BaseModel
from sqlalchemy import ColumnElement, Select, and_, func, literal_column, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.audit import audit_request
from agnobet_api.auth import CurrentAdmin, CurrentUser, Principal, require_user
from agnobet_api.auth_models import SensorRecord
from agnobet_api.detection_models import DetectionSignalRecord
from agnobet_api.intel_models import (
    IntelIndicator,
    IntelIndicatorSource,
    IntelMatch,
    IntelProvider,
    IntelRefresh,
    IntelVulnerability,
)
from agnobet_api.telemetry import require_local_access
from agnobet_api.telemetry_models import AnalysisRun, NetworkObservation
from agnobet_schema.common import UtcDatetime
from agnobet_schema.models import AuditOutcome

I = IntelIndicator  # noqa: E741
S = IntelIndicatorSource
M = IntelMatch
P = IntelProvider
R = IntelRefresh
MAX_PAGE = 100
MAX_OFFSET = 10_000

IndicatorType = Literal[
    "ipv4", "ipv6", "cidr", "domain", "url", "ja3", "ja4", "md5", "sha1", "sha256"
]
Field_ = Literal["src_ip", "dst_ip", "dns_query", "http_host", "http_url", "tls_sni"]
Method = Literal["exact", "subdomain", "network"]
_SAFE_Q = re.compile(r"^[A-Za-z0-9.:/_\-\[\]%?=&]{1,253}$")


def _q(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if not _SAFE_Q.fullmatch(value):
        raise ValueError("unsupported characters")
    return value.lower()


SearchParam = Annotated[str | None, AfterValidator(_q)]
ProviderParam = Annotated[str | None, Query(pattern=r"^[a-z0-9][a-z0-9-]{1,63}$")]

LIMITATIONS: dict[str, dict[str, str]] = {
    "ipv4": {
        "en": "IP addresses are shared (NAT, CDNs, cloud) and reassigned; a listed address "
        "may belong to someone else by the time traffic is observed.",
        "tr": "IP adresleri paylaşılır (NAT, CDN, bulut) ve yeniden atanır; listelenen adres "
        "trafik gözlemlendiğinde başka birine ait olabilir.",
    },
    "domain": {
        "en": "Only exact names match unless the source declares subdomain semantics. A "
        "lookup alone does not mean a connection was made or content was received.",
        "tr": "Kaynak alt alan anlamı tanımlamadıkça yalnızca birebir adlar eşleşir. Yalnızca "
        "sorgu, bağlantı kurulduğu veya içerik alındığı anlamına gelmez.",
    },
    "url": {
        "en": "URLs are only visible for plaintext HTTP; HTTPS paths are encrypted and never "
        "matched.",
        "tr": "URL'ler yalnızca düz HTTP'de görünür; HTTPS yolları şifrelidir ve asla "
        "eşleştirilmez.",
    },
    "cidr": {
        "en": "Range indicators match every address inside the range (method 'network'); "
        "ranges broader than /16 are refused at ingestion.",
        "tr": "Aralık göstergeleri aralıktaki her adresle eşleşir ('network' yöntemi); /16'dan "
        "geniş aralıklar alımda reddedilir.",
    },
    "unobservable": {
        "en": "No sensor field carries this type today (JA3/JA4 and file hashes are not in "
        "the normalized telemetry), so it is stored but never matched.",
        "tr": "Bugün hiçbir sensör alanı bu türü taşımıyor (JA3/JA4 ve dosya özetleri "
        "normalize telemetride yok); saklanır ama asla eşleştirilmez.",
    },
}
LIMITATIONS["ipv6"] = LIMITATIONS["ipv4"]


router = APIRouter(
    prefix="/api/v1/intelligence",
    tags=["intelligence"],
    dependencies=[Depends(require_local_access), Depends(require_user)],
)


# --------------------------------------------------------------------------- models


class ProviderItem(BaseModel):
    id: str
    kind: str
    name: str
    enabled: bool
    configured: bool
    requires_key: bool
    status: str
    status_detail: str | None
    stale: bool
    is_synthetic: bool
    license: str
    terms_url: str
    redistribution: str
    refresh_interval_seconds: int
    stale_after_seconds: int
    last_attempt_at: datetime | None
    last_success_at: datetime | None
    indicator_count: int
    url: str | None
    """Admin only."""
    config_version: str | None
    """Admin only."""


class RefreshItem(BaseModel):
    id: UUID
    trigger: str
    status: str
    requested_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    http_status: int | None
    response_bytes: int | None
    records_seen: int
    accepted: int
    rejected: int
    created: int
    updated: int
    expired: int
    revoked: int
    encoding_repairs: int
    rejections: dict[str, int]
    error_code: str | None


class ProviderDetail(ProviderItem):
    refreshes: list[RefreshItem]
    """Admin only (empty for analysts)."""


class ProviderList(BaseModel):
    items: list[ProviderItem]


class IndicatorItem(BaseModel):
    id: UUID
    type: str
    value: str
    matchable: bool
    status: Literal["active", "inactive"]
    active_sources: int
    sources: int
    providers: list[str]
    classifications: list[str]
    max_provider_confidence: float | None
    first_seen: datetime | None
    last_seen: datetime | None
    expires_at: datetime | None
    """Earliest expiry among active sources (``None`` = provider-defined snapshot)."""
    updated_at: datetime


class IndicatorPage(BaseModel):
    items: list[IndicatorItem]
    total: int
    limit: int
    offset: int


class SourceOut(BaseModel):
    provider_id: str
    provider_name: str
    is_synthetic: bool
    source_record_id: str
    source_reference: str | None
    status: str
    first_seen: datetime | None
    last_seen: datetime | None
    last_fetched_at: datetime
    expires_at: datetime | None
    revoked_at: datetime | None
    revocation_reason: str | None
    provider_confidence: float | None
    confidence_scale: str | None
    classification: str | None
    tags: list[str]
    match_subdomains: bool
    attributes: dict[str, Any]
    raw_sha256: str
    license: str


class TimelineEntry(BaseModel):
    time: datetime
    kind: str
    provider_id: str | None


class MatchItem(BaseModel):
    id: UUID
    indicator_id: UUID
    indicator_type: str
    indicator_value: str
    field: str
    method: str
    status: str
    observed_value: str
    observed_at: datetime
    matched_at: datetime
    withdrawn_at: datetime | None
    providers: list[str]
    active_sources: int
    origin: str
    is_synthetic: bool
    sensor_id: UUID
    sensor_name: str | None
    run_id: UUID
    pcap_name: str | None
    observation_id: UUID
    engine: str
    engine_event_type: str
    log_file: str
    line_number: int
    record_sha256: str
    src_ip: str
    dst_ip: str
    dst_port: int | None
    signal_id: UUID | None


class MatchPage(BaseModel):
    items: list[MatchItem]
    total: int
    limit: int
    offset: int


class IndicatorDetail(IndicatorItem):
    sources_detail: list[SourceOut]
    timeline: list[TimelineEntry]
    matches_visible: int
    recent_matches: list[MatchItem]
    limitations: dict[str, str]


class StaleProvider(BaseModel):
    id: str
    name: str
    last_success_at: datetime | None


class Summary(BaseModel):
    indicators_total: int
    indicators_active: int
    active_by_type: dict[str, int]
    providers_by_status: dict[str, int]
    providers_enabled: int
    stale_providers: list[StaleProvider]
    last_update_at: datetime | None
    matches_total: int
    matches_active: int
    intel_signals: int
    recent_matches: list[MatchItem]
    vulnerabilities: int
    kev_catalog_version: str | None


class VulnItem(BaseModel):
    cve_id: str
    vendor: str
    product: str
    name: str
    date_added: date
    due_date: date | None
    short_description: str
    required_action: str
    known_ransomware_use: str | None
    cwes: list[str]
    catalog_version: str
    withdrawn: bool


class VulnPage(BaseModel):
    items: list[VulnItem]
    total: int
    limit: int
    offset: int


class Queued(BaseModel):
    refresh_id: UUID
    provider_id: str
    status: Literal["queued"]


# --------------------------------------------------------------------------- helpers


def _session(request: Request) -> AsyncSession:
    return AsyncSession(request.app.state.engine)


def _unavailable(exc: SQLAlchemyError) -> HTTPException:
    return HTTPException(status_code=503, detail="intelligence_unavailable")


def match_scope(principal: Principal) -> list[ColumnElement[bool]]:
    if principal.is_admin:
        return []
    visible = select(SensorRecord.id).where(SensorRecord.analyst_visible.is_(True))
    return [M.sensor_id.in_(visible)]


def _signal_visible(principal: Principal) -> list[ColumnElement[bool]]:
    if principal.is_admin:
        return []
    visible = (
        select(func.coalesce(func.array_agg(SensorRecord.id), literal_column("'{}'::uuid[]")))
        .where(SensorRecord.analyst_visible.is_(True))
        .scalar_subquery()
    )
    S2 = DetectionSignalRecord  # noqa: N806
    return [func.cardinality(S2.sensor_ids) > 0, S2.sensor_ids.contained_by(visible)]


def _active_source(now: datetime) -> ColumnElement[bool]:
    return and_(S.status == "active", or_(S.expires_at.is_(None), S.expires_at > now))


def _stale(p: Any, now: datetime) -> bool:
    if not p.enabled or not p.configured:
        return False
    return p.last_success_at is None or now - p.last_success_at > timedelta(
        seconds=p.stale_after_seconds
    )


def _provider(p: Any, admin: bool, now: datetime) -> dict[str, Any]:
    return {
        "id": p.id,
        "kind": p.kind,
        "name": p.name,
        "enabled": p.enabled,
        "configured": p.configured,
        "requires_key": p.requires_key,
        "status": p.status,
        "status_detail": p.status_detail,
        "stale": _stale(p, now),
        "is_synthetic": p.is_synthetic,
        "license": p.license,
        "terms_url": p.terms_url,
        "redistribution": p.redistribution,
        "refresh_interval_seconds": p.refresh_interval_seconds,
        "stale_after_seconds": p.stale_after_seconds,
        "last_attempt_at": p.last_attempt_at,
        "last_success_at": p.last_success_at,
        "indicator_count": p.indicator_count,
        "url": p.url if admin else None,
        "config_version": p.config_version if admin else None,
    }


def _indicator_stats(now: datetime) -> Select[Any]:
    act = _active_source(now)
    return (
        select(
            I,
            func.count(S.id).filter(act).label("active_sources"),
            func.count(S.id).label("sources"),
            func.array_agg(func.distinct(S.provider_id)).label("providers"),
            func.array_remove(func.array_agg(func.distinct(S.classification)), None).label(
                "classes"
            ),
            func.max(S.provider_confidence).filter(act).label("max_conf"),
            func.min(S.expires_at).filter(act).label("expires"),
        )
        .join(S, S.indicator_id == I.id)
        .group_by(I.id)
    )


def _indicator_item(row: Any) -> dict[str, Any]:
    ind: IntelIndicator = row[0]
    return {
        "id": ind.id,
        "type": ind.type,
        "value": ind.value,
        "matchable": ind.matchable,
        "status": "active" if row.active_sources else "inactive",
        "active_sources": int(row.active_sources),
        "sources": int(row.sources),
        "providers": sorted(p for p in row.providers if p),
        "classifications": sorted(row.classes or []),
        "max_provider_confidence": row.max_conf,
        "first_seen": ind.first_seen,
        "last_seen": ind.last_seen,
        "expires_at": row.expires,
        "updated_at": ind.updated_at,
    }


def _match_query(principal: Principal) -> Select[Any]:
    O = NetworkObservation  # noqa: E741, N806
    return (
        select(M, I.type, I.value, O, SensorRecord.name, AnalysisRun.pcap_name)
        .join(I, I.id == M.indicator_id)
        .join(O, O.id == M.observation_id)
        .outerjoin(SensorRecord, SensorRecord.id == M.sensor_id)
        .outerjoin(AnalysisRun, AnalysisRun.id == M.run_id)
        .where(*match_scope(principal))
    )


async def _match_items(
    session: AsyncSession, principal: Principal, rows: list[Any]
) -> list[MatchItem]:
    sig_ids = {r[0].signal_id for r in rows if r[0].signal_id}
    visible: set[UUID] = set()
    if sig_ids:
        S2 = DetectionSignalRecord  # noqa: N806
        visible = set(
            (
                await session.scalars(
                    select(S2.id).where(S2.id.in_(list(sig_ids)), *_signal_visible(principal))
                )
            ).all()
        )
    out = []
    for m, itype, ivalue, o, sensor_name, pcap in rows:
        out.append(
            MatchItem(
                id=m.id,
                indicator_id=m.indicator_id,
                indicator_type=itype,
                indicator_value=ivalue,
                field=m.field,
                method=m.method,
                status=m.status,
                observed_value=m.observed_value,
                observed_at=m.observed_at,
                matched_at=m.matched_at,
                withdrawn_at=m.withdrawn_at,
                providers=list(m.providers),
                active_sources=m.active_sources,
                origin=m.origin,
                is_synthetic=m.is_synthetic,
                sensor_id=m.sensor_id,
                sensor_name=sensor_name,
                run_id=m.run_id,
                pcap_name=pcap,
                observation_id=o.id,
                engine=o.engine,
                engine_event_type=o.engine_event_type,
                log_file=o.log_file,
                line_number=o.line_number,
                record_sha256=o.record_sha256,
                src_ip=str(o.src_ip),
                dst_ip=str(o.dst_ip),
                dst_port=o.dst_port,
                signal_id=m.signal_id if m.signal_id in visible else None,
            )
        )
    return out


# --------------------------------------------------------------------------- routes


@router.get("/summary", response_model=Summary)
async def summary(request: Request, principal: CurrentUser) -> Summary:
    now = datetime.now(UTC)
    act = _active_source(now)
    try:
        async with _session(request) as session:
            total = int(await session.scalar(select(func.count()).select_from(I)) or 0)
            by_type = {
                str(t): int(n)
                for t, n in (
                    await session.execute(
                        select(I.type, func.count(func.distinct(I.id)))
                        .join(S, S.indicator_id == I.id)
                        .where(act)
                        .group_by(I.type)
                    )
                ).all()
            }
            providers = (await session.execute(select(P.__table__).order_by(P.id))).all()
            mscope = match_scope(principal)
            m_total = int(
                await session.scalar(select(func.count()).select_from(M).where(*mscope)) or 0
            )
            m_active = int(
                await session.scalar(
                    select(func.count()).select_from(M).where(*mscope, M.status == "active")
                )
                or 0
            )
            S2 = DetectionSignalRecord  # noqa: N806
            intel_signals = int(
                await session.scalar(
                    select(func.count())
                    .select_from(S2)
                    .where(S2.detector_id == "threat_intel", *_signal_visible(principal))
                )
                or 0
            )
            recent_rows = (
                await session.execute(
                    _match_query(principal).order_by(M.matched_at.desc(), M.id.desc()).limit(10)
                )
            ).all()
            recent = await _match_items(session, principal, list(recent_rows))
            vulns = int(
                await session.scalar(
                    select(func.count())
                    .select_from(IntelVulnerability)
                    .where(IntelVulnerability.withdrawn_at.is_(None))
                )
                or 0
            )
            catalog = await session.scalar(
                select(IntelVulnerability.catalog_version)
                .order_by(IntelVulnerability.last_fetched_at.desc())
                .limit(1)
            )
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    statuses: dict[str, int] = {}
    for p in providers:
        statuses[p.status] = statuses.get(p.status, 0) + 1
    successes = [p.last_success_at for p in providers if p.last_success_at]
    return Summary(
        indicators_total=total,
        indicators_active=sum(by_type.values()),
        active_by_type=by_type,
        providers_by_status=statuses,
        providers_enabled=sum(1 for p in providers if p.enabled),
        stale_providers=[
            StaleProvider(id=p.id, name=p.name, last_success_at=p.last_success_at)
            for p in providers
            if _stale(p, now)
        ],
        last_update_at=max(successes) if successes else None,
        matches_total=m_total,
        matches_active=m_active,
        intel_signals=intel_signals,
        recent_matches=recent,
        vulnerabilities=vulns,
        kev_catalog_version=catalog,
    )


@router.get("/providers", response_model=ProviderList)
async def providers(request: Request, principal: CurrentUser) -> ProviderList:
    now = datetime.now(UTC)
    try:
        async with _session(request) as session:
            rows = (await session.execute(select(P.__table__).order_by(P.id))).all()
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return ProviderList(items=[ProviderItem(**_provider(p, principal.is_admin, now)) for p in rows])


@router.get("/providers/{provider_id}", response_model=ProviderDetail)
async def provider(
    request: Request,
    principal: CurrentUser,
    provider_id: str,
) -> ProviderDetail:
    now = datetime.now(UTC)
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,63}", provider_id):
        raise HTTPException(status_code=404, detail="not_found")
    try:
        async with _session(request) as session:
            p = (await session.execute(select(P.__table__).where(P.id == provider_id))).first()
            if p is None:
                raise HTTPException(status_code=404, detail="not_found")
            refreshes: list[Any] = []
            if principal.is_admin:
                refreshes = list(
                    (
                        await session.scalars(
                            select(R)
                            .where(R.provider_id == provider_id)
                            .order_by(R.requested_at.desc())
                            .limit(50)
                        )
                    ).all()
                )
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return ProviderDetail(
        **_provider(p, principal.is_admin, now),
        refreshes=[
            RefreshItem(
                id=r.id,
                trigger=r.trigger,
                status=r.status,
                requested_at=r.requested_at,
                started_at=r.started_at,
                finished_at=r.finished_at,
                http_status=r.http_status,
                response_bytes=r.response_bytes,
                records_seen=r.records_seen,
                accepted=r.accepted,
                rejected=r.rejected,
                created=r.created,
                updated=r.updated,
                expired=r.expired,
                revoked=r.revoked,
                encoding_repairs=r.encoding_repairs,
                rejections={str(k): int(v) for k, v in (r.rejections or {}).items()},
                error_code=r.error_code,
            )
            for r in refreshes
        ],
    )


@router.post("/providers/{provider_id}/refresh", response_model=Queued, status_code=202)
async def queue_refresh(request: Request, admin: CurrentAdmin, provider_id: str) -> Queued:
    """Queue a refresh for the intel worker (no outbound request from the API)."""
    details: dict[str, str | int | float | bool] = {"provider": provider_id[:64]}

    async def deny(status: int, code: str) -> HTTPException:
        await audit_request(
            request,
            "intel.provider.refresh",
            AuditOutcome.FAILURE,
            target_type="intel_provider",
            target_id=provider_id[:64],
            details={**details, "reason": code},
        )
        return HTTPException(status_code=status, detail=code)

    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,63}", provider_id):
        raise await deny(404, "not_found")
    try:
        async with _session(request) as session, session.begin():
            p = (
                await session.execute(
                    select(P.enabled, P.configured).where(P.id == provider_id).with_for_update()
                )
            ).first()
            if p is None:
                raise await deny(404, "not_found")
            if not p.enabled:
                raise await deny(409, "provider_disabled")
            if not p.configured:
                raise await deny(409, "provider_unconfigured")
            busy = await session.scalar(
                select(func.count())
                .select_from(R)
                .where(R.provider_id == provider_id, R.status.in_(["queued", "running"]))
            )
            if busy:
                raise await deny(409, "refresh_in_progress")
            rid = uuid4()
            session.add(
                IntelRefresh(
                    id=rid,
                    provider_id=provider_id,
                    trigger="api",
                    requested_by=admin.user_id,
                    requested_at=datetime.now(UTC),
                    status="queued",
                    rejections={},
                )
            )
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    await audit_request(
        request,
        "intel.provider.refresh",
        AuditOutcome.SUCCESS,
        target_type="intel_provider",
        target_id=provider_id,
        details={**details, "refresh_id": str(rid)},
    )
    return Queued(refresh_id=rid, provider_id=provider_id, status="queued")


@router.get("/indicators", response_model=IndicatorPage)
async def indicators(
    request: Request,
    principal: CurrentUser,
    type: IndicatorType | None = None,
    provider: ProviderParam = None,
    status: Literal["active", "inactive", "any"] = "active",
    q: SearchParam = None,
    sort: Literal["updated_at", "value", "last_seen"] = "updated_at",
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 25,
    offset: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
) -> IndicatorPage:
    now = datetime.now(UTC)
    stmt = _indicator_stats(now)
    if type:
        stmt = stmt.where(I.type == type)
    if provider:
        stmt = stmt.where(I.id.in_(select(S.indicator_id).where(S.provider_id == provider)))
    if q:
        stmt = stmt.where(or_(I.value == q, I.value.startswith(q, autoescape=True)))
    active_count = func.count(S.id).filter(_active_source(now))
    if status == "active":
        stmt = stmt.having(active_count > 0)
    elif status == "inactive":
        stmt = stmt.having(active_count == 0)
    key = {"updated_at": I.updated_at, "value": I.value, "last_seen": I.last_seen}[sort]
    order: list[Any] = (
        [key.asc(), I.id.asc()] if sort == "value" else [key.desc().nulls_last(), I.id.desc()]
    )
    try:
        async with _session(request) as session:
            total = int(
                await session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
            )
            rows = (await session.execute(stmt.order_by(*order).limit(limit).offset(offset))).all()
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return IndicatorPage(
        items=[IndicatorItem(**_indicator_item(r)) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/indicators/{indicator_id}", response_model=IndicatorDetail)
async def indicator(
    request: Request, principal: CurrentUser, indicator_id: UUID
) -> IndicatorDetail:
    now = datetime.now(UTC)
    try:
        async with _session(request) as session:
            row = (await session.execute(_indicator_stats(now).where(I.id == indicator_id))).first()
            if row is None:
                raise HTTPException(status_code=404, detail="not_found")
            sources = (
                await session.execute(
                    select(S, P.name, P.is_synthetic, P.license)
                    .join(P, P.id == S.provider_id)
                    .where(S.indicator_id == indicator_id)
                    .order_by(S.provider_id, S.source_record_id)
                )
            ).all()
            scope = match_scope(principal)
            visible = int(
                await session.scalar(
                    select(func.count())
                    .select_from(M)
                    .where(M.indicator_id == indicator_id, *scope)
                )
                or 0
            )
            mrows = (
                await session.execute(
                    _match_query(principal)
                    .where(M.indicator_id == indicator_id)
                    .order_by(M.observed_at.desc(), M.id.desc())
                    .limit(50)
                )
            ).all()
            recent = await _match_items(session, principal, list(mrows))
            span = (
                await session.execute(
                    select(
                        func.min(M.observed_at), func.max(M.observed_at), func.min(M.matched_at)
                    ).where(M.indicator_id == indicator_id, *scope)
                )
            ).one()
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    timeline: list[TimelineEntry] = []
    for s, *_ in sources:
        for t, kind in (
            (s.first_seen, "provider_first_seen"),
            (s.last_seen, "provider_last_seen"),
            (s.last_fetched_at, "last_fetched"),
            (s.expires_at, "expires" if s.status != "expired" else "expired"),
            (s.revoked_at, "revoked"),
        ):
            if t is not None:
                timeline.append(TimelineEntry(time=t, kind=kind, provider_id=s.provider_id))
    for t, kind in (
        (span[0], "first_matched_observation"),
        (span[1], "last_matched_observation"),
        (span[2], "first_match_recorded"),
    ):
        if t is not None:
            timeline.append(TimelineEntry(time=t, kind=kind, provider_id=None))
    timeline.sort(key=lambda e: e.time)
    item = _indicator_item(row)
    lim_key = item["type"] if item["matchable"] else "unobservable"
    return IndicatorDetail(
        **item,
        sources_detail=[
            SourceOut(
                provider_id=s.provider_id,
                provider_name=name,
                is_synthetic=synth,
                source_record_id=s.source_record_id,
                source_reference=s.source_reference,
                status=s.status,
                first_seen=s.first_seen,
                last_seen=s.last_seen,
                last_fetched_at=s.last_fetched_at,
                expires_at=s.expires_at,
                revoked_at=s.revoked_at,
                revocation_reason=s.revocation_reason,
                provider_confidence=s.provider_confidence,
                confidence_scale=s.confidence_scale,
                classification=s.classification,
                tags=list(s.tags),
                match_subdomains=s.match_subdomains,
                attributes=dict(s.attributes or {}),
                raw_sha256=s.raw_sha256,
                license=lic,
            )
            for s, name, synth, lic in sources
        ],
        timeline=timeline,
        matches_visible=visible,
        recent_matches=recent,
        limitations={
            **LIMITATIONS.get(lim_key, LIMITATIONS["unobservable"]),
            "confidence_en": "Provider confidence is the provider's own 0-100 value, not a "
            "calibrated probability; many feeds publish none.",
            "confidence_tr": "Sağlayıcı güveni sağlayıcının kendi 0-100 değeridir, kalibre edilmiş "
            "bir olasılık değildir; birçok kaynak hiç yayımlamaz.",
        },
    )


@router.get("/matches", response_model=MatchPage)
async def matches(
    request: Request,
    principal: CurrentUser,
    field: Field_ | None = None,
    method: Method | None = None,
    status: Literal["active", "withdrawn", "any"] = "active",
    provider: ProviderParam = None,
    indicator_type: IndicatorType | None = None,
    indicator_id: UUID | None = None,
    origin: Literal["derived", "lab_simulation"] | None = None,
    since: UtcDatetime | None = None,
    until: UtcDatetime | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 25,
    offset: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
) -> MatchPage:
    if since and until and since > until:
        raise HTTPException(status_code=422, detail="invalid_time_range")
    conds: list[ColumnElement[bool]] = []
    if field:
        conds.append(M.field == field)
    if method:
        conds.append(M.method == method)
    if status != "any":
        conds.append(M.status == status)
    if provider:
        conds.append(M.providers.contains([provider]))
    if indicator_type:
        conds.append(I.type == indicator_type)
    if indicator_id:
        conds.append(M.indicator_id == indicator_id)
    if origin:
        conds.append(M.origin == origin)
    if since:
        conds.append(M.observed_at >= since)
    if until:
        conds.append(M.observed_at <= until)
    base = _match_query(principal).where(*conds)
    try:
        async with _session(request) as session:
            total = int(
                await session.scalar(
                    select(func.count())
                    .select_from(M)
                    .join(I, I.id == M.indicator_id)
                    .where(*match_scope(principal), *conds)
                )
                or 0
            )
            rows = (
                await session.execute(
                    base.order_by(M.observed_at.desc(), M.id.desc()).limit(limit).offset(offset)
                )
            ).all()
            items = await _match_items(session, principal, list(rows))
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return MatchPage(items=items, total=total, limit=limit, offset=offset)


@router.get("/vulnerabilities", response_model=VulnPage)
async def vulnerabilities(
    request: Request,
    principal: CurrentUser,
    q: SearchParam = None,
    ransomware: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 25,
    offset: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
) -> VulnPage:
    V = IntelVulnerability  # noqa: N806
    conds: list[ColumnElement[bool]] = [V.withdrawn_at.is_(None)]
    if q:
        conds.append(
            or_(
                func.lower(V.cve_id) == q,
                func.lower(V.vendor).startswith(q, autoescape=True),
                func.lower(V.product).startswith(q, autoescape=True),
            )
        )
    if ransomware is not None:
        conds.append(
            (V.known_ransomware_use == "Known")
            if ransomware
            else (or_(V.known_ransomware_use.is_(None), V.known_ransomware_use != "Known"))
        )
    try:
        async with _session(request) as session:
            total = int(
                await session.scalar(select(func.count()).select_from(V).where(*conds)) or 0
            )
            rows = (
                await session.scalars(
                    select(V)
                    .where(*conds)
                    .order_by(V.date_added.desc(), V.cve_id.desc())
                    .limit(limit)
                    .offset(offset)
                )
            ).all()
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return VulnPage(
        items=[
            VulnItem(
                cve_id=v.cve_id,
                vendor=v.vendor,
                product=v.product,
                name=v.name,
                date_added=v.date_added,
                due_date=v.due_date,
                short_description=v.short_description,
                required_action=v.required_action,
                known_ransomware_use=v.known_ransomware_use,
                cwes=list(v.cwes),
                catalog_version=v.catalog_version,
                withdrawn=v.withdrawn_at is not None,
            )
            for v in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )
