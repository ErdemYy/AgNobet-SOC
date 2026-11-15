"""Core security data contracts (schema version 1.0).

The model deliberately separates three layers that must never be conflated:

1. **Observations** — :class:`NetworkEvent`: what a sensor saw. Facts, not judgements.
2. **Signals** — :class:`DetectionSignal`: a detector's *hypothesis* derived from one
   or more observations. A signal is never a confirmed attack; it has no verdict.
3. **Incidents** — :class:`Incident`: a correlated case built from signals. Only an
   analyst can set a non-``unconfirmed`` verdict.

Supporting entities: :class:`Sensor`, :class:`Asset`, :class:`ThreatIndicator`,
:class:`Evidence`, :class:`AuditEvent`. Semantics are documented in
``docs/architecture/event-pipeline.md``.
"""

from __future__ import annotations

import ipaddress
import re
from enum import StrEnum
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, IPvAnyAddress, StringConstraints, model_validator

from agnobet_schema.common import (
    INCIDENT_SCHEMA_VERSION,
    Attributes,
    Confidence,
    ContractModel,
    Identifier,
    LongText,
    MitreTechniqueId,
    Origin,
    Port,
    Provenance,
    Severity,
    ShortText,
    UtcDatetime,
)

Sha256Hex = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
MacAddress = Annotated[str, StringConstraints(pattern=r"^([0-9a-f]{2}:){5}[0-9a-f]{2}$")]
Hostname = Annotated[
    str,
    StringConstraints(
        to_lower=True,
        max_length=253,
        min_length=1,
        pattern=r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$",
    ),
]
ActionName = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")]


# --------------------------------------------------------------------------- sensors


class SensorKind(StrEnum):
    SURICATA = "suricata"
    ZEEK = "zeek"


class SensorStatus(StrEnum):
    REGISTERED = "registered"
    ACTIVE = "active"
    DEGRADED = "degraded"
    OFFLINE = "offline"


class Sensor(ContractModel):
    """A registered traffic sensor. Its status is reported, not assumed."""

    id: UUID
    name: Identifier
    kind: SensorKind
    hostname: Hostname
    software_version: ShortText | None = None
    status: SensorStatus = SensorStatus.REGISTERED
    registered_at: UtcDatetime
    last_seen_at: UtcDatetime | None = None

    @model_validator(mode="after")
    def _check_times(self) -> Self:
        if self.last_seen_at is not None and self.last_seen_at < self.registered_at:
            raise ValueError("last_seen_at cannot precede registered_at")
        return self


# --------------------------------------------------------------------------- observations


class NetworkEventKind(StrEnum):
    FLOW = "flow"
    DNS = "dns"
    HTTP = "http"
    TLS = "tls"
    SSH = "ssh"
    """Added in schema 1.1."""
    IDS_ALERT = "ids_alert"
    """Raw IDS output (e.g. Suricata EVE ``alert``). Still an observation until normalised."""
    OTHER = "other"


class TransportProtocol(StrEnum):
    TCP = "tcp"
    UDP = "udp"
    ICMP = "icmp"
    OTHER = "other"


LogFileName = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_.-]{0,63}$")]


class SourceRecord(ContractModel):
    """Exact pointer back to the engine record an observation was normalised from
    (schema 1.1). Lets an analyst open the raw engine log at ``log_file`` line
    ``line_number`` and verify it by ``record_sha256``."""

    engine: SensorKind
    engine_version: ShortText
    engine_event_type: Identifier = Field(description="EVE event_type or Zeek log stream.")
    engine_record_id: Annotated[str, StringConstraints(min_length=1, max_length=128)] | None = (
        Field(default=None, description="Zeek uid or Suricata flow_id, when the engine emits one.")
    )
    run_id: UUID = Field(description="Analysis run that produced the record.")
    log_file: LogFileName
    line_number: Annotated[int, Field(ge=1)]
    record_sha256: Sha256Hex = Field(description="SHA-256 of the raw log line (UTF-8, no newline).")
    pcap_sha256: Sha256Hex
    ruleset: ShortText | None = Field(default=None, description="IDS ruleset id, if any.")


class NetworkEvent(ContractModel):
    """A single raw observation reported by a sensor.

    ``observed_at`` is when the traffic happened (sensor clock); ``ingested_at`` is
    when AgNobet accepted it. Both are UTC.

    Schema 1.1 adds ``source`` (required in 1.1) and the ``ssh`` kind; 1.0
    payloads without ``source`` remain valid.
    """

    id: UUID
    kind: NetworkEventKind
    sensor_id: UUID
    observed_at: UtcDatetime
    ingested_at: UtcDatetime
    provenance: Provenance
    src_ip: IPvAnyAddress
    dst_ip: IPvAnyAddress
    src_port: Port | None = None
    dst_port: Port | None = None
    transport: TransportProtocol
    app_protocol: Identifier | None = None
    community_id: Annotated[str, StringConstraints(max_length=64)] | None = None
    attributes: Attributes = Field(default_factory=dict)
    source: SourceRecord | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.schema_version in {"1.2", "1.3"}:
            raise ValueError("schema 1.2/1.3 revise signals and incidents; events are 1.1")
        if self.schema_version == "1.0":
            if self.source is not None or self.kind is NetworkEventKind.SSH:
                raise ValueError("source and the ssh kind require schema_version 1.1")
        elif self.source is None:
            raise ValueError("schema 1.1 network events must carry a source record")
        if self.provenance.origin not in {
            Origin.LIVE_CAPTURE,
            Origin.PCAP_REPLAY,
            Origin.LAB_SIMULATION,
        }:
            raise ValueError("network events must originate from capture, replay or lab")
        if self.transport in {TransportProtocol.ICMP} and (self.src_port or self.dst_port):
            raise ValueError("ICMP events do not carry ports")
        if self.ingested_at < self.observed_at:
            # Allow small sensor clock skew but not wholesale backdating.
            skew = (self.observed_at - self.ingested_at).total_seconds()
            if skew > 300:
                raise ValueError("observed_at is more than 5 minutes after ingested_at")
        return self


# --------------------------------------------------------------------------- signals


class DetectionMethod(StrEnum):
    SIGNATURE = "signature"
    BEHAVIORAL = "behavioral"
    THREAT_INTEL = "threat_intel"
    ML_ANOMALY = "ml_anomaly"
    """Statistical/ML anomaly. Indicates *unusual*, never *malicious* on its own."""


class _Part(BaseModel):
    """Nested, versionless part of a contract (frozen, no unknown keys)."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)


DomainText = Annotated[str, StringConstraints(min_length=1, max_length=253)]
"""Untrusted domain name as observed (never resolved; rendered as text only)."""

EntityKind = Literal["host", "host_pair", "host_service", "host_domain"]


class SignalEntity(_Part):
    """What a behavioral signal is about. ``src_ip`` is always the acting host."""

    kind: EntityKind
    src_ip: IPvAnyAddress
    dst_ip: IPvAnyAddress | None = None
    dst_port: Port | None = None
    domain: DomainText | None = None


class SignalWindow(_Part):
    """Event-time window ``[start, end)`` the detector evaluated (UTC)."""

    start: UtcDatetime
    end: UtcDatetime
    first_observed_at: UtcDatetime
    last_observed_at: UtcDatetime

    @model_validator(mode="after")
    def _order(self) -> Self:
        if not self.start < self.end:
            raise ValueError("window start must precede its end")
        if not self.start <= self.first_observed_at <= self.last_observed_at < self.end:
            raise ValueError("observations must lie inside the window")
        return self


ConditionOperator = Literal[">=", "<=", ">", "<", "=="]


class TriggeredCondition(_Part):
    """One evaluated rule: ``observed <operator> threshold``."""

    id: Identifier
    metric: Identifier
    operator: ConditionOperator
    threshold: float
    observed: float
    met: bool
    required: bool = Field(description="Required for the rule (vs. a supporting indicator).")

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        o, t = self.observed, self.threshold
        actual = {">=": o >= t, "<=": o <= t, ">": o > t, "<": o < t, "==": o == t}[self.operator]
        if actual is not self.met:
            raise ValueError("met does not match observed/operator/threshold")
        return self


class BilingualText(_Part):
    en: LongText
    tr: LongText


class MitreMapping(_Part):
    technique: MitreTechniqueId
    rationale: BilingualText


class BehavioralContext(_Part):
    """Explainable context of a behavioral signal (schema 1.2).

    ``confidence_basis`` is always ``heuristic``: confidence is a documented
    rule-based score, not a statistical probability.
    """

    rule: Identifier = Field(description="Detector variant that fired, e.g. 'vertical'.")
    config_version: ShortText
    entity: SignalEntity
    window: SignalWindow
    conditions: Annotated[list[TriggeredCondition], Field(min_length=1, max_length=32)]
    metrics: Attributes = Field(default_factory=dict)
    title: BilingualText
    explanation: BilingualText
    mitre: Annotated[list[MitreMapping], Field(max_length=10)] = Field(default_factory=list)
    mitre_note: BilingualText | None = Field(
        default=None, description="Why no (or no stronger) technique is asserted."
    )
    evidence_count: Annotated[int, Field(ge=1)]
    confidence_basis: Literal["heuristic"] = "heuristic"

    @model_validator(mode="after")
    def _check(self) -> Self:
        if not any(c.required and c.met for c in self.conditions):
            raise ValueError("a signal needs at least one met required condition")
        if any(c.required and not c.met for c in self.conditions):
            raise ValueError("every required condition of a fired rule must be met")
        if not self.mitre and self.mitre_note is None:
            raise ValueError("signals without a technique must explain why")
        return self


class DetectionSignal(ContractModel):
    """A detector's hypothesis about one or more observations.

    Signals intentionally have **no verdict field**. They are inputs to
    correlation and analyst review, not conclusions.

    Schema 1.2 adds ``context``, required for behavioral signals at 1.2.
    """

    id: UUID
    method: DetectionMethod
    detector: Identifier
    detector_version: ShortText
    rule_id: Identifier | None = None
    title: ShortText
    description: LongText | None = None
    severity: Severity
    confidence: Confidence
    anomaly_score: float | None = Field(
        default=None, description="Raw model score. Only meaningful for ml_anomaly."
    )
    event_ids: Annotated[list[UUID], Field(min_length=1, max_length=1000)]
    mitre_techniques: Annotated[list[MitreTechniqueId], Field(max_length=20)] = Field(
        default_factory=list
    )
    detected_at: UtcDatetime
    provenance: Provenance
    context: BehavioralContext | None = None

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.schema_version == "1.3":
            raise ValueError("schema 1.3 is defined for incident cases only")
        if self.context is not None:
            if self.schema_version != "1.2":
                raise ValueError("context requires schema_version 1.2")
            if self.method not in {DetectionMethod.BEHAVIORAL, DetectionMethod.THREAT_INTEL}:
                # Phase 3A: indicator-match signals use the same explainable context
                # (conditions, window, entity, bilingual explanation). ML signals do not.
                raise ValueError("context is defined for behavioral and threat_intel signals")
            if self.mitre_techniques != [m.technique for m in self.context.mitre]:
                raise ValueError("mitre_techniques must match context.mitre")
            if self.context.evidence_count < len(self.event_ids):
                raise ValueError("evidence_count cannot be below the listed event ids")
        elif self.schema_version == "1.2" and self.method in {
            DetectionMethod.BEHAVIORAL,
            DetectionMethod.THREAT_INTEL,
        }:
            raise ValueError("behavioral and threat_intel signals at schema 1.2 must carry context")
        if self.anomaly_score is not None and self.method is not DetectionMethod.ML_ANOMALY:
            raise ValueError("anomaly_score is only valid for ml_anomaly signals")
        if self.method is DetectionMethod.ML_ANOMALY and self.anomaly_score is None:
            raise ValueError("ml_anomaly signals must report anomaly_score")
        if self.provenance.origin is not Origin.DERIVED and not self.provenance.is_synthetic:
            raise ValueError("detection signals must be derived (or lab-simulated)")
        return self


# --------------------------------------------------------------------------- incidents


class IncidentStatus(StrEnum):
    OPEN = "open"
    INVESTIGATING = "investigating"
    RESOLVED = "resolved"
    CLOSED = "closed"


class IncidentVerdict(StrEnum):
    UNCONFIRMED = "unconfirmed"
    TRUE_POSITIVE = "true_positive"
    FALSE_POSITIVE = "false_positive"
    BENIGN = "benign"


class Incident(ContractModel):
    """Phase 0 placeholder for a correlated case (schema 1.0-1.2), kept for
    compatibility. Superseded by :class:`IncidentCase` (1.3), which is what the
    Phase 2C correlator persists. Verdicts other than ``unconfirmed`` require
    an analyst."""

    id: UUID
    title: ShortText
    summary: LongText | None = None
    status: IncidentStatus = IncidentStatus.OPEN
    verdict: IncidentVerdict = IncidentVerdict.UNCONFIRMED
    verdict_by: Identifier | None = Field(
        default=None, description="Analyst id that set the verdict. Required unless unconfirmed."
    )
    severity: Severity
    signal_ids: Annotated[list[UUID], Field(min_length=1)]
    asset_ids: list[UUID] = Field(default_factory=list)
    mitre_techniques: Annotated[list[MitreTechniqueId], Field(max_length=50)] = Field(
        default_factory=list
    )
    created_at: UtcDatetime
    updated_at: UtcDatetime

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot precede created_at")
        confirmed = self.verdict is not IncidentVerdict.UNCONFIRMED
        if confirmed and self.verdict_by is None:
            raise ValueError("a verdict other than unconfirmed requires verdict_by (analyst)")
        if not confirmed and self.verdict_by is not None:
            raise ValueError("verdict_by must be empty while the verdict is unconfirmed")
        return self


class IncidentLifecycle(StrEnum):
    """Case lifecycle (schema 1.3). There is deliberately no ``contained`` state:
    AgNobet performs no containment, so no state may imply that a host was
    isolated or traffic blocked."""

    NEW = "new"
    TRIAGED = "triaged"
    INVESTIGATING = "investigating"
    RESOLVED = "resolved"
    CLOSED = "closed"


class IncidentDisposition(StrEnum):
    """An analyst's conclusion. Never set by a detector or the correlator."""

    TRUE_POSITIVE = "true_positive"
    FALSE_POSITIVE = "false_positive"
    BENIGN_AUTHORIZED = "benign_authorized"
    INCONCLUSIVE = "inconclusive"


class CorrelationBasis(_Part):
    """Why the case exists: the rule, its version and the observable relation
    between at least two signals."""

    rule: Identifier
    rule_version: ShortText
    config_version: ShortText
    relation: Identifier = Field(description="Entity relation that satisfied the rule.")
    explanation: BilingualText
    signal_ids: Annotated[list[UUID], Field(min_length=2, max_length=1000)]

    @model_validator(mode="after")
    def _distinct(self) -> Self:
        if len(set(self.signal_ids)) != len(self.signal_ids):
            raise ValueError("basis signals must be distinct")
        return self


class IncidentCase(ContractModel):
    """A correlated investigation case (schema 1.3).

    An incident is a hypothesis worth investigating, **not** proof of
    compromise. It must carry a documented :class:`CorrelationBasis`; its
    disposition can only be set by an analyst and is required before the case
    is resolved or closed. ``risk_score`` is a deterministic heuristic, not a
    calibrated probability.
    """

    schema_version: Literal["1.3"] = INCIDENT_SCHEMA_VERSION
    id: UUID
    title: BilingualText
    summary: BilingualText
    basis: CorrelationBasis
    status: IncidentLifecycle = IncidentLifecycle.NEW
    severity: Severity
    risk_score: Annotated[float, Field(ge=0.0, le=100.0)]
    evidence_strength: Confidence
    signal_ids: Annotated[list[UUID], Field(min_length=2, max_length=10_000)]
    mitre_techniques: Annotated[list[MitreTechniqueId], Field(max_length=50)] = Field(
        default_factory=list
    )
    first_observed_at: UtcDatetime
    last_observed_at: UtcDatetime
    created_at: UtcDatetime
    updated_at: UtcDatetime
    disposition: IncidentDisposition | None = None
    disposition_by: UUID | None = Field(default=None, description="Analyst user id.")
    provenance: Provenance

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.first_observed_at > self.last_observed_at:
            raise ValueError("first_observed_at cannot follow last_observed_at")
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot precede created_at")
        if not set(self.basis.signal_ids) <= set(self.signal_ids):
            raise ValueError("every basis signal must belong to the incident")
        if (self.disposition is None) != (self.disposition_by is None):
            raise ValueError("a disposition requires the analyst who set it")
        done = {IncidentLifecycle.RESOLVED, IncidentLifecycle.CLOSED}
        if self.status in done and self.disposition is None:
            raise ValueError("resolved or closed incidents need an analyst disposition")
        if self.provenance.origin not in {Origin.DERIVED, Origin.LAB_SIMULATION}:
            raise ValueError("incidents are derived (or lab-simulated)")
        return self


class EvidenceKind(StrEnum):
    NETWORK_EVENT = "network_event"
    DETECTION_SIGNAL = "detection_signal"
    PCAP_REFERENCE = "pcap_reference"
    ANALYST_NOTE = "analyst_note"
    EXTERNAL_REPORT = "external_report"


class Evidence(ContractModel):
    """An item attached to an incident. ``reference`` points at the artefact; the
    optional ``sha256`` pins its content for integrity checks."""

    id: UUID
    incident_id: UUID
    kind: EvidenceKind
    reference: Annotated[str, StringConstraints(min_length=1, max_length=2048)]
    sha256: Sha256Hex | None = None
    note: LongText | None = None
    collected_at: UtcDatetime
    provenance: Provenance


# --------------------------------------------------------------------------- intel & assets


class IndicatorType(StrEnum):
    IPV4 = "ipv4"
    IPV6 = "ipv6"
    DOMAIN = "domain"
    URL = "url"
    SHA256 = "sha256"


class TrafficLightProtocol(StrEnum):
    CLEAR = "clear"
    GREEN = "green"
    AMBER = "amber"
    AMBER_STRICT = "amber+strict"
    RED = "red"


_DOMAIN = re.compile(r"^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]$")


class ThreatIndicator(ContractModel):
    """An indicator of compromise from an external or analyst source."""

    id: UUID
    type: IndicatorType
    value: Annotated[str, StringConstraints(min_length=1, max_length=2048)]
    source: Identifier
    confidence: Confidence
    tlp: TrafficLightProtocol = TrafficLightProtocol.AMBER
    first_seen: UtcDatetime
    last_seen: UtcDatetime
    expires_at: UtcDatetime | None = None
    provenance: Provenance

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.last_seen < self.first_seen:
            raise ValueError("last_seen cannot precede first_seen")
        if self.provenance.origin not in {
            Origin.EXTERNAL_FEED,
            Origin.ANALYST,
            Origin.LAB_SIMULATION,
        }:
            raise ValueError("indicators come from external feeds, analysts or the lab")
        v = self.value
        match self.type:
            case IndicatorType.IPV4:
                if not isinstance(ipaddress.ip_address(v), ipaddress.IPv4Address):
                    raise ValueError("value is not an IPv4 address")
            case IndicatorType.IPV6:
                if not isinstance(ipaddress.ip_address(v), ipaddress.IPv6Address):
                    raise ValueError("value is not an IPv6 address")
            case IndicatorType.DOMAIN:
                if len(v) > 253 or not _DOMAIN.fullmatch(v):
                    raise ValueError("value is not a lowercase domain name")
            case IndicatorType.URL:
                if not v.startswith(("http://", "https://")):
                    raise ValueError("url indicators must be http(s)")
            case IndicatorType.SHA256:
                if not re.fullmatch(r"[a-f0-9]{64}", v):
                    raise ValueError("value is not a lowercase sha256 hex digest")
        return self


class AssetCriticality(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Asset(ContractModel):
    """A host on the monitored network, as currently known."""

    id: UUID
    hostname: Hostname | None = None
    ip_addresses: Annotated[list[IPvAnyAddress], Field(max_length=64)] = Field(default_factory=list)
    mac_address: MacAddress | None = None
    criticality: AssetCriticality = AssetCriticality.MEDIUM
    tags: Annotated[list[Identifier], Field(max_length=32)] = Field(default_factory=list)
    first_seen: UtcDatetime
    last_seen: UtcDatetime

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.last_seen < self.first_seen:
            raise ValueError("last_seen cannot precede first_seen")
        if self.hostname is None and not self.ip_addresses and self.mac_address is None:
            raise ValueError("an asset needs at least one of hostname, ip_addresses, mac_address")
        return self


# --------------------------------------------------------------------------- audit


class ActorType(StrEnum):
    USER = "user"
    SERVICE = "service"
    SYSTEM = "system"


class AuditOutcome(StrEnum):
    SUCCESS = "success"
    FAILURE = "failure"
    DENIED = "denied"


class AuditEvent(ContractModel):
    """An append-only record of a security-relevant action.

    ``details`` must never contain secrets, tokens or raw credentials.
    """

    id: UUID
    occurred_at: UtcDatetime
    actor_type: ActorType
    actor_id: Identifier
    action: ActionName = Field(description="Dotted verb, e.g. 'incident.verdict.set'.")
    target_type: Identifier | None = None
    target_id: Identifier | None = None
    outcome: AuditOutcome
    request_id: Identifier | None = None
    details: Attributes = Field(default_factory=dict)
