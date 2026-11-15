"""Detector 05: DGA-like DNS activity (T1568.002).

Input: DNS transaction views. Entity: the client host, per ``window_seconds``.

Only the *registrable label* is scored (``k3jx9q2vbn`` in
``k3jx9q2vbn.com``; ``cloudfront`` in ``d1x2y3.cloudfront.net``). CDN and
cloud names whose randomness lives in a subdomain are therefore not
penalized. A label of at least ``min_label_length`` characters is
*DGA-like* when at least ``min_domain_indicators`` of these hold:

* Shannon entropy ``>= min_entropy`` bits/char;
* vowel share of its letters ``<= max_vowel_ratio`` (unpronounceable);
* longest consonant run ``>= min_consonant_run``;
* digit share within ``[min_digit_ratio, max_digit_ratio]`` (letters and
  digits mixed);
* length ``>= long_label_length``.

Length alone is never sufficient. Long but human-readable names keep a
normal vowel share and short consonant runs.

Rule ``dga_like_burst``: distinct DGA-like domains ``>= min_dga_domains``
(required). Supporting: NXDOMAIN share among them ``>= min_nxdomain_ratio``
(generated domains are mostly unregistered), when response codes are
observable. Severity ``medium`` with NXDOMAIN support, else ``low``.
Confidence (heuristic): ``0.35 + 0.5 x (0.5·volume + 0.5·nxdomain)``, with
nxdomain = 1 (supported), 0.5 (not observable) or 0 (names resolve).
Described as *DGA-like*: no family attribution, no trained classifier.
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
from agnobet_detector.config import DgaConfig
from agnobet_detector.features import label_features, matches_suffix, split_domain
from agnobet_detector.observations import DnsView, View
from agnobet_schema.common import Severity


class DgaDetector(WindowedDetector[DgaConfig]):
    detector_id: ClassVar[str] = "dga"
    version: ClassVar[str] = "1.0.0"
    view_types: ClassVar[tuple[type, ...]] = (DnsView,)

    def route(self, view: View) -> list[tuple[str, str, Record]]:
        if not isinstance(view, DnsView):
            return []
        parts = split_domain(view.query)
        if parts is None or matches_suffix(parts.registered, self.cfg.allow_domains):
            return []
        record = self.base_record(view, reg=parts.registered, lab=parts.label, rc=view.rcode)
        return [(view.client, view.key, record)]

    def indicators(self, label: str) -> list[str]:
        cfg = self.cfg
        f = label_features(label)
        if f.length < cfg.min_label_length:
            return []
        found: list[str] = []
        if f.entropy >= cfg.min_entropy:
            found.append("entropy")
        if f.vowel_ratio <= cfg.max_vowel_ratio:
            found.append("low_vowels")
        if f.max_consonant_run >= cfg.min_consonant_run:
            found.append("consonant_run")
        if cfg.min_digit_ratio <= f.digit_ratio <= cfg.max_digit_ratio:
            found.append("mixed_digits")
        if f.length >= cfg.long_label_length:
            found.append("long_label")
        return found

    def is_dga_like(self, label: str) -> bool:
        return len(self.indicators(label)) >= self.cfg.min_domain_indicators

    def evaluate(
        self, partition: str, window_start: int, entity: str, state: dict[str, Any]
    ) -> list[Draft]:
        cfg = self.cfg
        recs = records_of(state)
        domains = sorted({str(r["reg"]) for r in recs})
        labels = {str(r["reg"]): str(r["lab"]) for r in recs}
        dga = [d for d in domains if self.is_dga_like(labels[d])]
        if len(dga) < cfg.min_dga_domains:
            return []
        dga_set = set(dga)
        evidence = [r for r in recs if r["reg"] in dga_set]
        with_code = {r["reg"] for r in evidence if r["rc"]}
        nx = {r["reg"] for r in evidence if r["rc"] == "NXDOMAIN"}
        observable = len(with_code) >= max(3, len(dga) // 2)
        nx_ratio = round(len(nx) / len(with_code), 3) if with_code else 0.0
        conditions = [
            Condition(
                "dga_like_domains",
                "dga_like_domains",
                ">=",
                cfg.min_dga_domains,
                len(dga),
                required=True,
            ),
        ]
        if observable:
            conditions.append(
                Condition(
                    "nxdomain",
                    "nxdomain_ratio",
                    ">=",
                    cfg.min_nxdomain_ratio,
                    nx_ratio,
                    required=False,
                )
            )
        nx_support = conditions[-1].met if observable else False
        nx_strength = 1.0 if nx_support else (0.5 if not observable else 0.0)
        confidence = round(
            0.35 + 0.5 * heuristic((0.5, over(len(dga), cfg.min_dga_domains)), (0.5, nx_strength)),
            3,
        )
        return [
            Draft(
                rule="dga_like_burst",
                severity=Severity.MEDIUM if nx_support else Severity.LOW,
                confidence=confidence,
                entity_kind="host",
                entity_key=entity,
                src_ip=entity,
                conditions=conditions,
                metrics={
                    "distinct_domains": len(domains),
                    "dga_like_domains": len(dga),
                    "dga_like_share": round(len(dga) / len(domains), 3),
                    "nxdomain_ratio": nx_ratio if observable else None,
                    "examples": ", ".join(dga[:5]),
                    "window_seconds": self.size,
                    "records_over_cap": state["x"],
                },
                params={
                    "src": entity,
                    "n": len(dga),
                    "total": len(domains),
                    "threshold": cfg.min_dga_domains,
                    "window": self.size,
                    "nx_pct": round(nx_ratio * 100) if observable else "-",
                    "examples": ", ".join(dga[:3]),
                },
                mitre=["T1568.002"],
                records=evidence,
            )
        ]
