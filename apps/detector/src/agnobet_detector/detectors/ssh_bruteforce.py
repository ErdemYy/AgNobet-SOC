"""Detector 02: SSH brute-force behavior.

Observability matters. SSH is encrypted, so the network cannot see a login
fail. Zeek *infers* ``auth_success`` and ``auth_attempts`` from packet-size
heuristics after key exchange. When it can, that is the only failure evidence
used here. Repeated connections alone are never called failed logins.

Input: flow views to ``ssh_ports`` (session count and connection outcome)
merged with Zeek ``ssh`` views (inferred authentication outcome) by the
client/server 4-tuple and start second. Entity: source → destination.

Rules:

* ``failed_authentication``: inferred failed attempts ``>= min_failed_attempts``.
  Maps to T1110 (Brute Force). Severity ``medium``; ``high`` if a success was
  also inferred in the same window (a guess may have worked). Confidence
  (heuristic) ``0.55 + 0.4 x excess`` (excess saturates at 4x the threshold).
* ``connection_burst``: sessions ``>= min_burst_sessions`` while the
  authentication outcome was observable for fewer than half of them. This is
  a *suspected* attempt pattern: severity ``low``, confidence at most 0.45,
  and **no** ATT&CK technique asserted (the note says why).
* Bursts whose outcome *is* observable and successful raise nothing. This is
  typical of configuration management or monitoring.
"""

from __future__ import annotations

import ipaddress
from typing import Any, ClassVar

from agnobet_detector.base import Condition, Draft, Record, WindowedDetector, over, records_of
from agnobet_detector.config import SshConfig
from agnobet_detector.observations import FlowView, SshView, View, in_networks
from agnobet_schema.common import Severity


def _session_key(src: str, sport: int | None, dst: str, dport: int | None, ts: float) -> str:
    return f"{src}:{sport}:{dst}:{dport}:{int(ts)}"


class SshBruteForceDetector(WindowedDetector[SshConfig]):
    detector_id: ClassVar[str] = "ssh_bruteforce"
    version: ClassVar[str] = "1.0.0"
    view_types: ClassVar[tuple[type, ...]] = (FlowView, SshView)

    def __init__(self, cfg: SshConfig) -> None:
        super().__init__(cfg)
        self._allow = tuple(ipaddress.ip_network(c) for c in cfg.allow_sources)
        self._ports = set(cfg.ssh_ports)

    def route(self, view: View) -> list[tuple[str, str, Record]]:
        if isinstance(view, FlowView):
            if view.transport != "tcp" or view.dport not in self._ports:
                return []
            fields: dict[str, Any] = {"s": view.state, "ok": None, "att": None}
        elif isinstance(view, SshView):
            if view.dport not in self._ports:
                return []
            fields = {"s": None, "ok": view.auth_success, "att": view.auth_attempts}
        else:
            return []
        if in_networks(view.src, self._allow):
            return []
        key = _session_key(view.src, view.sport, view.dst, view.dport, view.ts)
        return [(f"{view.src}>{view.dst}", key, self.base_record(view, **fields))]

    def evaluate(
        self, partition: str, window_start: int, entity: str, state: dict[str, Any]
    ) -> list[Draft]:
        recs = records_of(state)
        src, dst = entity.split(">", 1)
        sessions = len(recs)
        known = [r for r in recs if r["ok"] is not None]
        failed = sum(max(int(r["att"] or 1), 1) for r in known if r["ok"] is False)
        failed += sum(max(int(r["att"] or 0) - 1, 0) for r in known if r["ok"] is True)
        successes = sum(1 for r in known if r["ok"] is True)
        observed_ratio = round(len(known) / sessions, 3) if sessions else 0.0
        metrics: dict[str, str | int | float | bool | None] = {
            "sessions": sessions,
            "sessions_with_outcome": len(known),
            "inferred_failed_attempts": failed,
            "inferred_successes": successes,
            "outcome_observed_ratio": observed_ratio,
            "window_seconds": self.size,
            "records_over_cap": state["x"],
        }
        params = {
            "src": src,
            "dst": dst,
            "sessions": sessions,
            "failed": failed,
            "successes": successes,
            "window": self.size,
            "known": len(known),
        }
        cfg = self.cfg
        fail_cond = Condition(
            "failed_attempts",
            "inferred_failed_attempts",
            ">=",
            cfg.min_failed_attempts,
            failed,
            required=True,
        )
        if fail_cond.met:
            params["threshold"] = cfg.min_failed_attempts
            return [
                Draft(
                    rule="failed_authentication",
                    severity=Severity.HIGH if successes else Severity.MEDIUM,
                    confidence=round(0.55 + 0.4 * over(failed, cfg.min_failed_attempts), 3),
                    entity_kind="host_pair",
                    entity_key=entity,
                    src_ip=src,
                    dst_ip=dst,
                    conditions=[
                        fail_cond,
                        Condition(
                            "successes", "inferred_successes", ">=", 1, successes, required=False
                        ),
                    ],
                    metrics=metrics,
                    params=params,
                    mitre=["T1110"],
                    records=recs,
                )
            ]
        burst = [
            Condition(
                "sessions", "sessions", ">=", cfg.min_burst_sessions, sessions, required=True
            ),
            Condition(
                "outcome_unobservable",
                "outcome_observed_ratio",
                "<",
                0.5,
                observed_ratio,
                required=True,
            ),
        ]
        if all(c.met for c in burst):
            params["threshold"] = cfg.min_burst_sessions
            return [
                Draft(
                    rule="connection_burst",
                    severity=Severity.LOW,
                    confidence=round(0.25 + 0.2 * over(sessions, cfg.min_burst_sessions), 3),
                    entity_kind="host_pair",
                    entity_key=entity,
                    src_ip=src,
                    dst_ip=dst,
                    conditions=burst,
                    metrics=metrics,
                    params=params,
                    mitre=[],
                    mitre_note="ssh.no_outcome",
                    records=recs,
                )
            ]
        return []
