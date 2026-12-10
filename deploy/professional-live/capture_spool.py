"""Consumer side of the single capture pipeline (Phase 4A design, offline only).

Live capture is NOT implemented here and needs separate explicit approval. A future dumpcap producer
(Npcap, one validated adapter, ring buffer) would write `chunk-<seq>.pcap` and, only after the file is closed,
an atomic `chunk-<seq>.pcap.done` marker holding `{"sha256", "bytes", "seq"}`. This module only consumes such a
spool: a chunk without a marker is still being written and is never read; a chunk whose hash or size differs from
its marker is quarantined, never analysed. Each verified chunk goes once to both engines through
`ids_engines.analyze_offline`, which deduplicates by PCAP SHA-256 and engine versions, and the spool is kept
inside a byte quota by deleting the oldest already-analysed chunks first.

Phase 4A tests feed it the offline lab fixture only; no packets are captured and no adapter is opened.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

CHUNK_RE = re.compile(r"^chunk-(\d{6})\.pcap$")
MARKER_SUFFIX = ".done"
ANALYSED_SUFFIX = ".analysed"
QUARANTINE = "quarantine"


@dataclass(frozen=True)
class Chunk:
    seq: int
    path: Path
    sha256: str
    size: int


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _quarantine(spool: Path, pcap: Path, reason: str) -> None:
    qdir = spool / QUARANTINE
    qdir.mkdir(exist_ok=True)
    for p in (pcap, pcap.with_name(pcap.name + MARKER_SUFFIX)):
        if p.exists():
            p.replace(qdir / p.name)
    (qdir / (pcap.name + ".reason")).write_text(reason, encoding="utf-8")


def ready_chunks(spool: Path) -> list[Chunk]:
    """Closed, hash-verified, not yet analysed chunks in sequence order."""
    out: list[Chunk] = []
    for pcap in sorted(spool.iterdir()):
        m = CHUNK_RE.match(pcap.name)
        marker = pcap.with_name(pcap.name + MARKER_SUFFIX)
        if not m or not pcap.is_file() or pcap.is_symlink() or not marker.is_file():
            continue  # still being written (no marker) or not a chunk at all
        if pcap.with_name(pcap.name + ANALYSED_SUFFIX).exists():
            continue
        try:
            meta = json.loads(marker.read_text(encoding="utf-8"))
            want_sha, want_size, want_seq = str(meta["sha256"]), int(meta["bytes"]), int(meta["seq"])
        except (OSError, ValueError, KeyError, TypeError):
            _quarantine(spool, pcap, "marker_invalid")
            continue
        size = pcap.stat().st_size
        if want_seq != int(m.group(1)) or size != want_size or _sha256(pcap) != want_sha:
            _quarantine(spool, pcap, "integrity_mismatch")
            continue
        out.append(Chunk(int(m.group(1)), pcap, want_sha, size))
    return out


def distribute(spool: Path, runs_dir: Path, analyze, *, origin: str, classification: str) -> list[dict]:
    """Send each ready chunk once to both engines. One engine failing does not stop the other or the spool."""
    results = []
    for chunk in ready_chunks(spool):
        try:
            res = analyze(chunk.path, runs_dir, origin=origin, classification=classification,
                          display_name=chunk.path.name)
        except Exception as exc:  # noqa: BLE001 - the chunk stays for a retry; the error is reported
            results.append({"seq": chunk.seq, "status": "failed", "error_code": getattr(exc, "code", type(exc).__name__)})
            continue
        chunk.path.with_name(chunk.path.name + ANALYSED_SUFFIX).write_text(res["run_id"], encoding="utf-8")
        results.append({"seq": chunk.seq, "status": "duplicate" if res.get("duplicate") else "analysed",
                        "run_id": res["run_id"], "engines": res.get("engines", {})})
    return results


def enforce_quota(spool: Path, max_bytes: int) -> list[str]:
    """Delete the oldest analysed chunks until the spool fits; never an unanalysed or in-progress chunk."""
    chunks = sorted(p for p in spool.iterdir() if CHUNK_RE.match(p.name))
    total = sum(p.stat().st_size for p in chunks)
    removed = []
    for pcap in chunks:
        if total <= max_bytes:
            break
        if not pcap.with_name(pcap.name + ANALYSED_SUFFIX).exists():
            continue
        size = pcap.stat().st_size
        for suffix in ("", MARKER_SUFFIX, ANALYSED_SUFFIX):
            pcap.with_name(pcap.name + suffix).unlink(missing_ok=True)
        total -= size
        removed.append(pcap.name)
    return removed
