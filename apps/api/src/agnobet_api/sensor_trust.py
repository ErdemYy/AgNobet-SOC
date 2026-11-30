"""Local enrollment preparation and one-time ticket core. No HTTP token delivery.

Prepared certificate bindings grant NO ingestion access. The mTLS adapter
must independently validate chain, EKU, validity and private-key possession.
"""

from __future__ import annotations

import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from pydantic import SecretStr
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.auth_models import SensorRecord, User
from agnobet_api.db import record_audit_event
from agnobet_api.sensor_limits import laboratory_limits
from agnobet_api.sensor_tls import VerifiedPeer
from agnobet_api.sensor_trust_models import SensorCredential, SensorEnrollment
from agnobet_schema import AuditEvent
from agnobet_schema.models import ActorType, AuditOutcome

CERTIFICATE = re.compile(r"^[a-f0-9]{64}$")
ENROLLMENT_TTL = timedelta(minutes=10)
CREDENTIAL_TTL = timedelta(hours=24)


class TrustError(ValueError):
    """Fixed, non-sensitive denial; never includes a credential or submitted value."""


async def _audit(
    session: AsyncSession,
    actor: UUID | None,
    action: str,
    sensor: UUID,
    outcome: AuditOutcome = AuditOutcome.SUCCESS,
    reason: str | None = None,
    *,
    correlation_id: str | None = None,
    previous_state: str | None = None,
    next_state: str | None = None,
) -> None:
    operation_id = uuid4()
    await record_audit_event(
        session,
        AuditEvent(
            id=operation_id,
            occurred_at=datetime.now(UTC),
            actor_type=ActorType.USER if actor else ActorType.SERVICE,
            actor_id=str(actor) if actor else "sensor-enrollment-core",
            action=action,
            target_type="sensor",
            target_id=str(sensor),
            outcome=outcome,
            request_id=correlation_id or str(operation_id),
            details={
                "remote_ingestion_enabled": False,
                "operation_id": str(operation_id),
                **({"reason": reason} if reason else {}),
                **({"previous_state": previous_state} if previous_state else {}),
                **({"next_state": next_state} if next_state else {}),
            },
        ),
    )


async def _sensor(session: AsyncSession, sensor_id: UUID) -> SensorRecord:
    sensor = await session.get(SensorRecord, sensor_id, with_for_update=True)
    if sensor is None:
        raise TrustError("not_found")
    if not sensor.enabled or sensor.mode != "remote":
        raise TrustError("enrollment_refused")
    return sensor


async def _admin(session: AsyncSession, actor: UUID) -> None:
    user = await session.get(User, actor, with_for_update=True)
    if user is None or not user.is_active or user.role != "admin":
        raise TrustError("forbidden")


async def _enrollment(
    session: AsyncSession, sensor_id: UUID, enrollment_id: UUID
) -> SensorEnrollment:
    await _sensor(session, sensor_id)
    row = await session.get(SensorEnrollment, enrollment_id, with_for_update=True)
    now = datetime.now(UTC)
    if (
        row is None
        or row.sensor_id != sensor_id
        or row.revoked_at is not None
        or row.consumed_at is not None
        or row.expires_at <= now
        or row.credential_expires_at <= now
    ):
        raise TrustError("enrollment_refused")
    return row


class TrustStore:
    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine

    async def prepare(self, sensor_id: UUID, actor: UUID, fingerprint: str) -> UUID:
        if not CERTIFICATE.fullmatch(fingerprint):
            raise TrustError("enrollment_refused")
        now = datetime.now(UTC)
        async with AsyncSession(self.engine) as session, session.begin():
            await _sensor(session, sensor_id)
            await _admin(session, actor)
            # At most one outstanding request per sensor. Old tickets stay revoked.
            await session.execute(
                update(SensorEnrollment)
                .where(
                    SensorEnrollment.sensor_id == sensor_id,
                    SensorEnrollment.revoked_at.is_(None),
                    SensorEnrollment.consumed_at.is_(None),
                )
                .values(revoked_at=now)
            )
            if await session.scalar(
                select(SensorCredential.id).where(
                    SensorCredential.certificate_sha256 == fingerprint
                )
            ):
                raise TrustError("enrollment_refused")
            row = SensorEnrollment(
                id=uuid4(),
                sensor_id=sensor_id,
                certificate_sha256=fingerprint,
                created_at=now,
                expires_at=now + ENROLLMENT_TTL,
                credential_expires_at=now + CREDENTIAL_TTL,
                created_by=actor,
            )
            session.add(row)
            await _audit(session, actor, "sensor.enrollment.prepare", sensor_id)
            return row.id

    async def approve(self, sensor_id: UUID, enrollment_id: UUID, actor: UUID) -> None:
        async with AsyncSession(self.engine) as session, session.begin():
            row = await _enrollment(session, sensor_id, enrollment_id)
            await _admin(session, actor)
            if row.approved_at is not None:
                raise TrustError("enrollment_refused")
            row.approved_at, row.approved_by = datetime.now(UTC), actor
            await _audit(session, actor, "sensor.enrollment.approve", sensor_id)

    async def issue_ticket(self, sensor_id: UUID, enrollment_id: UUID, actor: UUID) -> SecretStr:
        """Internal only; caller must supply a reviewed secure delivery channel.

        Phase 5A exposes no caller outside isolated tests. Never serialize this
        result into an API response, URL, log, browser storage or command line.
        """
        async with AsyncSession(self.engine) as session, session.begin():
            row = await _enrollment(session, sensor_id, enrollment_id)
            await _admin(session, actor)
            if row.approved_at is None or row.issued_at is not None:
                raise TrustError("enrollment_refused")
            token = secrets.token_urlsafe(32)
            row.token_sha256 = hashlib.sha256(token.encode()).hexdigest()
            row.issued_at = datetime.now(UTC)
            await _audit(session, actor, "sensor.enrollment.ticket", sensor_id)
            return SecretStr(token)

    async def redeem(
        self, sensor_id: UUID, enrollment_id: UUID, token: SecretStr, certificate_sha256: str
    ) -> UUID:
        """Internal single-use core, NOT a TLS verifier or an ingestion capability."""
        return await self._redeem(sensor_id, enrollment_id, token, certificate_sha256, None)

    async def redeem_verified(
        self, peer: VerifiedPeer, enrollment_id: UUID, token: SecretStr
    ) -> UUID:
        """Only the direct TLS adapter may supply this server-derived peer."""
        return await self._redeem(
            peer.sensor_id, enrollment_id, token, peer.certificate_sha256, peer.expires_at
        )

    async def _redeem(
        self,
        sensor_id: UUID,
        enrollment_id: UUID,
        token: SecretStr,
        certificate_sha256: str,
        peer_expiry: datetime | None,
    ) -> UUID:
        raw = token.get_secret_value()
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}", raw) or not CERTIFICATE.fullmatch(
            certificate_sha256
        ):
            raise TrustError("enrollment_refused")
        try:
            async with AsyncSession(self.engine) as session, session.begin():
                if peer_expiry is not None:
                    await laboratory_limits(session)
                row = await _enrollment(session, sensor_id, enrollment_id)
                if (
                    row.approved_at is None
                    or row.token_sha256 is None
                    or not secrets.compare_digest(row.certificate_sha256, certificate_sha256)
                    or not secrets.compare_digest(
                        row.token_sha256, hashlib.sha256(raw.encode()).hexdigest()
                    )
                ):
                    raise TrustError("enrollment_refused")
                now = datetime.now(UTC)
                expiry = (
                    min(row.credential_expires_at, peer_expiry)
                    if peer_expiry
                    else row.credential_expires_at
                )
                if expiry <= now:
                    raise TrustError("enrollment_refused")
                # Rotation has one atomic effect. No overlapping unrevoked old binding.
                await session.execute(
                    update(SensorCredential)
                    .where(
                        SensorCredential.sensor_id == sensor_id,
                        SensorCredential.revoked_at.is_(None),
                    )
                    .values(revoked_at=now)
                )
                credential = SensorCredential(
                    id=uuid4(),
                    sensor_id=sensor_id,
                    enrollment_id=row.id,
                    certificate_sha256=row.certificate_sha256,
                    prepared_at=now,
                    expires_at=expiry,
                    authenticated_at=now if peer_expiry else None,
                    certificate_expires_at=peer_expiry,
                )
                row.consumed_at = now
                session.add(credential)
                await _audit(session, None, "sensor.credential.prepare", sensor_id)
                if peer_expiry:
                    await _audit(session, None, "sensor.credential.authenticate", sensor_id)
                return credential.id
        except IntegrityError as exc:
            raise TrustError("enrollment_refused") from exc

    async def revoke(self, sensor_id: UUID, actor: UUID) -> None:
        async with AsyncSession(self.engine) as session, session.begin():
            # Disabled sensors can and must still have credentials revoked.
            sensor = await session.get(SensorRecord, sensor_id, with_for_update=True)
            if sensor is None:
                raise TrustError("not_found")
            await _admin(session, actor)
            now = datetime.now(UTC)
            for model in (SensorEnrollment, SensorCredential):
                await session.execute(
                    update(model)
                    .where(model.sensor_id == sensor_id, model.revoked_at.is_(None))
                    .values(revoked_at=now)
                )
            await _audit(session, actor, "sensor.credential.revoke", sensor_id)


def trust_state(
    sensor: SensorRecord,
    enrollment: SensorEnrollment | None,
    credential: SensorCredential | None,
    now: datetime,
) -> str:
    if not sensor.enabled:
        return "disabled"
    if sensor.mode == "offline_pcap":
        return "local_offline"
    if enrollment and enrollment.revoked_at is None and enrollment.consumed_at is None:
        if enrollment.expires_at <= now:
            return "expired"
        return "approved" if enrollment.approved_at else "pending"
    if credential:
        if credential.revoked_at:
            return "revoked"
        return (
            "expired"
            if credential.expires_at <= now
            or (
                credential.certificate_expires_at is not None
                and credential.certificate_expires_at <= now
            )
            else "enrolled"
            if credential.authenticated_at
            else "credential_prepared"
        )
    if enrollment:
        return "revoked" if enrollment.revoked_at else "expired"
    return "unprepared"
