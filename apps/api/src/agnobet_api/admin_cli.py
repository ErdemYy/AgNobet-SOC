"""``agnobet-admin`` — local administration that needs shell + database access.

    agnobet-admin bootstrap --username NAME [--display-name TEXT] [--password-stdin]
    agnobet-admin reset-password --username NAME [--password-stdin]
    agnobet-admin recover-admin --username NAME --confirm [--password-stdin]
    agnobet-admin revoke-sessions --username NAME
    agnobet-admin list-users

* There is no default account and the API never creates one at startup.
* ``bootstrap`` works only while **no administrator exists**; afterwards it
  refuses (exit 3). Concurrent bootstraps are serialised by an advisory lock.
* Passwords are read without echo (``getpass``, typed twice) or, for
  automation, as one line on stdin with ``--password-stdin``. They are never
  printed, logged or audited.
* ``recover-admin`` is the controlled local recovery path (lost password,
  demoted or deactivated last admin): it (re)activates the account as admin,
  sets a new password and revokes its sessions. Being able to run it already
  requires database credentials, i.e. local control of the deployment.
* Every command writes an audit event (actor ``system:agnobet-admin-cli``).

Exit codes: 0 ok, 2 invalid input / weak password, 3 refused, 4 not found.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import re
import sys
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.audit import write_audit
from agnobet_api.auth import WeakPassword, check_password_policy, hash_password
from agnobet_api.auth import revoke_user_sessions as _revoke
from agnobet_api.auth_models import USERNAME_PATTERN, User
from agnobet_api.config import get_settings
from agnobet_api.db import create_engine
from agnobet_schema.models import ActorType, AuditOutcome

ACTOR = "agnobet-admin-cli"
BOOTSTRAP_LOCK = 0x41474E42  # "AGNB": pg advisory lock key for bootstrap
_USERNAME = re.compile(USERNAME_PATTERN)


class CliError(Exception):
    def __init__(self, code: str, exit_code: int) -> None:
        super().__init__(code)
        self.code, self.exit_code = code, exit_code


def _out(data: dict[str, Any]) -> None:
    print(json.dumps(data, indent=2, default=str))


def read_password(from_stdin: bool, username: str) -> str:
    if from_stdin:
        password = sys.stdin.readline().rstrip("\r\n")
    else:
        password = getpass.getpass("New password: ")
        if getpass.getpass("Repeat password: ") != password:
            raise CliError("passwords_do_not_match", 2)
    try:
        check_password_policy(password, username)
    except WeakPassword as exc:
        raise CliError(exc.code, 2) from exc
    return password


def _username(raw: str) -> str:
    name = raw.strip().lower()
    if not _USERNAME.fullmatch(name):
        raise CliError("invalid_username", 2)
    return name


async def _audit(engine: AsyncEngine, action: str, user_id: object, **details: Any) -> None:
    await write_audit(
        engine,
        action=action,
        outcome=AuditOutcome.SUCCESS,
        actor_type=ActorType.SYSTEM,
        actor_id=ACTOR,
        target_type="user",
        target_id=str(user_id),
        details=details,
    )


async def bootstrap(
    engine: AsyncEngine, username: str, display_name: str | None, password: str
) -> dict[str, Any]:
    now = datetime.now(UTC)
    async with AsyncSession(engine, expire_on_commit=False) as session, session.begin():
        await session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": BOOTSTRAP_LOCK})
        admins = await session.scalar(
            select(func.count()).select_from(User).where(User.role == "admin")
        )
        if admins:
            raise CliError("already_initialized", 3)
        if await session.scalar(select(User.id).where(User.username == username)):
            raise CliError("username_taken", 3)
        user = User(
            id=uuid4(),
            username=username,
            display_name=display_name or username,
            role="admin",
            password_hash=hash_password(password),
            is_active=True,
            created_at=now,
            updated_at=now,
            password_changed_at=now,
        )
        session.add(user)
    await _audit(engine, "auth.bootstrap", user.id, role="admin")
    return {"status": "created", "user_id": user.id, "username": username, "role": "admin"}


async def _get(session: AsyncSession, username: str) -> User:
    user = await session.scalar(select(User).where(User.username == username).with_for_update())
    if user is None:
        raise CliError("not_found", 4)
    return user


async def reset_password(engine: AsyncEngine, username: str, password: str) -> dict[str, Any]:
    async with AsyncSession(engine, expire_on_commit=False) as session, session.begin():
        user = await _get(session, username)
        user.password_hash = hash_password(password)
        user.password_changed_at = user.updated_at = datetime.now(UTC)
        revoked = await _revoke(session, user.id, "password_reset")
    await _audit(engine, "user.password.reset", user.id, via="cli", sessions_revoked=revoked)
    return {"status": "password_reset", "username": username, "sessions_revoked": revoked}


async def recover_admin(engine: AsyncEngine, username: str, password: str) -> dict[str, Any]:
    async with AsyncSession(engine, expire_on_commit=False) as session, session.begin():
        user = await _get(session, username)
        old_role, was_active = user.role, user.is_active
        user.role, user.is_active = "admin", True
        user.password_hash = hash_password(password)
        user.password_changed_at = user.updated_at = datetime.now(UTC)
        revoked = await _revoke(session, user.id, "admin_recovery")
    await _audit(
        engine, "auth.recovery", user.id,
        **{"role.old": old_role, "was_active": was_active, "sessions_revoked": revoked},
    )  # fmt: skip
    return {"status": "recovered", "username": username, "role": "admin"}


async def revoke_sessions(engine: AsyncEngine, username: str) -> dict[str, Any]:
    async with AsyncSession(engine, expire_on_commit=False) as session, session.begin():
        user = await _get(session, username)
        revoked = await _revoke(session, user.id, "admin_revoked")
    await _audit(engine, "user.sessions.revoke", user.id, via="cli", sessions_revoked=revoked)
    return {"status": "revoked", "username": username, "sessions_revoked": revoked}


async def list_users(engine: AsyncEngine) -> dict[str, Any]:
    async with AsyncSession(engine) as session:
        users = (await session.scalars(select(User).order_by(User.username))).all()
    return {
        "users": [
            {
                "username": u.username,
                "role": u.role,
                "is_active": u.is_active,
                "last_login_at": u.last_login_at,
            }
            for u in users
        ]
    }


async def _run(args: argparse.Namespace) -> dict[str, Any]:
    engine = create_engine(get_settings())
    try:
        if args.cmd == "list-users":
            return await list_users(engine)
        username = _username(args.username)
        if args.cmd == "revoke-sessions":
            return await revoke_sessions(engine, username)
        if args.cmd == "recover-admin" and not args.confirm:
            raise CliError("confirmation_required", 2)
        password = read_password(args.password_stdin, username)
        if args.cmd == "bootstrap":
            return await bootstrap(engine, username, args.display_name, password)
        if args.cmd == "reset-password":
            return await reset_password(engine, username, password)
        return await recover_admin(engine, username, password)
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agnobet-admin",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("bootstrap", "reset-password", "recover-admin"):
        p = sub.add_parser(name)
        p.add_argument("--username", required=True)
        p.add_argument("--password-stdin", action="store_true", help="read one line from stdin")
        if name == "bootstrap":
            p.add_argument("--display-name")
        if name == "recover-admin":
            p.add_argument("--confirm", action="store_true", help="required acknowledgement")
    sub.add_parser("revoke-sessions").add_argument("--username", required=True)
    sub.add_parser("list-users")
    args = parser.parse_args(argv)
    try:
        _out(asyncio.run(_run(args)))
        return 0
    except CliError as exc:
        _out({"status": "error", "code": exc.code})
        return exc.exit_code


if __name__ == "__main__":
    sys.exit(main())
