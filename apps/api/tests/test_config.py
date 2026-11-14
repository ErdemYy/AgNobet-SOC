from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from agnobet_api.config import Settings, redact_url

OK = {
    "database_url": "postgresql+asyncpg://u:secretpw@localhost:5432/db",
    "redis_url": "redis://:secretpw@localhost:6379/0",
}


def make(**over: Any) -> Settings:
    return Settings(_env_file=None, **{**OK, **over})


def test_valid_settings() -> None:
    s = make(cors_origins="http://localhost:3000, http://127.0.0.1:3000/")
    assert s.cors_origins == ("http://localhost:3000", "http://127.0.0.1:3000")
    assert s.docs_enabled is True


def test_secrets_not_in_repr() -> None:
    s = make()
    assert "secretpw" not in repr(s)
    assert "secretpw" not in str(s.model_dump())


@pytest.mark.parametrize(
    "origin", ["*", "http://*.example.org", "ftp://x", "http://x/path", "nohost"]
)
def test_bad_cors_rejected(origin: str) -> None:
    with pytest.raises(ValidationError):
        make(cors_origins=origin)


def test_placeholder_secret_rejected() -> None:
    with pytest.raises(ValidationError, match="CHANGE_ME"):
        make(database_url="postgresql+asyncpg://u:CHANGE_ME_x@localhost/db")
    with pytest.raises(ValidationError, match="CHANGE_ME"):
        make(redis_url="redis://:CHANGE_ME_x@localhost:6379/0")


def test_wrong_driver_rejected() -> None:
    with pytest.raises(ValidationError, match="asyncpg"):
        make(database_url="postgresql://u:p@localhost/db")


def test_missing_required_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_production_rules() -> None:
    with pytest.raises(ValidationError, match="https"):
        make(env="production", cors_origins="http://app.example.org")
    with pytest.raises(ValidationError, match="password"):
        make(env="production", redis_url="redis://localhost:6379/0")
    # Phase 1: unauthenticated telemetry must be explicitly disabled in production.
    with pytest.raises(ValidationError, match="TELEMETRY_ACCESS"):
        make(env="production", cors_origins="https://app.example.org")
    prod = make(
        env="production", cors_origins="https://app.example.org", telemetry_access="disabled"
    )
    assert prod.docs_enabled is False


@pytest.mark.parametrize("hosts", ["", "*", "*.example.org"])
def test_allowed_hosts_explicit(hosts: str) -> None:
    with pytest.raises(ValidationError):
        make(allowed_hosts=hosts)


def test_redact_url() -> None:
    assert redact_url("redis://:pw@h:1/0") == "redis://:***@h:1/0"
    assert redact_url("postgresql+asyncpg://u:pw@h/db") == "postgresql+asyncpg://u:***@h/db"
    assert redact_url("redis://h:1/0") == "redis://h:1/0"
