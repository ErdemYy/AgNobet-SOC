"""Security audit trail on top of the append-only ``audit_events`` table (0001).

Each record is validated by the ``AuditEvent`` contract and written in its own
transaction, so failed and denied actions are recorded even when the request
itself fails. ``details`` never contain passwords, tokens or session ids; an
unknown login name is stored only as a short SHA-256 prefix (it may be a
mistyped password).
"""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.db import record_audit_event
from agnobet_api.log import get_logger
from agnobet_schema import AuditEvent
from agnobet_schema.models import ActorType, AuditOutcome

log = get_logger("audit")
_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


def name_fingerprint(username: str) -> str:
    return "sha256:" + hashlib.sha256(username.strip().lower().encode()).hexdigest()[:16]


def _identifier(value: str | None) -> str | None:
    return value if value and _SAFE_ID.fullmatch(value) else None


async def write_audit(
    engine: AsyncEngine,
    *,
    action: str,
    outcome: AuditOutcome,
    actor_type: ActorType = ActorType.USER,
    actor_id: str = "anonymous",
    target_type: str | None = None,
    target_id: str | None = None,
    request_id: str | None = None,
    details: dict[str, Any] | None = None,
    transaction: AsyncSession | None = None,
) -> None:
    event = AuditEvent(
        id=uuid4(),
        occurred_at=datetime.now(UTC),
        actor_type=actor_type,
        actor_id=_identifier(actor_id) or "anonymous",
        action=action,
        target_type=target_type,
        target_id=_identifier(target_id),
        outcome=outcome,
        request_id=_identifier(request_id),
        details=details or {},
    )
    if transaction is not None:
        await record_audit_event(transaction, event)
    else:
        async with AsyncSession(engine) as session, session.begin():
            await record_audit_event(session, event)


async def audit_request(
    request: Request,
    action: str,
    outcome: AuditOutcome,
    *,
    actor_id: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    details: dict[str, Any] | None = None,
    transaction: AsyncSession | None = None,
) -> None:
    """Audit an HTTP action; the actor defaults to the authenticated principal."""
    principal = getattr(request.state, "principal", None)
    actor = actor_id or (str(principal.user_id) if principal else "anonymous")
    await write_audit(
        request.app.state.engine,
        action=action,
        outcome=outcome,
        actor_id=actor,
        target_type=target_type,
        target_id=target_id,
        request_id=getattr(request.state, "request_id", None),
        details={"client": request.client.host if request.client else "unknown", **(details or {})},
        transaction=transaction,
    )
