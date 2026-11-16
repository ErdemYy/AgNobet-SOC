"""Machine learning: model registry, evaluations, inferences, drift, host anomalies (Phase 3B, ADR-008).

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-15

Additive only. ``ml_model_events`` is append-only (trigger). No raw packet
data is stored: inference rows keep the contract feature vector and a
reference to the observation.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MODEL_STATUS = ("experimental", "validated", "active", "retired", "failed")
KINDS = ("classifier", "anomaly")
OUTCOMES = ("scored", "abstained", "error")
DRIFT_STATUS = ("stable", "warning", "alert", "insufficient_data")
HOST_STATUS = ("scored", "insufficient_baseline", "excluded_shared")


def upgrade() -> None:
    op.create_table(
        "ml_models",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("status_reason", sa.String(500), nullable=True),
        sa.Column("research_only", sa.Boolean(), nullable=False),
        sa.Column("feature_schema", sa.String(64), nullable=False),
        sa.Column("dataset", postgresql.JSONB(), nullable=False),
        sa.Column("dataset_sha256", sa.String(64), nullable=False),
        sa.Column("config_version", sa.String(64), nullable=False),
        sa.Column("config_sha256", sa.String(64), nullable=False),
        sa.Column("artifact_sha256", sa.String(64), nullable=False),
        sa.Column("artifact_files", postgresql.JSONB(), nullable=False),
        sa.Column("trained_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("summary", postgresql.JSONB(), nullable=False),
        sa.Column("calibration", postgresql.JSONB(), nullable=False),
        sa.Column("thresholds", postgresql.JSONB(), nullable=False),
        sa.Column("parity", postgresql.JSONB(), nullable=False),
        sa.Column("gates", postgresql.JSONB(), nullable=False),
        sa.Column("explanations", postgresql.JSONB(), nullable=False),
        sa.Column("runtime_evaluation", postgresql.JSONB(), nullable=True),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "activated_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version_lock", sa.Integer(), nullable=False),
        sa.CheckConstraint(f"status IN {MODEL_STATUS}", name="ck_ml_model_status"),
        sa.CheckConstraint(f"kind IN {KINDS}", name="ck_ml_model_kind"),
        sa.CheckConstraint(
            "status <> 'active' OR (activated_at IS NOT NULL AND NOT research_only)",
            name="ck_ml_model_active",
        ),
    )
    op.create_index(
        "uq_ml_models_one_active",
        "ml_models",
        ["kind"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )

    op.create_table(
        "ml_model_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "model_id", sa.String(64), sa.ForeignKey("ml_models.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_type", sa.String(16), nullable=False),
        sa.Column("actor_id", sa.String(128), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("from_status", sa.String(16), nullable=True),
        sa.Column("to_status", sa.String(16), nullable=True),
        sa.Column("details", postgresql.JSONB(), nullable=False),
    )
    op.create_index("ix_ml_model_events_model", "ml_model_events", ["model_id", "occurred_at"])
    op.execute(
        "CREATE FUNCTION ml_model_events_block_mutation() RETURNS trigger AS $$ "
        "BEGIN RAISE EXCEPTION 'ml_model_events is append-only'; END; $$ LANGUAGE plpgsql;"
    )
    op.execute(
        "CREATE TRIGGER ml_model_events_append_only BEFORE UPDATE OR DELETE ON ml_model_events "
        "FOR EACH ROW EXECUTE FUNCTION ml_model_events_block_mutation();"
    )

    op.create_table(
        "ml_evaluations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "model_id", sa.String(64), sa.ForeignKey("ml_models.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("split", sa.String(32), nullable=False),
        sa.Column("rows", sa.Integer(), nullable=False),
        sa.Column("metrics", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("model_id", "split", name="uq_ml_evaluation_split"),
    )

    op.create_table(
        "ml_inferences",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "model_id", sa.String(64), sa.ForeignKey("ml_models.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "observation_id",
            sa.Uuid(),
            sa.ForeignKey("network_observations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("sensor_id", sa.Uuid(), nullable=False),
        sa.Column("origin", sa.String(32), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("src_ip", postgresql.INET(), nullable=False),
        sa.Column("dst_ip", postgresql.INET(), nullable=False),
        sa.Column("dst_port", sa.Integer(), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("inferred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("reason", sa.String(64), nullable=True),
        sa.Column("raw_score", sa.Float(), nullable=True),
        sa.Column("probability", sa.Float(), nullable=True),
        sa.Column("calibrated", sa.Boolean(), nullable=False),
        sa.Column("above_threshold", sa.Boolean(), nullable=True),
        sa.Column("research_only", sa.Boolean(), nullable=False),
        sa.Column("missing_features", postgresql.ARRAY(sa.String(32)), nullable=False),
        sa.Column("ood_features", postgresql.ARRAY(sa.String(32)), nullable=False),
        sa.Column("features", postgresql.JSONB(), nullable=False),
        sa.Column("explanation", postgresql.JSONB(), nullable=True),
        sa.Column("explanation_status", sa.String(16), nullable=False),
        sa.Column("feature_schema", sa.String(64), nullable=False),
        sa.Column("model_artifact_sha256", sa.String(64), nullable=False),
        sa.UniqueConstraint("model_id", "observation_id", name="uq_ml_inference"),
        sa.CheckConstraint(f"outcome IN {OUTCOMES}", name="ck_ml_inference_outcome"),
        sa.CheckConstraint(
            "(outcome = 'scored') = (raw_score IS NOT NULL)", name="ck_ml_inference_scored"
        ),
        sa.CheckConstraint(
            "probability IS NULL OR probability BETWEEN 0 AND 1", name="ck_ml_inference_prob"
        ),
        sa.CheckConstraint("is_synthetic = (origin = 'lab_simulation')", name="ck_ml_inference_synth"),
    )
    op.create_index("ix_ml_inferences_model_time", "ml_inferences", ["model_id", "observed_at", "id"])
    op.create_index("ix_ml_inferences_observation", "ml_inferences", ["observation_id"])

    op.create_table(
        "ml_drift",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "model_id", sa.String(64), sa.ForeignKey("ml_models.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("origin", sa.String(32), nullable=False),
        sa.Column("rows", sa.Integer(), nullable=False),
        sa.Column("metric", sa.String(32), nullable=False),
        sa.Column("feature", sa.String(32), nullable=True),
        sa.Column("value", sa.Float(), nullable=True),
        sa.Column("warn", sa.Float(), nullable=True),
        sa.Column("alert", sa.Float(), nullable=True),
        sa.Column("status", sa.String(24), nullable=False),
        sa.CheckConstraint(f"status IN {DRIFT_STATUS}", name="ck_ml_drift_status"),
    )
    op.create_index("ix_ml_drift_model", "ml_drift", ["model_id", "computed_at"])

    op.create_table(
        "ml_host_windows",
        sa.Column("scope", sa.String(80), primary_key=True),
        sa.Column("host", postgresql.INET(), primary_key=True),
        sa.Column("window_start", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("observations", sa.Integer(), nullable=False),
        sa.Column("features", postgresql.JSONB(), nullable=False),
        sa.Column("anomalous", sa.Boolean(), nullable=False),
        sa.Column("origin", sa.String(32), nullable=False),
        sa.Column("sensor_ids", postgresql.ARRAY(sa.Uuid()), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "ml_host_anomalies",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("scope", sa.String(80), nullable=False),
        sa.Column("host", postgresql.INET(), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("method", sa.String(32), nullable=False),
        sa.Column("config_version", sa.String(64), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("anomalous", sa.Boolean(), nullable=False),
        sa.Column("history_windows", sa.Integer(), nullable=False),
        sa.Column("deviations", postgresql.JSONB(), nullable=False),
        sa.Column("origin", sa.String(32), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("sensor_ids", postgresql.ARRAY(sa.Uuid()), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("scope", "host", "window_start", "method", name="uq_ml_host_anomaly"),
        sa.CheckConstraint(f"status IN {HOST_STATUS}", name="ck_ml_host_status"),
        sa.CheckConstraint("is_synthetic = (origin = 'lab_simulation')", name="ck_ml_host_synth"),
    )
    op.create_index("ix_ml_host_anomalies_time", "ml_host_anomalies", ["window_start", "id"])


def downgrade() -> None:
    op.drop_index("ix_ml_host_anomalies_time", table_name="ml_host_anomalies")
    op.drop_table("ml_host_anomalies")
    op.drop_table("ml_host_windows")
    op.drop_index("ix_ml_drift_model", table_name="ml_drift")
    op.drop_table("ml_drift")
    op.drop_index("ix_ml_inferences_observation", table_name="ml_inferences")
    op.drop_index("ix_ml_inferences_model_time", table_name="ml_inferences")
    op.drop_table("ml_inferences")
    op.drop_table("ml_evaluations")
    op.execute("DROP TRIGGER IF EXISTS ml_model_events_append_only ON ml_model_events")
    op.execute("DROP FUNCTION IF EXISTS ml_model_events_block_mutation()")
    op.drop_index("ix_ml_model_events_model", table_name="ml_model_events")
    op.drop_table("ml_model_events")
    op.drop_index("uq_ml_models_one_active", table_name="ml_models")
    op.drop_table("ml_models")
