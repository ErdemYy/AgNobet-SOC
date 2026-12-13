"""Phase 4K Live Network Studio: passive, consented, real-time network monitoring (contract ``agnobet.live.v1``).

What this module adds on top of the existing single capture (``capture.Capture``), its consents
(``live_measurement.ConsentStore``), the Npcap preflight and the live IDS pipeline:

* **Three data modes that never mix.** ``real_live`` (an authorized physical adapter, source ``live``),
  ``isolated_lab`` (the Npcap loopback lab, source ``lab_live``) and ``recorded_demo`` (earlier recorded engine
  analyses, served by Demo Studio and never by this module). ``idle`` means nothing is being observed.
* **Physical adapter gates, all fail-closed and all evaluated before any consent token is spent:** an explicitly
  selected, ready physical adapter from the latest explicit refresh; a network that Windows reports as *Private*
  with a readable identity (a domain / campus network or an unknown network is refused); a written, expiring
  network authorization bound to that adapter *and* that network identity (another network, e.g. a school or
  campus Wi-Fi, no longer matches); Npcap preflight PASS (AdminOnly); a separate single-use capture consent; and
  the product switch ``PHYSICAL_LIVE_ACCEPTED``. The switch is False until the separate, user-approved physical
  acceptance run: until then every physical start is refused with ``physical_live_not_accepted``.
* **Privacy by default.** Endpoints are HMAC tags per capture (no address leaves the server), 128-byte header
  snaplen, no payload kept, no capture file (raw PCAP stays the separate lab-only spool consent). Device and
  connection detail is role-based: an analyst sees aggregates and roles (local / peer), an administrator sees the
  per-device tags and address classes.
* **Bounded.** Series, device and timeline tables are fixed-size; the stream endpoint has connection, lifetime and
  rate limits; nothing here starts a process.

The network identity (Windows network name, default-gateway MAC and prefixes) is reduced to a keyed fingerprint at
discovery; neither the name nor the MAC is stored or returned.
"""

from __future__ import annotations

from collections import deque
from datetime import UTC, datetime
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import secrets
import subprocess
import threading
import time
from uuid import uuid4

CONTRACT = "agnobet.live.v1"
SCHEMA_VERSION = 1
# Product switch. Flipped only by a reviewed code change after the separate physical acceptance (Phase 4K report §7).
PHYSICAL_LIVE_ACCEPTED = False
PHYSICAL_PURPOSE = "physical_live_monitoring"
MODES = ("real_live", "isolated_lab", "recorded_demo")
SCOPE_KINDS = ("own_home_network", "own_lab_network", "written_permission")
SUPPORTED_CATEGORIES = ("Private",)
AUTH_MAX_MINUTES = 480
MAX_AUTHORIZATIONS = 100
MAX_SCOPE = 200
TIMELINE_ITEMS = 64
# Engine health reads pins and (for Zeek) one ``tasklist`` to detect Docker Desktop. A once-per-second stream must
# not spawn a process per event: the studio caches the read-only health for this long.
ENGINE_HEALTH_TTL_S = 30.0
# Stream (SSE) limits.
STREAM_INTERVAL_S = 1.0
STREAM_MAX_SECONDS = 300
STREAM_MAX_TOTAL = 4
STREAM_MAX_PER_SESSION = 2
# Read rate limit per session for the live API: token bucket.
RATE_CAPACITY = 30
RATE_PER_SECOND = 10.0
AUTH_KEYS = {"interface", "scopeKind", "scope", "ownerAttestation", "passiveOnly", "durationMinutes"}


def utc(stamp: float) -> str:
    return datetime.fromtimestamp(stamp, UTC).isoformat().replace("+00:00", "Z")


def load_key(path: Path) -> bytes:
    """A 32-byte profile key for network fingerprints (created once, never returned)."""
    path = Path(path)
    try:
        with path.open("xb") as stream:
            stream.write(secrets.token_bytes(32))
    except FileExistsError:
        pass
    key = path.read_bytes()
    if len(key) != 32:
        raise ValueError("network_key_invalid")
    return key


def network_prefixes(values) -> list[str]:
    """The *network* prefixes of an adapter's addresses (``10.9.0.0/24``, ``2001:db8:1::/64``), sorted and unique.

    The host part is dropped: a DHCP lease or an IPv6 temporary (privacy) address rotates on the same network, and
    must not turn an authorized home network into ``network_authorization_mismatch``. Link-local prefixes are the
    same on every network and add nothing to the identity."""
    out = set()
    for value in values or []:
        if not isinstance(value, str):
            continue
        address, _, length = value.partition("/")
        address = address.split("%")[0]                       # IPv6 zone index (fe80::1%5)
        try:
            net = ipaddress.ip_interface(f"{address}/{length}" if length else address).network
        except ValueError:
            continue
        if net.is_link_local or net.network_address.is_loopback or net.network_address.is_unspecified:
            continue
        if net.version == 6 and net.prefixlen > 64:
            # Windows lists IPv6 temporary addresses as /128: their network is the SLAAC /64 they were made in.
            net = net.supernet(new_prefix=64)
        out.add(str(net))
    return sorted(out)


def network_identity(raw: dict | None, guid: str, key: bytes | None) -> dict:
    """Reduce the discovery facts of one adapter to ``{category, fingerprint}``.

    ``raw`` holds the Windows connection-profile name and category, the default-gateway MAC and the interface
    prefixes. Without a profile name and a gateway MAC the identity is unknown (fingerprint None) and a physical
    start is refused."""
    raw = raw if isinstance(raw, dict) else {}
    category = raw.get("category") if raw.get("category") in ("Private", "Public", "DomainAuthenticated") else "Unknown"
    name, gateway = raw.get("name"), raw.get("gatewayMac")
    prefixes = network_prefixes(raw.get("prefixes"))
    if not isinstance(gateway, str) or gateway.replace("-", "").replace(":", "").strip("0").upper() in ("", "F" * 12):
        gateway = None      # an incomplete neighbour entry (all zero) or broadcast is not a gateway identity
    fingerprint = None
    if key and isinstance(name, str) and name and gateway and prefixes:
        material = json.dumps([guid.upper(), name, gateway.upper(), prefixes], ensure_ascii=False).encode()
        fingerprint = hmac.new(key, material, hashlib.sha256).hexdigest()[:32]
    return {"category": category, "fingerprint": fingerprint}


def address_class(ip) -> str:
    if ip.is_loopback:
        return "loopback"
    if ip.is_link_local:
        return "link_local"
    if ip.is_multicast:
        return "multicast"
    if ip.is_private:
        return "private"
    return "public"


class NetworkAuthorizationStore:
    """Written, expiring authorizations to observe one physical network from one adapter.

    An authorization never starts a capture; it is one of the gates of ``physical_decision``. It stores the network
    fingerprint only (no network name, address or MAC)."""

    def __init__(self, path: Path, clock=time.time):
        self.path, self.clock, self.lock = Path(path), clock, threading.Lock()
        self.items: list[dict] = []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.is_file() else []
            if isinstance(data, list):
                self.items = [a for a in data if isinstance(a, dict) and {"id", "interface", "networkFingerprint"} <= set(a)]
        except (OSError, ValueError):
            self.items = []

    def _save(self):
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(self.items[:MAX_AUTHORIZATIONS], ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)

    def public(self, item, now=None):
        now = self.clock() if now is None else now
        state = "revoked" if item["revoked"] else "expired" if now >= item["expiresAtEpoch"] else "active"
        out = {k: v for k, v in item.items() if k not in ("expiresAtEpoch", "networkFingerprint")}
        return out | {"state": state, "networkTag": item["networkFingerprint"][:8]}

    def create(self, body, user, adapter):
        if not isinstance(body, dict) or set(body) != AUTH_KEYS:
            return 422, {"error": "invalid_input"}
        minutes, scope = body["durationMinutes"], body["scope"]
        if body["ownerAttestation"] is not True or body["passiveOnly"] is not True:
            return 422, {"error": "attestation_required"}
        if body["scopeKind"] not in SCOPE_KINDS:
            return 422, {"error": "invalid_scope_kind"}
        if not isinstance(minutes, int) or isinstance(minutes, bool) or not 1 <= minutes <= AUTH_MAX_MINUTES:
            return 422, {"error": "invalid_duration"}
        if not isinstance(scope, str) or not 1 <= len(scope.strip()) <= MAX_SCOPE:
            return 422, {"error": "invalid_scope"}
        if adapter is None or adapter.get("lab") or not adapter.get("ready"):
            return 409, {"error": "interface_not_allowed"}
        network = adapter.get("network") or {}
        if network.get("category") not in SUPPORTED_CATEGORIES:
            return 409, {"error": "network_category_not_private"}
        if not network.get("fingerprint"):
            return 409, {"error": "network_identity_unknown"}
        now = self.clock()
        item = {"id": str(uuid4()), "interface": adapter["id"], "networkFingerprint": network["fingerprint"],
                "networkCategory": network["category"], "scopeKind": body["scopeKind"], "scope": scope.strip(),
                "ownerAttestation": True, "passiveOnly": True, "durationMinutes": minutes,
                "createdAt": utc(now), "createdBy": user["id"], "expiresAt": utc(now + minutes * 60),
                "expiresAtEpoch": now + minutes * 60, "revoked": False}
        with self.lock:
            # One active authorization per adapter: a new one supersedes the previous.
            superseded = [a for a in self.items if a["interface"] == adapter["id"] and not a["revoked"]]
            for a in superseded:
                a["revoked"] = True
            self.items.insert(0, item)
            del self.items[MAX_AUTHORIZATIONS:]
            try:
                self._save()
            except OSError:
                self.items.remove(item)
                for a in superseded:
                    a["revoked"] = False
                return 503, {"error": "resource_pressure"}
        return 201, self.public(item, now)

    def revoke(self, auth_id):
        with self.lock:
            item = next((a for a in self.items if a["id"] == auth_id), None)
            if item is None:
                return 404, {"error": "not_found"}
            item["revoked"] = True
            try:
                self._save()
            except OSError:
                item["revoked"] = False
                return 503, {"error": "resource_pressure"}
            return 200, self.public(item)

    def active(self, interface):
        now = self.clock()
        with self.lock:
            return next((dict(a) for a in self.items if a["interface"] == interface and not a["revoked"]
                         and now < a["expiresAtEpoch"]), None)

    def list(self):
        now = self.clock()
        with self.lock:
            return [self.public(a, now) for a in self.items]

    def ended(self, interface) -> str:
        """Why the adapter has no active authorization: ``authorization_revoked`` when its newest one was revoked,
        else ``authorization_expired`` (it ran out, or there never was one)."""
        with self.lock:
            latest = next((a for a in self.items if a["interface"] == interface), None)
        return "authorization_revoked" if latest is not None and latest["revoked"] else "authorization_expired"


# A running physical capture re-reads its adapter's network this often (one read-only PowerShell probe).
NETWORK_RECHECK_S = 10.0


def running_physical_check(authorization, network) -> str | None:
    """Whether a *running* physical capture may continue, given its current authorization and adapter network.

    ``network`` is ``Capture.current_network``: ``None`` when the adapter is gone or down. Returns the stop reason or
    ``None``. Nothing is relaxed: the same Private / fingerprint rules as the start gates."""
    if authorization is None:
        return "authorization_expired"
    if network is None:
        return "adapter_unavailable"
    if network.get("category") not in SUPPORTED_CATEGORIES or not network.get("fingerprint") or not hmac.compare_digest(
            str(authorization.get("networkFingerprint")), str(network.get("fingerprint"))):
        return "network_changed"
    return None


def physical_decision(adapter, *, authorization, npcap, accepted=None) -> dict:
    """Every gate of a physical start, with all reasons (never short-circuited), evaluated before a token is spent."""
    accepted = PHYSICAL_LIVE_ACCEPTED if accepted is None else accepted
    reasons = []
    if adapter is None:
        reasons.append("adapter_not_selected")
    elif adapter.get("lab"):
        reasons.append("adapter_is_isolated_lab")
    else:
        if not adapter.get("ready"):
            reasons.append("adapter_not_ready")
        network = adapter.get("network") or {}
        if network.get("category") not in SUPPORTED_CATEGORIES:
            reasons.append("network_category_not_private")
        if not network.get("fingerprint"):
            reasons.append("network_identity_unknown")
        if authorization is None:
            reasons.append("network_authorization_required")
        elif (authorization.get("interface") != adapter.get("id")
              or not hmac.compare_digest(str(authorization.get("networkFingerprint")), str(network.get("fingerprint")))):
            reasons.append("network_authorization_mismatch")
    if (npcap or {}).get("state") != "PASS":
        reasons.append("npcap_not_verified")
    if accepted is not True:
        reasons.append("physical_live_not_accepted")
    return {"allowed": not reasons, "reasons": reasons, "physicalLive": "ACCEPTED" if accepted is True else "BLOCKED"}


def lab_decision(adapter, *, npcap) -> dict:
    reasons = []
    if adapter is None:
        reasons.append("adapter_not_selected")
    elif not adapter.get("lab"):
        reasons.append("adapter_not_isolated_lab")
    elif not adapter.get("ready"):
        reasons.append("adapter_not_ready")
    if (npcap or {}).get("state") != "PASS":
        reasons.append("npcap_not_verified")
    return {"allowed": not reasons, "reasons": reasons}


class RateLimiter:
    """Token bucket per session key."""

    def __init__(self, capacity=RATE_CAPACITY, rate=RATE_PER_SECOND, clock=time.monotonic):
        self.capacity, self.rate, self.clock, self.lock = capacity, rate, clock, threading.Lock()
        self.buckets: dict[str, list[float]] = {}

    def allow(self, key) -> bool:
        now = self.clock()
        with self.lock:
            tokens, last = self.buckets.get(key, [self.capacity, now])
            tokens = min(self.capacity, tokens + (now - last) * self.rate)
            if len(self.buckets) > 512:
                self.buckets.clear()
            if tokens < 1:
                self.buckets[key] = [tokens, now]
                return False
            self.buckets[key] = [tokens - 1, now]
            return True


class StreamSlots:
    """Concurrent SSE streams: a global and a per-session ceiling."""

    def __init__(self, total=STREAM_MAX_TOTAL, per_session=STREAM_MAX_PER_SESSION):
        self.total, self.per_session, self.lock, self.open = total, per_session, threading.Lock(), {}

    def acquire(self, key) -> bool:
        with self.lock:
            if sum(self.open.values()) >= self.total or self.open.get(key, 0) >= self.per_session:
                return False
            self.open[key] = self.open.get(key, 0) + 1
            return True

    def release(self, key):
        with self.lock:
            left = self.open.get(key, 0) - 1
            if left > 0:
                self.open[key] = left
            else:
                self.open.pop(key, None)

    def count(self) -> int:
        with self.lock:
            return sum(self.open.values())


class LiveNetworkStudio:
    """Builds the ``agnobet.live.v1`` views from the real capture, alert engine and engine health."""

    def __init__(self, *, capture, alerts, engines_health, npcap_gate, authorizations, ids_matrix, clock=time.time):
        self.capture, self.alerts, self.engines_health = capture, alerts, engines_health
        self.npcap_gate, self.authorizations, self.ids_matrix, self.clock = npcap_gate, authorizations, ids_matrix, clock
        self.timeline = deque(maxlen=TIMELINE_ITEMS)
        self.lock = threading.Lock()
        self.streams = StreamSlots()
        self.rate = RateLimiter()
        self._engines = (None, -1e18)

    def engines(self) -> dict:
        cached, at = self._engines
        now = time.monotonic()
        if cached is not None and now - at < ENGINE_HEALTH_TTL_S:
            return cached
        try:
            value = self.engines_health().get("engines", {})
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            value = {name: {"state": "unknown", "live": "blocked"} for name in ("suricata", "zeek")}
        self._engines = (value, now)
        return value

    # ------------------------------------------------------------------ session timeline (real lifecycle only)
    def record(self, kind, **details):
        with self.lock:
            self.timeline.appendleft({"at": utc(self.clock()), "kind": kind, **details})

    # ------------------------------------------------------------------ decisions
    def adapter(self, interface):
        return next((a for a in self.capture.adapters if a["id"] == interface), None)

    def decision(self, interface):
        adapter = self.adapter(interface)
        npcap = self.npcap_gate()
        if adapter is not None and adapter.get("lab"):
            return lab_decision(adapter, npcap=npcap) | {"kind": "isolated_lab"}
        auth = self.authorizations.active(interface) if adapter is not None else None
        return physical_decision(adapter, authorization=auth, npcap=npcap) | {"kind": "physical"}

    # ------------------------------------------------------------------ views
    def mode(self, status) -> str:
        if status["state"] not in ("starting", "running", "stopping") and not status.get("packets"):
            return "idle"
        return "isolated_lab" if status.get("captureSource") == "lab_live" else "real_live"

    def snapshot(self, role: str) -> dict:
        status = self.capture.status()
        telemetry = self.capture.telemetry(admin=role == "admin")
        mode = self.mode(status)
        source = status.get("captureSource")
        npcap = self.npcap_gate()
        adapters = []
        for a in self.capture.adapters:
            row = {"id": a["id"], "name": a["name"], "kind": "isolated_lab" if a.get("lab") else "physical",
                   "ready": bool(a.get("ready"))}
            if role == "admin" and not a.get("lab"):
                network = a.get("network") or {}
                row["network"] = {"category": network.get("category", "Unknown"),
                                  "tag": (network.get("fingerprint") or "")[:8] or None}
                row["decision"] = self.decision(a["id"])
            elif role == "admin":
                row["decision"] = self.decision(a["id"])
            adapters.append(row)
        selected = self.adapter(status["selected"]) if status.get("selected") else None
        alerts = [a for a in self.alerts.list(limit=200)["items"] if a["source"] in ("live", "lab_live")] \
            if hasattr(self.alerts, "list") else []
        events = [{"id": a["id"], "source": a["source"], "detector": a["detector"], "severity": a.get("severity"),
                   "status": a.get("status"), "attackType": a.get("attackType"), "rule": a.get("rule"),
                   "mitre": a.get("mitre") or [], "firstSeen": a.get("firstSeen"), "lastSeen": a.get("lastSeen"),
                   "occurrences": a.get("occurrences", 1), "incidentId": a.get("incidentId"),
                   "destinationPort": a.get("destinationPort"),
                   "sourceEndpoint": a.get("sourceEndpoint") if role == "admin" else None}
                  for a in alerts[:50]]
        with self.lock:
            timeline = list(self.timeline)
        for e in events:
            timeline.append({"at": e["lastSeen"] or e["firstSeen"], "kind": "alert", "source": e["source"],
                             "detector": e["detector"], "severity": e["severity"], "incidentId": e["incidentId"]})
        timeline.sort(key=lambda r: r.get("at") or "", reverse=True)
        engines = self.engines()
        live_detectors = [{"id": d["id"], "gate": d["gate"], "liveAlert": d["liveAlert"]} for d in self.ids_matrix()]
        lifetime = status.get("limitSeconds")
        return {
            "contract": CONTRACT, "schemaVersion": SCHEMA_VERSION, "generatedAt": utc(self.clock()),
            "mode": mode,
            "session": {"state": status["state"], "reason": status.get("reason"), "captureSource": source,
                        "dependency": status.get("dependency"), "packets": status["packets"], "bytes": status["bytes"],
                        "elapsedSeconds": telemetry["elapsedSeconds"], "limitSeconds": lifetime,
                        "maxPackets": status.get("capacityTelemetry", {}).get("maxPackets") if status.get("capacityTelemetry") else None,
                        "selectedAdapter": None if selected is None else
                            {"id": selected["id"], "name": selected["name"],
                             "kind": "isolated_lab" if selected.get("lab") else "physical"},
                        "payloadRetention": "none", "snaplenBytes": telemetry["snaplenBytes"],
                        "rawPcap": "lab_spool" if status.get("rawSpool") else "not_recorded"},
            "traffic": {"pps": status["pps"], "bps": status["bps"], "packets": status["packets"],
                        "bytes": status["bytes"], "series": telemetry["series"],
                        "seriesSeconds": telemetry["seriesSeconds"]},
            "protocols": telemetry["protocols"],
            "connections": telemetry["connections"],
            "devices": telemetry["devices"],
            "pairs": telemetry["pairs"],
            "events": {"items": events, "liveDetectors": live_detectors,
                       "counts": {s: sum(1 for e in events if e["source"] == s) for s in ("live", "lab_live")}},
            "timeline": timeline[:TIMELINE_ITEMS],
            "engines": {name: {"state": e.get("state"), "expectedVersion": e.get("expected_version"),
                               "mode": e.get("mode"), "live": e.get("live", "blocked")}
                        for name, e in engines.items()},
            "authorization": {"physicalLive": "ACCEPTED" if PHYSICAL_LIVE_ACCEPTED else "BLOCKED",
                              "npcap": npcap.get("state"), "canStart": role == "admin",
                              "canStop": role == "admin", "autoStart": False},
            "adapters": adapters,
            "limits": telemetry["limits"] | {"streamMaxSeconds": STREAM_MAX_SECONDS,
                                             "streamMaxConcurrent": STREAM_MAX_TOTAL,
                                             "rateLimitPerSecond": RATE_PER_SECOND},
        }

    VIEWS = {
        "/live/session": ("contract", "schemaVersion", "generatedAt", "mode", "session"),
        "/live/traffic": ("contract", "schemaVersion", "generatedAt", "mode", "traffic"),
        "/live/connections": ("contract", "schemaVersion", "generatedAt", "mode", "connections", "pairs", "devices"),
        "/live/protocols": ("contract", "schemaVersion", "generatedAt", "mode", "protocols"),
        "/live/events": ("contract", "schemaVersion", "generatedAt", "mode", "events", "timeline"),
        "/live/engines": ("contract", "schemaVersion", "generatedAt", "engines"),
        "/live/adapter": ("contract", "schemaVersion", "generatedAt", "adapters"),
        "/live/authorization": ("contract", "schemaVersion", "generatedAt", "authorization", "adapters"),
    }

    def view(self, path, role):
        snap = self.snapshot(role)
        if path == "/live/snapshot":
            return snap
        return {k: snap[k] for k in self.VIEWS[path]}


__all__ = ["CONTRACT", "LiveNetworkStudio", "MODES", "NetworkAuthorizationStore", "PHYSICAL_LIVE_ACCEPTED",
           "PHYSICAL_PURPOSE", "RateLimiter", "SCHEMA_VERSION", "StreamSlots", "address_class", "lab_decision",
           "load_key", "network_identity", "network_prefixes", "physical_decision", "running_physical_check"]
