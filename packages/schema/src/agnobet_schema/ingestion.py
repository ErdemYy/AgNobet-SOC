"""Untrusted batch envelope. Identity and provenance require server context.

This does not enable remote ingestion or change NetworkEvent/PCAP identifiers.
"""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from agnobet_schema.models import NetworkEvent, SensorKind


class SensorBatch(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["sensor-batch/1"]
    sensor_id: UUID
    run_id: UUID
    engine: SensorKind
    events: Annotated[tuple[NetworkEvent, ...], Field(min_length=1, max_length=100)]
