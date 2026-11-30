"""Index exact observation membership and overlap for analyst queries."""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

INDEX = "ix_detection_signals_event_ids"


def upgrade() -> None:
    op.create_index(INDEX, "detection_signals", ["event_ids"], postgresql_using="gin")


def downgrade() -> None:
    op.drop_index(INDEX, table_name="detection_signals")
