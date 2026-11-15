"""Correlation rules: minimum evidence for linking two signals.

A rule links an *antecedent* and a *consequent* signal of the same observation
domain when (1) their detector rules match the rule's lists, (2) their
event-time relation satisfies ``order`` and ``max_gap_seconds``, and (3) one
of the relations below holds. Temporal proximity alone never links signals.

=========================  ==============================================================
relation                   minimum evidence (all required)
=========================  ==============================================================
``scan_target_match``      same acting address (not a shared address) **and** the
                           consequent's target was contacted by the scan: the vertical
                           scan's destination, or a destination in the horizontal scan's
                           evidence observations.
``same_internal_host``     same acting address with *strong* identity (internal, not
                           shared). Public or shared addresses never qualify.
``target_becomes_source``  the antecedent's target host (strong identity) is the acting
                           host of the consequent, which starts after the antecedent.
``dns_resolution``         same acting address (not shared) **and** the consequent's
                           destination IP appears in a DNS answer in the antecedent's
                           evidence observations.
``same_entity``            identical detector rule and entity key (same host pair /
                           service / domain), a *different* window, and a different
                           behavior fingerprint (a replayed duplicate is not repetition).
``intel_destination``      (Phase 3A) the same acting host (not shared) contacted the
                           listed address, or the listed name, that the behavioral
                           signal is about (same destination IP or domain).
``intel_source``           (Phase 3A) the behavioral signal's acting address is itself
                           the listed address of the intelligence signal.
=========================  ==============================================================
"""

from __future__ import annotations

from dataclasses import dataclass

from agnobet_correlator.config import CorrelationConfig, RuleConfig
from agnobet_correlator.entities import EntityResolver
from agnobet_correlator.model import Facts, SignalView


@dataclass(frozen=True, slots=True)
class RuleHit:
    rule: RuleConfig
    antecedent: SignalView
    consequent: SignalView
    gap_seconds: float
    """Event-time gap between the two signals' observations (0 when they overlap)."""
    params: dict[str, str]
    """Values for the bilingual explanation (addresses, ports, domains)."""

    @property
    def relation(self) -> str:
        return self.rule.relation

    def partner_of(self, signal: SignalView) -> SignalView:
        return self.consequent if signal.id == self.antecedent.id else self.antecedent

    @property
    def closeness(self) -> float:
        """1.0 for overlapping/adjacent signals, falling linearly to 0 at max_gap."""
        return max(0.0, 1.0 - self.gap_seconds / self.rule.max_gap_seconds)


def _gap(a: SignalView, b: SignalView, order: str) -> float | None:
    """Event-time gap, or ``None`` when the ordering requirement fails."""
    if order == "antecedent_first" and a.first_observed_at > b.first_observed_at:
        return None
    start = max(a.first_observed_at, b.first_observed_at)
    end = min(a.last_observed_at, b.last_observed_at)
    return max(0.0, (start - end).total_seconds())


def _relation(
    rule: RuleConfig, a: SignalView, b: SignalView, facts: Facts, ent: EntityResolver
) -> dict[str, str] | None:
    actor = ent.identity(a.src_ip)
    match rule.relation:
        case "scan_target_match":
            if a.src_ip != b.src_ip or actor == "refused" or b.dst_ip is None:
                return None
            if a.dst_ip is not None:
                hit = a.dst_ip == b.dst_ip
            else:
                hit = b.dst_ip in facts.contacted.get(a.id, frozenset())
            if not hit:
                return None
            return {"actor": a.src_ip, "target": b.dst_ip}
        case "same_internal_host":
            if a.src_ip != b.src_ip or actor != "strong":
                return None
            return {"actor": a.src_ip}
        case "target_becomes_source":
            if a.dst_ip is None or b.src_ip != a.dst_ip or not ent.internal(b.src_ip):
                return None
            if b.first_observed_at < a.first_observed_at:
                return None
            if actor == "refused":
                return None
            return {"actor": a.src_ip, "target": a.dst_ip, "destination": b.dst_ip or "?"}
        case "dns_resolution":
            if a.src_ip != b.src_ip or actor == "refused" or b.dst_ip is None:
                return None
            if b.dst_ip not in facts.resolved.get(a.id, frozenset()):
                return None
            return {"actor": a.src_ip, "destination": b.dst_ip}
        case "intel_destination":
            if a.src_ip != b.src_ip or actor == "refused":
                return None
            same_ip = a.dst_ip is not None and a.dst_ip == b.dst_ip
            same_name = a.domain is not None and a.domain == b.domain
            if not (same_ip or same_name):
                return None
            return {"actor": a.src_ip, "destination": b.domain or b.dst_ip or "?"}
        case "intel_source":
            if a.src_ip != b.src_ip or actor == "refused":
                return None
            return {"actor": a.src_ip}
        case "same_entity":
            if a.rule_id != b.rule_id or a.entity_key != b.entity_key:
                return None
            if a.window_start == b.window_start or a.fingerprint == b.fingerprint:
                return None
            if actor == "refused":
                return None
            return {"actor": a.src_ip, "entity": a.entity_key, "detector": a.detector}
    return None  # pragma: no cover - Literal exhausted


def evaluate_pair(
    config: CorrelationConfig, s: SignalView, p: SignalView, facts: Facts, ent: EntityResolver
) -> list[RuleHit]:
    """Every enabled rule that links ``s`` and ``p`` (in either role)."""
    if s.id == p.id or s.scope_domain != p.scope_domain or s.origin != p.origin:
        return []
    hits: list[RuleHit] = []
    for rule in config.rules:
        if not rule.enabled:
            continue
        for a, b in ((p, s), (s, p)):
            if a.rule_id not in rule.antecedent or b.rule_id not in rule.consequent:
                continue
            if rule.relation == "same_entity" and a.first_observed_at > b.first_observed_at:
                continue  # symmetric rule: evaluate one orientation only
            gap = _gap(a, b, rule.order)
            if gap is None or gap > rule.max_gap_seconds:
                continue
            params = _relation(rule, a, b, facts, ent)
            if params is not None:
                hits.append(RuleHit(rule, a, b, gap, params))
                break
    return hits
