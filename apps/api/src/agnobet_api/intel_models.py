"""ORM models for threat intelligence (Phase 3A, migration 0006, ADR-007).

* ``intel_providers``          — registered provider adapters, their licensing
  and *observed* health. An adapter existing is not "connected": status is set
  by real refresh outcomes (``unconfigured`` until a required key is present).
* ``intel_refreshes``          — every refresh attempt (queued by an admin via
  the API, run by the CLI or the scheduler), with counts and error codes.
* ``intel_indicators``         — one row per canonical (type, value).
* ``intel_indicator_sources``  — one row per provider record asserting that
  indicator. Independent sources never overwrite each other's provenance.
* ``intel_vulnerabilities``    — CISA KEV entries: a vulnerability catalog,
  never treated as network indicators.
* ``intel_matches``            — evidence that a persisted observation contains
  an indicator value (field, method, provenance). An enrichment record; it
  becomes a detection signal only under the configured rules.
* ``intel_state``              — matcher watermarks and counters.
"""

from __future__ import annotations

from datetime import date, datetime
from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Network
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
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

KINDS = ("feodo", "threatfox", "otx", "kev", "lab_fixture")
PROVIDER_STATUS = ("unconfigured", "configured", "healthy", "degraded", "failed", "disabled")
REFRESH_STATUS = ("queued", "running", "success", "not_modified", "failed")
TRIGGERS = ("api", "cli", "schedule")
TYPES = ("ipv4", "ipv6", "cidr", "domain", "url", "ja3", "ja4", "md5", "sha1", "sha256")
SOURCE_STATUS = ("active", "expired", "revoked")
FIELDS = ("src_ip", "dst_ip", "dns_query", "http_host", "http_url", "tls_sni")
METHODS = ("exact", "subdomain", "network")
MATCH_STATUS = ("active", "withdrawn")


class IntelProvider(Base):
    __tablename__ = "intel_providers"
    __table_args__ = (
        CheckConstraint(f"kind IN {KINDS}", name="ck_intel_provider_kind"),
        CheckConstraint(f"status IN {PROVIDER_STATUS}", name="ck_intel_provider_status"),
        CheckConstraint("refresh_interval_seconds >= 60", name="ck_intel_provider_interval"),
        CheckConstraint("is_synthetic = (kind = 'lab_fixture')", name="ck_intel_provider_synth"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(128))
    enabled: Mapped[bool] = mapped_column(Boolean)
    configured: Mapped[bool] = mapped_column(Boolean)
    """All required settings (e.g. an API key) are present. Never stores the key."""
    requires_key: Mapped[bool] = mapped_column(Boolean)
    url: Mapped[str] = mapped_column(String(512))
    license: Mapped[str] = mapped_column(String(128))
    terms_url: Mapped[str] = mapped_column(String(512))
    redistribution: Mapped[str] = mapped_column(String(500))
    is_synthetic: Mapped[bool] = mapped_column(Boolean)
    refresh_interval_seconds: Mapped[int] = mapped_column(Integer)
    stale_after_seconds: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16))
    status_detail: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    etag: Mapped[str | None] = mapped_column(String(256), nullable=True)
    last_modified: Mapped[str | None] = mapped_column(String(64), nullable=True)
    indicator_count: Mapped[int] = mapped_column(Integer, server_default="0")
    config_version: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class IntelRefresh(Base):
    __tablename__ = "intel_refreshes"
    __table_args__ = (
        CheckConstraint(f"status IN {REFRESH_STATUS}", name="ck_intel_refresh_status"),
        CheckConstraint(f"trigger IN {TRIGGERS}", name="ck_intel_refresh_trigger"),
        Index("ix_intel_refreshes_provider", "provider_id", "requested_at"),
        Index(
            "ix_intel_refreshes_queued", "requested_at", postgresql_where=text("status = 'queued'")
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    provider_id: Mapped[str] = mapped_column(ForeignKey("intel_providers.id", ondelete="RESTRICT"))
    trigger: Mapped[str] = mapped_column(String(16))
    requested_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    content_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    records_seen: Mapped[int] = mapped_column(Integer, server_default="0")
    accepted: Mapped[int] = mapped_column(Integer, server_default="0")
    rejected: Mapped[int] = mapped_column(Integer, server_default="0")
    created: Mapped[int] = mapped_column(Integer, server_default="0")
    updated: Mapped[int] = mapped_column(Integer, server_default="0")
    expired: Mapped[int] = mapped_column(Integer, server_default="0")
    revoked: Mapped[int] = mapped_column(Integer, server_default="0")
    encoding_repairs: Mapped[int] = mapped_column(Integer, server_default="0")
    rejections: Mapped[dict[str, Any]] = mapped_column(JSONB)
    """Reason code -> count (never raw feed content)."""
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)


class IntelIndicator(Base):
    __tablename__ = "intel_indicators"
    __table_args__ = (
        UniqueConstraint("type", "value", name="uq_intel_indicator"),
        CheckConstraint(f"type IN {TYPES}", name="ck_intel_indicator_type"),
        CheckConstraint(
            "(type IN ('ipv4','ipv6','cidr')) = (value_inet IS NOT NULL)",
            name="ck_intel_indicator_inet",
        ),
        Index("ix_intel_indicators_inet", "value_inet"),
        Index(
            "ix_intel_indicators_cidr",
            "value_inet",
            postgresql_using="gist",
            postgresql_ops={"value_inet": "inet_ops"},
            postgresql_where=text("type = 'cidr'"),
        ),
        Index("ix_intel_indicators_updated", "updated_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(16))
    value: Mapped[str] = mapped_column(String(2048))
    value_inet: Mapped[IPv4Address | IPv6Address | IPv4Network | IPv6Network | None] = (
        mapped_column(INET, nullable=True)
    )
    matchable: Mapped[bool] = mapped_column(Boolean)
    """False for types with no comparable telemetry field (hashes, JA3/JA4 today)."""
    first_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class IntelIndicatorSource(Base):
    __tablename__ = "intel_indicator_sources"
    __table_args__ = (
        UniqueConstraint(
            "provider_id", "source_record_id", "indicator_id", name="uq_intel_source_record"
        ),
        CheckConstraint(f"status IN {SOURCE_STATUS}", name="ck_intel_source_status"),
        CheckConstraint(
            "(status = 'revoked') = (revoked_at IS NOT NULL)", name="ck_intel_source_revoked"
        ),
        CheckConstraint(
            "provider_confidence IS NULL OR provider_confidence BETWEEN 0 AND 100",
            name="ck_intel_source_confidence",
        ),
        Index("ix_intel_sources_indicator", "indicator_id", "status"),
        Index("ix_intel_sources_provider", "provider_id", "status"),
        Index("ix_intel_sources_updated", "updated_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    indicator_id: Mapped[UUID] = mapped_column(
        ForeignKey("intel_indicators.id", ondelete="CASCADE")
    )
    provider_id: Mapped[str] = mapped_column(ForeignKey("intel_providers.id", ondelete="RESTRICT"))
    source_record_id: Mapped[str] = mapped_column(String(128))
    source_reference: Mapped[str | None] = mapped_column(String(512), nullable=True)
    first_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revocation_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16))
    provider_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    """As published by the provider (0-100), never a calibrated probability."""
    confidence_scale: Mapped[str | None] = mapped_column(String(32), nullable=True)
    provider_severity: Mapped[str | None] = mapped_column(String(32), nullable=True)
    classification: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(64)))
    match_subdomains: Mapped[bool] = mapped_column(Boolean)
    """Only when the provider's own semantics say a domain covers its subdomains."""
    attributes: Mapped[dict[str, Any]] = mapped_column(JSONB)
    """Bounded, sanitized provider metadata (flat scalars)."""
    raw_sha256: Mapped[str] = mapped_column(String(64))
    refresh_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("intel_refreshes.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class IntelVulnerability(Base):
    __tablename__ = "intel_vulnerabilities"
    __table_args__ = (
        CheckConstraint("cve_id ~ '^CVE-[0-9]{4}-[0-9]{4,}$'", name="ck_intel_cve_id"),
    )

    cve_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    provider_id: Mapped[str] = mapped_column(ForeignKey("intel_providers.id", ondelete="RESTRICT"))
    vendor: Mapped[str] = mapped_column(String(200))
    product: Mapped[str] = mapped_column(String(200))
    name: Mapped[str] = mapped_column(String(500))
    date_added: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    short_description: Mapped[str] = mapped_column(String(4000))
    required_action: Mapped[str] = mapped_column(String(4000))
    known_ransomware_use: Mapped[str | None] = mapped_column(String(32), nullable=True)
    cwes: Mapped[list[str]] = mapped_column(ARRAY(String(16)))
    catalog_version: Mapped[str] = mapped_column(String(32))
    last_fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class IntelMatch(Base):
    __tablename__ = "intel_matches"
    __table_args__ = (
        UniqueConstraint(
            "indicator_id", "observation_id", "field", "method", name="uq_intel_match"
        ),
        CheckConstraint(f"field IN {FIELDS}", name="ck_intel_match_field"),
        CheckConstraint(f"method IN {METHODS}", name="ck_intel_match_method"),
        CheckConstraint(f"status IN {MATCH_STATUS}", name="ck_intel_match_status"),
        CheckConstraint("is_synthetic = (origin = 'lab_simulation')", name="ck_intel_match_synth"),
        Index("ix_intel_matches_indicator", "indicator_id"),
        Index("ix_intel_matches_observed", "observed_at", "id"),
        Index(
            "ix_intel_matches_pending",
            "run_id",
            postgresql_where=text("signal_id IS NULL AND status = 'active'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    indicator_id: Mapped[UUID] = mapped_column(
        ForeignKey("intel_indicators.id", ondelete="CASCADE")
    )
    observation_id: Mapped[UUID] = mapped_column(
        ForeignKey("network_observations.id", ondelete="CASCADE")
    )
    field: Mapped[str] = mapped_column(String(16))
    observed_value: Mapped[str] = mapped_column(String(2048))
    method: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16))
    matched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sensor_id: Mapped[UUID] = mapped_column(Uuid)
    run_id: Mapped[UUID] = mapped_column(Uuid)
    origin: Mapped[str] = mapped_column(String(32))
    is_synthetic: Mapped[bool] = mapped_column(Boolean)
    providers: Mapped[list[str]] = mapped_column(ARRAY(String(64)))
    active_sources: Mapped[int] = mapped_column(Integer)
    signal_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class IntelState(Base):
    __tablename__ = "intel_state"

    consumer: Mapped[str] = mapped_column(String(64), primary_key=True)
    observation_watermark: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    indicator_watermark: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    config_version: Mapped[str] = mapped_column(String(64))
    stats: Mapped[dict[str, Any]] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
