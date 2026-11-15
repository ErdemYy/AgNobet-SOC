"""AgNobet shared data contracts."""

from agnobet_schema.common import (
    SCHEMA_VERSION,
    SIGNAL_SCHEMA_VERSION,
    Origin,
    Provenance,
    Severity,
)
from agnobet_schema.models import (
    Asset,
    AuditEvent,
    DetectionSignal,
    Evidence,
    Incident,
    NetworkEvent,
    Sensor,
    ThreatIndicator,
)

CONTRACTS = (
    Sensor,
    NetworkEvent,
    DetectionSignal,
    Incident,
    Evidence,
    ThreatIndicator,
    Asset,
    AuditEvent,
)

__all__ = [
    "CONTRACTS",
    "SCHEMA_VERSION",
    "SIGNAL_SCHEMA_VERSION",
    "Asset",
    "AuditEvent",
    "DetectionSignal",
    "Evidence",
    "Incident",
    "NetworkEvent",
    "Origin",
    "Provenance",
    "Sensor",
    "Severity",
    "ThreatIndicator",
]
