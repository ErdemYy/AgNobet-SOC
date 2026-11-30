"""Authentication and authorization core (Phase 2A, ADR-004).

* Passwords: Argon2id (argon2-cffi defaults, RFC 9106 low-memory profile).
* Sessions: opaque random tokens in an HttpOnly cookie; the database stores
  only SHA-256 digests. Sliding idle timeout + absolute lifetime. Revocation
  is server-side (logout, password reset, role change, deactivation).
* CSRF: every state-changing request must carry a trusted ``Origin`` (checked
  in middleware, see ``main.py``) and, when authenticated, an ``X-CSRF-Token``
  equal to ``HMAC-SHA256(session token, "agnobet-csrf-v1")``. Only a holder of
  the HttpOnly cookie can compute it (the browser gets it from
  ``GET /api/v1/auth/session``); it reveals nothing about the session token.
* Login throttling: failure counters in Redis per account (hashed name, so
  unknown names are throttled identically) and per client address. Fails
  closed (503) if Redis is unavailable.
* Authorization: ``require_user`` (401) and ``require_admin`` (403) are the
  only gates; routers attach them as dependencies (deny by default, see
  ``PUBLIC_ROUTES``).
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import hmac
import secrets
import threading
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, Response
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.audit import audit_request
from agnobet_api.auth_models import User, UserSession
from agnobet_api.config import Settings
from agnobet_schema.models import AuditOutcome

Role = Literal["admin", "analyst"]
CSRF_HEADER = "X-CSRF-Token"
UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
TOUCH_INTERVAL = timedelta(seconds=60)
"""Minimum gap between ``last_seen_at`` writes (limits DB writes per session)."""

# Routes reachable without a session. Everything else requires one; a test
# walks the app's routes and fails if a new route is unprotected.
PUBLIC_ROUTES = frozenset(
    {
        ("GET", "/health/live"),
        ("GET", "/health/ready"),
        ("GET", "/api/v1/system/info"),
        ("POST", "/api/v1/auth/login"),
        ("POST", "/api/v1/auth/logout"),  # idempotent; revokes the presented session if any
        ("GET", "/api/v1/auth/session"),  # answers 401 itself when there is no session
    }
)

_hasher = PasswordHasher()  # Argon2id, t=3, m=64 MiB, p=4
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(24))
"""Verified against when the account does not exist, so response time does not
reveal whether a username is registered."""


# --------------------------------------------------------------------------- passwords

MIN_PASSWORD = 12
MAX_PASSWORD = 128
_COMMON = frozenset(
    {
        "password1234", "passwordpassword", "123456789012", "qwertyuiopas",
        "adminadminadmin", "agnobetagnobet", "changemechangeme", "letmeinletmein",
    }
)  # fmt: skip


class WeakPassword(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def check_password_policy(password: str, username: str) -> None:
    """Length-based policy (NIST SP 800-63B style) plus obvious-weakness checks."""
    if len(password) < MIN_PASSWORD:
        raise WeakPassword("password_too_short")
    if len(password) > MAX_PASSWORD:
        raise WeakPassword("password_too_long")
    lowered = password.lower()
    if username and username.lower() in lowered:
        raise WeakPassword("password_contains_username")
    if lowered in _COMMON or len(set(password)) < 5:
        raise WeakPassword("password_too_common")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    """Constant work whether or not the account exists."""
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


# Argon2id is CPU- and memory-hard (64 MiB per call) and must never run on the
# event loop: a few concurrent logins would stall every request, telemetry
# included. The async variants run it in a worker thread (argon2-cffi releases
# the GIL) and bound the parallelism so a login flood cannot exhaust memory.
# A thread-level semaphore is used because it is not tied to an event loop.
MAX_CONCURRENT_HASHES = 4
_hash_slots = threading.BoundedSemaphore(MAX_CONCURRENT_HASHES)


def _bounded_verify(password_hash: str | None, password: str) -> bool:
    with _hash_slots:
        return verify_password(password_hash, password)


def _bounded_hash(password: str) -> str:
    with _hash_slots:
        return hash_password(password)


async def verify_password_async(password_hash: str | None, password: str) -> bool:
    return await asyncio.to_thread(_bounded_verify, password_hash, password)


async def hash_password_async(password: str) -> str:
    return await asyncio.to_thread(_bounded_hash, password)


# --------------------------------------------------------------------------- tokens


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)  # 256 bits


def csrf_for(token: str) -> str:
    return hmac.new(token.encode(), b"agnobet-csrf-v1", hashlib.sha256).hexdigest()


@dataclass(frozen=True, slots=True)
class Principal:
    user_id: UUID
    username: str
    display_name: str
    role: Role
    session_id: str
    csrf_token: str
    idle_expires_at: datetime
    absolute_expires_at: datetime

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


@dataclass(frozen=True, slots=True)
class IssuedSession:
    token: str
    csrf_token: str
    idle_expires_at: datetime
    absolute_expires_at: datetime


async def create_session(session: AsyncSession, user: User, settings: Settings) -> IssuedSession:
    """Always a brand-new session id (no fixation: nothing is reused)."""
    now = datetime.now(UTC)
    token = new_token()
    absolute = now + timedelta(hours=settings.session_absolute_hours)
    idle = min(now + timedelta(minutes=settings.session_idle_minutes), absolute)
    session.add(
        UserSession(
            id=_digest(token),
            user_id=user.id,
            created_at=now,
            last_seen_at=now,
            idle_expires_at=idle,
            absolute_expires_at=absolute,
        )
    )
    await session.flush()
    return IssuedSession(token, csrf_for(token), idle, absolute)


async def revoke_session(session: AsyncSession, token: str, reason: str) -> bool:
    res = await session.execute(
        update(UserSession)
        .where(UserSession.id == _digest(token), UserSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC), revoke_reason=reason)
    )
    return bool(res.rowcount)  # type: ignore[attr-defined]


async def revoke_user_sessions(session: AsyncSession, user_id: UUID, reason: str) -> int:
    res = await session.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC), revoke_reason=reason)
    )
    return int(res.rowcount)  # type: ignore[attr-defined]


async def load_principal(session: AsyncSession, token: str, settings: Settings) -> Principal | None:
    """Resolve a session token. Expired, revoked or deactivated → ``None``.
    Slides the idle expiry (bounded by the absolute expiry)."""
    now = datetime.now(UTC)
    row = (
        await session.execute(
            select(UserSession, User)
            .join(User, User.id == UserSession.user_id)
            .where(
                UserSession.id == _digest(token),
                UserSession.revoked_at.is_(None),
                UserSession.idle_expires_at > now,
                UserSession.absolute_expires_at > now,
                User.is_active.is_(True),
            )
        )
    ).first()
    if row is None:
        return None
    sess, user = row
    if now - sess.last_seen_at >= TOUCH_INTERVAL:
        sess.last_seen_at = now
        sess.idle_expires_at = min(
            now + timedelta(minutes=settings.session_idle_minutes), sess.absolute_expires_at
        )
    role: Role = "admin" if user.role == "admin" else "analyst"
    return Principal(
        user.id,
        user.username,
        user.display_name,
        role,
        sess.id,
        csrf_for(token),
        sess.idle_expires_at,
        sess.absolute_expires_at,
    )


# --------------------------------------------------------------------------- cookies


def set_session_cookie(response: Response, settings: Settings, issued: IssuedSession) -> None:
    max_age = int((issued.absolute_expires_at - datetime.now(UTC)).total_seconds())
    response.set_cookie(
        settings.session_cookie_name,
        issued.token,
        max_age=max_age,
        path="/",
        secure=settings.session_cookie_secure,
        httponly=True,
        samesite="strict",
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        settings.session_cookie_name,
        path="/",
        secure=settings.session_cookie_secure,
        httponly=True,
        samesite="strict",
    )


def session_token(request: Request) -> str | None:
    token = request.cookies.get(request.app.state.settings.session_cookie_name)
    if not token or len(token) > 128:
        return None
    return token


# --------------------------------------------------------------------------- login throttling


class AuthUnavailable(Exception):
    """The throttling store is unreachable; logins fail closed."""


def _keys(username: str, client: str) -> tuple[str, str]:
    name = hashlib.sha256(username.strip().lower().encode()).hexdigest()[:32]
    return f"agnobet:auth:fail:acct:{name}", f"agnobet:auth:fail:client:{client}"


async def login_blocked(redis: Redis, settings: Settings, username: str, client: str) -> int:
    """Seconds until another attempt is allowed (0 = allowed)."""
    acct, cli = _keys(username, client)
    try:
        a, c = await redis.mget(acct, cli)
        if int(a or 0) >= settings.login_max_failures_per_account:
            return max(1, int(await redis.ttl(acct)))
        if int(c or 0) >= settings.login_max_failures_per_client:
            return max(1, int(await redis.ttl(cli)))
        return 0
    except (RedisError, OSError, ValueError) as exc:
        raise AuthUnavailable from exc


async def record_login_failure(
    redis: Redis, settings: Settings, username: str, client: str
) -> None:
    acct, cli = _keys(username, client)
    try:
        pipe = redis.pipeline(transaction=True)
        for key in (acct, cli):
            pipe.incr(key)
            pipe.expire(key, settings.login_failure_window_seconds, nx=True)
        await pipe.execute()
    except (RedisError, OSError) as exc:
        raise AuthUnavailable from exc


async def clear_login_failures(redis: Redis, username: str, client: str) -> None:
    acct, _ = _keys(username, client)
    with contextlib.suppress(RedisError, OSError):  # the counter also expires on its own
        await redis.delete(acct)


# --------------------------------------------------------------------------- dependencies


def client_address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def require_user(request: Request) -> Principal:
    """401 without a valid session. For unsafe methods also enforces the
    session-bound CSRF token (403 ``csrf_failed``)."""
    token = session_token(request)
    if token is None:
        raise HTTPException(status_code=401, detail="not_authenticated")
    async with auth_transaction(request) as session:
        principal = await load_principal(session, token, request.app.state.settings)
    if principal is None:
        raise HTTPException(status_code=401, detail="session_expired")
    if request.method in UNSAFE_METHODS:
        presented = request.headers.get(CSRF_HEADER, "")
        if not presented or not hmac.compare_digest(presented, principal.csrf_token):
            raise HTTPException(status_code=403, detail="csrf_failed")
    request.state.principal = principal
    return principal


@contextlib.asynccontextmanager
async def auth_transaction(request: Request) -> AsyncIterator[AsyncSession]:
    """Bound pool waits and session queries during a database outage."""
    state = request.app.state
    try:
        async with (
            asyncio.timeout(state.settings.dependency_timeout_seconds),
            AsyncSession(state.engine, expire_on_commit=False) as session,
            session.begin(),
        ):
            yield session
    except (SQLAlchemyError, OSError) as exc:
        raise HTTPException(status_code=503, detail="auth_unavailable") from exc


async def require_admin(
    request: Request, principal: Annotated[Principal, Depends(require_user)]
) -> Principal:
    if not principal.is_admin:
        route = request.scope.get("route")
        await audit_request(
            request,
            "access.denied",
            AuditOutcome.DENIED,
            details={
                "required_role": "admin",
                "method": request.method,
                "route": str(getattr(route, "path", "unknown")),
            },
        )
        raise HTTPException(status_code=403, detail="forbidden")
    return principal


CurrentUser = Annotated[Principal, Depends(require_user)]
CurrentAdmin = Annotated[Principal, Depends(require_admin)]
