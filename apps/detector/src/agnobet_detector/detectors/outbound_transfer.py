"""Detector 06: unusual outbound data transfer (exfiltration *indicator*).

Input: flow views whose originator is inside ``internal_networks`` and whose
responder is outside (and not allow-listed). Entity: internal source →
external destination, per ``window_seconds``.

Direction: bytes sent by the connection *originator* (Zeek ``orig_bytes``,
application payload; Suricata ``bytes_toserver``, packet bytes) are outbound.
Limitations (ADR-005): behind NAT the "internal" host is the translator; a
server-initiated push looks like a download; Zeek and Suricata byte counts
differ by headers (Zeek is preferred when both report the flow).

Rule ``unusual_upload`` (required): outbound ``>= min_outbound_bytes`` AND
outbound / max(inbound, 1) ``>= min_upload_ratio``. A large *download* is
therefore not flagged.

Supporting, only with enough history: with ``>= min_baseline_windows`` earlier
windows for the source *in the same time domain* (partition), a z-score of
this outbound volume against the source's per-window totals ``>= baseline_z``,
and whether the destination is new for the source. Without enough history the
signal says so; no baseline is invented.

Wording: "unusual outbound transfer", never "data theft". ATT&CK T1048
(Exfiltration Over Alternative Protocol) only when the transport is not a
common web protocol; for HTTP(S) no technique is asserted and the note says
why. Severity ``medium``; ``high`` at 10x the byte threshold. Confidence
(heuristic): ``0.4 + 0.5 x (0.4·volume + 0.3·ratio + 0.15·baseline + 0.15·new)``.
"""

from __future__ import annotations

import ipaddress
from collections import OrderedDict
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
from agnobet_detector.config import OutboundConfig
from agnobet_detector.features import zscore
from agnobet_detector.observations import FlowView, View, in_networks
from agnobet_schema.common import Severity

WEB_PROTOCOLS = frozenset({"http", "tls", "ssl", "https", "quic"})


def fmt_bytes(n: int) -> str:
    return f"{n:,} B ({n / 1048576:.1f} MiB)"


class OutboundTransferDetector(WindowedDetector[OutboundConfig]):
    detector_id: ClassVar[str] = "outbound_transfer"
    version: ClassVar[str] = "1.0.0"
    view_types: ClassVar[tuple[type, ...]] = (FlowView,)

    def __init__(self, cfg: OutboundConfig) -> None:
        super().__init__(cfg)
        self._internal = tuple(ipaddress.ip_network(c) for c in cfg.internal_networks)
        self._allow = tuple(ipaddress.ip_network(c) for c in cfg.allow_destinations)
        # "<partition>|<src>" -> per-window outbound totals / known destinations.
        self._history: OrderedDict[str, list[float]] = OrderedDict()
        self._known: OrderedDict[str, list[str]] = OrderedDict()

    def route(self, view: View) -> list[tuple[str, str, Record]]:
        if not isinstance(view, FlowView) or view.transport not in {"tcp", "udp"}:
            return []
        if not in_networks(view.src, self._internal) or in_networks(view.dst, self._internal):
            return []
        if in_networks(view.dst, self._allow):
            return []
        record = self.base_record(
            view, ob=view.orig_bytes, rb=view.resp_bytes, app=view.app, port=view.dport
        )
        return [(f"{view.src}>{view.dst}", view.key, record)]

    def evaluate(
        self, partition: str, window_start: int, entity: str, state: dict[str, Any]
    ) -> list[Draft]:
        cfg = self.cfg
        recs = records_of(state)
        outbound = sum(int(r["ob"] or 0) for r in recs)
        inbound = sum(int(r["rb"] or 0) for r in recs)
        upload_ratio = round(outbound / max(inbound, 1), 2)
        required = [
            Condition(
                "outbound_bytes",
                "outbound_bytes",
                ">=",
                cfg.min_outbound_bytes,
                outbound,
                required=True,
            ),
            Condition(
                "upload_ratio",
                "upload_ratio",
                ">=",
                cfg.min_upload_ratio,
                upload_ratio,
                required=True,
            ),
        ]
        if not all(c.met for c in required):
            return []
        src, dst = entity.split(">", 1)
        hkey = f"{partition}|{src}"
        history = self._history.get(hkey, [])
        known = set(self._known.get(hkey, []))
        enough = len(history) >= cfg.min_baseline_windows
        supporting: list[Condition] = []
        z = zscore(float(outbound), history) if enough else None
        if z is not None:
            supporting.append(
                Condition(
                    "baseline_z",
                    "baseline_zscore",
                    ">=",
                    cfg.baseline_z,
                    round(z, 2),
                    required=False,
                )
            )
        new_dst = enough and dst not in known
        if enough:
            supporting.append(
                Condition(
                    "new_destination",
                    "new_destination",
                    "==",
                    1.0,
                    1.0 if new_dst else 0.0,
                    required=False,
                )
            )
        z_met = z is not None and z >= cfg.baseline_z
        confidence = round(
            0.4
            + 0.5
            * heuristic(
                (0.4, over(outbound, cfg.min_outbound_bytes, 10.0)),
                (0.3, over(upload_ratio, cfg.min_upload_ratio, 10.0)),
                (0.15, 1.0 if z_met else 0.0),
                (0.15, 1.0 if new_dst else 0.0),
            ),
            3,
        )
        apps = sorted({str(r["app"]) for r in recs if r["app"]})
        ports = sorted({int(r["port"]) for r in recs if r["port"] is not None})
        web = bool(apps) and all(a in WEB_PROTOCOLS for a in apps)
        return [
            Draft(
                rule="unusual_upload",
                severity=Severity.HIGH
                if outbound >= 10 * cfg.min_outbound_bytes
                else Severity.MEDIUM,
                confidence=confidence,
                entity_kind="host_pair",
                entity_key=entity,
                src_ip=src,
                dst_ip=dst,
                dst_port=ports[0] if len(ports) == 1 else None,
                conditions=required + supporting,
                metrics={
                    "outbound_bytes": outbound,
                    "inbound_bytes": inbound,
                    "upload_ratio": upload_ratio,
                    "connections": len(recs),
                    "baseline_windows": len(history),
                    "baseline_sufficient": enough,
                    "baseline_zscore": round(z, 2) if z is not None else None,
                    "new_destination": new_dst,
                    "app_protocol": ",".join(apps) or "unidentified",
                    "window_seconds": self.size,
                },
                params={
                    "src": src,
                    "dst": dst,
                    "out": fmt_bytes(outbound),
                    "in": fmt_bytes(inbound),
                    "ratio": upload_ratio,
                    "threshold": fmt_bytes(cfg.min_outbound_bytes),
                    "min_ratio": cfg.min_upload_ratio,
                    "n": len(recs),
                    "window": self.size,
                    "history": len(history),
                    "min_history": cfg.min_baseline_windows,
                    "app": ",".join(apps) or "-",
                },
                mitre=[] if web else ["T1048"],
                mitre_note="outbound.web_protocol" if web else None,
                records=recs,
            )
        ]

    def after_window(self, partition: str, window_start: int, entities: dict[str, Any]) -> None:
        totals: dict[str, float] = {}
        dsts: dict[str, set[str]] = {}
        for entity, state in entities.items():
            src, dst = entity.split(">", 1)
            totals[src] = totals.get(src, 0.0) + sum(
                float(r["ob"] or 0) for r in state["r"].values()
            )
            dsts.setdefault(src, set()).add(dst)
        for src in sorted(totals):
            key = f"{partition}|{src}"
            hist = self._history.setdefault(key, [])
            hist.append(totals[src])
            del hist[: -self.cfg.baseline_windows]
            known = self._known.setdefault(key, [])
            known.extend(d for d in sorted(dsts[src]) if d not in known)
            del known[: -self.cfg.max_known_destinations]
            self._history.move_to_end(key)
            self._known.move_to_end(key)
        while len(self._history) > self.cfg.max_baseline_hosts:
            old, _ = self._history.popitem(last=False)
            self._known.pop(old, None)

    def drop_partition_extra(self, partition: str) -> None:
        prefix = f"{partition}|"
        for key in [k for k in self._history if k.startswith(prefix)]:
            self._history.pop(key, None)
            self._known.pop(key, None)

    def dump_extra(self) -> dict[str, Any]:
        return {"h": dict(self._history), "k": dict(self._known)}

    def load_extra(self, data: dict[str, Any]) -> None:
        self._history = OrderedDict(
            (k, [float(x) for x in v]) for k, v in data.get("h", {}).items()
        )
        self._known = OrderedDict((k, [str(x) for x in v]) for k, v in data.get("k", {}).items())
