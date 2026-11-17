"""Read-only backup + fresh-directory restore of original development run artifacts."""

from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import PurePosixPath
from uuid import uuid4
from zipfile import ZipFile

from sqlalchemy import text

from agnobet_api.config import REPO_ROOT, Settings
from agnobet_api.db import create_engine
from agnobet_ingest.sensor_lab_cli import verify_private_directory


def archive(runs: dict[str, str]) -> dict[str, object]:
    private = REPO_ROOT / "data/phase5b"
    verify_private_directory(private)
    destination = private / "original-evidence.zip"
    manifest: dict[str, dict[str, object]] = {}
    source_root = (REPO_ROOT / "data/runs").resolve()
    total = 0
    with ZipFile(destination, "x") as output:
        for run, expected in runs.items():
            folder = source_root / run
            capture = folder / "input/capture.pcap"
            if (
                not capture.is_file()
                or hashlib.sha256(capture.read_bytes()).hexdigest() != expected
            ):
                raise RuntimeError("original_pcap_evidence_not_verified")
            for path in sorted(folder.rglob("*")):
                if path.is_symlink() or source_root not in path.resolve().parents:
                    raise RuntimeError("evidence_symlink_or_path_escape_refused")
                if not path.is_file():
                    continue
                raw = path.read_bytes()
                total += len(raw)
                if total > 1024**3:
                    raise RuntimeError("bounded_evidence_backup_limit")
                name = path.relative_to(source_root).as_posix()
                manifest[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                output.writestr(name, raw)
    restored = private / f"evidence-restore-{uuid4().hex[:8]}"
    restored.mkdir()
    with ZipFile(destination) as source:
        if set(source.namelist()) != set(manifest):
            raise RuntimeError("archive_manifest_mismatch")
        for name in source.namelist():
            parts = PurePosixPath(name)
            if parts.is_absolute() or ".." in parts.parts or parts.parts[0] not in runs:
                raise RuntimeError("archive_path_refused")
            target = restored.joinpath(*parts.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as output:
                output.write(source.read(name))
            if hashlib.sha256(target.read_bytes()).hexdigest() != manifest[name]["sha256"]:
                raise RuntimeError("restored_evidence_hash_mismatch")
    with (private / "evidence-backup-manifest.json").open("x") as output:
        json.dump(manifest, output, indent=2)
    report = {
        "status": "PASS",
        "original_pcaps": len(runs),
        "verified_restored_files": len(manifest),
        "bytes": total,
        "archive_sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
        "source_modified": False,
        "archive_encryption": "NOT IMPLEMENTED; protected local ACL",
    }
    (private / "evidence-backup-result.json").write_text(json.dumps(report, indent=2))
    return report


async def main() -> None:
    engine = create_engine(Settings())
    try:
        async with engine.connect() as connection:
            rows = (
                await connection.execute(text("SELECT id,pcap_sha256 FROM analysis_runs"))
            ).all()
            runs = {uid.hex: str(digest) for uid, digest in rows}
        print(json.dumps(await asyncio.to_thread(archive, runs)))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
