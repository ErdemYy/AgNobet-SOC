"""Bounded laboratory inbox. Payloads are retained through recovery, never ACKed in RAM."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from agnobet_api.db import Base


class SensorRunGrant(Base):
    __tablename__ = "sensor_run_grants"
    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("analysis_runs.id", ondelete="RESTRICT"), primary_key=True
    )
    sensor_id: Mapped[UUID] = mapped_column(
        ForeignKey("sensors.id", ondelete="RESTRICT"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    event_budget: Mapped[int] = mapped_column(Integer)
    accepted_events: Mapped[int] = mapped_column(Integer, default=0)
    __table_args__ = (
        CheckConstraint(
            "event_budget BETWEEN 1 AND 10000 AND accepted_events BETWEEN 0 AND event_budget",
            name="ck_sensor_grant_budget",
        ),
    )


class SensorBatchReceipt(Base):
    __tablename__ = "sensor_batch_receipts"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    credential_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("sensor_credentials.id", ondelete="RESTRICT")
    )
    sensor_id: Mapped[UUID] = mapped_column(
        ForeignKey("sensors.id", ondelete="RESTRICT"), index=True
    )
    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("sensor_run_grants.run_id", ondelete="RESTRICT")
    )
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    error_code: Mapped[str | None] = mapped_column(String(32))
    delivery_attempts: Mapped[int] = mapped_column(Integer, default=0)
    events: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','processed','dead_letter')", name="ck_sensor_receipt_status"
        ),
    )


class SensorEventKey(Base):
    __tablename__ = "sensor_event_keys"
    id: Mapped[UUID] = mapped_column(primary_key=True)
    receipt_id: Mapped[str] = mapped_column(
        ForeignKey("sensor_batch_receipts.id", ondelete="RESTRICT"), index=True
    )


class SensorIngestionCounter(Base):
    __tablename__ = "sensor_ingestion_counters"
    sensor_id: Mapped[UUID] = mapped_column(
        ForeignKey("sensors.id", ondelete="RESTRICT"), primary_key=True
    )
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_requests: Mapped[int] = mapped_column(Integer, default=0)
    accepted_batches: Mapped[int] = mapped_column(Integer, default=0)
    rejected_batches: Mapped[int] = mapped_column(Integer, default=0)
    last_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint(
            "window_requests >= 0 AND accepted_batches >= 0 AND rejected_batches >= 0",
            name="ck_sensor_counter_nonnegative",
        ),
    )
