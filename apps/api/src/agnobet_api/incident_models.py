"""ORM models for incident correlation and case management (Phase 2C, migration 0005).

* ``incidents``             — one investigation case. Always built from at least
  two persisted detection signals by a versioned correlation rule; it is never
  proof of compromise. ``version`` implements optimistic concurrency: every
  mutation of the row increments it and analyst writes must name the version
  they saw.
* ``incident_signals``      — which signals form the case, in which role, by
  which rule/relation, and their independence weight in the score.
* ``incident_entities``     — hosts and domains involved, by role (normalized).
* ``incident_history``      — append-only timeline of every correlation,
  score, assignment, status, disposition and severity change (DB trigger).
* ``incident_notes``        — append-only analyst notes (DB trigger),
  idempotent per ``client_request_id``.
* ``correlation_processed`` — one row per signal the correlator has handled
  (outcome, fingerprint, scope). Written in the same transaction as the
  incident changes, so a crash can never leave a half-applied correlation.
* ``correlation_state``     — the correlator's heartbeat and counters.
"""

from __future__ import annotations

from datetime import datetime
from ipaddress import IPv4Address, IPv6Address
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import ARRAY, INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from agnobet_api.db import Base

SEVERITIES = ("info", "low", "medium", "high", "critical")
STATUSES = ("new", "triaged", "investigating", "resolved", "closed")
OPEN_STATUSES = ("new", "triaged", "investigating")
DISPOSITIONS = ("true_positive", "false_positive", "benign_authorized", "inconclusive")
ORIGINS = ("derived", "lab_simulation")
ROLES = ("seed", "member", "repeat", "duplicate")
ENTITY_ROLES = ("actor", "target", "destination", "domain")
OUTCOMES = (
    "created",
    "attached",
    "duplicate",
    "no_correlation",
    "stale",
    "closed_related",
    "capped",
)
ACTOR_TYPES = ("user", "service", "system")


class IncidentRecord(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        CheckConstraint(f"status IN {STATUSES}", name="ck_incident_status"),
        CheckConstraint(f"severity IN {SEVERITIES}", name="ck_incident_severity"),
        CheckConstraint(f"computed_severity IN {SEVERITIES}", name="ck_incident_computed"),
        CheckConstraint(
            f"severity_override IS NULL OR severity_override IN {SEVERITIES}",
            name="ck_incident_override",
        ),
        CheckConstraint(
            "severity = coalesce(severity_override, computed_severity)",
            name="ck_incident_effective_severity",
        ),
        CheckConstraint(
            f"disposition IS NULL OR disposition IN {DISPOSITIONS}", name="ck_incident_disposition"
        ),
        CheckConstraint(
            "(disposition IS NULL) = (disposition_by IS NULL)", name="ck_incident_disposition_by"
        ),
        CheckConstraint(
            "status NOT IN ('resolved','closed') OR disposition IS NOT NULL",
            name="ck_incident_resolved_disposition",
        ),
        CheckConstraint(
            "status <> 'closed' OR closure_reason IS NOT NULL", name="ck_incident_closure"
        ),
        CheckConstraint("risk_score >= 0 AND risk_score <= 100", name="ck_incident_score"),
        CheckConstraint(
            "evidence_strength >= 0 AND evidence_strength <= 1", name="ck_incident_strength"
        ),
        CheckConstraint(f"origin IN {ORIGINS}", name="ck_incident_origin"),
        CheckConstraint("is_synthetic = (origin = 'lab_simulation')", name="ck_incident_synthetic"),
        CheckConstraint("signal_count >= 2", name="ck_incident_basis"),
        CheckConstraint("first_observed_at <= last_observed_at", name="ck_incident_times"),
        CheckConstraint("version >= 1", name="ck_incident_version"),
        Index("ix_incidents_last_observed", "last_observed_at", "id"),
        Index("ix_incidents_status", "status"),
        Index("ix_incidents_assignee", "assignee_id"),
        Index("ix_incidents_anchor", "scope_domain", "anchor_ip"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(8))
    correlation_key: Mapped[str] = mapped_column(String(64), unique=True)
    rule_id: Mapped[str] = mapped_column(String(64))
    """The rule that created the incident (others may have attached signals later)."""
    rule_version: Mapped[str] = mapped_column(String(32))
    config_version: Mapped[str] = mapped_column(String(64))
    rules: Mapped[list[str]] = mapped_column(ARRAY(String(64)))
    detectors: Mapped[list[str]] = mapped_column(ARRAY(String(64)))
    title_en: Mapped[str] = mapped_column(String(200))
    title_tr: Mapped[str] = mapped_column(String(200))
    summary_en: Mapped[str] = mapped_column(String(4000))
    summary_tr: Mapped[str] = mapped_column(String(4000))
    status: Mapped[str] = mapped_column(String(16))
    severity: Mapped[str] = mapped_column(String(16))
    """Effective severity: the analyst override if set, else the computed band."""
    computed_severity: Mapped[str] = mapped_column(String(16))
    severity_override: Mapped[str | None] = mapped_column(String(16), nullable=True)
    risk_score: Mapped[float] = mapped_column(Float)
    evidence_strength: Mapped[float] = mapped_column(Float)
    score_breakdown: Mapped[dict[str, Any]] = mapped_column(JSONB)
    anchor_ip: Mapped[IPv4Address | IPv6Address] = mapped_column(INET)
    scope_domain: Mapped[str] = mapped_column(String(80))
    origin: Mapped[str] = mapped_column(String(32))
    is_synthetic: Mapped[bool] = mapped_column(Boolean)
    sensor_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))
    run_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))
    mitre_techniques: Mapped[list[str]] = mapped_column(ARRAY(String(16)))
    signal_count: Mapped[int] = mapped_column(Integer)
    first_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    assignee_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    disposition: Mapped[str | None] = mapped_column(String(32), nullable=True)
    disposition_by: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    disposition_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closure_reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    related_incident_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True
    )
    version: Mapped[int] = mapped_column(Integer)


class IncidentSignal(Base):
    __tablename__ = "incident_signals"
    __table_args__ = (
        CheckConstraint(f"role IN {ROLES}", name="ck_incident_signal_role"),
        CheckConstraint(
            "independence >= 0 AND independence <= 1", name="ck_incident_signal_independence"
        ),
        CheckConstraint(
            "(role = 'duplicate') = (duplicate_of IS NOT NULL)", name="ck_incident_signal_dup"
        ),
        Index("ix_incident_signals_signal", "signal_id"),
    )

    incident_id: Mapped[UUID] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), primary_key=True
    )
    signal_id: Mapped[UUID] = mapped_column(
        ForeignKey("detection_signals.id", ondelete="RESTRICT"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(16))
    rule_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    relation: Mapped[str | None] = mapped_column(String(64), nullable=True)
    partner_signal_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    duplicate_of: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    independence: Mapped[float] = mapped_column(Float)
    attached_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class IncidentEntity(Base):
    __tablename__ = "incident_entities"
    __table_args__ = (
        CheckConstraint("kind IN ('ip','domain')", name="ck_incident_entity_kind"),
        CheckConstraint(f"role IN {ENTITY_ROLES}", name="ck_incident_entity_role"),
        Index("ix_incident_entities_value", "value"),
    )

    incident_id: Mapped[UUID] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), primary_key=True
    )
    kind: Mapped[str] = mapped_column(String(8), primary_key=True)
    value: Mapped[str] = mapped_column(String(253), primary_key=True)
    role: Mapped[str] = mapped_column(String(16), primary_key=True)


class IncidentHistory(Base):
    __tablename__ = "incident_history"
    __table_args__ = (
        CheckConstraint(f"actor_type IN {ACTOR_TYPES}", name="ck_incident_history_actor"),
        Index("ix_incident_history_incident", "incident_id", "occurred_at", "id"),
        Index("ix_incident_history_occurred", "occurred_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    incident_id: Mapped[UUID] = mapped_column(ForeignKey("incidents.id", ondelete="RESTRICT"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    """Processing time (correlator) or analyst action time; never event time."""
    actor_type: Mapped[str] = mapped_column(String(16))
    actor_id: Mapped[str] = mapped_column(String(128))
    action: Mapped[str] = mapped_column(String(64))
    from_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    version: Mapped[int] = mapped_column(Integer)
    """Incident version after this entry."""
    request_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB)


class IncidentNote(Base):
    __tablename__ = "incident_notes"
    __table_args__ = (
        UniqueConstraint("incident_id", "client_request_id", name="uq_incident_note_request"),
        CheckConstraint("length(body) BETWEEN 1 AND 4000", name="ck_incident_note_body"),
        Index("ix_incident_notes_incident", "incident_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    incident_id: Mapped[UUID] = mapped_column(ForeignKey("incidents.id", ondelete="RESTRICT"))
    author_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    body: Mapped[str] = mapped_column(String(4000))
    client_request_id: Mapped[UUID] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CorrelationProcessed(Base):
    __tablename__ = "correlation_processed"
    __table_args__ = (
        CheckConstraint(f"outcome IN {OUTCOMES}", name="ck_correlation_outcome"),
        Index("ix_correlation_fingerprint", "scope_domain", "fingerprint"),
        Index("ix_correlation_scope_time", "scope_domain", "last_observed_at"),
    )

    signal_id: Mapped[UUID] = mapped_column(
        ForeignKey("detection_signals.id", ondelete="CASCADE"), primary_key=True
    )
    scope_domain: Mapped[str] = mapped_column(String(80))
    fingerprint: Mapped[str] = mapped_column(String(64))
    outcome: Mapped[str] = mapped_column(String(16))
    duplicate_of: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    incident_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    config_version: Mapped[str] = mapped_column(String(64))
    last_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    """Event time of the signal's last observation (stale-signal watermark, indexed)."""
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CorrelationState(Base):
    __tablename__ = "correlation_state"

    consumer: Mapped[str] = mapped_column(String(64), primary_key=True)
    config_version: Mapped[str] = mapped_column(String(64))
    config_sha256: Mapped[str] = mapped_column(String(64))
    stats: Mapped[dict[str, Any]] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
