"""Detector 01: port scanning (network service discovery, T1046).

Input: flow views (Zeek ``conn`` preferred, Suricata ``flow`` merged by flow
identity). Entity: the source host, per ``window_seconds``.

Rules (all thresholds in ``[detectors.port_scan]``):

* ``vertical``: on one destination, distinct destination ports
  ``>= vertical_min_ports`` AND the rejected/unanswered share of the attempts
  to that destination ``>= min_failed_ratio``.
* ``horizontal``: on one destination port, distinct destinations
  ``>= horizontal_min_hosts`` AND failed share ``>= min_failed_ratio``.

The failure requirement is what separates scanning from busy but ordinary
clients. Browsing opens many connections, but they are answered. Outcome
sources: Zeek ``conn_state`` (REJ = rejected, S0 = unanswered). Suricata-only
flows count as failed only when the server sent nothing back.

Confidence (heuristic): ``0.5 + 0.45 x (0.5·excess + 0.5·failure)``, where
``excess`` = how far the breadth exceeds the threshold (saturating at 4x) and
``failure`` = how far the failed share exceeds the minimum, scaled to 1.
Severity: ``medium``; ``high`` when the breadth is at least 4x the threshold.
"""

from __future__ import annotations

import ipaddress
from collections import defaultdict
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
from agnobet_detector.config import PortScanConfig
from agnobet_detector.observations import FAILED_STATES, FlowView, View, in_networks
from agnobet_schema.common import Severity


class PortScanDetector(WindowedDetector[PortScanConfig]):
    detector_id: ClassVar[str] = "port_scan"
    version: ClassVar[str] = "1.0.0"
    view_types: ClassVar[tuple[type, ...]] = (FlowView,)

    def __init__(self, cfg: PortScanConfig) -> None:
        super().__init__(cfg)
        self._allow = tuple(ipaddress.ip_network(c) for c in cfg.allow_sources)

    def route(self, view: View) -> list[tuple[str, str, Record]]:
        if not isinstance(view, FlowView) or view.transport not in {"tcp", "udp"}:
            return []
        if view.dport is None or in_networks(view.src, self._allow):
            return []
        record = self.base_record(view, dst=view.dst, port=view.dport, s=view.state)
        return [(view.src, view.key, record)]

    def evaluate(
        self, partition: str, window_start: int, entity: str, state: dict[str, Any]
    ) -> list[Draft]:
        recs = records_of(state)
        by_dst: dict[str, list[Record]] = defaultdict(list)
        by_port: dict[int, list[Record]] = defaultdict(list)
        for r in recs:
            by_dst[r["dst"]].append(r)
            by_port[r["port"]].append(r)
        drafts: list[Draft] = []
        cfg = self.cfg

        if by_dst:
            dst = max(sorted(by_dst), key=lambda d: len({r["port"] for r in by_dst[d]}))
            group = by_dst[dst]
            ports = len({r["port"] for r in group})
            failed = sum(1 for r in group if r["s"] in FAILED_STATES)
            drafts += self._draft(
                "vertical",
                entity,
                group,
                ports,
                cfg.vertical_min_ports,
                failed,
                dst_ip=dst,
                distinct_metric="distinct_ports_on_target",
                window_start=window_start,
                overflow=state["x"],
            )
        if by_port:
            port = max(sorted(by_port), key=lambda p: len({r["dst"] for r in by_port[p]}))
            group = by_port[port]
            hosts = len({r["dst"] for r in group})
            failed = sum(1 for r in group if r["s"] in FAILED_STATES)
            drafts += self._draft(
                "horizontal",
                entity,
                group,
                hosts,
                cfg.horizontal_min_hosts,
                failed,
                dst_port=port,
                distinct_metric="distinct_hosts_on_port",
                window_start=window_start,
                overflow=state["x"],
            )
        return drafts

    def _draft(
        self,
        rule: str,
        src: str,
        group: list[Record],
        breadth: int,
        threshold: int,
        failed: int,
        *,
        distinct_metric: str,
        window_start: int,
        overflow: int,
        dst_ip: str | None = None,
        dst_port: int | None = None,
    ) -> list[Draft]:
        attempts = len(group)
        failed_ratio = round(failed / attempts, 3) if attempts else 0.0
        conditions = [
            Condition(distinct_metric, distinct_metric, ">=", threshold, breadth, required=True),
            Condition(
                "failed_ratio",
                "failed_ratio",
                ">=",
                self.cfg.min_failed_ratio,
                failed_ratio,
                required=True,
            ),
        ]
        if not all(c.met for c in conditions):
            return []
        span = 1.0 - self.cfg.min_failed_ratio
        failure = (failed_ratio - self.cfg.min_failed_ratio) / span if span > 0 else 1.0
        confidence = round(
            0.5 + 0.45 * heuristic((0.5, over(breadth, threshold)), (0.5, failure)), 3
        )
        severity = Severity.HIGH if breadth >= 4 * threshold else Severity.MEDIUM
        target = dst_ip if dst_ip is not None else f"*:{dst_port}"
        return [
            Draft(
                rule=rule,
                severity=severity,
                confidence=confidence,
                entity_kind="host_pair" if dst_ip is not None else "host_service",
                entity_key=f"{src}>{target}",
                src_ip=src,
                dst_ip=dst_ip,
                dst_port=dst_port,
                conditions=conditions,
                metrics={
                    distinct_metric: breadth,
                    "attempts": attempts,
                    "failed_attempts": failed,
                    "failed_ratio": failed_ratio,
                    "window_seconds": self.size,
                    "records_over_cap": overflow,
                },
                params={
                    "src": src,
                    "dst": dst_ip,
                    "port": dst_port,
                    "breadth": breadth,
                    "threshold": threshold,
                    "attempts": attempts,
                    "failed": failed,
                    "failed_pct": round(failed_ratio * 100),
                    "window": self.size,
                    "min_failed_pct": round(self.cfg.min_failed_ratio * 100),
                },
                mitre=["T1046"],
                records=group,
            )
        ]
