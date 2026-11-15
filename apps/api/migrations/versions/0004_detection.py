"""Behavioral detection: signals, worker checkpoints, late observations, detectors.

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-15

Additive only (ADR-005). Telemetry (0002), security (0003) and audit (0001)
tables are not touched. Downgrade drops only the tables created here.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SEVERITIES = ("info", "low", "medium", "high", "critical")
SIGNAL_ORIGINS = ("derived", "lab_simulation")
ENTITY_KINDS = ("host", "host_pair", "host_service", "host_domain")


def upgrade() -> None:
    op.create_table(
        "detection_signals",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("schema_version", sa.String(8), nullable=False),
        sa.Column("detector_id", sa.String(64), nullable=False),
        sa.Column("detector_version", sa.String(32), nullable=False),
        sa.Column("config_version", sa.String(64), nullable=False),
        sa.Column("rule", sa.String(64), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("entity_kind", sa.String(16), nullable=False),
        sa.Column("entity_key", sa.String(400), nullable=False),
        sa.Column("src_ip", postgresql.INET(), nullable=False),
        sa.Column("dst_ip", postgresql.INET(), nullable=True),
        sa.Column("dst_port", sa.Integer(), nullable=True),
        sa.Column("domain", sa.String(253), nullable=True),
        sa.Column("partition", sa.String(80), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("first_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("event_ids", postgresql.ARRAY(sa.Uuid()), nullable=False),
        sa.Column("evidence_count", sa.Integer(), nullable=False),
        sa.Column("sensor_ids", postgresql.ARRAY(sa.Uuid()), nullable=False),
        sa.Column("run_ids", postgresql.ARRAY(sa.Uuid()), nullable=False),
        sa.Column("origin", sa.String(32), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("mitre_techniques", postgresql.ARRAY(sa.String(16)), nullable=False),
        sa.Column("title_en", sa.String(200), nullable=False),
        sa.Column("title_tr", sa.String(200), nullable=False),
        sa.Column("context", postgresql.JSONB(), nullable=False),
        sa.Column("producer", sa.String(128), nullable=False),
        sa.Column("producer_version", sa.String(64), nullable=False),
        sa.Column("review_status", sa.String(16), server_default="unreviewed", nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(f"severity IN {SEVERITIES}", name="ck_signal_severity"),
        sa.CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_signal_confidence"),
        sa.CheckConstraint(f"origin IN {SIGNAL_ORIGINS}", name="ck_signal_origin"),
        sa.CheckConstraint(
            "is_synthetic = (origin = 'lab_simulation')", name="ck_signal_synthetic_matches_origin"
        ),
        sa.CheckConstraint(f"entity_kind IN {ENTITY_KINDS}", name="ck_signal_entity_kind"),
        sa.CheckConstraint("window_start < window_end", name="ck_signal_window"),
        sa.CheckConstraint(
            "evidence_count >= cardinality(event_ids) AND cardinality(event_ids) BETWEEN 1 AND 1000",
            name="ck_signal_evidence",
        ),
        sa.CheckConstraint("review_status = 'unreviewed'", name="ck_signal_review_status"),
    )
    op.create_index("ix_detection_signals_window_end", "detection_signals", ["window_end"])
    op.create_index("ix_detection_signals_detected_at", "detection_signals", ["detected_at"])
    op.create_index(
        "ix_detection_signals_detector", "detection_signals", ["detector_id", "window_end"]
    )
    op.create_index("ix_detection_signals_src_ip", "detection_signals", ["src_ip"])

    op.create_table(
        "detection_checkpoints",
        sa.Column("consumer", sa.String(64), primary_key=True),
        sa.Column("state_version", sa.Integer(), nullable=False),
        sa.Column("config_version", sa.String(64), nullable=False),
        sa.Column("state", postgresql.JSONB(), nullable=False),
        sa.Column("stats", postgresql.JSONB(), nullable=False),
        sa.Column("messages_committed", sa.BigInteger(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "detection_late_observations",
        sa.Column("detector_id", sa.String(64), primary_key=True),
        sa.Column("event_id", sa.Uuid(), primary_key=True),
        sa.Column("partition", sa.String(80), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(32), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "detectors",
        sa.Column("detector_id", sa.String(64), primary_key=True),
        sa.Column("detector_version", sa.String(32), nullable=False),
        sa.Column("config_version", sa.String(64), nullable=False),
        sa.Column("config_sha256", sa.String(64), nullable=False),
        sa.Column("config", postgresql.JSONB(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("windows_evaluated", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("signals_emitted", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("late_observations", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("entity_overflow", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("detectors")
    op.drop_table("detection_late_observations")
    op.drop_table("detection_checkpoints")
    op.drop_index("ix_detection_signals_src_ip", table_name="detection_signals")
    op.drop_index("ix_detection_signals_detector", table_name="detection_signals")
    op.drop_index("ix_detection_signals_detected_at", table_name="detection_signals")
    op.drop_index("ix_detection_signals_window_end", table_name="detection_signals")
    op.drop_table("detection_signals")
