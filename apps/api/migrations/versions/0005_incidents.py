"""Incident correlation and case management (Phase 2C, ADR-006).

Revision ID: 0005
Revises: 0004
Create Date: 2026-11-15

Additive only. Earlier tables are not altered. ``incident_history`` and
``incident_notes`` are append-only (blocked by triggers, like
``audit_events``). Downgrade drops only what is created here.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SEVERITIES = ("info", "low", "medium", "high", "critical")
STATUSES = ("new", "triaged", "investigating", "resolved", "closed")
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


def _append_only(table: str) -> None:
    op.execute(
        f"""
        CREATE FUNCTION {table}_block_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION '{table} is append-only';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        f"""
        CREATE TRIGGER {table}_append_only
        BEFORE UPDATE OR DELETE ON {table}
        FOR EACH ROW EXECUTE FUNCTION {table}_block_mutation();
        """
    )


def upgrade() -> None:
    op.create_table(
        "incidents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("schema_version", sa.String(8), nullable=False),
        sa.Column("correlation_key", sa.String(64), nullable=False, unique=True),
        sa.Column("rule_id", sa.String(64), nullable=False),
        sa.Column("rule_version", sa.String(32), nullable=False),
        sa.Column("config_version", sa.String(64), nullable=False),
        sa.Column("rules", postgresql.ARRAY(sa.String(64)), nullable=False),
        sa.Column("detectors", postgresql.ARRAY(sa.String(64)), nullable=False),
        sa.Column("title_en", sa.String(200), nullable=False),
        sa.Column("title_tr", sa.String(200), nullable=False),
        sa.Column("summary_en", sa.String(4000), nullable=False),
        sa.Column("summary_tr", sa.String(4000), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("computed_severity", sa.String(16), nullable=False),
        sa.Column("severity_override", sa.String(16), nullable=True),
        sa.Column("risk_score", sa.Float(), nullable=False),
        sa.Column("evidence_strength", sa.Float(), nullable=False),
        sa.Column("score_breakdown", postgresql.JSONB(), nullable=False),
        sa.Column("anchor_ip", postgresql.INET(), nullable=False),
        sa.Column("scope_domain", sa.String(80), nullable=False),
        sa.Column("origin", sa.String(32), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("sensor_ids", postgresql.ARRAY(sa.Uuid()), nullable=False),
        sa.Column("run_ids", postgresql.ARRAY(sa.Uuid()), nullable=False),
        sa.Column("mitre_techniques", postgresql.ARRAY(sa.String(16)), nullable=False),
        sa.Column("signal_count", sa.Integer(), nullable=False),
        sa.Column("first_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "assignee_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column("disposition", sa.String(32), nullable=True),
        sa.Column("disposition_by", sa.Uuid(), nullable=True),
        sa.Column("disposition_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closure_reason", sa.String(1000), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "related_incident_id",
            sa.Uuid(),
            sa.ForeignKey("incidents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.CheckConstraint(f"status IN {STATUSES}", name="ck_incident_status"),
        sa.CheckConstraint(f"severity IN {SEVERITIES}", name="ck_incident_severity"),
        sa.CheckConstraint(f"computed_severity IN {SEVERITIES}", name="ck_incident_computed"),
        sa.CheckConstraint(
            f"severity_override IS NULL OR severity_override IN {SEVERITIES}",
            name="ck_incident_override",
        ),
        sa.CheckConstraint(
            "severity = coalesce(severity_override, computed_severity)",
            name="ck_incident_effective_severity",
        ),
        sa.CheckConstraint(
            f"disposition IS NULL OR disposition IN {DISPOSITIONS}", name="ck_incident_disposition"
        ),
        sa.CheckConstraint(
            "(disposition IS NULL) = (disposition_by IS NULL)", name="ck_incident_disposition_by"
        ),
        sa.CheckConstraint(
            "status NOT IN ('resolved','closed') OR disposition IS NOT NULL",
            name="ck_incident_resolved_disposition",
        ),
        sa.CheckConstraint(
            "status <> 'closed' OR closure_reason IS NOT NULL", name="ck_incident_closure"
        ),
        sa.CheckConstraint("risk_score >= 0 AND risk_score <= 100", name="ck_incident_score"),
        sa.CheckConstraint(
            "evidence_strength >= 0 AND evidence_strength <= 1", name="ck_incident_strength"
        ),
        sa.CheckConstraint(f"origin IN {ORIGINS}", name="ck_incident_origin"),
        sa.CheckConstraint(
            "is_synthetic = (origin = 'lab_simulation')", name="ck_incident_synthetic"
        ),
        sa.CheckConstraint("signal_count >= 2", name="ck_incident_basis"),
        sa.CheckConstraint("first_observed_at <= last_observed_at", name="ck_incident_times"),
        sa.CheckConstraint("version >= 1", name="ck_incident_version"),
    )
    op.create_index("ix_incidents_last_observed", "incidents", ["last_observed_at", "id"])
    op.create_index("ix_incidents_status", "incidents", ["status"])
    op.create_index("ix_incidents_assignee", "incidents", ["assignee_id"])
    op.create_index("ix_incidents_anchor", "incidents", ["scope_domain", "anchor_ip"])

    op.create_table(
        "incident_signals",
        sa.Column(
            "incident_id",
            sa.Uuid(),
            sa.ForeignKey("incidents.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "signal_id",
            sa.Uuid(),
            sa.ForeignKey("detection_signals.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("rule_id", sa.String(64), nullable=True),
        sa.Column("relation", sa.String(64), nullable=True),
        sa.Column("partner_signal_id", sa.Uuid(), nullable=True),
        sa.Column("duplicate_of", sa.Uuid(), nullable=True),
        sa.Column("independence", sa.Float(), nullable=False),
        sa.Column("attached_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"role IN {ROLES}", name="ck_incident_signal_role"),
        sa.CheckConstraint(
            "independence >= 0 AND independence <= 1", name="ck_incident_signal_independence"
        ),
        sa.CheckConstraint(
            "(role = 'duplicate') = (duplicate_of IS NOT NULL)", name="ck_incident_signal_dup"
        ),
    )
    op.create_index("ix_incident_signals_signal", "incident_signals", ["signal_id"])

    op.create_table(
        "incident_entities",
        sa.Column(
            "incident_id",
            sa.Uuid(),
            sa.ForeignKey("incidents.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("kind", sa.String(8), primary_key=True),
        sa.Column("value", sa.String(253), primary_key=True),
        sa.Column("role", sa.String(16), primary_key=True),
        sa.CheckConstraint("kind IN ('ip','domain')", name="ck_incident_entity_kind"),
        sa.CheckConstraint(f"role IN {ENTITY_ROLES}", name="ck_incident_entity_role"),
    )
    op.create_index("ix_incident_entities_value", "incident_entities", ["value"])

    op.create_table(
        "incident_history",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "incident_id",
            sa.Uuid(),
            sa.ForeignKey("incidents.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_type", sa.String(16), nullable=False),
        sa.Column("actor_id", sa.String(128), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("from_status", sa.String(16), nullable=True),
        sa.Column("to_status", sa.String(16), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("request_id", sa.String(128), nullable=True),
        sa.Column("details", postgresql.JSONB(), nullable=False),
        sa.CheckConstraint(f"actor_type IN {ACTOR_TYPES}", name="ck_incident_history_actor"),
    )
    op.create_index(
        "ix_incident_history_incident", "incident_history", ["incident_id", "occurred_at", "id"]
    )
    op.create_index("ix_incident_history_occurred", "incident_history", ["occurred_at"])
    _append_only("incident_history")

    op.create_table(
        "incident_notes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "incident_id",
            sa.Uuid(),
            sa.ForeignKey("incidents.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "author_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("body", sa.String(4000), nullable=False),
        sa.Column("client_request_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("incident_id", "client_request_id", name="uq_incident_note_request"),
        sa.CheckConstraint("length(body) BETWEEN 1 AND 4000", name="ck_incident_note_body"),
    )
    op.create_index("ix_incident_notes_incident", "incident_notes", ["incident_id", "created_at"])
    _append_only("incident_notes")

    op.create_table(
        "correlation_processed",
        sa.Column(
            "signal_id",
            sa.Uuid(),
            sa.ForeignKey("detection_signals.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("scope_domain", sa.String(80), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("duplicate_of", sa.Uuid(), nullable=True),
        sa.Column("incident_id", sa.Uuid(), nullable=True),
        sa.Column("config_version", sa.String(64), nullable=False),
        sa.Column("last_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"outcome IN {OUTCOMES}", name="ck_correlation_outcome"),
    )
    op.create_index(
        "ix_correlation_fingerprint", "correlation_processed", ["scope_domain", "fingerprint"]
    )
    op.create_index(
        "ix_correlation_scope_time", "correlation_processed", ["scope_domain", "last_observed_at"]
    )
    # Additive index on a Phase 2B table: partner lookup by destination
    # (target-becomes-source and scan-target relations).
    op.create_index("ix_detection_signals_dst_ip", "detection_signals", ["dst_ip"])

    op.create_table(
        "correlation_state",
        sa.Column("consumer", sa.String(64), primary_key=True),
        sa.Column("config_version", sa.String(64), nullable=False),
        sa.Column("config_sha256", sa.String(64), nullable=False),
        sa.Column("stats", postgresql.JSONB(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("correlation_state")
    op.drop_index("ix_detection_signals_dst_ip", table_name="detection_signals")
    op.drop_index("ix_correlation_scope_time", table_name="correlation_processed")
    op.drop_index("ix_correlation_fingerprint", table_name="correlation_processed")
    op.drop_table("correlation_processed")
    for table in ("incident_notes", "incident_history"):
        op.execute(f"DROP TRIGGER IF EXISTS {table}_append_only ON {table}")
        op.execute(f"DROP FUNCTION IF EXISTS {table}_block_mutation()")
    op.drop_index("ix_incident_notes_incident", table_name="incident_notes")
    op.drop_table("incident_notes")
    op.drop_index("ix_incident_history_occurred", table_name="incident_history")
    op.drop_index("ix_incident_history_incident", table_name="incident_history")
    op.drop_table("incident_history")
    op.drop_index("ix_incident_entities_value", table_name="incident_entities")
    op.drop_table("incident_entities")
    op.drop_index("ix_incident_signals_signal", table_name="incident_signals")
    op.drop_table("incident_signals")
    op.drop_index("ix_incidents_anchor", table_name="incidents")
    op.drop_index("ix_incidents_assignee", table_name="incidents")
    op.drop_index("ix_incidents_status", table_name="incidents")
    op.drop_index("ix_incidents_last_observed", table_name="incidents")
    op.drop_table("incidents")
