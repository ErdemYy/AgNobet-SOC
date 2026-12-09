"""Ingestion settings (prefix ``AGNOBET_``), validated at startup."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from agnobet_api.config import (
    ENV_FILES,
    REPO_ROOT,
    TELEMETRY_DLQ,
    TELEMETRY_GROUP,
    TELEMETRY_STREAM,
)

# Pinned engine images. Change only together with docs/reports and the ADR.
SURICATA_IMAGE = "agnobet-suricata:8.0.8-runtime"
ZEEK_IMAGE = "agnobet-zeek:9.0.1-runtime"


class IngestSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AGNOBET_",
        env_file=ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    data_dir: Path = Field(default=REPO_ROOT / "data", description="Root for per-run artefacts.")
    sensors_dir: Path = REPO_ROOT / "sensors"
    max_pcap_bytes: int = Field(default=64 * 1024 * 1024, gt=0, le=2 * 1024**3)
    analysis_timeout_seconds: int = Field(default=300, gt=0, le=3600)
    engine_memory: str = Field(default="1g", pattern=r"^[1-9][0-9]*[mg]$")
    engine_cpus: float = Field(default=2.0, gt=0, le=16)
    suricata_image: str = SURICATA_IMAGE
    zeek_image: str = ZEEK_IMAGE

    stream: str = Field(default=TELEMETRY_STREAM, pattern=r"^[a-z0-9:._-]{1,128}$")
    stream_namespace: str = Field(
        default="local",
        pattern=r"^[a-z0-9:._-]{1,128}$",
        description="Stable identity of the Redis keyspace when sharing a PostgreSQL database.",
    )
    dead_letter_stream: str = Field(default=TELEMETRY_DLQ, pattern=r"^[a-z0-9:._-]{1,128}$")
    consumer_group: str = Field(default=TELEMETRY_GROUP, pattern=r"^[a-z0-9._-]{1,64}$")
    stream_maxlen: int = Field(default=100_000, ge=1000)
    dead_letter_maxlen: int = Field(default=10_000, ge=100)
    backpressure_max_lag: int = Field(
        default=50_000, ge=100, description="Publisher pauses while this many entries are unread."
    )
    backpressure_wait_seconds: float = Field(default=60.0, gt=0)
    batch_size: int = Field(default=200, ge=1, le=5000)
    block_ms: int = Field(default=2000, ge=10, le=60_000)
    max_deliveries: int = Field(default=5, ge=1, le=100)
    reclaim_idle_ms: int = Field(default=30_000, ge=10)
    retry_base_seconds: float = Field(default=0.5, gt=0)
    retry_max_seconds: float = Field(default=30.0, gt=0)

    @field_validator("suricata_image", "zeek_image")
    @classmethod
    def _pinned(cls, value: str) -> str:
        if ":" not in value or value.endswith(":latest"):
            raise ValueError("engine images must be pinned to an explicit version tag")
        return value

    @property
    def runs_dir(self) -> Path:
        return self.data_dir / "runs"


@lru_cache(maxsize=1)
def get_ingest_settings() -> IngestSettings:
    return IngestSettings()
