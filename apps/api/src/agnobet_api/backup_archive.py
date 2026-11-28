"""Bounded authenticated backup envelope. No plaintext files or key persistence.

Logical PostgreSQL dumps are supplied by the operator, never an HTTP route.
This format does not implement WAL, PITR, key escrow or off-host storage.
"""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from collections.abc import Mapping
from pathlib import PurePosixPath

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"AGNOBET-BACKUP/1\x00"
MAX_ARCHIVE_BYTES = 256 * 1024 * 1024


class BackupRejected(ValueError):
    pass


def verify_restore_requirements(
    files: Mapping[str, bytes],
    metadata: Mapping[str, object],
    *,
    expected_migration: str,
    evidence_hashes: Mapping[str, str],
) -> None:
    """Fail before creating a restore database if schema/source requirements differ."""
    if metadata.get("migration") != expected_migration or "database.dump" not in files:
        raise BackupRejected("restore_migration_incompatible")
    for name, expected in evidence_hashes.items():
        if (
            not _name(name)
            or name not in files
            or hashlib.sha256(files[name]).hexdigest() != expected
        ):
            raise BackupRejected("restore_evidence_missing_or_changed")


def _name(name: str) -> bool:
    path = PurePosixPath(name)
    return (
        bool(name)
        and not path.is_absolute()
        and ".." not in path.parts
        and "\\" not in name
        and ":" not in name
        and str(path) == name
    )


def seal_backup(files: Mapping[str, bytes], manifest: Mapping[str, object], key: bytes) -> bytes:
    if len(key) != 32 or not files or any(not _name(name) for name in files):
        raise BackupRejected("backup_input_rejected")
    if sum(len(value) for value in files.values()) > MAX_ARCHIVE_BYTES - 1024 * 1024:
        raise BackupRejected("backup_size_limit")
    if "manifest.json" in files:
        raise BackupRejected("reserved_backup_name")
    metadata = {
        "version": "backup-manifest/1",
        "metadata": dict(manifest),
        "files": {
            name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            for name, raw in sorted(files.items())
        },
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("manifest.json", json.dumps(metadata, sort_keys=True).encode("utf-8"))
        for name, raw in sorted(files.items()):
            archive.writestr(name, raw)
    import secrets

    nonce = secrets.token_bytes(12)
    return MAGIC + nonce + AESGCM(key).encrypt(nonce, buffer.getvalue(), MAGIC)


def open_backup(envelope: bytes, key: bytes) -> tuple[dict[str, bytes], dict[str, object]]:
    if (
        len(key) != 32
        or not envelope.startswith(MAGIC)
        or not len(MAGIC) + 28 <= len(envelope) <= MAX_ARCHIVE_BYTES
    ):
        raise BackupRejected("backup_authentication_failed")
    try:
        offset = len(MAGIC)
        raw = AESGCM(key).decrypt(envelope[offset : offset + 12], envelope[offset + 12 :], MAGIC)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            names = [entry.filename for entry in entries]
            if (
                len(names) != len(set(names))
                or any(not _name(name) for name in names)
                or sum(entry.file_size for entry in entries) > MAX_ARCHIVE_BYTES
            ):
                raise ValueError
            manifest = json.loads(archive.read("manifest.json"))
            if manifest["version"] != "backup-manifest/1":
                raise ValueError
            files = {name: archive.read(name) for name in names if name != "manifest.json"}
            expected = manifest["files"]
            if set(files) != set(expected):
                raise ValueError
            for name, content in files.items():
                if (
                    len(content) != expected[name]["bytes"]
                    or hashlib.sha256(content).hexdigest() != expected[name]["sha256"]
                ):
                    raise ValueError
            metadata: dict[str, object] = manifest["metadata"]
            return files, metadata
    except (InvalidTag, ValueError, KeyError, TypeError, zipfile.BadZipFile, OSError):
        raise BackupRejected("backup_authentication_or_integrity_failed") from None
