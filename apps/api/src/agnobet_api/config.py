"""Validated runtime configuration.

All settings come from environment variables prefixed ``AGNOBET_`` (or the
repository-root ``.env`` during local development). Invalid or placeholder
values fail fast at startup instead of surfacing later as runtime errors.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, PydanticBaseSettingsSource, SettingsConfigDict

from agnobet_api.runtime_secrets import RuntimeFileSecretSource

REPO_ROOT = Path(__file__).resolve().parents[4]
PLACEHOLDER_MARKER = "CHANGE_ME"

# `.env` is the shared local configuration; the optional, git-ignored
# `.env.local` overrides it (same convention as Next.js). Real environment
# variables override both.
ENV_FILES = (REPO_ROOT / ".env", REPO_ROOT / ".env.local")

Environment = Literal["development", "test", "production"]
TelemetryAccess = Literal["local_only", "disabled"]

# Redis Streams names shared by the API (read-only inspection) and agnobet-ingest.
TELEMETRY_STREAM = "agnobet:network-events:v1"
TELEMETRY_DLQ = "agnobet:network-events:dlq:v1"
TELEMETRY_GROUP = "persisters"
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AGNOBET_",
        env_file=ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (
            init_settings,
            RuntimeFileSecretSource(settings_cls),
            env_settings,
            dotenv_settings,
            file_secret_settings,
        )

    env: Environment = "development"
    log_level: LogLevel = "INFO"
    database_url: SecretStr
    redis_url: SecretStr
    worker_redis_url: SecretStr | None = None
    cors_origins: Annotated[tuple[str, ...], NoDecode] = ()
    dependency_timeout_seconds: float = Field(default=2.0, gt=0, le=10)
    allowed_hosts: Annotated[tuple[str, ...], NoDecode] = ("127.0.0.1", "localhost")
    """Accepted ``Host`` header values (DNS-rebinding protection)."""
    telemetry_access: TelemetryAccess = "local_only"
    """``local_only``: telemetry routes answer loopback clients only.
    ``disabled``: telemetry routes always refuse (fail closed)."""
    stream: str = Field(default=TELEMETRY_STREAM, pattern=r"^[a-z0-9:._-]{1,128}$")

    # ---- authentication / sessions (Phase 2A, ADR-004) ---------------------
    session_idle_minutes: int = Field(default=30, ge=5, le=240)
    """A session expires after this much inactivity (sliding)."""
    session_absolute_hours: int = Field(default=12, ge=1, le=72)
    """Hard upper bound on a session's lifetime, regardless of activity."""
    session_cookie_secure: bool = True
    """``Secure`` cookie flag (+ ``__Host-`` prefix). Only ``false`` for plain-HTTP
    development on a non-loopback host; production refuses ``false``."""
    login_max_failures_per_account: int = Field(default=5, ge=1, le=100)
    login_max_failures_per_client: int = Field(default=20, ge=1, le=1000)
    login_failure_window_seconds: int = Field(default=900, ge=60, le=86_400)
    sensor_active_window_minutes: int = Field(default=15, ge=1, le=1440)
    """A sensor is ``active`` if it produced persisted data within this window."""

    remote_ingestion_enabled: Literal[False] = False
    """General remote ingestion cannot be enabled. The separate isolated lab CLI
    needs an explicit acknowledgement and cannot serve the development DB."""
    destructive_cleanup_enabled: Literal[False] = False
    retention_observation_days: int = Field(default=90, ge=1, le=3650)
    certificate_expiry_warning_seconds: int = Field(default=86400, ge=60, le=90 * 86400)
    storage_database_budget_bytes: int = Field(default=10 * 1024**3, ge=16 * 1024**2, le=1024**4)
    storage_warning_ratio: float = Field(default=0.8, ge=0.5, le=0.99)

    @field_validator("remote_ingestion_enabled", "destructive_cleanup_enabled", mode="before")
    @classmethod
    def _disabled_mode(cls, value: object) -> object:
        # Environment values are strings; an explicit false must remain usable.
        if isinstance(value, str) and value.lower() == "false":
            return False
        return value

    ml_models_dir: Path = REPO_ROOT / "data" / "ml" / "models"
    """Local model registry directory (artifacts written only by ``agnobet-ml train``;
    the API never accepts uploads). Used to verify checksums before activation."""

    dead_letter_stream: str = Field(default=TELEMETRY_DLQ, pattern=r"^[a-z0-9:._-]{1,128}$")
    consumer_group: str = Field(default=TELEMETRY_GROUP, pattern=r"^[a-z0-9._-]{1,64}$")

    @field_validator("allowed_hosts", mode="before")
    @classmethod
    def _split_hosts(cls, value: object) -> object:
        if isinstance(value, str):
            return tuple(h.strip() for h in value.split(",") if h.strip())
        return value

    @field_validator("allowed_hosts")
    @classmethod
    def _validate_hosts(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if not value or any("*" in h for h in value):
            raise ValueError("allowed_hosts must be an explicit, non-empty list without wildcards")
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return tuple(o.strip() for o in value.split(",") if o.strip())
        return value

    @field_validator("cors_origins")
    @classmethod
    def _validate_origins(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        for origin in value:
            parts = urlsplit(origin)
            if "*" in origin:
                raise ValueError("wildcard CORS origins are not allowed")
            if parts.scheme not in {"http", "https"} or not parts.hostname:
                raise ValueError(f"invalid CORS origin: {origin!r}")
            if parts.path not in {"", "/"} or parts.query or parts.fragment:
                raise ValueError(f"CORS origin must not contain a path: {origin!r}")
        return tuple(o.rstrip("/") for o in value)

    @field_validator("database_url")
    @classmethod
    def _validate_db(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value()
        if not raw.startswith("postgresql+asyncpg://"):
            raise ValueError("database_url must use the postgresql+asyncpg:// scheme")
        if PLACEHOLDER_MARKER in raw:
            raise ValueError("database_url still contains a CHANGE_ME placeholder")
        return value

    @field_validator("redis_url")
    @classmethod
    def _validate_redis(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value()
        if urlsplit(raw).scheme not in {"redis", "rediss"}:
            raise ValueError("redis_url must use redis:// or rediss://")
        if PLACEHOLDER_MARKER in raw:
            raise ValueError("redis_url still contains a CHANGE_ME placeholder")
        return value

    @field_validator("worker_redis_url")
    @classmethod
    def _validate_worker_redis(cls, value: SecretStr | None) -> SecretStr | None:
        return cls._validate_redis(value) if value is not None else None

    @model_validator(mode="after")
    def _production_rules(self) -> Settings:
        if self.env != "production":
            return self
        if any(urlsplit(o).scheme != "https" for o in self.cors_origins):
            raise ValueError("production CORS origins must use https")
        if not urlsplit(self.redis_url.get_secret_value()).password:
            raise ValueError("production redis_url must include a password")
        if not self.cors_origins:
            raise ValueError("production requires explicit trusted origins (AGNOBET_CORS_ORIGINS)")
        if not self.session_cookie_secure:
            raise ValueError("production requires AGNOBET_SESSION_COOKIE_SECURE=true")
        if self.telemetry_access != "disabled":
            # Phase 2A: telemetry is authenticated but still must not be served
            # beyond the local machine until TLS deployment is reviewed (ADR-004).
            raise ValueError("production requires AGNOBET_TELEMETRY_ACCESS=disabled in this phase")
        return self

    @property
    def session_cookie_name(self) -> str:
        # ``__Host-`` binds the cookie to this exact host, path=/ and Secure.
        return "__Host-agnobet_session" if self.session_cookie_secure else "agnobet_session"

    @property
    def trusted_origins(self) -> frozenset[str]:
        """Origins allowed to send state-changing requests (CSRF origin check)."""
        return frozenset(self.cors_origins)

    @property
    def docs_enabled(self) -> bool:
        return self.env == "development"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def get_worker_settings() -> Settings:
    """CLI workers use a separate ACL identity; the browser API cannot XADD."""
    settings = get_settings()
    if settings.worker_redis_url is not None:
        return settings.model_copy(update={"redis_url": settings.worker_redis_url})
    return settings


def redact_url(url: str) -> str:
    """Return ``url`` with any password replaced, safe for logs."""
    parts = urlsplit(url)
    if parts.password is None:
        return url
    netloc = parts.netloc.replace(f":{parts.password}@", ":***@", 1)
    return parts._replace(netloc=netloc).geturl()
