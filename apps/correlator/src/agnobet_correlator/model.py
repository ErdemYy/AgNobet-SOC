"""In-memory views used by the pure correlation core (no I/O)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

SEVERITY_RANK = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}


@dataclass(frozen=True, slots=True)
class SignalView:
    """The fields of a persisted DetectionSignal that correlation may use."""

    id: UUID
    detector: str
    rule: str
    severity: str
    confidence: float
    entity_kind: str
    entity_key: str
    src_ip: str
    dst_ip: str | None
    dst_port: int | None
    domain: str | None
    window_start: datetime
    window_end: datetime
    first_observed_at: datetime
    last_observed_at: datetime
    event_ids: tuple[UUID, ...]
    sensor_ids: tuple[UUID, ...]
    run_ids: tuple[UUID, ...]
    origin: str
    mitre: tuple[str, ...]
    scope_domain: str
    """Observation domain: same origin *and* same capture (PCAP hash or live sensor set).
    Signals of different domains are never compared."""

    @property
    def rule_id(self) -> str:
        return f"{self.detector}.{self.rule}"

    @property
    def fingerprint(self) -> str:
        """Identity of the *observed behavior*, independent of the analysis run and the
        detector configuration version: the same PCAP analyzed twice yields signals with
        different ids but the same fingerprint (a duplicate, never new evidence)."""
        raw = "|".join(
            (
                self.scope_domain,
                self.detector,
                self.rule,
                self.entity_key,
                self.window_start.isoformat(),
                self.window_end.isoformat(),
            )
        )
        return hashlib.sha256(raw.encode()).hexdigest()

    @staticmethod
    def from_row(row: Any, scope_domain: str) -> SignalView:
        return SignalView(
            id=row.id,
            detector=row.detector_id,
            rule=row.rule,
            severity=row.severity,
            confidence=float(row.confidence),
            entity_kind=row.entity_kind,
            entity_key=row.entity_key,
            src_ip=str(row.src_ip),
            dst_ip=str(row.dst_ip) if row.dst_ip is not None else None,
            dst_port=row.dst_port,
            domain=row.domain,
            window_start=row.window_start,
            window_end=row.window_end,
            first_observed_at=row.first_observed_at,
            last_observed_at=row.last_observed_at,
            event_ids=tuple(row.event_ids),
            sensor_ids=tuple(sorted(row.sensor_ids, key=str)),
            run_ids=tuple(sorted(row.run_ids, key=str)),
            origin=row.origin,
            mitre=tuple(row.mitre_techniques),
            scope_domain=scope_domain,
        )


@dataclass(frozen=True, slots=True)
class Facts:
    """Observation-level facts read from the evidence of signals (bounded by the
    signals' listed event ids)."""

    contacted: dict[UUID, frozenset[str]] = field(default_factory=dict)
    """Signal id -> destination IPs of its evidence observations."""
    resolved: dict[UUID, frozenset[str]] = field(default_factory=dict)
    """Signal id -> IP addresses in DNS answers of its evidence observations."""


@dataclass(frozen=True, slots=True)
class Membership:
    incident_id: UUID
    status: str
    created_at: datetime

    @property
    def open(self) -> bool:
        return self.status in {"new", "triaged", "investigating"}
