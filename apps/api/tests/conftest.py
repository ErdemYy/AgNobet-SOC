from __future__ import annotations

import os
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from agnobet_api.config import Settings
from agnobet_api.main import create_app

# Port 1 on loopback is never listening: a real, fast connection failure.
TEST_BASE_URL = "http://127.0.0.1"
"""Loopback name on the default Host allow-list; tests never widen the list."""

UNREACHABLE = Settings(
    _env_file=None,
    env="test",
    database_url=SecretStr("postgresql+asyncpg://u:p@127.0.0.1:1/none"),
    redis_url=SecretStr("redis://127.0.0.1:1/0"),
    cors_origins=("http://localhost:3000",),
    dependency_timeout_seconds=1.0,
)


async def _client(settings: Settings) -> AsyncIterator[AsyncClient]:
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=TEST_BASE_URL) as client:
            yield client


@pytest.fixture
def unreachable_settings() -> Settings:
    """Test settings whose dependencies are unreachable (fast, real failures)."""
    return UNREACHABLE


@pytest.fixture
async def offline_client() -> AsyncIterator[AsyncClient]:
    async for c in _client(UNREACHABLE):
        yield c


@pytest.fixture
async def dev_client() -> AsyncIterator[AsyncClient]:
    async for c in _client(UNREACHABLE.model_copy(update={"env": "development"})):
        yield c


@pytest.fixture
def live_settings() -> Settings:
    """Settings from the real environment / .env, for integration tests."""
    if os.environ.get("AGNOBET_SKIP_INTEGRATION") == "1":
        pytest.skip("integration tests disabled via AGNOBET_SKIP_INTEGRATION=1")
    try:
        return Settings()
    except Exception as exc:
        pytest.fail(
            f"integration settings invalid ({type(exc).__name__}); copy .env.example to .env"
        )
