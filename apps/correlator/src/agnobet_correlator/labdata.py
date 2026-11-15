"""Deterministic synthetic signal data for tests and benchmarks (lab only).

Builds rows for ``analysis_runs``, ``network_observations`` and
``detection_signals`` that satisfy every database constraint, always with
``lab_simulation`` provenance unless a test explicitly asks for ``derived``
to check cross-origin isolation. Never used by the worker itself.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid5

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_api.detection_models import DetectionSignalRecord
from agnobet_api.sensor_ids import NAMESPACE, offline_sensor_id
from agnobet_api.telemetry_models import AnalysisRun, NetworkObservation

LAB_NS = uuid5(NAMESPACE, "correlation-labdata")
BASE = datetime(2026, 3, 1, 9, 0, 0, tzinfo=UTC)


def lab_id(*parts: object) -> UUID:
    return uuid5(LAB_NS, "|".join(str(p) for p in parts))


@dataclass
class LabRun:
    tag: str
    origin: str = "lab_simulation"
    pcap_sha256: str = ""
    id: UUID = field(init=False)
    observations: list[dict[str, Any]] = field(default_factory=list)
    signals: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.id = lab_id("run", self.tag)
        if not self.pcap_sha256:
            self.pcap_sha256 = hashlib.sha256(f"pcap-{self.tag}".encode()).hexdigest()

    @property
    def run_row(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "status": "persisted",
            "classification": "lab_fixture"
            if self.origin == "lab_simulation"
            else "authorized_capture",
            "origin": "lab_simulation" if self.origin == "lab_simulation" else "pcap_replay",
            "pcap_name": f"{self.tag[:100]}.pcap",
            "pcap_sha256": self.pcap_sha256,
            "pcap_size_bytes": 1024,
            "pcap_format": "pcap",
            "packet_count": 10,
            "started_at": BASE,
            "engine_records": {},
            "normalization": {},
            "expected_events": 0,
            "published_events": 0,
        }

    def observation(
        self,
        src: str,
        dst: str,
        *,
        at: float,
        dport: int = 22,
        attrs: dict[str, Any] | None = None,
        kind: str = "flow",
        engine: str = "zeek",
    ) -> UUID:
        n = len(self.observations)
        oid = lab_id("obs", self.tag, n)
        ts = BASE + timedelta(seconds=at)
        self.observations.append(
            {
                "id": oid,
                "run_id": self.id,
                "schema_version": "1.1",
                "kind": kind,
                "engine": engine,
                "engine_version": "lab",
                "engine_event_type": "conn" if kind == "flow" else kind,
                "engine_record_id": None,
                "log_file": "conn.log" if kind == "flow" else f"{kind}.log",
                "line_number": n + 1,
                "record_sha256": hashlib.sha256(f"{self.tag}-{n}".encode()).hexdigest(),
                "ruleset": None,
                "observed_at": ts,
                "ingested_at": ts + timedelta(seconds=1),
                "sensor_id": offline_sensor_id(engine),
                "origin": "lab_simulation" if self.origin == "lab_simulation" else "pcap_replay",
                "is_synthetic": self.origin == "lab_simulation",
                "producer": f"{engine}-offline",
                "producer_version": "lab",
                "src_ip": src,
                "dst_ip": dst,
                "src_port": 40000 + n % 20000,
                "dst_port": dport,
                "transport": "udp" if kind == "dns" else "tcp",
                "app_protocol": "dns" if kind == "dns" else None,
                "community_id": None,
                "attributes": attrs or {},
            }
        )
        return oid

    def signal(
        self,
        detector: str,
        rule: str,
        src: str,
        *,
        start: float,
        end: float | None = None,
        window: float = 300,
        dst: str | None = None,
        dport: int | None = None,
        domain: str | None = None,
        severity: str = "medium",
        confidence: float = 0.6,
        events: list[UUID] | None = None,
        entity_kind: str | None = None,
        mitre: list[str] | None = None,
        key: str | None = None,
    ) -> UUID:
        """Signal whose observations span ``[start, end]`` seconds after BASE; the
        window is ``window`` seconds aligned on BASE."""
        end = start if end is None else end
        w0 = (start // window) * window
        sid = lab_id("sig", self.tag, detector, rule, src, dst, dport, start, key)
        if events is None:
            events = [
                self.observation(src, dst or "10.255.0.1", at=start, dport=dport or 0),
                self.observation(src, dst or "10.255.0.1", at=end, dport=dport or 0),
            ]
        entity = key or f"{src}>{dst or domain or '*'}:{dport or '*'}"
        lab = self.origin == "lab_simulation"
        self.signals.append(
            {
                "id": sid,
                "schema_version": "1.2",
                "detector_id": detector,
                "detector_version": "1.0.0",
                "config_version": "lab",
                "rule": rule,
                "severity": severity,
                "confidence": confidence,
                "entity_kind": entity_kind or ("host_pair" if dst else "host"),
                "entity_key": entity,
                "src_ip": src,
                "dst_ip": dst,
                "dst_port": dport,
                "domain": domain,
                "partition": f"run:{self.id}",
                "window_start": BASE + timedelta(seconds=w0),
                "window_end": BASE + timedelta(seconds=w0 + window),
                "first_observed_at": BASE + timedelta(seconds=start),
                "last_observed_at": BASE + timedelta(seconds=end),
                "detected_at": BASE + timedelta(seconds=w0 + window + 1),
                "event_ids": events,
                "evidence_count": len(events),
                "sensor_ids": [offline_sensor_id("zeek")],
                "run_ids": [self.id],
                "origin": "lab_simulation" if lab else "derived",
                "is_synthetic": lab,
                "mitre_techniques": mitre or [],
                "title_en": f"{detector} {rule}",
                "title_tr": f"{detector} {rule}",
                "context": {"rule": rule, "lab": True},
                "producer": "agnobet-detector",
                "producer_version": "lab",
            }
        )
        return sid

    def replayed(self, tag: str) -> LabRun:
        """The same PCAP analyzed again: new run, new ids, identical behavior."""
        other = LabRun(tag, origin=self.origin, pcap_sha256=self.pcap_sha256)
        for s in self.signals:
            copy = dict(s)
            copy["id"] = lab_id("sig", tag, s["id"])
            copy["run_ids"] = [other.id]
            copy["partition"] = f"run:{other.id}"
            other.signals.append(copy)
        return other


def _chunks(rows: list[dict[str, Any]], size: int) -> list[list[dict[str, Any]]]:
    return [rows[i : i + size] for i in range(0, len(rows), size)]


async def persist(db: AsyncEngine, run: LabRun, *, signals: list[UUID] | None = None) -> None:
    """Insert the run, its observations and (a subset of) its signals (chunked:
    PostgreSQL accepts at most 32 767 bind parameters per statement)."""
    wanted = None if signals is None else set(signals)
    async with db.begin() as conn:
        await conn.execute(insert(AnalysisRun).values(run.run_row).on_conflict_do_nothing())
        for chunk in _chunks(run.observations, 500):
            await conn.execute(insert(NetworkObservation).values(chunk).on_conflict_do_nothing())
        rows = [s for s in run.signals if wanted is None or s["id"] in wanted]
        for chunk in _chunks(rows, 500):
            await conn.execute(insert(DetectionSignalRecord).values(chunk).on_conflict_do_nothing())
