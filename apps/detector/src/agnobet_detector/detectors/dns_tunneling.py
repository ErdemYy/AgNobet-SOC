"""Detector 04: DNS tunneling indicators (T1071.004).

Input: DNS transaction views (Zeek ``dns`` merged with Suricata
request/response by client, port, server, transaction id and name). Entity:
client → registrable parent domain, per ``window_seconds``.

Encoded tunnels put data in the *subdomain* of a domain the operator
controls. Per entity the detector measures:

* ``queries``: required, ``>= min_queries``. A single (or a handful of)
  high-entropy query can never fire this detector.
* five indicators, of which at least ``min_indicators`` must hold:
  ``unique_subdomain_ratio``, ``mean_subdomain_length``, ``mean_subdomain_entropy``
  (Shannon, bits/char, dots removed), ``unusual_qtype_ratio`` (TXT/NULL/ANY)
  and ``nxdomain_ratio``. NXDOMAIN counts only when response codes were
  observed for at least half the queries; otherwise it is "not observable".

Only metadata is used. DNS-over-HTTPS/TLS payloads are invisible and never
assumed. Confidence (heuristic): ``0.3 + 0.6 x (0.6·indicators + 0.4·volume)``.
Severity ``medium``; ``high`` when all five indicators hold.
"""

from __future__ import annotations

from typing import Any, ClassVar

from agnobet_detector.base import (
    Condition,
    Draft,
    Record,
    WindowedDetector,
    heuristic,
    over,
    records_of,
)
from agnobet_detector.config import DnsTunnelConfig
from agnobet_detector.features import matches_suffix, mean, shannon_entropy, split_domain
from agnobet_detector.observations import DnsView, View
from agnobet_schema.common import Severity

INDICATORS = 5


class DnsTunnelingDetector(WindowedDetector[DnsTunnelConfig]):
    detector_id: ClassVar[str] = "dns_tunneling"
    version: ClassVar[str] = "1.0.0"
    view_types: ClassVar[tuple[type, ...]] = (DnsView,)

    def route(self, view: View) -> list[tuple[str, str, Record]]:
        if not isinstance(view, DnsView):
            return []
        parts = split_domain(view.query)
        if parts is None or matches_suffix(parts.registered, self.cfg.allow_domains):
            return []
        record = self.base_record(view, sub=parts.subdomain, qt=view.qtype, rc=view.rcode)
        return [(f"{view.client}>{parts.registered}", view.key, record)]

    def evaluate(
        self, partition: str, window_start: int, entity: str, state: dict[str, Any]
    ) -> list[Draft]:
        cfg = self.cfg
        recs = records_of(state)
        n = len(recs)
        if n < cfg.min_queries:
            return []
        subs = [str(r["sub"]) for r in recs if r["sub"]]
        unique_ratio = round(len(set(subs)) / len(subs), 3) if subs else 0.0
        mean_len = round(mean([len(s) for s in subs]), 2)
        mean_entropy = round(mean([shannon_entropy(s.replace(".", "")) for s in subs]), 3)
        unusual = round(sum(1 for r in recs if r["qt"] in cfg.unusual_qtypes) / n, 3)
        known = [r["rc"] for r in recs if r["rc"]]
        nx_observable = len(known) >= max(5, n // 2)
        nx_ratio = round(sum(1 for c in known if c == "NXDOMAIN") / len(known), 3) if known else 0.0

        indicators = [
            Condition(
                "unique_subdomains",
                "unique_subdomain_ratio",
                ">=",
                cfg.min_unique_subdomain_ratio,
                unique_ratio,
                required=False,
            ),
            Condition(
                "subdomain_length",
                "mean_subdomain_length",
                ">=",
                cfg.min_mean_subdomain_length,
                mean_len,
                required=False,
            ),
            Condition(
                "subdomain_entropy",
                "mean_subdomain_entropy",
                ">=",
                cfg.min_mean_entropy,
                mean_entropy,
                required=False,
            ),
            Condition(
                "unusual_qtypes",
                "unusual_qtype_ratio",
                ">=",
                cfg.min_unusual_qtype_ratio,
                unusual,
                required=False,
            ),
        ]
        if nx_observable:
            indicators.append(
                Condition(
                    "nxdomain",
                    "nxdomain_ratio",
                    ">=",
                    cfg.min_nxdomain_ratio,
                    nx_ratio,
                    required=False,
                )
            )
        met = sum(1 for c in indicators if c.met)
        required = [
            Condition("queries", "queries", ">=", cfg.min_queries, n, required=True),
            Condition("indicators", "indicators_met", ">=", cfg.min_indicators, met, required=True),
        ]
        if not all(c.met for c in required):
            return []
        client, parent = entity.split(">", 1)
        span = INDICATORS - cfg.min_indicators + 1
        confidence = round(
            0.3
            + 0.6
            * heuristic(
                (0.6, (met - cfg.min_indicators + 1) / span),
                (0.4, over(n, cfg.min_queries)),
            ),
            3,
        )
        names = [c.id for c in indicators if c.met]
        return [
            Draft(
                rule="encoded_queries",
                severity=Severity.HIGH if met >= INDICATORS else Severity.MEDIUM,
                confidence=confidence,
                entity_kind="host_domain",
                entity_key=entity,
                src_ip=client,
                domain=parent,
                conditions=required + indicators,
                metrics={
                    "queries": n,
                    "unique_subdomain_ratio": unique_ratio,
                    "mean_subdomain_length": mean_len,
                    "mean_subdomain_entropy": mean_entropy,
                    "unusual_qtype_ratio": unusual,
                    "nxdomain_ratio": nx_ratio if nx_observable else None,
                    "indicators_met": met,
                    "window_seconds": self.size,
                    "records_over_cap": state["x"],
                },
                params={
                    "src": client,
                    "domain": parent,
                    "n": n,
                    "met": met,
                    "total": len(indicators),
                    "min": cfg.min_indicators,
                    "length": mean_len,
                    "entropy": mean_entropy,
                    "unique_pct": round(unique_ratio * 100),
                    "window": self.size,
                    "indicators": ", ".join(names),
                },
                mitre=["T1071.004"],
                records=recs,
            )
        ]
