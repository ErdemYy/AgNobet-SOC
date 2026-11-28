"""Consistent local audit checkpoint. External immutable anchoring is separate."""

import hashlib
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class AuditCheckpoint(BaseModel):
    version: Literal["audit-checkpoint/1"] = "audit-checkpoint/1"
    operation_id: UUID
    generated_at: datetime
    count: int
    sha256: str
    migration: str
    external_immutable_anchor: Literal[False] = False


async def checkpoint(session: AsyncSession) -> AuditCheckpoint:
    # Call as the FIRST statement in a fresh transaction. Streaming avoids loading
    # the entire audit trail. Timeout limits operator impact; no partial success.
    await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    await session.execute(text("SET LOCAL TIME ZONE 'UTC'"))
    await session.execute(text("SET LOCAL statement_timeout = '5000ms'"))
    migration = await session.scalar(text("SELECT version_num FROM alembic_version"))
    if not isinstance(migration, str):
        raise ValueError("migration_version_unavailable")
    digest, count = hashlib.sha256(), 0
    rows = await session.stream_scalars(
        text("SELECT to_jsonb(a)::text FROM audit_events a ORDER BY id")
    )
    async for row in rows:
        digest.update(row.encode("utf-8") + b"\n")
        count += 1
    return AuditCheckpoint(
        operation_id=uuid4(),
        generated_at=datetime.now(UTC),
        count=count,
        sha256=digest.hexdigest(),
        migration=migration,
    )
