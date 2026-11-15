"""ORM models for Phase 1 telemetry (migration 0002).

* ``analysis_runs``        — one row per offline PCAP analysis.
* ``network_observations`` — normalised NetworkEvents (schema 1.1). Primary key
  is the deterministic event id, so redelivered messages cannot create duplicates.
* ``ingestion_failures``   — sanitised records of permanently failed messages.

Raw engine records are *not* stored here; ``log_file`` / ``line_number`` /
``record_sha256`` point at the engine output kept in the run directory.
"""

from __future__ import annotations

from datetime import datetime
from ipaddress import IPv4Address, IPv6Address
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from agnobet_api.db import Base

RUN_STATUSES = ("running", "failed", "published", "persisted")

OBSERVABLE_SQL = {
    "dns_query": "lower(rtrim(coalesce(attributes->>'dns.query', "
    "attributes->>'dns.queries.0.rrname'), '.'))",
    "http_host": "lower(split_part(coalesce(attributes->>'http.host', "
    "attributes->>'http.hostname'), ':', 1))",
    "tls_sni": "lower(rtrim(attributes->>'ssl.server_name', '.'))",
}
"""Normalized observable names (Phase 3A). The matcher queries these exact
expressions so PostgreSQL uses the expression indexes of migration 0006."""
CLASSIFICATIONS = ("lab_fixture", "authorized_capture")


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    status: Mapped[str] = mapped_column(String(16))
    classification: Mapped[str] = mapped_column(String(32))
    origin: Mapped[str] = mapped_column(String(32))
    pcap_name: Mapped[str] = mapped_column(String(128))
    pcap_sha256: Mapped[str] = mapped_column(String(64), index=True)
    pcap_size_bytes: Mapped[int] = mapped_column(BigInteger)
    pcap_format: Mapped[str] = mapped_column(String(8))
    packet_count: Mapped[int] = mapped_column(Integer)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    analyzed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    persisted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suricata_version: Mapped[str | None] = mapped_column(String(64))
    zeek_version: Mapped[str | None] = mapped_column(String(64))
    suricata_status: Mapped[str | None] = mapped_column(String(16))
    zeek_status: Mapped[str | None] = mapped_column(String(16))
    suricata_exit_code: Mapped[int | None] = mapped_column(Integer)
    zeek_exit_code: Mapped[int | None] = mapped_column(Integer)
    ruleset: Mapped[str | None] = mapped_column(String(128))
    engine_records: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    normalization: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    expected_events: Mapped[int] = mapped_column(Integer, default=0)
    published_events: Mapped[int] = mapped_column(Integer, default=0)
    error_code: Mapped[str | None] = mapped_column(String(64))

    __table_args__ = (
        CheckConstraint(f"status IN {RUN_STATUSES}", name="ck_runs_status"),
        CheckConstraint(f"classification IN {CLASSIFICATIONS}", name="ck_runs_classification"),
        CheckConstraint("origin IN ('lab_simulation','pcap_replay')", name="ck_runs_origin"),
        CheckConstraint("pcap_sha256 ~ '^[a-f0-9]{64}$'", name="ck_runs_sha256"),
        CheckConstraint("packet_count > 0 AND pcap_size_bytes > 0", name="ck_runs_sizes"),
    )


class NetworkObservation(Base):
    __tablename__ = "network_observations"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("analysis_runs.id", ondelete="CASCADE"))
    schema_version: Mapped[str] = mapped_column(String(8))
    kind: Mapped[str] = mapped_column(String(16))
    engine: Mapped[str] = mapped_column(String(16))
    engine_version: Mapped[str] = mapped_column(String(64))
    engine_event_type: Mapped[str] = mapped_column(String(64))
    engine_record_id: Mapped[str | None] = mapped_column(String(128))
    log_file: Mapped[str] = mapped_column(String(64))
    line_number: Mapped[int] = mapped_column(Integer)
    record_sha256: Mapped[str] = mapped_column(String(64))
    ruleset: Mapped[str | None] = mapped_column(String(128))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    persisted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    sensor_id: Mapped[UUID] = mapped_column()
    origin: Mapped[str] = mapped_column(String(32))
    is_synthetic: Mapped[bool] = mapped_column(Boolean)
    producer: Mapped[str] = mapped_column(String(128))
    producer_version: Mapped[str | None] = mapped_column(String(200))
    src_ip: Mapped[IPv4Address | IPv6Address] = mapped_column(INET)
    dst_ip: Mapped[IPv4Address | IPv6Address] = mapped_column(INET)
    src_port: Mapped[int | None] = mapped_column(Integer)
    dst_port: Mapped[int | None] = mapped_column(Integer)
    transport: Mapped[str] = mapped_column(String(8))
    app_protocol: Mapped[str | None] = mapped_column(String(64))
    community_id: Mapped[str | None] = mapped_column(String(64))
    attributes: Mapped[dict[str, Any]] = mapped_column(JSONB)

    __table_args__ = (
        UniqueConstraint("run_id", "engine", "log_file", "record_sha256", name="uq_obs_source"),
        CheckConstraint("src_port IS NULL OR src_port BETWEEN 0 AND 65535", name="ck_obs_sport"),
        CheckConstraint("dst_port IS NULL OR dst_port BETWEEN 0 AND 65535", name="ck_obs_dport"),
        CheckConstraint("engine IN ('suricata','zeek')", name="ck_obs_engine"),
        CheckConstraint("transport IN ('tcp','udp','icmp','other')", name="ck_obs_transport"),
        CheckConstraint("line_number >= 1", name="ck_obs_line"),
        CheckConstraint("record_sha256 ~ '^[a-f0-9]{64}$'", name="ck_obs_sha256"),
        CheckConstraint("is_synthetic = (origin = 'lab_simulation')", name="ck_obs_synthetic"),
        Index("ix_obs_observed_id", "observed_at", "id"),
        Index("ix_obs_engine_observed", "engine", "observed_at"),
        Index("ix_obs_run", "run_id"),
        Index("ix_obs_kind", "kind"),
        Index("ix_obs_app_protocol", "app_protocol"),
        Index("ix_obs_src_ip", "src_ip"),
        Index("ix_obs_dst_ip", "dst_ip"),
        Index("ix_obs_community_id", "community_id"),
        # Added in 0006 (threat-intelligence matching): persisted-at watermark and
        # normalized observables (see migration for the exact expressions).
        Index("ix_obs_persisted", "persisted_at"),
        Index("ix_obs_dns_query", text(OBSERVABLE_SQL["dns_query"])),
        Index("ix_obs_http_host", text(OBSERVABLE_SQL["http_host"])),
        Index("ix_obs_tls_sni", text(OBSERVABLE_SQL["tls_sni"])),
    )


class IngestionFailure(Base):
    __tablename__ = "ingestion_failures"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    stage: Mapped[str] = mapped_column(String(16))
    error_code: Mapped[str] = mapped_column(String(64))
    stream_message_id: Mapped[str | None] = mapped_column(String(64))
    run_id: Mapped[UUID | None] = mapped_column()
    event_id: Mapped[UUID | None] = mapped_column()
    record_sha256: Mapped[str | None] = mapped_column(String(64))
    delivery_count: Mapped[int | None] = mapped_column(Integer)

    __table_args__ = (
        CheckConstraint("stage IN ('decode','validate','persist','retry')", name="ck_fail_stage"),
        UniqueConstraint("stream_message_id", "stage", name="uq_fail_msg_stage"),
    )
