"""Bounded durable laboratory inbox (ADR-013). No existing evidence is altered.

Revision ID: 0010
Revises: 0009
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sensor_run_grants",
        sa.Column(
            "run_id",
            sa.Uuid(),
            sa.ForeignKey("analysis_runs.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "sensor_id", sa.Uuid(), sa.ForeignKey("sensors.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("event_budget", sa.Integer(), nullable=False),
        sa.Column("accepted_events", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "event_budget BETWEEN 1 AND 10000 AND accepted_events BETWEEN 0 AND event_budget",
            name="ck_sensor_grant_budget",
        ),
    )
    op.create_index("ix_sensor_run_grants_sensor_id", "sensor_run_grants", ["sensor_id"])
    op.create_table(
        "sensor_batch_receipts",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "sensor_id", sa.Uuid(), sa.ForeignKey("sensors.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column(
            "run_id",
            sa.Uuid(),
            sa.ForeignKey("sensor_run_grants.run_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
        sa.Column("last_published_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("error_code", sa.String(32)),
        sa.Column("delivery_attempts", sa.Integer(), nullable=False),
        sa.Column("events", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending','processed','dead_letter')", name="ck_sensor_receipt_status"
        ),
    )
    op.create_index("ix_sensor_batch_receipts_sensor_id", "sensor_batch_receipts", ["sensor_id"])
    op.create_index("ix_sensor_batch_receipts_status", "sensor_batch_receipts", ["status"])
    op.create_table(
        "sensor_event_keys",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "receipt_id",
            sa.String(64),
            sa.ForeignKey("sensor_batch_receipts.id", ondelete="RESTRICT"),
            nullable=False,
        ),
    )
    op.create_index("ix_sensor_event_keys_receipt_id", "sensor_event_keys", ["receipt_id"])
    op.create_table(
        "sensor_ingestion_counters",
        sa.Column(
            "sensor_id",
            sa.Uuid(),
            sa.ForeignKey("sensors.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_requests", sa.Integer(), nullable=False),
        sa.Column("accepted_batches", sa.Integer(), nullable=False),
        sa.Column("rejected_batches", sa.Integer(), nullable=False),
        sa.Column("last_accepted_at", sa.DateTime(timezone=True)),
        sa.Column("last_rejected_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "window_requests >= 0 AND accepted_batches >= 0 AND rejected_batches >= 0",
            name="ck_sensor_counter_nonnegative",
        ),
    )


def downgrade() -> None:
    connection = op.get_bind()
    for name in (
        "sensor_run_grants",
        "sensor_batch_receipts",
        "sensor_event_keys",
        "sensor_ingestion_counters",
    ):
        if connection.scalar(
            sa.select(sa.select(sa.literal(1)).select_from(sa.table(name)).exists())
        ):
            raise RuntimeError("Refusing to discard sensor admission evidence")
    for name in (
        "sensor_event_keys",
        "sensor_batch_receipts",
        "sensor_ingestion_counters",
        "sensor_run_grants",
    ):
        op.drop_table(name)
