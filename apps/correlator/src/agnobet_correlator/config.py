"""Correlation configuration (versioned TOML) and worker settings (env).

* :class:`CorrelationConfig`: *what* is correlated and how it is scored.
  Rules reference detector rule ids from the shared detector catalog and one
  of the relation types implemented in :mod:`agnobet_correlator.rules`.
  Unknown keys, unknown relations and unknown detector rules are rejected, so
  a typo can never silently widen a rule.
* :class:`CorrelatorSettings`: *how* the worker runs (``AGNOBET_CORRELATE_*``).

Configuration is data only; nothing in it is executed or used as a path.
"""

from __future__ import annotations

import hashlib
import ipaddress
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

from agnobet_api.config import ENV_FILES, REPO_ROOT
from agnobet_schema.detectors import DETECTOR_CATALOG, INTEL_SIGNAL_RULES

DEFAULT_CONFIG_PATH = REPO_ROOT / "apps" / "correlator" / "config" / "correlation.toml"
KNOWN_SIGNAL_RULES = frozenset(
    {f"{d['id']}.{r}" for d in DETECTOR_CATALOG for r in d["rules"]} | set(INTEL_SIGNAL_RULES)
)
Relation = Literal[
    "scan_target_match",
    "same_internal_host",
    "target_becomes_source",
    "dns_resolution",
    "same_entity",
    "intel_destination",
    "intel_source",
]
Version = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$")]
SEVERITY_ORDER = ("info", "low", "medium", "high", "critical")


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class EntityConfig(_Strict):
    internal_networks: list[str] = Field(
        default_factory=lambda: ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7"],
        max_length=256,
    )
    shared_addresses: list[str] = Field(default_factory=list, max_length=4096)

    @field_validator("internal_networks", "shared_addresses")
    @classmethod
    def _cidrs(cls, value: list[str]) -> list[str]:
        return [str(ipaddress.ip_network(v.strip(), strict=False)) for v in value]


class ProcessingConfig(_Strict):
    stale_after_seconds: int = Field(default=604_800, ge=3600, le=31_536_000)
    max_candidates: int = Field(default=500, ge=10, le=10_000)
    max_signals_per_incident: int = Field(default=1000, ge=2, le=10_000)


class Bands(_Strict):
    low: float = Field(default=20.0, ge=0, le=100)
    medium: float = Field(default=40.0, ge=0, le=100)
    high: float = Field(default=60.0, ge=0, le=100)
    critical: float = Field(default=80.0, ge=0, le=100)

    @model_validator(mode="after")
    def _ascending(self) -> Self:
        if not self.low <= self.medium <= self.high <= self.critical:
            raise ValueError("score bands must be ascending")
        return self


class ScoringConfig(_Strict):
    severity_points: dict[str, float] = Field(
        default_factory=lambda: {
            "info": 5.0,
            "low": 15.0,
            "medium": 25.0,
            "high": 40.0,
            "critical": 55.0,
        }
    )
    confidence_points: float = Field(default=15, ge=0, le=40)
    independent_signal_points: float = Field(default=5, ge=0, le=20)
    independent_signal_cap: float = Field(default=15, ge=0, le=40)
    detector_diversity_points: float = Field(default=4, ge=0, le=20)
    detector_diversity_cap: float = Field(default=8, ge=0, le=40)
    temporal_points: float = Field(default=5, ge=0, le=20)
    repetition_points: float = Field(default=2, ge=0, le=20)
    repetition_cap: float = Field(default=6, ge=0, le=40)
    external_anchor_factor: float = Field(default=0.85, ge=0.1, le=1.0)
    bands: Bands = Field(default_factory=Bands)

    @field_validator("severity_points")
    @classmethod
    def _complete(cls, value: dict[str, float]) -> dict[str, float]:
        if set(value) != set(SEVERITY_ORDER) or any(not 0 <= v <= 100 for v in value.values()):
            raise ValueError("severity_points needs every severity, each within 0-100")
        return value


class RuleConfig(_Strict):
    id: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,63}$")]
    version: Version
    enabled: bool = True
    antecedent: Annotated[list[str], Field(min_length=1, max_length=32)]
    consequent: Annotated[list[str], Field(min_length=1, max_length=32)]
    relation: Relation
    order: Literal["antecedent_first", "any"]
    max_gap_seconds: int = Field(ge=1, le=7 * 86_400)
    strength: float = Field(ge=0, le=15)
    min_behavioral_partners_to_create: int = Field(default=0, ge=0, le=10)
    """Phase 3A: when > 0 and every match of a signal comes from this kind of rule,
    a *new* incident needs at least this many behavioral (non-intel) signals.
    Attaching to an open incident is unaffected."""

    @field_validator("antecedent", "consequent")
    @classmethod
    def _known(cls, value: list[str]) -> list[str]:
        unknown = sorted(set(value) - KNOWN_SIGNAL_RULES)
        if unknown:
            raise ValueError(f"unknown detector rules: {', '.join(unknown)}")
        return value


class CorrelationConfig(_Strict):
    config_version: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")]
    entity: EntityConfig = Field(default_factory=EntityConfig)
    processing: ProcessingConfig = Field(default_factory=ProcessingConfig)
    scoring: ScoringConfig = Field(default_factory=ScoringConfig)
    rules: Annotated[list[RuleConfig], Field(min_length=1, max_length=64)]

    @model_validator(mode="after")
    def _unique(self) -> Self:
        ids = [r.id for r in self.rules]
        if len(set(ids)) != len(ids):
            raise ValueError("rule ids must be unique")
        return self

    def rule(self, rule_id: str) -> RuleConfig | None:
        return next((r for r in self.rules if r.id == rule_id), None)

    @property
    def max_gap_seconds(self) -> int:
        return max((r.max_gap_seconds for r in self.rules if r.enabled), default=0)


class LoadedConfig(_Strict):
    config: CorrelationConfig
    sha256: str
    path: str


def parse_config(raw: bytes, path: str = "<memory>") -> LoadedConfig:
    if len(raw) > 256 * 1024:
        raise ValueError("correlation configuration file is larger than 256 KiB")
    try:
        data: dict[str, Any] = tomllib.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"correlation configuration is not valid TOML: {exc}") from exc
    return LoadedConfig(
        config=CorrelationConfig.model_validate(data),
        sha256=hashlib.sha256(raw).hexdigest(),
        path=path,
    )


def load_config(path: Path | None = None) -> LoadedConfig:
    """Read and validate the TOML file. Raises ``ValueError`` on any problem."""
    target = path or DEFAULT_CONFIG_PATH
    return parse_config(target.read_bytes(), str(target))


class CorrelatorSettings(BaseSettings):
    """Worker runtime settings (prefix ``AGNOBET_CORRELATE_``)."""

    model_config = SettingsConfigDict(
        env_prefix="AGNOBET_CORRELATE_",
        env_file=ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    config_path: Path = DEFAULT_CONFIG_PATH
    consumer_name: str = Field(default="correlator-1", pattern=r"^[a-z0-9._-]{1,64}$")
    """One active correlator (PostgreSQL advisory lock): incident decisions are serial."""
    batch_size: int = Field(default=200, ge=1, le=10_000)
    poll_seconds: float = Field(default=2.0, gt=0, le=300)
    """Idle delay before looking for newly persisted signals again."""
    retry_base_seconds: float = Field(default=0.5, gt=0)
    retry_max_seconds: float = Field(default=30.0, gt=0)


@lru_cache
def get_settings() -> CorrelatorSettings:
    return CorrelatorSettings()
