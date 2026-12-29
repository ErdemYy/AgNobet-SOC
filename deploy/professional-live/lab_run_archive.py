"""DETECT-02A.2. One immutable evaluation record per Attack Lab run.

Each run is written once to ``<dir>/<runId>.json`` with exclusive create, so an earlier run can never be
overwritten. Records chain by SHA-256 through ``prev``, are bounded in size and count, and hold only an
evaluation summary: detector names, window ends and a digest of the run's signals; never packets, raw
signals or addresses. When a limit would be exceeded the archive refuses new runs instead of deleting old
ones; freeing space is the user's decision.
"""

import hashlib
import json
import os
import re
import shutil
import threading
import uuid
from pathlib import Path

SCHEMA = "agnobet-lab-run-v1"
GENESIS = "0" * 64
MAX_RECORD_BYTES = 64 * 1024
MAX_RUNS = 5000                     # ~ 5000 x <= 64 KiB: the archive stays below ~320 MiB
MAX_ARCHIVE_BYTES = 256 * 1024 ** 2
MIN_FREE_BYTES = 10 * 1024 ** 3     # DETECT-02B P3: at least 10 GB free before a lab run
_NAME = re.compile(r"^[0-9a-f]{32}\.json$")
STATUSES = ("completed", "failed", "cancelled")


class ArchiveError(RuntimeError):
    pass


def _sha(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def signals_digest(signals) -> str:
    """Digest of the run's sensor output, so the archive can prove which output it summarised."""
    stable = [{"detector": s.get("detector"), "rule": s.get("rule"), "window": s.get("window"),
               "windowSha256": (s.get("evidence") or {}).get("windowSha256")} for s in signals]
    return _sha(stable)


class RunArchive:
    def __init__(self, directory: Path, *, disk_usage=shutil.disk_usage, min_free=MIN_FREE_BYTES):
        self.dir = Path(directory)
        self.disk_usage, self.min_free = disk_usage, min_free
        self.lock = threading.Lock()

    def _records(self):
        if not self.dir.is_dir():
            return []
        return sorted(p for p in self.dir.iterdir() if _NAME.match(p.name))

    def budget(self) -> dict:
        """Disk budget check; read-only. ``ok`` False means no new run may start."""
        files = self._records()
        used = sum(p.stat().st_size for p in files)
        try:
            free = self.disk_usage(self.dir if self.dir.exists() else self.dir.parent).free
        except OSError:
            free = None
        reasons = []
        if free is None or free < self.min_free:
            reasons.append("disk_free_below_budget")
        if len(files) >= MAX_RUNS:
            reasons.append("archive_run_limit")
        if used >= MAX_ARCHIVE_BYTES:
            reasons.append("archive_size_limit")
        return {"ok": not reasons, "reasons": reasons, "runs": len(files), "archiveBytes": used,
                "freeBytes": free, "minFreeBytes": self.min_free, "maxRuns": MAX_RUNS,
                "maxArchiveBytes": MAX_ARCHIVE_BYTES}

    def head(self) -> str:
        """Hash of the newest record by sequence; the next record chains to it."""
        best, prev = -1, GENESIS
        for p in self._records():
            try:
                item = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raise ArchiveError("archive_unreadable") from None
            if item.get("seq", -1) > best:
                best, prev = item["seq"], item["hash"]
        return prev

    def write(self, record: dict) -> dict:
        if record.get("status") not in STATUSES:
            raise ArchiveError("invalid_run_status")
        with self.lock:
            check = self.budget()
            if "archive_run_limit" in check["reasons"] or "archive_size_limit" in check["reasons"]:
                raise ArchiveError(check["reasons"][0])
            self.dir.mkdir(parents=True, exist_ok=True)
            run_id = record.get("runId") or uuid.uuid4().hex
            body = {"schema": SCHEMA, **record, "runId": run_id, "seq": len(self._records()), "prev": self.head()}
            body.pop("hash", None)
            body["hash"] = _sha(body)
            data = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
            if len(data.encode()) > MAX_RECORD_BYTES:
                raise ArchiveError("run_record_too_large")
            path = self.dir / f"{run_id}.json"
            with path.open("x", encoding="utf-8", newline="\n") as fh:     # never overwrites a run
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
            return body

    def load(self) -> list[dict]:
        """All records in sequence order, chain verified. A gap, edit or reorder raises."""
        items = []
        for p in self._records():
            item = json.loads(p.read_text(encoding="utf-8"))
            if p.name != f"{item.get('runId')}.json":
                raise ArchiveError("archive_name_mismatch")
            items.append(item)
        items.sort(key=lambda i: i.get("seq", -1))
        prev = GENESIS
        for n, item in enumerate(items):
            body = {k: v for k, v in item.items() if k != "hash"}
            if item.get("seq") != n or item.get("prev") != prev or item.get("hash") != _sha(body):
                raise ArchiveError("archive_integrity")
            prev = item["hash"]
        return items
