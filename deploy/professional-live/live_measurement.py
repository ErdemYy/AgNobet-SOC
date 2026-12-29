"""Scoped capture consent, bounded benign measurement sessions and an address-free benign ledger.

- ConsentStore: an administrator records an explicit, scoped, time-limited consent (adapter GUID,
  purpose, duration, condition, free-text scope). The returned token is shown once; only its SHA-256
  is stored. A consent is bound to one adapter, expires, and is limited in how many capture sessions
  it may start. It never starts a capture by itself.
- BenignLedger: during a benign measurement session, keeps one row per observation window and
  detector: whether it was evaluated, whether the detector emitted a candidate on assumed benign
  traffic (legacy falseAlarm field), and packet count. DDoS rows include score, baseline and
  traffic shape as counts and protocol shares. No address, port, payload, masked endpoint or adapter
  identifier is kept.
- ValidationStore: persists finished ledgers under the profile and aggregates them with
  live_validation.benign_summary / decide_gate. Gates are never changed here.
"""

from collections import OrderedDict
from collections.abc import Iterable
import contextlib
from datetime import UTC, datetime
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import threading
import time
from typing import Any
from uuid import uuid4

from live_validation import benign_summary, candidate_metrics, decide_gate

PURPOSES = {
    # Short 60 s sessions inside a supervised lab window (planned PortScan test).
    "portscan_lab": {"maxMinutes": 90, "maxSessions": 20, "sessionSeconds": 60, "maxPackets": 100_000},
    # One continuous session: long enough for DDoS baselines to warm up and be evaluated.
    "benign_measurement": {"maxMinutes": 60, "maxSessions": 1, "sessionSeconds": None, "maxPackets": 5_000_000},
    # Isolated virtual lab only (Npcap loopback, 127.77.0.0/24). Never valid for a physical adapter.
    "virtual_lab_portscan": {"maxMinutes": 30, "maxSessions": 6, "sessionSeconds": 90, "maxPackets": 20_000},
    # Attack Test Lab (2026-12-14): one scenario per session on the same isolated loopback lab. Long enough for the
    # 8 x 10 s beacon and the 30 s UDP-flood warm-up; enough packets for a 10 s window at 6,000 UDP packets/s.
    "virtual_lab_attack": {"maxMinutes": 10, "maxSessions": 1, "sessionSeconds": 150, "maxPackets": 400_000},
    # Phase 4K: passive real-time monitoring of an authorized physical network (one session, at most 30 minutes).
    # Starting it also needs a network authorization, Npcap PASS and the physical acceptance (live_network).
    "physical_live_monitoring": {"maxMinutes": 30, "maxSessions": 1, "sessionSeconds": None, "maxPackets": 2_000_000},
}
LAB_PURPOSES = ("virtual_lab_portscan", "virtual_lab_attack")
CONDITIONS = ("web", "file_transfer", "media", "idle", "mixed")
START_DEADLINE_SECONDS = 15 * 60
MAX_CONSENTS = 200
MAX_SCOPE = 200
MAX_LEDGER_ROWS = 50_000
MAX_REPORTS = 500

# Window length of each live IDS detector (seconds). Kept in step with live_ids by a test.
IDS_WINDOWS = {"portscan_behavior": 10, "auth_abuse_rate": 60, "beacon_periodicity": 60, "dns_anomaly": 60,
               "outbound_volume": 60, "single_source_flood": 10, "udp_icmp_flood": 10,
               "distributed_flood": 10}
DDOS = "ddos_relative_window"
DDOS_WINDOW = 5


PORT_TEXT = re.compile(r"(TCP|UDP)/\d+")


def redact_ports(signal):
    """Copy of a live IDS signal without transport port numbers, for benign measurement sessions.

    Removes the destination port, the ports of evidence samples, metric keys naming a port, and
    "TCP/<n>"-style mentions in reason texts. Coarse service labels (e.g. "ssh") are kept. The
    window fingerprint and dedup key are hashes and stay as computed.
    """
    out = dict(signal)
    out["destinationPort"] = None
    out["metrics"] = {k: v for k, v in (signal.get("metrics") or {}).items() if "port" not in k.lower()}
    if isinstance(signal.get("reason"), dict):
        out["reason"] = {k: PORT_TEXT.sub(lambda m: m.group(1) + "/<port>", v) if isinstance(v, str) else v for k, v in signal["reason"].items()}
    evidence = dict(signal.get("evidence") or {})
    evidence["samples"] = [dict(row, sourcePort=None, destinationPort=None) for row in evidence.get("samples") or []]
    evidence["portsRedacted"] = True
    out["evidence"] = evidence
    out.pop("port", None)
    return out


MASK_TAG = re.compile(r"\s*·\s*[0-9a-f]{4,}$")
LEDGER_SCHEMA = "agnobet-benign-ledger-v3"
LEDGER_SCHEMAS = ("agnobet-benign-ledger-v1", "agnobet-benign-ledger-v2", LEDGER_SCHEMA)


def _role_only(label):
    """'IPv4 local · 1a2b3c4d' -> 'IPv4 local'. The keyed tag is a stable pseudonym, so it is dropped."""
    return MASK_TAG.sub("", label) if isinstance(label, str) else label


def _rekey(salt, value):
    return hmac.new(salt, str(value).encode(), hashlib.sha256).hexdigest()[:len(str(value))] if value else value


def redact_for_measurement(signal, salt):
    """Copy of a live IDS signal for a benign measurement session: no ports, no masked endpoints.

    On top of redact_ports, keyed endpoint tags are reduced to their role ("IPv4 local"/"IPv4 peer"),
    evidence samples lose their endpoints, and the dedup key and window fingerprint are re-keyed with a
    per-session secret. Deduplication inside the session still works; the values no longer link
    records across sessions or to normal SOC records.
    """
    out = redact_ports(signal)
    out["sourceEndpoint"] = _role_only(signal.get("sourceEndpoint")) or "endpoint"
    out["destinationEndpoint"] = _role_only(signal.get("destinationEndpoint"))
    out["dedupKey"] = _rekey(salt, signal.get("dedupKey"))
    evidence = out["evidence"]
    evidence["windowSha256"] = _rekey(salt, evidence.get("windowSha256"))
    evidence["samples"] = [dict(row, source=_role_only(row.get("source")), destination=_role_only(row.get("destination")))
                           for row in evidence["samples"]]
    evidence["endpointsRedacted"] = True
    return out


def ddos_episodes(rows):
    """Runs of consecutive DDoS candidate windows. Research summary only; it never raises anything.

    Windows are emitted only when the host received packets, so adjacent rows may be minutes apart.
    When rows carry offsetSeconds, a run also ends at any gap longer than one window.
    """
    runs, current, previous = [], None, None
    for row in rows:
        offset = row.get("offsetSeconds")
        if current is not None and offset is not None and previous is not None and offset - previous > DDOS_WINDOW:
            current = None
        previous = offset if offset is not None else previous
        if row.get("falseAlarm"):
            if current is None:
                current = {"windows": 0, "maxScore": None}
                runs.append(current)
            current["windows"] += 1
            score = row.get("score")
            if score is not None:
                current["maxScore"] = score if current["maxScore"] is None else max(current["maxScore"], score)
        else:
            current = None
    return {"episodes": len(runs), "windowsPerEpisode": [r["windows"] for r in runs],
            "maxScorePerEpisode": [r["maxScore"] for r in runs], "appliesAutomatically": False}


def utc(stamp):
    return datetime.fromtimestamp(stamp, UTC).isoformat().replace("+00:00", "Z")


def parse_utc(value: str) -> float:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def _atomic_write(path: Path, payload: dict[str, Any] | list[Any]) -> None:
    from soc_engine import _atomic_write_json

    _atomic_write_json(path, payload)


class ConsentError(ValueError):
    pass


def adapter_tag(key, interface) -> str:
    """Profile-keyed tag of an adapter id. Stores and the audit log keep this tag, never the adapter GUID itself."""
    if not key:
        return str(interface)
    return "adapter-" + hmac.new(key, b"adapter|" + str(interface).encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def _tagged(item, key):
    """A stored record with its adapter id replaced by the tag (older files kept the raw id)."""
    out = dict(item)
    if "interface" in out:
        out.setdefault("interfaceTag", adapter_tag(key, out["interface"]))
        if key:
            del out["interface"]
    return out


class ConsentStore:
    def __init__(self, path, clock=time.time, key=None):
        self.path = Path(path)
        self.clock = clock
        self.key = key
        self.lock = threading.Lock()
        self.items = []
        if self.path.is_file():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    loaded = [c for c in data if isinstance(c, dict) and "tokenSha256" in c][:MAX_CONSENTS]
                    self.items = [_tagged(c, key) for c in loaded]
                    if key and any("interface" in c for c in loaded):
                        with contextlib.suppress(OSError):
                            self._save()      # rewrite an older file without the raw adapter ids
            except (OSError, ValueError):
                self.items = []

    @staticmethod
    def _digest(token):
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def _save(self):
        _atomic_write(self.path, [_tagged(c, self.key) for c in self.items[:MAX_CONSENTS]])

    def _bound(self, consent, interface):
        return hmac.compare_digest(consent["interfaceTag"], adapter_tag(self.key, interface))

    @staticmethod
    def public(consent, now):
        state = "revoked" if consent["revoked"] else "exhausted" if consent["sessionsUsed"] >= consent["maxSessions"] \
            else "expired" if now >= consent["expiresAtEpoch"] else "active"
        return {k: v for k, v in consent.items() if k not in ("tokenSha256", "expiresAtEpoch", "startDeadlineEpoch")} | {"state": state}

    def create(self, body, user, adapters):
        """Validate and store a consent. Returns (status, payload). The token appears only in this reply."""
        keys = {"interface", "purpose", "durationMinutes", "condition", "scope", "noRawPcap"}
        if not isinstance(body, dict) or set(body) != keys:
            return 422, {"error": "invalid_input"}
        purpose, minutes, condition, scope = body["purpose"], body["durationMinutes"], body["condition"], body["scope"]
        if purpose not in PURPOSES or body["noRawPcap"] is not True:
            return 422, {"error": "invalid_input"}
        rules = PURPOSES[purpose]
        if not isinstance(minutes, int) or isinstance(minutes, bool) or not 1 <= minutes <= rules["maxMinutes"]:
            return 422, {"error": "invalid_duration"}
        if purpose == "benign_measurement" and condition not in CONDITIONS:
            return 422, {"error": "invalid_condition"}
        if purpose in ("portscan_lab", "physical_live_monitoring", *LAB_PURPOSES) and condition is not None:
            return 422, {"error": "invalid_condition"}
        if not isinstance(scope, str) or not 1 <= len(scope.strip()) <= MAX_SCOPE:
            return 422, {"error": "invalid_scope"}
        adapter = next((a for a in adapters if a["id"] == body["interface"] and a["ready"]), None)
        # A lab consent binds only the isolated lab adapter; physical purposes never bind it.
        if adapter is None or bool(adapter.get("lab")) != (purpose in LAB_PURPOSES):
            return 409, {"error": "interface_not_allowed"}
        now = self.clock()
        token = secrets.token_urlsafe(32)
        consent = {
            "id": str(uuid4()), "tokenSha256": self._digest(token), "purpose": purpose, "interface": body["interface"],
            "interfaceTag": adapter_tag(self.key, body["interface"]),
            "durationMinutes": minutes, "condition": condition, "scope": scope.strip(), "noRawPcap": True,
            "sessionSeconds": rules["sessionSeconds"] or minutes * 60, "maxPackets": rules["maxPackets"],
            "maxSessions": rules["maxSessions"], "sessionsUsed": 0, "revoked": False,
            "createdAt": utc(now), "createdBy": user["id"],
            # benign_measurement must start soon; portscan_lab sessions may start until the lab window ends.
            "startDeadline": utc(now + (START_DEADLINE_SECONDS if purpose == "benign_measurement" else minutes * 60)),
            "expiresAt": utc(now + minutes * 60 + (START_DEADLINE_SECONDS if purpose == "benign_measurement" else 0)),
            "startDeadlineEpoch": now + (START_DEADLINE_SECONDS if purpose == "benign_measurement" else minutes * 60),
            "expiresAtEpoch": now + minutes * 60 + (START_DEADLINE_SECONDS if purpose == "benign_measurement" else 0),
            "sessions": [],
        }
        with self.lock:
            self.items.insert(0, consent)
            del self.items[MAX_CONSENTS:]
            try:
                self._save()
            except OSError:
                self.items.remove(consent)
                return 503, {"error": "resource_pressure"}
        return 201, self.public(consent, now) | {"token": token}

    def redeem(self, token, interface):
        """Reserve one session for a valid token bound to this adapter. Returns the consent (copy)."""
        if not isinstance(token, str) or not 20 <= len(token) <= 200:
            raise ConsentError("capture_consent_required")
        digest = self._digest(token)
        now = self.clock()
        with self.lock:
            consent = next((c for c in self.items if hmac.compare_digest(c["tokenSha256"], digest)), None)
            if consent is None:
                raise ConsentError("capture_consent_required")
            if consent["revoked"]:
                raise ConsentError("consent_revoked")
            if not isinstance(interface, str) or not self._bound(consent, interface):
                raise ConsentError("consent_interface_mismatch")
            if now >= consent["startDeadlineEpoch"] or now >= consent["expiresAtEpoch"]:
                raise ConsentError("consent_expired")
            if consent["sessionsUsed"] >= consent["maxSessions"]:
                raise ConsentError("consent_exhausted")
            consent["sessionsUsed"] += 1
            session_id = str(uuid4())
            consent["sessions"].append({"id": session_id, "startedAt": utc(now)})
            seconds = consent["sessionSeconds"]
            # A session never outlives the consent window.
            seconds = max(1, min(seconds, int(consent["expiresAtEpoch"] - now)))
            try:
                self._save()
            except OSError as exc:
                consent["sessionsUsed"] -= 1
                consent["sessions"].pop()
                raise ConsentError("resource_pressure") from exc
            return dict(consent) | {"interface": interface, "sessionId": session_id, "grantedSeconds": seconds}

    def release(self, consent_id, session_id):
        """Return an unused session slot when the capture could not start."""
        with self.lock:
            consent = next((c for c in self.items if c["id"] == consent_id), None)
            if consent is None:
                return
            before = len(consent["sessions"])
            consent["sessions"] = [s for s in consent["sessions"] if s["id"] != session_id]
            if len(consent["sessions"]) < before:
                consent["sessionsUsed"] -= 1
                try:
                    self._save()
                except OSError:
                    pass

    def finish(self, consent_id, session_id, reason, packets):
        with self.lock:
            consent = next((c for c in self.items if c["id"] == consent_id), None)
            if consent is None:
                return
            for s in consent["sessions"]:
                if s["id"] == session_id:
                    s.update(endedAt=utc(self.clock()), stopReason=reason, packets=packets)
            try:
                self._save()
            except OSError:
                pass

    def revoke(self, consent_id):
        with self.lock:
            consent = next((c for c in self.items if c["id"] == consent_id), None)
            if consent is None:
                return 404, {"error": "not_found"}
            consent["revoked"] = True
            try:
                self._save()
            except OSError:
                consent["revoked"] = False
                return 503, {"error": "resource_pressure"}
            return 200, self.public(consent, self.clock())

    def list(self):
        now = self.clock()
        with self.lock:
            return [self.public(c, now) for c in self.items]


BASELINE_FIELDS = ("count", "frozen", "ppsMedian", "ppsP90", "tuplesMedian", "tuplesP90", "tcpMean", "udpMean", "icmpMean")


def ddos_window_features(event, origin=None):
    """Address-free per-window DDoS context: score, baseline state and traffic shape as counts/shares.

    offsetSeconds is the window start relative to the session's first DDoS window (no clock time).
    The baseline block holds only the detector's aggregate benign statistics (counts, medians, shares).
    """
    traffic = event.get("trafficSummary") or {}
    quality = event.get("dataQuality") or {}
    packets = traffic.get("packets") or 0
    shares = {proto.lower(): round(count / packets, 4) for proto, count in (traffic.get("protocolPackets") or {}).items()
              if packets and proto in ("TCP", "UDP", "ICMP", "ICMPv6", "other")}
    start = traffic.get("startUtc")
    readiness = event.get("baselineReadiness") or {}
    return {"score": event.get("score"), "baselineReliability": quality.get("baselineReliability"),
            "packetsPerSecond": traffic.get("packetsPerSecond"), "distinctInboundTuples": traffic.get("distinctInboundTuples"),
            "visiblyDistinctSources": traffic.get("visiblyDistinctSources"), "protocolShares": shares,
            "incompleteObservation": bool(quality.get("incompleteObservation")),
            "sourceCountUncertain": bool(quality.get("natSourceCountUncertain")),
            "offsetSeconds": start - origin if isinstance(start, (int, float)) and isinstance(origin, (int, float)) else None,
            "baseline": {k: readiness[k] for k in BASELINE_FIELDS if k in readiness}}


class BenignLedger:
    """Address-free per-window record of what each detector did on declared-benign traffic."""

    def __init__(self, condition: str, max_rows: int = MAX_LEDGER_ROWS, *,
                 ids_enabled: bool = True, require_closed: bool = False) -> None:
        self.condition = condition
        self.max_rows = max_rows
        self.lock = threading.Lock()
        self.ids: dict[str, OrderedDict[int, dict[str, Any]]] = (
            {name: OrderedDict() for name in IDS_WINDOWS} if ids_enabled else {}
        )
        self.missing: set[str] = set()
        self.interrupted = False
        self.require_closed = require_closed
        self.ddos: list[list[Any]] = []  # evaluated, candidate, packets, window features
        self.ddos_warmup = 0
        self.ddos_origin: float | None = None  # Only relative offsets are persisted.
        self.rows = 0
        self.truncated = False
        self.first: float | None = None
        self.last: float | None = None

    def _room(self):
        if self.rows >= self.max_rows:
            self.truncated = True
            return False
        return True

    def packet(self, stamp):
        with self.lock:
            self.first = stamp if self.first is None else min(self.first, stamp)
            self.last = stamp if self.last is None else max(self.last, stamp)
            for name in self.ids:
                seconds = IDS_WINDOWS[name]
                start = int(stamp // seconds) * seconds
                windows = self.ids[name]
                if start not in windows:
                    if not self._room():
                        continue
                    windows[start] = {"closed": not self.require_closed, "activity": 0,
                                      "rawCandidates": 0, "decisions": 0,
                                      "alerts": 0, "merges": 0, "incompleteObservation": False}
                    self.rows += 1
                windows[start]["activity"] += 1

    def window_closed(self, name: str, start: int, quality_ok: bool) -> None:
        """Window quality callback, including abstentions with no emitted signal."""
        with self.lock:
            windows = self.ids.get(name)
            row = windows.get(start) if windows is not None else None
            if row is not None:
                row["closed"] = True
                if not quality_ok:
                    row["incompleteObservation"] = True

    def interrupt(self) -> None:
        """Unknown downtime invalidates exposure, not the counts already observed."""
        with self.lock:
            self.interrupted = True

    def unavailable(self, names: Iterable[str]) -> None:
        with self.lock:
            self.missing.update(names)

    def signal(self, signal: dict[str, Any], outcome: dict[str, Any] | None = None) -> None:
        name = signal.get("detector")
        if name not in self.ids:
            return
        try:
            # A periodic run spans several minutes. Attribute it to the final connection.
            key = "end" if name == "beacon_periodicity" else "start"
            start = int(parse_utc(signal["window"][key]) // IDS_WINDOWS[name]) * IDS_WINDOWS[name]
        except (KeyError, TypeError, ValueError):
            self.unavailable([name])
            return
        with self.lock:
            row = self.ids[name].get(start)
            if row is None:
                self.missing.add(name)
                return
            row["rawCandidates"] += 1
            decision = outcome.get("decision") if isinstance(outcome, dict) else None
            if decision in ("alerted", "merged", "abstained", "shadow", "rate_limited",
                            "duplicate_evidence",
                            "suppressed_cooldown", "suppressed_false_positive", "rejected_source"):
                row["decisions"] += 1
                row["alerts"] += decision == "alerted"
                row["merges"] += decision == "merged"
            if decision == "abstained" or (signal.get("dataQuality") or {}).get("status") != "ok":
                row["incompleteObservation"] = True

    def ddos_event(self, event):
        if not isinstance(event, dict):
            self.unavailable([DDOS])
            return
        with self.lock:
            if event.get("abstentionReason") == "INSUFFICIENT_BASELINE":
                self.ddos_warmup += 1
                return
            if not self._room():
                return
            score, threshold = event.get("score"), event.get("threshold")
            if score is None or threshold is None:
                self.missing.add(DDOS)
                return
            traffic = event.get("trafficSummary") or {}
            packets = traffic.get("packets", 0)
            if self.ddos_origin is None and isinstance(traffic.get("startUtc"), (int, float)):
                self.ddos_origin = traffic["startUtc"]
            self.ddos.append([True, score is not None and threshold is not None and score >= threshold, packets,
                              ddos_window_features(event, self.ddos_origin)])
            self.rows += 1

    def detectors(self):
        """Return address-free windows and disposable accounting fields for a finished session."""
        with self.lock:
            out = {}
            for name, windows in self.ids.items():
                origin = min(windows, default=0)
                out[name] = [
                    {**row, "evaluated": row["closed"] and not row["incompleteObservation"],
                     "offsetSeconds": start - origin,
                     "falseAlarm": row["rawCandidates"] > 0 and not row["incompleteObservation"]}
                    for start, row in sorted(windows.items())
                ]
            out[DDOS] = [{"evaluated": e, "falseAlarm": fa, "activity": p, **extra,
                          "rawCandidates": int(fa), "decisions": 0, "alerts": 0, "merges": 0}
                         for e, fa, p, extra in self.ddos]
            return out

    def report(self, consent, *, stop_reason, packets):
        per = self.detectors()
        duration = 0.0
        if self.last is not None and self.first is not None:
            duration = round(max(0.0, self.last - self.first), 3)
        summaries, measurements = {}, {}
        for name, rows in per.items():
            seconds = DDOS_WINDOW if name == DDOS else IDS_WINDOWS[name]
            metrics = candidate_metrics(
                rows, seconds, None if self.interrupted else duration, shadow=name == DDOS,
                truncated=self.truncated or name in self.missing,
            )
            metrics["coverageInterrupted"] = self.interrupted
            if self.interrupted:
                metrics["candidateEpisodes"] = None
            measurements[name] = metrics
            # Preserve the existing address-free row shape. V3 keeps the new measures separately.
            for row in rows:
                for key in ("rawCandidates", "decisions", "alerts", "merges"):
                    del row[key]
                if name != DDOS:
                    del row["offsetSeconds"], row["incompleteObservation"], row["closed"]
            session = {"condition": self.condition, "windows": rows,
                       "observedSeconds": metrics["observedSeconds"]}
            summaries[name] = benign_summary([session], window_seconds=seconds) | {"windowSeconds": seconds}
        return {
            # The adapter GUID stays in the consent record only; the measurement carries no device identifier.
            "schema": LEDGER_SCHEMA, "id": consent["sessionId"], "consentId": consent["id"],
            "condition": self.condition, "adapterBoundByConsent": True, "startedAt": consent["sessions"][-1]["startedAt"],
            "endedAt": utc(time.time()), "observedSeconds": round(duration, 3), "packets": packets,
            "stopReason": stop_reason, "ddosWarmupWindows": self.ddos_warmup, "truncated": self.truncated,
            "rawPcapStored": False, "containsAddresses": False, "containsPorts": False, "containsEndpointTags": False,
            "ddosEpisodes": ddos_episodes(per[DDOS]),
            "detectors": {name: {"windowSeconds": summaries[name]["windowSeconds"], "rows": rows}
                          for name, rows in per.items()},
            "summary": summaries, "measurement": measurements,
        }


class ValidationStore:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.lock = threading.Lock()

    def save(self, report):
        if report.get("containsAddresses") is not False:
            raise ValueError("ledger_contains_addresses")
        with self.lock:
            existing = sorted(self.directory.glob("benign-*.json")) if self.directory.is_dir() else []
            if len(existing) >= MAX_REPORTS:
                raise OSError("validation_store_full")
            path = self.directory / f"benign-{report['id']}.json"
            if path.exists():
                raise FileExistsError("ledger_already_exists")
            _atomic_write(path, report)

    def reports(self):
        if not self.directory.is_dir():
            return []
        out = []
        for path in sorted(self.directory.glob("benign-*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(data, dict) and data.get("schema") in LEDGER_SCHEMAS:
                out.append(data)
        return out

    def get(self, report_id: str) -> dict[str, Any] | None:
        return next((r for r in self.reports() if r["id"] == report_id), None)

    def public_report(self, report_id: str) -> dict[str, Any] | None:
        """Keep the existing Windows detail route on its V2 projection until negotiation."""
        report = self.get(report_id)
        if report and report["schema"] == LEDGER_SCHEMA:
            public = {k: v for k, v in report.items() if k != "measurement"}
            return public | {"schema": LEDGER_SCHEMAS[1]}
        return report

    def aggregate(self):
        reports = self.reports()
        detectors = sorted({name for r in reports for name in r["detectors"]} | set(IDS_WINDOWS) | {DDOS})
        out = {}
        for name in detectors:
            sessions = []
            for report in reports:
                block = report["detectors"].get(name)
                if not block or not block.get("rows"):
                    continue
                duration = report.get("observedSeconds")
                if report["schema"] == LEDGER_SCHEMA:
                    duration = report.get("measurement", {}).get(name, {}).get("observedSeconds")
                if report.get("truncated"):
                    duration = None
                sessions.append({"condition": report["condition"], "windows": block["rows"],
                                 "observedSeconds": duration})
            seconds = DDOS_WINDOW if name == DDOS else IDS_WINDOWS.get(name, 60)
            summary = benign_summary(sessions, window_seconds=seconds)
            gate = decide_gate(name, {"benign": summary | {"label": "assumed_benign"}})
            out[name] = {"benign": summary, "gateDecision": gate}
        return {"sessions": len(reports), "ddosWarmupWindows": sum(r.get("ddosWarmupWindows", 0) for r in reports),
                "detectors": out,
                "note": "Assumed benign only. falseAlarms counts flagged windows. "
                        "Independent labels and approval required."}

    def listing(self):
        return [{k: r[k] for k in ("id", "consentId", "condition", "startedAt", "endedAt", "observedSeconds", "packets",
                                    "stopReason", "ddosWarmupWindows", "truncated")} for r in self.reports()]
