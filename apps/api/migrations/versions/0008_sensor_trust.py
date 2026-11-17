"""Add prepared sensor enrollment and credential metadata (ADR-012).

Revision ID: 0008
Revises: 0007
No existing records or triggers are changed. Downgrade loses ONLY new metadata.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sensor_enrollments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "sensor_id", sa.Uuid(), sa.ForeignKey("sensors.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("certificate_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("credential_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("approved_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("token_sha256", sa.String(64), unique=True),
        sa.Column("issued_at", sa.DateTime(timezone=True)),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("certificate_sha256 ~ '^[a-f0-9]{64}$'", name="ck_enrollment_cert"),
        sa.CheckConstraint(
            "token_sha256 IS NULL OR token_sha256 ~ '^[a-f0-9]{64}$'", name="ck_enrollment_token"
        ),
        sa.CheckConstraint("expires_at > created_at", name="ck_enrollment_expiry"),
        sa.CheckConstraint(
            "credential_expires_at > expires_at", name="ck_enrollment_credential_expiry"
        ),
        sa.CheckConstraint(
            "(token_sha256 IS NULL) = (issued_at IS NULL)", name="ck_enrollment_issued"
        ),
        sa.CheckConstraint(
            "consumed_at IS NULL OR (approved_at IS NOT NULL AND issued_at IS NOT NULL)",
            name="ck_enrollment_consumed",
        ),
    )
    op.create_index(
        "ix_sensor_enrollments_sensor", "sensor_enrollments", ["sensor_id", "created_at"]
    )
    op.create_table(
        "sensor_credentials",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "sensor_id", sa.Uuid(), sa.ForeignKey("sensors.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column(
            "enrollment_id",
            sa.Uuid(),
            sa.ForeignKey("sensor_enrollments.id", ondelete="RESTRICT"),
            nullable=False,
            unique=True,
        ),
        sa.Column("certificate_sha256", sa.String(64), nullable=False, unique=True),
        sa.Column("prepared_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "certificate_sha256 ~ '^[a-f0-9]{64}$'", name="ck_sensor_credential_cert"
        ),
        sa.CheckConstraint("expires_at > prepared_at", name="ck_sensor_credential_expiry"),
    )
    op.create_index("ix_sensor_credentials_sensor", "sensor_credentials", ["sensor_id"])


def downgrade() -> None:
    # Refuse accidental identity-history loss. Only empty scratch installations
    # may roll back automatically; populated deployments require a reviewed plan.
    for table in ("sensor_credentials", "sensor_enrollments"):
        if op.get_bind().scalar(sa.text(f"SELECT EXISTS(SELECT 1 FROM {table})")):
            raise RuntimeError("cannot downgrade populated sensor trust metadata")
    op.drop_table("sensor_credentials")
    op.drop_table("sensor_enrollments")
