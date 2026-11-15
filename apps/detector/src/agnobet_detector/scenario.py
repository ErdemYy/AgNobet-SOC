"""Deterministic laboratory PCAP with behavioral detection scenarios.

Written to a file only. No packet is ever transmitted. Every byte is derived
from constants, so the file and its SHA-256 are identical on every machine.
Analyze it with the real engines as ``--classification lab_fixture``: the
resulting observations and signals are synthetic (``lab_simulation``) and must
never be presented as real-world detection validation.

Addresses: internal hosts are RFC 1918 (``10.30.0.0/16``); "external"
destinations are the RFC 5737 documentation ranges ``198.51.100.0/24`` and
``203.0.113.0/24``, which are never routed. Names use the reserved ``.test``
TLD.

Scenarios (offsets from 2026-02-01 09:00:00 UTC), positive (+) and
negative (-):

====  =======================================================  =====================
  s   scenario                                                 expected
====  =======================================================  =====================
   1  10.30.0.66 SYN→40 ports of 10.30.0.80 (RST, 2 open)       + port_scan vertical
   2  10.30.0.66 SYN→30 hosts 10.30.1.x:445 (no reply)          + port_scan horizontal
  15  10.30.0.20 30 completed TLS-port sessions to 30 hosts     - (browsing)
  70  10.30.0.44 25 SSH sessions to 10.30.0.22 (banners only)   + ssh connection_burst
 205  10.30.0.20 20 ordinary A lookups                          - (ordinary DNS)
 220  10.30.0.77 40 TXT queries, base32 labels, *.tunnel-lab    + dns_tunneling
 320  10.30.0.88 15 random-label domains, NXDOMAIN              + dga
 380  10.30.0.20 CDN-style, long readable, generated names      - (dga negatives)
 400  10.30.0.55 12 HTTP check-ins every ~60 s → 203.0.113.10   + beaconing (T1071)
 410  10.30.0.56 12 sessions at irregular gaps → 203.0.113.11   - (irregular)
1500  10.30.0.99 uploads 12 MiB to 198.51.100.25:9443           + outbound_transfer
1600  10.30.0.21 downloads 12 MiB from 198.51.100.26:9443       - (large download)
====  =======================================================  =====================
"""

from __future__ import annotations

import base64
import hashlib
import struct
from datetime import UTC, datetime
from pathlib import Path

from agnobet_ingest.fixture import (
    _Capture,
    _dns_name,
    _ip_bytes,
    _with_l4_checksum,
    render_pcap,
)

T0 = datetime(2026, 2, 1, 9, 0, 0, tzinfo=UTC).timestamp()
SYN, ACK, PSH, RST = 0x02, 0x10, 0x08, 0x04
UPLOAD_BYTES = 12 * 1024 * 1024
MSS = 1460


def _tcp(
    cap: _Capture, src: str, sp: int, dst: str, dp: int, seq: int, ack: int, flags: int
) -> None:
    hdr = struct.pack("!HHIIBBHHH", sp, dp, seq, ack, 5 << 4, flags, 65535, 0, 0)
    cap.emit(src, dst, 6, _with_l4_checksum(src, dst, 6, hdr, 16))


def _dns_msg(txid: int, name: str, qtype: int, *, rcode: int | None, rdata: bytes | None) -> bytes:
    """Query (``rcode`` None) or response with ``rcode`` and optional one answer."""
    if rcode is None:
        flags, answers = 0x0100, 0
    else:
        flags, answers = 0x8180 | rcode, 1 if rdata is not None else 0
    msg = struct.pack("!HHHHHH", txid, flags, 1, answers, 0, 0)
    msg += _dns_name(name) + struct.pack("!HH", qtype, 1)
    if rdata is not None and rcode is not None:
        msg += b"\xc0\x0c" + struct.pack("!HHIH", qtype, 1, 60, len(rdata)) + rdata
    return msg


def _lookup(
    cap: _Capture,
    client: str,
    sport: int,
    server: str,
    txid: int,
    name: str,
    qtype: int,
    rcode: int,
    rdata: bytes | None,
) -> None:
    cap.udp(client, sport, server, 53, _dns_msg(txid, name, qtype, rcode=None, rdata=None))
    cap.udp(server, 53, client, sport, _dns_msg(txid, name, qtype, rcode=rcode, rdata=rdata))


def _label(seed: str, length: int) -> str:
    alphabet = "abcdefghijklmnopqrstuvwxyz0123456789"
    digest = hashlib.sha256(seed.encode()).digest()
    return "".join(alphabet[b % 36] for b in digest[:length])


def _at(cap: _Capture, offset: float) -> None:
    if T0 + offset < cap.t:
        raise ValueError("scenario offsets must be chronological")
    cap.t = T0 + offset


def _http_checkin(n: int) -> list[tuple[str, bytes]]:
    req = (
        "GET /check-in HTTP/1.1\r\nHost: beacon-lab.test\r\n"
        f"User-Agent: AgNobetLab/1.0\r\nX-Seq: {n:04d}\r\n\r\n"
    ).encode()
    resp = b"HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n"
    return [("c", req), ("s", resp)]


def build_packets() -> list[tuple[float, bytes]]:
    cap = _Capture()
    cap.t = T0

    # 1. vertical scan: 40 ports, closed ports answer RST, 22 and 80 open.
    _at(cap, 1)
    scanner, target = "10.30.0.66", "10.30.0.80"
    for i, port in enumerate(range(20, 60)):
        sp = 40000 + i
        _tcp(cap, scanner, sp, target, port, 1000 + i, 0, SYN)
        if port in (22, 80):
            _tcp(cap, target, port, scanner, sp, 5000 + i, 1001 + i, SYN | ACK)
            _tcp(cap, scanner, sp, target, port, 1001 + i, 0, RST)
        else:
            _tcp(cap, target, port, scanner, sp, 0, 1001 + i, RST | ACK)

    # 2. horizontal scan: one port on 30 hosts, no replies.
    _at(cap, 2)
    for i in range(30):
        _tcp(cap, scanner, 41000 + i, f"10.30.1.{i + 1}", 445, 2000 + i, 0, SYN)

    # 15. ordinary browsing (negative): 30 completed sessions on one port.
    _at(cap, 15)
    for i in range(30):
        cap.tcp_session(
            "10.30.0.20",
            42000 + i,
            f"10.30.2.{i + 1}",
            443,
            [("c", b"\x16\x03\x01" + bytes(40)), ("s", b"\x16\x03\x03" + bytes(60))],
        )

    # 70. SSH connection burst (banners only: outcome not observable).
    for i in range(25):
        _at(cap, 70 + i * 5)
        cap.tcp_session(
            "10.30.0.44",
            43000 + i,
            "10.30.0.22",
            22,
            [("s", b"SSH-2.0-OpenSSH_9.6\r\n"), ("c", b"SSH-2.0-AgNobetLab_1.0\r\n")],
        )

    # 205. ordinary DNS (negative).
    for i, host in enumerate(["www", "mail", "intranet", "wiki", "files"] * 4):
        _at(cap, 205 + i * 0.5)
        _lookup(
            cap,
            "10.30.0.20",
            50000 + i,
            "10.30.0.53",
            0x2000 + i,
            f"{host}.example-lab.test",
            1,
            0,
            _ip_bytes("10.30.0.81"),
        )

    # 220. DNS tunneling: 40 TXT queries with base32-encoded labels.
    for i in range(40):
        _at(cap, 220 + i * 2)
        chunk = hashlib.sha256(f"agnobet-tunnel-{i}".encode()).digest()[:20]
        label = base64.b32encode(chunk).decode().lower().rstrip("=")
        txt = bytes([16]) + hashlib.md5(chunk, usedforsecurity=False).hexdigest()[:16].encode()
        _lookup(
            cap,
            "10.30.0.77",
            51000 + i,
            "10.30.0.53",
            0x3000 + i,
            f"{label}.{i:03d}.t.tunnel-lab.test",
            16,
            0,
            txt,
        )

    # 320. DGA-like burst: 15 random registrable labels, NXDOMAIN.
    for i in range(15):
        _at(cap, 320 + i * 3)
        name = f"{_label(f'agnobet-dga-{i}', 16)}.test"
        _lookup(cap, "10.30.0.88", 52000 + i, "10.30.0.53", 0x4000 + i, name, 1, 3, None)

    # 380. legitimate generated / long readable names (negative for DGA).
    benign = [
        "d1a2b3c4d5e6f7.cloudfront-lab.test",
        "a1b2c3.execute-api.eu-west-1.amazonaws-lab.test",
        "thisisaverylongbutreadablename.test",
        "customer-portal-staging.test",
        "img-cdn-01.mediahost.test",
        "s3-backup-eu-central.storage-lab.test",
    ]
    for i, name in enumerate(benign):
        _at(cap, 380 + i)
        _lookup(
            cap,
            "10.30.0.20",
            53000 + i,
            "10.30.0.53",
            0x5000 + i,
            name,
            1,
            0,
            _ip_bytes("10.30.0.82"),
        )

    # 400/410. periodic beacon (+) interleaved with irregular sessions (-).
    jitter = [0.0, 0.9, -0.7, 0.4, -1.1, 0.6, -0.3, 1.0, -0.5, 0.2, -0.9, 0.7]
    beacon = [(400 + i * 60 + jitter[i], "b", i) for i in range(12)]
    gaps = [5, 140, 20, 90, 300, 15, 60, 200, 35, 120, 10]
    starts = [410.0]
    for g in gaps:
        starts.append(starts[-1] + g)
    irregular = [(t, "i", i) for i, t in enumerate(starts)]
    for t, kind, i in sorted(beacon + irregular):
        _at(cap, t)
        if kind == "b":
            cap.tcp_session("10.30.0.55", 44000 + i, "203.0.113.10", 8080, _http_checkin(i))
        else:
            cap.tcp_session("10.30.0.56", 45000 + i, "203.0.113.11", 8080, _http_checkin(100 + i))

    # 1500. unusual outbound transfer (+): 12 MiB upload, tiny reply, non-web port.
    _at(cap, 1500)
    blob = hashlib.sha256(b"agnobet-upload").digest() * (MSS // 32 + 1)
    chunk = blob[:MSS]
    up = [("c", chunk)] * (UPLOAD_BYTES // MSS) + [("s", b"OK\n")]
    cap.tcp_session("10.30.0.99", 46000, "198.51.100.25", 9443, up)

    # 1600. large download (-): the same volume in the opposite direction.
    _at(cap, 1600)
    down = [("c", b"GET\n")] + [("s", chunk)] * (UPLOAD_BYTES // MSS)
    cap.tcp_session("10.30.0.21", 46001, "198.51.100.26", 9443, down)
    return cap.packets


def write_scenarios(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(render_pcap(build_packets()))
    return path
