"""Authenticated operational evidence, separate from historical observations."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from agnobet_api.db import Base


class SensorHeartbeat(Base):
    __tablename__ = "sensor_heartbeats"

    sensor_id: Mapped[UUID] = mapped_column(
        ForeignKey("sensors.id", ondelete="RESTRICT"), primary_key=True
    )
    credential_id: Mapped[UUID] = mapped_column(
        ForeignKey("sensor_credentials.id", ondelete="RESTRICT")
    )
    sequence: Mapped[int] = mapped_column(BigInteger)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (CheckConstraint("sequence >= 0", name="ck_sensor_heartbeat_sequence"),)
