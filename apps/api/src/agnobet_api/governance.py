"""Read-only storage accounting and bounded retention policy evaluation.

No DELETE, file traversal, cleanup worker or destructive mode exists here.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.audit import audit_request
from agnobet_api.audit_checkpoint import AuditCheckpoint, checkpoint
from agnobet_api.auth import CurrentAdmin, require_admin
from agnobet_api.sensor_ingestion_models import SensorBatchReceipt
from agnobet_api.sensor_limits import LAB_STORAGE_LIMIT_BYTES
from agnobet_api.telemetry import TelemetryHealth, require_local_access, telemetry_health
from agnobet_schema.models import AuditOutcome

router = APIRouter(
    prefix="/api/v1/admin/operations",
    tags=["operations"],
    dependencies=[Depends(require_admin), Depends(require_local_access)],
)


class OperationsHealth(BaseModel):
    checked_at: datetime
    remote_ingestion_enabled: Literal[False] = False
    cleanup_enabled: Literal[False] = False
    pipeline: TelemetryHealth
    database_bytes: int | None
    database_budget_bytes: int
    storage_state: Literal["within_budget", "near_budget", "over_budget", "unknown"]
    observation_retention_days: int
    migration_version: str | None = None
    pending_receipts: int | None = None
    needs_review_receipts: int | None = None
    worker_readiness: Literal["not_measured"] = "not_measured"
    backup_verification: Literal["not_measured"] = "not_measured"
    laboratory_database_budget_bytes: int | None = None
    laboratory_storage_state: (
        Literal["within_budget", "near_budget", "over_budget", "unknown"] | None
    ) = None


@router.get("", response_model=OperationsHealth)
async def operations_health(request: Request, admin: CurrentAdmin) -> OperationsHealth:
    settings = request.app.state.settings
    pipeline = await telemetry_health(request, admin)
    size = None
    migration, pending, needs_review = None, None, None
    try:
        async with AsyncSession(request.app.state.engine) as session, session.begin():
            await session.execute(text("SET LOCAL statement_timeout = '2000ms'"))
            size = await session.scalar(text("SELECT pg_database_size(current_database())"))
            migration = await session.scalar(text("SELECT version_num FROM alembic_version"))
            pending = await session.scalar(
                text("SELECT count(*) FROM sensor_batch_receipts WHERE status='pending'")
            )
            needs_review = await session.scalar(
                text("SELECT count(*) FROM sensor_batch_receipts WHERE status='dead_letter'")
            )
    except (SQLAlchemyError, OSError):
        size, migration, pending, needs_review = None, None, None, None
    state: Literal["within_budget", "near_budget", "over_budget", "unknown"] = "unknown"
    if size is not None:
        state = (
            "over_budget"
            if size >= settings.storage_database_budget_bytes
            else "near_budget"
            if size >= settings.storage_database_budget_bytes * settings.storage_warning_ratio
            else "within_budget"
        )
    lab_state: Literal["within_budget", "near_budget", "over_budget", "unknown"] | None = None
    is_lab = str(request.app.state.engine.url.database).endswith("_test")
    if is_lab:
        lab_state = (
            "unknown"
            if size is None
            else "over_budget"
            if size >= LAB_STORAGE_LIMIT_BYTES
            else "near_budget"
            if size >= LAB_STORAGE_LIMIT_BYTES * settings.storage_warning_ratio
            else "within_budget"
        )
    return OperationsHealth(
        checked_at=datetime.now(UTC),
        pipeline=pipeline,
        database_bytes=size,
        database_budget_bytes=settings.storage_database_budget_bytes,
        storage_state=state,
        observation_retention_days=settings.retention_observation_days,
        migration_version=migration,
        pending_receipts=pending,
        needs_review_receipts=needs_review,
        laboratory_database_budget_bytes=LAB_STORAGE_LIMIT_BYTES if is_lab else None,
        laboratory_storage_state=lab_state,
    )


@router.post("/audit/checkpoint", response_model=AuditCheckpoint)
async def export_audit_checkpoint(request: Request, admin: CurrentAdmin) -> AuditCheckpoint:
    try:
        async with AsyncSession(request.app.state.engine) as session, session.begin():
            result = await checkpoint(session)
        # The checkpoint precedes this export's audit entry. Audit failure prevents
        # a successful response; no credential/session/raw audit content is exported.
        await audit_request(
            request,
            "audit.checkpoint.export",
            AuditOutcome.SUCCESS,
            target_type="audit_checkpoint",
            target_id=str(result.operation_id),
            details={"count": result.count, "sha256": result.sha256, "migration": result.migration},
        )
        return result
    except (SQLAlchemyError, OSError, ValueError) as exc:
        raise HTTPException(503, "operations_unavailable") from exc


class RecoveryReceipt(BaseModel):
    id: str
    status: Literal["pending", "dead_letter"]
    received_at: datetime
    last_published_at: datetime | None
    delivery_attempts: int
    reconciliation_due: bool


@router.get("/recovery/receipts", response_model=list[RecoveryReceipt])
async def inspect_recovery(request: Request, admin: CurrentAdmin) -> list[RecoveryReceipt]:
    """Bounded metadata only; manual retry remains the existing local ADMIN CLI."""
    try:
        async with AsyncSession(request.app.state.engine) as session, session.begin():
            await session.execute(text("SET LOCAL statement_timeout = '2000ms'"))
            rows = (
                await session.scalars(
                    select(SensorBatchReceipt)
                    .where(SensorBatchReceipt.status.in_(["pending", "dead_letter"]))
                    .order_by(SensorBatchReceipt.received_at, SensorBatchReceipt.id)
                    .limit(50)
                )
            ).all()
            now = datetime.now(UTC)
            return [
                RecoveryReceipt(
                    id=row.id,
                    status=row.status,
                    received_at=row.received_at,
                    last_published_at=row.last_published_at,
                    delivery_attempts=row.delivery_attempts,
                    reconciliation_due=(
                        row.status == "pending"
                        and (
                            row.last_published_at is None
                            or (now - row.last_published_at).total_seconds()
                            >= min(300, 30 * 2 ** max(0, min(row.delivery_attempts, 5) - 1))
                        )
                    ),
                )
                for row in rows
            ]
    except (SQLAlchemyError, OSError) as exc:
        raise HTTPException(503, "operations_unavailable") from exc


class RetentionCandidate(BaseModel):
    id: UUID
    persisted_at: datetime
    has_signal_reference: bool
    has_intelligence_reference: bool
    has_ml_reference: bool
    has_sensor_receipt_reference: bool
    eligible_for_deletion: Literal[False] = False
    reason: Literal["evidence_dependency", "manual_review_required"]


class RetentionPreview(BaseModel):
    evaluated_at: datetime
    cutoff: datetime
    dry_run: Literal[True] = True
    destructive_cleanup_enabled: Literal[False] = False
    limit: Literal[50] = 50
    truncated: bool
    candidates: list[RetentionCandidate]


@router.post("/retention/preview", response_model=RetentionPreview)
async def retention_preview(request: Request, admin: CurrentAdmin) -> RetentionPreview:
    now = datetime.now(UTC)
    cutoff = now - timedelta(days=request.app.state.settings.retention_observation_days)
    try:
        async with AsyncSession(request.app.state.engine) as session, session.begin():
            await session.execute(text("SET LOCAL statement_timeout = '2000ms'"))
            # Fixed SQL, all variable data bound. No offset scan and no deletion.
            rows = (
                (
                    await session.execute(
                        text("""
                SELECT o.id, o.persisted_at,
                  EXISTS(SELECT 1 FROM detection_signals s
                    WHERE o.id = ANY(s.event_ids)) AS has_signal_reference,
                  EXISTS(SELECT 1 FROM intel_matches i
                    WHERE i.observation_id = o.id) AS has_intelligence_reference,
                  EXISTS(SELECT 1 FROM ml_inferences m
                    WHERE m.observation_id = o.id) AS has_ml_reference,
                  EXISTS(SELECT 1 FROM sensor_event_keys k
                    WHERE k.id = o.id) AS has_sensor_receipt_reference
                FROM network_observations o WHERE o.persisted_at < :cutoff
                ORDER BY o.persisted_at, o.id LIMIT 51
            """),
                        {"cutoff": cutoff},
                    )
                )
                .mappings()
                .all()
            )
            candidates = [
                RetentionCandidate(
                    **row,
                    reason="evidence_dependency"
                    if any(
                        row[key]
                        for key in (
                            "has_signal_reference",
                            "has_intelligence_reference",
                            "has_ml_reference",
                            "has_sensor_receipt_reference",
                        )
                    )
                    else "manual_review_required",
                )
                for row in rows[:50]
            ]
        await audit_request(
            request,
            "retention.preview",
            AuditOutcome.SUCCESS,
            details={"candidates": len(candidates), "dry_run": True},
        )
        return RetentionPreview(
            evaluated_at=now, cutoff=cutoff, truncated=len(rows) > 50, candidates=candidates
        )
    except (SQLAlchemyError, OSError) as exc:
        raise HTTPException(503, "operations_unavailable") from exc
