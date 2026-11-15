"""AgNobet shared data contracts."""

from agnobet_schema.common import (
    INCIDENT_SCHEMA_VERSION,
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
    IncidentCase,
    NetworkEvent,
    Sensor,
    ThreatIndicator,
)

CONTRACTS = (
    Sensor,
    NetworkEvent,
    DetectionSignal,
    Incident,
    IncidentCase,
    Evidence,
    ThreatIndicator,
    Asset,
    AuditEvent,
)

__all__ = [
    "CONTRACTS",
    "INCIDENT_SCHEMA_VERSION",
    "SCHEMA_VERSION",
    "SIGNAL_SCHEMA_VERSION",
    "Asset",
    "AuditEvent",
    "DetectionSignal",
    "Evidence",
    "Incident",
    "IncidentCase",
    "NetworkEvent",
    "Origin",
    "Provenance",
    "Sensor",
    "Severity",
    "ThreatIndicator",
]
