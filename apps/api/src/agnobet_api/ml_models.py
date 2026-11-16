"""ORM models for machine learning (Phase 3B, migration 0007, ADR-008).

* ``ml_models``         — registry: provenance (dataset/config/artifact
  checksums), gates, parity, calibration, thresholds. ``active`` requires an
  explicit admin action and is impossible while ``research_only`` (DB check);
  at most one active model per kind.
* ``ml_model_events``   — append-only history of registration, gate results
  and (de)activation.
* ``ml_evaluations``    — metrics per split (valid / calib / test / …).
* ``ml_inferences``     — one row per (model, observation): outcome
  (scored / abstained / error), raw score, calibrated probability, explanation.
  Research-only rows never become signals.
* ``ml_drift``          — drift and health measurements per inference window.
* ``ml_host_windows`` / ``ml_host_anomalies`` — host behaviour windows and
  baseline deviations (anomaly ≠ malicious).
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
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from agnobet_api.db import Base

MODEL_STATUS = ("experimental", "validated", "active", "retired", "failed")
KINDS = ("classifier", "anomaly")
OUTCOMES = ("scored", "abstained", "error")
DRIFT_STATUS = ("stable", "warning", "alert", "insufficient_data")
HOST_STATUS = ("scored", "insufficient_baseline", "excluded_shared")


class MLModel(Base):
    __tablename__ = "ml_models"
    __table_args__ = (
        CheckConstraint(f"status IN {MODEL_STATUS}", name="ck_ml_model_status"),
        CheckConstraint(f"kind IN {KINDS}", name="ck_ml_model_kind"),
        CheckConstraint(
            "status <> 'active' OR (activated_at IS NOT NULL AND NOT research_only)",
            name="ck_ml_model_active",
        ),
        Index(
            "uq_ml_models_one_active",
            "kind",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(128))
    version: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16))
    status_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    research_only: Mapped[bool] = mapped_column(Boolean)
    feature_schema: Mapped[str] = mapped_column(String(64))
    dataset: Mapped[dict[str, Any]] = mapped_column(JSONB)
    dataset_sha256: Mapped[str] = mapped_column(String(64))
    config_version: Mapped[str] = mapped_column(String(64))
    config_sha256: Mapped[str] = mapped_column(String(64))
    artifact_sha256: Mapped[str] = mapped_column(String(64))
    artifact_files: Mapped[dict[str, Any]] = mapped_column(JSONB)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB)
    calibration: Mapped[dict[str, Any]] = mapped_column(JSONB)
    thresholds: Mapped[dict[str, Any]] = mapped_column(JSONB)
    parity: Mapped[dict[str, Any]] = mapped_column(JSONB)
    gates: Mapped[dict[str, Any]] = mapped_column(JSONB)
    explanations: Mapped[dict[str, Any]] = mapped_column(JSONB)
    runtime_evaluation: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    activated_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    version_lock: Mapped[int] = mapped_column(Integer)


class MLModelEvent(Base):
    __tablename__ = "ml_model_events"
    __table_args__ = (Index("ix_ml_model_events_model", "model_id", "occurred_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    model_id: Mapped[str] = mapped_column(ForeignKey("ml_models.id", ondelete="RESTRICT"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actor_type: Mapped[str] = mapped_column(String(16))
    actor_id: Mapped[str] = mapped_column(String(128))
    action: Mapped[str] = mapped_column(String(32))
    from_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB)


class MLEvaluation(Base):
    __tablename__ = "ml_evaluations"
    __table_args__ = (UniqueConstraint("model_id", "split", name="uq_ml_evaluation_split"),)

    id: Mapped[UUID] = mapped_column(primary_key=True)
    model_id: Mapped[str] = mapped_column(ForeignKey("ml_models.id", ondelete="CASCADE"))
    split: Mapped[str] = mapped_column(String(32))
    rows: Mapped[int] = mapped_column(Integer)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class MLInference(Base):
    __tablename__ = "ml_inferences"
    __table_args__ = (
        UniqueConstraint("model_id", "observation_id", name="uq_ml_inference"),
        CheckConstraint(f"outcome IN {OUTCOMES}", name="ck_ml_inference_outcome"),
        CheckConstraint(
            "(outcome = 'scored') = (raw_score IS NOT NULL)", name="ck_ml_inference_scored"
        ),
        CheckConstraint(
            "probability IS NULL OR probability BETWEEN 0 AND 1", name="ck_ml_inference_prob"
        ),
        CheckConstraint("is_synthetic = (origin = 'lab_simulation')", name="ck_ml_inference_synth"),
        Index("ix_ml_inferences_model_time", "model_id", "observed_at", "id"),
        Index("ix_ml_inferences_observation", "observation_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    model_id: Mapped[str] = mapped_column(ForeignKey("ml_models.id", ondelete="CASCADE"))
    observation_id: Mapped[UUID] = mapped_column(
        ForeignKey("network_observations.id", ondelete="CASCADE")
    )
    run_id: Mapped[UUID] = mapped_column(Uuid)
    sensor_id: Mapped[UUID] = mapped_column(Uuid)
    origin: Mapped[str] = mapped_column(String(32))
    is_synthetic: Mapped[bool] = mapped_column(Boolean)
    src_ip: Mapped[IPv4Address | IPv6Address] = mapped_column(INET)
    dst_ip: Mapped[IPv4Address | IPv6Address] = mapped_column(INET)
    dst_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    inferred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    outcome: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    raw_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    calibrated: Mapped[bool] = mapped_column(Boolean)
    above_threshold: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    research_only: Mapped[bool] = mapped_column(Boolean)
    missing_features: Mapped[list[str]] = mapped_column(ARRAY(String(32)))
    ood_features: Mapped[list[str]] = mapped_column(ARRAY(String(32)))
    features: Mapped[dict[str, Any]] = mapped_column(JSONB)
    explanation: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    explanation_status: Mapped[str] = mapped_column(String(16))
    feature_schema: Mapped[str] = mapped_column(String(64))
    model_artifact_sha256: Mapped[str] = mapped_column(String(64))


class MLDrift(Base):
    __tablename__ = "ml_drift"
    __table_args__ = (
        CheckConstraint(f"status IN {DRIFT_STATUS}", name="ck_ml_drift_status"),
        Index("ix_ml_drift_model", "model_id", "computed_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    model_id: Mapped[str] = mapped_column(ForeignKey("ml_models.id", ondelete="CASCADE"))
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    origin: Mapped[str] = mapped_column(String(32))
    rows: Mapped[int] = mapped_column(Integer)
    metric: Mapped[str] = mapped_column(String(32))
    feature: Mapped[str | None] = mapped_column(String(32), nullable=True)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    warn: Mapped[float | None] = mapped_column(Float, nullable=True)
    alert: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(24))


class MLHostWindow(Base):
    __tablename__ = "ml_host_windows"

    scope: Mapped[str] = mapped_column(String(80), primary_key=True)
    host: Mapped[IPv4Address | IPv6Address] = mapped_column(INET, primary_key=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    observations: Mapped[int] = mapped_column(Integer)
    features: Mapped[dict[str, Any]] = mapped_column(JSONB)
    anomalous: Mapped[bool] = mapped_column(Boolean)
    origin: Mapped[str] = mapped_column(String(32))
    sensor_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class MLHostAnomaly(Base):
    __tablename__ = "ml_host_anomalies"
    __table_args__ = (
        UniqueConstraint("scope", "host", "window_start", "method", name="uq_ml_host_anomaly"),
        CheckConstraint(f"status IN {HOST_STATUS}", name="ck_ml_host_status"),
        CheckConstraint("is_synthetic = (origin = 'lab_simulation')", name="ck_ml_host_synth"),
        Index("ix_ml_host_anomalies_time", "window_start", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    scope: Mapped[str] = mapped_column(String(80))
    host: Mapped[IPv4Address | IPv6Address] = mapped_column(INET)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    method: Mapped[str] = mapped_column(String(32))
    config_version: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(24))
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    anomalous: Mapped[bool] = mapped_column(Boolean)
    history_windows: Mapped[int] = mapped_column(Integer)
    deviations: Mapped[dict[str, Any]] = mapped_column(JSONB)
    origin: Mapped[str] = mapped_column(String(32))
    is_synthetic: Mapped[bool] = mapped_column(Boolean)
    sensor_ids: Mapped[list[UUID]] = mapped_column(ARRAY(Uuid))
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
