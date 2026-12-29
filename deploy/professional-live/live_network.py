"""Phase 4K Live Network Studio: passive, consented, real-time network monitoring (contract ``agnobet.live.v1``).

What this module adds on top of the existing single capture (``capture.Capture``), its consents
(``live_measurement.ConsentStore``), the Npcap preflight and the live IDS pipeline:

* **Three data modes that never mix.** ``real_live`` (an authorized physical adapter, source ``live``),
  ``isolated_lab`` (the Npcap loopback lab, source ``lab_live``) and ``recorded_demo`` (earlier recorded engine
  analyses, served by Demo Studio and never by this module). ``idle`` means nothing is being observed.
* **Physical adapter gates, all fail-closed and all evaluated before any consent token is spent:** an explicitly
  selected, ready physical adapter from the latest explicit refresh; a network with a Windows
  profile and a readable identity (an unknown network is refused); a written, expiring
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
import contextlib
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

from live_measurement import _tagged, adapter_tag

CONTRACT = "agnobet.live.v1"
SCHEMA_VERSION = 1
# Code default of the physical-live product switch. It is never flipped in code: an administrator opts in inside the
# product (``PhysicalLiveSetting``: explicit acknowledgements, audited, persisted and integrity-checked, default off).
PHYSICAL_LIVE_ACCEPTED = False
PHYSICAL_PURPOSE = "physical_live_monitoring"
MODES = ("real_live", "isolated_lab", "recorded_demo")
SCOPE_KINDS = ("own_home_network", "own_lab_network", "written_permission")
# Any Windows network category may be monitored (owner decision, 2026-12-14): the user's authorization statement,
# not the Windows Private/Public label, says whether they may watch this network. The capture is still passive and
# sees only what this computer's adapter receives. "Unknown" (no profile, no identity) is still refused.
SUPPORTED_CATEGORIES = ("Private", "Public", "DomainAuthenticated")
AUTH_MAX_MINUTES = 30            # a network authorization is short-lived and covers one physical session
AUTH_DEFAULT_MINUTES = 5
MAX_AUTHORIZATIONS = 100
MAX_SCOPE = 200
TIMELINE_ITEMS = 64
# Engine health reads pins and (for Zeek) one ``tasklist`` to detect Docker Desktop. A once-per-second stream must
# not spawn a process per event: the studio caches the read-only health for this long.
# The check takes up to 0.7 s, so an open page gets the last answer while a new one is made. An
# answer older than twice this time is never served.
ENGINE_HEALTH_TTL_S = 30.0
# Stream (SSE) limits.
STREAM_INTERVAL_S = 1.0
STREAM_MAX_SECONDS = 300
STREAM_MAX_TOTAL = 4
STREAM_MAX_PER_SESSION = 2
# Read rate limit per session for the live API: token bucket.
RATE_CAPACITY = 30
RATE_PER_SECOND = 10.0
AUTH_KEYS = {"interface", "scopeKind", "scope", "attestations", "durationMinutes"}
# Six separate statements, each its own explicit tick in the UI; an authorization needs every one of them.
ATTESTATIONS = ("networkOwnerOrAdministrator", "ownTrustedPrivateNetwork", "householdInformed",
                "passiveMetadataOnly", "noContentInspection", "revocableAnyTime")
# What enabling physical live monitoring acknowledges (PhysicalLiveSetting).
SETTING_ACKNOWLEDGEMENTS = ("passiveMetadataOnly", "ownAuthorizedNetworksOnly", "perSessionAuthorizationRequired")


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


def gateway_tag(key: bytes | None, mac) -> str | None:
    """A keyed tag of the gateway's hardware address: enough to recognise it, not to read it."""
    digits = mac.replace("-", "").replace(":", "").strip().upper() if isinstance(mac, str) else ""
    if not key or len(digits) != 12 or digits in ("0" * 12, "F" * 12):
        return None
    return hmac.new(key, b"gateway|" + digits.encode(), hashlib.sha256).hexdigest()


def reduce_network(adapter: dict, key: bytes | None) -> dict:
    """The raw network facts of a discovery stop here. What stays: the identity, the adapter's own
    prefixes (in memory, beside its own addresses) and a keyed tag of its gateway."""
    raw = adapter.get("network") or {}
    return adapter | {"network": network_identity(raw, adapter["id"], key),
                      "prefixes": network_prefixes(raw.get("prefixes")),
                      "gatewayTag": gateway_tag(key, raw.get("gatewayMac"))}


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
    fingerprint and a profile-keyed adapter tag only (no network name, address, MAC or adapter GUID)."""

    def __init__(self, path: Path, clock=time.time, key=None):
        self.path, self.clock, self.key, self.lock = Path(path), clock, key, threading.Lock()
        self.items: list[dict] = []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.is_file() else []
            if isinstance(data, list):
                loaded = [a for a in data if isinstance(a, dict) and {"id", "networkFingerprint"} <= set(a)
                          and ({"interface", "interfaceTag"} & set(a))]
                self.items = [_tagged(a, key) for a in loaded]
                if key and any("interface" in a for a in loaded):
                    with contextlib.suppress(OSError):
                        self._save()      # rewrite an older file without the raw adapter ids
        except (OSError, ValueError):
            self.items = []

    def _save(self):
        tmp = self.path.with_name(self.path.name + ".tmp")
        rows = [_tagged(a, self.key) for a in self.items[:MAX_AUTHORIZATIONS]]
        tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)

    def _of(self, item, interface):
        return isinstance(interface, str) and hmac.compare_digest(item["interfaceTag"], adapter_tag(self.key, interface))

    def public(self, item, now=None):
        now = self.clock() if now is None else now
        out = {k: v for k, v in item.items() if k not in ("expiresAtEpoch", "networkFingerprint", "interfaceTag")}
        return out | {"state": self._state(item, now), "networkTag": item["networkFingerprint"][:8],
                      "used": item.get("usedAt") is not None}

    @staticmethod
    def _state(item, now):
        return "revoked" if item["revoked"] else "expired" if now >= item["expiresAtEpoch"] else "active"

    def create(self, body, user, adapter):
        if not isinstance(body, dict) or set(body) != AUTH_KEYS:
            return 422, {"error": "invalid_input"}
        minutes, scope, attestations = body["durationMinutes"], body["scope"], body["attestations"]
        if not isinstance(attestations, dict) or set(attestations) != set(ATTESTATIONS):
            return 422, {"error": "attestation_required", "missing": list(ATTESTATIONS)}
        missing = [a for a in ATTESTATIONS if attestations[a] is not True]
        if missing:
            return 422, {"error": "attestation_required", "missing": missing}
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
        item = {"id": str(uuid4()), "interface": adapter["id"], "interfaceTag": adapter_tag(self.key, adapter["id"]),
                "networkFingerprint": network["fingerprint"],
                "networkCategory": network["category"], "scopeKind": body["scopeKind"], "scope": scope.strip(),
                "attestations": list(ATTESTATIONS), "durationMinutes": minutes,
                "createdAt": utc(now), "createdBy": user["id"], "expiresAt": utc(now + minutes * 60),
                "expiresAtEpoch": now + minutes * 60, "revoked": False, "usedAt": None}
        with self.lock:
            # One active authorization per adapter: a new one supersedes the previous.
            superseded = [a for a in self.items if self._of(a, adapter["id"]) and not a["revoked"]]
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
        """The newest active authorization of the adapter (also one already used by the running session)."""
        now = self.clock()
        with self.lock:
            return next((dict(a) | {"interface": interface} for a in self.items if self._of(a, interface)
                         and not a["revoked"] and now < a["expiresAtEpoch"]), None)

    def startable(self, interface):
        """An active authorization that has not started a session yet: one authorization, one physical session."""
        found = self.active(interface)
        return found if found is not None and found.get("usedAt") is None else None

    def claim(self, interface):
        """Atomically take the startable authorization of the adapter for one session (persisted before dumpcap
        starts, so a crash never revives it). Returns the claimed item or None."""
        now = self.clock()
        with self.lock:
            item = next((a for a in self.items if self._of(a, interface) and not a["revoked"]
                         and now < a["expiresAtEpoch"]), None)
            if item is None or item.get("usedAt") is not None:
                return None
            item["usedAt"] = utc(now)
            try:
                self._save()
            except OSError:
                item["usedAt"] = None
                return None
            return dict(item) | {"interface": interface}

    def unclaim(self, auth_id):
        """Give back a claim whose dumpcap never started (a failed start), so the user can retry."""
        with self.lock:
            item = next((a for a in self.items if a["id"] == auth_id), None)
            if item is not None and item.get("usedAt") is not None:
                item["usedAt"] = None
                with contextlib.suppress(OSError):
                    self._save()

    def status(self, auth_id):
        """``active`` / ``revoked`` / ``expired`` of one authorization (``expired`` when unknown)."""
        now = self.clock()
        with self.lock:
            item = next((a for a in self.items if a["id"] == auth_id), None)
            return "expired" if item is None else self._state(item, now)

    def fingerprint(self, auth_id):
        with self.lock:
            item = next((a for a in self.items if a["id"] == auth_id), None)
            return None if item is None else item["networkFingerprint"]

    def list(self):
        now = self.clock()
        with self.lock:
            return [self.public(a, now) for a in self.items]

    def ended(self, interface) -> str:
        """Why the adapter has no active authorization: ``authorization_revoked`` when its newest one was revoked,
        else ``authorization_expired`` (it ran out, or there never was one)."""
        with self.lock:
            latest = next((a for a in self.items if self._of(a, interface)), None)
        return "authorization_revoked" if latest is not None and latest["revoked"] else "authorization_expired"


# Newest shadow observations listed in the snapshot (watched, never alerted).
SHADOW_ITEMS = 20

# A running physical capture re-reads its adapter's network this often (one read-only PowerShell probe).
NETWORK_RECHECK_S = 10.0


STOP_REASONS = ("authorization_expired", "authorization_revoked", "adapter_unavailable", "network_changed",
                "network_category_not_private", "administrator_required", "npcap_unavailable",
                "physical_live_not_accepted")


def running_physical_check(authorization, network) -> str | None:
    """Whether a *running* physical capture may continue, given its current authorization and adapter network.

    ``network`` is ``Capture.current_network``: ``None`` when the adapter is gone or down. Returns the stop reason or
    ``None``. The same category / fingerprint rules as the start gates: a different network stops the capture."""
    if authorization is None:
        return "authorization_expired"
    if network is None:
        return "adapter_unavailable"
    if network.get("category") not in (*SUPPORTED_CATEGORIES, "Unknown"):
        return "network_category_not_private"       # Windows reports no usable profile
    if network.get("category") == "Unknown" or not network.get("fingerprint") or not hmac.compare_digest(
            str(authorization.get("networkFingerprint")), str(network.get("fingerprint"))):
        return "network_changed"
    return None


def redact_dns_content(signal, key: bytes):
    """Physical live: DNS names never leave memory. A DNS anomaly keeps its counts and shares; the domain suffix is
    replaced by a tag keyed to this capture session (same suffix, same tag, within the session only)."""
    metrics = signal.get("metrics")
    if not isinstance(metrics, dict) or "suffix" not in metrics:
        return signal
    suffix = str(metrics["suffix"]).encode("utf-8", "replace")
    tag = hmac.new(key, b"dns-suffix|" + suffix, hashlib.sha256).hexdigest()[:8]
    return signal | {"metrics": metrics | {"suffix": f"dns-suffix · {tag}"}}


class PhysicalLiveSetting:
    """The in-product opt-in for physical live monitoring (default off).

    Enabling needs an administrator, CSRF and the explicit acknowledgements in ``SETTING_ACKNOWLEDGEMENTS``; every
    change is audited by the caller. The state is persisted with an HMAC under the profile key: a missing, unreadable
    or altered file reads as *off* (fail closed). Enabling starts nothing: each session still needs its own network
    authorization, a single-use consent and the Start action."""

    VERSION = 1

    def __init__(self, path: Path, key: bytes, clock=time.time):
        self.path, self.key, self.clock, self.lock = Path(path), key, clock, threading.Lock()
        self.record = {"enabled": False, "changedAt": None, "changedBy": None, "acknowledgements": []}
        self.integrity = "default"
        try:
            if self.path.is_file():
                data = json.loads(self.path.read_text(encoding="utf-8"))
                body = {k: data.get(k) for k in ("enabled", "changedAt", "changedBy", "acknowledgements")}
                if (isinstance(data, dict) and data.get("version") == self.VERSION and isinstance(data.get("mac"), str)
                        and hmac.compare_digest(data["mac"], self._mac(body)) and isinstance(body["enabled"], bool)):
                    self.record, self.integrity = body, "verified"
                else:
                    self.integrity = "invalid"
        except (OSError, ValueError):
            self.integrity = "invalid"

    def _mac(self, body) -> str:
        material = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        return hmac.new(self.key, b"physical-live-setting|" + material, hashlib.sha256).hexdigest()

    def enabled(self) -> bool:
        with self.lock:
            return self.record["enabled"] is True and self.integrity == "verified"

    def public(self) -> dict:
        with self.lock:
            return {"enabled": self.record["enabled"] is True and self.integrity == "verified",
                    "changedAt": self.record["changedAt"], "integrity": self.integrity,
                    "acknowledgements": list(SETTING_ACKNOWLEDGEMENTS)}

    def change(self, body, user):
        """``{"enabled": true, "acknowledgements": {...all True}}`` or ``{"enabled": false}``."""
        if not isinstance(body, dict) or not isinstance(body.get("enabled"), bool):
            return 422, {"error": "invalid_input"}
        enable = body["enabled"]
        if enable:
            acks = body.get("acknowledgements")
            if set(body) != {"enabled", "acknowledgements"} or not isinstance(acks, dict) \
                    or set(acks) != set(SETTING_ACKNOWLEDGEMENTS) or any(acks[a] is not True for a in acks):
                return 422, {"error": "acknowledgement_required", "required": list(SETTING_ACKNOWLEDGEMENTS)}
        elif set(body) != {"enabled"}:
            return 422, {"error": "invalid_input"}
        record = {"enabled": enable, "changedAt": utc(self.clock()), "changedBy": user["id"],
                  "acknowledgements": list(SETTING_ACKNOWLEDGEMENTS) if enable else []}
        with self.lock:
            tmp = self.path.with_name(self.path.name + ".tmp")
            try:
                tmp.write_text(json.dumps(record | {"version": self.VERSION, "mac": self._mac(record)},
                                          ensure_ascii=False, indent=1), encoding="utf-8")
                os.replace(tmp, self.path)
            except OSError:
                return 503, {"error": "resource_pressure"}
            self.record, self.integrity = record, "verified"
        return 200, self.public()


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

    def __init__(self, *, capture, alerts, engines_health, npcap_gate, authorizations, ids_matrix, clock=time.time,
                 accepted=None):
        self.capture, self.alerts, self.engines_health = capture, alerts, engines_health
        # The product switch as the administrator set it (PhysicalLiveSetting.enabled); the code default otherwise.
        self.accepted = accepted if accepted is not None else (lambda: PHYSICAL_LIVE_ACCEPTED)
        self.npcap_gate, self.authorizations, self.ids_matrix, self.clock = npcap_gate, authorizations, ids_matrix, clock
        self.timeline = deque(maxlen=TIMELINE_ITEMS)
        self.lock = threading.Lock()
        self.streams = StreamSlots()
        self.rate = RateLimiter()
        self._engines = (None, -1e18)
        self._engines_busy = threading.Lock()
        self._engines_read = threading.Lock()

    def engines(self) -> dict:
        cached, at = self._engines
        age = time.monotonic() - at
        if cached is not None and age < ENGINE_HEALTH_TTL_S:
            return cached
        if cached is not None and age < 2 * ENGINE_HEALTH_TTL_S:
            if self._engines_busy.acquire(blocking=False):
                try:
                    threading.Thread(target=self._refresh_engines, daemon=True).start()
                except RuntimeError:  # no memory for a thread: the next asker tries again
                    self._engines_busy.release()
            return cached
        with self._engines_read:  # pages that ask together share one look
            cached, at = self._engines
            if cached is not None and time.monotonic() - at < ENGINE_HEALTH_TTL_S:
                return cached
            return self._read_engines()

    def _refresh_engines(self):
        try:
            self._read_engines()
        finally:
            self._engines_busy.release()

    def _read_engines(self) -> dict:
        now = time.monotonic()
        try:
            value = self.engines_health().get("engines", {})
        except (OSError, ValueError, RuntimeError, MemoryError, subprocess.SubprocessError):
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
        auth = self.authorizations.startable(interface) if adapter is not None else None
        return physical_decision(adapter, authorization=auth, npcap=npcap, accepted=self.accepted()) | {"kind": "physical"}

    # ------------------------------------------------------------------ views
    def mode(self, status) -> str:
        if status["state"] not in ("starting", "running", "stopping") and not status.get("packets"):
            return "idle"
        return "isolated_lab" if status.get("captureSource") == "lab_live" else "real_live"

    def snapshot(self, role: str, *, runtime=False) -> dict:
        if not runtime:
            return self._render(role, self.capture.status(), self.capture.telemetry(admin=role == "admin"))
        # Only lock capture reads. Adapter decisions, disk reads and engine checks can block.
        with self.capture.lock:
            status = self.capture.status()
            telemetry = self.capture.telemetry(admin=role == "admin")
            quality = self.capture.quality_snapshot()
            diagnostics = self.capture.quality.diagnostics()
            started = self.capture.quality.started
        # Start/stop can precede the next monitor tick. Keep the original sample time.
        if status["state"] in ("starting", "stopping"):
            quality["phase"] = status["state"]
        if quality["source"] != status["captureSource"] or quality["phase"] != status["state"]:
            raise ValueError("inconsistent_source")
        view = self._render(role, status, telemetry)
        # runtime-v2 only. Timestamp is the first captured packet in the processing bucket.
        if "bucketTimes" in telemetry:
            times, ways = telemetry["bucketTimes"], telemetry["bucketWays"]
            view["traffic"]["series"] = [
                row | {"measuredAt": times[row["t"]]} | ways[row["t"]]
                for row in telemetry["series"] if row["t"] in times]
            # Last completed second. The capture ran through every second up to it, so a second without a row is a
            # measured zero (no packet reached the sensor), not a missing reading.
            view["traffic"]["seriesThrough"] = telemetry["seriesThrough"]
            view["traffic"]["direction"] = telemetry["direction"]
            view["traffic"]["accounting"] = {
                "recordsObserved": telemetry["recordsObserved"] if started else None,
                "packetsProcessed": status["packets"] if started else None,
                "physicalDropCounters": "unsupported", "telemetrySamplesLost": None,
            }
        active = status["state"] in ("starting", "running", "stopping")
        if not active:
            view["mode"] = "idle"
        elif not quality["source"]:
            raise ValueError("missing_source")
        # The event store outlives capture. Never combine lab and physical activity.
        source = quality["source"] if active else None
        events = view["events"]
        def current(row, field):
            if not started or not source or row.get("source") != source:
                return False
            try:
                return datetime.fromisoformat(row[field]) >= started
            except (KeyError, ValueError, TypeError):
                return False

        for key in ("items", "shadow"):
            events[key] = [row for row in events[key] if current(row, "lastSeen")]
        events["counts"] = {key: len(events["items"]) if key == source else 0 for key in events["counts"]}
        view["timeline"] = [row for row in view["timeline"] if current(row, "at")]
        return {"contract": "agnobet.runtime.v2", "schemaVersion": 2, "role": role,
                "startedAt": started.isoformat() if started else None, "quality": quality,
                "qualityDiagnostics": diagnostics, "snapshot": view}

    def _render(self, role, status, telemetry):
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
        # Shadow observations: detectors that watch the stream but may not raise an alert (gate below live). Shown
        # apart from alerts, never counted as one; endpoints are masked tags and only the administrator sees them.
        summary = self.alerts.summary() if hasattr(self.alerts, "summary") else {}
        shadow = [{"id": o["id"], "source": o["source"], "detector": o["detector"], "gate": o.get("gate"),
                   "attackType": o.get("attackType"), "severity": o.get("severity"), "confidence": o.get("confidence"),
                   "firstSeen": o.get("firstSeen"), "lastSeen": o.get("lastSeen"), "occurrences": o.get("occurrences", 1),
                   "sourceEndpoint": o.get("sourceEndpoint") if role == "admin" else None}
                  for o in summary.get("shadowObservations", []) if o.get("source") in ("live", "lab_live")][:SHADOW_ITEMS]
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
                       "counts": {s: sum(1 for e in events if e["source"] == s) for s in ("live", "lab_live")},
                       "shadow": shadow},
            "timeline": timeline[:TIMELINE_ITEMS],
            "engines": {name: {"state": e.get("state"), "expectedVersion": e.get("expected_version"),
                               "mode": e.get("mode"), "live": e.get("live", "blocked")}
                        for name, e in engines.items()},
            "authorization": {"physicalLive": "ACCEPTED" if self.accepted() else "BLOCKED",
                              "npcap": npcap.get("state"), "canStart": role == "admin",
                              "canStop": role == "admin", "autoStart": False}
                             | ({"authorizations": [a for a in self.authorizations.list() if a["state"] == "active"][:5]}
                                if role == "admin" and self.authorizations is not None else {}),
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
           "gateway_tag", "reduce_network",
           "load_key", "network_identity", "network_prefixes", "physical_decision", "running_physical_check",
           "PhysicalLiveSetting", "redact_dns_content", "ATTESTATIONS", "SETTING_ACKNOWLEDGEMENTS", "STOP_REASONS"]
