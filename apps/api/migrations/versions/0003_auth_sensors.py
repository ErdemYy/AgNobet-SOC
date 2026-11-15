"""Security: users, sessions, sensor registry.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-14

Additive only: telemetry tables (0002) and audit_events with its append-only
trigger (0001) are not touched. Downgrade drops only the tables created here.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

USERNAME_PATTERN = r"^[a-z0-9][a-z0-9._-]{2,63}$"


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(128), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("password_hash", sa.String(256), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True)),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.CheckConstraint("role IN ('admin', 'analyst')", name="ck_users_role"),
        sa.CheckConstraint(f"username ~ '{USERNAME_PATTERN}'", name="ck_users_username"),
        sa.CheckConstraint("password_hash LIKE '$argon2id$%'", name="ck_users_argon2id"),
    )

    op.create_table(
        "user_sessions",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idle_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("absolute_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("revoke_reason", sa.String(32)),
        sa.CheckConstraint("id ~ '^[a-f0-9]{64}$'", name="ck_sessions_id"),
        sa.CheckConstraint("idle_expires_at <= absolute_expires_at", name="ck_sessions_expiry"),
    )
    op.create_index("ix_sessions_user", "user_sessions", ["user_id"])
    op.create_index(
        "ix_sessions_live",
        "user_sessions",
        ["user_id"],
        postgresql_where=sa.text("revoked_at IS NULL"),
    )

    op.create_table(
        "sensors",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(64), nullable=False, unique=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("mode", sa.String(16), nullable=False),
        sa.Column("engine_version", sa.String(64)),
        sa.Column("config_version", sa.String(64)),
        sa.Column("description", sa.String(500)),
        sa.Column("hostname", sa.String(253)),
        sa.Column("network_scope", postgresql.CIDR()),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("analyst_visible", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("registered_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint("kind IN ('suricata', 'zeek')", name="ck_sensors_kind"),
        sa.CheckConstraint("mode IN ('offline_pcap', 'remote')", name="ck_sensors_mode"),
        sa.CheckConstraint(
            "name ~ '^[A-Za-z0-9][A-Za-z0-9 ._-]{1,63}$'", name="ck_sensors_name"
        ),
    )
    op.create_index(
        "uq_sensors_offline_kind",
        "sensors",
        ["kind"],
        unique=True,
        postgresql_where=sa.text("mode = 'offline_pcap'"),
    )


def downgrade() -> None:
    op.drop_table("sensors")
    op.drop_table("user_sessions")
    op.drop_table("users")
