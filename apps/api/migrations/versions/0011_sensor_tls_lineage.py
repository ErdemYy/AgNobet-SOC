"""Preserve actual TLS expiry and the accepting credential across rotation.

Revision ID: 0011
Revises: 0010
NULL means unknown for older prepared metadata, never inferred authenticity.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "sensor_credentials", sa.Column("certificate_expires_at", sa.DateTime(timezone=True))
    )
    op.add_column("sensor_batch_receipts", sa.Column("credential_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_sensor_receipt_credential",
        "sensor_batch_receipts",
        "sensor_credentials",
        ["credential_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS(SELECT 1 FROM sensor_batch_receipts WHERE credential_id IS NOT NULL) "
            "OR EXISTS(SELECT 1 FROM sensor_credentials WHERE certificate_expires_at IS NOT NULL)"
        )
    ):
        raise RuntimeError("Refusing to discard TLS lineage evidence")
    op.drop_constraint("fk_sensor_receipt_credential", "sensor_batch_receipts", type_="foreignkey")
    op.drop_column("sensor_batch_receipts", "credential_id")
    op.drop_column("sensor_credentials", "certificate_expires_at")
