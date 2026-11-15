"""ORM models for Phase 2A security (migration 0003).

* ``users``          — local accounts; Argon2id password hashes; one role each.
* ``user_sessions``  — opaque server-side sessions. Only the SHA-256 digest of
  the session token is stored, never the token itself.
* ``sensors``        — sensor registry (inventory + lifecycle). Status is
  *derived* from evidence (see ``agnobet_api.sensors``), never stored as
  "active".
"""

from __future__ import annotations

from datetime import datetime
from ipaddress import IPv4Network, IPv6Network
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import CIDR
from sqlalchemy.orm import Mapped, mapped_column

from agnobet_api.db import Base

ROLES = ("admin", "analyst")
SENSOR_KINDS = ("suricata", "zeek")
SENSOR_MODES = ("offline_pcap", "remote")
USERNAME_PATTERN = r"^[a-z0-9][a-z0-9._-]{2,63}$"


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    display_name: Mapped[str] = mapped_column(String(128))
    role: Mapped[str] = mapped_column(String(16))
    password_hash: Mapped[str] = mapped_column(String(256))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    password_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    __table_args__ = (
        CheckConstraint("role IN ('admin', 'analyst')", name="ck_users_role"),
        CheckConstraint(f"username ~ '{USERNAME_PATTERN}'", name="ck_users_username"),
        CheckConstraint("password_hash LIKE '$argon2id$%'", name="ck_users_argon2id"),
    )


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    """SHA-256 hex digest of the opaque session token (the token itself is never stored)."""
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    idle_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    absolute_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoke_reason: Mapped[str | None] = mapped_column(String(32))

    __table_args__ = (
        CheckConstraint("id ~ '^[a-f0-9]{64}$'", name="ck_sessions_id"),
        CheckConstraint("idle_expires_at <= absolute_expires_at", name="ck_sessions_expiry"),
        Index("ix_sessions_user", "user_id"),
        Index(
            "ix_sessions_live",
            "user_id",
            postgresql_where=text("revoked_at IS NULL"),
        ),
    )


class SensorRecord(Base):
    __tablename__ = "sensors"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)
    kind: Mapped[str] = mapped_column(String(16))
    mode: Mapped[str] = mapped_column(String(16))
    engine_version: Mapped[str | None] = mapped_column(String(64))
    config_version: Mapped[str | None] = mapped_column(String(64))
    description: Mapped[str | None] = mapped_column(String(500))
    hostname: Mapped[str | None] = mapped_column(String(253))
    network_scope: Mapped[IPv4Network | IPv6Network | None] = mapped_column(CIDR)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    analyst_visible: Mapped[bool] = mapped_column(Boolean, default=True)
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    registered_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint("kind IN ('suricata', 'zeek')", name="ck_sensors_kind"),
        CheckConstraint("mode IN ('offline_pcap', 'remote')", name="ck_sensors_mode"),
        CheckConstraint("name ~ '^[A-Za-z0-9][A-Za-z0-9 ._-]{1,63}$'", name="ck_sensors_name"),
        # One local offline-PCAP sensor per engine (its id is deterministic).
        Index(
            "uq_sensors_offline_kind",
            "kind",
            unique=True,
            postgresql_where=text("mode = 'offline_pcap'"),
        ),
    )
