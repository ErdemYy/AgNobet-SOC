"""Telemetry: analysis runs, network observations, ingestion failures.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-14

Does not touch audit_events or its append-only trigger (0001).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "analysis_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("classification", sa.String(32), nullable=False),
        sa.Column("origin", sa.String(32), nullable=False),
        sa.Column("pcap_name", sa.String(128), nullable=False),
        sa.Column("pcap_sha256", sa.String(64), nullable=False),
        sa.Column("pcap_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("pcap_format", sa.String(8), nullable=False),
        sa.Column("packet_count", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("analyzed_at", sa.DateTime(timezone=True)),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("persisted_at", sa.DateTime(timezone=True)),
        sa.Column("suricata_version", sa.String(64)),
        sa.Column("zeek_version", sa.String(64)),
        sa.Column("suricata_status", sa.String(16)),
        sa.Column("zeek_status", sa.String(16)),
        sa.Column("suricata_exit_code", sa.Integer()),
        sa.Column("zeek_exit_code", sa.Integer()),
        sa.Column("ruleset", sa.String(128)),
        sa.Column("engine_records", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("normalization", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("expected_events", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("published_events", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_code", sa.String(64)),
        sa.CheckConstraint(
            "status IN ('running', 'failed', 'published', 'persisted')", name="ck_runs_status"
        ),
        sa.CheckConstraint(
            "classification IN ('lab_fixture', 'authorized_capture')",
            name="ck_runs_classification",
        ),
        sa.CheckConstraint("origin IN ('lab_simulation','pcap_replay')", name="ck_runs_origin"),
        sa.CheckConstraint("pcap_sha256 ~ '^[a-f0-9]{64}$'", name="ck_runs_sha256"),
        sa.CheckConstraint("packet_count > 0 AND pcap_size_bytes > 0", name="ck_runs_sizes"),
    )
    op.create_index("ix_analysis_runs_pcap_sha256", "analysis_runs", ["pcap_sha256"])
    op.create_index("ix_analysis_runs_started_at", "analysis_runs", ["started_at"])

    op.create_table(
        "network_observations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "run_id",
            sa.Uuid(),
            sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("schema_version", sa.String(8), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("engine", sa.String(16), nullable=False),
        sa.Column("engine_version", sa.String(64), nullable=False),
        sa.Column("engine_event_type", sa.String(64), nullable=False),
        sa.Column("engine_record_id", sa.String(128)),
        sa.Column("log_file", sa.String(64), nullable=False),
        sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column("record_sha256", sa.String(64), nullable=False),
        sa.Column("ruleset", sa.String(128)),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "persisted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("sensor_id", sa.Uuid(), nullable=False),
        sa.Column("origin", sa.String(32), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("producer", sa.String(128), nullable=False),
        sa.Column("producer_version", sa.String(200)),
        sa.Column("src_ip", postgresql.INET(), nullable=False),
        sa.Column("dst_ip", postgresql.INET(), nullable=False),
        sa.Column("src_port", sa.Integer()),
        sa.Column("dst_port", sa.Integer()),
        sa.Column("transport", sa.String(8), nullable=False),
        sa.Column("app_protocol", sa.String(64)),
        sa.Column("community_id", sa.String(64)),
        sa.Column("attributes", postgresql.JSONB(), nullable=False),
        sa.UniqueConstraint("run_id", "engine", "log_file", "record_sha256", name="uq_obs_source"),
        sa.CheckConstraint("src_port IS NULL OR src_port BETWEEN 0 AND 65535", name="ck_obs_sport"),
        sa.CheckConstraint("dst_port IS NULL OR dst_port BETWEEN 0 AND 65535", name="ck_obs_dport"),
        sa.CheckConstraint("engine IN ('suricata','zeek')", name="ck_obs_engine"),
        sa.CheckConstraint("transport IN ('tcp','udp','icmp','other')", name="ck_obs_transport"),
        sa.CheckConstraint("line_number >= 1", name="ck_obs_line"),
        sa.CheckConstraint("record_sha256 ~ '^[a-f0-9]{64}$'", name="ck_obs_sha256"),
        sa.CheckConstraint("is_synthetic = (origin = 'lab_simulation')", name="ck_obs_synthetic"),
    )
    for name, cols in [
        ("ix_obs_observed_id", ["observed_at", "id"]),
        ("ix_obs_engine_observed", ["engine", "observed_at"]),
        ("ix_obs_run", ["run_id"]),
        ("ix_obs_kind", ["kind"]),
        ("ix_obs_app_protocol", ["app_protocol"]),
        ("ix_obs_src_ip", ["src_ip"]),
        ("ix_obs_dst_ip", ["dst_ip"]),
        ("ix_obs_community_id", ["community_id"]),
    ]:
        op.create_index(name, "network_observations", cols)

    op.create_table(
        "ingestion_failures",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("stage", sa.String(16), nullable=False),
        sa.Column("error_code", sa.String(64), nullable=False),
        sa.Column("stream_message_id", sa.String(64)),
        sa.Column("run_id", sa.Uuid()),
        sa.Column("event_id", sa.Uuid()),
        sa.Column("record_sha256", sa.String(64)),
        sa.Column("delivery_count", sa.Integer()),
        sa.CheckConstraint(
            "stage IN ('decode','validate','persist','retry')", name="ck_fail_stage"
        ),
        sa.UniqueConstraint("stream_message_id", "stage", name="uq_fail_msg_stage"),
    )
    op.create_index("ix_ingestion_failures_occurred_at", "ingestion_failures", ["occurred_at"])


def downgrade() -> None:
    op.drop_table("ingestion_failures")
    op.drop_table("network_observations")
    op.drop_table("analysis_runs")
