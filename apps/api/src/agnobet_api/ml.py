"""Machine-learning API (Phase 3B, ADR-008).

Gates: loopback + telemetry access mode, a session (401), CSRF on POST.

* **Models, evaluations, drift** are statements about a model and aggregate
  statistics; every authenticated user may read them. No artifact bytes or
  file paths are ever returned, and there is **no upload endpoint**: models
  are produced only by ``agnobet-ml train`` on this host.
* **Inferences and host anomalies** are telemetry-derived: admins see all;
  analysts only rows from ``analyst_visible`` sensors (deny by default). An
  out-of-scope row is a 404, never a 403.
* ``POST /models/{id}/activate`` (admin): refused unless the model is
  ``validated``, its feature parity is verified, a runtime evaluation on
  in-domain labelled traffic passed, and every artifact file still matches
  the registered SHA-256. ``POST /models/{id}/retire`` (admin). Both are
  audited and optimistic-locked (``expected_version``).

A score is a probability estimate from a model trained on a 2015 research
dataset, not a verdict. Nothing here creates a signal or an incident, and
nothing blocks anything.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import UTC, datetime
from ipaddress import IPv4Address, IPv6Address
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import ColumnElement, func, literal_column, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.audit import audit_request
from agnobet_api.auth import CurrentAdmin, CurrentUser, Principal, require_user
from agnobet_api.auth_models import SensorRecord
from agnobet_api.ml_models import (
    MLDrift,
    MLEvaluation,
    MLHostAnomaly,
    MLInference,
    MLModel,
    MLModelEvent,
)
from agnobet_api.telemetry import require_local_access
from agnobet_api.telemetry import scope as observation_scope
from agnobet_api.telemetry_models import NetworkObservation
from agnobet_schema.common import UtcDatetime
from agnobet_schema.models import AuditOutcome

MAX_PAGE = 100
MAX_OFFSET = 10_000
ModelIdQ = Annotated[str | None, Query(pattern=r"^[a-z0-9][a-z0-9.\-]{1,63}$")]
Origin = Literal["live_capture", "pcap_replay", "lab_simulation"]

LIMITATIONS = {
    "en": [
        "Trained on UNSW-NB15 (2015 testbed traffic); scores on other networks are not "
        "validated and drift is expected.",
        "Only Zeek conn counters are used: no payload, no TLS fingerprints, no per-packet "
        "timing. Low-and-slow or content-only attacks are invisible to it.",
        "A score is a calibrated probability on the research test split, not a verdict.",
        "Inference is research/shadow only: it never creates signals, incidents or blocks.",
    ],
    "tr": [
        "UNSW-NB15 (2015 test ağı trafiği) üzerinde eğitildi; başka ağlardaki skorlar "
        "doğrulanmadı ve kayma beklenir.",
        "Yalnızca Zeek conn sayaçları kullanılır: içerik, TLS parmak izi veya paket bazlı "
        "zamanlama yok. Yavaş veya yalnızca içerikle yapılan saldırıları göremez.",
        "Skor, araştırma test bölümünde kalibre edilmiş bir olasılıktır; hüküm değildir.",
        "Çıkarım yalnızca araştırma/gölge modundadır: asla sinyal, olay veya engelleme oluşturmaz.",
    ],
}

router = APIRouter(
    prefix="/api/v1/ml",
    tags=["machine-learning"],
    dependencies=[Depends(require_local_access), Depends(require_user)],
)


# --------------------------------------------------------------------------- schemas


class ModelItem(BaseModel):
    id: str
    kind: str
    name: str
    version: str
    status: str
    status_reason: str | None
    research_only: bool
    feature_schema: str
    dataset_source: str | None
    trained_at: datetime
    registered_at: datetime
    activated_at: datetime | None
    artifact_sha256: str
    summary: dict[str, Any]
    parity_status: str | None
    dataset_gates_passed: bool
    version_lock: int


class ModelList(BaseModel):
    items: list[ModelItem]


class ModelEventItem(BaseModel):
    occurred_at: datetime
    actor_type: str
    action: str
    from_status: str | None
    to_status: str | None
    details: dict[str, Any]


class ModelDetail(ModelItem):
    dataset: dict[str, Any]
    dataset_sha256: str
    config_version: str
    config_sha256: str
    artifact_files: dict[str, str]
    calibration: dict[str, Any]
    thresholds: dict[str, Any]
    parity: dict[str, Any]
    gates: dict[str, Any]
    explanations: dict[str, Any]
    runtime_evaluation: dict[str, Any] | None
    activation_blockers: list[str]
    artifact_verified: bool
    has_visible_inferences: bool
    events: list[ModelEventItem]
    limitations: dict[str, list[str]]


class EvaluationItem(BaseModel):
    model_id: str
    split: str
    rows: int
    metrics: dict[str, Any]
    created_at: datetime


class EvaluationList(BaseModel):
    items: list[EvaluationItem]


class InferenceItem(BaseModel):
    id: UUID
    model_id: str
    observation_id: UUID
    run_id: UUID
    sensor_id: UUID
    origin: str
    is_synthetic: bool
    src_ip: IPv4Address | IPv6Address
    dst_ip: IPv4Address | IPv6Address
    dst_port: int | None
    observed_at: datetime
    inferred_at: datetime
    outcome: str
    reason: str | None
    probability: float | None
    above_threshold: bool | None
    research_only: bool


class InferenceDetail(InferenceItem):
    raw_score: float | None
    calibrated: bool
    missing_features: list[str]
    ood_features: list[str]
    features: dict[str, Any]
    explanation: dict[str, Any] | None
    explanation_status: str
    feature_schema: str
    model_artifact_sha256: str
    model_version: str | None
    observation_linked: bool


class InferencePage(BaseModel):
    items: list[InferenceItem]
    total: int
    limit: int
    offset: int


class DriftItem(BaseModel):
    model_id: str
    origin: str
    computed_at: datetime
    window_start: datetime
    window_end: datetime
    rows: int
    metric: str
    feature: str | None
    value: float | None
    warn: float | None
    alert: float | None
    status: str


class DriftReport(BaseModel):
    items: list[DriftItem]
    overall: str


class AnomalyItem(BaseModel):
    id: UUID
    scope: str
    host: IPv4Address | IPv6Address
    window_start: datetime
    window_end: datetime
    method: str
    config_version: str
    status: str
    score: float | None
    anomalous: bool
    history_windows: int
    deviations: dict[str, Any]
    origin: str
    is_synthetic: bool


class AnomalyPage(BaseModel):
    items: list[AnomalyItem]
    total: int
    limit: int
    offset: int


class Health(BaseModel):
    models: dict[str, int]
    active_model: str | None
    operational_inference: Literal["enabled", "disabled"]
    operational_detail: str | None
    research_inference_rows: int
    abstained_rows: int
    last_inference_at: datetime | None
    explained_rows: int
    last_anomaly_at: datetime | None
    drift: dict[str, str]
    host_windows: dict[str, int]
    signals_from_ml: Literal["not_implemented"]
    limitations: dict[str, list[str]]


class StatusChange(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
    expected_version: int = Field(ge=1)


class StatusResult(BaseModel):
    model_id: str
    status: str
    version_lock: int


# --------------------------------------------------------------------------- helpers


def _session(request: Request) -> AsyncSession:
    return AsyncSession(request.app.state.engine)


def _unavailable(_: SQLAlchemyError) -> HTTPException:
    return HTTPException(status_code=503, detail="ml_unavailable")


def _visible_sensors() -> Any:
    return select(SensorRecord.id).where(SensorRecord.analyst_visible.is_(True))


def inference_scope(principal: Principal) -> list[ColumnElement[bool]]:
    return [] if principal.is_admin else [MLInference.sensor_id.in_(_visible_sensors())]


def anomaly_scope(principal: Principal) -> list[ColumnElement[bool]]:
    if principal.is_admin:
        return []
    visible = (
        select(func.coalesce(func.array_agg(SensorRecord.id), literal_column("'{}'::uuid[]")))
        .where(SensorRecord.analyst_visible.is_(True))
        .scalar_subquery()
    )
    A = MLHostAnomaly  # noqa: N806
    return [func.cardinality(A.sensor_ids) > 0, A.sensor_ids.contained_by(visible)]


def _item(m: MLModel) -> dict[str, Any]:
    return {
        "id": m.id,
        "kind": m.kind,
        "name": m.name,
        "version": m.version,
        "status": m.status,
        "status_reason": m.status_reason,
        "research_only": m.research_only,
        "feature_schema": m.feature_schema,
        "dataset_source": (m.dataset or {}).get("source"),
        "trained_at": m.trained_at,
        "registered_at": m.registered_at,
        "activated_at": m.activated_at,
        "artifact_sha256": m.artifact_sha256,
        "summary": m.summary,
        "parity_status": (m.parity or {}).get("status"),
        "dataset_gates_passed": bool((m.gates or {}).get("dataset_gates_passed")),
        "version_lock": m.version_lock,
    }


def verify_artifact(root: Path, m: MLModel) -> bool:
    try:
        return _verify_artifact(root, m)
    except OSError:
        return False


def _verify_artifact(root: Path, m: MLModel) -> bool:
    """SHA-256 of every registered file (hashlib only; the API never parses models)."""
    d = (root / m.id).resolve()
    if d.parent != root.resolve() or not d.is_dir():
        return False
    files: dict[str, str] = m.artifact_files or {}
    if not files:
        return False
    for name, sha in files.items():
        p = (d / name).resolve()
        if p.parent != d or not p.is_file():
            return False
        h = hashlib.sha256()
        with p.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        if h.hexdigest() != sha:
            return False
    combined = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    return combined == m.artifact_sha256


def activation_blockers(m: MLModel, root: Path | None) -> list[str]:
    out: list[str] = []
    if m.status != "validated":
        out.append("model_not_validated")
    if not (m.gates or {}).get("dataset_gates_passed"):
        out.append("dataset_gates_failed")
    if (m.parity or {}).get("status") not in ("verified", "by_construction"):
        out.append("parity_not_verified")
    rt = m.runtime_evaluation
    if not rt:
        out.append("runtime_evaluation_missing")
    elif not rt.get("passed"):
        out.append("runtime_evaluation_failed")
    if root is not None and not verify_artifact(root, m):
        out.append("artifact_integrity_failed")
    return out


# --------------------------------------------------------------------------- reads


@router.get("/health", response_model=Health)
async def health(request: Request, principal: CurrentUser) -> Health:
    try:
        async with _session(request) as session:
            counts: dict[str, int] = {
                status: int(n)
                for status, n in (
                    await session.execute(
                        select(MLModel.status, func.count()).group_by(MLModel.status)
                    )
                ).all()
            }
            active = await session.scalar(select(MLModel.id).where(MLModel.status == "active"))
            scope = inference_scope(principal)
            agg = (
                await session.execute(
                    select(
                        func.count(),
                        func.count().filter(MLInference.outcome == "abstained"),
                        func.max(MLInference.inferred_at),
                        func.count().filter(
                            MLInference.explanation_status == "computed",
                            MLInference.explanation.is_not(None),
                        ),
                    ).where(*scope)
                )
            ).one()
            latest = (
                select(MLDrift.model_id, MLDrift.origin, func.max(MLDrift.computed_at).label("t"))
                .group_by(MLDrift.model_id, MLDrift.origin)
                .subquery()
            )
            drift_rows = (
                await session.execute(
                    select(MLDrift.model_id, MLDrift.origin, MLDrift.status)
                    .join(
                        latest,
                        (latest.c.model_id == MLDrift.model_id)
                        & (latest.c.origin == MLDrift.origin)
                        & (latest.c.t == MLDrift.computed_at),
                    )
                    .where(MLDrift.metric.in_(["psi", "psi_score"]))
                )
            ).all()
            hw: dict[str, int] = {
                status: int(n)
                for status, n in (
                    await session.execute(
                        select(MLHostAnomaly.status, func.count())
                        .where(*anomaly_scope(principal))
                        .group_by(MLHostAnomaly.status)
                    )
                ).all()
            }
            flagged, last_anomaly = (
                await session.execute(
                    select(
                        func.count().filter(MLHostAnomaly.anomalous.is_(True)),
                        func.max(MLHostAnomaly.computed_at),
                    ).where(*anomaly_scope(principal))
                )
            ).one()
            hw["anomalous"] = int(flagged)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    rank = {"insufficient_data": 0, "stable": 1, "warning": 2, "alert": 3}
    drift: dict[str, str] = {}
    for mid, origin, st in drift_rows:
        k = f"{mid}/{origin}"
        if rank.get(st, 0) >= rank.get(drift.get(k, "insufficient_data"), 0):
            drift[k] = st
    return Health(
        models={
            s: int(counts.get(s, 0))
            for s in ("experimental", "validated", "active", "retired", "failed")
        },
        active_model=active,
        operational_inference="enabled" if active else "disabled",
        operational_detail=None if active else "no_active_model",
        research_inference_rows=int(agg[0] or 0),
        abstained_rows=int(agg[1] or 0),
        last_inference_at=agg[2],
        explained_rows=int(agg[3]),
        last_anomaly_at=last_anomaly,
        drift=drift,
        host_windows={k: int(v) for k, v in hw.items()},
        signals_from_ml="not_implemented",
        limitations=LIMITATIONS,
    )


class ShadowCapability(BaseModel):
    """AI-03. The same read-only address as on the Windows edition; here it only says why not."""

    contract: Literal["agnobet-shadow-v1"] = Field(
        "agnobet-shadow-v1", serialization_alias="schema"
    )
    supported: Literal[False] = False
    edition: Literal["server"] = "server"
    enabled: Literal[False] = False
    default: Literal["off"] = "off"
    effects: Literal["none"] = "none"
    state: Literal["unsupported"] = "unsupported"
    reason: Literal["no_local_capture"] = "no_local_capture"
    session: None = None


@router.get("/shadow", response_model=ShadowCapability)
async def shadow(_: CurrentUser) -> ShadowCapability:
    return ShadowCapability()


@router.get("/models", response_model=ModelList)
async def models(request: Request, _: CurrentUser) -> ModelList:
    try:
        async with _session(request) as session:
            rows = (
                (
                    await session.execute(
                        select(MLModel).order_by(MLModel.registered_at.desc(), MLModel.id)
                    )
                )
                .scalars()
                .all()
            )
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return ModelList(items=[ModelItem(**_item(m)) for m in rows])


@router.get("/models/{model_id}", response_model=ModelDetail)
async def model(request: Request, principal: CurrentUser, model_id: str) -> ModelDetail:
    if len(model_id) > 64:
        raise HTTPException(status_code=404, detail="not_found")
    try:
        async with _session(request) as session:
            m = await session.get(MLModel, model_id)
            if m is None:
                raise HTTPException(status_code=404, detail="not_found")
            visible_inferences = bool(
                await session.scalar(
                    select(
                        select(MLInference.id)
                        .where(MLInference.model_id == model_id, *inference_scope(principal))
                        .exists()
                    )
                )
            )
            events = (
                (
                    await session.execute(
                        select(MLModelEvent)
                        .where(MLModelEvent.model_id == model_id)
                        .order_by(MLModelEvent.occurred_at.desc(), MLModelEvent.id.desc())
                        .limit(50)
                    )
                )
                .scalars()
                .all()
            )
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    root = request.app.state.settings.ml_models_dir
    artifact_verified = await asyncio.to_thread(verify_artifact, root, m)
    blockers = activation_blockers(m, None) if m.status != "active" else []
    if not artifact_verified:
        blockers.append("artifact_integrity_failed")
    return ModelDetail(
        **_item(m),
        dataset=m.dataset,
        dataset_sha256=m.dataset_sha256,
        config_version=m.config_version,
        config_sha256=m.config_sha256,
        artifact_files=m.artifact_files,
        calibration=m.calibration,
        thresholds=m.thresholds,
        parity=m.parity,
        gates=m.gates,
        explanations=m.explanations,
        runtime_evaluation=m.runtime_evaluation,
        activation_blockers=blockers,
        artifact_verified=artifact_verified,
        has_visible_inferences=visible_inferences,
        events=[
            ModelEventItem(
                occurred_at=e.occurred_at,
                actor_type=e.actor_type,
                action=e.action,
                from_status=e.from_status,
                to_status=e.to_status,
                details=e.details,
            )
            for e in events
        ],
        limitations=LIMITATIONS,
    )


@router.get("/evaluations", response_model=EvaluationList)
async def evaluations(
    request: Request, _: CurrentUser, model_id: ModelIdQ = None
) -> EvaluationList:
    q = select(MLEvaluation).order_by(MLEvaluation.model_id, MLEvaluation.split)
    if model_id:
        q = q.where(MLEvaluation.model_id == model_id)
    try:
        async with _session(request) as session:
            rows = (await session.execute(q.limit(200))).scalars().all()
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return EvaluationList(
        items=[
            EvaluationItem(
                model_id=e.model_id,
                split=e.split,
                rows=e.rows,
                metrics=e.metrics,
                created_at=e.created_at,
            )
            for e in rows
        ]
    )


_INF_ITEM = tuple(InferenceItem.model_fields)


@router.get("/inferences", response_model=InferencePage)
async def inferences(
    request: Request,
    principal: CurrentUser,
    model_id: ModelIdQ = None,
    outcome: Literal["scored", "abstained", "error"] | None = None,
    above_threshold: bool | None = None,
    origin: Origin | None = None,
    sensor_id: UUID | None = None,
    observation_id: UUID | None = None,
    since: UtcDatetime | None = None,
    until: UtcDatetime | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 25,
    offset: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
) -> InferencePage:
    if since and until and since > until:
        raise HTTPException(status_code=422, detail="invalid_time_range")
    conds = list(inference_scope(principal))
    i = MLInference
    if observation_id is not None:
        conds.extend(
            (
                i.observation_id == observation_id,
                select(NetworkObservation.id)
                .where(
                    NetworkObservation.id == observation_id,
                    NetworkObservation.sensor_id == i.sensor_id,
                    *observation_scope(principal),
                )
                .exists(),
            )
        )
    for col, val in (
        (i.model_id, model_id),
        (i.outcome, outcome),
        (i.above_threshold, above_threshold),
        (i.origin, origin),
        (i.sensor_id, sensor_id),
    ):
        if val is not None:
            conds.append(col == val)
    if since:
        conds.append(i.observed_at >= since)
    if until:
        conds.append(i.observed_at <= until)
    cols = [getattr(i, c) for c in _INF_ITEM]
    try:
        async with _session(request) as session:
            total = int(
                await session.scalar(select(func.count()).select_from(i).where(*conds)) or 0
            )
            rows = (
                await session.execute(
                    select(*cols)
                    .where(*conds)
                    .order_by(i.observed_at.desc(), i.id.desc())
                    .limit(limit)
                    .offset(offset)
                )
            ).all()
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return InferencePage(
        items=[InferenceItem(**r._mapping) for r in rows], total=total, limit=limit, offset=offset
    )


@router.get("/inferences/{inference_id}", response_model=InferenceDetail)
async def inference(
    request: Request, principal: CurrentUser, inference_id: UUID
) -> InferenceDetail:
    try:
        async with _session(request) as session:
            i, m, o = MLInference, MLModel, NetworkObservation
            row = (
                await session.execute(
                    select(
                        i,
                        m.version,
                        select(o.id)
                        .where(
                            o.id == i.observation_id,
                            o.sensor_id == i.sensor_id,
                            *observation_scope(principal),
                        )
                        .exists(),
                    )
                    .outerjoin(
                        m,
                        (m.id == i.model_id)
                        & (m.artifact_sha256 == i.model_artifact_sha256)
                        & (m.feature_schema == i.feature_schema),
                    )
                    .where(i.id == inference_id, *inference_scope(principal))
                )
            ).one_or_none()
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    if row is None:
        raise HTTPException(status_code=404, detail="not_found")
    record, version, linked = row
    return InferenceDetail.model_validate(
        {
            **{
                key: getattr(record, key)
                for key in InferenceDetail.model_fields
                if key not in {"model_version", "observation_linked"}
            },
            "model_version": version,
            "observation_linked": linked,
        }
    )


@router.get("/drift", response_model=DriftReport)
async def drift(
    request: Request, _: CurrentUser, model_id: ModelIdQ = None, origin: Origin | None = None
) -> DriftReport:
    """Latest drift computation per (model, origin). Aggregate statistics only."""
    latest = select(MLDrift.model_id, MLDrift.origin, func.max(MLDrift.computed_at).label("t"))
    if model_id:
        latest = latest.where(MLDrift.model_id == model_id)
    if origin:
        latest = latest.where(MLDrift.origin == origin)
    sq = latest.group_by(MLDrift.model_id, MLDrift.origin).subquery()
    try:
        async with _session(request) as session:
            rows = (
                (
                    await session.execute(
                        select(MLDrift)
                        .join(
                            sq,
                            (sq.c.model_id == MLDrift.model_id)
                            & (sq.c.origin == MLDrift.origin)
                            & (sq.c.t == MLDrift.computed_at),
                        )
                        .order_by(MLDrift.model_id, MLDrift.origin, MLDrift.id)
                        .limit(500)
                    )
                )
                .scalars()
                .all()
            )
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    rank = {"insufficient_data": 0, "stable": 1, "warning": 2, "alert": 3}
    psis = [d.status for d in rows if d.metric in ("psi", "psi_score")]
    overall = max(psis, key=lambda s: rank.get(s, 0)) if psis else "insufficient_data"
    return DriftReport(
        items=[DriftItem(**{k: getattr(d, k) for k in DriftItem.model_fields}) for d in rows],
        overall=overall,
    )


@router.get("/anomalies", response_model=AnomalyPage)
async def anomalies(
    request: Request,
    principal: CurrentUser,
    status: Literal["scored", "insufficient_baseline", "excluded_shared"] | None = None,
    anomalous: bool | None = None,
    origin: Origin | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE)] = 25,
    offset: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
) -> AnomalyPage:
    a = MLHostAnomaly
    conds = list(anomaly_scope(principal))
    for col, val in ((a.status, status), (a.anomalous, anomalous), (a.origin, origin)):
        if val is not None:
            conds.append(col == val)
    if anomalous is not None:
        conds.append(a.status == "scored")
    try:
        async with _session(request) as session:
            total = int(
                await session.scalar(select(func.count()).select_from(a).where(*conds)) or 0
            )
            rows = (
                (
                    await session.execute(
                        select(a)
                        .where(*conds)
                        .order_by(a.anomalous.desc(), a.window_start.desc(), a.id)
                        .limit(limit)
                        .offset(offset)
                    )
                )
                .scalars()
                .all()
            )
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    return AnomalyPage(
        items=[AnomalyItem(**{k: getattr(r, k) for k in AnomalyItem.model_fields}) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


# --------------------------------------------------------------------------- admin actions


async def _change(
    request: Request,
    admin: Principal,
    model_id: str,
    body: StatusChange,
    action: Literal["activate", "retire"],
) -> StatusResult:
    audit_action = f"ml.model.{action}"

    async def deny(code: int, reason: str, extra: dict[str, Any] | None = None) -> HTTPException:
        await audit_request(
            request,
            audit_action,
            AuditOutcome.FAILURE,
            target_type="ml_model",
            target_id=model_id[:64],
            details={"reason": reason, **(extra or {})},
        )
        return HTTPException(status_code=code, detail=reason)

    if len(model_id) > 64:
        raise await deny(404, "not_found")
    root = request.app.state.settings.ml_models_dir
    try:
        async with _session(request) as session, session.begin():
            m = (
                await session.execute(
                    select(MLModel).where(MLModel.id == model_id).with_for_update()
                )
            ).scalar_one_or_none()
            if m is None:
                raise await deny(404, "not_found")
            if m.version_lock != body.expected_version:
                raise await deny(409, "model_conflict")
            before = m.status
            now = datetime.now(UTC)
            if action == "activate":
                if m.status == "active":
                    raise await deny(409, "invalid_transition")
                blockers = activation_blockers(m, root)
                if blockers:
                    raise await deny(409, "activation_refused", {"blockers": ",".join(blockers)})
                if await session.scalar(
                    select(MLModel.id).where(MLModel.kind == m.kind, MLModel.status == "active")
                ):
                    raise await deny(409, "active_model_exists")
                m.status, m.research_only = "active", False
                m.activated_at, m.activated_by = now, admin.user_id
            else:
                if m.status == "retired":
                    raise await deny(409, "invalid_transition")
                m.status, m.research_only = "retired", True
            m.status_reason = body.reason
            m.updated_at = now
            m.version_lock += 1
            session.add(
                MLModelEvent(
                    model_id=m.id,
                    occurred_at=now,
                    actor_type="user",
                    actor_id=str(admin.user_id),
                    action=action,
                    from_status=before,
                    to_status=m.status,
                    details={"reason": body.reason},
                )
            )
            result = StatusResult(model_id=m.id, status=m.status, version_lock=m.version_lock)
    except SQLAlchemyError as exc:
        raise _unavailable(exc) from exc
    await audit_request(
        request,
        audit_action,
        AuditOutcome.SUCCESS,
        target_type="ml_model",
        target_id=model_id,
        details={"from": before, "to": result.status},
    )
    return result


@router.post("/models/{model_id}/activate", response_model=StatusResult)
async def activate(
    request: Request, admin: CurrentAdmin, model_id: str, body: StatusChange
) -> StatusResult:
    """Explicit, audited activation; refused unless every gate holds."""
    return await _change(request, admin, model_id, body, "activate")


@router.post("/models/{model_id}/retire", response_model=StatusResult)
async def retire(
    request: Request, admin: CurrentAdmin, model_id: str, body: StatusChange
) -> StatusResult:
    return await _change(request, admin, model_id, body, "retire")
