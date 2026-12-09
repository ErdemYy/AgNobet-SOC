"""Deterministic packet and pcap builders for live IDS tests. Writes bytes only; never sends packets."""

import ipaddress
import struct

SYN, ACK, PSH, RST, FIN = 0x02, 0x10, 0x08, 0x04, 0x01


def frame(src, dst, sport, dport, *, flags=SYN, payload=b"", proto=6):
    src_b, dst_b = ipaddress.ip_address(src).packed, ipaddress.ip_address(dst).packed
    if proto == 6:
        l4 = struct.pack("!HHIIBBHHH", sport, dport, 1, 0, 5 << 4, flags, 65535, 0, 0) + payload
    else:
        l4 = struct.pack("!HHHH", sport, dport, 8 + len(payload), 0) + payload
    total = 20 + len(l4)
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, total, 1, 0, 64, proto, 0, src_b, dst_b)
    return b"\x02" * 6 + b"\x04" * 6 + b"\x08\x00" + ip + l4


def dns_query(txid, name, qtype=1, *, response=False, rcode=0):
    flags = (0x8180 | rcode) if response else 0x0100
    body = b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\x00"
    return struct.pack("!HHHHHH", txid, flags, 1, 0, 0, 0) + body + struct.pack("!HH", qtype, 1)


def pcap_bytes(records):
    """records: iterable of (timestamp, frame bytes)."""
    out = [struct.pack("<IHHiIII", 0xa1b2c3d4, 2, 4, 0, 0, 65535, 1)]
    for stamp, data in records:
        sec = int(stamp)
        usec = int(round((stamp - sec) * 1_000_000))
        out.append(struct.pack("<IIII", sec, usec, len(data), len(data)) + data)
    return b"".join(out)


def records(rows):
    """pcap-style (stamp, wire, frame) tuples for direct pipeline feeding."""
    return [(stamp, len(data), data) for stamp, data in rows]


def vertical_scan(src="10.9.0.66", dst="10.9.0.80", start=1_700_000_000.0, ports=range(1000, 1040), spacing=0.01):
    rows = []
    for i, port in enumerate(ports):
        t = start + i * spacing
        rows.append((t, frame(src, dst, 40000 + i, port, flags=SYN)))
        rows.append((t + 0.001, frame(dst, src, port, 40000 + i, flags=RST | ACK)))
    return rows


def web_sessions(src="10.9.0.20", start=1_700_000_100.0, hosts=30, port=443):
    rows = []
    for i in range(hosts):
        t = start + i * 0.05
        dst = f"10.9.2.{i + 1}"
        rows += [(t, frame(src, dst, 42000 + i, port, flags=SYN)),
                 (t + 0.001, frame(dst, src, port, 42000 + i, flags=SYN | ACK)),
                 (t + 0.002, frame(src, dst, 42000 + i, port, flags=ACK | PSH, payload=b"\x16\x03\x01" + bytes(40))),
                 (t + 0.003, frame(dst, src, port, 42000 + i, flags=ACK | PSH, payload=b"\x16\x03\x03" + bytes(60)))]
    return rows
