"""Primitives shared by every AgNobet contract.

Rules enforced here (see docs/architecture/event-pipeline.md):

* Every record carries an explicit ``schema_version`` so consumers can reject
  or migrate payloads they do not understand.
* Every timestamp is timezone-aware and normalised to UTC. Naive datetimes are
  rejected rather than guessed.
* Unknown fields are rejected (``extra="forbid"``) so typos and injected keys
  never pass silently.
* Provenance is explicit. Whether a record is synthetic is *derived* from its
  origin and cannot be set independently.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    TypeAdapter,
    ValidationInfo,
    computed_field,
    model_validator,
)

SCHEMA_VERSION: Literal["1.1"] = "1.1"
SIGNAL_SCHEMA_VERSION: Literal["1.2"] = "1.2"
INCIDENT_SCHEMA_VERSION: Literal["1.3"] = "1.3"
SchemaVersion = Literal["1.0", "1.1", "1.2", "1.3"]
"""1.0: Phase 0. 1.1: NetworkEvent.source + ssh kind (additive; 1.0 still accepted).
1.2: DetectionSignal.context (behavioral window, entity, conditions, bilingual
explanation; Phase 2B). Additive: observations stay 1.1, older signals stay valid.
1.3: IncidentCase (correlated case with a documented basis, lifecycle and
analyst disposition; Phase 2C). Only IncidentCase uses 1.3."""


def _require_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware (UTC)")
    return value.astimezone(UTC)


UtcDatetime = Annotated[datetime, AfterValidator(_require_utc)]
"""A datetime that must be timezone-aware; stored and emitted in UTC."""

_UTC_JSON_DATETIME = TypeAdapter(UtcDatetime)

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Identifier = Annotated[
    str,
    StringConstraints(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$"),
]
"""Opaque external identifier (sensor name, feed name, …). No whitespace or markup."""

Confidence = Annotated[float, Field(ge=0.0, le=1.0)]
Port = Annotated[int, Field(ge=0, le=65535)]

_MITRE_TECHNIQUE = re.compile(r"^T\d{4}(\.\d{3})?$")


def _mitre_technique(value: str) -> str:
    if not _MITRE_TECHNIQUE.fullmatch(value):
        raise ValueError("MITRE ATT&CK technique id must look like T1234 or T1234.001")
    return value


MitreTechniqueId = Annotated[str, AfterValidator(_mitre_technique)]

AttributeValue = str | int | float | bool
Attributes = Annotated[dict[Identifier, AttributeValue], Field(max_length=64)]
"""Small, flat, typed key/value bag. Nested or unbounded payloads are not allowed."""


class Severity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Origin(StrEnum):
    """Where a record ultimately came from."""

    LIVE_CAPTURE = "live_capture"
    """Observed on a real monitored network by a registered sensor."""
    PCAP_REPLAY = "pcap_replay"
    """Recorded traffic replayed through a sensor (real packets, not live)."""
    LAB_SIMULATION = "lab_simulation"
    """Generated in the isolated lab. Always synthetic."""
    EXTERNAL_FEED = "external_feed"
    """Imported from a third-party threat-intelligence source."""
    ANALYST = "analyst"
    """Entered or decided by a human analyst."""
    DERIVED = "derived"
    """Computed by an AgNobet component from other records."""


class Provenance(BaseModel):
    """Explicit record of who produced a record, from what, and when."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    origin: Origin
    producer: Identifier = Field(description="Component or person id that produced the record.")
    producer_version: ShortText | None = None
    produced_at: UtcDatetime

    @model_validator(mode="before")
    @classmethod
    def _verify_synthetic_flag(cls, data: Any, info: ValidationInfo) -> Any:
        """Accept a serialised ``is_synthetic`` (for JSON round-trips) only if it
        matches what ``origin`` implies; it can never override the origin."""
        if isinstance(data, dict) and "is_synthetic" in data:
            data = dict(data)
            claimed = data.pop("is_synthetic")
            expected = str(data.get("origin")) == Origin.LAB_SIMULATION.value
            if claimed is not expected:
                raise ValueError("is_synthetic does not match origin")
        if (
            isinstance(data, dict)
            and info.mode == "json"
            and info.context
            and info.context.get("sensor_strict_json") is True
        ):
            # A model before-validator hands this datetime to the strict Python
            # branch. Preserve native strict JSON datetime parsing explicitly;
            # the default/legacy contract behavior is otherwise unchanged.
            data = dict(data)
            data["produced_at"] = _UTC_JSON_DATETIME.validate_json(
                json.dumps(data.get("produced_at")), strict=True
            )
        return data

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_synthetic(self) -> bool:
        """True only for lab-generated data. Cannot be overridden by producers."""
        return self.origin is Origin.LAB_SIMULATION


class ContractModel(BaseModel):
    """Base for all versioned contracts."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    schema_version: SchemaVersion = SCHEMA_VERSION
