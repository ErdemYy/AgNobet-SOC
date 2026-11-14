"""PCAP / PCAPNG structural validation (unit tests, no engines)."""

from __future__ import annotations

import hashlib
import struct
from pathlib import Path

import pytest

from agnobet_ingest.fixture import build_packets, render_pcap, write_fixture
from agnobet_ingest.pcap import PcapFormat, PcapRejected, validate_pcap

LIMIT = 1024 * 1024


def _write(tmp_path: Path, data: bytes, name: str = "c.pcap") -> Path:
    p = tmp_path / name
    p.write_bytes(data)
    return p


def _code(path: Path, max_bytes: int = LIMIT) -> str:
    with pytest.raises(PcapRejected) as exc:
        validate_pcap(path, max_bytes=max_bytes)
    return exc.value.code


def _pcapng(packets: int = 1, big_endian: bool = False) -> bytes:
    e = ">" if big_endian else "<"
    bom = struct.pack(f"{e}I", 0x1A2B3C4D)
    shb_body = bom + struct.pack(f"{e}HHq", 1, 0, -1)
    shb = struct.pack(f"{e}II", 0x0A0D0D0A, 12 + len(shb_body)) + shb_body
    shb += struct.pack(f"{e}I", 12 + len(shb_body))
    idb_body = struct.pack(f"{e}HHI", 1, 0, 65535)
    idb = struct.pack(f"{e}II", 1, 12 + len(idb_body)) + idb_body
    idb += struct.pack(f"{e}I", 12 + len(idb_body))
    frame = build_packets()[0][1]
    pad = (-len(frame)) % 4
    epb_body = struct.pack(f"{e}IIIII", 0, 0, 0, len(frame), len(frame)) + frame + b"\0" * pad
    epb = struct.pack(f"{e}II", 6, 12 + len(epb_body)) + epb_body
    epb += struct.pack(f"{e}I", 12 + len(epb_body))
    return shb + idb + epb * packets


def test_valid_fixture_pcap(tmp_path: Path) -> None:
    path = write_fixture(tmp_path / "fx.pcap")
    info = validate_pcap(path, max_bytes=LIMIT)
    assert info.format is PcapFormat.PCAP
    assert info.packet_count == len(build_packets()) == 36
    assert info.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert info.size_bytes == path.stat().st_size


@pytest.mark.parametrize("big_endian", [False, True])
def test_valid_pcapng(tmp_path: Path, big_endian: bool) -> None:
    info = validate_pcap(_write(tmp_path, _pcapng(3, big_endian), "c.pcapng"), max_bytes=LIMIT)
    assert info.format is PcapFormat.PCAPNG
    assert info.packet_count == 3


def test_empty_file(tmp_path: Path) -> None:
    assert _code(_write(tmp_path, b"")) == "empty"


def test_missing_file(tmp_path: Path) -> None:
    assert _code(tmp_path / "nope.pcap") == "not_found"


def test_directory_rejected(tmp_path: Path) -> None:
    (tmp_path / "dir.pcap").mkdir()
    assert _code(tmp_path / "dir.pcap") == "not_a_file"


@pytest.mark.parametrize(
    "data",
    [b"GIF89a" + b"\0" * 40, b"\x7fELF" + b"\0" * 40, b"PK\x03\x04" + b"\0" * 40],
    ids=["gif", "elf", "zip"],
)
def test_invalid_magic(tmp_path: Path, data: bytes) -> None:
    assert _code(_write(tmp_path, data)) == "not_a_capture"


def test_truncated_global_header(tmp_path: Path) -> None:
    assert _code(_write(tmp_path, render_pcap([])[:10])) == "truncated_header"


def test_header_only_has_no_packets(tmp_path: Path) -> None:
    assert _code(_write(tmp_path, render_pcap([]))) == "no_packets"


def test_truncated_record_data(tmp_path: Path) -> None:
    data = render_pcap(build_packets())
    assert _code(_write(tmp_path, data[:-7])) == "truncated_record"


def test_truncated_record_header(tmp_path: Path) -> None:
    data = render_pcap(build_packets()[:1])
    assert _code(_write(tmp_path, data + b"\0" * 5)) == "truncated_record"


def test_inconsistent_record_length(tmp_path: Path) -> None:
    data = bytearray(render_pcap(build_packets()[:1]))
    struct.pack_into("<I", data, 24 + 8, 70000)  # incl_len > snaplen
    assert _code(_write(tmp_path, bytes(data))) == "invalid_record_length"


def test_unsupported_version(tmp_path: Path) -> None:
    data = bytearray(render_pcap(build_packets()[:1]))
    struct.pack_into("<H", data, 4, 3)
    assert _code(_write(tmp_path, bytes(data))) == "unsupported_version"


def test_invalid_snaplen(tmp_path: Path) -> None:
    data = bytearray(render_pcap(build_packets()[:1]))
    struct.pack_into("<I", data, 16, 0)
    assert _code(_write(tmp_path, bytes(data))) == "invalid_snaplen"


def test_too_large(tmp_path: Path) -> None:
    path = write_fixture(tmp_path / "fx.pcap")
    assert _code(path, max_bytes=path.stat().st_size - 1) == "too_large"


def test_pcapng_block_trailer_mismatch(tmp_path: Path) -> None:
    data = bytearray(_pcapng(1))
    struct.pack_into("<I", data, len(data) - 4, 999)
    assert _code(_write(tmp_path, bytes(data), "c.pcapng")) == "invalid_block_length"


def test_pcapng_truncated(tmp_path: Path) -> None:
    assert _code(_write(tmp_path, _pcapng(1)[:-9], "c.pcapng")) == "invalid_block_length"


def test_pcapng_bad_byte_order(tmp_path: Path) -> None:
    data = bytearray(_pcapng(1))
    data[8:12] = b"\0\0\0\0"
    assert _code(_write(tmp_path, bytes(data), "c.pcapng")) == "invalid_byte_order"


def test_symlink_rejected(tmp_path: Path) -> None:
    target = write_fixture(tmp_path / "fx.pcap")
    link = tmp_path / "link.pcap"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("symlink creation not permitted on this host")
    assert _code(link) == "symlink"


def test_path_with_shell_metacharacters_is_just_a_path(tmp_path: Path) -> None:
    """Unsafe-looking names are data, not commands: validation reads the file
    by path and the engine only ever sees the fixed name ``capture.pcap``."""
    path = write_fixture(tmp_path / "a;rm -rf $(x) `y` &.pcap")
    assert validate_pcap(path, max_bytes=LIMIT).packet_count == 36


def test_fixture_is_deterministic(tmp_path: Path) -> None:
    a = write_fixture(tmp_path / "a.pcap").read_bytes()
    b = write_fixture(tmp_path / "b.pcap").read_bytes()
    assert a == b
    assert (
        hashlib.sha256(a).hexdigest()
        == "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c"
    )
