"""Defensive PCAP / PCAPNG validation.

The file is parsed structurally (headers and record/block boundaries) *before*
any engine sees it. Nothing here interprets packet contents.
"""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

PCAP_MAGICS = {
    b"\xd4\xc3\xb2\xa1": ("<", "usec"),
    b"\xa1\xb2\xc3\xd4": (">", "usec"),
    b"\x4d\x3c\xb2\xa1": ("<", "nsec"),
    b"\xa1\xb2\x3c\x4d": (">", "nsec"),
}
PCAPNG_SHB = b"\x0a\x0d\x0d\x0a"
PCAPNG_PACKET_BLOCKS = {0x00000006, 0x00000003, 0x00000002}  # EPB, SPB, obsolete PB
MAX_RECORD = 256 * 1024


class PcapFormat(StrEnum):
    PCAP = "pcap"
    PCAPNG = "pcapng"


class PcapRejected(Exception):
    """The input is not an acceptable capture. ``code`` is a stable reason id."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class PcapInfo:
    path: Path
    format: PcapFormat
    size_bytes: int
    sha256: str
    packet_count: int


def _parse_pcap(data: bytes) -> int:
    if len(data) < 24:
        raise PcapRejected("truncated_header", "pcap global header is truncated")
    endian, _ = PCAP_MAGICS[data[:4]]
    major, _minor = struct.unpack(f"{endian}HH", data[4:8])
    if major != 2:
        raise PcapRejected("unsupported_version", "unsupported pcap major version")
    snaplen, linktype = struct.unpack(f"{endian}II", data[16:24])
    if snaplen == 0 or snaplen > MAX_RECORD:
        raise PcapRejected("invalid_snaplen", "pcap snaplen is invalid")
    if linktype > 0xFFFF:
        raise PcapRejected("invalid_linktype", "pcap linktype is invalid")
    offset, count = 24, 0
    while offset < len(data):
        if offset + 16 > len(data):
            raise PcapRejected("truncated_record", "pcap record header is truncated")
        _sec, _frac, incl, orig = struct.unpack(f"{endian}IIII", data[offset : offset + 16])
        if incl > snaplen or incl > MAX_RECORD or (orig != 0 and incl > orig):
            raise PcapRejected("invalid_record_length", "pcap record length is inconsistent")
        offset += 16 + incl
        if offset > len(data):
            raise PcapRejected("truncated_record", "pcap record data is truncated")
        count += 1
    return count


def _parse_pcapng(data: bytes) -> int:
    offset, count, endian = 0, 0, "<"
    seen_shb = False
    while offset < len(data):
        if offset + 12 > len(data):
            raise PcapRejected("truncated_block", "pcapng block header is truncated")
        if data[offset : offset + 4] == PCAPNG_SHB:
            bom = data[offset + 8 : offset + 12]
            if bom == b"\x4d\x3c\x2b\x1a":
                endian = "<"
            elif bom == b"\x1a\x2b\x3c\x4d":
                endian = ">"
            else:
                raise PcapRejected("invalid_byte_order", "pcapng byte-order magic is invalid")
            seen_shb = True
        elif not seen_shb:
            raise PcapRejected("missing_section_header", "pcapng must start with a SHB")
        btype, blen = struct.unpack(f"{endian}II", data[offset : offset + 8])
        if blen < 12 or blen % 4 or offset + blen > len(data) or blen > 16 * 1024 * 1024:
            raise PcapRejected("invalid_block_length", "pcapng block length is invalid")
        (trailer,) = struct.unpack(f"{endian}I", data[offset + blen - 4 : offset + blen])
        if trailer != blen:
            raise PcapRejected("invalid_block_length", "pcapng block trailer mismatch")
        if btype in PCAPNG_PACKET_BLOCKS:
            count += 1
        offset += blen
    return count


def validate_pcap(path: Path, *, max_bytes: int) -> PcapInfo:
    """Validate ``path`` and return its metadata, or raise :class:`PcapRejected`."""
    try:
        resolved = path.resolve(strict=True)
    except (FileNotFoundError, OSError) as exc:
        raise PcapRejected("not_found", "input file does not exist") from exc
    if path.is_symlink():
        raise PcapRejected("symlink", "symbolic links are not accepted as input")
    if not resolved.is_file():
        raise PcapRejected("not_a_file", "input is not a regular file")
    size = resolved.stat().st_size
    if size == 0:
        raise PcapRejected("empty", "input file is empty")
    if size > max_bytes:
        raise PcapRejected("too_large", f"input exceeds the {max_bytes}-byte limit")

    data = resolved.read_bytes()
    magic = data[:4]
    if magic in PCAP_MAGICS:
        fmt, packets = PcapFormat.PCAP, _parse_pcap(data)
    elif magic == PCAPNG_SHB:
        fmt, packets = PcapFormat.PCAPNG, _parse_pcapng(data)
    else:
        raise PcapRejected("not_a_capture", "input is not a pcap or pcapng file")
    if packets == 0:
        raise PcapRejected("no_packets", "capture contains no packets")
    return PcapInfo(
        path=resolved,
        format=fmt,
        size_bytes=size,
        sha256=hashlib.sha256(data).hexdigest(),
        packet_count=packets,
    )
