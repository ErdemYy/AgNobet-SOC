"""Pure correlation decision for one signal (no I/O, deterministic).

Given a newly persisted signal, the already processed signals of the same
observation domain (``candidates``), evidence facts and the incident
membership of those candidates, :func:`decide` returns exactly one outcome:

``duplicate``       the same behavior fingerprint was already processed (e.g.
                    the same PCAP analyzed again). Attached as a zero-weight
                    duplicate to the open incidents of the original; never a
                    new incident, never a score increase.
``stale``           event time is more than ``stale_after_seconds`` behind the
                    newest processed signal of the domain. Not correlated.
``no_correlation``  no rule's minimum evidence is met. No incident.
``attached``        a matched partner belongs to an open incident: the signal
                    (and unassigned partners) join the oldest such incident.
``created``         partners exist but none is in an incident: a new incident
                    from the signal and its partners. Its key is derived from
                    the domain, the strongest rule and the pair of signals, so
                    re-processing creates nothing new.
``closed_related``  every partner incident is resolved/closed: a *new*
                    incident referencing the most recent closed one. Closed
                    cases are never modified or silently reopened.
``capped``          the target incident reached ``max_signals_per_incident``.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID, uuid5

from agnobet_api.sensor_ids import NAMESPACE
from agnobet_correlator.config import CorrelationConfig
from agnobet_correlator.entities import EntityResolver
from agnobet_correlator.model import Facts, Membership, SignalView
from agnobet_correlator.rules import RuleHit, evaluate_pair

INCIDENT_NAMESPACE = uuid5(NAMESPACE, "incident")
Outcome = Literal[
    "created", "attached", "duplicate", "no_correlation", "stale", "closed_related", "capped"
]


@dataclass(frozen=True, slots=True)
class Attach:
    signal: SignalView
    role: str
    hit: RuleHit | None
    duplicate_of: UUID | None = None


@dataclass(slots=True)
class Decision:
    outcome: Outcome
    hits: list[RuleHit] = field(default_factory=list)
    incident_id: UUID | None = None
    """Target (attach) or new (create) incident."""
    incident_key: str | None = None
    """Set when a new incident is created."""
    primary: RuleHit | None = None
    attach: list[Attach] = field(default_factory=list)
    duplicate_of: UUID | None = None
    related_incident_id: UUID | None = None
    duplicate_targets: list[UUID] = field(default_factory=list)


def incident_key(hit: RuleHit) -> str:
    a, b = sorted((str(hit.antecedent.id), str(hit.consequent.id)))
    raw = f"{hit.antecedent.scope_domain}|{hit.rule.id}|{hit.rule.version}|{a}|{b}"
    return hashlib.sha256(raw.encode()).hexdigest()


def incident_id_for(key: str) -> UUID:
    return uuid5(INCIDENT_NAMESPACE, key)


def _rank(hit: RuleHit) -> tuple[float, float, str]:
    """Strongest rule first, then the closest match, then a stable id."""
    return (-hit.rule.strength, hit.gap_seconds, str(hit.partner_of(hit.consequent).id))


def decide(
    signal: SignalView,
    candidates: list[SignalView],
    facts: Facts,
    memberships: dict[UUID, list[Membership]],
    config: CorrelationConfig,
    resolver: EntityResolver,
    *,
    duplicate_of: SignalView | None = None,
    newest_in_domain: datetime | None = None,
    incident_sizes: dict[UUID, int] | None = None,
) -> Decision:
    if duplicate_of is not None:
        targets = sorted(
            (m for m in memberships.get(duplicate_of.id, []) if m.open),
            key=lambda m: (m.created_at, str(m.incident_id)),
        )
        return Decision(
            "duplicate",
            duplicate_of=duplicate_of.id,
            duplicate_targets=[m.incident_id for m in targets],
            attach=[Attach(signal, "duplicate", None, duplicate_of.id)],
        )

    if newest_in_domain is not None:
        horizon = timedelta(seconds=config.processing.stale_after_seconds)
        if newest_in_domain - signal.last_observed_at > horizon:
            return Decision("stale")

    hits: list[RuleHit] = []
    for cand in candidates:
        hits.extend(evaluate_pair(config, signal, cand, facts, resolver))
    if not hits:
        return Decision("no_correlation")
    hits.sort(key=_rank)
    partners: dict[UUID, tuple[SignalView, RuleHit]] = {}
    for hit in hits:
        p = hit.partner_of(signal)
        partners.setdefault(p.id, (p, hit))

    def role(hit: RuleHit) -> str:
        return "repeat" if hit.relation == "same_entity" else "member"

    own_role = "repeat" if any(h.relation == "same_entity" for h in hits) else "member"

    open_ms = sorted(
        {m.incident_id: m for pid in partners for m in memberships.get(pid, []) if m.open}.values(),
        key=lambda m: (m.created_at, str(m.incident_id)),
    )
    if open_ms:
        target = open_ms[0].incident_id
        size = (incident_sizes or {}).get(target, 0)
        if size >= config.processing.max_signals_per_incident:
            return Decision("capped", hits=hits, incident_id=target)
        in_target = {
            pid
            for pid in partners
            if any(m.incident_id == target for m in memberships.get(pid, []))
        }
        # The signal's role follows its best hit; free partners join with theirs.
        attach = [Attach(signal, own_role, hits[0])]
        for pid, (p, hit) in partners.items():
            if pid in in_target or memberships.get(pid):
                continue
            attach.append(Attach(p, role(hit), hit))
        return Decision("attached", hits=hits, incident_id=target, primary=hits[0], attach=attach)

    primary = hits[0]
    guard = max((h.rule.min_behavioral_partners_to_create for h in hits), default=0)
    if guard and all(h.rule.min_behavioral_partners_to_create for h in hits):
        behavioral = {
            v.id
            for v in [signal, *(p for p, _ in partners.values())]
            if v.detector != "threat_intel"
        }
        if len(behavioral) < guard:
            # Intelligence on its own (or with a single behavioral signal on the same
            # traffic) corroborates; it does not open a case.
            return Decision("no_correlation", hits=hits)
    key = incident_key(primary)
    seed = primary.antecedent
    attach = [Attach(seed, "seed", None)]
    for pid, (p, hit) in sorted(partners.items(), key=lambda kv: str(kv[0])):
        if pid != seed.id:
            attach.append(Attach(p, role(hit), hit))
    if signal.id != seed.id:
        attach.append(Attach(signal, own_role, primary))
    closed = sorted(
        (m for pid in partners for m in memberships.get(pid, []) if not m.open),
        key=lambda m: (m.created_at, str(m.incident_id)),
    )
    return Decision(
        "closed_related" if closed else "created",
        hits=hits,
        incident_id=incident_id_for(key),
        incident_key=key,
        primary=primary,
        attach=attach,
        related_incident_id=closed[-1].incident_id if closed else None,
    )
