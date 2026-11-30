"""Grounded sensor operations and local, session-authorized trust preparation."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.audit import audit_request
from agnobet_api.auth import CurrentAdmin, CurrentUser, require_user
from agnobet_api.auth_models import SensorRecord
from agnobet_api.certificate_lifecycle import CertificateStatus, certificate_status
from agnobet_api.db import AuditEventRecord
from agnobet_api.sensor_connection import connection_state
from agnobet_api.sensor_connection_models import SensorHeartbeat
from agnobet_api.sensor_ingestion_models import SensorBatchReceipt, SensorIngestionCounter
from agnobet_api.sensor_trust import TrustError, TrustStore, trust_state
from agnobet_api.sensor_trust_models import SensorCredential, SensorEnrollment
from agnobet_api.sensors import visible_to
from agnobet_api.telemetry import require_local_access
from agnobet_api.telemetry_models import NetworkObservation
from agnobet_schema.models import AuditOutcome

router = APIRouter(
    prefix="/api/v1",
    tags=["sensor-operations"],
    dependencies=[Depends(require_user), Depends(require_local_access)],
)


class EnrollmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    certificate_sha256: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]


class EnrollmentAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enrollment_id: UUID


class EnrollmentInfo(BaseModel):
    id: UUID
    expires_at: datetime
    approved_at: datetime | None
    consumed_at: datetime | None
    revoked_at: datetime | None
    certificate_sha256: str | None


class CredentialInfo(BaseModel):
    id: UUID
    expires_at: datetime
    revoked_at: datetime | None
    authenticated_at: datetime | None = None
    certificate_expires_at: datetime | None = None
    certificate_sha256: str | None = None


class SensorAuditInfo(BaseModel):
    occurred_at: datetime
    action: str
    outcome: str


class SensorOperations(BaseModel):
    sensor_id: UUID
    certificate: CertificateStatus
    trust_state: Literal[
        "disabled",
        "local_offline",
        "unprepared",
        "pending",
        "approved",
        "credential_prepared",
        "enrolled",
        "expired",
        "revoked",
    ]
    connection_state: Literal[
        "not_measured", "verified_recent", "stale", "credential_unavailable"
    ] = "not_measured"
    last_authenticated_heartbeat_at: datetime | None = None
    last_batch_accepted_at: datetime | None = None
    last_batch_rejected_at: datetime | None = None
    accepted_batches: int = 0
    rejected_batches: int = 0
    pending_batches: int = 0
    dead_letter_batches: int = 0
    oldest_pending_at: datetime | None = None
    remote_ingestion_enabled: Literal[False] = False
    synthetic_observations: int
    offline_pcap_observations: int
    unverified_observations: int
    enrollment: EnrollmentInfo | None
    credential: CredentialInfo | None
    audit: list[SensorAuditInfo]


@router.get("/sensors/{sensor_id}/operations", response_model=SensorOperations)
async def sensor_operations(
    request: Request, sensor_id: UUID, principal: CurrentUser
) -> SensorOperations:
    try:
        async with AsyncSession(request.app.state.engine) as session:
            sensor = await session.scalar(
                select(SensorRecord).where(SensorRecord.id == sensor_id, *visible_to(principal))
            )
            if sensor is None:
                raise HTTPException(404, "not_found")
            enrollment = await session.scalar(
                select(SensorEnrollment)
                .where(SensorEnrollment.sensor_id == sensor_id)
                .order_by(SensorEnrollment.created_at.desc(), SensorEnrollment.id.desc())
                .limit(1)
            )
            credential = await session.scalar(
                select(SensorCredential)
                .where(SensorCredential.sensor_id == sensor_id)
                .order_by(SensorCredential.prepared_at.desc(), SensorCredential.id.desc())
                .limit(1)
            )
            origins: dict[str, int] = {
                origin: count
                for origin, count in (
                    (
                        await session.execute(
                            select(NetworkObservation.origin, func.count())
                            .where(NetworkObservation.sensor_id == sensor_id)
                            .group_by(NetworkObservation.origin)
                        )
                    ).all()
                )
            }
            audit = []
            heartbeat = await session.get(SensorHeartbeat, sensor_id)
            counters = await session.get(SensorIngestionCounter, sensor_id)
            queue: dict[str, int] = {
                status: count
                for status, count in (
                    await session.execute(
                        select(SensorBatchReceipt.status, func.count())
                        .where(SensorBatchReceipt.sensor_id == sensor_id)
                        .group_by(SensorBatchReceipt.status)
                    )
                ).all()
            }
            oldest_pending = await session.scalar(
                select(func.min(SensorBatchReceipt.received_at)).where(
                    SensorBatchReceipt.sensor_id == sensor_id,
                    SensorBatchReceipt.status == "pending",
                )
            )
            if principal.is_admin:
                audit = [
                    SensorAuditInfo(occurred_at=r.occurred_at, action=r.action, outcome=r.outcome)
                    for r in (
                        await session.scalars(
                            select(AuditEventRecord)
                            .where(
                                AuditEventRecord.target_type == "sensor",
                                AuditEventRecord.target_id == str(sensor_id),
                            )
                            .order_by(
                                AuditEventRecord.occurred_at.desc(), AuditEventRecord.id.desc()
                            )
                            .limit(20)
                        )
                    ).all()
                ]
            now = datetime.now(UTC)
            return SensorOperations(
                sensor_id=sensor_id,
                certificate=certificate_status(
                    credential,
                    now,
                    request.app.state.settings.certificate_expiry_warning_seconds,
                ),
                trust_state=trust_state(sensor, enrollment, credential, now),
                connection_state=connection_state(
                    heartbeat, credential if sensor.enabled else None, now
                ),
                last_authenticated_heartbeat_at=heartbeat.received_at if heartbeat else None,
                last_batch_accepted_at=counters.last_accepted_at if counters else None,
                last_batch_rejected_at=counters.last_rejected_at if counters else None,
                accepted_batches=counters.accepted_batches if counters else 0,
                rejected_batches=counters.rejected_batches if counters else 0,
                pending_batches=queue.get("pending", 0),
                dead_letter_batches=queue.get("dead_letter", 0),
                oldest_pending_at=oldest_pending,
                synthetic_observations=origins.get("lab_simulation", 0),
                offline_pcap_observations=origins.get("pcap_replay", 0),
                unverified_observations=sum(
                    count
                    for origin, count in origins.items()
                    if origin not in {"lab_simulation", "pcap_replay"}
                ),
                enrollment=EnrollmentInfo(
                    id=enrollment.id,
                    expires_at=enrollment.expires_at,
                    approved_at=enrollment.approved_at,
                    consumed_at=enrollment.consumed_at,
                    revoked_at=enrollment.revoked_at,
                    certificate_sha256=enrollment.certificate_sha256
                    if principal.is_admin
                    else None,
                )
                if enrollment
                else None,
                credential=CredentialInfo(
                    id=credential.id,
                    expires_at=credential.expires_at,
                    revoked_at=credential.revoked_at,
                    authenticated_at=credential.authenticated_at,
                    certificate_expires_at=credential.certificate_expires_at,
                    certificate_sha256=credential.certificate_sha256
                    if principal.is_admin
                    else None,
                )
                if credential
                else None,
                audit=audit,
            )
    except (SQLAlchemyError, OSError) as exc:
        raise HTTPException(503, "operations_unavailable") from exc


async def _denial(request: Request, sensor_id: UUID, exc: TrustError) -> None:
    code = str(exc)
    await audit_request(
        request,
        "sensor.enrollment.denied",
        AuditOutcome.DENIED,
        target_type="sensor",
        target_id=str(sensor_id),
        details={"reason": code},
    )
    raise HTTPException(404 if code == "not_found" else 403 if code == "forbidden" else 409, code)


@router.post(
    "/admin/sensors/{sensor_id}/enrollments", response_model=EnrollmentAction, status_code=201
)
async def prepare_enrollment(
    request: Request, sensor_id: UUID, body: EnrollmentInput, admin: CurrentAdmin
) -> EnrollmentAction:
    try:
        enrollment_id = await TrustStore(request.app.state.engine).prepare(
            sensor_id, admin.user_id, body.certificate_sha256
        )
        return EnrollmentAction(enrollment_id=enrollment_id)
    except TrustError as exc:
        await _denial(request, sensor_id, exc)
        raise AssertionError("unreachable") from exc
    except (SQLAlchemyError, OSError) as exc:
        raise HTTPException(503, "operations_unavailable") from exc


@router.post("/admin/sensors/{sensor_id}/enrollments/approve", status_code=204)
async def approve_enrollment(
    request: Request, sensor_id: UUID, body: EnrollmentAction, admin: CurrentAdmin
) -> None:
    try:
        await TrustStore(request.app.state.engine).approve(
            sensor_id, body.enrollment_id, admin.user_id
        )
    except TrustError as exc:
        await _denial(request, sensor_id, exc)
    except (SQLAlchemyError, OSError) as exc:
        raise HTTPException(503, "operations_unavailable") from exc


@router.post("/admin/sensors/{sensor_id}/credentials/revoke", status_code=204)
async def revoke_credentials(request: Request, sensor_id: UUID, admin: CurrentAdmin) -> None:
    try:
        await TrustStore(request.app.state.engine).revoke(sensor_id, admin.user_id)
    except TrustError as exc:
        await _denial(request, sensor_id, exc)
    except (SQLAlchemyError, OSError) as exc:
        raise HTTPException(503, "operations_unavailable") from exc
