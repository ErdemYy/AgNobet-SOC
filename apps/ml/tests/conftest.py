"""ML integration fixtures: a throw-away PostgreSQL database per test
*module* (created, migrated to head, dropped), so modules never see each
other's rows. The developer's database and the shared ``agnobet_test``
database are never touched: the only database ever dropped is the one this
fixture created, whose random name it generated itself."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from agnobet_api.config import Settings

REPO = Path(__file__).resolve().parents[3]


def _alembic(url: str, *args: str) -> None:
    proc = subprocess.run(  # noqa: S603 - fixed argv
        [sys.executable, "-m", "alembic", "-c", str(REPO / "apps/api/alembic.ini"), *args],
        env={**os.environ, "AGNOBET_DATABASE_URL": url},
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"alembic {args} failed: {proc.stderr[-1500:]}")


SCRATCH_PREFIX = "agnobet_mltest_"


@pytest.fixture(scope="module")
async def scratch_url() -> AsyncIterator[str]:
    if os.environ.get("AGNOBET_SKIP_INTEGRATION") == "1":
        pytest.skip("integration tests disabled via AGNOBET_SKIP_INTEGRATION=1")
    url = Settings().database_url.get_secret_value()
    name = f"{SCRATCH_PREFIX}{uuid4().hex[:8]}"
    assert name != urlsplit(url).path.lstrip("/")  # never the configured database
    scratch = urlunsplit(urlsplit(url)._replace(path=f"/{name}"))
    admin = create_async_engine(url, isolation_level="AUTOCOMMIT")
    async with admin.connect() as c:
        await c.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        _alembic(scratch, "upgrade", "head")
        yield scratch
    finally:
        async with admin.connect() as c:
            await c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        await admin.dispose()


@pytest.fixture
async def db(scratch_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(scratch_url, pool_size=5)
    try:
        yield engine
    finally:
        await engine.dispose()
