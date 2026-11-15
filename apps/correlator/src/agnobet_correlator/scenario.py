"""Deterministic laboratory PCAP for incident correlation (Phase 2C).

Written to a file only; no packet is ever transmitted. Every byte derives
from constants (same file and SHA-256 on every machine). Analyze it with the
real engines as ``--classification lab_fixture``: all resulting observations,
signals and incidents are synthetic (``lab_simulation``).

Internal hosts: ``10.40.0.0/16`` (RFC 1918). External: RFC 5737
documentation ranges (never routed). Names: reserved ``.test`` TLD.

Offsets from 2026-03-01 09:00:00 UTC. Expected correlation outcomes:

=====  ===========================================================  ==========================
  s    activity                                                     expected incident
=====  ===========================================================  ==========================
    1  10.40.0.66 SYN→40 ports of 10.40.0.80 (22 open)              P1 seed (vertical scan)
  120  10.40.0.66 25 SSH banner sessions → 10.40.0.80:22            P1 recon_to_ssh
  300  10.40.0.77 40 TXT queries, base32 labels                     P2 seed (DNS tunneling)
  600  10.40.0.80 12 HTTP check-ins every ~60 s → 203.0.113.20      P1 ssh_to_beacon (target
                                                                    became source)
  900  10.40.0.77 uploads 12 MiB → 198.51.100.40:9443               P2 dns_tunnel_to_outbound
 1800  10.40.0.66 25 more SSH sessions → 10.40.0.80:22               P1 repeated_activity (+
                                                                    recon_to_ssh), score up
 2000  10.40.0.88 16 DGA-like names: 15 NXDOMAIN, one → 203.0.113.30 P3 seed (DGA)
 2100  10.40.0.88 12 check-ins every ~60 s → 203.0.113.30:8080      P3 dga_to_beacon (DNS
                                                                    answer links them)
 2400  10.40.0.89 15 DGA-like names, all NXDOMAIN, and 12           N  DGA host beacons to an
       check-ins → 203.0.113.31 (never resolved)                       address no answer named
 3000  10.40.0.31 scans 10.40.0.90; 10.40.0.32 SSH burst → .90      N  independent hosts,
                                                                       overlapping time
 3200  198.51.100.77 scans 10.40.0.95, then SSH burst → 10.40.0.96  N  public (weak) actor,
                                                                       target not scanned
 5000  10.40.0.45 horizontal scan; beacon from it at 12 600 s       N  gap > rule window
                                                                       (window boundary)
   15  10.40.0.20 completed sessions and ordinary DNS               N  benign (no signals)
=====  ===========================================================  ==========================
"""

from __future__ import annotations

import base64
import hashlib
from datetime import UTC, datetime
from pathlib import Path

from agnobet_detector.scenario import (
    ACK,
    MSS,
    RST,
    SYN,
    UPLOAD_BYTES,
    _http_checkin,
    _label,
    _lookup,
    _tcp,
)
from agnobet_ingest.fixture import _Capture, _ip_bytes, render_pcap

T0 = datetime(2026, 3, 1, 9, 0, 0, tzinfo=UTC).timestamp()
JITTER = [0.0, 0.9, -0.7, 0.4, -1.1, 0.6, -0.3, 1.0, -0.5, 0.2, -0.9, 0.7]
DNS_SERVER = "10.40.0.53"

Event = tuple[float, int, str, tuple[object, ...]]


def _vertical(cap: _Capture, scanner: str, target: str, base: int) -> None:
    for i, port in enumerate(range(20, 60)):
        sp = base + i
        _tcp(cap, scanner, sp, target, port, 1000 + i, 0, SYN)
        if port in (22, 80):
            _tcp(cap, target, port, scanner, sp, 5000 + i, 1001 + i, SYN | ACK)
            _tcp(cap, scanner, sp, target, port, 1001 + i, 0, RST)
        else:
            _tcp(cap, target, port, scanner, sp, 0, 1001 + i, RST | ACK)


def _ssh(cap: _Capture, src: str, dst: str, sport: int) -> None:
    cap.tcp_session(
        src,
        sport,
        dst,
        22,
        [("s", b"SSH-2.0-OpenSSH_9.6\r\n"), ("c", b"SSH-2.0-AgNobetLab_1.0\r\n")],
    )


def _schedule() -> list[Event]:
    """(offset, tie-break, kind, args) — rendered in time order."""
    ev: list[Event] = []
    seq = 0

    def add(t: float, kind: str, *args: object) -> None:
        nonlocal seq
        seq += 1
        ev.append((t, seq, kind, args))

    # P1: scan → SSH → target beacons → repeated SSH.
    add(1, "vertical", "10.40.0.66", "10.40.0.80", 40000)
    for i in range(25):
        add(120 + i * 5, "ssh", "10.40.0.66", "10.40.0.80", 43000 + i)
    for i in range(12):
        add(600 + i * 60 + JITTER[i], "beacon", "10.40.0.80", "203.0.113.20", 44000 + i, i)
    for i in range(25):
        add(1800 + i * 5, "ssh", "10.40.0.66", "10.40.0.80", 43100 + i)

    # P2: DNS tunneling → large upload from the same internal host.
    for i in range(40):
        add(300 + i * 2, "tunnel", "10.40.0.77", 51000 + i, i)
    add(900, "upload", "10.40.0.77", "198.51.100.40", 46000)

    # P3: DGA burst where one DGA-like name resolves, then a beacon to that address.
    for i in range(16):
        resolved = i == 7
        add(
            2000 + i * 3,
            "dga",
            "10.40.0.88",
            52000 + i,
            f"{_label(f'agnobet-2c-dga-{i}', 16)}.test",
            "203.0.113.30" if resolved else None,
        )
    for i in range(12):
        add(2100 + i * 60 + JITTER[i], "beacon", "10.40.0.88", "203.0.113.30", 44100 + i, 200 + i)

    # N: DGA burst (no answers) + beacon to an address no DNS answer named.
    for i in range(15):
        add(
            2400 + i * 3,
            "dga",
            "10.40.0.89",
            52100 + i,
            f"{_label(f'agnobet-2c-ndga-{i}', 16)}.test",
            None,
        )
    for i in range(12):
        add(2460 + i * 60 + JITTER[i], "beacon", "10.40.0.89", "203.0.113.31", 44200 + i, 300 + i)

    # N: independent hosts, overlapping time, same target.
    add(3000, "vertical", "10.40.0.31", "10.40.0.90", 40100)
    for i in range(25):
        add(3010 + i * 5, "ssh", "10.40.0.32", "10.40.0.90", 43200 + i)

    # N: public (weak identity) actor; SSH target was not the scanned host.
    add(3300, "vertical", "198.51.100.77", "10.40.0.95", 40200)
    for i in range(25):
        add(3320 + i * 5, "ssh", "198.51.100.77", "10.40.0.96", 43300 + i)

    # N: horizontal scan and a beacon from the same host, separated by more than
    # the rule's 2 h window (the beacon falls in a later beacon window).
    for i in range(30):
        add(5000 + i * 0.01, "syn", "10.40.0.45", f"10.40.1.{i + 1}", 41000 + i, 445)
    for i in range(12):
        add(12_600 + i * 60 + JITTER[i], "beacon", "10.40.0.45", "203.0.113.45", 44300 + i, 400 + i)

    # N: benign host.
    for i in range(10):
        add(15 + i, "session", "10.40.0.20", f"10.40.2.{i + 1}", 42000 + i)
    for i in range(10):
        add(30 + i, "lookup", "10.40.0.20", 50000 + i, f"intranet{i}.example-lab.test")
    return sorted(ev, key=lambda e: (e[0], e[1]))


def build_packets() -> list[tuple[float, bytes]]:
    cap = _Capture()
    cap.t = T0
    blob = hashlib.sha256(b"agnobet-2c-upload").digest() * (MSS // 32 + 1)
    chunk = blob[:MSS]
    for t, _seq, kind, a in _schedule():
        cap.t = max(cap.t, T0 + t)
        if kind == "vertical":
            _vertical(cap, str(a[0]), str(a[1]), int(str(a[2])))
        elif kind == "ssh":
            _ssh(cap, str(a[0]), str(a[1]), int(str(a[2])))
        elif kind == "beacon":
            cap.tcp_session(
                str(a[0]), int(str(a[2])), str(a[1]), 8080, _http_checkin(int(str(a[3])))
            )
        elif kind == "tunnel":
            i = int(str(a[2]))
            raw = hashlib.sha256(f"agnobet-2c-tunnel-{i}".encode()).digest()[:20]
            label = base64.b32encode(raw).decode().lower().rstrip("=")
            txt = bytes([16]) + hashlib.md5(raw, usedforsecurity=False).hexdigest()[:16].encode()
            name = f"{label}.{i:03d}.t.tunnel2c-lab.test"
            _lookup(cap, str(a[0]), int(str(a[1])), DNS_SERVER, 0x3000 + i, name, 16, 0, txt)
        elif kind == "upload":
            up = [("c", chunk)] * (UPLOAD_BYTES // MSS) + [("s", b"OK\n")]
            cap.tcp_session(str(a[0]), int(str(a[2])), str(a[1]), 9443, up)
        elif kind == "dga":
            sport = int(str(a[1]))
            answer = a[3]
            if answer is None:
                _lookup(cap, str(a[0]), sport, DNS_SERVER, sport & 0xFFFF, str(a[2]), 1, 3, None)
            else:
                rdata = _ip_bytes(str(answer))
                _lookup(cap, str(a[0]), sport, DNS_SERVER, sport & 0xFFFF, str(a[2]), 1, 0, rdata)
        elif kind == "syn":
            _tcp(cap, str(a[0]), int(str(a[2])), str(a[1]), int(str(a[3])), 2000, 0, SYN)
        elif kind == "session":
            cap.tcp_session(
                str(a[0]),
                int(str(a[2])),
                str(a[1]),
                443,
                [("c", b"\x16\x03\x01" + bytes(40)), ("s", b"\x16\x03\x03" + bytes(60))],
            )
        elif kind == "lookup":
            sport = int(str(a[1]))
            _lookup(
                cap, str(a[0]), sport, DNS_SERVER, sport, str(a[2]), 1, 0, _ip_bytes("10.40.0.81")
            )
    return cap.packets


def write_scenario(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(render_pcap(build_packets()))
    return path
