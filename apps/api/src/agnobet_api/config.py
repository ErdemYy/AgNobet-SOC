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
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[4]
PLACEHOLDER_MARKER = "CHANGE_ME"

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
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    env: Environment = "development"
    log_level: LogLevel = "INFO"
    database_url: SecretStr
    redis_url: SecretStr
    cors_origins: Annotated[tuple[str, ...], NoDecode] = ()
    dependency_timeout_seconds: float = Field(default=2.0, gt=0, le=10)
    allowed_hosts: Annotated[tuple[str, ...], NoDecode] = ("127.0.0.1", "localhost")
    """Accepted ``Host`` header values (DNS-rebinding protection)."""
    telemetry_access: TelemetryAccess = "local_only"
    """``local_only``: telemetry routes answer loopback clients only.
    ``disabled``: telemetry routes always refuse (fail closed)."""
    stream: str = Field(default=TELEMETRY_STREAM, pattern=r"^[a-z0-9:._-]{1,128}$")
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

    @model_validator(mode="after")
    def _production_rules(self) -> Settings:
        if self.env != "production":
            return self
        if any(urlsplit(o).scheme != "https" for o in self.cors_origins):
            raise ValueError("production CORS origins must use https")
        if not urlsplit(self.redis_url.get_secret_value()).password:
            raise ValueError("production redis_url must include a password")
        if self.telemetry_access != "disabled":
            # There is no authentication yet (threat model R-01): fail closed.
            raise ValueError(
                "production requires AGNOBET_TELEMETRY_ACCESS=disabled until auth exists"
            )
        return self

    @property
    def docs_enabled(self) -> bool:
        return self.env == "development"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def redact_url(url: str) -> str:
    """Return ``url`` with any password replaced, safe for logs."""
    parts = urlsplit(url)
    if parts.password is None:
        return url
    netloc = parts.netloc.replace(f":{parts.password}@", ":***@", 1)
    return parts._replace(netloc=netloc).geturl()
