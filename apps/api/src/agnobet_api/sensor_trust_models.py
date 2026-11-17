"""Prepared and TLS-verified identities; unknown legacy evidence stays NULL."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from agnobet_api.db import Base


class SensorEnrollment(Base):
    __tablename__ = "sensor_enrollments"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    sensor_id: Mapped[UUID] = mapped_column(ForeignKey("sensors.id", ondelete="RESTRICT"))
    certificate_sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    credential_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    token_sha256: Mapped[str | None] = mapped_column(String(64), unique=True)
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("certificate_sha256 ~ '^[a-f0-9]{64}$'", name="ck_enrollment_cert"),
        CheckConstraint(
            "token_sha256 IS NULL OR token_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_enrollment_token",
        ),
        CheckConstraint("expires_at > created_at", name="ck_enrollment_expiry"),
        CheckConstraint(
            "credential_expires_at > expires_at", name="ck_enrollment_credential_expiry"
        ),
        CheckConstraint(
            "(token_sha256 IS NULL) = (issued_at IS NULL)", name="ck_enrollment_issued"
        ),
        CheckConstraint(
            "consumed_at IS NULL OR (approved_at IS NOT NULL AND issued_at IS NOT NULL)",
            name="ck_enrollment_consumed",
        ),
        Index("ix_sensor_enrollments_sensor", "sensor_id", "created_at"),
    )


class SensorCredential(Base):
    __tablename__ = "sensor_credentials"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    sensor_id: Mapped[UUID] = mapped_column(ForeignKey("sensors.id", ondelete="RESTRICT"))
    enrollment_id: Mapped[UUID] = mapped_column(
        ForeignKey("sensor_enrollments.id", ondelete="RESTRICT"), unique=True
    )
    certificate_sha256: Mapped[str] = mapped_column(String(64), unique=True)
    prepared_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    authenticated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    certificate_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("certificate_sha256 ~ '^[a-f0-9]{64}$'", name="ck_sensor_credential_cert"),
        CheckConstraint("expires_at > prepared_at", name="ck_sensor_credential_expiry"),
        Index("ix_sensor_credentials_sensor", "sensor_id"),
    )
