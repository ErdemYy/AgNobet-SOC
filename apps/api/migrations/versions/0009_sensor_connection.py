"""Authenticated credential evidence and heartbeat (ADR-013).

Revision ID: 0009
Revises: 0008
No existing observation, audit or enrollment values are changed.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("sensor_credentials", sa.Column("authenticated_at", sa.DateTime(timezone=True)))
    op.create_table(
        "sensor_heartbeats",
        sa.Column(
            "sensor_id",
            sa.Uuid(),
            sa.ForeignKey("sensors.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column(
            "credential_id",
            sa.Uuid(),
            sa.ForeignKey("sensor_credentials.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("sequence >= 0", name="ck_sensor_heartbeat_sequence"),
    )


def downgrade() -> None:
    connection = op.get_bind()
    if connection.scalar(
        sa.text(
            "SELECT EXISTS(SELECT 1 FROM sensor_heartbeats) "
            "OR EXISTS(SELECT 1 FROM sensor_credentials WHERE authenticated_at IS NOT NULL)"
        )
    ):
        raise RuntimeError("Refusing to discard authenticated sensor evidence")
    op.drop_table("sensor_heartbeats")
    op.drop_column("sensor_credentials", "authenticated_at")
