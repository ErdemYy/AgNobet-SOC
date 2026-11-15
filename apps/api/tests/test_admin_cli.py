"""``agnobet-admin``: secure bootstrap and local recovery, run as a real
subprocess against a fresh scratch database (bootstrap only works while no
administrator exists)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from agnobet_api.auth import verify_password
from agnobet_api.auth_models import User
from agnobet_api.config import Settings
from agnobet_api.db import AuditEventRecord

from .conftest import _alembic

pytestmark = pytest.mark.integration

PASSWORD = "Bootstrap-Secret-" + uuid4().hex[:12]


@pytest.fixture
async def fresh_db() -> AsyncIterator[str]:
    if os.environ.get("AGNOBET_SKIP_INTEGRATION") == "1":
        pytest.skip("integration tests disabled")
    url = Settings().database_url.get_secret_value()
    name = f"agnobet_clitest_{uuid4().hex[:8]}"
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


def cli(db_url: str, *args: str, stdin: str = "") -> tuple[int, dict[str, Any], str]:
    proc = subprocess.run(  # noqa: S603 - fixed argv
        [sys.executable, "-m", "agnobet_api.admin_cli", *args],
        input=stdin,
        env={**os.environ, "AGNOBET_DATABASE_URL": db_url},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    return proc.returncode, json.loads(proc.stdout or "{}"), proc.stdout + proc.stderr


async def _users(db_url: str) -> list[User]:
    eng = create_async_engine(db_url)
    async with AsyncSession(eng) as s:
        users = list((await s.scalars(select(User))).all())
    await eng.dispose()
    return users


async def _actions(db_url: str) -> list[str]:
    eng = create_async_engine(db_url)
    async with AsyncSession(eng) as s:
        rows = list((await s.scalars(select(AuditEventRecord.action))).all())
    await eng.dispose()
    return rows


async def test_bootstrap_creates_first_admin_once(fresh_db: str) -> None:
    code, out, raw = cli(fresh_db, "bootstrap", "--username", "Root.Admin", "--password-stdin",
                         stdin=PASSWORD + "\n")  # fmt: skip
    assert code == 0, raw
    assert out["status"] == "created"
    assert out["username"] == "root.admin"
    assert PASSWORD not in raw  # never echoed
    [user] = await _users(fresh_db)
    assert user.role == "admin"
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash
    assert verify_password(user.password_hash, PASSWORD)
    assert "auth.bootstrap" in await _actions(fresh_db)

    code, out, _ = cli(fresh_db, "bootstrap", "--username", "second", "--password-stdin",
                       stdin=PASSWORD + "x\n")  # fmt: skip
    assert code == 3
    assert out == {"status": "error", "code": "already_initialized"}
    assert len(await _users(fresh_db)) == 1


@pytest.mark.parametrize(
    ("username", "password", "code"),
    [
        ("admin1", "short", "password_too_short"),
        ("admin1", "admin1-is-my-password", "password_contains_username"),
        ("x", PASSWORD, "invalid_username"),
        ("bad name", PASSWORD, "invalid_username"),
    ],
)
async def test_bootstrap_rejects_bad_input(
    fresh_db: str, username: str, password: str, code: str
) -> None:
    rc, out, _ = cli(fresh_db, "bootstrap", "--username", username, "--password-stdin",
                     stdin=password + "\n")  # fmt: skip
    assert rc == 2
    assert out == {"status": "error", "code": code}
    assert await _users(fresh_db) == []


async def test_recovery_workflow(fresh_db: str) -> None:
    cli(fresh_db, "bootstrap", "--username", "owner", "--password-stdin", stdin=PASSWORD + "\n")
    # Simulate a locked-out last admin (demoted + deactivated directly in the DB).
    eng = create_async_engine(fresh_db)
    async with AsyncSession(eng) as s, s.begin():
        await s.execute(text("UPDATE users SET role='analyst', is_active=false"))
    await eng.dispose()

    rc, out, _ = cli(fresh_db, "recover-admin", "--username", "owner", "--password-stdin",
                     stdin="Recovered-Password-77\n")  # fmt: skip
    assert rc == 2
    assert out["code"] == "confirmation_required"

    new_pw = "Recovered-Password-77"
    rc, out, raw = cli(fresh_db, "recover-admin", "--username", "owner", "--confirm",
                       "--password-stdin", stdin=new_pw + "\n")  # fmt: skip
    assert rc == 0, raw
    assert new_pw not in raw
    [user] = await _users(fresh_db)
    assert user.role == "admin"
    assert user.is_active is True
    assert verify_password(user.password_hash, new_pw)

    rc, out, _ = cli(fresh_db, "reset-password", "--username", "ghost-user", "--password-stdin",
                     stdin=new_pw + "\n")  # fmt: skip
    assert rc == 4
    assert out["code"] == "not_found"
    assert {"auth.bootstrap", "auth.recovery"} <= set(await _actions(fresh_db))


async def test_list_users_shows_no_secrets(fresh_db: str) -> None:
    cli(fresh_db, "bootstrap", "--username", "lister", "--password-stdin", stdin=PASSWORD + "\n")
    rc, out, raw = cli(fresh_db, "list-users")
    assert rc == 0
    assert [u["username"] for u in out["users"]] == ["lister"]
    assert "argon2" not in raw
    assert PASSWORD not in raw


def test_cli_never_creates_users_at_api_startup() -> None:
    """The API factory has no bootstrap path: creating the app touches no users."""
    from agnobet_api import main

    source = Path(main.__file__).read_text(encoding="utf-8")
    assert "User(" not in source
    assert "bootstrap" not in source
