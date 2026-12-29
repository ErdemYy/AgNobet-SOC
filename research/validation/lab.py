"""DETECT-02A. Controlled validation lab.

Scenario registry, sessions, integrity chain and gated report.

Offline only. This module never captures, sends, scans or replays packets. It records what a run was
supposed to show (scenario and independent reference label), what the sensor could see (visibility),
what the detector decided (observation) and when (latency contract), chains every session record by
SHA-256 and computes rates only behind the preregistered metric gate.
"""

import hashlib
import json
import math
import uuid
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

SCHEMA = "agnobet-validation-lab-v1"
# Same gate as DETECT-01A/01B, restated here and pinned by a test: it is never relaxed per run.
METRIC_GATE: dict[str, Any] = {
    "label_source": "independent",
    "min_positive_units": 30,
    "min_negative_units": 30,
    "min_independent_captures": 2,
}
type Kind = Literal["attack", "negative_control", "ambiguous"]
type LabelSource = Literal["independent", "schedule_context", "constructed"]
type Disposition = Literal["candidate", "no_candidate", "abstain"]
type LatencyKind = Literal["packet_time", "offline_processing", "live_wallclock"]
KINDS = ("attack", "negative_control", "ambiguous")
LABEL_SOURCES = ("independent", "schedule_context", "constructed")
DISPOSITIONS = ("candidate", "no_candidate", "abstain")
COVERAGES = ("unknown", "incomplete", "both_directions")
GENESIS = "0" * 64
SESSION_NAMESPACE = uuid.UUID("6f1d2c3a-0b8e-4b7a-9a51-02a0de7ec7ab")


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha256(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


@dataclass(frozen=True)
class Scenario:
    """What a run is meant to exercise. ``expected_class`` is None for negative controls."""

    id: str
    version: int
    kind: Kind
    expected_class: str | None
    expected_detectors: tuple[str, ...]
    required_coverage: str
    description: str

    def __post_init__(self) -> None:
        if not self.id or self.version < 1 or self.kind not in KINDS:
            raise ValueError("invalid scenario")
        if self.required_coverage not in COVERAGES:
            raise ValueError("invalid coverage")
        if (self.kind == "attack") != (self.expected_class is not None):
            raise ValueError("attack scenarios need a class, controls must not have one")
        if self.kind != "attack" and self.expected_detectors:
            raise ValueError("controls expect no detector")


class ScenarioRegistry:
    """Versioned scenarios. A changed definition must bump the version; ids never change meaning."""

    def __init__(self) -> None:
        self._items: dict[tuple[str, int], Scenario] = {}

    def register(self, scenario: Scenario) -> None:
        key = (scenario.id, scenario.version)
        if key in self._items and self._items[key] != scenario:
            raise ValueError("scenario redefined without a version bump")
        self._items[key] = scenario

    def get(self, sid: str, version: int) -> Scenario:
        return self._items[(sid, version)]

    def classes_without_negative_control(self) -> list[str]:
        """Every attack class must be matched by at least one negative control in the registry."""
        has_control = any(s.kind == "negative_control" for s in self._items.values())
        classes = sorted({s.expected_class for s in self._items.values() if s.expected_class})
        return [] if has_control else classes

    def digest(self) -> str:
        return sha256(
            sorted((asdict(s) for s in self._items.values()), key=lambda d: (d["id"], d["version"]))
        )


@dataclass(frozen=True)
class ReferenceLabel:
    """Ground truth from outside the sensor.

    ``source`` decides whether rates may ever be printed.
    """

    source: LabelSource
    label_class: str | None  # None means no attack happened (negative control)
    onset: (
        float | None
    )  # attack start in packet/epoch seconds, from the reference, not from the sensor
    reference_sha256: str  # hash of the reference artefact (attacker log, schedule, constructor)
    capture_group: str  # one network, day and target = one independent capture

    def __post_init__(self) -> None:
        if (
            self.source not in LABEL_SOURCES
            or len(self.reference_sha256) != 64
            or not self.capture_group
        ):
            raise ValueError("invalid reference label")
        if self.onset is not None and not math.isfinite(self.onset):
            raise ValueError("invalid onset")


@dataclass(frozen=True)
class Visibility:
    """What the sensor could see. Declared from provenance, never inferred from detector output."""

    coverage: str
    snaplen: int
    health: str = "unknown"
    dropped_packets: int | None = None  # None = not measured; never reported as zero

    def __post_init__(self) -> None:
        if self.coverage not in COVERAGES or self.snaplen <= 0:
            raise ValueError("invalid visibility")


@dataclass(frozen=True)
class Observation:
    disposition: Disposition
    observed_class: str | None
    detectors: tuple[str, ...]
    first_decision_time: float | None  # packet time of the window that produced the decision
    processing_seconds: float | None = None  # offline wall time; never a live latency

    def __post_init__(self) -> None:
        if self.disposition not in DISPOSITIONS:
            raise ValueError("invalid disposition")
        if (self.disposition == "candidate") != (self.first_decision_time is not None):
            raise ValueError("a candidate needs a decision time, others must not have one")


@dataclass(frozen=True)
class Latency:
    """Latency contract. Each kind is reported separately and never converted into another."""

    kind: LatencyKind
    seconds: float | None
    basis: str


def latency(reference: ReferenceLabel, obs: Observation, *, live: bool = False) -> list[Latency]:
    out: list[Latency] = []
    if reference.onset is not None and obs.first_decision_time is not None:
        out.append(
            Latency(
                "packet_time",
                round(obs.first_decision_time - reference.onset, 6),
                "decision_window_end_minus_reference_onset",
            )
        )
    else:
        out.append(Latency("packet_time", None, "no_reference_onset_or_no_decision"))
    if obs.processing_seconds is not None:
        out.append(
            Latency(
                "offline_processing", round(obs.processing_seconds, 6), "offline_replay_wall_time"
            )
        )
    # Live latency is only measured in a separately approved live lab.
    # Offline runs cannot fill it.
    out.append(
        Latency("live_wallclock", None, "not_measured" if not live else "requires_live_lab_clock")
    )
    return out


@dataclass
class Session:
    scenario_id: str
    scenario_version: int
    mechanism: str
    reference: ReferenceLabel
    visibility: Visibility
    observation: Observation
    input_sha256: str
    session_id: str = field(default="")

    def __post_init__(self) -> None:
        if len(self.input_sha256) != 64:
            raise ValueError("invalid input hash")
        if not self.session_id:
            # Deterministic: the same inputs give the same id, so reports are reproducible.
            seed = ":".join(
                (
                    self.scenario_id,
                    str(self.scenario_version),
                    self.mechanism,
                    self.input_sha256,
                    self.reference.reference_sha256,
                )
            )
            self.session_id = str(uuid.uuid5(SESSION_NAMESPACE, seed))

    def record(self) -> dict[str, Any]:
        data = asdict(self)
        data["latency"] = [asdict(x) for x in latency(self.reference, self.observation)]
        return data


class Ledger:
    """Append-only, hash-chained session records.

    Any edit, removal or reordering breaks ``verify``.
    """

    def __init__(self, registry: ScenarioRegistry) -> None:
        self.registry = registry
        self.entries: list[dict[str, Any]] = []

    def append(self, session: Session) -> dict[str, Any]:
        scenario = self.registry.get(session.scenario_id, session.scenario_version)
        if (
            scenario.required_coverage == "both_directions"
            and session.visibility.coverage != "both_directions"
        ):
            raise ValueError("scenario requires both directions; the session cannot show them")
        if any(e["record"]["session_id"] == session.session_id for e in self.entries):
            raise ValueError("duplicate session")
        prev = self.entries[-1]["hash"] if self.entries else GENESIS
        record = session.record()
        entry = {"prev": prev, "record": record, "hash": sha256({"prev": prev, "record": record})}
        self.entries.append(entry)
        return entry

    @staticmethod
    def verify(entries: list[dict[str, Any]]) -> bool:
        prev = GENESIS
        for e in entries:
            if e.get("prev") != prev or e.get("hash") != sha256(
                {"prev": prev, "record": e.get("record")}
            ):
                return False
            prev = e["hash"]
        return True


def _rate(num: int, den: int) -> float | None:
    return round(num / den, 4) if den else None


def evaluate(ledger: Ledger, mechanism: str) -> dict[str, Any]:
    """Per-class outcome tallies; rates only when the gate is met.

    Ambiguous units never count as truth.
    """
    rows = [e["record"] for e in ledger.entries if e["record"]["mechanism"] == mechanism]
    sources = {r["reference"]["source"] for r in rows}
    groups = {r["reference"]["capture_group"] for r in rows}
    classes = sorted({r["reference"]["label_class"] for r in rows if r["reference"]["label_class"]})
    per_class: dict[str, Any] = {}
    negatives = [
        r
        for r in rows
        if r["reference"]["label_class"] is None and _kind(ledger, r) == "negative_control"
    ]
    neg_alarm = sum(r["observation"]["disposition"] == "candidate" for r in negatives)
    neg_abstain = sum(r["observation"]["disposition"] == "abstain" for r in negatives)
    gate_blockers = []
    if sources != {METRIC_GATE["label_source"]}:
        gate_blockers.append("label_source_" + "+".join(sorted(sources)) if sources else "no_units")
    if len(groups) < METRIC_GATE["min_independent_captures"]:
        gate_blockers.append("insufficient_independent_captures")
    if len(negatives) < METRIC_GATE["min_negative_units"]:
        gate_blockers.append("insufficient_negative_units")
    for cls in classes:
        pos = [r for r in rows if r["reference"]["label_class"] == cls]
        c = Counter(r["observation"]["disposition"] for r in pos)
        correct = sum(
            r["observation"]["observed_class"] == cls
            for r in pos
            if r["observation"]["disposition"] == "candidate"
        )
        tp, fn = c["candidate"], c["no_candidate"] + c["abstain"]
        cls_blockers = list(gate_blockers)
        if len(pos) < METRIC_GATE["min_positive_units"]:
            cls_blockers.append("insufficient_positive_units")
        met = not cls_blockers
        precision = _rate(tp, tp + neg_alarm) if met else None
        recall = _rate(tp, tp + fn) if met else None
        f1 = (
            round(2 * precision * recall / (precision + recall), 4)
            if met and precision and recall
            else (0.0 if met else None)
        )
        per_class[cls] = {
            "units": len(pos),
            "candidate": tp,
            "noCandidate": c["no_candidate"],
            "abstain": c["abstain"],
            "classCorrect": correct,
            "classUnattributed": sum(
                r["observation"]["observed_class"] in (None, "flood_unattributed")
                for r in pos
                if r["observation"]["disposition"] == "candidate"
            ),
            "metricGate": "MET" if met else "NOT_MET",
            "metricBlockers": cls_blockers,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "abstentionRate": _rate(c["abstain"], len(pos)),
            # PR-AUC needs a continuous score; rule dispositions do not have one.
            "prAuc": None,
        }
    packet_lat = [
        lat["seconds"]
        for r in rows
        for lat in r["latency"]
        if lat["kind"] == "packet_time" and lat["seconds"] is not None
    ]
    return {
        "schema": SCHEMA,
        "mechanism": mechanism,
        "units": len(rows),
        "labelSources": sorted(sources),
        "captureGroups": len(groups),
        "negativeControls": {
            "units": len(negatives),
            "falseCandidates": neg_alarm,
            "abstain": neg_abstain,
            "falseAlarmRate": _rate(neg_alarm, len(negatives)) if not gate_blockers else None,
        },
        "perClass": per_class,
        "latency": {
            "packetTimeSeconds": {
                "n": len(packet_lat),
                "max": max(packet_lat) if packet_lat else None,
            },
            "liveWallclock": "not_measured",
        },
    }


def _kind(ledger: Ledger, record: dict[str, Any]) -> str:
    return ledger.registry.get(record["scenario_id"], record["scenario_version"]).kind


def report(ledger: Ledger, mechanisms: tuple[str, ...]) -> dict[str, Any]:
    if not Ledger.verify(ledger.entries):
        raise ValueError("ledger integrity check failed")
    return {
        "schema": SCHEMA,
        "metricGate": METRIC_GATE,
        "registrySha256": ledger.registry.digest(),
        "ledgerHead": ledger.entries[-1]["hash"] if ledger.entries else GENESIS,
        "sessions": len(ledger.entries),
        "results": {m: evaluate(ledger, m) for m in mechanisms},
    }
