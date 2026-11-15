"""Deterministic, explainable incident risk score (0-100). A heuristic, not a
probability of compromise.

    raw   = impact + confidence + independent + diversity + correlation
            + temporal + repetition
    score = min(100, raw x entity_factor)

=================  ===========================================================
component          definition (weights from ``[scoring]`` in correlation.toml)
=================  ===========================================================
impact             ``severity_points`` of the highest counted signal severity
confidence         ``confidence_points`` x independence-weighted mean detector
                   confidence (heuristic confidences, ADR-005)
independent        ``independent_signal_points`` x (effective signals - 1),
                   capped. A signal's *independence* is the share of its
                   evidence observations not already used by an earlier
                   counted signal; duplicates (same behavior fingerprint,
                   e.g. a replayed PCAP) have independence 0.
diversity          ``detector_diversity_points`` x (distinct detectors - 1), capped
correlation        the strongest matched rule's ``strength``
temporal           ``temporal_points`` x closeness of the best match
                   (1 = overlapping, 0 = at the rule's max gap)
repetition         ``repetition_points`` per repeated window of one entity, capped
entity_factor      1.0 when the anchor host is internal, else
                   ``external_anchor_factor``
=================  ===========================================================

Correlated signals are deliberately *not* treated as independent
probabilities (no noisy-OR): each additional signal adds a bounded, linear
amount scaled by how much new evidence it brings.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from agnobet_correlator.config import SEVERITY_ORDER, CorrelationConfig
from agnobet_correlator.model import SEVERITY_RANK, SignalView

SCORE_MODEL = "agnobet-risk-1"


@dataclass(frozen=True, slots=True)
class Member:
    signal: SignalView
    role: str
    rule_id: str | None
    """Rule that attached the signal (``None`` for the seed)."""
    closeness: float | None
    """Temporal closeness of that match (0-1)."""


@dataclass(frozen=True, slots=True)
class Score:
    value: float
    severity: str
    evidence_strength: float
    independence: dict[UUID, float]
    breakdown: dict[str, Any]


def band(value: float, config: CorrelationConfig) -> str:
    b = config.scoring.bands
    if value >= b.critical:
        return "critical"
    if value >= b.high:
        return "high"
    if value >= b.medium:
        return "medium"
    if value >= b.low:
        return "low"
    return "info"


def _component(cid: str, points: float, maximum: float, **inputs: Any) -> dict[str, Any]:
    return {"id": cid, "points": round(points, 2), "max": round(maximum, 2), "inputs": inputs}


def score(members: list[Member], anchor_internal: bool, config: CorrelationConfig) -> Score:
    sc = config.scoring
    ordered = sorted(members, key=lambda m: (m.signal.first_observed_at, str(m.signal.id)))
    used: set[UUID] = set()
    independence: dict[UUID, float] = {}
    counted: list[Member] = []
    for m in ordered:
        if m.role == "duplicate":
            independence[m.signal.id] = 0.0
            continue
        events = set(m.signal.event_ids)
        fresh = len(events - used) / len(events) if events else 0.0
        independence[m.signal.id] = round(fresh, 4)
        used |= events
        if fresh > 0:
            counted.append(m)

    counted_ids = {m.signal.id for m in counted}
    effective = sum(independence[m.signal.id] for m in counted)
    weight = sum(independence[m.signal.id] for m in counted) or 1.0
    mean_conf = sum(m.signal.confidence * independence[m.signal.id] for m in counted) / weight
    top = max((m.signal.severity for m in counted), key=SEVERITY_RANK.__getitem__, default="info")
    detectors = sorted({m.signal.detector for m in counted})
    strengths = [
        (r.strength, r.id)
        for m in counted
        if m.rule_id and (r := config.rule(m.rule_id)) is not None
    ]
    best_strength = max(strengths, default=(0.0, None))
    closeness = max((m.closeness for m in counted if m.closeness is not None), default=0.0)
    repeats = sum(1 for m in counted if m.role == "repeat")

    max_impact = max(sc.severity_points.values())
    comps = [
        _component("impact", sc.severity_points[top], max_impact, highest_severity=top),
        _component(
            "confidence",
            sc.confidence_points * mean_conf,
            sc.confidence_points,
            weighted_mean_confidence=round(mean_conf, 4),
            basis="heuristic",
        ),
        _component(
            "independent",
            min(sc.independent_signal_cap, sc.independent_signal_points * max(0.0, effective - 1)),
            sc.independent_signal_cap,
            effective_signals=round(effective, 4),
            signals=len(members),
            duplicates=sum(1 for m in members if m.role == "duplicate"),
        ),
        _component(
            "diversity",
            min(sc.detector_diversity_cap, sc.detector_diversity_points * (len(detectors) - 1)),
            sc.detector_diversity_cap,
            detectors=",".join(detectors),
        ),
        _component(
            "correlation",
            best_strength[0],
            15.0,
            rule=best_strength[1] or "",
        ),
        _component(
            "temporal",
            sc.temporal_points * closeness,
            sc.temporal_points,
            best_closeness=round(closeness, 4),
        ),
        _component(
            "repetition",
            min(sc.repetition_cap, sc.repetition_points * repeats),
            sc.repetition_cap,
            repeated_windows=repeats,
        ),
    ]
    raw = sum(c["points"] for c in comps)
    factor = 1.0 if anchor_internal else sc.external_anchor_factor
    value = round(min(100.0, raw * factor), 1)
    severity = band(value, config)
    # Evidence strength: independence-weighted mean confidence, damped while the
    # case rests on less than two independent signals' worth of evidence.
    strength = round(mean_conf * min(1.0, effective / 2.0), 4)
    breakdown = {
        "model": SCORE_MODEL,
        "config_version": config.config_version,
        "components": comps,
        "raw": round(raw, 2),
        "entity_factor": factor,
        "anchor_internal": anchor_internal,
        "score": value,
        "severity": severity,
        "bands": config.scoring.bands.model_dump(),
        "signals": [
            {
                "signal_id": str(m.signal.id),
                "role": m.role,
                "independence": independence[m.signal.id],
                "counted": m.signal.id in counted_ids,
            }
            for m in ordered
        ],
        "basis": "heuristic",
    }
    assert severity in SEVERITY_ORDER  # noqa: S101 - internal invariant
    return Score(value, severity, strength, independence, breakdown)
