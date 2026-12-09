"""OS-backed reservations with a durable, fail-closed engine journal."""

from __future__ import annotations

import contextlib
import ctypes
import errno
import hashlib
import hmac
import json
import math
import os
import re
import stat
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, BinaryIO, Literal
from uuid import UUID, uuid4

EngineName = Literal["suricata", "zeek"]
_HEX = re.compile(r"[a-f0-9]{64}")
_MAX_STATE = 4096
_Stamp = tuple[int, int, int, int, int]


class LeaseDenied(Exception):
    """A safe refusal with a stable reason code."""


@dataclass(frozen=True, slots=True)
class LeaseScope:
    daemon: str
    namespace: str

    @property
    def slot(self) -> str:
        # A changed VM namespace still contends for the same daemon slot.
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", self.daemon) or not _HEX.fullmatch(
            self.namespace
        ):
            raise LeaseDenied("invalid_lease_scope")
        return hashlib.sha256(self.daemon.encode("ascii")).hexdigest()


@dataclass(frozen=True, slots=True)
class LeasePin:
    directory: tuple[int, int]
    lock: _Stamp


@dataclass(frozen=True, slots=True)
class LeaseRecord:
    scope: LeaseScope
    run_id: UUID
    nonce: UUID
    engine: EngineName
    pid: int
    process_start: int
    acquired_ns: int
    launch_pending: bool = False
    container_id: str | None = None


@dataclass(frozen=True, slots=True)
class StageRelease:
    run_id: UUID
    nonce: UUID
    engine: EngineName
    container_id: str | None
    container_absent: bool
    resources_released: bool
    output_sha256: str | None = None


def _path(path: Path) -> os.stat_result:
    if not path.is_absolute() or ".." in path.parts or path.anchor.startswith("\\\\"):
        raise LeaseDenied("unsafe_lease_path")
    for part in (*reversed(path.parents), path):
        st = part.lstat()
        if (
            stat.S_ISLNK(st.st_mode)
            or getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise LeaseDenied("unsafe_lease_path")
    return st


def _identity(meta: os.stat_result) -> tuple[int, int]:
    return meta.st_dev, meta.st_ino


def _stamp(meta: os.stat_result) -> _Stamp:
    return (*_identity(meta), meta.st_size, meta.st_mtime_ns, meta.st_nlink)


def _regular(path: Path) -> os.stat_result:
    st = _path(path)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        raise LeaseDenied("unsafe_lease_file")
    return st


def _owner_start() -> int:
    if sys.platform == "win32":
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        current = kernel.GetCurrentProcess
        current.restype = wintypes.HANDLE
        times = kernel.GetProcessTimes
        times.argtypes = [wintypes.HANDLE, *[ctypes.POINTER(wintypes.FILETIME)] * 4]
        times.restype = wintypes.BOOL
        created, exited, kernel_ticks, user_ticks = (wintypes.FILETIME() for _ in range(4))
        if not times(
            current(),
            ctypes.byref(created),
            ctypes.byref(exited),
            ctypes.byref(kernel_ticks),
            ctypes.byref(user_ticks),
        ):
            raise LeaseDenied("owner_start_unverified")
        return (created.dwHighDateTime << 32) | created.dwLowDateTime
    if sys.platform == "linux":
        with Path(f"/proc/{os.getpid()}/stat").open(encoding="ascii") as stream:
            parts = stream.read(_MAX_STATE).rpartition(")")[2].split()
        if len(parts) >= 20 and parts[19].isdecimal():
            return int(parts[19])
    raise LeaseDenied("owner_start_unverified")


def _try_lock(stream: BinaryIO) -> bool:
    try:
        if sys.platform == "win32":
            import msvcrt

            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        elif sys.platform == "linux":
            import fcntl

            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:
            raise LeaseDenied("lease_platform_unsupported")
    except OSError as exc:
        if exc.errno not in {errno.EAGAIN, errno.EACCES, errno.EDEADLK}:
            raise
        return False
    return True


def _encode(data: Any) -> bytes:
    return json.dumps(data, default=str, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sign(data: dict[str, Any], key: bytes) -> str:
    return hmac.new(
        key, b"agnobet/runtime-lease/v1\x00" + _encode(data), hashlib.sha256
    ).hexdigest()


def _atomic_state(root: Path, data: dict[str, Any], key: bytes) -> None:
    state = root / "lease.json"
    pending = root / "lease.pending"
    raw = _encode({"state": data, "mac": _sign(data, key)})
    with pending.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    pending.replace(state)
    if sys.platform == "linux":
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def provision_lease(base: Path, scope: LeaseScope, key: bytes) -> LeasePin:
    """Commission a new slot under a pre-authorized private, local parent."""
    if len(key) < 32 or not stat.S_ISDIR(_path(base).st_mode):
        raise LeaseDenied("lease_authority_unverified")
    root = base / scope.slot
    root.mkdir(mode=0o700, exist_ok=False)
    lock = root / "lease.lock"
    fd = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as file:
        file.write(b"\x00")
        file.flush()
        os.fsync(file.fileno())
    _atomic_state(root, {"schema": 1, "scope": asdict(scope), "status": "free"}, key)
    return LeasePin(_identity(_path(root)), _stamp(_regular(lock)))


class LeaseStore:
    """One pre-provisioned daemon slot. No automatic crash recovery or re-provisioning."""

    def __init__(self, base: Path, scope: LeaseScope, pin: LeasePin, key: bytes) -> None:
        if len(key) < 32:
            raise LeaseDenied("lease_authority_unverified")
        self.scope = scope
        self._root = base / scope.slot
        self._pin = pin
        self._key = key

    def _guard(self, *, check_journal: bool = True) -> None:
        try:
            root = _path(self._root)
            lock = _regular(self._root / "lease.lock")
        except (OSError, LeaseDenied):
            raise LeaseDenied("lease_pin_changed") from None
        if (
            not stat.S_ISDIR(root.st_mode)
            or _identity(root) != self._pin.directory
            or _stamp(lock) != self._pin.lock
        ):
            raise LeaseDenied("lease_pin_changed")
        if not check_journal:
            return
        for name in ("lease.pending", "lease.quarantine"):
            try:
                (self._root / name).lstat()
            except FileNotFoundError:
                continue
            raise LeaseDenied("lease_quarantined")

    def _quarantine(self) -> None:
        with (
            contextlib.suppress(FileExistsError),
            (self._root / "lease.quarantine").open("xb") as stream,
        ):
            stream.write(b"manual-review-required\n")
            stream.flush()
            os.fsync(stream.fileno())

    def _read(self) -> tuple[dict[str, Any], _Stamp]:
        path = self._root / "lease.json"
        try:
            before = _stamp(_regular(path))
            with path.open("rb") as stream:
                raw = stream.read(_MAX_STATE + 1)
                if _stamp(os.fstat(stream.fileno())) != before:
                    raise LeaseDenied("lease_state_changed")
            doc = json.loads(raw)
            data = doc["state"]
            if (
                len(raw) > _MAX_STATE
                or not isinstance(data, dict)
                or not isinstance(doc["mac"], str)
                or not hmac.compare_digest(_sign(data, self._key), doc["mac"])
                or raw != _encode(doc)
                or _stamp(_regular(path)) != before
            ):
                raise LeaseDenied("lease_state_changed")
            return data, before
        except (OSError, ValueError, KeyError, TypeError, LeaseDenied, RecursionError):
            self._quarantine()
            raise LeaseDenied("lease_state_changed") from None

    @contextlib.contextmanager
    def reserve(
        self,
        run_id: UUID,
        *,
        timeout: float = 0.0,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> Iterator[Lease]:
        if run_id.int == 0 or not math.isfinite(timeout) or not 0 <= timeout <= 5:
            raise LeaseDenied("invalid_lease_request")
        # A live owner may be publishing its journal. Check for abandoned
        # pending state only after acquiring the same exclusive OS lock.
        self._guard(check_journal=False)
        deadline = time.monotonic() + timeout
        with (self._root / "lease.lock").open("r+b") as file:
            if _stamp(os.fstat(file.fileno())) != self._pin.lock:
                raise LeaseDenied("lease_pin_changed")
            while True:
                if cancelled():
                    raise LeaseDenied("lease_cancelled")
                if _try_lock(file):
                    break
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise LeaseDenied("lease_busy" if timeout == 0 else "lease_timeout")
                time.sleep(min(remaining, 0.025))

            self._guard()
            state, _ = self._read()
            if state.get("schema") != 1 or state.get("scope") != asdict(self.scope):
                raise LeaseDenied("lease_scope_mismatch")
            if state.get("status") != "free":
                self._quarantine()
                raise LeaseDenied("lease_quarantined")
            owner = LeaseRecord(
                self.scope,
                run_id,
                uuid4(),
                "suricata",
                os.getpid(),
                _owner_start(),
                time.monotonic_ns(),
            )
            _atomic_state(self._root, Lease._state(owner), self._key)
            journal, stamp = self._read()
            if journal != Lease._state(owner):
                self._quarantine()
                raise LeaseDenied("lease_state_changed")
            lease = Lease(self, owner, stamp)
            try:
                yield lease
            finally:
                # No implicit release. A process exit may release the OS lock while
                # a real container is still running.
                lease._closed = True


class Lease:
    def __init__(self, store: LeaseStore, record: LeaseRecord, stamp: _Stamp) -> None:
        self._store = store
        self._record = record
        self._stamp = stamp
        self._closed = False

    @staticmethod
    def _state(record: LeaseRecord) -> dict[str, Any]:
        # UUIDs are converted to canonical strings for on-disk equality checks.
        payload = asdict(record)
        payload["run_id"], payload["nonce"] = str(record.run_id), str(record.nonce)
        return {"schema": 1, "status": "active", **payload}

    def assert_current(self) -> LeaseRecord:
        if self._closed:
            raise LeaseDenied("lease_inactive")
        if self._record.pid != os.getpid() or self._record.process_start != _owner_start():
            raise LeaseDenied("lease_owner_changed")
        self._store._guard()
        actual, stamp = self._store._read()
        if stamp != self._stamp or actual != self._state(self._record):
            self._store._quarantine()
            raise LeaseDenied("lease_state_changed")
        return self._record

    def _update(self, record: LeaseRecord) -> None:
        _atomic_state(self._store._root, self._state(record), self._store._key)
        observed, stamp = self._store._read()
        if observed != self._state(record):
            self._store._quarantine()
            raise LeaseDenied("lease_state_changed")
        self._record, self._stamp = record, stamp

    def mark_launch(self) -> LeaseRecord:
        record = self.assert_current()
        if record.launch_pending or record.container_id is not None:
            raise LeaseDenied("engine_already_reserved")
        self._update(replace(record, launch_pending=True))
        return self._record

    def attach_container(self, container_id: str) -> None:
        record = self.assert_current()
        if (
            not record.launch_pending
            or record.container_id is not None
            or not _HEX.fullmatch(container_id)
        ):
            raise LeaseDenied("invalid_container_attachment")
        self._update(replace(record, launch_pending=False, container_id=container_id))

    def _check_release(self, proof: StageRelease) -> LeaseRecord:
        record = self.assert_current()
        if (
            record.launch_pending
            or (proof.run_id, proof.nonce, proof.engine, proof.container_id)
            != (record.run_id, record.nonce, record.engine, record.container_id)
            or proof.container_absent is not True
            or proof.resources_released is not True
        ):
            raise LeaseDenied("release_unverified")
        return record

    def advance(self, proof: StageRelease) -> LeaseRecord:
        record = self._check_release(proof)
        if (
            record.engine != "suricata"
            or record.container_id is None
            or proof.output_sha256 is None
            or not _HEX.fullmatch(proof.output_sha256)
        ):
            raise LeaseDenied("engine_handoff_unverified")
        self._update(replace(record, engine="zeek", container_id=None))
        return self._record

    def release(self, proof: StageRelease) -> None:
        record = self._check_release(proof)
        _atomic_state(
            self._store._root,
            {
                "schema": 1,
                "scope": asdict(record.scope),
                "status": "free",
                "previous_nonce": str(record.nonce),
            },
            self._store._key,
        )
        self._closed = True
