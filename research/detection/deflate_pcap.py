"""DETECT-01B. Read-only, bounded inflation of raw ZIP members (method 8) holding one pcap.

The CSE-CIC-IDS2018 members under ``abc-botnet-ddos-20261207`` were cut from the publisher's
``pcap.zip`` by byte range and kept as raw DEFLATE (no zlib or gzip header). This reader opens the
file read-only, inflates in fixed chunks, never writes a byte to disk and keeps at most
``chunk + max_output`` bytes of compressed and inflated data in memory. CRC-32 and the inflated size
from the download manifest are checked when the stream ends. A mismatch, trailing data or a
truncated member raises; a partial read never certifies integrity.
"""

import io
import json
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CHUNK = 1 << 20
MAX_OUTPUT = 1 << 22


class IntegrityError(ValueError):
    pass


class RawInflate(io.RawIOBase):
    """``readinto`` over a raw DEFLATE file. Wrap in ``io.BufferedReader`` for small reads."""

    def __init__(
        self,
        path: Path,
        *,
        expected_crc32: int | None = None,
        expected_size: int | None = None,
        chunk: int = CHUNK,
        max_output: int = MAX_OUTPUT,
    ) -> None:
        super().__init__()
        if chunk <= 0 or max_output <= 0:
            raise ValueError("invalid budget")
        self._file = Path(path).open("rb")  # noqa: SIM115 - closed in close()
        self._inflate = zlib.decompressobj(-15)
        self._pending = b""
        self._out = b""
        self._chunk = chunk
        self._max = max_output
        self.crc32 = 0
        self.produced = 0
        self.consumed = 0
        self.finished = False
        self.expected_crc32 = expected_crc32
        self.expected_size = expected_size

    def readable(self) -> bool:
        return True

    def _fill(self) -> None:
        while not self._out and not self.finished:
            at_end = False
            if not self._pending:
                self._pending = self._file.read(self._chunk)
                self.consumed += len(self._pending)
                at_end = not self._pending
            # An empty input still flushes output zlib held back under the max_length bound.
            data = self._inflate.decompress(self._pending, self._max)
            self._pending = self._inflate.unconsumed_tail
            if at_end and not data and not self._inflate.eof:
                raise IntegrityError("truncated_deflate_member")
            if self._inflate.eof:
                if self._inflate.unused_data or self._pending or self._file.read(1):
                    raise IntegrityError("trailing_data_after_member")
                self.finished = True
            if data:
                self.crc32 = zlib.crc32(data, self.crc32)
                self.produced += len(data)
                if self.expected_size is not None and self.produced > self.expected_size:
                    raise IntegrityError("inflated_size_exceeds_manifest")
                self._out = data
            if self.finished:
                self._check()

    def _check(self) -> None:
        if self.expected_size is not None and self.produced != self.expected_size:
            raise IntegrityError("inflated_size_mismatch")
        if self.expected_crc32 is not None and self.crc32 != self.expected_crc32:
            raise IntegrityError("crc32_mismatch")

    def readinto(self, buffer: Any) -> int:
        view = memoryview(buffer).cast("B")
        self._fill()
        if not self._out:
            return 0
        n = min(len(view), len(self._out))
        view[:n] = self._out[:n]
        self._out = self._out[n:]
        return n

    def close(self) -> None:
        self._file.close()
        super().close()


def open_member(path: Path, entry: dict[str, Any] | None = None) -> io.BufferedReader:
    """Buffered read-only stream. ``entry`` is the manifest row giving crc32 and uncomp_bytes."""
    raw = RawInflate(
        path,
        expected_crc32=None if entry is None else int(entry["crc32"]),
        expected_size=None if entry is None else int(entry["uncomp_bytes"]),
    )
    return io.BufferedReader(raw, buffer_size=1 << 16)


@dataclass(frozen=True)
class MemberCheck:
    name: str
    compressed_bytes: int
    inflated_bytes: int
    crc32_ok: bool
    size_ok: bool


def verify_member(path: Path, entry: dict[str, Any]) -> MemberCheck:
    """Inflate the whole member in memory-bounded chunks, write nothing, compare with manifest."""
    raw = RawInflate(path)
    try:
        buf = bytearray(1 << 20)
        while raw.readinto(buf):
            pass
    finally:
        raw.close()
    return MemberCheck(
        name=Path(path).name,
        compressed_bytes=raw.consumed,
        inflated_bytes=raw.produced,
        crc32_ok=raw.crc32 == int(entry["crc32"]),
        size_ok=raw.produced == int(entry["uncomp_bytes"]),
    )


def manifest_entries(manifest: Path) -> Iterator[tuple[str, dict[str, Any]]]:
    """Rows of the local download manifest that describe ZIP members kept as raw DEFLATE."""
    data = json.loads(Path(manifest).read_text(encoding="utf-8"))
    for group in ("paket_b", "paket_c"):
        for entry in data.get(group, []):
            if entry.get("method") == 8:
                yield group, entry
