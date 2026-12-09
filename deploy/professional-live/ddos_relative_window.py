"""Bounded, leakage-safe baseline-relative 5-second target-window observer for DDoS research."""

from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
import hashlib
import json
import math
import statistics
from uuid import uuid4

from soc_contract import build_soc_event

RELATIVE_SCHEMA = "agnobet-target-window-relative-v1"
DETECTOR_NAME = "ddos-relative-window-v1"
DETECTOR_VERSION = "1.0"
FIXED_DDOS_THRESHOLD = 3.1596
MIN_WARMUP_WINDOWS = 12
MAX_BASELINE_HISTORY = 120
MAX_TARGETS = 32

RELATIVE_FEATURES = (
    "log_pps_ratio",
    "pps_over_baseline",
    "pps_over_p90",
    "log_tuples_ratio",
    "tuples_over_baseline",
    "tcp_share",
    "udp_share",
    "icmp_share",
    "proto_l1_drift",
    "monitored_destination_fraction",
    "packets_per_flow",
)


def _quantile(sorted_vals, q):
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round(q * (len(sorted_vals) - 1)))))
    return float(sorted_vals[idx])


def _proto_shares(window):
    pkts = max(1, int(window.get("packets", 0)))
    pp = window.get("protocol_packets") or {}
    tcp = float(pp.get("TCP", 0)) / pkts
    udp = float(pp.get("UDP", 0)) / pkts
    icmp = float(pp.get("ICMP", 0) + pp.get("ICMPv6", 0)) / pkts
    return tcp, udp, icmp


@dataclass
class TargetBaseline:
    """Bounded per-target benign baseline with anti-contamination gating."""

    min_warmup: int = MIN_WARMUP_WINDOWS
    max_history: int = MAX_BASELINE_HISTORY
    pps_hist: deque = field(default_factory=lambda: deque(maxlen=MAX_BASELINE_HISTORY))
    tuples_hist: deque = field(default_factory=lambda: deque(maxlen=MAX_BASELINE_HISTORY))
    tcp_hist: deque = field(default_factory=lambda: deque(maxlen=MAX_BASELINE_HISTORY))
    udp_hist: deque = field(default_factory=lambda: deque(maxlen=MAX_BASELINE_HISTORY))
    icmp_hist: deque = field(default_factory=lambda: deque(maxlen=MAX_BASELINE_HISTORY))
    rejected_updates: int = 0
    frozen: bool = False

    def __post_init__(self):
        self.pps_hist = deque(maxlen=self.max_history)
        self.tuples_hist = deque(maxlen=self.max_history)
        self.tcp_hist = deque(maxlen=self.max_history)
        self.udp_hist = deque(maxlen=self.max_history)
        self.icmp_hist = deque(maxlen=self.max_history)

    @property
    def ready(self):
        return len(self.pps_hist) >= self.min_warmup

    @property
    def reliability(self):
        n = len(self.pps_hist)
        if n < self.min_warmup:
            return "insufficient"
        if n < self.min_warmup * 2:
            return "warmup_minimal"
        return "established"

    def summary(self):
        if not self.pps_hist:
            return {"count": 0, "ready": False, "reliability": self.reliability, "frozen": self.frozen}
        sp = sorted(self.pps_hist)
        st = sorted(self.tuples_hist) if self.tuples_hist else [0.0]
        return {
            "count": len(self.pps_hist),
            "ready": self.ready,
            "reliability": self.reliability,
            "frozen": self.frozen,
            "rejectedUpdates": self.rejected_updates,
            "ppsMedian": round(statistics.median(sp), 4),
            "ppsP90": round(_quantile(sp, 0.90), 4),
            "tuplesMedian": round(statistics.median(st), 4),
            "tuplesP90": round(_quantile(st, 0.90), 4),
            "tcpMean": round(sum(self.tcp_hist) / len(self.tcp_hist), 4),
            "udpMean": round(sum(self.udp_hist) / len(self.udp_hist), 4),
            "icmpMean": round(sum(self.icmp_hist) / len(self.icmp_hist), 4),
        }

    def update(self, window, *, force_benign_warmup=False):
        """Admit a window into the benign baseline only if clean and non-anomalous."""
        if self.frozen:
            self.rejected_updates += 1
            return False
        if window.get("incomplete_transport_headers", 0) > 0 or window.get("flow_limit_hit") or window.get("source_limit_hit"):
            self.rejected_updates += 1
            return False
        pps = float(window.get("packets_per_second", 0.0))
        tuples = window.get("distinct_inbound_tuples")
        # Anti-contamination gate once warmed up (unless explicit offline benign warmup)
        if self.ready and not force_benign_warmup:
            sp = sorted(self.pps_hist)
            st = sorted(self.tuples_hist) if self.tuples_hist else [0.0]
            pps_cap = max(10.0, 3.0 * _quantile(sp, 0.90))
            tup_cap = max(10.0, 3.0 * _quantile(st, 0.90))
            if pps > pps_cap or (tuples is not None and float(tuples) > tup_cap):
                self.rejected_updates += 1
                return False
        tcp, udp, icmp = _proto_shares(window)
        self.pps_hist.append(pps)
        if tuples is not None:
            self.tuples_hist.append(float(tuples))
        self.tcp_hist.append(tcp)
        self.udp_hist.append(udp)
        self.icmp_hist.append(icmp)
        return True

    def extract_relative(self, window):
        """Compute numerically stable baseline-relative features without inventing missing data."""
        incomplete = bool(
            window.get("incomplete_transport_headers", 0) > 0
            or window.get("flow_limit_hit")
            or window.get("source_limit_hit")
        )
        quality = {
            "baselineReady": self.ready,
            "baselineReliability": self.reliability,
            "baselineWindows": len(self.pps_hist),
            "incompleteObservation": incomplete,
            "natSourceCountUncertain": True,
        }
        if not self.ready:
            return {
                "schema": RELATIVE_SCHEMA,
                "abstentionReason": "INSUFFICIENT_BASELINE",
                "values": None,
                "dataQuality": quality,
            }
        sp = sorted(self.pps_hist)
        st = sorted(self.tuples_hist) if self.tuples_hist else [0.0]
        base_pps_med = float(statistics.median(sp))
        base_pps_p90 = _quantile(sp, 0.90)
        base_tup_med = float(statistics.median(st))
        base_tcp = sum(self.tcp_hist) / len(self.tcp_hist)
        base_udp = sum(self.udp_hist) / len(self.udp_hist)
        base_icmp = sum(self.icmp_hist) / len(self.icmp_hist)

        pps = max(0.0, float(window.get("packets_per_second", 0.0)))
        tuples = window.get("distinct_inbound_tuples")
        pkts = max(0, int(window.get("packets", 0)))
        tcp, udp, icmp = _proto_shares(window)

        log_pps_ratio = math.log1p(pps) - math.log1p(max(0.0, base_pps_med))
        pps_over_base = pps / max(base_pps_med, 1.0)
        pps_over_p90 = pps / max(base_pps_p90, 1.0)
        if tuples is not None:
            t_val = max(0.0, float(tuples))
            log_tup_ratio = math.log1p(t_val) - math.log1p(max(0.0, base_tup_med))
            tup_over_base = t_val / max(base_tup_med, 1.0)
            pkts_per_flow = float(pkts) / t_val if t_val > 0 else None
        else:
            log_tup_ratio = None
            tup_over_base = None
            pkts_per_flow = None

        proto_drift = abs(tcp - base_tcp) + abs(udp - base_udp) + abs(icmp - base_icmp)
        dest_frac = float(window.get("monitored_destination_fraction", 1.0))

        values = (
            log_pps_ratio, pps_over_base, pps_over_p90,
            log_tup_ratio, tup_over_base,
            tcp, udp, icmp, proto_drift, dest_frac, pkts_per_flow,
        )
        return {
            "schema": RELATIVE_SCHEMA,
            "abstentionReason": None,
            "values": values,
            "dataQuality": quality,
        }


def statistical_rule_score(values):
    """Simple, interpretable statistical baseline combining relative PPS, flow surge, and protocol drift."""
    log_pps_ratio, _pps_base, pps_p90, log_tup_ratio, _tup_base, _t, _u, _i, proto_drift, _df, _ppf = values
    tup_term = 0.0 if log_tup_ratio is None else max(0.0, log_tup_ratio)
    return 0.50 * max(0.0, log_pps_ratio) + 0.30 * tup_term + 0.20 * math.log1p(max(0.0, pps_p90)) + 0.50 * proto_drift


# Shadow windows keep the capture's source: an isolated virtual lab window is never a physical `live` one.
SHADOW_CAPABILITY = {"live": "live_research_shadow", "lab_live": "lab_research_shadow",
                     "offline_replay": "offline_research"}


class DdosShadowDetector:
    """Shadow-mode relative DDoS research detector. Never emits live alarms or incidents."""

    def __init__(
        self,
        *,
        source="live",
        threshold=FIXED_DDOS_THRESHOLD,
        min_warmup=MIN_WARMUP_WINDOWS,
        max_history=MAX_BASELINE_HISTORY,
        freeze_after_warmup=True,
    ):
        if source not in SHADOW_CAPABILITY:
            raise ValueError(f"Unsupported shadow detector source: {source}")
        self.source = source
        self.threshold = float(threshold)
        self.min_warmup = int(min_warmup)
        self.max_history = int(max_history)
        self.freeze_after_warmup = bool(freeze_after_warmup)
        self.baselines = {}
        self.seen_windows = deque(maxlen=4096)
        self.seen_set = set()
        self.recent = deque(maxlen=24)
        self.transitions = []
        self._milestones = set()
        self._peak_transition = None
        self.sequence = 0
        self.warmup_windows = 0
        self.abstained_windows = 0
        self.evaluated_windows = 0
        self.above_threshold_candidates = 0
        self.duplicate_windows_skipped = 0
        self.max_score = None

    def _record_transition(self, milestone, evt, target, *, candidate=False):
        if milestone != "peak_score" and milestone in self._milestones:
            return
        entry = {
            "sequence": self.sequence,
            "milestone": milestone,
            "timestamp": evt["timestamp"],
            "target": target,
            "baselineReadiness": evt.get("baselineReadiness"),
            "abstentionReason": evt.get("abstentionReason"),
            "score": evt.get("score"),
            "threshold": evt.get("threshold"),
            "candidate": bool(candidate),
            "evidenceRef": evt.get("evidenceRef"),
        }
        if milestone == "peak_score":
            self._peak_transition = entry
        else:
            self._milestones.add(milestone)
            if len(self.transitions) < 16:
                self.transitions.append(entry)

    def _baseline_for(self, target):
        if target not in self.baselines:
            if len(self.baselines) >= MAX_TARGETS:
                return None
            self.baselines[target] = TargetBaseline(min_warmup=self.min_warmup, max_history=self.max_history)
        return self.baselines[target]

    def observe(self, window, *, evidence_input_sha256=None, force_benign_warmup=False):
        """Evaluate a closed 5s target window in shadow mode; deduplicates repeated (target, start_utc)."""
        target = str(window.get("target", "target-1"))
        start_utc = int(window.get("start_utc", 0))
        dedup_key = (target, start_utc)
        if dedup_key in self.seen_set:
            self.duplicate_windows_skipped += 1
            return None
        if len(self.seen_windows) == self.seen_windows.maxlen:
            oldest = self.seen_windows.popleft()
            self.seen_set.discard(oldest)
        self.seen_windows.append(dedup_key)
        self.seen_set.add(dedup_key)

        baseline = self._baseline_for(target)
        if baseline is None:
            self.abstained_windows += 1
            return None

        self.sequence += 1
        event_id = str(uuid4())
        ts = datetime.fromtimestamp(start_utc, UTC).isoformat() if start_utc > 0 else datetime.now(UTC).isoformat()
        window_digest = hashlib.sha256(
            json.dumps([target, start_utc, window.get("packets"), window.get("protocol_packets")], sort_keys=True).encode("ascii")
        ).hexdigest()
        evidence_ref = {"id": event_id, "windowSha256": window_digest}
        if evidence_input_sha256:
            evidence_ref["inputSha256"] = evidence_input_sha256

        if not baseline.ready:
            self.abstained_windows += 1
            was_ready = baseline.ready
            if baseline.update(window, force_benign_warmup=force_benign_warmup or True):
                self.warmup_windows += 1
            if baseline.ready and self.freeze_after_warmup:
                baseline.frozen = True
            evt = build_soc_event(
                event_id=event_id,
                timestamp=ts,
                detection_source=self.source,
                detector_name=DETECTOR_NAME,
                model_version=DETECTOR_VERSION,
                attack_type="unknown",
                score=None,
                threshold=self.threshold,
                calibration_status="benign_q99_calibrated",
                traffic_summary={
                    "startUtc": start_utc,
                    "packets": window.get("packets", 0),
                    "packetsPerSecond": window.get("packets_per_second", 0.0),
                    "distinctInboundTuples": window.get("distinct_inbound_tuples"),
                    "visiblyDistinctSources": window.get("visibly_distinct_sources"),
                    "protocolPackets": window.get("protocol_packets", {}),
                },
                evidence_ref=evidence_ref,
                data_quality={
                    "baselineReady": baseline.ready,
                    "baselineReliability": baseline.reliability,
                    "incompleteObservation": bool(window.get("incomplete_transport_headers", 0) > 0 or window.get("flow_limit_hit")),
                    "natSourceCountUncertain": True,
                },
                masked_endpoints=[target],
                model_reliability="research_shadow_only",
                abstention_reason="INSUFFICIENT_BASELINE",
                shadow_mode=True,
                baseline_readiness=baseline.summary(),
            )
            if self.warmup_windows == 1:
                self._record_transition("first_warmup", evt, target)
            if not was_ready and baseline.ready:
                self._record_transition("baseline_ready", evt, target)
            self.recent.append(evt)
            return evt

        rel = baseline.extract_relative(window)
        if not baseline.frozen:
            baseline.update(window, force_benign_warmup=force_benign_warmup)
        score = round(float(statistical_rule_score(rel["values"])), 4)
        self.evaluated_windows += 1
        prev_max = self.max_score
        self.max_score = score if self.max_score is None else max(self.max_score, score)
        is_candidate = score >= self.threshold
        if is_candidate:
            self.above_threshold_candidates += 1

        evt = build_soc_event(
            event_id=event_id,
            timestamp=ts,
            detection_source=self.source,
            detector_name=DETECTOR_NAME,
            model_version=DETECTOR_VERSION,
            attack_type="DoS_DDoS_shadow_candidate" if is_candidate else "none",
            score=score,
            threshold=self.threshold,
            calibration_status="benign_q99_calibrated",
            traffic_summary={
                "startUtc": start_utc,
                "packets": window.get("packets", 0),
                "packetsPerSecond": window.get("packets_per_second", 0.0),
                "distinctInboundTuples": window.get("distinct_inbound_tuples"),
                "visiblyDistinctSources": window.get("visibly_distinct_sources"),
                "protocolPackets": window.get("protocol_packets", {}),
            },
            evidence_ref=evidence_ref,
            data_quality=rel["dataQuality"],
            masked_endpoints=[target],
            model_reliability="research_shadow_only",
            abstention_reason=None,
            shadow_mode=True,
            baseline_readiness=baseline.summary(),
        )
        if self.evaluated_windows == 1:
            self._record_transition("first_evaluated", evt, target, candidate=is_candidate)
        if is_candidate and self.above_threshold_candidates == 1:
            self._record_transition("first_candidate", evt, target, candidate=True)
        if prev_max is None or score > prev_max:
            self._record_transition("peak_score", evt, target, candidate=is_candidate)
        self.recent.append(evt)
        return evt

    def summary(self):
        ready_any = any(b.ready for b in self.baselines.values())
        if not ready_any:
            state = "INSUFFICIENT_BASELINE"
            eval_state = "warming_up"
        elif self.evaluated_windows == 0:
            state = "NO_ATTACK_OBSERVED"
            eval_state = "ready_awaiting_evaluation"
        elif self.above_threshold_candidates > 0:
            state = "SHADOW_CANDIDATE_OBSERVED"
            eval_state = "evaluated"
        else:
            state = "NO_ATTACK_OBSERVED"
            eval_state = "evaluated"
        transitions = list(self.transitions)
        if self._peak_transition is not None:
            transitions.append(self._peak_transition)
        return {
            "shadowMode": True,
            "source": self.source,
            "capabilityStatus": SHADOW_CAPABILITY[self.source],
            "physicalNetwork": self.source == "live",
            "detectorName": DETECTOR_NAME,
            "modelVersion": DETECTOR_VERSION,
            "modelValidationStatus": "research_shadow_only",
            "schema": RELATIVE_SCHEMA,
            "threshold": self.threshold,
            "minWarmupWindows": self.min_warmup,
            "calibrationStatus": "benign_q99_calibrated",
            "status": state,
            "evaluationState": eval_state,
            "alertsGenerated": 0,
            "incidentsGenerated": 0,
            "warmupWindows": self.warmup_windows,
            "abstainedWindows": self.abstained_windows,
            "evaluatedWindows": self.evaluated_windows,
            "aboveThresholdCandidates": self.above_threshold_candidates,
            "duplicateWindowsSkipped": self.duplicate_windows_skipped,
            "maxScore": self.max_score,
            "baselines": {t: b.summary() for t, b in self.baselines.items()},
            "transitions": transitions,
            "recentObservations": list(reversed(self.recent)),
        }
