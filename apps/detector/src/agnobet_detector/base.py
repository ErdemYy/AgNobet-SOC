"""Detector base class: event-time tumbling windows with bounded state.

Window model (ADR-005 §Event time):

* Windows are tumbling, ``[k·size, (k+1)·size)`` in UTC epoch seconds. The
  alignment is fixed, so a window's identity depends only on the data and not
  on when it was processed. This makes replay deterministic.
* State is partitioned by *time domain* (``run:<id>`` for an offline recording,
  ``sensor:<id>`` for live capture), then by window, then by entity. Records
  inside an entity are keyed by their cross-engine identity, so a duplicate or
  second-engine report of the same flow merges instead of counting twice.
* Bounds: ``max_entities`` (entity-windows per partition),
  ``max_records_per_entity`` and a partition-wide record budget. Anything
  beyond them is counted (``overflow``), never silently dropped, and the
  counts are shown on the signal and the detector status.
* Finalization: :meth:`finalize` evaluates every window that ends at or before
  ``until`` (or all of them). ``finalized_until`` remembers the boundary, and
  a later observation for a finalized window is reported as *late* to the
  engine, which records it.

State is JSON-native (dicts, lists, strings, numbers) so the engine can
checkpoint it in PostgreSQL in the same transaction as the signals.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar, Literal

from agnobet_detector.config import DetectorBase
from agnobet_detector.observations import ENGINE_BIT, ENGINE_RANK, View
from agnobet_schema.common import Severity

Record = dict[str, Any]
"""JSON-native record. Always has ``t`` (event time), ``ev`` (event ids),
``rk`` (best engine rank) and ``eb`` (engine bitmask)."""

Outcome = Literal["ok", "late", "entity_overflow", "record_overflow"]
OPERATORS = (">=", "<=", ">", "<", "==")


@dataclass(frozen=True, slots=True)
class Condition:
    id: str
    metric: str
    operator: Literal[">=", "<=", ">", "<", "=="]
    threshold: float
    observed: float
    required: bool

    @property
    def met(self) -> bool:
        o, t = self.observed, self.threshold
        return {">=": o >= t, "<=": o <= t, ">": o > t, "<": o < t, "==": o == t}[self.operator]


@dataclass(slots=True)
class Draft:
    """A detector's finding before the engine turns it into a signal."""

    rule: str
    severity: Severity
    confidence: float
    entity_kind: Literal["host", "host_pair", "host_service", "host_domain"]
    entity_key: str
    src_ip: str
    conditions: list[Condition]
    metrics: dict[str, str | int | float | bool | None]
    """``None`` = not observable; such metrics are omitted from the signal (never a sentinel)."""
    params: dict[str, Any]
    """Values for the explanation templates (all from evaluated observations)."""
    mitre: list[str]
    records: list[Record]
    dst_ip: str | None = None
    dst_port: int | None = None
    domain: str | None = None
    mitre_note: str | None = None
    """Template key explaining why no (or no stronger) technique is asserted."""
    window_start: int = 0
    window_seconds: int = 0
    """Set by :meth:`WindowedDetector.finalize`."""


@dataclass(slots=True)
class DetectorStats:
    windows_evaluated: int = 0
    signals: int = 0
    late: int = 0
    entity_overflow: int = 0
    record_overflow: int = 0

    def dump(self) -> dict[str, int]:
        return {
            "windows_evaluated": self.windows_evaluated,
            "signals": self.signals,
            "late": self.late,
            "entity_overflow": self.entity_overflow,
            "record_overflow": self.record_overflow,
        }


@dataclass(slots=True)
class _Partition:
    windows: dict[int, dict[str, dict[str, Any]]] = field(default_factory=dict)
    entity_windows: int = 0
    records: int = 0
    finalized_until: float = -math.inf


class WindowedDetector[C: DetectorBase](ABC):
    detector_id: ClassVar[str]
    version: ClassVar[str]
    view_types: ClassVar[tuple[type, ...]]
    max_records_per_partition: ClassVar[int] = 1_000_000

    def __init__(self, cfg: C) -> None:
        self.cfg = cfg
        self.size = cfg.window_seconds
        self._parts: dict[str, _Partition] = {}
        self.stats = DetectorStats()

    # ---- routing (implemented by detectors) -----------------------------

    @abstractmethod
    def route(self, view: View) -> list[tuple[str, str, Record]]:
        """(entity key, record key, record) for every entity this view feeds."""

    @abstractmethod
    def evaluate(
        self, partition: str, window_start: int, entity: str, state: dict[str, Any]
    ) -> list[Draft]:
        """Evaluate one finalized entity-window."""

    def after_window(  # noqa: B027 - optional hook, default no-op
        self, partition: str, window_start: int, entities: dict[str, Any]
    ) -> None:
        """Hook after a window was evaluated (baselines)."""

    def drop_partition_extra(self, partition: str) -> None:  # noqa: B027 - optional hook
        """Hook to drop per-partition auxiliary state."""

    def dump_extra(self) -> dict[str, Any]:
        return {}

    def load_extra(self, data: dict[str, Any]) -> None:
        return None

    # ---- generic state handling ----------------------------------------

    def window_of(self, ts: float) -> int:
        return math.floor(ts / self.size) * self.size

    @staticmethod
    def base_record(view: View, **fields: Any) -> Record:
        return {
            "t": view.ts,
            "ev": [view.env.event_id],
            "rk": ENGINE_RANK.get(view.env.engine, 9),
            "eb": ENGINE_BIT.get(view.env.engine, 0),
            **fields,
        }

    def merge(self, old: Record, new: Record) -> Record:
        """Deterministic merge of two reports of the same record: the fields of
        the better-ranked engine win, evidence ids and engine bits are united."""
        best, other = (old, new) if old["rk"] <= new["rk"] else (new, old)
        merged = dict(best)
        for k, v in other.items():
            if merged.get(k) is None and v is not None:
                merged[k] = v  # fill gaps the better engine could not observe
        merged["ev"] = sorted(set(old["ev"]) | set(new["ev"]))
        merged["eb"] = old["eb"] | new["eb"]
        merged["rk"] = min(old["rk"], new["rk"])
        merged["t"] = best["t"]
        return merged

    def is_late(self, partition: str, ts: float) -> bool:
        part = self._parts.get(partition)
        return part is not None and self.window_of(ts) + self.size <= part.finalized_until

    def observe(self, view: View) -> list[Outcome]:
        partition = view.env.partition
        part = self._parts.setdefault(partition, _Partition())
        outcomes: list[Outcome] = []
        for entity, rkey, record in self.route(view):
            ws = self.window_of(record["t"])
            if ws + self.size <= part.finalized_until:
                self.stats.late += 1
                outcomes.append("late")
                continue
            window = part.windows.setdefault(ws, {})
            state = window.get(entity)
            if state is None:
                if part.entity_windows >= self.cfg.max_entities:
                    self.stats.entity_overflow += 1
                    outcomes.append("entity_overflow")
                    continue
                state = {"r": {}, "x": 0}
                window[entity] = state
                part.entity_windows += 1
            records: dict[str, Record] = state["r"]
            if rkey in records:
                records[rkey] = self.merge(records[rkey], record)
            elif (
                len(records) >= self.cfg.max_records_per_entity
                or part.records >= self.max_records_per_partition
            ):
                state["x"] += 1
                self.stats.record_overflow += 1
                outcomes.append("record_overflow")
                continue
            else:
                records[rkey] = record
                part.records += 1
            outcomes.append("ok")
        return outcomes

    def finalize(self, partition: str, until: float | None) -> list[Draft]:
        """Evaluate windows ending at or before ``until`` (all when None)."""
        part = self._parts.get(partition)
        if part is None:
            return []
        due = sorted(ws for ws in part.windows if until is None or ws + self.size <= until)
        drafts: list[Draft] = []
        for ws in due:
            entities = part.windows.pop(ws)
            for entity in sorted(entities):
                state = entities[entity]
                self.stats.windows_evaluated += 1
                found = self.evaluate(partition, ws, entity, state)
                for d in found:
                    d.window_start, d.window_seconds = ws, self.size
                self.stats.signals += len(found)
                drafts.extend(found)
                part.records -= len(state["r"])
                part.entity_windows -= 1
            self.after_window(partition, ws, entities)
        boundary = until if until is not None else max((ws + self.size for ws in due), default=0)
        part.finalized_until = max(part.finalized_until, boundary)
        return drafts

    def drop_partition(self, partition: str) -> None:
        self._parts.pop(partition, None)
        self.drop_partition_extra(partition)

    def open_records(self) -> int:
        return sum(p.records for p in self._parts.values())

    # ---- checkpoint ----------------------------------------------------

    def dump(self) -> dict[str, Any]:
        return {
            "p": {
                name: {
                    "w": {str(ws): ents for ws, ents in p.windows.items()},
                    "e": p.entity_windows,
                    "n": p.records,
                    "f": None if p.finalized_until == -math.inf else p.finalized_until,
                }
                for name, p in self._parts.items()
            },
            "s": self.stats.dump(),
            "x": self.dump_extra(),
        }

    def load(self, data: dict[str, Any]) -> None:
        self._parts = {
            name: _Partition(
                windows={int(ws): ents for ws, ents in p["w"].items()},
                entity_windows=int(p["e"]),
                records=int(p["n"]),
                finalized_until=-math.inf if p["f"] is None else float(p["f"]),
            )
            for name, p in data.get("p", {}).items()
        }
        self.stats = DetectorStats(**data.get("s", {}))
        self.load_extra(data.get("x", {}))


def records_of(state: dict[str, Any]) -> list[Record]:
    """Records of an entity-window, ordered by event time then key (deterministic)."""
    items: dict[str, Record] = state["r"]
    return [items[k] for k in sorted(items, key=lambda k: (items[k]["t"], k))]


def heuristic(*parts: tuple[float, float]) -> float:
    """Weighted heuristic confidence: ``Σ weight x strength`` with strengths in
    [0, 1]. Documented per detector. It is **not** a probability."""
    total = sum(w for w, _ in parts)
    score = sum(w * max(0.0, min(1.0, s)) for w, s in parts)
    return round(score / total, 3) if total else 0.0


def over(observed: float, threshold: float, saturate: float = 4.0) -> float:
    """Strength of exceeding a threshold: 0 at the threshold, 1 at ``saturate``x."""
    if threshold <= 0 or observed < threshold:
        return 0.0
    return min(1.0, (observed / threshold - 1.0) / (saturate - 1.0))
