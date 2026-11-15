"""Typed detector views of normalized NetworkEvents (Phase 1 contract 1.1).

The detectors never read raw engine output. They read the normalized fields
and the bounded ``attributes`` that Phase 1 stores. This module turns one
NetworkEvent into zero or more *views* (flow, DNS transaction, SSH session).
Each view carries an identity key that is **the same for both engines**, so
Suricata and Zeek reports of one connection are merged, not double-counted:

* Flows: ``community_id`` (both engines emit it for conn/flow records) plus
  the connection start second. Without a community id, the transport 5-tuple
  plus the start second.
* DNS: client, client port, server, DNS transaction id and query name, with
  direction normalized. Suricata logs responses with ``src`` = server.
* SSH: the client/server 4-tuple plus the start second.

Field precedence when both engines report the same flow is fixed by engine
(Zeek first), not by arrival order, so results do not depend on ordering.

Untrusted input: query names are lower-cased, bounded and reduced to
printable ASCII before any feature is computed. Nothing from an event is
ever executed, resolved or used as a path.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from typing import Literal

from agnobet_schema import NetworkEvent
from agnobet_schema.common import Origin
from agnobet_schema.models import NetworkEventKind

OFFLINE_ORIGINS = frozenset({Origin.PCAP_REPLAY, Origin.LAB_SIMULATION})
ENGINE_RANK = {"zeek": 0, "suricata": 1}
"""Lower wins when two engines describe the same flow (Zeek has richer conn state)."""
ENGINE_BIT = {"zeek": 1, "suricata": 2}

FlowState = Literal["established", "rejected", "unanswered", "partial", "unknown"]
FAILED_STATES: frozenset[str] = frozenset({"rejected", "unanswered"})

# Zeek conn_state → coarse outcome (Zeek docs, base/protocols/conn/main.zeek).
_ZEEK_STATES: dict[str, FlowState] = {
    "S0": "unanswered",  # SYN (or first packet) seen, no reply
    "REJ": "rejected",  # SYN answered by RST
    "RSTOS0": "partial",
    "RSTRH": "partial",
    "SH": "partial",
    "SHR": "partial",
    "OTH": "partial",
    "S1": "established",
    "SF": "established",
    "S2": "established",
    "S3": "established",
    "RSTO": "established",
    "RSTR": "established",
}

MAX_QUERY = 253


@dataclass(frozen=True, slots=True)
class Envelope:
    event_id: str
    partition: str
    """``run:<id>`` for offline recordings, ``sensor:<id>`` for live capture."""
    offline: bool
    origin: str
    run_id: str
    sensor_id: str
    engine: str


@dataclass(frozen=True, slots=True)
class FlowView:
    env: Envelope
    key: str
    ts: float
    src: str
    sport: int | None
    dst: str
    dport: int | None
    transport: str
    app: str | None
    state: FlowState
    orig_bytes: int | None
    """Bytes sent by the connection originator (``src``)."""
    resp_bytes: int | None


@dataclass(frozen=True, slots=True)
class DnsView:
    env: Envelope
    key: str
    ts: float
    client: str
    server: str
    query: str
    qtype: str | None
    rcode: str | None
    """Response code, only when a response was observed (never from requests)."""


@dataclass(frozen=True, slots=True)
class SshView:
    env: Envelope
    key: str
    ts: float
    src: str
    sport: int | None
    dst: str
    dport: int | None
    auth_success: bool | None
    """Zeek's inference from encrypted traffic (heuristic); ``None`` = not observable."""
    auth_attempts: int | None


View = FlowView | DnsView | SshView


def envelope(event: NetworkEvent) -> Envelope:
    src = event.source
    run_id = str(src.run_id) if src else ""
    offline = event.provenance.origin in OFFLINE_ORIGINS
    partition = f"run:{run_id}" if offline and run_id else f"sensor:{event.sensor_id}"
    return Envelope(
        event_id=str(event.id),
        partition=partition,
        offline=offline,
        origin=event.provenance.origin.value,
        run_id=run_id,
        sensor_id=str(event.sensor_id),
        engine=src.engine.value if src else "unknown",
    )


def _int(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if value >= 0 else None


def _suricata_start(value: object, fallback: float) -> float:
    if not isinstance(value, str):
        return fallback
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%f%z")
    except ValueError:
        return fallback
    return parsed.timestamp()


def clean_name(value: object) -> str | None:
    """Lower-case, strip the root dot, keep printable ASCII only, bound length."""
    if not isinstance(value, str):
        return None
    name = value.strip().lower().rstrip(".")
    if not name or len(name) > MAX_QUERY:
        return None
    if any(not (33 <= ord(ch) <= 126) for ch in name):
        return None
    return name


def _flow_key(event: NetworkEvent, ts: float) -> str:
    if event.community_id:
        return f"c:{event.community_id}:{int(ts)}"
    return (
        f"t:{event.transport.value}:{event.src_ip}:{event.src_port}:"
        f"{event.dst_ip}:{event.dst_port}:{int(ts)}"
    )


def _flow(event: NetworkEvent, env: Envelope) -> FlowView | None:
    a = event.attributes
    observed = event.observed_at.timestamp()
    if env.engine == "zeek":
        state = _ZEEK_STATES.get(str(a.get("conn.conn_state", "")), "unknown")
        ts = observed
        orig, resp = _int(a.get("conn.orig_bytes")), _int(a.get("conn.resp_bytes"))
        app = a.get("conn.service")
    elif env.engine == "suricata":
        ts = _suricata_start(a.get("flow.start"), observed)
        to_client = _int(a.get("flow.pkts_toclient"))
        # Suricata's flow record cannot distinguish an RST rejection from a short
        # established session here; only "no reply at all" is a failure.
        state = "unanswered" if to_client == 0 else "unknown"
        orig, resp = _int(a.get("flow.bytes_toserver")), _int(a.get("flow.bytes_toclient"))
        app = a.get("app_proto")
    else:
        return None
    return FlowView(
        env=env,
        key=_flow_key(event, ts),
        ts=ts,
        src=str(event.src_ip),
        sport=event.src_port,
        dst=str(event.dst_ip),
        dport=event.dst_port,
        transport=event.transport.value,
        app=(app if isinstance(app, str) and app not in {"", "failed", "-"} else None)
        or event.app_protocol,
        state=state,
        orig_bytes=orig,
        resp_bytes=resp,
    )


def _dns(event: NetworkEvent, env: Envelope) -> DnsView | None:
    a = event.attributes
    client, server = str(event.src_ip), str(event.dst_ip)
    cport = event.src_port
    if env.engine == "zeek":
        query = clean_name(a.get("dns.query"))
        qtype = a.get("dns.qtype_name")
        rcode = a.get("dns.rcode_name")
        txid = a.get("dns.trans_id")
    elif env.engine == "suricata":
        query = clean_name(a.get("dns.queries.0.rrname"))
        qtype = a.get("dns.queries.0.rrtype")
        is_response = a.get("dns.type") == "response"
        rcode = a.get("dns.rcode") if is_response else None
        txid = a.get("dns.id")
        if event.src_port == 53 and event.dst_port != 53:  # response logged server→client
            client, server, cport = server, client, event.dst_port
    else:
        return None
    if query is None:
        return None
    return DnsView(
        env=env,
        key=f"{client}:{cport}:{server}:{txid}:{query}",
        ts=event.observed_at.timestamp(),
        client=client,
        server=server,
        query=query,
        qtype=qtype.upper()[:10] if isinstance(qtype, str) else None,
        rcode=rcode.upper()[:16] if isinstance(rcode, str) else None,
    )


def _ssh(event: NetworkEvent, env: Envelope) -> SshView | None:
    if env.engine != "zeek":  # Suricata's ssh record carries banners only
        return None
    a = event.attributes
    success = a.get("ssh.auth_success")
    ts = event.observed_at.timestamp()
    return SshView(
        env=env,
        key=f"{event.src_ip}:{event.src_port}:{event.dst_ip}:{event.dst_port}:{int(ts)}",
        ts=ts,
        src=str(event.src_ip),
        sport=event.src_port,
        dst=str(event.dst_ip),
        dport=event.dst_port,
        auth_success=success if isinstance(success, bool) else None,
        auth_attempts=_int(a.get("ssh.auth_attempts")),
    )


def views(event: NetworkEvent) -> list[View]:
    """Views for one event (empty for kinds no detector consumes)."""
    env = envelope(event)
    if event.kind is NetworkEventKind.FLOW:
        out: View | None = _flow(event, env)
    elif event.kind is NetworkEventKind.DNS:
        out = _dns(event, env)
    elif event.kind is NetworkEventKind.SSH:
        out = _ssh(event, env)
    else:
        out = None
    return [out] if out is not None else []


Network = ipaddress.IPv4Network | ipaddress.IPv6Network


@lru_cache(maxsize=65_536)
def _in_networks(address: str, networks: tuple[Network, ...]) -> bool:
    ip = ipaddress.ip_address(address)
    return any(ip.version == n.version and ip in n for n in networks)


def in_networks(address: str, networks: tuple[Network, ...]) -> bool:
    """CIDR membership, cached (bounded). Re-parsing the same addresses was
    about 40% of processing time in the Phase 2B benchmark profile."""
    return bool(networks) and _in_networks(address, networks)
