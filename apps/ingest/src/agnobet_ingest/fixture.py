"""Deterministic, synthetic lab PCAP fixture.

Generates a tiny classic-pcap capture from scratch (no third-party code, no
captured traffic). Every byte is derived from constants below, so the file and
its SHA-256 are identical on every machine. Addresses are private (RFC 1918)
and unique-local IPv6 (RFC 4193); names use the reserved ``.test`` TLD.

Contents (all harmless):

1. DNS A query/response over IPv4/UDP for ``fixture.agnobet.test``.
2. HTTP/1.1 GET ``/agnobet-fixture-canary`` over IPv4/TCP (full handshake,
   response, FIN teardown). The URI matches the local, harmless test rule
   ``sensors/suricata/rules/agnobet-fixture.rules`` (sid 9000001).
3. TLS 1.2 ClientHello (SNI ``tls.agnobet.test``) + ServerHello over TCP.
4. SSH version-banner exchange over TCP.
5. DNS AAAA query/response over IPv6/UDP.
6. ICMP echo request/reply over IPv4.

This traffic is *synthetic*: analyse it with classification ``lab_fixture``.
"""

from __future__ import annotations

import ipaddress
import struct
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

BASE_TS = datetime(2026, 1, 15, 10, 0, 0, tzinfo=UTC).timestamp()

CLIENT_MAC = bytes.fromhex("020000000a10")
SERVER_MAC = bytes.fromhex("020000000a01")

CLIENT4 = "10.20.0.10"
DNS4 = "10.20.0.53"
WEB4 = "10.20.0.80"
TLS4 = "10.20.0.43"
SSH4 = "10.20.0.22"
CLIENT6 = "fd00:20::10"
DNS6 = "fd00:20::53"

CANARY_PATH = "/agnobet-fixture-canary"


def _csum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\x00"
    total: int = sum(struct.unpack(f"!{len(data) // 2}H", data))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return ~total & 0xFFFF


def _ip_bytes(addr: str) -> bytes:
    return ipaddress.ip_address(addr).packed


def _l3(src: str, dst: str, proto: int, l4: bytes, ident: int) -> tuple[bytes, int]:
    """Return (ip packet with ``l4`` payload, ethertype). ``l4`` must already
    contain a correct checksum."""
    if ipaddress.ip_address(src).version == 4:
        header = struct.pack(
            "!BBHHHBBH4s4s",
            0x45, 0, 20 + len(l4), ident & 0xFFFF, 0x4000, 64, proto, 0,
            _ip_bytes(src), _ip_bytes(dst),
        )  # fmt: skip
        header = header[:10] + struct.pack("!H", _csum(header)) + header[12:]
        return header + l4, 0x0800
    header = struct.pack(
        "!IHBB16s16s", 0x60000000, len(l4), proto, 64, _ip_bytes(src), _ip_bytes(dst)
    )
    return header + l4, 0x86DD


def _pseudo(src: str, dst: str, proto: int, length: int) -> bytes:
    if ipaddress.ip_address(src).version == 4:
        return _ip_bytes(src) + _ip_bytes(dst) + struct.pack("!BBH", 0, proto, length)
    return _ip_bytes(src) + _ip_bytes(dst) + struct.pack("!IxxxB", length, proto)


def _with_l4_checksum(src: str, dst: str, proto: int, seg: bytes, offset: int) -> bytes:
    csum = _csum(_pseudo(src, dst, proto, len(seg)) + seg)
    if proto == 17 and csum == 0:
        csum = 0xFFFF
    return seg[:offset] + struct.pack("!H", csum) + seg[offset + 2 :]


@dataclass
class _Capture:
    packets: list[tuple[float, bytes]] = field(default_factory=list)
    t: float = BASE_TS
    ident: int = 1000

    def emit(self, src: str, dst: str, proto: int, l4: bytes, gap: float = 0.002) -> None:
        self.t += gap
        self.ident += 1
        ip, ethertype = _l3(src, dst, proto, l4, self.ident)
        from_client = src in (CLIENT4, CLIENT6)
        eth_src, eth_dst = (CLIENT_MAC, SERVER_MAC) if from_client else (SERVER_MAC, CLIENT_MAC)
        self.packets.append((self.t, eth_dst + eth_src + struct.pack("!H", ethertype) + ip))

    def udp(self, src: str, sport: int, dst: str, dport: int, payload: bytes) -> None:
        seg = struct.pack("!HHHH", sport, dport, 8 + len(payload), 0) + payload
        self.emit(src, dst, 17, _with_l4_checksum(src, dst, 17, seg, 6))

    def icmp_echo(self, src: str, dst: str, kind: int, ident: int, seq: int) -> None:
        body = struct.pack("!BBHHH", kind, 0, 0, ident, seq) + b"agnobet-fixture-ping"
        body = body[:2] + struct.pack("!H", _csum(body)) + body[4:]
        self.emit(src, dst, 1, body)

    def tcp_session(
        self,
        client: str,
        cport: int,
        server: str,
        sport: int,
        exchanges: list[tuple[str, bytes]],
    ) -> None:
        """Full handshake, data exchange (``("c"|"s", payload)``), FIN teardown."""
        cseq, sseq = 0x1000_0000 + cport, 0x2000_0000 + sport

        def seg(
            src: str, dst: str, sp: int, dp: int, seq: int, ack: int, flags: int, data: bytes
        ) -> None:
            hdr = struct.pack("!HHIIBBHHH", sp, dp, seq, ack, 5 << 4, flags, 65535, 0, 0)
            self.emit(src, dst, 6, _with_l4_checksum(src, dst, 6, hdr + data, 16))

        syn, ack_f, psh, fin = 0x02, 0x10, 0x08, 0x01
        seg(client, server, cport, sport, cseq, 0, syn, b"")
        seg(server, client, sport, cport, sseq, cseq + 1, syn | ack_f, b"")
        cseq += 1
        sseq += 1
        seg(client, server, cport, sport, cseq, sseq, ack_f, b"")
        for who, data in exchanges:
            if who == "c":
                seg(client, server, cport, sport, cseq, sseq, psh | ack_f, data)
                cseq += len(data)
                seg(server, client, sport, cport, sseq, cseq, ack_f, b"")
            else:
                seg(server, client, sport, cport, sseq, cseq, psh | ack_f, data)
                sseq += len(data)
                seg(client, server, cport, sport, cseq, sseq, ack_f, b"")
        seg(client, server, cport, sport, cseq, sseq, fin | ack_f, b"")
        seg(server, client, sport, cport, sseq, cseq + 1, fin | ack_f, b"")
        seg(client, server, cport, sport, cseq + 1, sseq + 1, ack_f, b"")


def _dns_name(name: str) -> bytes:
    return b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\x00"


def _dns(txid: int, name: str, qtype: int, answer: bytes | None) -> bytes:
    flags = 0x8180 if answer is not None else 0x0100
    msg = struct.pack("!HHHHHH", txid, flags, 1, 1 if answer is not None else 0, 0, 0)
    msg += _dns_name(name) + struct.pack("!HH", qtype, 1)
    if answer is not None:
        msg += b"\xc0\x0c" + struct.pack("!HHIH", qtype, 1, 300, len(answer)) + answer
    return msg


def _tls_client_hello(sni: str) -> bytes:
    host = sni.encode()
    sni_ext = struct.pack("!HHHBH", 0, len(host) + 5, len(host) + 3, 0, len(host)) + host
    body = (
        b"\x03\x03" + bytes(range(32)) + b"\x00"
        + struct.pack("!H", 4) + b"\xc0\x2f\xc0\x30" + b"\x01\x00"
        + struct.pack("!H", len(sni_ext)) + sni_ext
    )  # fmt: skip
    hs = b"\x01" + len(body).to_bytes(3, "big") + body
    return b"\x16\x03\x01" + struct.pack("!H", len(hs)) + hs


def _tls_server_hello() -> bytes:
    body = b"\x03\x03" + bytes(range(32, 64)) + b"\x00" + b"\xc0\x2f" + b"\x00"
    hs = b"\x02" + len(body).to_bytes(3, "big") + body
    return b"\x16\x03\x03" + struct.pack("!H", len(hs)) + hs


def build_packets() -> list[tuple[float, bytes]]:
    cap = _Capture()

    cap.udp(CLIENT4, 53001, DNS4, 53, _dns(0x1A2B, "fixture.agnobet.test", 1, None))
    cap.udp(DNS4, 53, CLIENT4, 53001, _dns(0x1A2B, "fixture.agnobet.test", 1, _ip_bytes(WEB4)))

    http_req = (
        f"GET {CANARY_PATH} HTTP/1.1\r\nHost: fixture.agnobet.test\r\n"
        "User-Agent: AgNobet-Fixture/1.0\r\nAccept: */*\r\n\r\n"
    ).encode()
    body = b"agnobet fixture response\n"
    http_resp = (
        b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: "
        + str(len(body)).encode()
        + b"\r\nConnection: close\r\n\r\n"
        + body
    )
    cap.t += 0.05
    cap.tcp_session(CLIENT4, 41000, WEB4, 80, [("c", http_req), ("s", http_resp)])

    cap.t += 0.05
    cap.tcp_session(
        CLIENT4, 41001, TLS4, 443,
        [("c", _tls_client_hello("tls.agnobet.test")), ("s", _tls_server_hello())],
    )  # fmt: skip

    cap.t += 0.05
    cap.tcp_session(
        CLIENT4, 41002, SSH4, 22,
        [("s", b"SSH-2.0-OpenSSH_9.6\r\n"), ("c", b"SSH-2.0-AgNobetFixture_1.0\r\n")],
    )  # fmt: skip

    cap.t += 0.05
    cap.udp(CLIENT6, 53002, DNS6, 53, _dns(0x3C4D, "v6.agnobet.test", 28, None))
    cap.udp(DNS6, 53, CLIENT6, 53002, _dns(0x3C4D, "v6.agnobet.test", 28, _ip_bytes(DNS6)))

    cap.t += 0.05
    cap.icmp_echo(CLIENT4, DNS4, 8, 0x77, 1)
    cap.icmp_echo(DNS4, CLIENT4, 0, 0x77, 1)
    return cap.packets


def render_pcap(packets: list[tuple[float, bytes]]) -> bytes:
    out = bytearray(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))
    for ts, frame in packets:
        sec = int(ts)
        usec = round((ts - sec) * 1_000_000)
        out += struct.pack("<IIII", sec, usec, len(frame), len(frame)) + frame
    return bytes(out)


def write_fixture(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(render_pcap(build_packets()))
    return path
