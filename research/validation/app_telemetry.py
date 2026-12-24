"""DETECT-02A. Optional application / reverse-proxy telemetry contract and correlation.

Offline research. A header-only network sensor cannot see unfinished HTTP requests, worker
exhaustion or error bursts. This module defines a versioned, privacy-minimised aggregate event a
web server or reverse proxy could emit, validates it fail-closed and correlates it with network
windows. It never verifies an attack class: the
strongest outcome is a corroborated *candidate*. Only synthetic fixtures exercise it today.
"""

import ipaddress
import math
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, NoReturn

SCHEMA = "agnobet-app-telemetry-v1"
SOURCE_KINDS = ("reverse_proxy", "web_server", "application")
HEALTH = ("healthy", "degraded", "unavailable", "unknown")
MAX_WINDOW_SECONDS = 60
MAX_SKEW_SECONDS = 2.0
TOP = {
    "schema",
    "eventTime",
    "source",
    "window",
    "health",
    "requests",
    "connections",
    "latencyMs",
    "privacy",
}
SOURCE = {"kind", "serviceId", "clockSync"}
WINDOW = {"start", "seconds"}
REQUESTS = {
    "total",
    "completed",
    "incompleteHeaders",
    "timeouts408",
    "errors4xx",
    "errors5xx",
    "rejected503",
}
CONNECTIONS = {"open", "maxConcurrent", "opened", "longLivedLowRate"}
LATENCY = {"p50", "p95"}
PRIVACY = {"clientIdentity", "payloadIncluded"}
# Fields that would carry personal data or content. Rejected anywhere in the event, at any depth.
FORBIDDEN_KEYS = {
    "ip",
    "clientip",
    "remoteaddr",
    "src",
    "url",
    "path",
    "query",
    "useragent",
    "cookie",
    "headers",
    "body",
    "username",
    "user",
    "email",
    "referer",
    "host",
}
SERVICE_ID = re.compile(r"^svc-[0-9a-f]{16}$")  # HMAC-derived; never a host name or address
IPV4_LIKE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")


class TelemetryError(ValueError):
    pass


def _fail(reason: str) -> NoReturn:
    raise TelemetryError(reason)


def _count(v: Any) -> int:
    if not isinstance(v, int) or isinstance(v, bool) or v < 0:
        _fail("invalid_count")
    return int(v)


def _exact(obj: Any, keys: set[str], name: str) -> dict[str, Any]:
    if not isinstance(obj, dict) or set(obj) != keys:
        _fail(f"invalid_{name}")
    return dict(obj)


def _scan_privacy(value: Any) -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            if k.lower().replace("_", "") in FORBIDDEN_KEYS:
                _fail("forbidden_field")
            _scan_privacy(v)
    elif isinstance(value, list):
        for v in value:
            _scan_privacy(v)
    elif isinstance(value, str) and (IPV4_LIKE.search(value) or (":" in value and _is_ipv6(value))):
        _fail("address_in_event")


def _is_ipv6(text: str) -> bool:
    try:
        return ipaddress.ip_address(text).version == 6
    except ValueError:
        return False


def _time(text: Any) -> float:
    if not isinstance(text, str) or not text.endswith("Z"):
        _fail("invalid_time")
    try:
        return datetime.fromisoformat(text[:-1]).replace(tzinfo=UTC).timestamp()
    except ValueError:
        _fail("invalid_time")
    raise AssertionError  # unreachable


@dataclass(frozen=True)
class AppWindow:
    service_id: str
    kind: str
    start: float
    seconds: int
    health: str
    clock_synced: bool
    requests: dict[str, int]
    connections: dict[str, int]
    p95_ms: float | None


def validate(event: Any) -> AppWindow:
    """Fail-closed validation of one aggregate event.

    Unknown, extra or personal fields are rejected.
    """
    _scan_privacy(event)
    ev = _exact(event, TOP, "event")
    if ev["schema"] != SCHEMA:
        _fail("unknown_schema")
    _time(ev["eventTime"])
    src = _exact(ev["source"], SOURCE, "source")
    if (
        src["kind"] not in SOURCE_KINDS
        or not isinstance(src["serviceId"], str)
        or not SERVICE_ID.match(src["serviceId"])
    ):
        _fail("invalid_source")
    if not isinstance(src["clockSync"], bool):
        _fail("invalid_source")
    win = _exact(ev["window"], WINDOW, "window")
    start = _time(win["start"])
    seconds = _count(win["seconds"])
    if not 1 <= seconds <= MAX_WINDOW_SECONDS:
        _fail("invalid_window")
    if ev["health"] not in HEALTH:
        _fail("invalid_health")
    req = {k: _count(v) for k, v in _exact(ev["requests"], REQUESTS, "requests").items()}
    conn = {k: _count(v) for k, v in _exact(ev["connections"], CONNECTIONS, "connections").items()}
    if req["completed"] > req["total"] or req["incompleteHeaders"] > req["total"] + conn["open"]:
        _fail("inconsistent_requests")
    if conn["longLivedLowRate"] > conn["open"] or conn["open"] > conn["maxConcurrent"]:
        _fail("inconsistent_connections")
    lat = ev["latencyMs"]
    p95: float | None = None
    if lat is not None:
        lat = _exact(lat, LATENCY, "latency")
        if not all(
            isinstance(lat[k], (int, float))
            and not isinstance(lat[k], bool)
            and math.isfinite(lat[k])
            and lat[k] >= 0
            for k in LATENCY
        ):
            _fail("invalid_latency")
        p95 = float(lat["p95"])
    priv = _exact(ev["privacy"], PRIVACY, "privacy")
    if priv["clientIdentity"] not in ("none", "hmac") or priv["payloadIncluded"] is not False:
        _fail("privacy_violation")
    return AppWindow(
        src["serviceId"],
        src["kind"],
        start,
        seconds,
        ev["health"],
        src["clockSync"],
        req,
        conn,
        p95,
    )


# Research indicators only, preregistered here.
# NOT operational thresholds and never an alarm policy.
INDICATORS = {
    "incomplete_share": 0.5,  # unfinished request headers / (total + open)
    "long_lived_low_rate_share": 0.5,  # slow connections / open connections
    "rejection_share": 0.2,  # (408 + 503) / total
}


def app_stress(w: AppWindow) -> list[str]:
    """Application-layer stress indicators that the network sensor cannot see."""
    out = []
    req, conn = w.requests, w.connections
    if (
        conn["open"] + req["total"]
        and req["incompleteHeaders"] / (conn["open"] + req["total"])
        >= INDICATORS["incomplete_share"]
    ):
        out.append("incomplete_requests")
    if (
        conn["open"]
        and conn["longLivedLowRate"] / conn["open"] >= INDICATORS["long_lived_low_rate_share"]
    ):
        out.append("slow_connections")
    if (
        req["total"]
        and (req["timeouts408"] + req["rejected503"]) / req["total"]
        >= INDICATORS["rejection_share"]
    ):
        out.append("rejections")
    if w.health in ("degraded", "unavailable"):
        out.append(f"health_{w.health}")
    return out


def correlate(
    network: dict[str, Any], events: list[AppWindow], *, service_id: str
) -> dict[str, Any]:
    """Join one network window (start, seconds, disposition) with app windows of the same service.

    Evidence levels: ``corroborated`` (both sides show stress), ``network_only``, ``app_only``,
    ``insufficient`` (no usable app telemetry: missing, unsynchronised clock or health unknown).
    """
    lo, hi = network["start"], network["start"] + network["seconds"]
    usable = [
        e
        for e in events
        if e.service_id == service_id
        and e.clock_synced
        and e.health != "unknown"
        and e.start < hi + MAX_SKEW_SECONDS
        and e.start + e.seconds > lo - MAX_SKEW_SECONDS
    ]
    rejected = [e for e in events if e.service_id == service_id and e not in usable]
    indicators = sorted({i for e in usable for i in app_stress(e)})
    net = network["disposition"] == "candidate"
    if not usable:
        level = "insufficient"
    elif net and indicators:
        level = "corroborated"
    elif net:
        level = "network_only"
    elif indicators:
        level = "app_only"
    else:
        level = "no_stress"
    return {
        "schema": SCHEMA,
        "evidenceLevel": level,
        "appIndicators": indicators,
        "appWindowsUsed": len(usable),
        "appWindowsRejected": len(rejected),
        # Application-layer DoS stays a candidate: neither source can attribute senders or intent.
        "candidate": "application_layer_dos"
        if indicators and {"incomplete_requests", "slow_connections"} & set(indicators)
        else None,
        "verifiedClass": None,
    }
