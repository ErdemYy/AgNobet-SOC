"""Detection engine: partitions, dedup, lateness, finalization, signals.

Time domains (partitions):

* Offline recordings (origin ``pcap_replay`` / ``lab_simulation``) form one
  partition per analysis run (``run:<id>``). A recording is finite and its
  engines publish in log order, not event-time order, so event time does not
  advance a watermark here. The partition is finalized when the run is
  *complete*: the run is ``published``/``persisted`` and the engine has seen as
  many distinct events as the run published. This is deterministic, so a
  replay sees the same windows. If that count is never reached (e.g. a message
  was dead-lettered), the partition is finalized after ``idle_flush_seconds``
  of processing-time silence; the outcome is counted (``finalized.idle_flush``).
* Live capture uses one partition per sensor, with watermark
  ``max event time - allowed_lateness``. Windows that end at or before the
  watermark are finalized; idle sensors are flushed the same way.

Late arrivals (an observation for an already finalized window, or for a
finalized recording) are *recorded* in ``detection_late_observations`` with
the reason, and counted. They are never silently dropped and never
re-evaluated.

Duplicates: an event id already seen in its partition is ignored (counted).
Second-engine reports of the same flow merge inside the detector state.
Signal ids are ``uuid5(detector | config version | rule | partition | entity |
window start)``. Replaying the same observations re-creates the same ids,
which the store inserts with ``ON CONFLICT DO NOTHING``.
"""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid5

from agnobet_api.sensor_ids import NAMESPACE
from agnobet_detector.base import Draft, WindowedDetector
from agnobet_detector.config import DetectorSettings, LoadedConfig
from agnobet_detector.detectors import build
from agnobet_detector.explain import MITRE_NOTES, MITRE_RATIONALE, explain
from agnobet_detector.observations import ENGINE_BIT, envelope, views
from agnobet_schema import SIGNAL_SCHEMA_VERSION, DetectionSignal, NetworkEvent
from agnobet_schema.common import Origin, Provenance
from agnobet_schema.models import (
    BehavioralContext,
    BilingualText,
    DetectionMethod,
    MitreMapping,
    SignalEntity,
    SignalWindow,
    TriggeredCondition,
)

STATE_VERSION = 1
ENGINE_VERSION = "1.0.0"
PRODUCER = "agnobet-detector"
SIGNAL_NAMESPACE = uuid5(NAMESPACE, "detection-signal")
COMPLETE_STATUSES = frozenset({"published", "persisted"})


def signal_id(
    detector: str, config_version: str, rule: str, partition: str, entity: str, window_start: int
) -> UUID:
    return uuid5(
        SIGNAL_NAMESPACE,
        f"{detector}|{config_version}|{rule}|{partition}|{entity}|{window_start}",
    )


def _dt(ts: float) -> datetime:
    return datetime.fromtimestamp(ts, UTC)


@dataclass(slots=True)
class Partition:
    offline: bool
    origin: str
    run_id: str | None
    sensors: dict[str, str] = field(default_factory=dict)
    seen: OrderedDict[str, None] = field(default_factory=OrderedDict)
    count: int = 0
    """Distinct events accepted (used for run completion)."""
    seen_overflow: bool = False
    max_ts: float | None = None
    last_activity: float = 0.0
    """Processing-time (monotonic); not checkpointed."""


@dataclass(frozen=True, slots=True)
class LateRecord:
    detector_id: str
    event_id: str
    partition: str
    observed_at: datetime
    reason: str


@dataclass(frozen=True, slots=True)
class SignalOut:
    signal: DetectionSignal
    row: dict[str, Any]


@dataclass(slots=True)
class EngineStats:
    events: int = 0
    duplicates: int = 0
    late: int = 0
    late_unrecorded: int = 0
    signals: int = 0
    finalized: dict[str, int] = field(default_factory=dict)

    def dump(self) -> dict[str, Any]:
        return {
            "events": self.events,
            "duplicates": self.duplicates,
            "late": self.late,
            "late_unrecorded": self.late_unrecorded,
            "signals": self.signals,
            "finalized": dict(self.finalized),
        }


class Engine:
    def __init__(
        self,
        loaded: LoadedConfig,
        settings: DetectorSettings,
        *,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.loaded = loaded
        self.config = loaded.config
        self.settings = settings
        self.clock = clock
        self.now = now
        self.detectors: list[WindowedDetector[Any]] = build(self.config)
        self.partitions: OrderedDict[str, Partition] = OrderedDict()
        self.closed: OrderedDict[str, list[str]] = OrderedDict()
        self.stats = EngineStats()
        self._signals: list[SignalOut] = []
        self._late: list[LateRecord] = []

    # ---- input ---------------------------------------------------------

    def process(self, event: NetworkEvent) -> str:
        env = envelope(event)
        name = env.partition
        event_id = env.event_id
        if name in self.closed:
            if event_id in set(self.closed[name]):
                self.stats.duplicates += 1
                return "duplicate"
            self._record_late(event, name, "partition_closed")
            return "late"
        part = self.partitions.get(name)
        if part is None:
            part = self._open(name, env.offline, env.origin, env.run_id or None)
        if event_id in part.seen:
            self.stats.duplicates += 1
            return "duplicate"
        part.seen[event_id] = None
        part.count += 1
        if len(part.seen) > self.settings.max_seen_ids_per_partition:
            part.seen.popitem(last=False)
            part.seen_overflow = True
        part.sensors[env.engine] = env.sensor_id
        part.last_activity = self.clock()
        self.stats.events += 1
        late = False
        for view in views(event):
            if not part.offline:
                part.max_ts = view.ts if part.max_ts is None else max(part.max_ts, view.ts)
            for det in self.detectors:
                if isinstance(view, det.view_types) and "late" in det.observe(view):
                    late = True
                    self._late_record(det.detector_id, event_id, name, view.ts, "window_finalized")
        if not part.offline and part.max_ts is not None:
            self._advance_live(name, part.max_ts - self.config.time.allowed_lateness_seconds)
        return "late" if late else "ok"

    def _open(self, name: str, offline: bool, origin: str, run_id: str | None) -> Partition:
        while len(self.partitions) >= self.settings.max_partitions:
            oldest = min(self.partitions, key=lambda p: self.partitions[p].last_activity)
            self.finalize_partition(oldest, "partition_cap")
        part = Partition(offline=offline, origin=origin, run_id=run_id if offline else None)
        self.partitions[name] = part
        return part

    def _record_late(self, event: NetworkEvent, partition: str, reason: str) -> None:
        for view in views(event):
            for det in self.detectors:
                if isinstance(view, det.view_types) and det.route(view):
                    self._late_record(det.detector_id, str(event.id), partition, view.ts, reason)

    def _late_record(
        self, detector_id: str, event_id: str, partition: str, ts: float, reason: str
    ) -> None:
        self.stats.late += 1
        if len(self._late) >= self.settings.max_late_records_per_checkpoint:
            self.stats.late_unrecorded += 1
            return
        self._late.append(LateRecord(detector_id, event_id, partition, _dt(ts), reason))

    # ---- finalization --------------------------------------------------

    def _advance_live(self, name: str, watermark: float) -> None:
        for det in self.detectors:
            self._emit(name, det, det.finalize(name, watermark))

    def finalize_partition(self, name: str, reason: str) -> None:
        part = self.partitions.pop(name, None)
        if part is None:
            return
        for det in self.detectors:
            self._emit(name, det, det.finalize(name, None), part)
            det.drop_partition(name)
        self.stats.finalized[reason] = self.stats.finalized.get(reason, 0) + 1
        if self.settings.max_closed_partitions:
            self.closed[name] = list(part.seen)
            while len(self.closed) > self.settings.max_closed_partitions:
                self.closed.popitem(last=False)

    def open_runs(self) -> list[str]:
        return [p.run_id for p in self.partitions.values() if p.offline and p.run_id]

    def complete_runs(self, runs: dict[str, tuple[str, int]]) -> list[str]:
        """Finalize recordings whose run is complete. ``runs``: id → (status, published)."""
        done: list[str] = []
        for name, part in list(self.partitions.items()):
            if not part.offline or part.run_id not in runs or part.seen_overflow:
                continue
            status, published = runs[part.run_id]
            if status in COMPLETE_STATUSES and part.count >= published:
                self.finalize_partition(name, "run_complete")
                done.append(name)
        return done

    def flush_idle(self) -> list[str]:
        now = self.clock()
        flushed: list[str] = []
        for name, part in list(self.partitions.items()):
            if now - part.last_activity < self.config.time.idle_flush_seconds:
                continue
            if part.offline:
                self.finalize_partition(name, "idle_flush")
            else:
                for det in self.detectors:
                    self._emit(name, det, det.finalize(name, None))
                part.last_activity = now
            flushed.append(name)
        return flushed

    def finish(self) -> None:
        """End of input (replay / tests): finalize every partition."""
        for name in list(self.partitions):
            self.finalize_partition(name, "end_of_input")

    # ---- output --------------------------------------------------------

    def take(self) -> tuple[list[SignalOut], list[LateRecord]]:
        signals, late = self._signals, self._late
        self._signals, self._late = [], []
        return signals, late

    def _emit(
        self,
        name: str,
        detector: WindowedDetector[Any],
        drafts: list[Draft],
        part: Partition | None = None,
    ) -> None:
        part = part or self.partitions.get(name)
        if part is None:
            return
        for draft in drafts:
            self._signals.append(self._build(name, part, detector, draft))
            self.stats.signals += 1

    def _build(
        self, name: str, part: Partition, detector: WindowedDetector[Any], d: Draft
    ) -> SignalOut:
        det_id = detector.detector_id
        records = sorted(d.records, key=lambda r: (r["t"], r["ev"][0]))
        ordered: list[str] = []
        for r in records:
            ordered.extend(e for e in r["ev"] if e not in ordered)
        engines = 0
        for r in records:
            engines |= int(r["eb"])
        sensors = sorted(
            {sid for eng, sid in part.sensors.items() if ENGINE_BIT.get(eng, 0) & engines}
        )
        first, last = records[0]["t"], records[-1]["t"]
        detected = self.now()
        title, text = explain(det_id, d.rule, d.params)
        mitre = [
            MitreMapping(technique=t, rationale=BilingualText(**MITRE_RATIONALE[f"{det_id}:{t}"]))
            for t in d.mitre
        ]
        note = BilingualText(**MITRE_NOTES[d.mitre_note]) if d.mitre_note else None
        lab = part.origin == Origin.LAB_SIMULATION.value
        context = BehavioralContext(
            rule=d.rule,
            config_version=self.config.config_version,
            entity=SignalEntity(
                kind=d.entity_kind,
                src_ip=d.src_ip,
                dst_ip=d.dst_ip,
                dst_port=d.dst_port,
                domain=d.domain,
            ),
            window=SignalWindow(
                start=_dt(d.window_start),
                end=_dt(d.window_start + d.window_seconds),
                first_observed_at=_dt(first),
                last_observed_at=_dt(last),
            ),
            conditions=[
                TriggeredCondition(
                    id=c.id,
                    metric=c.metric,
                    operator=c.operator,
                    threshold=float(c.threshold),
                    observed=float(c.observed),
                    met=c.met,
                    required=c.required,
                )
                for c in d.conditions
            ],
            metrics={k: v for k, v in d.metrics.items() if v is not None},
            title=BilingualText(**title),
            explanation=BilingualText(**text),
            mitre=mitre,
            mitre_note=note,
            evidence_count=len(ordered),
        )
        sid = signal_id(
            det_id, self.config.config_version, d.rule, name, d.entity_key, d.window_start
        )
        signal = DetectionSignal(
            schema_version=SIGNAL_SCHEMA_VERSION,
            id=sid,
            method=DetectionMethod.BEHAVIORAL,
            detector=det_id,
            detector_version=detector.version,
            rule_id=f"{det_id}.{d.rule}",
            title=title["en"],
            description=text["en"],
            severity=d.severity,
            confidence=d.confidence,
            event_ids=[UUID(e) for e in ordered[: self.settings.max_evidence_ids]],
            mitre_techniques=list(d.mitre),
            detected_at=detected,
            provenance=Provenance(
                origin=Origin.LAB_SIMULATION if lab else Origin.DERIVED,
                producer=PRODUCER,
                producer_version=ENGINE_VERSION,
                produced_at=detected,
            ),
            context=context,
        )
        row: dict[str, Any] = {
            "id": sid,
            "schema_version": SIGNAL_SCHEMA_VERSION,
            "detector_id": det_id,
            "detector_version": detector.version,
            "config_version": self.config.config_version,
            "rule": d.rule,
            "severity": d.severity.value,
            "confidence": d.confidence,
            "entity_kind": d.entity_kind,
            "entity_key": d.entity_key[:400],
            "src_ip": d.src_ip,
            "dst_ip": d.dst_ip,
            "dst_port": d.dst_port,
            "domain": d.domain,
            "partition": name,
            "window_start": context.window.start,
            "window_end": context.window.end,
            "first_observed_at": context.window.first_observed_at,
            "last_observed_at": context.window.last_observed_at,
            "detected_at": detected,
            "event_ids": list(signal.event_ids),
            "evidence_count": len(ordered),
            "sensor_ids": [UUID(s) for s in sensors],
            "run_ids": [UUID(part.run_id)] if part.run_id else [],
            "origin": signal.provenance.origin.value,
            "is_synthetic": signal.provenance.is_synthetic,
            "mitre_techniques": list(d.mitre),
            "title_en": title["en"],
            "title_tr": title["tr"],
            "context": context.model_dump(mode="json"),
            "producer": PRODUCER,
            "producer_version": ENGINE_VERSION,
        }
        return SignalOut(signal=signal, row=row)

    # ---- checkpoint ----------------------------------------------------

    def dump(self) -> dict[str, Any]:
        return {
            "v": STATE_VERSION,
            "config_version": self.config.config_version,
            "partitions": {
                name: {
                    "offline": p.offline,
                    "origin": p.origin,
                    "run_id": p.run_id,
                    "sensors": p.sensors,
                    "seen": list(p.seen),
                    "count": p.count,
                    "overflow": p.seen_overflow,
                    "max_ts": p.max_ts,
                }
                for name, p in self.partitions.items()
            },
            "closed": dict(self.closed),
            "detectors": {d.detector_id: d.dump() for d in self.detectors},
            "stats": self.stats.dump(),
        }

    def load(self, data: dict[str, Any]) -> None:
        if data.get("v") != STATE_VERSION:
            raise ValueError("checkpoint state version is not supported")
        if data.get("config_version") != self.config.config_version:
            raise ValueError("checkpoint was written with a different detector config_version")
        now = self.clock()
        self.partitions = OrderedDict(
            (
                name,
                Partition(
                    offline=bool(p["offline"]),
                    origin=str(p["origin"]),
                    run_id=p["run_id"],
                    sensors=dict(p["sensors"]),
                    seen=OrderedDict((e, None) for e in p["seen"]),
                    count=int(p["count"]),
                    seen_overflow=bool(p["overflow"]),
                    max_ts=p["max_ts"],
                    last_activity=now,
                ),
            )
            for name, p in data["partitions"].items()
        )
        self.closed = OrderedDict((k, list(v)) for k, v in data["closed"].items())
        for det in self.detectors:
            if det.detector_id in data["detectors"]:
                det.load(data["detectors"][det.detector_id])
        s = data["stats"]
        self.stats = EngineStats(
            events=s["events"],
            duplicates=s["duplicates"],
            late=s["late"],
            late_unrecorded=s["late_unrecorded"],
            signals=s["signals"],
            finalized=dict(s["finalized"]),
        )
