"""ORM models for behavioral detection (Phase 2B, migration 0004, ADR-005).

* ``detection_signals``           — persisted DetectionSignals (schema 1.2). The
  primary key is the deterministic signal id
  (detector | config version | rule | partition | entity | window start), so
  replaying the same observations can never create a duplicate.
* ``detection_checkpoints``       — the detection worker's durable engine state,
  committed in the same transaction as the signals it produced.
* ``detection_late_observations`` — observations that arrived after their
  window was finalized (recorded, never silently dropped).
* ``detectors``                   — metadata of the detector configuration a
  worker actually ran (version, config version and hash, counters).

Signals reference observations by id (``event_ids``) without a foreign key:
observations can be deleted with their analysis run, while the signal remains
as a historical interpretation (the API reports missing evidence as such).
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
    Index,
    Integer,
    String,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from agnobet_api.db import Base

SEVERITIES = ("info", "low", "medium", "high", "critical")
SIGNAL_ORIGINS = ("derived", "lab_simulation")
ENTITY_KINDS = ("host", "host_pair", "host_service", "host_domain")


class DetectionSignalRecord(Base):
    __tablename__ = "detection_signals"
    __table_args__ = (
        CheckConstraint(f"severity IN {SEVERITIES}", name="ck_signal_severity"),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_signal_confidence"),
        CheckConstraint(f"origin IN {SIGNAL_ORIGINS}", name="ck_signal_origin"),
        CheckConstraint(
            "is_synthetic = (origin = 'lab_simulation')", name="ck_signal_synthetic_matches_origin"
        ),
        CheckConstraint(f"entity_kind IN {ENTITY_KINDS}", name="ck_signal_entity_kind"),
        CheckConstraint("window_start < window_end", name="ck_signal_window"),
        CheckConstraint(
            "evidence_count >= cardinality(event_ids)"
            " AND cardinality(event_ids) BETWEEN 1 AND 1000",
            name="ck_signal_evidence",
        ),
        CheckConstraint("review_status = 'unreviewed'", name="ck_signal_review_status"),
        Index("ix_detection_signals_window_end", "window_end"),
        Index("ix_detection_signals_detected_at", "detected_at"),
        Index("ix_detection_signals_detector", "detector_id", "window_end"),
        Index("ix_detection_signals_src_ip", "src_ip"),
        Index("ix_detection_signals_dst_ip", "dst_ip"),  # added in 0005 (correlation)
        Index("ix_detection_signals_event_ids", "event_ids", postgresql_using="gin"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(8))
    detector_id: Mapped[str] = mapped_column(String(64))
    detector_version: Mapped[str] = mapped_column(String(32))
    config_version: Mapped[str] = mapped_column(String(64))
    rule: Mapped[str] = mapped_column(String(64))
    severity: Mapped[str] = mapped_column(String(16))
    confidence: Mapped[float] = mapped_column(Float)
    entity_kind: Mapped[str] = mapped_column(String(16))
    entity_key: Mapped[str] = mapped_column(String(400))
    src_ip: Mapped[IPv4Address | IPv6Address] = mapped_column(INET)
    dst_ip: Mapped[IPv4Address | IPv6Address | None] = mapped_column(INET, nullable=True)
    dst_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    domain: Mapped[str | None] = mapped_column(String(253), nullable=True)
    partition: Mapped[str] = mapped_column(String(80))
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    first_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    event_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))
    evidence_count: Mapped[int] = mapped_column(Integer)
    sensor_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))
    run_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))
    origin: Mapped[str] = mapped_column(String(32))
    is_synthetic: Mapped[bool] = mapped_column(Boolean)
    mitre_techniques: Mapped[list[str]] = mapped_column(ARRAY(String(16)))
    title_en: Mapped[str] = mapped_column(String(200))
    title_tr: Mapped[str] = mapped_column(String(200))
    context: Mapped[dict[str, Any]] = mapped_column(JSONB)
    """BehavioralContext JSON (conditions, metrics, explanations, mappings)."""
    producer: Mapped[str] = mapped_column(String(128))
    producer_version: Mapped[str] = mapped_column(String(64))
    review_status: Mapped[str] = mapped_column(String(16), server_default="unreviewed")
    """No review lifecycle in Phase 2B: signals are never promoted to incidents."""
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DetectionCheckpoint(Base):
    __tablename__ = "detection_checkpoints"

    consumer: Mapped[str] = mapped_column(String(64), primary_key=True)
    state_version: Mapped[int] = mapped_column(Integer)
    config_version: Mapped[str] = mapped_column(String(64))
    state: Mapped[dict[str, Any]] = mapped_column(JSONB)
    stats: Mapped[dict[str, Any]] = mapped_column(JSONB)
    messages_committed: Mapped[int] = mapped_column(BigInteger)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class LateObservation(Base):
    __tablename__ = "detection_late_observations"

    detector_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[UUID] = mapped_column(primary_key=True)
    partition: Mapped[str] = mapped_column(String(80))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str] = mapped_column(String(32))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class DetectorRecord(Base):
    __tablename__ = "detectors"

    detector_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    detector_version: Mapped[str] = mapped_column(String(32))
    config_version: Mapped[str] = mapped_column(String(64))
    config_sha256: Mapped[str] = mapped_column(String(64))
    config: Mapped[dict[str, Any]] = mapped_column(JSONB)
    enabled: Mapped[bool] = mapped_column(Boolean)
    windows_evaluated: Mapped[int] = mapped_column(BigInteger, server_default="0")
    signals_emitted: Mapped[int] = mapped_column(BigInteger, server_default="0")
    late_observations: Mapped[int] = mapped_column(BigInteger, server_default="0")
    entity_overflow: Mapped[int] = mapped_column(BigInteger, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
