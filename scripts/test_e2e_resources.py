"""Resource guards must reject development targets before any side effect."""

import pytest

from scripts import e2e_resources as resources


@pytest.fixture
def isolated(monkeypatch):
    monkeypatch.setattr(
        resources,
        "dotenv_values",
        lambda _: {
            "AGNOBET_DATABASE_URL": "postgresql+asyncpg://dev@127.0.0.1/agnobet",
            "AGNOBET_REDIS_URL": "redis://127.0.0.1/0",
        },
    )
    monkeypatch.setenv(
        "AGNOBET_E2E_DATABASE_URL", "postgresql+asyncpg://test@127.0.0.1/agnobet_test"
    )
    monkeypatch.setenv("AGNOBET_E2E_REDIS_URL", "redis://127.0.0.1/1")
    return monkeypatch


def test_explicit_isolated_resources(isolated):
    assert resources.environment()["AGNOBET_ENV"] == "test"  # noqa: S101 -- test assertion


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("AGNOBET_E2E_DATABASE_URL", ""),
        ("AGNOBET_E2E_DATABASE_URL", "postgresql+asyncpg://test@localhost/agnobet"),
        ("AGNOBET_E2E_DATABASE_URL", "postgresql+asyncpg://test@localhost/other"),
        ("AGNOBET_E2E_REDIS_URL", ""),
        ("AGNOBET_E2E_REDIS_URL", "redis://localhost/0"),
        ("AGNOBET_E2E_REDIS_URL", "redis://localhost/16"),
    ],
)
def test_rejects_unsafe_resources(isolated, key, value):
    isolated.setenv(key, value)
    with pytest.raises(ValueError, match=r"isolated|requires"):
        resources.environment()


def test_rejects_development_named_test(isolated):
    isolated.setattr(
        resources,
        "dotenv_values",
        lambda _: {
            "AGNOBET_DATABASE_URL": "postgresql+asyncpg://dev@localhost/agnobet_test",
        },
    )
    with pytest.raises(ValueError, match="development database"):
        resources.environment()
