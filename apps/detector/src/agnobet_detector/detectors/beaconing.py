"""Detector 03: C2-beacon-like periodic connections.

Input: flow views. Entity: source → destination:port, per ``window_seconds``
(default 1 h). The connection start times are the samples.

Algorithm (robust to a missed beacon or occasional jitter):

1. Intervals = sorted start-time differences; ``median`` = their median.
2. An interval is *regular* when ``|i - median| <= jitter_tolerance x median``.
3. Required: connections ``>= min_connections``; median ``>= min_interval_seconds``
   (bursts are not beacons); regular fraction ``>= min_regular_fraction``; CV
   (pop. std / mean) of the regular intervals ``<= max_cv``.
4. Supporting: CV of bytes sent per connection ``<= max_size_cv`` (beacons
   often carry the same check-in). Reported as not observable without sizes.

Timing alone never identifies malware: scheduled updates, health checks and
telemetry agents are periodic too. Hence the allow-lists (NTP by default),
``low`` severity (``medium`` only with consistent sizes and at least twice
the minimum samples), and T1071 only when an application protocol was
identified. Confidence (heuristic): ``0.4 + 0.5 x (0.4·tightness +
0.3·regularity + 0.3·size)``.
"""

from __future__ import annotations

import ipaddress
import statistics
from typing import Any, ClassVar

from agnobet_detector.base import Condition, Draft, Record, WindowedDetector, heuristic, records_of
from agnobet_detector.config import BeaconConfig
from agnobet_detector.features import cv, intervals
from agnobet_detector.observations import FlowView, View, in_networks
from agnobet_schema.common import Severity

APP_PROTOCOLS = frozenset({"http", "tls", "ssl", "dns", "smtp", "ftp", "irc", "quic"})


class BeaconingDetector(WindowedDetector[BeaconConfig]):
    detector_id: ClassVar[str] = "beaconing"
    version: ClassVar[str] = "1.0.0"
    view_types: ClassVar[tuple[type, ...]] = (FlowView,)

    def __init__(self, cfg: BeaconConfig) -> None:
        super().__init__(cfg)
        self._allow = tuple(ipaddress.ip_network(c) for c in cfg.allow_destinations)
        self._ports = set(cfg.allow_ports)

    def route(self, view: View) -> list[tuple[str, str, Record]]:
        if not isinstance(view, FlowView) or view.transport not in {"tcp", "udp"}:
            return []
        if view.dport is None or view.dport in self._ports or in_networks(view.dst, self._allow):
            return []
        record = self.base_record(view, ob=view.orig_bytes, app=view.app)
        return [(f"{view.src}>{view.dst}:{view.dport}", view.key, record)]

    def evaluate(
        self, partition: str, window_start: int, entity: str, state: dict[str, Any]
    ) -> list[Draft]:
        cfg = self.cfg
        recs = records_of(state)
        n = len(recs)
        if n < cfg.min_connections:
            return []
        gaps = intervals([r["t"] for r in recs])
        median = statistics.median(gaps) if gaps else 0.0
        regular = [g for g in gaps if abs(g - median) <= cfg.jitter_tolerance * median]
        regular_fraction = round(len(regular) / len(gaps), 3) if gaps else 0.0
        interval_cv = cv(regular)
        sizes = [float(r["ob"]) for r in recs if r["ob"] is not None]
        size_cv = cv(sizes) if len(sizes) >= cfg.min_connections else None

        conditions = [
            Condition("connections", "connections", ">=", cfg.min_connections, n, required=True),
            Condition(
                "median_interval",
                "median_interval_seconds",
                ">=",
                cfg.min_interval_seconds,
                round(median, 3),
                required=True,
            ),
            Condition(
                "regular_fraction",
                "regular_fraction",
                ">=",
                cfg.min_regular_fraction,
                regular_fraction,
                required=True,
            ),
            Condition(
                "interval_cv",
                "interval_cv",
                "<=",
                cfg.max_cv,
                round(interval_cv, 4) if interval_cv is not None else 99.0,
                required=True,
            ),
        ]
        if not all(c.met for c in conditions):
            return []
        size_ok = size_cv is not None and size_cv <= cfg.max_size_cv
        if size_cv is not None:
            conditions.append(
                Condition(
                    "size_cv", "bytes_cv", "<=", cfg.max_size_cv, round(size_cv, 4), required=False
                )
            )
        if interval_cv is None:  # unreachable: the interval_cv condition required a value
            return []
        span = 1.0 - cfg.min_regular_fraction
        confidence = round(
            0.4
            + 0.5
            * heuristic(
                (0.4, 1.0 - interval_cv / cfg.max_cv),
                (0.3, (regular_fraction - cfg.min_regular_fraction) / span if span > 0 else 1.0),
                (0.3, 1.0 if size_ok else 0.0),
            ),
            3,
        )
        src, rest = entity.split(">", 1)
        dst, port = rest.rsplit(":", 1)
        apps = sorted({str(r["app"]) for r in recs if r["app"]})
        app = next((a for a in apps if a in APP_PROTOCOLS), None)
        mean_interval = statistics.fmean(regular)
        return [
            Draft(
                rule="periodic",
                severity=Severity.MEDIUM
                if size_ok and n >= 2 * cfg.min_connections
                else Severity.LOW,
                confidence=confidence,
                entity_kind="host_service",
                entity_key=entity,
                src_ip=src,
                dst_ip=dst,
                dst_port=int(port),
                conditions=conditions,
                metrics={
                    "connections": n,
                    "median_interval_seconds": round(median, 3),
                    "mean_interval_seconds": round(mean_interval, 3),
                    "interval_cv": round(interval_cv, 4),
                    "regular_fraction": regular_fraction,
                    "bytes_cv": round(size_cv, 4) if size_cv is not None else None,
                    "duration_seconds": round(recs[-1]["t"] - recs[0]["t"], 3),
                    "app_protocol": app or "unidentified",
                    "window_seconds": self.size,
                },
                params={
                    "src": src,
                    "dst": dst,
                    "port": port,
                    "n": n,
                    "mean": round(mean_interval, 1),
                    "cv_pct": round(interval_cv * 100, 1),
                    "regular_pct": round(regular_fraction * 100),
                    "duration": round((recs[-1]["t"] - recs[0]["t"]) / 60, 1),
                    "app": app or "-",
                    "window": self.size,
                    "size": "yes" if size_ok else "no",
                },
                mitre=["T1071"] if app else [],
                mitre_note=None if app else "beacon.no_app",
                records=recs,
            )
        ]
