"""Database engine, ORM base and persistence for audit events."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, DateTime, String, event, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import AdaptedConnection
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.pool import ConnectionPoolEntry

from agnobet_api.config import Settings
from agnobet_schema import AuditEvent


class Base(DeclarativeBase):
    pass


class AuditEventRecord(Base):
    """Append-only audit log. UPDATE and DELETE are blocked by a database trigger
    (see migration 0001)."""

    __tablename__ = "audit_events"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(8))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    actor_type: Mapped[str] = mapped_column(String(16))
    actor_id: Mapped[str] = mapped_column(String(128))
    action: Mapped[str] = mapped_column(String(128), index=True)
    target_type: Mapped[str | None] = mapped_column(String(128))
    target_id: Mapped[str | None] = mapped_column(String(128))
    outcome: Mapped[str] = mapped_column(String(16))
    request_id: Mapped[str | None] = mapped_column(String(128))
    details: Mapped[dict[str, Any]] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))


def create_engine(settings: Settings, *, enforce_runtime_identity: bool = True) -> AsyncEngine:
    engine = create_async_engine(
        settings.database_url.get_secret_value(),
        hide_parameters=True,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        connect_args={"timeout": settings.dependency_timeout_seconds},
    )
    if enforce_runtime_identity and settings.env != "test":
        event.listen(engine.sync_engine, "connect", _runtime_identity)
    return engine


def _runtime_identity(connection: AdaptedConnection, record: ConnectionPoolEntry) -> None:
    async def verify(driver: Any) -> None:
        try:
            privileged = await driver.fetchval(
                "SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication "
                "OR has_schema_privilege(current_user,'public','CREATE') "
                "OR has_table_privilege(current_user,'audit_events','TRUNCATE') "
                "FROM pg_roles WHERE rolname=current_user"
            )
        except Exception:
            raise OperationalError(
                None, None, RuntimeError("runtime_identity_check_unavailable")
            ) from None
        if privileged is not False:
            raise OperationalError(None, None, RuntimeError("runtime_privileged_role_refused"))

    connection.run_async(verify)


_COLUMNS = tuple(c.key for c in AuditEventRecord.__table__.columns)


async def record_audit_event(session: AsyncSession, event: AuditEvent) -> None:
    """Persist a validated audit event. Uses ORM parameter binding only."""
    data = event.model_dump(mode="python")
    session.add(AuditEventRecord(**{k: data[k] for k in _COLUMNS}))
    await session.flush()


async def get_audit_event(session: AsyncSession, event_id: UUID) -> AuditEvent | None:
    row = await session.scalar(select(AuditEventRecord).where(AuditEventRecord.id == event_id))
    if row is None:
        return None
    return AuditEvent.model_validate({c: getattr(row, c) for c in _COLUMNS})
