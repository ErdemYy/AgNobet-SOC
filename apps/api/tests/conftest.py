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


# --------------------------------------------------------------------------- Phase 2A
# Authentication integration tests run against a throw-away PostgreSQL database
# (created and migrated to head once per test session, dropped afterwards), so
# users, sessions and the append-only audit rows they create never touch the
# developer's real database. Redis keys created by login throttling are removed.

ORIGIN = "http://127.0.0.1:3000"  # a trusted origin in the test settings
AUTH_BASE_URL = "https://127.0.0.1"
"""https so the cookie jar sends ``Secure`` cookies exactly like a browser would."""


def _alembic(url: str, *args: str) -> None:
    import subprocess
    import sys
    from pathlib import Path

    repo = Path(__file__).resolve().parents[3]
    proc = subprocess.run(  # noqa: S603 - fixed argv
        [sys.executable, "-m", "alembic", "-c", str(repo / "apps/api/alembic.ini"), *args],
        env={**os.environ, "AGNOBET_DATABASE_URL": url},
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"alembic {args} failed: {proc.stderr[-1500:]}")


@pytest.fixture(scope="session")
async def scratch_settings() -> AsyncIterator[Settings]:
    from urllib.parse import urlsplit, urlunsplit
    from uuid import uuid4

    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    if os.environ.get("AGNOBET_SKIP_INTEGRATION") == "1":
        pytest.skip("integration tests disabled via AGNOBET_SKIP_INTEGRATION=1")
    live = Settings()
    url = live.database_url.get_secret_value()
    name = f"agnobet_authtest_{uuid4().hex[:8]}"
    scratch_url = urlunsplit(urlsplit(url)._replace(path=f"/{name}"))
    admin = create_async_engine(url, isolation_level="AUTOCOMMIT")
    async with admin.connect() as c:
        await c.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        _alembic(scratch_url, "upgrade", "head")
        yield live.model_copy(
            update={
                "env": "test",
                "database_url": SecretStr(scratch_url),
                "cors_origins": (ORIGIN,),
                "session_cookie_secure": True,
            }
        )
    finally:
        async with admin.connect() as c:
            await c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        await admin.dispose()
        from redis.asyncio import Redis

        r = Redis.from_url(live.redis_url.get_secret_value())
        keys = [k async for k in r.scan_iter("agnobet:auth:fail:*")]
        if keys:
            await r.delete(*keys)
        await r.aclose()


class AuthKit:
    """Real app on the scratch DB + helpers to create users and log in."""

    def __init__(self, settings: Settings) -> None:
        import secrets

        self.settings = settings
        self.app = create_app(settings)
        self._secrets = secrets
        self._clients: list[AsyncClient] = []

    def client(self, peer: str = "127.0.0.1", origin: str | None = ORIGIN) -> AsyncClient:
        headers = {"Origin": origin} if origin else {}
        c = AsyncClient(
            transport=ASGITransport(app=self.app, client=(peer, 50000)),
            base_url=AUTH_BASE_URL,
            headers=headers,
        )
        self._clients.append(c)
        return c

    def password(self) -> str:
        return "Pw-" + self._secrets.token_urlsafe(18)

    async def user(
        self, role: str = "analyst", *, active: bool = True, password: str | None = None
    ) -> tuple[str, str]:
        """Create a user directly in the DB; returns (username, password)."""
        from datetime import UTC, datetime
        from uuid import uuid4

        from sqlalchemy.ext.asyncio import AsyncSession

        from agnobet_api.auth import hash_password
        from agnobet_api.auth_models import User

        name = f"{role}-{uuid4().hex[:10]}"
        pw = password or self.password()
        now = datetime.now(UTC)
        async with AsyncSession(self.app.state.engine) as s, s.begin():
            s.add(
                User(
                    id=uuid4(),
                    username=name,
                    display_name=name.title(),
                    role=role,
                    password_hash=hash_password(pw),
                    is_active=active,
                    created_at=now,
                    updated_at=now,
                    password_changed_at=now,
                )
            )
        return name, pw

    async def login(self, role: str = "analyst", peer: str = "127.0.0.1") -> AsyncClient:
        """A client holding a fresh session (CSRF header preset)."""
        name, pw = await self.user(role)
        c = self.client(peer)
        r = await c.post("/api/v1/auth/login", json={"username": name, "password": pw})
        assert r.status_code == 200, r.text
        c.headers["X-CSRF-Token"] = r.json()["csrf_token"]
        return c

    async def close(self) -> None:
        for c in self._clients:
            await c.aclose()


@pytest.fixture
async def kit(scratch_settings: Settings) -> AsyncIterator[AuthKit]:
    k = AuthKit(scratch_settings)
    async with k.app.router.lifespan_context(k.app):
        yield k
        await k.close()
