"""Authentication: login, sessions, logout, expiry, CSRF, throttling, cookies, audit.

Real PostgreSQL (scratch database) and real Redis; see ``conftest.AuthKit``.
"""

from __future__ import annotations

import asyncio
import statistics
import time
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.auth import _digest, hash_password_async, verify_password_async
from agnobet_api.auth_models import User, UserSession
from agnobet_api.db import AuditEventRecord

from .conftest import AuthKit

pytestmark = pytest.mark.integration
LOGIN = "/api/v1/auth/login"
SESSION = "/api/v1/auth/session"
LOGOUT = "/api/v1/auth/logout"


async def _audit(kit: AuthKit, action: str) -> list[AuditEventRecord]:
    async with AsyncSession(kit.app.state.engine) as s:
        return list(
            (
                await s.scalars(
                    select(AuditEventRecord)
                    .where(AuditEventRecord.action == action)
                    .order_by(AuditEventRecord.occurred_at)
                )
            ).all()
        )


def _set_cookie(headers: Any) -> str:
    return "; ".join(headers.get_list("set-cookie"))


# --------------------------------------------------------------------------- login


async def test_successful_login_sets_hardened_cookie(kit: AuthKit) -> None:
    name, pw = await kit.user("analyst")
    c = kit.client()
    r = await c.post(LOGIN, json={"username": name, "password": pw})
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["username"] == name
    assert body["user"]["role"] == "analyst"
    assert len(body["csrf_token"]) == 64
    assert body["first_login"] is True
    again = await kit.client().post(LOGIN, json={"username": name, "password": pw})
    assert again.json()["first_login"] is False
    assert "password_hash" not in r.text
    assert "$argon2" not in r.text
    assert pw not in r.text
    cookie = _set_cookie(r.headers)
    assert cookie.startswith("__Host-agnobet_session=")
    for flag in ("HttpOnly", "Secure", "Path=/", "SameSite=strict"):
        assert flag.lower() in cookie.lower()
    assert "domain=" not in cookie.lower()
    assert r.headers["cache-control"] == "no-store"
    # The session works, and only a digest of the token is stored.
    token = c.cookies.get("__Host-agnobet_session")
    assert token
    assert (await c.get(SESSION)).status_code == 200
    async with AsyncSession(kit.app.state.engine) as s:
        ids = (await s.scalars(select(UserSession.id))).all()
    assert _digest(token) in ids
    assert token not in ids


async def test_username_is_case_insensitive(kit: AuthKit) -> None:
    name, pw = await kit.user()
    r = await kit.client().post(LOGIN, json={"username": f"  {name.upper()} ", "password": pw})
    assert r.status_code == 200


async def test_invalid_password_and_unknown_account_look_identical(kit: AuthKit) -> None:
    name, _ = await kit.user()
    wrong = await kit.client(peer="127.0.1.1").post(
        LOGIN, json={"username": name, "password": "wrong-password-123"}
    )
    unknown = await kit.client(peer="127.0.1.2").post(
        LOGIN, json={"username": "no-such-user-xyz", "password": "wrong-password-123"}
    )
    invalid_name = await kit.client(peer="127.0.1.3").post(
        LOGIN, json={"username": "<script>", "password": "x"}
    )
    for r in (wrong, unknown, invalid_name):
        assert r.status_code == 401
        assert r.json() == {"error": "invalid_credentials"}
        assert "set-cookie" not in r.headers


async def test_inactive_account_cannot_log_in(kit: AuthKit) -> None:
    name, pw = await kit.user(active=False)
    r = await kit.client(peer="127.0.1.4").post(LOGIN, json={"username": name, "password": pw})
    assert r.status_code == 401
    assert r.json() == {"error": "invalid_credentials"}


async def test_unknown_account_costs_a_real_hash_verification(kit: AuthKit) -> None:
    """No timing shortcut for unknown names (both paths run Argon2id)."""
    name, _ = await kit.user()

    async def timed(username: str, peer: str) -> float:
        c = kit.client(peer=peer)
        t = time.perf_counter()
        await c.post(LOGIN, json={"username": username, "password": "wrong-password-123"})
        return time.perf_counter() - t

    known = [await timed(name, f"127.0.2.{i}") for i in range(4)]
    unknown = [await timed(f"ghost-{i}-x", f"127.0.3.{i}") for i in range(4)]
    ratio = statistics.median(unknown) / statistics.median(known)
    assert 0.4 < ratio < 2.5, ratio


@pytest.mark.parametrize(
    "body",
    [
        {"username": "a"},
        {"password": "b"},
        {"username": "a", "password": "b", "role": "admin"},
        {"username": "a", "password": "x" * 200},
    ],
)
async def test_malformed_login_rejected(kit: AuthKit, body: dict[str, str]) -> None:
    r = await kit.client(peer="127.0.4.1").post(LOGIN, json=body)
    assert r.status_code == 422
    assert "x" * 50 not in r.text  # values never echoed


async def test_bruteforce_is_throttled_per_account(kit: AuthKit) -> None:
    name, pw = await kit.user()
    limit = kit.settings.login_max_failures_per_account
    for i in range(limit):
        r = await kit.client(peer=f"127.0.5.{i}").post(
            LOGIN, json={"username": name, "password": "wrong-password-123"}
        )
        assert r.status_code == 401
    # Even the correct password is refused now, from a different client.
    r = await kit.client(peer="127.0.5.200").post(LOGIN, json={"username": name, "password": pw})
    assert r.status_code == 429
    assert r.json() == {"error": "too_many_attempts"}
    assert 0 < int(r.headers["retry-after"]) <= kit.settings.login_failure_window_seconds
    denied = [e for e in await _audit(kit, "auth.login") if e.outcome == "denied"]
    assert any(e.details.get("reason") == "rate_limited" for e in denied)


async def test_unknown_accounts_are_throttled_identically(kit: AuthKit) -> None:
    ghost = "ghost-throttle-account"
    limit = kit.settings.login_max_failures_per_account
    codes = [
        (
            await kit.client(peer=f"127.0.6.{i}").post(
                LOGIN, json={"username": ghost, "password": "wrong-password-123"}
            )
        ).status_code
        for i in range(limit + 1)
    ]
    assert codes == [401] * limit + [429]


async def test_bruteforce_is_throttled_per_client(kit: AuthKit) -> None:
    peer = "127.0.7.7"
    limit = kit.settings.login_max_failures_per_client
    for i in range(limit):
        await kit.client(peer=peer).post(
            LOGIN, json={"username": f"spray-{i}-user", "password": "wrong-password-123"}
        )
    name, pw = await kit.user()
    r = await kit.client(peer=peer).post(LOGIN, json={"username": name, "password": pw})
    assert r.status_code == 429


async def test_login_fails_closed_without_throttle_store(kit: AuthKit) -> None:
    from redis.asyncio import Redis

    real = kit.app.state.redis
    kit.app.state.redis = Redis.from_url("redis://127.0.0.1:1/0", socket_connect_timeout=0.3)
    try:
        name, pw = await kit.user()
        r = await kit.client(peer="127.0.8.1").post(LOGIN, json={"username": name, "password": pw})
        assert r.status_code == 503
        assert r.json() == {"error": "auth_unavailable"}
        assert "set-cookie" not in r.headers
    finally:
        await kit.app.state.redis.aclose()
        kit.app.state.redis = real


# --------------------------------------------------------------------------- sessions


async def test_session_endpoint_requires_session(kit: AuthKit) -> None:
    r = await kit.client().get(SESSION)
    assert r.status_code == 401
    assert r.json() == {"error": "not_authenticated"}


async def test_forged_cookie_rejected(kit: AuthKit) -> None:
    c = kit.client()
    c.cookies.set("__Host-agnobet_session", "forged-token-value", domain="127.0.0.1")
    r = await c.get(SESSION)
    assert r.status_code == 401
    assert r.json() == {"error": "session_expired"}


async def test_logout_invalidates_server_side(kit: AuthKit) -> None:
    c = await kit.login()
    token = c.cookies.get("__Host-agnobet_session")
    assert token
    r = await c.post(LOGOUT)
    assert r.status_code == 204
    assert "max-age=0" in _set_cookie(r.headers).lower()
    # Replaying the old token (e.g. a stolen copy) no longer works.
    replay = kit.client()
    replay.cookies.set("__Host-agnobet_session", token, domain="127.0.0.1")
    assert (await replay.get(SESSION)).status_code == 401
    assert (await replay.get("/api/v1/telemetry/summary")).status_code == 401
    async with AsyncSession(kit.app.state.engine) as s:
        row = await s.get(UserSession, _digest(token))
    assert row is not None
    assert row.revoked_at is not None
    assert row.revoke_reason == "logout"
    assert await _audit(kit, "auth.logout")


async def test_logout_without_session_is_harmless(kit: AuthKit) -> None:
    assert (await kit.client().post(LOGOUT)).status_code == 204


async def _expire(kit: AuthKit, token: str, **values: datetime) -> None:
    async with AsyncSession(kit.app.state.engine) as s, s.begin():
        await s.execute(
            update(UserSession).where(UserSession.id == _digest(token)).values(**values)
        )


async def test_idle_expiry(kit: AuthKit) -> None:
    c = await kit.login()
    token = c.cookies.get("__Host-agnobet_session")
    assert token
    await _expire(kit, token, idle_expires_at=datetime.now(UTC) - timedelta(seconds=1))
    r = await c.get(SESSION)
    assert r.status_code == 401
    assert r.json() == {"error": "session_expired"}


async def test_absolute_expiry_caps_sliding_renewal(kit: AuthKit) -> None:
    c = await kit.login()
    token = c.cookies.get("__Host-agnobet_session")
    assert token
    past = datetime.now(UTC) - timedelta(seconds=1)
    await _expire(kit, token, idle_expires_at=past, absolute_expires_at=past)
    assert (await c.get(SESSION)).status_code == 401


async def test_sliding_renewal(kit: AuthKit) -> None:
    c = await kit.login()
    token = c.cookies.get("__Host-agnobet_session")
    assert token
    old = datetime.now(UTC) - timedelta(minutes=10)
    await _expire(
        kit, token, last_seen_at=old, idle_expires_at=datetime.now(UTC) + timedelta(minutes=1)
    )
    assert (await c.get(SESSION)).status_code == 200
    async with AsyncSession(kit.app.state.engine) as s:
        row = await s.get(UserSession, _digest(token))
    assert row is not None
    assert row.last_seen_at > old
    assert row.idle_expires_at > datetime.now(UTC) + timedelta(minutes=20)
    assert row.idle_expires_at <= row.absolute_expires_at


async def test_each_login_gets_a_new_session(kit: AuthKit) -> None:
    name, pw = await kit.user()
    c = kit.client()
    first = (await c.post(LOGIN, json={"username": name, "password": pw})).json()["csrf_token"]
    t1 = c.cookies.get("__Host-agnobet_session")
    second = (await c.post(LOGIN, json={"username": name, "password": pw})).json()["csrf_token"]
    t2 = c.cookies.get("__Host-agnobet_session")
    assert t1 != t2
    assert first != second


async def test_deactivated_user_loses_access_immediately(kit: AuthKit) -> None:
    c = await kit.login()
    me = (await c.get(SESSION)).json()["user"]["id"]
    async with AsyncSession(kit.app.state.engine) as s, s.begin():
        await s.execute(update(User).where(User.id == me).values(is_active=False))
    assert (await c.get("/api/v1/telemetry/summary")).status_code == 401


# --------------------------------------------------------------------------- CSRF


async def test_csrf_origin_required_for_state_changes(kit: AuthKit) -> None:
    name, pw = await kit.user()
    for origin in (None, "http://evil.example", "null", "http://127.0.0.1:3001"):
        c = kit.client(origin=origin)
        r = await c.post(LOGIN, json={"username": name, "password": pw})
        assert r.status_code == 403
        assert r.json() == {"error": "csrf_origin"}


async def test_csrf_token_required_for_authenticated_writes(kit: AuthKit) -> None:
    admin = await kit.login("admin")
    good = admin.headers["X-CSRF-Token"]
    body = {"name": "csrf-probe", "kind": "zeek", "mode": "remote"}
    del admin.headers["X-CSRF-Token"]
    assert (await admin.post("/api/v1/admin/sensors", json=body)).json() == {"error": "csrf_failed"}
    admin.headers["X-CSRF-Token"] = "0" * 64
    r = await admin.post("/api/v1/admin/sensors", json=body)
    assert r.status_code == 403
    # A token from another session does not work either.
    other = await kit.login("admin")
    admin.headers["X-CSRF-Token"] = other.headers["X-CSRF-Token"]
    assert (await admin.post("/api/v1/admin/sensors", json=body)).status_code == 403
    admin.headers["X-CSRF-Token"] = good
    assert (await admin.post("/api/v1/admin/sensors", json=body)).status_code == 201


async def test_session_endpoint_reissues_same_csrf_token(kit: AuthKit) -> None:
    c = await kit.login()
    assert (await c.get(SESSION)).json()["csrf_token"] == c.headers["X-CSRF-Token"]


# --------------------------------------------------------------------------- audit


async def test_authentication_is_audited_without_secrets(kit: AuthKit) -> None:
    name, pw = await kit.user()
    await kit.client(peer="127.0.9.1").post(
        LOGIN, json={"username": name, "password": "bad-pass-123"}
    )
    ok = await kit.client(peer="127.0.9.2").post(LOGIN, json={"username": name, "password": pw})
    token = ok.cookies.get("__Host-agnobet_session")
    events = await _audit(kit, "auth.login")
    outcomes = {e.outcome for e in events}
    assert {"success", "failure"} <= outcomes
    dump = repr([(e.actor_id, e.details) for e in events])
    assert pw not in dump
    assert "bad-pass-123" not in dump
    assert token
    assert token not in dump
    assert name not in dump  # login names appear only as fingerprints


async def test_password_hashing_does_not_block_the_event_loop() -> None:
    """Argon2id runs in a worker thread: other requests keep being served."""
    ticks = 0

    async def ticker() -> None:
        nonlocal ticks
        while True:
            ticks += 1
            await asyncio.sleep(0.002)

    task = asyncio.create_task(ticker())
    await asyncio.sleep(0)
    start = ticks
    digest = await hash_password_async("an-example-passphrase")
    assert await verify_password_async(digest, "an-example-passphrase")
    assert not await verify_password_async(digest, "a-different-passphrase")
    task.cancel()
    # A blocking hash would leave the ticker stuck at its first iteration.
    assert ticks - start >= 3
