"""Detector configuration (versioned TOML file) and worker settings (env).

Two separate layers:

* :class:`DetectionConfig`: *what* is detected. Thresholds, windows and
  allow-lists for every detector, loaded from a versioned TOML file
  (``apps/detector/config/detectors.toml`` by default). Every value is
  range-checked and unknown keys are rejected, so a typo cannot silently
  disable a rule. The ``config_version`` and SHA-256 of the file are recorded
  on every signal and in the ``detectors`` table.
* :class:`DetectorSettings`: *how* the worker runs (stream, batch sizes,
  retries, resource caps). Read from ``AGNOBET_DETECT_*`` environment variables.

Configuration is data only. Nothing in it is executed, imported or used as
a path, so an untrusted file can at worst change thresholds.
"""

from __future__ import annotations

import hashlib
import ipaddress
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from agnobet_api.config import ENV_FILES, REPO_ROOT, TELEMETRY_STREAM

DEFAULT_CONFIG_PATH = REPO_ROOT / "apps" / "detector" / "config" / "detectors.toml"
DETECTION_GROUP = "detectors"
DETECTION_DLQ = "agnobet:detections:dlq:v1"

Cidr = Annotated[str, StringConstraints(min_length=3, max_length=49)]
DomainSuffix = Annotated[
    str, StringConstraints(to_lower=True, pattern=r"^[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?$")
]


def _cidrs(values: list[str]) -> list[str]:
    return [str(ipaddress.ip_network(v.strip(), strict=False)) for v in values]


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DetectorBase(_Strict):
    enabled: bool = True
    window_seconds: int = Field(ge=10, le=86_400)
    max_entities: int = Field(default=50_000, ge=10, le=1_000_000)
    """Per partition. New entities beyond the cap are not tracked (counted as overflow)."""
    max_records_per_entity: int = Field(default=20_000, ge=10, le=1_000_000)
    """Per entity and window. Records beyond the cap are counted, not stored."""


class PortScanConfig(DetectorBase):
    window_seconds: int = Field(default=60, ge=10, le=3600)
    vertical_min_ports: int = Field(default=25, ge=5, le=65_535)
    horizontal_min_hosts: int = Field(default=20, ge=5, le=100_000)
    min_failed_ratio: float = Field(default=0.6, ge=0.0, le=1.0)
    allow_sources: list[Cidr] = Field(default_factory=list)
    """Authorised scanners (vulnerability management) never raise this signal."""

    @field_validator("allow_sources")
    @classmethod
    def _normalise_cidrs(cls, value: list[str]) -> list[str]:
        return _cidrs(value)


class SshConfig(DetectorBase):
    window_seconds: int = Field(default=300, ge=30, le=86_400)
    ssh_ports: list[Annotated[int, Field(ge=1, le=65_535)]] = Field(default_factory=lambda: [22])
    min_failed_attempts: int = Field(default=10, ge=2, le=100_000)
    min_burst_sessions: int = Field(default=20, ge=3, le=100_000)
    allow_sources: list[Cidr] = Field(default_factory=list)

    @field_validator("allow_sources")
    @classmethod
    def _normalise_cidrs(cls, value: list[str]) -> list[str]:
        return _cidrs(value)


class BeaconConfig(DetectorBase):
    window_seconds: int = Field(default=3600, ge=300, le=86_400)
    min_connections: int = Field(default=8, ge=4, le=10_000)
    min_interval_seconds: float = Field(default=10.0, ge=1.0, le=86_400)
    jitter_tolerance: float = Field(default=0.2, gt=0.0, le=1.0)
    """An interval is 'regular' when within ±tolerance x median interval."""
    min_regular_fraction: float = Field(default=0.8, gt=0.0, le=1.0)
    max_cv: float = Field(default=0.15, gt=0.0, le=2.0)
    """Maximum coefficient of variation of the regular intervals."""
    max_size_cv: float = Field(default=0.25, gt=0.0, le=5.0)
    allow_destinations: list[Cidr] = Field(default_factory=list)
    allow_ports: list[Annotated[int, Field(ge=0, le=65_535)]] = Field(default_factory=lambda: [123])
    """NTP is periodic by design. Add monitoring/update endpoints after baselining."""

    @field_validator("allow_destinations")
    @classmethod
    def _normalise_cidrs(cls, value: list[str]) -> list[str]:
        return _cidrs(value)


class DnsTunnelConfig(DetectorBase):
    window_seconds: int = Field(default=300, ge=30, le=86_400)
    min_queries: int = Field(default=30, ge=5, le=1_000_000)
    min_unique_subdomain_ratio: float = Field(default=0.8, ge=0.0, le=1.0)
    min_mean_subdomain_length: float = Field(default=24.0, ge=1.0, le=253.0)
    min_mean_entropy: float = Field(default=3.6, ge=0.0, le=8.0)
    min_unusual_qtype_ratio: float = Field(default=0.3, ge=0.0, le=1.0)
    min_nxdomain_ratio: float = Field(default=0.5, ge=0.0, le=1.0)
    min_indicators: int = Field(default=3, ge=1, le=5)
    unusual_qtypes: list[Annotated[str, StringConstraints(pattern=r"^[A-Z0-9]{1,10}$")]] = Field(
        default_factory=lambda: ["TXT", "NULL", "ANY"]
    )
    allow_domains: list[DomainSuffix] = Field(default_factory=list)


class DgaConfig(DetectorBase):
    window_seconds: int = Field(default=600, ge=60, le=86_400)
    min_label_length: int = Field(default=8, ge=4, le=63)
    min_dga_domains: int = Field(default=10, ge=3, le=100_000)
    min_domain_indicators: int = Field(default=3, ge=2, le=5)
    min_entropy: float = Field(default=3.3, ge=0.0, le=8.0)
    max_vowel_ratio: float = Field(default=0.25, ge=0.0, le=1.0)
    min_consonant_run: int = Field(default=5, ge=2, le=63)
    min_digit_ratio: float = Field(default=0.15, ge=0.0, le=1.0)
    max_digit_ratio: float = Field(default=0.6, ge=0.0, le=1.0)
    long_label_length: int = Field(default=14, ge=6, le=63)
    min_nxdomain_ratio: float = Field(default=0.5, ge=0.0, le=1.0)
    allow_domains: list[DomainSuffix] = Field(default_factory=list)


class OutboundConfig(DetectorBase):
    window_seconds: int = Field(default=3600, ge=60, le=86_400)
    internal_networks: list[Cidr] = Field(
        default_factory=lambda: ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7"]
    )
    min_outbound_bytes: int = Field(default=10 * 1024 * 1024, ge=1024, le=2**50)
    min_upload_ratio: float = Field(default=10.0, ge=1.0, le=1e9)
    baseline_windows: int = Field(default=24, ge=3, le=720)
    min_baseline_windows: int = Field(default=12, ge=3, le=720)
    baseline_z: float = Field(default=3.0, ge=1.0, le=50.0)
    max_known_destinations: int = Field(default=512, ge=8, le=100_000)
    max_baseline_hosts: int = Field(default=10_000, ge=10, le=1_000_000)
    allow_destinations: list[Cidr] = Field(default_factory=list)
    """Backup targets, file-sync services, ... (CIDR)."""

    @field_validator("internal_networks", "allow_destinations")
    @classmethod
    def _normalise_cidrs(cls, value: list[str]) -> list[str]:
        return _cidrs(value)


class DetectorsSection(_Strict):
    port_scan: PortScanConfig = Field(default_factory=PortScanConfig)
    ssh_bruteforce: SshConfig = Field(default_factory=SshConfig)
    beaconing: BeaconConfig = Field(default_factory=BeaconConfig)
    dns_tunneling: DnsTunnelConfig = Field(default_factory=DnsTunnelConfig)
    dga: DgaConfig = Field(default_factory=DgaConfig)
    outbound_transfer: OutboundConfig = Field(default_factory=OutboundConfig)


class TimeConfig(_Strict):
    allowed_lateness_seconds: int = Field(default=120, ge=0, le=86_400)
    """Live partitions: how far behind the newest event a window stays open."""
    idle_flush_seconds: float = Field(default=30.0, ge=1.0, le=86_400)
    """Offline runs that never reach their published event count are finalized
    after this much processing-time silence (fallback; recorded in stats)."""


class DetectionConfig(_Strict):
    config_version: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")]
    time: TimeConfig = Field(default_factory=TimeConfig)
    detectors: DetectorsSection = Field(default_factory=DetectorsSection)


class LoadedConfig(_Strict):
    config: DetectionConfig
    sha256: str
    path: str


def load_config(path: Path | None = None) -> LoadedConfig:
    """Read and validate the TOML file. Raises ``ValueError`` on any problem."""
    target = path or DEFAULT_CONFIG_PATH
    raw = target.read_bytes()
    if len(raw) > 256 * 1024:
        raise ValueError("detector configuration file is larger than 256 KiB")
    try:
        data: dict[str, Any] = tomllib.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"detector configuration is not valid TOML: {exc}") from exc
    return LoadedConfig(
        config=DetectionConfig.model_validate(data),
        sha256=hashlib.sha256(raw).hexdigest(),
        path=str(target),
    )


class DetectorSettings(BaseSettings):
    """Worker runtime settings (prefix ``AGNOBET_DETECT_``)."""

    model_config = SettingsConfigDict(
        env_prefix="AGNOBET_DETECT_",
        env_file=ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    config_path: Path = DEFAULT_CONFIG_PATH
    stream: str = Field(default=TELEMETRY_STREAM, pattern=r"^[a-z0-9:._-]{1,128}$")
    consumer_group: str = Field(default=DETECTION_GROUP, pattern=r"^[a-z0-9._-]{1,64}$")
    consumer_name: str = Field(default="detector-1", pattern=r"^[a-z0-9._-]{1,64}$")
    """One active worker per group (enforced with a PostgreSQL advisory lock)."""
    dead_letter_stream: str = Field(default=DETECTION_DLQ, pattern=r"^[a-z0-9:._-]{1,128}$")
    dead_letter_maxlen: int = Field(default=10_000, ge=100)
    batch_size: int = Field(default=500, ge=1, le=10_000)
    block_ms: int = Field(default=2000, ge=10, le=60_000)
    checkpoint_every: int = Field(default=2000, ge=1, le=100_000)
    """Messages processed between durable checkpoints (acks wait for them)."""
    max_deliveries: int = Field(default=5, ge=1, le=100)
    reclaim_idle_ms: int = Field(default=60_000, ge=10)
    retry_base_seconds: float = Field(default=0.5, gt=0)
    retry_max_seconds: float = Field(default=30.0, gt=0)
    run_status_poll_seconds: float = Field(default=5.0, gt=0)
    run_persist_timeout_seconds: float = Field(default=300.0, gt=0)
    """A recording that is never fully persisted (e.g. the persister dead-lettered
    events) is evaluated from what was persisted after this much inactivity."""
    max_pending_runs: int = Field(default=10_000, ge=1, le=1_000_000)
    max_evaluated_runs: int = Field(default=10_000, ge=1, le=1_000_000)
    """Evaluated run ids remembered to ignore their redelivered stream entries."""
    max_partitions: int = Field(default=256, ge=1, le=100_000)
    """Open partitions (runs/sensors) held in memory; the oldest is finalized beyond it."""
    max_seen_ids_per_partition: int = Field(default=200_000, ge=100, le=10_000_000)
    max_closed_partitions: int = Field(default=64, ge=0, le=10_000)
    max_late_records_per_checkpoint: int = Field(default=1000, ge=0, le=100_000)
    max_evidence_ids: int = Field(default=200, ge=1, le=1000)


@lru_cache
def get_settings() -> DetectorSettings:
    return DetectorSettings()
