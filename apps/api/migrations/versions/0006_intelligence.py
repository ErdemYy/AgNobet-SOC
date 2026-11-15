"""Threat intelligence: providers, refreshes, indicators, sources, matches (Phase 3A, ADR-007).

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-15

Additive only. Earlier tables are not altered except for additive
expression indexes on ``network_observations`` used by indicator matching.
Downgrade drops only what is created here.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KINDS = ("feodo", "threatfox", "otx", "kev", "lab_fixture")
PROVIDER_STATUS = ("unconfigured", "configured", "healthy", "degraded", "failed", "disabled")
REFRESH_STATUS = ("queued", "running", "success", "not_modified", "failed")
TRIGGERS = ("api", "cli", "schedule")
TYPES = ("ipv4", "ipv6", "cidr", "domain", "url", "ja3", "ja4", "md5", "sha1", "sha256")
SOURCE_STATUS = ("active", "expired", "revoked")
FIELDS = ("src_ip", "dst_ip", "dns_query", "http_host", "http_url", "tls_sni")
METHODS = ("exact", "subdomain", "network")
MATCH_STATUS = ("active", "withdrawn")

# Observable names, normalized the same way the matcher normalizes them.
EXPR = {
    "ix_obs_dns_query": "lower(rtrim(coalesce(attributes->>'dns.query', attributes->>'dns.queries.0.rrname'), '.'))",
    "ix_obs_http_host": "lower(split_part(coalesce(attributes->>'http.host', attributes->>'http.hostname'), ':', 1))",
    "ix_obs_tls_sni": "lower(rtrim(attributes->>'ssl.server_name', '.'))",
}


def upgrade() -> None:
    op.create_table(
        "intel_providers",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("configured", sa.Boolean(), nullable=False),
        sa.Column("requires_key", sa.Boolean(), nullable=False),
        sa.Column("url", sa.String(512), nullable=False),
        sa.Column("license", sa.String(128), nullable=False),
        sa.Column("terms_url", sa.String(512), nullable=False),
        sa.Column("redistribution", sa.String(500), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("refresh_interval_seconds", sa.Integer(), nullable=False),
        sa.Column("stale_after_seconds", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("status_detail", sa.String(64), nullable=True),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("etag", sa.String(256), nullable=True),
        sa.Column("last_modified", sa.String(64), nullable=True),
        sa.Column("indicator_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("config_version", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(f"kind IN {KINDS}", name="ck_intel_provider_kind"),
        sa.CheckConstraint(f"status IN {PROVIDER_STATUS}", name="ck_intel_provider_status"),
        sa.CheckConstraint("refresh_interval_seconds >= 60", name="ck_intel_provider_interval"),
        sa.CheckConstraint("is_synthetic = (kind = 'lab_fixture')", name="ck_intel_provider_synth"),
    )

    op.create_table(
        "intel_refreshes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "provider_id",
            sa.String(64),
            sa.ForeignKey("intel_providers.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("trigger", sa.String(16), nullable=False),
        sa.Column(
            "requested_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("response_bytes", sa.BigInteger(), nullable=True),
        sa.Column("content_sha256", sa.String(64), nullable=True),
        sa.Column("records_seen", sa.Integer(), server_default="0", nullable=False),
        sa.Column("accepted", sa.Integer(), server_default="0", nullable=False),
        sa.Column("rejected", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created", sa.Integer(), server_default="0", nullable=False),
        sa.Column("updated", sa.Integer(), server_default="0", nullable=False),
        sa.Column("expired", sa.Integer(), server_default="0", nullable=False),
        sa.Column("revoked", sa.Integer(), server_default="0", nullable=False),
        sa.Column("encoding_repairs", sa.Integer(), server_default="0", nullable=False),
        sa.Column("rejections", postgresql.JSONB(), nullable=False),
        sa.Column("error_code", sa.String(64), nullable=True),
        sa.CheckConstraint(f"status IN {REFRESH_STATUS}", name="ck_intel_refresh_status"),
        sa.CheckConstraint(f"trigger IN {TRIGGERS}", name="ck_intel_refresh_trigger"),
    )
    op.create_index("ix_intel_refreshes_provider", "intel_refreshes", ["provider_id", "requested_at"])
    op.create_index(
        "ix_intel_refreshes_queued",
        "intel_refreshes",
        ["requested_at"],
        postgresql_where=sa.text("status = 'queued'"),
    )

    op.create_table(
        "intel_indicators",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("type", sa.String(16), nullable=False),
        sa.Column("value", sa.String(2048), nullable=False),
        sa.Column("value_inet", postgresql.INET(), nullable=True),
        sa.Column("matchable", sa.Boolean(), nullable=False),
        sa.Column("first_seen", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_seen", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("type", "value", name="uq_intel_indicator"),
        sa.CheckConstraint(f"type IN {TYPES}", name="ck_intel_indicator_type"),
        sa.CheckConstraint(
            "(type IN ('ipv4','ipv6','cidr')) = (value_inet IS NOT NULL)",
            name="ck_intel_indicator_inet",
        ),
    )
    op.create_index("ix_intel_indicators_inet", "intel_indicators", ["value_inet"])
    op.execute(
        "CREATE INDEX ix_intel_indicators_cidr ON intel_indicators "
        "USING gist (value_inet inet_ops) WHERE type = 'cidr'"
    )
    op.create_index("ix_intel_indicators_updated", "intel_indicators", ["updated_at"])

    op.create_table(
        "intel_indicator_sources",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "indicator_id",
            sa.Uuid(),
            sa.ForeignKey("intel_indicators.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "provider_id",
            sa.String(64),
            sa.ForeignKey("intel_providers.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("source_record_id", sa.String(128), nullable=False),
        sa.Column("source_reference", sa.String(512), nullable=True),
        sa.Column("first_seen", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_seen", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.String(64), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("provider_confidence", sa.Float(), nullable=True),
        sa.Column("confidence_scale", sa.String(32), nullable=True),
        sa.Column("provider_severity", sa.String(32), nullable=True),
        sa.Column("classification", sa.String(128), nullable=True),
        sa.Column("tags", postgresql.ARRAY(sa.String(64)), nullable=False),
        sa.Column("match_subdomains", sa.Boolean(), nullable=False),
        sa.Column("attributes", postgresql.JSONB(), nullable=False),
        sa.Column("raw_sha256", sa.String(64), nullable=False),
        sa.Column(
            "refresh_id",
            sa.Uuid(),
            sa.ForeignKey("intel_refreshes.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "provider_id", "source_record_id", "indicator_id", name="uq_intel_source_record"
        ),
        sa.CheckConstraint(f"status IN {SOURCE_STATUS}", name="ck_intel_source_status"),
        sa.CheckConstraint(
            "(status = 'revoked') = (revoked_at IS NOT NULL)", name="ck_intel_source_revoked"
        ),
        sa.CheckConstraint(
            "provider_confidence IS NULL OR provider_confidence BETWEEN 0 AND 100",
            name="ck_intel_source_confidence",
        ),
    )
    op.create_index(
        "ix_intel_sources_indicator", "intel_indicator_sources", ["indicator_id", "status"]
    )
    op.create_index("ix_intel_sources_provider", "intel_indicator_sources", ["provider_id", "status"])
    op.create_index("ix_intel_sources_updated", "intel_indicator_sources", ["updated_at"])

    op.create_table(
        "intel_vulnerabilities",
        sa.Column("cve_id", sa.String(32), primary_key=True),
        sa.Column(
            "provider_id",
            sa.String(64),
            sa.ForeignKey("intel_providers.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("vendor", sa.String(200), nullable=False),
        sa.Column("product", sa.String(200), nullable=False),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("date_added", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("short_description", sa.String(4000), nullable=False),
        sa.Column("required_action", sa.String(4000), nullable=False),
        sa.Column("known_ransomware_use", sa.String(32), nullable=True),
        sa.Column("cwes", postgresql.ARRAY(sa.String(16)), nullable=False),
        sa.Column("catalog_version", sa.String(32), nullable=False),
        sa.Column("last_fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("cve_id ~ '^CVE-[0-9]{4}-[0-9]{4,}$'", name="ck_intel_cve_id"),
    )

    op.create_table(
        "intel_matches",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "indicator_id",
            sa.Uuid(),
            sa.ForeignKey("intel_indicators.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "observation_id",
            sa.Uuid(),
            sa.ForeignKey("network_observations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("field", sa.String(16), nullable=False),
        sa.Column("observed_value", sa.String(2048), nullable=False),
        sa.Column("method", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("matched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sensor_id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("origin", sa.String(32), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("providers", postgresql.ARRAY(sa.String(64)), nullable=False),
        sa.Column("active_sources", sa.Integer(), nullable=False),
        sa.Column("signal_id", sa.Uuid(), nullable=True),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "indicator_id", "observation_id", "field", "method", name="uq_intel_match"
        ),
        sa.CheckConstraint(f"field IN {FIELDS}", name="ck_intel_match_field"),
        sa.CheckConstraint(f"method IN {METHODS}", name="ck_intel_match_method"),
        sa.CheckConstraint(f"status IN {MATCH_STATUS}", name="ck_intel_match_status"),
        sa.CheckConstraint("is_synthetic = (origin = 'lab_simulation')", name="ck_intel_match_synth"),
    )
    op.create_index("ix_intel_matches_indicator", "intel_matches", ["indicator_id"])
    op.create_index("ix_intel_matches_observed", "intel_matches", ["observed_at", "id"])
    op.create_index(
        "ix_intel_matches_pending",
        "intel_matches",
        ["run_id"],
        postgresql_where=sa.text("signal_id IS NULL AND status = 'active'"),
    )

    op.create_table(
        "intel_state",
        sa.Column("consumer", sa.String(64), primary_key=True),
        sa.Column("observation_watermark", sa.DateTime(timezone=True), nullable=True),
        sa.Column("indicator_watermark", sa.DateTime(timezone=True), nullable=True),
        sa.Column("config_version", sa.String(64), nullable=False),
        sa.Column("stats", postgresql.JSONB(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    # Additive expression indexes on Phase 1 observations (normalized observables).
    for name, expr in EXPR.items():
        op.execute(f"CREATE INDEX {name} ON network_observations (({expr}))")
    op.create_index("ix_obs_persisted", "network_observations", ["persisted_at"])


def downgrade() -> None:
    op.drop_index("ix_obs_persisted", table_name="network_observations")
    for name in EXPR:
        op.execute(f"DROP INDEX IF EXISTS {name}")
    op.drop_table("intel_state")
    op.drop_index("ix_intel_matches_pending", table_name="intel_matches")
    op.drop_index("ix_intel_matches_observed", table_name="intel_matches")
    op.drop_index("ix_intel_matches_indicator", table_name="intel_matches")
    op.drop_table("intel_matches")
    op.drop_table("intel_vulnerabilities")
    op.drop_index("ix_intel_sources_updated", table_name="intel_indicator_sources")
    op.drop_index("ix_intel_sources_provider", table_name="intel_indicator_sources")
    op.drop_index("ix_intel_sources_indicator", table_name="intel_indicator_sources")
    op.drop_table("intel_indicator_sources")
    op.drop_index("ix_intel_indicators_updated", table_name="intel_indicators")
    op.execute("DROP INDEX IF EXISTS ix_intel_indicators_cidr")
    op.drop_index("ix_intel_indicators_inet", table_name="intel_indicators")
    op.drop_table("intel_indicators")
    op.drop_index("ix_intel_refreshes_queued", table_name="intel_refreshes")
    op.drop_index("ix_intel_refreshes_provider", table_name="intel_refreshes")
    op.drop_table("intel_refreshes")
    op.drop_table("intel_providers")
