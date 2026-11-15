"""Threat-intelligence configuration (versioned TOML) and runtime settings (env).

* :class:`IntelConfig` — providers, matching and retention rules. Each
  provider URL must satisfy the outbound allowlist of its kind
  (:data:`ALLOWLIST`), checked at load time *and* again before every request.
* :class:`IntelSettings` — ``AGNOBET_INTEL_*`` environment: API keys (secret,
  never logged or stored), the lab-fixture switch, fetch limits.
"""

from __future__ import annotations

import hashlib
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal, Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from agnobet_api.config import ENV_FILES, REPO_ROOT

DEFAULT_CONFIG_PATH = REPO_ROOT / "apps" / "intel" / "config" / "intel.toml"
FIXTURE_DIR = REPO_ROOT / "apps" / "intel" / "fixtures"

Kind = Literal["feodo", "threatfox", "otx", "kev", "lab_fixture"]

# Outbound allowlist: (scheme, host, path prefix) per provider kind. Code, not config.
ALLOWLIST: dict[str, tuple[str, str, str]] = {
    "feodo": ("https", "feodotracker.abuse.ch", "/downloads/"),
    "threatfox": ("https", "threatfox-api.abuse.ch", "/api/v1/"),
    "otx": ("https", "otx.alienvault.com", "/api/v1/"),
    "kev": ("https", "raw.githubusercontent.com", "/cisagov/kev-data/"),
}
REQUIRES_KEY = {"threatfox": True, "otx": True}
LICENSES: dict[str, tuple[str, str, str]] = {
    "feodo": (
        "CC0-1.0",
        "https://abuse.ch/terms-of-use/",
        "CC0: free to use and redistribute. Attribution to abuse.ch appreciated.",
    ),
    "threatfox": (
        "abuse.ch terms (non-commercial; commercial via Spamhaus)",
        "https://abuse.ch/terms-of-use/",
        "No open license stated: do not redistribute; fair use and volume limits apply.",
    ),
    "otx": (
        "LevelBlue OTX terms of service",
        "https://otx.alienvault.com/",
        "Subject to the OTX terms of the key holder; do not redistribute pulses.",
    ),
    "kev": (
        "CC0-1.0",
        "https://github.com/cisagov/kev-data",
        "CC0 public domain (CISA). Vulnerability catalog, not network indicators.",
    ),
    "lab_fixture": (
        "AgNobet lab (synthetic)",
        "https://example.invalid/agnobet-lab",
        "Synthetic test data; documentation addresses and .test names only.",
    ),
}

ProviderId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{1,63}$")]


class _Strict(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ProviderConfig(_Strict):
    id: ProviderId
    kind: Kind
    name: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    enabled: bool = True
    url: Annotated[str, StringConstraints(min_length=1, max_length=512)]
    refresh_interval_seconds: int = Field(default=3600, ge=300, le=7 * 86_400)
    """At least 5 minutes, honouring providers' published refresh guidance."""
    stale_after_seconds: int = Field(default=172_800, ge=3600, le=366 * 86_400)
    days: int = Field(default=1, ge=1, le=7)
    """ThreatFox ``get_iocs`` look-back (the API accepts 1-7)."""
    max_pages: int = Field(default=20, ge=1, le=200)
    """OTX pagination bound per refresh."""

    @model_validator(mode="after")
    def _allowed(self) -> Self:
        if self.kind == "lab_fixture":
            if not self.url.startswith("fixture:") or "/" in self.url or "\\" in self.url:
                raise ValueError("lab_fixture urls are 'fixture:<file name>'")
            return self
        check_allowed(self.kind, self.url)
        return self


def check_allowed(kind: str, url: str) -> None:
    """Raise ``ValueError`` unless ``url`` is inside the kind's allowlist."""
    rule = ALLOWLIST.get(kind)
    parts = urlsplit(url)
    if rule is None:
        raise ValueError(f"no outbound allowlist for provider kind {kind!r}")
    scheme, host, prefix = rule
    if parts.scheme != scheme or parts.hostname != host or parts.port not in (None, 443):
        raise ValueError(f"{kind}: url must be {scheme}://{host}{prefix}...")
    if parts.username or parts.password or not parts.path.startswith(prefix) or ".." in parts.path:
        raise ValueError(f"{kind}: url path must start with {prefix}")


class MatchingConfig(_Strict):
    min_active_sources: int = Field(default=1, ge=1, le=10)
    medium_min_providers: int = Field(default=2, ge=2, le=10)
    medium_min_provider_confidence: float = Field(default=75.0, ge=0, le=100)
    max_evidence_ids: int = Field(default=200, ge=1, le=1000)
    observation_overlap_seconds: int = Field(default=300, ge=0, le=86_400)


class RetentionConfig(_Strict):
    inactive_source_days: int = Field(default=365, ge=7, le=3650)


class IntelConfig(_Strict):
    config_version: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")]
    matching: MatchingConfig = Field(default_factory=MatchingConfig)
    retention: RetentionConfig = Field(default_factory=RetentionConfig)
    providers: Annotated[list[ProviderConfig], Field(min_length=1, max_length=32)]

    @model_validator(mode="after")
    def _unique(self) -> Self:
        ids = [p.id for p in self.providers]
        if len(set(ids)) != len(ids):
            raise ValueError("provider ids must be unique")
        return self

    def provider(self, provider_id: str) -> ProviderConfig | None:
        return next((p for p in self.providers if p.id == provider_id), None)


class LoadedConfig(_Strict):
    config: IntelConfig
    sha256: str
    path: str


def parse_config(raw: bytes, path: str = "<memory>") -> LoadedConfig:
    if len(raw) > 128 * 1024:
        raise ValueError("intel configuration file is larger than 128 KiB")
    try:
        data: dict[str, Any] = tomllib.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"intel configuration is not valid TOML: {exc}") from exc
    return LoadedConfig(
        config=IntelConfig.model_validate(data), sha256=hashlib.sha256(raw).hexdigest(), path=path
    )


def load_config(path: Path | None = None) -> LoadedConfig:
    target = path or DEFAULT_CONFIG_PATH
    return parse_config(target.read_bytes(), str(target))


class IntelSettings(BaseSettings):
    """Runtime settings (prefix ``AGNOBET_INTEL_``). Keys are optional."""

    model_config = SettingsConfigDict(
        env_prefix="AGNOBET_INTEL_",
        env_file=ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    config_path: Path = DEFAULT_CONFIG_PATH
    abusech_auth_key: SecretStr | None = None
    otx_api_key: SecretStr | None = None
    lab_fixture: bool = False
    """Enable the synthetic laboratory provider (tests, lab verification)."""
    consumer_name: str = Field(default="intel-1", pattern=r"^[a-z0-9._-]{1,64}$")
    connect_timeout_seconds: float = Field(default=10.0, gt=0, le=60)
    read_timeout_seconds: float = Field(default=30.0, gt=0, le=300)
    max_response_bytes: int = Field(default=32 * 1024 * 1024, ge=1024, le=512 * 1024 * 1024)
    """Decoded bytes; also bounds decompression ("zip bombs")."""
    max_records: int = Field(default=500_000, ge=1, le=10_000_000)
    max_attempts: int = Field(default=3, ge=1, le=10)
    retry_base_seconds: float = Field(default=1.0, gt=0, le=60)
    retry_max_seconds: float = Field(default=30.0, gt=0, le=600)
    poll_seconds: float = Field(default=30.0, gt=0, le=3600)

    def key_for(self, kind: str) -> SecretStr | None:
        return {"threatfox": self.abusech_auth_key, "otx": self.otx_api_key}.get(kind)


@lru_cache
def get_settings() -> IntelSettings:
    return IntelSettings()
