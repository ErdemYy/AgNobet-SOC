"""Live alert engine: gate enforcement, deduplication, cooldown, rate limits and analyst lifecycle.

Only signals whose detector has `liveAlert: True` in the acceptance matrix can become alerts.
Shadow, research and laboratory observations are kept apart and never counted as alerts.
`offline_replay` alerts are stored with their source label and never counted as live detections.
`lab_live` alerts come from the isolated virtual lab capture (real packets on Npcap loopback, no physical
network); they are counted apart and never as `live` detections.
"""

from collections import deque
from datetime import UTC, datetime
import json
from pathlib import Path
import threading
import time
from uuid import uuid4

import lab_timing
from live_ids import detector_state
from soc_engine import _atomic_write_json

# lab_live: isolated virtual lab capture (real packets, no physical network). Counted apart from live.
ALERT_SOURCES = ("live", "lab_live", "offline_replay")
STATUSES = ("new", "acknowledged", "false_positive", "closed")
TRANSITIONS = {
    "new": ("acknowledged", "false_positive", "closed"),
    "acknowledged": ("false_positive", "closed"),
    "false_positive": (),
    "closed": (),
}
OPEN = ("new", "acknowledged")
SEVERITY_ORDER = ("info", "low", "medium", "high", "critical")
SNAPSHOT_FIELDS = ("severity", "confidence", "window", "metrics", "conditions", "reason", "dataQuality", "evidence")
COOLDOWN_SECONDS = 300.0       # observation time; merges repeated activity into one alert
RATE_WINDOW = 60.0             # wall-clock seconds
RATE_PER_DETECTOR = 10
RATE_GLOBAL = 30
MAX_ALERTS = 500
MAX_SHADOW = 200
MAX_FINGERPRINTS = 4096
MAX_EVIDENCE_REFS = 10
REASON_LIMIT = 500
DECISIONS = ("alerted", "merged", "duplicate_evidence", "shadow", "abstained", "rate_limited",
             "suppressed_false_positive", "suppressed_cooldown", "rejected_source")
# DETECT-03A: why signals were abstained (live_ids.ABSTENTION_SCOPES).
ABSTENTIONS = ("general_data_quality", "detector_capacity", "insufficient_evidence")


def now_iso():
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def parse_iso(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


class AlertEngine:
    def __init__(self, path: Path | None, *, on_alert=None, on_merge=None, clock=time.monotonic):
        self.path = path
        self.on_alert = on_alert
        self.on_merge = on_merge         # called with the merged alert so its incident follows the merge
        self.clock = clock
        self.lock = threading.RLock()
        self.alerts = []                 # newest first
        self.shadow = []                 # newest first, merged by dedupKey
        self.fingerprints = deque(maxlen=MAX_FINGERPRINTS)
        self.decisions = {source: dict.fromkeys(DECISIONS, 0) for source in (*ALERT_SOURCES, "other")}
        self.abstained = {source: dict.fromkeys(ABSTENTIONS, 0) for source in ALERT_SOURCES}
        self.rate = {}
        self.persist_errors = 0
        self._load()

    # ---------------------------------------------------------------- persistence
    def _load(self):
        if self.path is None or not self.path.is_file():
            return
        try:
            saved = json.loads(self.path.read_bytes())
            alerts = [a for a in saved.get("alerts", []) if a.get("source") in ALERT_SOURCES and a.get("status") in STATUSES]
            self.alerts = alerts[:MAX_ALERTS]
            self.shadow = list(saved.get("shadow", []))[:MAX_SHADOW]
            self.fingerprints.extend(saved.get("fingerprints", [])[-MAX_FINGERPRINTS:])
            for source, counts in (saved.get("decisions") or {}).items():
                if source in self.decisions:
                    for key in DECISIONS:
                        self.decisions[source][key] = int(counts.get(key, 0))
            for source, counts in (saved.get("abstentionReasons") or {}).items():   # absent before DETECT-03A
                if source in self.abstained:
                    for key in ABSTENTIONS:
                        self.abstained[source][key] = int(counts.get(key, 0))
        except (OSError, ValueError, TypeError, AttributeError):
            self.persist_errors += 1

    def _persist(self, strict=False):
        """Atomic write. Ingestion keeps running on a disk error (counted); analyst changes roll back."""
        if self.path is None:
            return False
        try:
            _atomic_write_json(self.path, {"alerts": self.alerts, "shadow": self.shadow,
                                           "fingerprints": list(self.fingerprints), "decisions": self.decisions,
                                           "abstentionReasons": self.abstained})
        except OSError:
            self.persist_errors += 1
            if strict:
                raise
            return False
        return True

    # ---------------------------------------------------------------- ingestion
    def _count(self, source, decision):
        self.decisions[source if source in ALERT_SOURCES else "other"][decision] += 1
        return {"decision": decision}

    def _rate_ok(self, detector):
        now = self.clock()
        for key, limit in ((detector, RATE_PER_DETECTOR), ("*", RATE_GLOBAL)):
            stamps = self.rate.setdefault(key, deque())
            while stamps and now - stamps[0] > RATE_WINDOW:
                stamps.popleft()
            if len(stamps) >= limit:
                return False
        for key in (detector, "*"):
            self.rate[key].append(now)
        return True

    def _remember_shadow(self, signal, decision):
        for row in self.shadow:
            if row["dedupKey"] == signal["dedupKey"] and row["source"] == signal["source"] and row["decision"] == decision:
                row["occurrences"] += 1
                row["lastSeen"] = max(row["lastSeen"], signal["lastSeen"])
                row["metrics"] = signal["metrics"]
                if "replyObservation" in signal:
                    row["replyObservation"] = signal["replyObservation"]
                return
        self.shadow.insert(0, {
            "id": str(uuid4()), "decision": decision, "source": signal["source"], "detector": signal["detector"],
            "detectorVersion": signal["detectorVersion"], "gate": signal["gate"], "rule": signal["rule"],
            "attackType": signal["attackType"], "severity": signal["severity"], "confidence": signal["confidence"],
            "firstSeen": signal["firstSeen"], "lastSeen": signal["lastSeen"],
            "sourceEndpoint": signal["sourceEndpoint"], "destinationEndpoint": signal["destinationEndpoint"],
            "destinationPort": signal["destinationPort"], "metrics": signal["metrics"], "reason": signal["reason"],
            "dataQuality": signal["dataQuality"], "dedupKey": signal["dedupKey"], "occurrences": 1,
            "liveAlert": False,
            **({"classification": signal["classification"]} if "classification" in signal else {}),
            **({"abstention": signal["abstention"]} if "abstention" in signal else {}),
            **{k: signal[k] for k in ("replyObservation",) if k in signal},
        })
        del self.shadow[MAX_SHADOW:]

    def ingest(self, signal):
        signal = {k: v for k, v in signal.items() if not k.startswith("_")}
        source = signal.get("source")
        with self.lock:
            if source not in ALERT_SOURCES:
                return self._count(source, "rejected_source")
            fingerprint = f"{source}:{signal['evidence']['windowSha256']}"
            if fingerprint in self.fingerprints:
                return self._count(source, "duplicate_evidence")
            self.fingerprints.append(fingerprint)
            if not isinstance(signal.get("dataQuality"), dict):
                signal["dataQuality"] = {"status": "unknown", "flags": ["quality_missing"]}
            quality = signal["dataQuality"].get("status")
            spec = detector_state(signal["detector"], quality)
            signal["gate"] = spec["gate"]
            if not spec["liveAlert"]:
                self._remember_shadow(signal, "shadow")
                self._persist()
                return self._count(source, "shadow")
            if spec["qualityAbstention"]:
                self._remember_shadow(signal, "abstained")
                scope = (signal.get("abstention") or {}).get("scope")
                if scope in ABSTENTIONS:
                    self.abstained[source][scope] += 1
                self._persist()
                return self._count(source, "abstained")
            seen = parse_iso(signal["lastSeen"])
            previous = next((a for a in self.alerts if a["dedupKey"] == signal["dedupKey"] and a["source"] == source), None)
            if previous is not None:
                gap = (parse_iso(signal["firstSeen"]) - parse_iso(previous["lastSeen"])).total_seconds()
                if gap <= COOLDOWN_SECONDS:
                    if previous["status"] in OPEN:
                        self._merge(previous, signal, seen)
                        if self.on_merge is not None:
                            try:
                                self.on_merge(previous)
                            except (OSError, ValueError) as exc:
                                previous["incidentError"] = type(exc).__name__
                        self._persist()
                        return self._count(source, "merged") | {"alertId": previous["id"]}
                    decision = "suppressed_false_positive" if previous["status"] == "false_positive" else "suppressed_cooldown"
                    return self._count(source, decision) | {"alertId": previous["id"]}
            if not self._rate_ok(signal["detector"]):
                return self._count(source, "rate_limited")
            alert = self._create(signal)
            self.alerts.insert(0, alert)
            self._trim()
            if self.on_alert is not None:
                try:
                    alert["incidentId"] = self.on_alert(alert)
                except (OSError, ValueError) as exc:
                    alert["incidentError"] = type(exc).__name__
            if self._persist() and "latency" in alert:
                # After the file was replaced; reaches the file itself with the next write. Absent = not written.
                alert["latency"] = alert["latency"] | {"stored": lab_timing.stamp("alert_stored")}
            return self._count(source, "alerted") | {"alertId": alert["id"], "incidentId": alert.get("incidentId")}

    def _create(self, signal):
        created = now_iso()
        return {
            "id": str(uuid4()), "source": signal["source"],
            "detector": signal["detector"], "detectorVersion": signal["detectorVersion"], "gate": signal["gate"],
            "liveVerified": detector_state(signal["detector"])["liveVerified"],
            "category": signal["category"], "attackType": signal["attackType"], "rule": signal["rule"],
            "severity": signal["severity"], "confidence": signal["confidence"], "mitre": signal["mitre"],
            "firstSeen": signal["firstSeen"], "lastSeen": signal["lastSeen"], "window": signal["window"],
            "sourceEndpoint": signal["sourceEndpoint"], "destinationEndpoint": signal["destinationEndpoint"],
            "destinationPort": signal["destinationPort"], "metrics": signal["metrics"],
            "conditions": signal["conditions"], "reason": signal["reason"], "dataQuality": signal["dataQuality"],
            "evidence": signal["evidence"], "evidenceRefs": [signal["evidence"]["windowSha256"]],
            "dedupKey": signal["dedupKey"], "occurrences": 1, "status": "new", "version": 1,
            "createdAt": created, "updatedAt": created, "isSynthetic": False, "shadowMode": False,
            "incidentId": None,
            "history": [{"status": "new", "at": created, "actor": None, "actorType": "alert_engine", "reason": None}],
            # Optional and additive (DETECT-02A): alerts stored before it simply have no such key.
            **({"classification": signal["classification"]} if "classification" in signal else {}),
            # Optional and additive (DETECT-03B): the replies seen in this alert's window.
            **{k: signal[k] for k in ("replyObservation",) if k in signal},
            # Optional and additive (DETECT-02A.2): first decision and the moment this record was created in the
            # store. Monotonic readings compare only within their clockDomain.
            **({"latency": {**signal["timing"], "persisted": lab_timing.stamp("alert_persisted")}}
               if "timing" in signal else {}),
        }

    def _merge(self, alert, signal, seen):
        alert["occurrences"] += 1
        if seen > parse_iso(alert["lastSeen"]):
            alert["lastSeen"] = signal["lastSeen"]
        # An alert shows one coherent window: the latest one at the alert's (highest) severity. Severity,
        # window, metrics, conditions, reason, quality and samples always describe the same window; a weaker
        # later window only adds an occurrence and an evidence reference.
        if SEVERITY_ORDER.index(signal["severity"]) >= SEVERITY_ORDER.index(alert["severity"]):
            for field in SNAPSHOT_FIELDS:
                alert[field] = signal[field]
            if "classification" in signal:
                alert["classification"] = signal["classification"]
            # Same window as the metrics above; an older record gets the field from a newer
            # window only.
            if "replyObservation" in signal:
                alert["replyObservation"] = signal["replyObservation"]
            else:
                alert.pop("replyObservation", None)
        alert["evidenceRefs"] = (alert["evidenceRefs"] + [signal["evidence"]["windowSha256"]])[-MAX_EVIDENCE_REFS:]
        alert["updatedAt"] = now_iso()

    def _trim(self):
        while len(self.alerts) > MAX_ALERTS:
            closed = next((i for i in range(len(self.alerts) - 1, -1, -1) if self.alerts[i]["status"] not in OPEN), None)
            self.alerts.pop(len(self.alerts) - 1 if closed is None else closed)

    # ---------------------------------------------------------------- analyst workflow
    def transition(self, alert_id, body, user):
        if not isinstance(body, dict) or not set(body) <= {"status", "expected_version", "reason"}:
            return 422, {"error": "invalid_input"}
        status, version, reason = body.get("status"), body.get("expected_version"), body.get("reason")
        if status not in STATUSES or isinstance(version, bool) or not isinstance(version, int):
            return 422, {"error": "invalid_input"}
        if reason is not None and (not isinstance(reason, str) or len(reason) > REASON_LIMIT):
            return 422, {"error": "invalid_input"}
        with self.lock:
            alert = next((a for a in self.alerts if a["id"] == alert_id), None)
            if alert is None:
                return 404, {"error": "not_found"}
            if alert["version"] != version:
                return 409, {"error": "alert_changed"}
            if status not in TRANSITIONS[alert["status"]]:
                return 409, {"error": "invalid_transition"}
            before = dict(alert)
            at = now_iso()
            alert.update(status=status, version=alert["version"] + 1, updatedAt=at)
            alert["history"] = alert["history"] + [{
                "status": status, "at": at, "actor": {"id": user["id"], "display_name": user["display_name"]},
                "actorType": user["role"], "reason": reason.strip() if isinstance(reason, str) and reason.strip() else None,
            }]
            try:
                self._persist(strict=True)
            except OSError:
                alert.clear()
                alert.update(before)
                return 503, {"error": "local_evidence_unavailable"}
            return 200, alert

    # ---------------------------------------------------------------- read
    def list(self, *, source=None, status=None, limit=100):
        with self.lock:
            rows = [a for a in self.alerts if (not source or a["source"] == source) and (not status or a["status"] == status)]
            return {"items": rows[:max(1, min(limit, 200))], "total": len(rows)}

    def get(self, alert_id):
        with self.lock:
            return next((a for a in self.alerts if a["id"] == alert_id), None)

    def summary(self):
        with self.lock:
            counts = {}
            for source in ALERT_SOURCES:
                rows = [a for a in self.alerts if a["source"] == source]
                counts[source] = {
                    "total": len(rows), "open": sum(1 for a in rows if a["status"] in OPEN),
                    "byStatus": {s: sum(1 for a in rows if a["status"] == s) for s in STATUSES},
                    "bySeverity": {s: sum(1 for a in rows if a["severity"] == s) for s in SEVERITY_ORDER},
                    "decisions": dict(self.decisions[source]),
                    # Abstentions counted before DETECT-03A have no recorded reason; they are not zero.
                    "abstentionReasons": {**self.abstained[source], "unattributed": max(
                        0, self.decisions[source]["abstained"] - sum(self.abstained[source].values()))},
                    "lastAlertAt": max((a["createdAt"] for a in rows), default=None),
                }
            return {"alerts": counts, "shadowObservations": list(self.shadow[:50]),
                    "policy": {"cooldownSeconds": COOLDOWN_SECONDS, "rateWindowSeconds": RATE_WINDOW,
                               "ratePerDetector": RATE_PER_DETECTOR, "rateGlobal": RATE_GLOBAL,
                               "maxAlerts": MAX_ALERTS, "alertSources": list(ALERT_SOURCES)},
                    "persistErrors": self.persist_errors}
