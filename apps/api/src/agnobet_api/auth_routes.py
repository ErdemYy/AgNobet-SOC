"""Authentication and administration routes (Phase 2A).

Public: ``POST /auth/login``, ``POST /auth/logout``, ``GET /auth/session``.
Admin only: users, password resets, session revocation, audit history.
All request bodies forbid unknown fields, so a payload cannot smuggle in a
role, id or hash.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from agnobet_api.audit import audit_request, name_fingerprint
from agnobet_api.auth import (
    AuthUnavailable,
    CurrentAdmin,
    WeakPassword,
    check_password_policy,
    clear_login_failures,
    clear_session_cookie,
    client_address,
    create_session,
    hash_password_async,
    load_principal,
    login_blocked,
    needs_rehash,
    record_login_failure,
    require_admin,
    revoke_session,
    revoke_user_sessions,
    session_token,
    set_session_cookie,
    verify_password_async,
)
from agnobet_api.auth_models import USERNAME_PATTERN, User, UserSession
from agnobet_api.db import AuditEventRecord
from agnobet_schema.models import AuditOutcome

Username = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, pattern=USERNAME_PATTERN),
]
DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
Password = Annotated[str, StringConstraints(min_length=1, max_length=128)]
RoleName = Literal["admin", "analyst"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginRequest(_Strict):
    # Deliberately loose on the name: an invalid name gets the same generic
    # 401 as a wrong password (no enumeration via validation errors).
    username: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    password: Password


class UserOut(BaseModel):
    id: UUID
    username: str
    display_name: str
    role: str
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None
    password_changed_at: datetime


class SessionOut(BaseModel):
    user: UserOut
    csrf_token: str
    idle_expires_at: datetime
    absolute_expires_at: datetime


def _user_out(u: User) -> UserOut:
    return UserOut(
        id=u.id,
        username=u.username,
        display_name=u.display_name,
        role=u.role,
        is_active=u.is_active,
        created_at=u.created_at,
        last_login_at=u.last_login_at,
        password_changed_at=u.password_changed_at,
    )


auth_router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@auth_router.post("/login", response_model=SessionOut)
async def login(request: Request, body: LoginRequest, response: Response) -> SessionOut:
    settings, redis, engine = (
        request.app.state.settings,
        request.app.state.redis,
        request.app.state.engine,
    )
    username = body.username.strip().lower()
    client = client_address(request)
    response.headers["Cache-Control"] = "no-store"
    try:
        wait = await login_blocked(redis, settings, username, client)
    except AuthUnavailable as exc:
        await audit_request(
            request, "auth.login", AuditOutcome.FAILURE,
            details={"reason": "throttle_store_unavailable", "name": name_fingerprint(username)},
        )  # fmt: skip
        raise HTTPException(status_code=503, detail="auth_unavailable") from exc
    if wait:
        await audit_request(
            request, "auth.login", AuditOutcome.DENIED,
            details={"reason": "rate_limited", "name": name_fingerprint(username)},
        )  # fmt: skip
        raise HTTPException(
            status_code=429, detail="too_many_attempts", headers={"Retry-After": str(wait)}
        )

    inactive = False
    user_id: UUID | None = None
    out: SessionOut | None = None
    # 1. Short read; the pooled connection is released before the (slow) hash.
    async with AsyncSession(engine) as session:
        found = await session.scalar(select(User).where(User.username == username))
        stored_id = found.id if found else None
        stored_hash = found.password_hash if found else None
    # 2. Argon2id off the event loop (unknown names verify a dummy hash: same cost).
    ok = await verify_password_async(stored_hash, body.password)
    new_hash = (
        await hash_password_async(body.password)
        if ok and stored_hash is not None and needs_rehash(stored_hash)
        else None
    )
    # 3. Re-read in the write transaction. If the hash changed meanwhile
    #    (concurrent reset), the verified password is stale: treat as failure.
    async with AsyncSession(engine, expire_on_commit=False) as session, session.begin():
        user = await session.get(User, stored_id) if stored_id else None
        if user is not None and user.password_hash != stored_hash:
            ok = False
        if ok and user is not None and user.is_active:
            if new_hash is not None:
                user.password_hash = new_hash
            user.last_login_at = datetime.now(UTC)
            issued = await create_session(session, user, settings)
            out = SessionOut(
                user=_user_out(user),
                csrf_token=issued.csrf_token,
                idle_expires_at=issued.idle_expires_at,
                absolute_expires_at=issued.absolute_expires_at,
            )
            user_id = user.id
        else:
            user_id = user.id if user else None
            inactive = bool(ok and user is not None and not user.is_active)

    if out is None:
        try:
            await record_login_failure(redis, settings, username, client)
        except AuthUnavailable as exc:
            raise HTTPException(status_code=503, detail="auth_unavailable") from exc
        await audit_request(
            request, "auth.login", AuditOutcome.FAILURE,
            actor_id=str(user_id) if user_id else "anonymous",
            details={
                "reason": "inactive_account" if inactive else "invalid_credentials",
                "name": name_fingerprint(username),
            },
        )  # fmt: skip
        raise HTTPException(status_code=401, detail="invalid_credentials")

    await clear_login_failures(redis, username, client)
    set_session_cookie(response, settings, issued)
    await audit_request(
        request, "auth.login", AuditOutcome.SUCCESS,
        actor_id=str(user_id), target_type="user", target_id=str(user_id),
    )  # fmt: skip
    return out


@auth_router.post("/logout", status_code=204)
async def logout(request: Request) -> Response:
    """Revokes the presented session server-side (idempotent) and clears the cookie."""
    response = Response(status_code=204)
    token = session_token(request)
    settings = request.app.state.settings
    clear_session_cookie(response, settings)
    if token is None:
        return response
    async with (
        AsyncSession(request.app.state.engine, expire_on_commit=False) as session,
        session.begin(),
    ):
        principal = await load_principal(session, token, settings)
        revoked = await revoke_session(session, token, "logout")
    if revoked and principal is not None:
        await audit_request(
            request, "auth.logout", AuditOutcome.SUCCESS,
            actor_id=str(principal.user_id), target_type="user", target_id=str(principal.user_id),
        )  # fmt: skip
    return response


@auth_router.get("/session", response_model=SessionOut)
async def current_session(request: Request, response: Response) -> SessionOut:
    token = session_token(request)
    if token is None:
        raise HTTPException(status_code=401, detail="not_authenticated")
    async with (
        AsyncSession(request.app.state.engine, expire_on_commit=False) as session,
        session.begin(),
    ):
        principal = await load_principal(session, token, request.app.state.settings)
        user = await session.get(User, principal.user_id) if principal else None
    if principal is None or user is None:
        clear_session_cookie(response, request.app.state.settings)
        raise HTTPException(status_code=401, detail="session_expired")
    response.headers["Cache-Control"] = "no-store"
    return SessionOut(
        user=_user_out(user),
        csrf_token=principal.csrf_token,
        idle_expires_at=principal.idle_expires_at,
        absolute_expires_at=principal.absolute_expires_at,
    )


# --------------------------------------------------------------------------- admin: users


class UserCreate(_Strict):
    username: Username
    display_name: DisplayName
    role: RoleName
    password: Password


class UserUpdate(_Strict):
    display_name: DisplayName | None = None
    role: RoleName | None = None
    is_active: bool | None = None


class PasswordReset(_Strict):
    password: Password


class UserList(BaseModel):
    items: list[UserOut]


admin_router = APIRouter(
    prefix="/api/v1/admin", tags=["admin"], dependencies=[Depends(require_admin)]
)


def _weak(exc: WeakPassword) -> HTTPException:
    return HTTPException(status_code=422, detail=exc.code)


@admin_router.get("/users", response_model=UserList)
async def list_users(request: Request, admin: CurrentAdmin) -> UserList:
    async with AsyncSession(request.app.state.engine, expire_on_commit=False) as session:
        users = (await session.scalars(select(User).order_by(User.username))).all()
    return UserList(items=[_user_out(u) for u in users])


@admin_router.post("/users", response_model=UserOut, status_code=201)
async def create_user(request: Request, body: UserCreate, admin: CurrentAdmin) -> UserOut:
    try:
        check_password_policy(body.password, body.username)
    except WeakPassword as exc:
        raise _weak(exc) from exc
    now = datetime.now(UTC)
    user = User(
        id=uuid4(),
        username=body.username,
        display_name=body.display_name,
        role=body.role,
        password_hash=await hash_password_async(body.password),
        is_active=True,
        created_at=now,
        updated_at=now,
        password_changed_at=now,
        created_by=admin.user_id,
    )
    try:
        async with (
            AsyncSession(request.app.state.engine, expire_on_commit=False) as session,
            session.begin(),
        ):
            session.add(user)
    except IntegrityError as exc:
        await audit_request(
            request, "user.create", AuditOutcome.FAILURE,
            target_type="user", details={"reason": "username_taken"},
        )  # fmt: skip
        raise HTTPException(status_code=409, detail="username_taken") from exc
    await audit_request(
        request, "user.create", AuditOutcome.SUCCESS,
        target_type="user", target_id=str(user.id), details={"role": body.role},
    )  # fmt: skip
    return _user_out(user)


async def _active_admins(session: AsyncSession) -> int:
    return int(
        await session.scalar(
            select(func.count()).select_from(User).where(User.role == "admin", User.is_active)
        )
        or 0
    )


@admin_router.patch("/users/{user_id}", response_model=UserOut)
async def update_user(
    request: Request, user_id: UUID, body: UserUpdate, admin: CurrentAdmin
) -> UserOut:
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="no_changes")
    revoked = 0
    async with (
        AsyncSession(request.app.state.engine, expire_on_commit=False) as session,
        session.begin(),
    ):
        # Lock admins so two concurrent demotions cannot both pass the guard.
        await session.execute(select(User.id).where(User.role == "admin").with_for_update())
        user = await session.get(User, user_id, with_for_update=True)
        if user is None:
            raise HTTPException(status_code=404, detail="not_found")
        old_role, was_active = user.role, user.is_active
        loses_admin = (
            old_role == "admin"
            and was_active
            and (changes.get("role", old_role) != "admin" or changes.get("is_active") is False)
        )
        if loses_admin and await _active_admins(session) <= 1:
            raise HTTPException(status_code=409, detail="last_admin")
        for key, value in changes.items():
            setattr(user, key, value)
        user.updated_at = datetime.now(UTC)
        privilege_changed = user.role != old_role or (was_active and not user.is_active)
        if privilege_changed:
            # Sessions carry the old privileges: end them all.
            revoked = await revoke_user_sessions(session, user.id, "privilege_change")
        out = _user_out(user)
    details: dict[str, str | int | bool] = {f"changed.{k}": True for k in sorted(changes)}
    if "role" in changes:
        details |= {"role.old": old_role, "role.new": out.role}
    details["sessions_revoked"] = revoked
    await audit_request(
        request, "user.update", AuditOutcome.SUCCESS,
        target_type="user", target_id=str(user_id), details=details,
    )  # fmt: skip
    return out


@admin_router.post("/users/{user_id}/password", status_code=204)
async def reset_password(
    request: Request, user_id: UUID, body: PasswordReset, admin: CurrentAdmin
) -> Response:
    async with (
        AsyncSession(request.app.state.engine, expire_on_commit=False) as session,
        session.begin(),
    ):
        user = await session.get(User, user_id, with_for_update=True)
        if user is None:
            raise HTTPException(status_code=404, detail="not_found")
        try:
            check_password_policy(body.password, user.username)
        except WeakPassword as exc:
            raise _weak(exc) from exc
        now = datetime.now(UTC)
        user.password_hash = await hash_password_async(body.password)
        user.password_changed_at = user.updated_at = now
        revoked = await revoke_user_sessions(session, user.id, "password_reset")
    await audit_request(
        request, "user.password.reset", AuditOutcome.SUCCESS,
        target_type="user", target_id=str(user_id), details={"sessions_revoked": revoked},
    )  # fmt: skip
    return Response(status_code=204)


@admin_router.post("/users/{user_id}/sessions/revoke", status_code=200)
async def revoke_sessions(request: Request, user_id: UUID, admin: CurrentAdmin) -> dict[str, int]:
    async with (
        AsyncSession(request.app.state.engine, expire_on_commit=False) as session,
        session.begin(),
    ):
        if await session.get(User, user_id) is None:
            raise HTTPException(status_code=404, detail="not_found")
        revoked = await revoke_user_sessions(session, user_id, "admin_revoked")
    await audit_request(
        request, "user.sessions.revoke", AuditOutcome.SUCCESS,
        target_type="user", target_id=str(user_id), details={"sessions_revoked": revoked},
    )  # fmt: skip
    return {"revoked": revoked}


@admin_router.get("/users/{user_id}/sessions")
async def user_sessions(request: Request, user_id: UUID, admin: CurrentAdmin) -> dict[str, int]:
    now = datetime.now(UTC)
    async with AsyncSession(request.app.state.engine, expire_on_commit=False) as session:
        live = await session.scalar(
            select(func.count())
            .select_from(UserSession)
            .where(
                UserSession.user_id == user_id,
                UserSession.revoked_at.is_(None),
                UserSession.idle_expires_at > now,
                UserSession.absolute_expires_at > now,
            )
        )
    return {"active_sessions": int(live or 0)}


# --------------------------------------------------------------------------- admin: audit


class AuditItem(BaseModel):
    id: UUID
    occurred_at: datetime
    actor_type: str
    actor_id: str
    action: str
    target_type: str | None
    target_id: str | None
    outcome: str
    request_id: str | None
    details: dict[str, object]


class AuditPage(BaseModel):
    items: list[AuditItem]
    total: int
    limit: int
    offset: int


ActionFilter = Annotated[str | None, Query(pattern=r"^[a-z][a-z0-9_.]{0,127}$")]
IdFilter = Annotated[str | None, Query(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")]


@admin_router.get("/audit", response_model=AuditPage)
async def audit_history(
    request: Request,
    admin: CurrentAdmin,
    action: ActionFilter = None,
    outcome: Literal["success", "failure", "denied"] | None = None,
    actor_id: IdFilter = None,
    target_id: IdFilter = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> AuditPage:
    """Newest first. ``action`` matches a dotted prefix (``auth`` → ``auth.*``)."""
    rec = AuditEventRecord
    conds: list[ColumnElement[bool]] = []
    if action:
        conds.append((rec.action == action) | rec.action.startswith(action + ".", autoescape=True))
    if outcome:
        conds.append(rec.outcome == outcome)
    if actor_id:
        conds.append(rec.actor_id == actor_id)
    if target_id:
        conds.append(rec.target_id == target_id)
    async with AsyncSession(request.app.state.engine, expire_on_commit=False) as session:
        total = await session.scalar(select(func.count()).select_from(rec).where(*conds)) or 0
        rows = (
            await session.scalars(
                select(rec)
                .where(*conds)
                .order_by(rec.occurred_at.desc(), rec.id.desc())
                .limit(limit)
                .offset(offset)
            )
        ).all()
    return AuditPage(
        items=[
            AuditItem(
                id=r.id,
                occurred_at=r.occurred_at,
                actor_type=r.actor_type,
                actor_id=r.actor_id,
                action=r.action,
                target_type=r.target_type,
                target_id=r.target_id,
                outcome=r.outcome,
                request_id=r.request_id,
                details=dict(r.details or {}),
            )
            for r in rows
        ],
        total=int(total),
        limit=limit,
        offset=offset,
    )
