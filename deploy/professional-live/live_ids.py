"""Bounded, header-only behavioural IDS pipeline shared by live capture and offline replay.

Packets arrive as pcap records (timestamp, wire length, frame prefix up to the 128-byte snaplen).
Only headers and the first payload bytes the snaplen exposes are read. Nothing is inferred that the
capture cannot show: encrypted authentication outcomes, DNS over TLS/HTTPS content and payloads
beyond the snaplen are reported as unobservable instead of being guessed.

Every detector produces *signals*. Whether a signal may become an alarm is decided by the alert
engine from the detector's acceptance gate (`DETECTORS`), never by the detector itself.
"""

from collections import Counter, OrderedDict, deque
from copy import deepcopy
from datetime import UTC, datetime
import hashlib
import hmac
import ipaddress
import json
import math
import threading
from typing import Any

from capture import TCP_ACK, TCP_FIN, TCP_RST, TCP_SYN, endpoints
import lab_timing
from reply_observation import ReplyObservation

SNAPLEN = 128
TIME_TOLERANCE = 1.0          # seconds a timestamp may go backwards before it counts as a regression
MAX_STATE_ITEMS = 120_000     # global budget for tracked (source, target, port) style entries
MAX_ESTABLISHED = 65_536      # LRU of 4-tuples that carried payload
MAX_BEACON_KEYS = 4_096
MAX_DETAIL_ITEMS = 131_072    # per detector and window: peers, sources and tuples kept under budgeted entries
GUARANTEE_DIVISOR = 32        # 1/32 of the shared budget is kept free for each detector that uses it
MAX_KEPT_SIGNALS = 10_000     # signals kept in memory once a sink has received them
RING_SIZE = 2_048             # recent header records kept for evidence samples
EVIDENCE_SAMPLES = 8
INCOMPLETE_LIMIT = 0.2        # incomplete transport header share above which a window is degraded
TCP_URG, TCP_PSH = 0x20, 0x08
STEALTH_FLAGS = {0x00, TCP_FIN, TCP_FIN | TCP_PSH | TCP_URG}
VOLATILE_EVIDENCE = frozenset(("replayId",))
# DETECT-02A: a versioned, additive description of what a flood rule can and cannot claim. It never enters the
# evidence fingerprint and never changes attackType, so stored alerts and existing clients keep their meaning.
FLOOD_CLASSIFICATION_SCHEMA = "agnobet-flood-classification-v1"
FLOOD_DETECTORS = frozenset(("single_source_flood", "distributed_flood", "udp_icmp_flood"))


def flood_classification(detector, metrics, quality):
    """Separate candidate, evidence quality, visible sources and verified class for a flood signal.

    A header-only sensor sees addresses, not senders: NAT can merge them and spoofing can invent them. The
    verified class therefore stays null until an independent source (outside this sensor) confirms it.
    """
    if detector not in FLOOD_DETECTORS:
        return None
    visible = 1 if detector == "single_source_flood" else metrics.get("visibleSources")
    status = (quality or {}).get("status")
    return {
        "schema": FLOOD_CLASSIFICATION_SCHEMA,
        "candidate": "volumetric_flood",
        "legacyAttackType": DETECTORS[detector]["attackType"],
        "evidenceQuality": "sufficient" if status == "ok" else "insufficient",
        "evidenceFlags": list((quality or {}).get("flags", [])),
        "visibleSources": visible if isinstance(visible, int) else None,
        "independentSources": None,
        "sourceAttribution": "unverified",
        "verifiedClass": None,
        "displayClass": "flood_unattributed",
    }

# DETECT-03A: why a signal was not allowed to become an alert. Shared faults come first: they concern every
# detector. A capacity loss concerns only the detector that lost data.
ABSTENTION_SCHEMA = "agnobet-abstention-v1"
ABSTENTION_SCOPES = (
    ("general_data_quality", frozenset(("timestamp_regression", "incomplete_transport_headers"))),
    ("detector_capacity", frozenset(("capacity_exceeded", "conversation_table_full"))),
    ("insufficient_evidence", frozenset(("dns_names_truncated", "conversation_memory_incomplete",
                                         "conversation_history_warmup", "incomplete_udp_headers",
                                         "reply_evidence_incomplete"))),
)


def abstention(flags):
    """Main scope and all reasons of a degraded observation; None when nothing is wrong."""
    if not flags:
        return None
    scope = next((name for name, known in ABSTENTION_SCOPES if known.intersection(flags)), "general_data_quality")
    return {"schema": ABSTENTION_SCHEMA, "scope": scope, "reasons": list(flags)}


GATES = ("research_only", "shadow_ready", "live_candidate", "live_verified", "blocked")

# Acceptance matrix. `liveAlert` is the only switch the alert engine honours.
# Owner decision (2026-12-14): every deterministic detector raises live alerts. Those without real-network
# verification keep `acceptance.liveVerified: False`, which every alert carries and the UI shows as "unverified".
# Research and blocked models stay out of live alerting.
DETECTORS: dict[str, dict[str, Any]] = {
    "portscan_behavior": {
        "kind": "deterministic_rule", "version": "1.0.0", "category": "reconnaissance", "attackType": "PortScan",
        "gate": "live_candidate", "liveAlert": True, "mitre": ["T1046"],
        "dataNeeds": ["TCP SYN / stealth-flag probes", "TCP payload length from IP/TCP headers"],
        "observability": "TCP SYN, NULL, FIN and Xmas probes are visible in 128-byte headers. UDP and ICMP scans are not covered.",
        "falsePositiveRisk": "Network inventory and vulnerability scanners, service discovery bursts.",
        "acceptance": {
            "basis": "offline_replay",
            "criteria": "100% episode recall on labelled scans, 0 alerts on labelled non-scan traffic in the evaluation corpus",
            "report": "docs/reports/AGNOBET_REALTIME_IDS_ACCEPTANCE_TR.md",
            "liveVerified": False,
        },
    },
    "auth_abuse_rate": {
        "kind": "deterministic_rule", "version": "1.0.0", "category": "credential_access", "attackType": "suspected_auth_abuse",
        "gate": "live_candidate", "liveAlert": True, "mitre": ["T1110"],
        "dataNeeds": ["TCP connection starts to SSH/FTP/Telnet/RDP", "FTP 530 replies inside the snaplen"],
        "observability": "Connection rate is visible. SSH/RDP login outcomes are encrypted and never inferred. FTP 530 replies are counted only when visible in plaintext.",
        "falsePositiveRisk": "Automation, monitoring probes and connection pools to the same service.",
        "acceptance": {"basis": "synthetic_lab_only", "criteria": "no independent labelled brute-force capture available locally", "liveVerified": False},
    },
    "beacon_periodicity": {
        "kind": "deterministic_rule", "version": "1.0.0", "category": "command_and_control", "attackType": "periodic_beacon_candidate",
        "gate": "live_candidate", "liveAlert": True, "mitre": ["T1071"],
        "dataNeeds": ["TCP connection start times per source, destination and port"],
        "observability": "Periodic TCP connection starts are visible. Botnet identity and C&C content are not.",
        "falsePositiveRisk": "Update checks, telemetry, keep-alive polling and monitoring agents are periodic by design.",
        "acceptance": {"basis": "offline_replay", "criteria": "benign periodic services observed in the 2018 host captures", "liveVerified": False},
    },
    "dns_anomaly": {
        "kind": "deterministic_rule", "version": "1.0.0", "category": "dns", "attackType": "dns_anomaly",
        "gate": "live_candidate", "liveAlert": True, "mitre": ["T1071.004", "T1568.002"],
        "dataNeeds": ["Plain DNS over UDP/53 query names and response codes inside the snaplen"],
        "observability": "Plain DNS names and NXDOMAIN codes are visible. DNS over TLS/HTTPS and truncated names are not analysed.",
        "falsePositiveRisk": "CDN and cloud generated names, security products issuing encoded lookups.",
        "acceptance": {"basis": "synthetic_lab_only", "criteria": "general anomaly only, no tunnel or DGA attribution", "liveVerified": False},
    },
    "outbound_volume": {
        "kind": "deterministic_rule", "version": "1.0.0", "category": "exfiltration", "attackType": "large_outbound_transfer",
        "gate": "live_candidate", "liveAlert": True, "mitre": ["T1041"],
        "dataNeeds": ["IP total length per direction between an internal and an external host"],
        "observability": "Byte volume and direction are visible. Content and intent are not.",
        "falsePositiveRisk": "Backups, cloud sync and uploads.",
        "acceptance": {"basis": "synthetic_lab_only", "criteria": "volume anomaly, not an exfiltration verdict", "liveVerified": False},
    },
    "single_source_flood": {
        "kind": "deterministic_rule", "version": "1.0.0", "category": "availability", "attackType": "single_source_dos_candidate",
        "gate": "live_candidate", "liveAlert": True, "mitre": ["T1498", "T1499"],
        "dataNeeds": ["Packet rate and SYN packets without ACK per visible source and target"],
        "observability": "Rate floods from one visible address. NAT can merge many senders into one address; low-rate DoS (slowloris) is not visible by rate.",
        "falsePositiveRisk": "SYN repeats, shared addresses and bulk transfers with many SYNs.",
        "acceptance": {"basis": "offline_replay", "criteria": "kept separate from the target-relative DDoS detector", "liveVerified": False},
    },
    "udp_icmp_flood": {
        "kind": "deterministic_rule", "version": "0.1.0", "category": "availability", "attackType": "udp_icmp_flood_candidate",
        "gate": "live_candidate", "liveAlert": True, "mitre": ["T1498.001"],
        "dataNeeds": ["Both directions of UDP/ICMP traffic for the target", "30 s of conversation history before judging"],
        "observability": "Unanswered UDP or ICMP volume per target, independent of TCP SYN. Conversations the target opened "
                         "itself (QUIC downloads, streams it requested) are excluded. Low-rate floods below the rate floor are not visible.",
        "falsePositiveRisk": "One-way unicast media pushed at high rate to a host that did not open the conversation.",
        "acceptance": {"basis": "offline_replay",
                       "criteria": "reply ratio lacks labelled bidirectional attack data",
                       "liveVerified": False},
    },
    "distributed_flood": {
        "kind": "deterministic_rule", "version": "0.1.0", "category": "availability", "attackType": "distributed_dos_candidate",
        "gate": "live_candidate", "liveAlert": True, "mitre": ["T1498", "T1499"],
        "dataNeeds": ["Packet counts towards a target", "Prior contact and both UDP directions"],
        "observability": (
            "Visible sources may be spoofed or merged by NAT. Missing UDP requests can make "
            "responses count towards the candidate even when the packet checks pass."
        ),
        "falsePositiveRisk": "Flash crowds, P2P clients and incomplete UDP request history.",
        "acceptance": {"basis": "isolated_virtual_lab", "criteria": "lab attack test; no labelled real-network DDoS yet",
                       "liveVerified": False},
    },
    "ddos_relative_window": {
        "kind": "statistical_rule", "version": "1.0", "category": "availability", "attackType": "DoS_DDoS_shadow_candidate",
        "gate": "shadow_ready", "liveAlert": False, "mitre": ["T1498"],
        "dataNeeds": ["5 s target windows", "12 benign baseline windows per target"],
        "observability": "Target-relative rate and protocol drift. Visible source count is uncertain behind NAT.",
        "falsePositiveRisk": "Flash crowds and backups. Threshold 3.1596 is calibrated on CICIDS2017 only.",
        "acceptance": {"basis": "offline_replay", "criteria": "independent benign and attack validation outstanding", "liveVerified": False},
    },
    "cicids2017_portscan_model": {
        "kind": "research_model", "version": "research-v1", "category": "reconnaissance", "attackType": "PortScan",
        "gate": "research_only", "liveAlert": False, "mitre": ["T1046"],
        "dataNeeds": ["16 strict complete-flow features"], "observability": "Complete flows only.",
        "falsePositiveRisk": "Evaluated on one lab network (55/71).",
        "acceptance": {"basis": "offline_research", "criteria": "same-lab evaluation only", "liveVerified": False},
    },
    "ctu13_botnet_model": {
        "kind": "research_model", "version": "research-v1", "category": "command_and_control", "attackType": "Botnet",
        "gate": "blocked", "liveAlert": False, "mitre": ["T1071"],
        "dataNeeds": ["Complete flows"], "observability": "Flow statistics only.",
        "falsePositiveRisk": "Cross-network generalisation failed (CTU-13 -> 2018 AUC 0.4707, FPR 48.75%).",
        "acceptance": {"basis": "offline_research", "criteria": "failed cross-network test", "liveVerified": False},
    },
    "suricata_live_engine": {
        "kind": "ids_engine", "version": "8.0.8", "category": "signature", "attackType": "signature",
        "gate": "blocked", "liveAlert": False, "mitre": [],
        "dataNeeds": ["Full packets in an isolated guest"], "observability": "Offline PCAP analysis only.",
        "falsePositiveRisk": "n/a",
        "acceptance": {"basis": "blocked", "criteria": "hard byte/inode quota, guest identity, isolation and RAM gates", "liveVerified": False},
    },
    "zeek_live_engine": {
        "kind": "ids_engine", "version": "9.0.1", "category": "protocol_analysis", "attackType": "protocol_logs",
        "gate": "blocked", "liveAlert": False, "mitre": [],
        "dataNeeds": ["Full packets in an isolated guest"], "observability": "Offline PCAP analysis only.",
        "falsePositiveRisk": "n/a",
        "acceptance": {"basis": "blocked", "criteria": "hard byte/inode quota, guest identity, isolation and RAM gates", "liveVerified": False},
    },
}
AUTH_PORTS = {21: "ftp", 22: "ssh", 23: "telnet", 3389: "rdp"}
# Site-internal address space. Documentation and benchmark ranges count as external peers.
INTERNAL_NETS = tuple(ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "169.254.0.0/16", "fc00::/7", "fe80::/10"))


def is_internal(ip):
    return any(ip in net for net in INTERNAL_NETS if net.version == ip.version)

for _spec in DETECTORS.values():
    if _spec["gate"] not in GATES or (_spec["liveAlert"] and _spec["gate"] not in ("live_candidate", "live_verified")):
        raise RuntimeError("Detector acceptance matrix is inconsistent")


# Historical v1.6.0 isolated loopback scenarios, not per-rule or current build acceptance.
# docs/evidence/attack-lab/ATTACK_LAB_RESULTS_2026-12-14.md
LAB_SCENARIOS = {
    "portscan_behavior": "port_scan",
    "auth_abuse_rate": "ssh_connection_burst",
    "dns_anomaly": "dns_anomaly",
    "beacon_periodicity": "periodic_connections",
    "outbound_volume": "large_upload",
    "single_source_flood": "syn_flood",
    "udp_icmp_flood": "udp_only",
    "distributed_flood": "distributed_flood",
}


def detector_state(name: str, quality: str | None = "ok") -> dict[str, Any]:
    """Internal projection. Neither evidence provenance nor signal metadata grants permission."""
    spec = DETECTORS.get(name)
    if spec is None:
        spec = {"gate": "blocked", "liveAlert": False,
                "acceptance": {"basis": "unknown", "liveVerified": False}}
    acceptance = spec["acceptance"]
    return {
        "gate": spec["gate"],
        "researchOnly": spec["gate"] == "research_only",
        "shadowOnly": spec["gate"] == "shadow_ready" and not spec["liveAlert"],
        "liveAlert": spec["liveAlert"],
        "liveVerified": acceptance["liveVerified"],
        "evidenceBasis": acceptance["basis"],
        "historicalLabScenario": LAB_SCENARIOS.get(name),
        "qualityAbstention": quality != "ok",
    }


def iso(stamp):
    return datetime.fromtimestamp(stamp, UTC).isoformat().replace("+00:00", "Z")


def entropy(text):
    if not text:
        return 0.0
    counts = Counter(text)
    return -sum(c / len(text) * math.log2(c / len(text)) for c in counts.values())


def l4_payload(frame):
    """(protocol number, transport header offset, payload bytes inside the snaplen, TCP sequence number or None)
    or None."""
    if len(frame) < 14:
        return None
    kind, at = int.from_bytes(frame[12:14], "big"), 14
    for _ in range(2):
        if kind not in (0x8100, 0x88a8) or len(frame) < at + 4:
            break
        kind, at = int.from_bytes(frame[at + 2:at + 4], "big"), at + 4
    seg = frame[at:]
    if kind == 0x0800 and len(seg) >= 20 and seg[0] >> 4 == 4:
        if int.from_bytes(seg[6:8], "big") & 0x1fff:
            return None
        code, start = seg[9], (seg[0] & 15) * 4
    elif kind == 0x86dd and len(seg) >= 40 and seg[0] >> 4 == 6:
        code, start = seg[6], 40
    else:
        return None
    l4 = seg[start:]
    if code == 6 and len(l4) >= 20:
        return 6, (l4[12] >> 4) * 4, l4[(l4[12] >> 4) * 4:], int.from_bytes(l4[4:8], "big")
    if code == 17 and len(l4) >= 8:
        return 17, 8, l4[8:], None
    return None


def dns_message(payload):
    """(is_response, rcode, qtype, qname or None if truncated) from a plain DNS message."""
    if len(payload) < 12:
        return None
    flags = int.from_bytes(payload[2:4], "big")
    if int.from_bytes(payload[4:6], "big") != 1 or flags & 0x7800:
        return None
    labels, at = [], 12
    while True:
        if at >= len(payload):
            return bool(flags & 0x8000), flags & 0x0f, None, None
        size = payload[at]
        if size == 0:
            at += 1
            break
        if size > 63 or at + 1 + size > len(payload):
            return bool(flags & 0x8000), flags & 0x0f, None, None
        labels.append(payload[at + 1:at + 1 + size].decode("ascii", errors="replace").lower())
        at += 1 + size
    qtype = int.from_bytes(payload[at:at + 2], "big") if at + 2 <= len(payload) else None
    return bool(flags & 0x8000), flags & 0x0f, qtype, ".".join(labels)


def encoded_label(label, min_length, min_entropy):
    """Long label that looks machine-encoded: hex, digit-heavy base32/base36, or very high entropy.

    Readable generated names (words joined by hyphens) are excluded on purpose.
    """
    if len(label) < min_length or "-" in label or "_" in label:
        return False
    if all(c in "0123456789abcdef" for c in label):
        return True
    digits = sum(c.isdigit() for c in label) / len(label)
    vowels = sum(c in "aeiou" for c in label) / len(label)
    return entropy(label) >= min_entropy or (digits >= 0.2 and vowels < 0.3)


def condition(metric, operator, threshold, observed):
    met = {">=": observed >= threshold, "<=": observed <= threshold}[operator]
    return {"metric": metric, "operator": operator, "threshold": threshold, "observed": observed, "met": met}


# Detectors that use the shared state budget (the beacon rule has its own bounded history).
BUDGETED = ("portscan_behavior", "auth_abuse_rate", "dns_anomaly", "outbound_volume", "single_source_flood",
            "udp_icmp_flood", "distributed_flood")


class LiveIdsPipeline:
    """Feed pcap records; collect signals. Memory is bounded by the constants above."""

    def __init__(self, *, source, mask, evidence, local=None, keep_raw=False,
                 sink=None, window_sink=None, timing=False):
        if source not in ("live", "lab_live", "offline_replay", "lab_simulation"):
            raise ValueError("unknown signal source")
        self.source = source
        self.mask = mask                  # ip -> masked label
        self.evidence = dict(evidence)    # e.g. {"inputSha256": ...} or {"captureSession": ...}
        # Optional set of local addresses (live capture); strings and ipaddress objects are both accepted.
        self.local = None if local is None else frozenset(ipaddress.ip_address(str(ip)) for ip in local)
        self.keep_raw = keep_raw          # evaluation only; never used by the API
        self.sink = sink
        self.window_sink = window_sink
        # DETECT-02A.2: wall and monotonic decision stamps (latency contract). Live captures only: offline
        # replays stay byte-identical, and the stamps are never part of the evidence fingerprint.
        self.timing = bool(timing) and source in ("live", "lab_live")
        self.arrival = None               # (pcap time, clock reading) of the packet being processed
        self.lock = threading.Lock()
        self.cancelled = threading.Event()
        self.signals = []
        self.packets = self.parsed = self.non_ip = self.incomplete = self.transport = 0
        self.regressions = self.capacity_events = self.state_items = 0
        self.max_stamp = None
        self.first_stamp = self.last_stamp = None
        self.signal_count = 0
        self.ring = deque(maxlen=RING_SIZE)
        self.established = OrderedDict()
        # Capacity is accounted per detector: only the detector that lost data is degraded by the loss.
        self.guarantee = MAX_STATE_ITEMS // GUARANTEE_DIVISOR
        self.held = dict.fromkeys(BUDGETED, 0)
        self.spare = self.guarantee * len(BUDGETED)      # guaranteed room that is still unused
        self.lost = Counter()                            # detector -> capacity events
        self.detectors = [PortScan(self), AuthAbuse(self), Beacon(self), DnsAnomaly(self),
                          OutboundVolume(self), SingleSourceFlood(self), UdpIcmpFlood(self), DistributedFlood(self)]
        self.by_name = {d.name: d for d in self.detectors}
        self.scan = self.detectors[0]                    # the only reader of the payload memory

    # ---------------------------------------------------------------- bookkeeping
    def counters(self, detector=None):
        """Shared integrity counters, plus the capacity events of one detector (of all without a name)."""
        capacity = self.capacity_events if detector is None else self.lost[detector]
        return (self.packets, self.transport, self.incomplete, self.regressions, capacity)

    def quality(self, since, detector=None):
        packets, transport, incomplete, regressions, capacity = (
            now - before for now, before in zip(self.counters(detector), since, strict=True))
        ratio = incomplete / transport if transport else 0.0
        flags = []
        if capacity:
            flags.append("capacity_exceeded")
        if regressions:
            flags.append("timestamp_regression")
        if ratio > INCOMPLETE_LIMIT:
            flags.append("incomplete_transport_headers")
        return {"status": "degraded" if flags else "ok", "flags": flags, "packets": packets,
                "incompleteTransportRatio": round(ratio, 4), "timestampRegressions": regressions,
                "capacityEvents": capacity, "snaplenBytes": SNAPLEN}

    def lose(self, detector, kind):
        """An observation this detector needed could not be kept. Its open windows become degraded."""
        self.capacity_events += 1
        self.lost[detector.name] += 1
        detector.losses[kind] += 1

    def reserve(self, detector, items=1):
        """Account tracked state; False (and a capacity event) when the budget has no room for this detector.

        Room that other detectors are guaranteed but do not use yet stays free, so one detector cannot use up
        the evidence of the others. The total budget is unchanged."""
        name = detector.name
        held = self.held[name]
        own = max(0, self.guarantee - held)
        if self.state_items + items + self.spare - own > MAX_STATE_ITEMS:
            self.lose(detector, "state_budget")
            return False
        self.spare -= own - max(0, self.guarantee - held - items)
        self.held[name] = held + items
        self.state_items += items
        return True

    def release(self, detector, items):
        name = detector.name
        held = self.held[name]
        left = max(0, held - items)
        self.spare += max(0, self.guarantee - left) - max(0, self.guarantee - held)
        self.held[name] = left
        self.state_items -= held - left

    def mark_payload(self, a, b, port):
        key = (a, b, port)
        self.established[key] = True
        self.established.move_to_end(key)
        if len(self.established) > MAX_ESTABLISHED:
            (a, b, port), _ = self.established.popitem(last=False)
            self.scan.payload_forgotten(a, b, port)

    def had_payload(self, a, b, port):
        return (a, b, port) in self.established or (b, a, port) in self.established

    def samples(self, predicate, start, end, first_index=None, last_index=None):
        """Masked header samples for one signal: only packets inside that signal's own window.

        Signals are emitted when a later packet closes the window, so the ring already holds newer packets;
        without these bounds a sample could come from the next window."""
        rows = [r for r in self.ring if start <= r[1] <= end
                and (first_index is None or r[0] >= first_index)
                and (last_index is None or r[0] <= last_index) and predicate(r)]
        return [{"index": i, "time": iso(t), "source": self.mask(s), "destination": self.mask(d),
                 "sourcePort": sp, "destinationPort": dp, "protocol": proto, "tcpFlags": flags}
                for i, t, s, d, sp, dp, proto, flags in rows[-EVIDENCE_SAMPLES:]]

    # ---------------------------------------------------------------- signals
    def emit(self, *, detector, rule, severity, confidence, start, end, window_seconds, src, dst, port,
             metrics, conditions, reason, quality, first_index, last_index, sample_filter,
             replies=None):
        spec = DETECTORS[detector]
        samples = self.samples(sample_filter, start, end, first_index, last_index)
        masked_src = self.mask(src)
        masked_dst = self.mask(dst) if dst is not None else None
        dedup = hashlib.sha256(f"{detector}|{rule}|{masked_src}|{masked_dst}|{port}".encode()).hexdigest()[:24]
        window = {"start": iso(start), "end": iso(end), "seconds": window_seconds}
        # Per-run identifiers are excluded so replaying the same capture yields the same fingerprint.
        stable = {k: v for k, v in self.evidence.items() if k not in VOLATILE_EVIDENCE}
        # Keep the v1 evidence identity stable for already ingested UDP/ICMP windows.
        # The original hash included a presentation flag that was always true.
        identity = metrics | {"shadowOnly": True} if detector == "udp_icmp_flood" else metrics
        fingerprint = hashlib.sha256(json.dumps({
            "detector": detector, "rule": rule, "window": window, "metrics": identity, "port": port,
            "source": masked_src, "destination": masked_dst, "evidence": stable,
        }, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        signal = {
            "source": self.source, "detector": detector, "detectorVersion": spec["version"],
            "gate": spec["gate"], "category": spec["category"], "attackType": spec["attackType"], "rule": rule,
            "severity": severity, "confidence": round(confidence, 3), "mitre": spec["mitre"],
            "firstSeen": iso(start if first_index is None else self.first_seen(first_index, start)),
            "lastSeen": iso(end), "window": window,
            "sourceEndpoint": masked_src, "destinationEndpoint": masked_dst, "destinationPort": port,
            "metrics": metrics, "conditions": conditions, "reason": reason, "dataQuality": quality,
            "evidence": {**self.evidence, "packetIndexRange": [first_index, last_index],
                         "windowSha256": fingerprint, "samples": samples},
            "dedupKey": dedup,
        }
        classification = flood_classification(detector, metrics, quality)
        if classification is not None:
            signal["classification"] = classification
        # DETECT-03B: beside the signal, outside metrics and fingerprint
        if replies is not None:
            signal["replyObservation"] = replies
        if self.timing:
            signal["timing"] = {"schema": lab_timing.SCHEMA, "packetWindowEndUtc": window["end"],
                                "packetClock": "pcap_header_host_utc",
                                "decision": lab_timing.stamp("detector_decision")}
            if self.arrival is not None:      # when the sensor read the packet that led to this decision
                signal["timing"]["observed"] = lab_timing.stamp("packet_observed", self.arrival[1]) | {
                    "packetUtc": iso(self.arrival[0])}
        why = abstention(quality["flags"])
        if why is not None:                   # optional: only a signal that may not alert carries it
            signal["abstention"] = why
        if self.keep_raw:
            signal["_raw"] = {"src": str(src), "dst": None if dst is None else str(dst)}
        self.signal_count += 1
        counts = self.by_name[detector]
        counts.signals += 1
        if why is not None:
            counts.degraded_signals += 1
        self.signals.append(signal)
        if self.sink is not None:
            self.sink(signal)
            if len(self.signals) > MAX_KEPT_SIGNALS:     # delivered already; without a sink nothing is dropped
                del self.signals[0]
        return signal

    def first_seen(self, index, fallback):
        for i, t, *_ in self.ring:
            if i == index:
                return t
        return fallback

    # ---------------------------------------------------------------- input
    def observe(self, record):
        if self.cancelled.is_set():
            raise InterruptedError("pipeline_cancelled")
        stamp, wire, frame = record
        with self.lock:
            if self.timing:
                self.arrival = stamp, lab_timing.reading()
            self.packets += 1
            index = self.packets
            if self.max_stamp is not None and stamp < self.max_stamp - TIME_TOLERANCE:
                self.regressions += 1
                stamp = self.max_stamp    # never move windows backwards
            self.max_stamp = stamp if self.max_stamp is None else max(self.max_stamp, stamp)
            self.first_stamp = self.first_stamp or stamp
            self.last_stamp = stamp
            for detector in self.detectors:
                detector.advance(stamp)
            row = endpoints(frame[:SNAPLEN], wire)
            if row is None:
                self.non_ip += 1
                return
            if self.local is not None and row.src not in self.local and row.dst not in self.local:
                return
            self.parsed += 1
            if row.protocol in ("TCP", "UDP"):
                self.transport += 1
                if not row.transport_complete:
                    self.incomplete += 1
            payload = l4_payload(frame[:SNAPLEN]) if row.protocol in ("TCP", "UDP") else None
            self.ring.append((index, stamp, row.src, row.dst, row.sport, row.dport, row.protocol, row.tcp_flags))
            if row.protocol == "TCP" and row.tcp_payload and row.sport is not None:
                self.mark_payload(row.src, row.dst, row.dport)
                self.mark_payload(row.dst, row.src, row.sport)
            for detector in self.detectors:
                detector.packet(index, stamp, row, payload)

    def finish(self):
        with self.lock:
            if self.max_stamp is not None:
                for detector in self.detectors:
                    detector.advance(self.max_stamp + 10 ** 6)
        return self.signals

    def status(self):
        with self.lock:
            return {"source": self.source, "packets": self.packets, "parsed": self.parsed, "nonIp": self.non_ip,
                    "incompleteTransportHeaders": self.incomplete, "timestampRegressions": self.regressions,
                    "capacityEvents": self.capacity_events, "stateItems": self.state_items,
                    "stateBudget": MAX_STATE_ITEMS, "ringSize": len(self.ring), "ringCapacity": RING_SIZE,
                    "signals": self.signal_count,
                    "detectors": {"schema": "agnobet-detector-capacity-v1",
                                  "items": {d.name: d.capacity() for d in self.detectors}},
                    "firstPacketAt": iso(self.first_stamp) if self.first_stamp else None,
                    "lastPacketAt": iso(self.last_stamp) if self.last_stamp else None}


class Windowed:
    """Tumbling observation windows on packet time with an optional grace period before closing."""

    name: str
    seconds = 10
    grace = 0

    def __init__(self, pipe):
        self.pipe = pipe
        self.windows = OrderedDict()   # window index -> (state, counters snapshot, first packet index)
        self.losses = Counter()        # kind -> observations lost to a full table (the window is degraded)
        self.capped = Counter()        # kind -> details beyond a per-entry limit (the decision still holds)
        self.withheld = Counter()      # scope -> candidates dropped inside the detector without a signal
        self.closed = self.degraded = self.signals = self.degraded_signals = 0
        self.incomplete = False        # the window being closed was reported as incomplete
        self.reasons = set()           # why the window being closed is incomplete
        self.degraded_reasons = Counter()   # reason -> degraded windows (one window can have several)
        self.last_window = self.last_reliable = None   # packet time at which the last (reliable) window ended

    def warmup(self):
        """Observation time a detector needs before its windows can be judged; None when it needs none."""
        return None

    def own_table(self):
        """Occupancy of the detector's own table; None when its records count against the shared budget."""
        return None

    def capacity(self):
        """Anonymous counters: how much this detector saw, lost and could not judge."""
        return {"capacityEvents": self.pipe.lost[self.name], "losses": dict(self.losses),
                "detailLimits": dict(self.capped), "stateItems": self.pipe.held.get(self.name),
                "windows": self.closed, "degradedWindows": self.degraded, "signals": self.signals,
                "degradedSignals": self.degraded_signals, "withheld": dict(self.withheld),
                # UI-02A: observation only; no rule reads these.
                "degradedReasons": dict(self.degraded_reasons), "warmup": self.warmup(),
                "ownTable": self.own_table(),
                "lastWindowAt": iso(self.last_window) if self.last_window is not None else None,
                "lastReliableWindowAt": iso(self.last_reliable) if self.last_reliable is not None else None}

    def mark_incomplete(self, start, reasons):
        self.incomplete = True
        self.reasons.update(reasons)
        if self.pipe.window_sink is not None:
            self.pipe.window_sink(self.name, start, False)

    def state(self, stamp, index):
        key = int(stamp // self.seconds)
        if key not in self.windows:
            self.windows[key] = (self.new_state(), self.pipe.counters(self.name), index)
        return self.windows[key][0]

    def advance(self, stamp):
        while self.windows:
            key = next(iter(self.windows))
            end = (key + 1) * self.seconds
            if stamp < end + self.grace:
                break
            state, since, first_index = self.windows.pop(key)
            quality = self.pipe.quality(since, self.name)
            self.incomplete = quality["status"] != "ok"
            self.reasons = set(quality["flags"])
            self.close(state, key * self.seconds, end, quality, first_index)
            self.closed += 1
            self.degraded += self.incomplete
            # The final flush closes windows early: they cannot end after the last packet.
            self.last_window = min(end, self.pipe.max_stamp)
            if self.incomplete:
                self.degraded_reasons.update(self.reasons)
            else:
                self.last_reliable = self.last_window
            if self.pipe.window_sink is not None:
                self.pipe.window_sink(self.name, key * self.seconds, quality["status"] == "ok")

    def new_state(self):
        raise NotImplementedError

    def packet(self, index, stamp, row, payload):
        raise NotImplementedError

    def close(self, state, start, end, quality, first_index):
        raise NotImplementedError


class PortScan(Windowed):
    name = "portscan_behavior"
    seconds = 10
    grace = 5
    MIN_PORTS = 20
    MIN_HOSTS = 20
    HIGH = 100
    MAX_PAYLOAD_SHARE = 0.2

    def new_state(self):
        return {"vertical": {}, "horizontal": {}, "last": {}, "items": 0}

    def packet(self, index, stamp, row, payload):
        if row.protocol != "TCP" or row.tcp_flags is None or row.dport is None:
            return
        flags = row.tcp_flags
        probe = (flags & (TCP_SYN | TCP_ACK | TCP_RST) == TCP_SYN) or (flags & ~TCP_ACK in STEALTH_FLAGS and not flags & TCP_ACK)
        if not probe:
            return
        state = self.state(stamp, index)
        for table, key, value in ((state["vertical"], (row.src, row.dst), row.dport),
                                  (state["horizontal"], (row.src, row.dport), row.dst)):
            bucket = table.get(key)
            if bucket is None or value not in bucket:
                if bucket is not None and len(bucket) >= 4096:
                    self.capped["probed_values"] += 1
                elif self.pipe.reserve(self):          # a key exists only together with a stored value
                    if bucket is None:
                        bucket = table[key] = set()
                    bucket.add(value)
                    state["items"] += 1
            if bucket is not None:
                state["last"][key] = index

    def payload_forgotten(self, a, b, port):
        """The payload memory dropped a connection. It matters only if an open window probed exactly that port."""
        for state, *_ in self.windows.values():
            for src, dst in ((a, b), (b, a)):
                if port in state["vertical"].get((src, dst), ()) or dst in state["horizontal"].get((src, port), ()):
                    self.pipe.lose(self, "payload_memory")
                    return

    def close(self, state, start, end, quality, first_index):
        pipe = self.pipe
        for (src, dst), ports in state["vertical"].items():
            if len(ports) < self.MIN_PORTS:
                continue
            answered = sum(1 for p in ports if pipe.had_payload(src, dst, p))
            share = answered / len(ports)
            self.report("vertical_tcp_probe", src, dst, None, len(ports), share, start, end, quality, first_index,
                        state["last"].get((src, dst)), "port")
        for (src, port), hosts in state["horizontal"].items():
            if len(hosts) < self.MIN_HOSTS:
                continue
            answered = sum(1 for h in hosts if pipe.had_payload(src, h, port))
            share = answered / len(hosts)
            self.report("horizontal_tcp_sweep", src, None, port, len(hosts), share, start, end, quality, first_index,
                        state["last"].get((src, port)), "host")
        pipe.release(self, state["items"])

    def report(self, rule, src, dst, port, distinct, share, start, end, quality, first_index, last_index, unit):
        floor = self.MIN_PORTS if unit == "port" else self.MIN_HOSTS
        conditions = [condition(f"distinct_probed_{unit}s", ">=", floor, distinct),
                      condition("payload_answered_share", "<=", self.MAX_PAYLOAD_SHARE, round(share, 4))]
        if not all(c["met"] for c in conditions):
            return
        severity = "high" if distinct >= self.HIGH else "medium"
        confidence = min(0.95, 0.6 + 0.35 * min(1.0, (distinct - floor) / (self.HIGH * 2 - floor))) * (1 - share)
        if dst is not None:
            reason = {"en": f"{distinct} distinct TCP ports on one target probed within {self.seconds} s; "
                            f"{share:.0%} of them carried payload.",
                      "tr": f"{self.seconds} sn içinde tek hedefte {distinct} farklı TCP portu yoklandı; "
                            f"bunların %{share * 100:.0f} kadarında veri taşındı."}
            pick = lambda r: r[2] == src and r[3] == dst
        else:
            reason = {"en": f"{distinct} distinct hosts probed on TCP/{port} within {self.seconds} s; "
                            f"{share:.0%} of them carried payload.",
                      "tr": f"{self.seconds} sn içinde TCP/{port} üzerinde {distinct} farklı host yoklandı; "
                            f"bunların %{share * 100:.0f} kadarında veri taşındı."}
            pick = lambda r: r[2] == src and r[5] == port
        self.pipe.emit(detector="portscan_behavior", rule=rule, severity=severity, confidence=confidence,
                       start=start, end=end, window_seconds=self.seconds, src=src, dst=dst, port=port,
                       metrics={f"distinctProbed{unit.title()}s": distinct, "payloadAnsweredShare": round(share, 4)},
                       conditions=conditions, reason=reason, quality=quality, first_index=first_index,
                       last_index=last_index, sample_filter=(pick))


class AuthAbuse(Windowed):
    name = "auth_abuse_rate"
    seconds = 60
    MIN_ATTEMPTS = 10
    MIN_FTP_FAILURES = 5

    MAX_TRACKED = 4096

    def new_state(self):
        return {"attempts": Counter(), "ports": {}, "ftp530": Counter(), "ftp_seen": set(), "ftp_keys": set(), "ftp_pending": set(),
                "retransmissions": Counter(), "last": {}, "items": 0}

    def packet(self, index, stamp, row, payload):
        if row.protocol != "TCP" or row.tcp_flags is None:
            return
        if row.dport in AUTH_PORTS and row.tcp_flags & (TCP_SYN | TCP_ACK) == TCP_SYN:
            state = self.state(stamp, index)
            key = (row.src, row.dst, row.dport)
            ports = state["ports"].get(key)
            if ports is None:
                if not self.pipe.reserve(self):
                    return
                ports = state["ports"][key] = {row.sport}
                state["items"] += 1
                state["attempts"][key] = 1
                state["last"][key] = index
                return
            # A connection attempt is one client source port. Repeated SYNs from the same port are TCP
            # retransmissions (an unreachable or filtered server), not new login attempts.
            if row.sport in ports:
                state["retransmissions"][key] += 1
                return
            if len(ports) >= self.MAX_TRACKED:
                self.capped["client_ports"] += 1       # far above the threshold: the count may include repeats
            elif self.pipe.reserve(self):
                ports.add(row.sport)
                state["items"] += 1
            else:
                return
            state["attempts"][key] += 1
            state["last"][key] = index
        elif row.sport == 21 and payload is not None and payload[2][:4] in (b"530 ", b"530-"):
            state = self.state(stamp, index)
            key = (row.dst, row.src, 21)   # client, server, service
            conn = (row.dst, row.dport)    # client address and its control-connection port
            # A retransmitted reply carries the same sequence number on the same connection: count it once.
            mark = (conn, payload[3])
            if mark in state["ftp_seen"]:
                state["retransmissions"][key] += 1
                return
            if len(state["ftp_seen"]) >= self.MAX_TRACKED:
                # A repeated reply can no longer be recognised. Below the threshold it could create a signal.
                if state["ftp530"][key] < self.MIN_FTP_FAILURES:
                    self.pipe.lose(self, "ftp_reply_memory")
                    return
                self.capped["ftp_replies"] += 1
            else:
                if key not in state["ftp_keys"]:
                    if not self.pipe.reserve(self):
                        return
                    state["ftp_keys"].add(key)
                    state["items"] += 1
                state["ftp_seen"].add(mark)
            text = payload[2]
            # RFC 959 multi-line reply: "530-..." opens it and a later "530 ..." line closes it. One rejection,
            # even when the closing line arrives in its own segment.
            if text[:4] == b"530 " and conn in state["ftp_pending"]:
                state["ftp_pending"].discard(conn)
                return
            if text[:4] == b"530-" and b"\n530 " not in text and len(state["ftp_pending"]) < self.MAX_TRACKED:
                state["ftp_pending"].add(conn)
            state["ftp530"][key] += 1
            state["last"][key] = index

    def close(self, state, start, end, quality, first_index):
        for key in dict.fromkeys([*state["attempts"], *state["ftp530"]]):      # first seen first
            client, server, port = key
            attempts, failures = state["attempts"][key], state["ftp530"][key]
            service = AUTH_PORTS[port]
            if failures >= self.MIN_FTP_FAILURES:
                rule, severity, confidence = "ftp_login_failures_visible", "medium", 0.8
                conditions = [condition("ftp_530_replies", ">=", self.MIN_FTP_FAILURES, failures)]
                reason = {"en": f"{failures} plaintext FTP '530' login rejections to one client within {self.seconds} s.",
                          "tr": f"{self.seconds} sn içinde tek istemciye {failures} açık metin FTP '530' giriş reddi görüldü."}
            elif attempts >= self.MIN_ATTEMPTS:
                rule, severity, confidence = "connection_rate_only", "low", 0.45
                conditions = [condition("connection_attempts", ">=", self.MIN_ATTEMPTS, attempts)]
                reason = {"en": f"{attempts} new {service.upper()} connections from one source within {self.seconds} s. "
                                "Login outcomes are not observable; this is not a confirmed brute force.",
                          "tr": f"{self.seconds} sn içinde tek kaynaktan {attempts} yeni {service.upper()} bağlantısı. "
                                "Giriş sonucu gözlenemez; doğrulanmış kaba kuvvet değildir."}
            else:
                continue
            self.pipe.emit(detector="auth_abuse_rate", rule=rule, severity=severity, confidence=confidence,
                           start=start, end=end, window_seconds=self.seconds, src=client, dst=server, port=port,
                           metrics={"connectionAttempts": attempts, "ftp530Replies": failures, "service": service,
                                    "retransmissionsIgnored": state["retransmissions"][key],
                                    "loginOutcomeObservable": port == 21},
                           conditions=conditions, reason=reason, quality=quality, first_index=first_index,
                           last_index=state["last"].get(key),
                           sample_filter=(lambda r: {r[2], r[3]} == {client, server} and port in (r[4], r[5])))
        self.pipe.release(self, state["items"])


class Beacon(Windowed):
    name = "beacon_periodicity"
    seconds = 60
    MIN_STARTS = 8
    MAX_CV = 0.1
    MIN_PERIOD, MAX_PERIOD = 10.0, 3600.0

    def __init__(self, pipe):
        super().__init__(pipe)
        self.history = OrderedDict()   # (src, dst, port) -> deque of (stamp, index)
        self.reported = {}

    def own_table(self):
        return {"kind": "connection_history", "items": len(self.history), "limit": MAX_BEACON_KEYS}

    def new_state(self):
        return {"touched": {}}         # insertion order keeps the order of signals reproducible

    def packet(self, index, stamp, row, payload):
        if row.protocol != "TCP" or row.tcp_flags is None or row.tcp_flags & (TCP_SYN | TCP_ACK) != TCP_SYN:
            return
        key = (row.src, row.dst, row.dport)
        if key not in self.history:
            if len(self.history) >= MAX_BEACON_KEYS:
                self.state(stamp, index)               # opened first, so the loss belongs to this window
                old, starts = self.history.popitem(last=False)
                for open_state, *_ in self.windows.values():
                    open_state["touched"].pop(old, None)
                # Idle for longer than any interval the rule accepts: nothing it could have reported is lost.
                if stamp - starts[-1][0] <= 2 * self.MAX_PERIOD:
                    self.pipe.lose(self, "connection_history")
            self.history[key] = deque(maxlen=16)
        self.history.move_to_end(key)
        starts = self.history[key]
        # Same client port again = SYN retransmission of the same connection, not a new periodic start.
        if starts and starts[-1][2] == row.sport:
            return
        starts.append((stamp, index, row.sport))
        self.state(stamp, index)["touched"][key] = None

    def close(self, state, start, end, quality, first_index):
        for key in state["touched"]:
            starts = self.history.get(key)
            if not starts or len(starts) < self.MIN_STARTS:
                continue
            times = [t for t, *_ in starts]
            gaps = [b - a for a, b in zip(times, times[1:])]
            mean = sum(gaps) / len(gaps)
            if mean <= 0:
                continue
            cv = math.sqrt(sum((g - mean) ** 2 for g in gaps) / len(gaps)) / mean
            conditions = [condition("connection_starts", ">=", self.MIN_STARTS, len(starts)),
                          condition("interval_cv", "<=", self.MAX_CV, round(cv, 4)),
                          condition("mean_interval_seconds", ">=", self.MIN_PERIOD, round(mean, 3)),
                          condition("mean_interval_seconds_max", "<=", self.MAX_PERIOD, round(mean, 3))]
            if not all(c["met"] for c in conditions):
                continue
            # Report a periodic key once, then again only after a further full run of new starts.
            last = self.reported.get(key)
            if last is not None and sum(1 for _, i, _ in starts if i > last) < self.MIN_STARTS:
                continue
            self.reported[key] = starts[-1][1]
            if len(self.reported) > MAX_BEACON_KEYS:
                self.reported.pop(next(iter(self.reported)))
            src, dst, port = key
            self.pipe.emit(
                detector="beacon_periodicity", rule="periodic_tcp_connection_starts", severity="low", confidence=0.5,
                start=times[0], end=times[-1], window_seconds=round(times[-1] - times[0], 3), src=src, dst=dst,
                port=port, metrics={"connectionStarts": len(starts), "meanIntervalSeconds": round(mean, 3),
                                    "intervalCv": round(cv, 4)},
                conditions=conditions,
                reason={"en": f"{len(starts)} TCP connection starts every {mean:.1f} s (CV {cv:.3f}). "
                              "Periodicity alone does not identify a botnet or C&C server.",
                        "tr": f"Her {mean:.1f} sn'de bir {len(starts)} TCP bağlantı başlangıcı (CV {cv:.3f}). "
                              "Periyodiklik tek başına botnet veya C&C kimliği göstermez."},
                quality=quality, first_index=starts[0][1], last_index=starts[-1][1],
                sample_filter=(lambda r: r[2] == src and r[3] == dst and r[5] == port))


class DnsAnomaly(Windowed):
    name = "dns_anomaly"
    seconds = 60
    MIN_ENCODED = 15
    MIN_LABEL = 24
    MIN_ENTROPY = 4.0
    SUFFIX_SHARE = 0.8
    MIN_NXDOMAIN = 10
    MIN_NX_ENTROPY = 3.0
    MAX_TRUNCATED_SHARE = 0.5

    def new_state(self):
        return {"queries": Counter(), "encoded": {}, "nx": {}, "truncated": Counter(), "last": {},
                "clients": set(), "items": 0}

    def packet(self, index, stamp, row, payload):
        if row.protocol != "UDP" or payload is None or 53 not in (row.sport, row.dport):
            return
        message = dns_message(payload[2])
        if message is None:
            return
        response, rcode, _, name = message
        client = row.dst if response else row.src
        state = self.state(stamp, index)
        if client not in state["clients"]:
            if not self.pipe.reserve(self):
                return
            state["clients"].add(client)
            state["items"] += 1
        if name is None:
            state["truncated"][client] += 1
            return
        state["last"][client] = index
        first = name.split(".")[0]
        suffix = ".".join(name.split(".")[-2:])
        if not response:
            state["queries"][client] += 1
            if encoded_label(first, self.MIN_LABEL, self.MIN_ENTROPY):
                bucket = state["encoded"].get(client)
                if bucket is None or suffix not in bucket:
                    if not self.pipe.reserve(self):
                        return
                    state["items"] += 1
                    bucket = state["encoded"].setdefault(client, Counter())
                bucket[suffix] += 1
        elif rcode == 3:
            names = state["nx"].get(client, ())
            if first in names:
                return
            if len(names) >= 512:
                self.capped["nxdomain_names"] += 1
            elif self.pipe.reserve(self):
                state["nx"].setdefault(client, set()).add(first)
                state["items"] += 1

    def close(self, state, start, end, quality, first_index):
        clients = dict.fromkeys([*state["queries"], *state["nx"], *state["truncated"]])
        for client in clients:
            total = state["queries"][client] + state["truncated"][client]
            truncated = state["truncated"][client] / total if total else 0.0
            q = dict(quality)
            if truncated > self.MAX_TRUNCATED_SHARE:
                self.mark_incomplete(start, ("dns_names_truncated",))
                q = {**q, "status": "degraded", "flags": [*q["flags"], "dns_names_truncated"]}
            encoded = state["encoded"].get(client, Counter())
            count = sum(encoded.values())
            if count >= self.MIN_ENCODED:
                suffix, top = encoded.most_common(1)[0]
                share = top / count
                conditions = [condition("encoded_long_label_queries", ">=", self.MIN_ENCODED, count),
                              condition("single_suffix_share", ">=", self.SUFFIX_SHARE, round(share, 4))]
                if all(c["met"] for c in conditions):
                    self.pipe.emit(
                        detector="dns_anomaly", rule="encoded_label_query_burst", severity="low", confidence=0.55,
                        start=start, end=end, window_seconds=self.seconds, src=client, dst=None, port=53,
                        metrics={"encodedQueries": count, "queries": state["queries"][client], "suffixShare": round(share, 4),
                                 "suffix": suffix, "truncatedShare": round(truncated, 4)},
                        conditions=conditions,
                        reason={"en": f"{count} long high-entropy DNS labels under one suffix within {self.seconds} s. "
                                      "General anomaly; not a confirmed tunnel.",
                                "tr": f"{self.seconds} sn içinde tek sonek altında {count} uzun, yüksek entropili DNS etiketi. "
                                      "Genel anomali; doğrulanmış tünel değildir."},
                        quality=q, first_index=first_index, last_index=state["last"].get(client),
                        sample_filter=(lambda r: client in (r[2], r[3]) and 53 in (r[4], r[5])))
            nx = state["nx"].get(client, set())
            if len(nx) >= self.MIN_NXDOMAIN:
                mean_entropy = sum(entropy(n) for n in nx) / len(nx)
                conditions = [condition("distinct_nxdomain_names", ">=", self.MIN_NXDOMAIN, len(nx)),
                              condition("mean_label_entropy", ">=", self.MIN_NX_ENTROPY, round(mean_entropy, 4))]
                if all(c["met"] for c in conditions):
                    self.pipe.emit(
                        detector="dns_anomaly", rule="nxdomain_burst", severity="low", confidence=0.5,
                        start=start, end=end, window_seconds=self.seconds, src=client, dst=None, port=53,
                        metrics={"distinctNxdomain": len(nx), "meanLabelEntropy": round(mean_entropy, 4),
                                 "truncatedShare": round(truncated, 4)},
                        conditions=conditions,
                        reason={"en": f"{len(nx)} distinct NXDOMAIN names within {self.seconds} s. "
                                      "DGA-like pattern candidate; not a malware attribution.",
                                "tr": f"{self.seconds} sn içinde {len(nx)} farklı NXDOMAIN adı. "
                                      "DGA benzeri örüntü adayı; zararlı yazılım atfı değildir."},
                        quality=q, first_index=first_index, last_index=state["last"].get(client),
                        sample_filter=(lambda r: client in (r[2], r[3]) and 53 in (r[4], r[5])))
        self.pipe.release(self, state["items"])


class OutboundVolume(Windowed):
    name = "outbound_volume"
    seconds = 60
    MIN_BYTES = 8 * 1024 * 1024
    MIN_RATIO = 20.0

    def new_state(self):
        return {"bytes": {}, "last": {}}

    def packet(self, index, stamp, row, payload):
        if row.ip_bytes is None or row.sport is None:
            return
        local = self.pipe.local or ()
        src_internal = is_internal(row.src) or row.src in local
        dst_internal = is_internal(row.dst) or row.dst in local
        if src_internal == dst_internal:
            return
        internal, external, port = (row.src, row.dst, row.dport) if src_internal else (row.dst, row.src, row.sport)
        state = self.state(stamp, index)
        key = (internal, external, port)
        if key not in state["bytes"]:
            if not self.pipe.reserve(self):
                return
            state["bytes"][key] = [0, 0]
        state["bytes"][key][0 if src_internal else 1] += row.ip_bytes
        state["last"][key] = index

    def close(self, state, start, end, quality, first_index):
        for (internal, external, port), (out, inbound) in state["bytes"].items():
            ratio = out / max(inbound, 1)
            conditions = [condition("outbound_ip_bytes", ">=", self.MIN_BYTES, out),
                          condition("outbound_inbound_ratio", ">=", self.MIN_RATIO, round(ratio, 2))]
            if not all(c["met"] for c in conditions):
                continue
            self.pipe.emit(
                detector="outbound_volume", rule="large_asymmetric_upload", severity="low", confidence=0.4,
                start=start, end=end, window_seconds=self.seconds, src=internal, dst=external, port=port,
                metrics={"outboundIpBytes": out, "inboundIpBytes": inbound, "ratio": round(ratio, 2)},
                conditions=conditions,
                reason={"en": f"{out:,} IP bytes uploaded to one external host within {self.seconds} s "
                              f"({ratio:.0f}x the reply volume). Volume anomaly only.",
                        "tr": f"{self.seconds} sn içinde tek dış hosta {out:,} IP bayt yüklendi "
                              f"(yanıt hacminin {ratio:.0f} katı). Yalnızca hacim anomalisi."},
                quality=quality, first_index=first_index, last_index=state["last"].get((internal, external, port)),
                sample_filter=(lambda r: {r[2], r[3]} == {internal, external}))
        self.pipe.release(self, len(state["bytes"]))


class SingleSourceFlood(Windowed):
    name = "single_source_flood"
    seconds = 10
    MIN_PACKETS = 2000
    MIN_NEW_CONNECTIONS = 100

    def new_state(self):
        return {"packets": Counter(), "syn": Counter(), "last": {}, "replies": ReplyObservation()}

    def packet(self, index, stamp, row, payload):
        state = self.state(stamp, index)
        key = (row.src, row.dst)
        if key not in state["packets"] and not self.pipe.reserve(self):
            return
        state["packets"][key] += 1
        if row.tcp_flags is not None and row.tcp_flags & (TCP_SYN | TCP_ACK) == TCP_SYN:
            state["syn"][key] += 1
        state["last"][key] = index
        if row.tcp_flags is not None:
            state["replies"].packet(stamp, row)      # observation only; close() decides without it

    def close(self, state, start, end, quality, first_index):
        for (src, dst), packets in state["packets"].items():
            # V1 retains new_tcp_connections as a condition key. The count includes repeats.
            syn = state["syn"][(src, dst)]
            conditions = [condition("packets_per_window", ">=", self.MIN_PACKETS, packets),
                          condition("new_tcp_connections", ">=", self.MIN_NEW_CONNECTIONS, syn)]
            if not all(c["met"] for c in conditions):
                continue
            syn_share = syn / packets
            self.pipe.emit(
                detector="single_source_flood", rule="visible_source_packet_rate", severity="medium", confidence=0.4,
                start=start, end=end, window_seconds=self.seconds, src=src, dst=dst, port=None,
                metrics={"packets": packets, "packetsPerSecond": round(packets / self.seconds, 1),
                         "synShare": round(syn_share, 4), "natSourceCountUncertain": True},
                conditions=conditions,
                reason={
                    "en": (
                        f"{packets} packets from one visible address to one target in "
                        f"{self.seconds} s, including {syn} SYN packets without ACK. "
                        "Repeats count. NAT may hide senders. Connections are unconfirmed."
                    ),
                    "tr": (
                        f"{self.seconds} sn içinde görünen tek adresten bir hedefe "
                        f"{packets} paket. ACK olmadan {syn} SYN paketi görüldü. "
                        "Tekrarlar dahildir. "
                        "NAT gönderenleri gizleyebilir. Bağlantı sayısı doğrulanmadı."  # noqa: RUF001
                    ),
                },
                quality=quality, first_index=first_index, last_index=state["last"].get((src, dst)),
                sample_filter=(lambda r, s=src, d=dst: r[2] == s and r[3] == d),
                replies=state["replies"].view(
                    src, dst, syn=syn, end=end, reverse_seen=(dst, src) in state["packets"],
                    local=self.pipe.local,
                    window_ok=quality["status"] == "ok", seconds=self.seconds))
        self.pipe.release(self, len(state["packets"]))


class UdpIcmpFlood(Windowed):
    """Candidate UDP/ICMP volume towards one target.

    Separate from SingleSourceFlood, which needs TCP SYN. Conditions were fixed before evaluation and are
    not fitted to any dataset: MIN_UDP_PPS sits above a single 4K unicast stream (~2,200 pps of full frames).
    """

    name = "udp_icmp_flood"
    seconds = 10
    MIN_UDP_PPS = 5000
    MIN_ICMP_PPS = 1000
    MAX_REPLY_RATIO = 0.02          # UDP target->peer / peer->target; ICMP unreachable is not a reply
    MIN_PROTOCOL_SHARE = 0.8        # flood protocol share of all packets towards the target
    SUPPORT_TUPLES = 20             # supporting only: spread of source tuples
    HISTORY_SECONDS = 30            # conversation initiators are unknown before this
    MAX_CONVERSATIONS = 50_000

    def __init__(self, pipe):
        super().__init__(pipe)
        self.initiator = OrderedDict()   # (lower endpoint, higher endpoint) -> initiating endpoint
        self.last_loss = None            # packet time when a conversation still in use was dropped
        self.abstentions = []            # (window start, rule, reasons): candidates not judged on incomplete data

    def new_state(self):
        return {"inbound": {}, "last": {}, "detail": 0}

    def _initiator(self, row, stamp):
        a, b = (row.src, row.sport), (row.dst, row.dport)
        key = (a, b) if (int(row.src), row.sport or 0) <= (int(row.dst), row.dport or 0) else (b, a)
        if key in self.initiator:
            self.initiator.move_to_end(key)
            opener, _ = self.initiator[key]
            self.initiator[key] = opener, stamp
            return opener
        if len(self.initiator) >= self.MAX_CONVERSATIONS:
            _, (_, used) = self.initiator.popitem(last=False)
            # After HISTORY_SECONDS of silence the initiator counts as unknown anyway, as at the start.
            if stamp - used < self.HISTORY_SECONDS:
                self.last_loss = stamp
                self.pipe.lose(self, "conversation_table")
        self.initiator[key] = a, stamp
        return a

    def _peer(self, state, item, address):
        """Count a peer; a target always keeps its first one."""
        peers = item["peers"]
        if address in peers:
            peers[address] += 1
        elif not peers or (len(peers) < 4096 and state["detail"] < MAX_DETAIL_ITEMS):
            peers[address] = 1
            state["detail"] += 1
        else:
            item["peers_full"] = True
            self.capped["peers"] += 1

    def _target(self, state, dst):
        item = state["inbound"].get(dst)
        if item is None:
            if not self.pipe.reserve(self):
                return None
            item = state["inbound"][dst] = {"udp": 0, "icmp": 0, "other": 0, "udp_self_opened": 0, "udp_reply": 0,
                                            "icmp_from_target": 0, "peers": Counter(), "tuples": set(),
                                            "incomplete": 0, "peers_full": False, "udp_back_unknown": 0}
        return item

    def packet(self, index, stamp, row, payload):
        state = self.state(stamp, index)
        proto = row.protocol
        opener = self._initiator(row, stamp) if proto == "UDP" and row.sport is not None else None
        # Towards the target.
        if not (row.dst.is_multicast or row.dst == ipaddress.ip_address("255.255.255.255") or row.dst.is_unspecified):
            item = self._target(state, row.dst)
            if item is not None:
                if proto == "UDP":
                    if opener == (row.dst, row.dport):
                        item["udp_self_opened"] += 1      # the target asked for this traffic (QUIC, streams, DNS answers)
                    else:
                        item["udp"] += 1
                        self._peer(state, item, row.src)
                        source = (row.src, row.sport, row.dport)
                        if source not in item["tuples"]:
                            if len(item["tuples"]) < 4096 and state["detail"] < MAX_DETAIL_ITEMS:
                                item["tuples"].add(source)
                                state["detail"] += 1
                            else:
                                self.capped["source_tuples"] += 1
                    if not row.transport_complete:
                        item["incomplete"] += 1
                elif proto in ("ICMP", "ICMPv6"):
                    item["icmp"] += 1
                    self._peer(state, item, row.src)
                else:
                    item["other"] += 1
                state["last"][row.dst] = index
        # From the target back to a peer.
        back = state["inbound"].get(row.src)
        if back is not None and row.dst not in back["peers"]:
            if proto == "UDP" and back["peers_full"]:
                back["udp_back_unknown"] += 1       # maybe a reply to a peer that no longer fitted
        elif back is not None:
            if proto == "UDP":
                back["udp_reply"] += 1
            elif proto in ("ICMP", "ICMPv6"):
                back["icmp_from_target"] += 1

    def warmup(self):
        first, last = self.pipe.first_stamp, self.pipe.max_stamp
        seen = 0.0 if first is None else min(self.HISTORY_SECONDS, max(0.0, last - first))
        return {"requiredSeconds": self.HISTORY_SECONDS, "observedSeconds": round(seen, 1)}

    def close(self, state, start, end, quality, first_index):
        warm = self.pipe.first_stamp is not None and start >= self.pipe.first_stamp + self.HISTORY_SECONDS
        flags = list(quality["flags"])
        if not warm:
            flags.append("conversation_history_warmup")
        if self.last_loss is not None and start < self.last_loss + self.HISTORY_SECONDS:
            flags.append("conversation_table_full")
        if flags:
            self.mark_incomplete(start, flags)
        for dst, it in state["inbound"].items():
            total = it["udp"] + it["udp_self_opened"] + it["icmp"] + it["other"]
            for rule, count, floor in (("unanswered_udp_rate", it["udp"], self.MIN_UDP_PPS),
                                       ("icmp_rate", it["icmp"], self.MIN_ICMP_PPS)):
                if count < floor * self.seconds:
                    continue
                share = count / total if total else 0.0
                conditions = [condition("packets_per_second", ">=", floor, round(count / self.seconds, 1)),
                              condition("protocol_share", ">=", self.MIN_PROTOCOL_SHARE, round(share, 4))]
                if rule == "unanswered_udp_rate":
                    ratio = it["udp_reply"] / count
                    conditions.append(condition("reply_ratio", "<=", self.MAX_REPLY_RATIO, round(ratio, 4)))
                    tuples = condition("distinct_source_tuples", ">=", self.SUPPORT_TUPLES, len(it["tuples"]))
                    tuples["required"] = False
                    conditions.append(tuples)
                if not all(c["met"] for c in conditions if c.get("required", True)):
                    continue
                reasons = flags + (["incomplete_udp_headers"] if it["incomplete"] > INCOMPLETE_LIMIT * count else [])
                if rule == "unanswered_udp_rate" and (
                        it["udp_reply"] + it["udp_back_unknown"]) / count > self.MAX_REPLY_RATIO:
                    reasons.append("reply_evidence_incomplete")
                if reasons:
                    self.mark_incomplete(start, reasons)
                    self.withheld[abstention(reasons)["scope"]] += 1
                    # Abstain: a flood claim needs complete observation of both directions.
                    if len(self.abstentions) < 1000:
                        self.abstentions.append((start, rule, reasons))
                    continue
                policy = detector_state("udp_icmp_flood", quality["status"])
                if policy["shadowOnly"]:
                    en, tr = "Shadow only.", "Gölge modunda."
                elif not policy["liveAlert"]:
                    en, tr = "Alerts disabled.", "Alarm izni yok."
                elif policy["liveVerified"]:
                    en, tr = "Eligible for alerting.", "Alarm izni var."
                else:
                    en = "Alert candidate, unverified on physical networks."
                    tr = "Fiziksel ağda doğrulanmamış alarm adayı."  # noqa: RUF001
                protocol = "UDP" if rule == "unanswered_udp_rate" else "ICMP"
                peers = len(it["peers"])
                if protocol == "UDP":
                    en += " Missing requests can make replies count."
                    tr += " Eksik istekler yanıtların da sayılmasına yol açabilir."  # noqa: RUF001
                self.pipe.emit(
                    detector="udp_icmp_flood", rule=rule, severity="medium", confidence=0.35,
                    start=start, end=end, window_seconds=self.seconds, src=it["peers"].most_common(1)[0][0],
                    dst=dst, port=None,
                    metrics={"packets": count, "packetsPerSecond": round(count / self.seconds, 1),
                             "visibleSources": len(it["peers"]), "sourceTuples": len(it["tuples"]),
                             "topSourceShare": round(it["peers"].most_common(1)[0][1] / max(sum(it["peers"].values()), 1), 4),
                             "targetOpenedPackets": it["udp_self_opened"], "udpReplies": it["udp_reply"],
                             "icmpFromTarget": it["icmp_from_target"],
                             "natSourceCountUncertain": True,
                             "shadowOnly": policy["shadowOnly"]},
                    conditions=conditions,
                    reason={"en": f"{count} {protocol} packets to one target in "
                                  f"{self.seconds} s from {peers} visible address(es). {en}",
                            "tr": f"{self.seconds} sn içinde {peers} görünen adresten "
                                  f"bir hedefe {count} {protocol} paketi. {tr}"},
                    quality=quality, first_index=first_index, last_index=state["last"].get(dst),
                    sample_filter=(lambda r, d=dst: r[3] == d))
        self.pipe.release(self, len(state["inbound"]))


class DistributedFlood(Windowed):
    """Many visible sources sending unsolicited traffic to one target within one window (distributed DoS).

    Unsolicited towards a target: TCP SYN without ACK, ICMP, and UDP from a peer the target never opened a
    conversation with (it never sent that peer UDP or a TCP SYN). Separate from SingleSourceFlood (one visible
    source) and UdpIcmpFlood (rate floor per target). Conditions were fixed before the lab test, not fitted.
    """

    name = "distributed_flood"
    seconds = 10
    MIN_SOURCES = 20
    MIN_PACKETS = 3000              # unsolicited packets per window (300/s)
    MAX_TOP_SHARE = 0.5             # no single source carries most of it
    MIN_UNSOLICITED_SHARE = 0.6     # of all packets towards the target
    MAX_CONTACTED = 50_000
    MAX_SOURCES = 4096
    HISTORY_SECONDS = 30            # as in UdpIcmpFlood: how long a conversation is taken as current

    def __init__(self, pipe):
        super().__init__(pipe)
        self.contacted = OrderedDict()   # (target, peer) -> last time the target sent to this peer
        self.forgotten = OrderedDict()   # target -> time one of its recent conversations was dropped

    def new_state(self):
        return {"targets": {}, "last": {}, "detail": 0}

    def _forget(self, stamp):
        """Drop the oldest conversation. Only a recent one of a host that receives traffic matters: its answers
        would now count as unsolicited. The conversations of spoofed senders do not."""
        (target, _), used = self.contacted.popitem(last=False)
        if stamp - used < self.HISTORY_SECONDS and any(target in s["targets"] for s, *_ in self.windows.values()):
            self.capped["conversations"] += 1
            self.forgotten[target] = stamp
            self.forgotten.move_to_end(target)
            if len(self.forgotten) > self.MAX_SOURCES:
                self.forgotten.popitem(last=False)

    def packet(self, index, stamp, row, payload):
        dst = row.dst
        syn = row.tcp_flags is not None and row.tcp_flags & (TCP_SYN | TCP_ACK) == TCP_SYN
        if row.protocol == "UDP" or (row.protocol == "TCP" and syn):
            key = (row.src, dst)
            if key in self.contacted:
                self.contacted.move_to_end(key)
            elif len(self.contacted) >= self.MAX_CONTACTED:
                self._forget(stamp)
            self.contacted[key] = stamp
        if dst.is_multicast or dst.is_unspecified or dst == ipaddress.ip_address("255.255.255.255"):
            return
        state = self.state(stamp, index)
        item = state["targets"].get(dst)
        if item is None:
            if not self.pipe.reserve(self):
                return
            item = state["targets"][dst] = {"total": 0, "syn": 0, "udp": 0, "icmp": 0, "sources": Counter()}
        item["total"] += 1
        if row.protocol == "TCP" and syn:
            kind = "syn"
        elif row.protocol in ("ICMP", "ICMPv6"):
            kind = "icmp"
        elif row.protocol == "UDP" and (dst, row.src) not in self.contacted:
            kind = "udp"
        else:
            return
        item[kind] += 1
        sources = item["sources"]
        if row.src in sources:
            sources[row.src] += 1
        elif not sources or (len(sources) < self.MAX_SOURCES and state["detail"] < MAX_DETAIL_ITEMS):
            sources[row.src] = 1
            state["detail"] += 1
        elif len(sources) < self.MIN_SOURCES:
            self.pipe.lose(self, "source_detail")      # the source count could wrongly stay below the threshold
        else:
            self.capped["sources"] += 1
        state["last"][dst] = index

    def close(self, state, start, end, quality, first_index):
        for dst, it in state["targets"].items():
            unsolicited = it["syn"] + it["udp"] + it["icmp"]
            if unsolicited < self.MIN_PACKETS:
                continue
            top_src, top = it["sources"].most_common(1)[0]
            top_share = top / unsolicited
            share = unsolicited / it["total"]
            conditions = [condition("visible_sources", ">=", self.MIN_SOURCES, len(it["sources"])),
                          condition("unsolicited_packets_per_window", ">=", self.MIN_PACKETS, unsolicited),
                          condition("top_source_share", "<=", self.MAX_TOP_SHARE, round(top_share, 4)),
                          condition("unsolicited_share", ">=", self.MIN_UNSOLICITED_SHARE, round(share, 4))]
            if not all(c["met"] for c in conditions):
                continue
            sources = len(it["sources"])
            q = quality
            if it["udp"] and start < self.forgotten.get(dst, -math.inf) + self.HISTORY_SECONDS:
                q = {**q, "status": "degraded", "flags": [*q["flags"], "conversation_memory_incomplete"]}
            self.pipe.emit(
                detector="distributed_flood", rule="many_source_unsolicited_rate", severity="high", confidence=0.5,
                start=start, end=end, window_seconds=self.seconds, src=top_src, dst=dst, port=None,
                metrics={"unsolicitedPackets": unsolicited, "packetsPerSecond": round(unsolicited / self.seconds, 1),
                         "visibleSources": sources, "topSourceShare": round(top_share, 4),
                         "synPackets": it["syn"], "udpPackets": it["udp"], "icmpPackets": it["icmp"],
                         "unsolicitedShare": round(share, 4), "spoofingOrNatUncertain": True},
                conditions=conditions,
                reason={
                    "en": (
                        f"{unsolicited} packets counted from {sources} visible sources to one "
                        f"target in {self.seconds} s. Distributed flood candidate."
                        + (" Missing UDP requests can make replies count." if it["udp"] else "")
                    ),
                    "tr": (
                        f"{self.seconds} sn içinde {sources} görünen kaynaktan bir hedefe "
                        f"{unsolicited} paket sayıldı. Dağıtık flood adayı."  # noqa: RUF001
                        + (
                            " UDP istekleri eksikse yanıtlar da sayılabilir."  # noqa: RUF001
                            if it["udp"]
                            else ""
                        )
                    ),
                },
                quality=q, first_index=first_index, last_index=state["last"].get(dst),
                sample_filter=(lambda r, d=dst: r[3] == d))
        self.pipe.release(self, len(state["targets"]))


def hmac_mask(key):
    """Stable masked labels: 'IPv4 · 1a2b3c4d'."""
    def mask(ip):
        ip = ipaddress.ip_address(ip)
        return f"IPv{ip.version} · {hmac.new(key, ip.packed, hashlib.sha256).hexdigest()[:8]}"
    return mask


def replay_records(stream, *, budget_packets=None, snaplen=SNAPLEN):
    """pcap records truncated to the live snaplen, so replay sees what live capture would see."""
    from capture import packet_records

    records = packet_records(stream, 262_144)
    next(records)
    for n, (stamp, wire, frame) in enumerate(records, 1):
        if budget_packets is not None and n > budget_packets:
            raise OverflowError("replay_packet_budget")
        yield stamp, wire, frame[:snaplen]


def run_replay(stream, *, mask, evidence, source="offline_replay", keep_raw=False, budget_packets=None,
               cancel=None, sink=None):
    pipe = LiveIdsPipeline(source=source, mask=mask, evidence=evidence, keep_raw=keep_raw, sink=sink)
    if cancel is not None:
        pipe.cancelled = cancel
    for record in replay_records(stream, budget_packets=budget_packets):
        pipe.observe(record)
    pipe.finish()
    return pipe


def matrix():
    """Public, JSON-safe acceptance matrix."""
    return [{"id": name, **deepcopy(spec)} for name, spec in DETECTORS.items()]


__all__ = ["DETECTORS", "GATES", "LiveIdsPipeline", "hmac_mask", "matrix", "run_replay"]
