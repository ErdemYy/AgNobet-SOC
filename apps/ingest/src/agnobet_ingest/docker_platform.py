"""A3.1 platform provider for the opt-in Docker sequential adapter."""

from __future__ import annotations

import ctypes
import hashlib
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from time import monotonic
from typing import Any, Literal, Never, Protocol
from uuid import UUID

from agnobet_ingest.docker_sequential import (
    _ID,
    _PERIOD,
    DockerCgroupLimits,
    DockerImage,
    DockerMountSources,
    DockerReply,
    DockerSequentialAdapter,
    _cpu_quota,
    _error,
    _exact,
    _json_object,
    _Launch,
    _state,
)
from agnobet_ingest.docker_transport import (
    _FORMAT,
    LocalDockerEndpoint,
    LocalDockerTransport,
    _readonly_command,
    _trusted_path,
)
from agnobet_ingest.engines import Engine, EngineStatus
from agnobet_ingest.sequential import (
    EngineSession,
    SequentialLimits,
    StageRequest,
    StageResult,
    _local_path,
)

_GIB = 1024**3
_CONTROLLERS = frozenset({"cpu", "memory", "pids"})
_UINT = re.compile(r"[0-9]{1,19}")
_CAPTURED_READ = 16 * 1024


class CommandTransport(Protocol):
    endpoint: LocalDockerEndpoint

    def execute(
        self, command: tuple[str, ...], *, timeout: float, max_bytes: int
    ) -> DockerReply: ...


@dataclass(frozen=True, slots=True)
class PlatformCapabilities:
    server: str
    backend: str
    daemon_id: str
    runtime: str
    cgroup_driver: str
    controllers: frozenset[str]
    rootless: bool
    vm_memory_bytes: int


@dataclass(frozen=True, slots=True)
class HostResources:
    sampled_at: float
    total_memory_bytes: int
    available_memory_bytes: int
    commit_bytes: int
    commit_limit_bytes: int
    cpu_percent: float
    logical_cpus: int
    disk_free_bytes: int
    probe_working_set_bytes: int


class _PerformanceInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD),
        *(
            (field, ctypes.c_size_t)
            for field in (
                "commit",
                "commit_limit",
                "commit_peak",
                "physical",
                "available",
                "cache",
                "kernel",
                "kernel_paged",
                "kernel_nonpaged",
                "page_size",
            )
        ),
        ("handles", wintypes.DWORD),
        ("processes", wintypes.DWORD),
        ("threads", wintypes.DWORD),
    ]


class _ProcessMemory(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD),
        ("faults", wintypes.DWORD),
        *(
            (field, ctypes.c_size_t)
            for field in (
                "peak_ws",
                "ws",
                "peak_paged",
                "paged",
                "peak_nonpaged",
                "nonpaged",
                "pagefile",
                "peak_pagefile",
            )
        ),
    ]


class WindowsHostProbe:
    """Physical host counters from Windows, sampled separately from guest memory."""

    _workspace: Path
    _previous: tuple[int, int]
    _times: Callable[..., int]
    _memory: Callable[..., int]
    _working_set: Callable[..., int]
    _current: int

    def __init__(self, workspace: Path) -> None:
        if sys.platform != "win32":
            raise _error("windows_host_probe_unavailable")
        self._workspace = _trusted_workspace(_local_path(workspace))
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        times = kernel.GetSystemTimes
        times.argtypes = [ctypes.POINTER(wintypes.FILETIME)] * 3
        times.restype = wintypes.BOOL
        self._times = times
        memory = psapi.GetPerformanceInfo
        memory.argtypes = [ctypes.POINTER(_PerformanceInfo), wintypes.DWORD]
        memory.restype = wintypes.BOOL
        self._memory = memory
        current = kernel.GetCurrentProcess
        current.argtypes, current.restype = [], wintypes.HANDLE
        self._current = current()
        working_set = psapi.GetProcessMemoryInfo
        working_set.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(_ProcessMemory),
            wintypes.DWORD,
        ]
        working_set.restype = wintypes.BOOL
        self._working_set = working_set
        self._previous = self._cpu_times()

    def _cpu_times(self) -> tuple[int, int]:
        idle, kernel, user = (wintypes.FILETIME() for _ in range(3))
        if not self._times(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            raise _error("windows_cpu_snapshot_unavailable")
        idle_ticks, kernel_ticks, user_ticks = (
            (ft.dwHighDateTime << 32) + ft.dwLowDateTime for ft in (idle, kernel, user)
        )
        return idle_ticks, kernel_ticks + user_ticks

    def snapshot(self) -> HostResources:
        idle, total = self._cpu_times()
        prior_idle, prior_total = self._previous
        self._previous = idle, total
        if not 0 <= idle - prior_idle <= total - prior_total or total == prior_total:
            raise _error("windows_cpu_sample_unverified")
        memory = _PerformanceInfo()
        memory.size = ctypes.sizeof(memory)
        process = _ProcessMemory()
        process.size = ctypes.sizeof(process)
        if not self._memory(ctypes.byref(memory), memory.size) or not self._working_set(
            self._current, ctypes.byref(process), process.size
        ):
            raise _error("windows_memory_snapshot_unavailable")
        page = memory.page_size
        return HostResources(
            time.monotonic(),
            memory.physical * page,
            memory.available * page,
            memory.commit * page,
            memory.commit_limit * page,
            100 * (1 - (idle - prior_idle) / (total - prior_total)),
            os.cpu_count() or 0,
            shutil.disk_usage(self._workspace).free,
            process.ws,
        )


@dataclass(frozen=True, slots=True)
class VmResources:
    sampled_at: float
    available_memory_bytes: int
    memory_limit_bytes: int
    disk_free_bytes: int
    controllers: frozenset[str]
    active_motors: int
    reserved_bytes: int


def _mem_kib(raw: str) -> tuple[int, int]:
    matches = re.findall(r"(?m)^(MemTotal|MemAvailable):\s+([0-9]+) kB$", raw)
    values = {key: _num(value) * 1024 for key, value in matches}
    if len(matches) != 2 or set(values) != {"MemTotal", "MemAvailable"}:
        raise _error("vm_meminfo_unverified")
    total, available = values["MemTotal"], values["MemAvailable"]
    if not 0 < available <= total:
        raise _error("vm_meminfo_unverified")
    return total, available


@dataclass(frozen=True, slots=True)
class PilotAuthorization:
    phase: str
    approved: bool
    lab_only: bool


@dataclass(frozen=True, slots=True)
class PilotDecision:
    issues: tuple[str, ...]

    @property
    def eligible(self) -> bool:
        return not self.issues

    @property
    def runtime_enabled(self) -> Literal[False]:
        return False


def assess_pilot(
    host: HostResources,
    vm: VmResources,
    authorization: PilotAuthorization,
    limits: SequentialLimits,
    *,
    now: float,
    active: bool = False,
) -> PilotDecision:
    """Proposed A3.2 criteria. Eligibility never grants real execution."""
    issues: list[str] = []
    if (
        authorization.phase != "4M-A3.2"
        or authorization.approved is not True
        or authorization.lab_only is not True
    ):
        issues.append("pilot_authorization_missing")
    if (
        not all(
            math.isfinite(value) and 0 <= now - value <= 5
            for value in (host.sampled_at, vm.sampled_at)
        )
        or abs(host.sampled_at - vm.sampled_at) > 2
    ):
        issues.append("resource_sample_stale")
    reserve = (3 if active else 4) * _GIB
    if not (
        reserve <= host.available_memory_bytes <= host.total_memory_bytes
        and 0 <= host.commit_bytes <= host.commit_limit_bytes - _GIB
        and 0 <= host.probe_working_set_bytes <= host.total_memory_bytes
    ):
        issues.append("host_memory")
    if not (0 <= host.cpu_percent <= 75 and host.logical_cpus >= 4):
        issues.append("host_cpu")
    if min(host.disk_free_bytes, vm.disk_free_bytes) < 2 * _GIB:
        issues.append("workspace_disk")
    if not (
        vm.memory_limit_bytes >= 3 * _GIB
        and 0 <= vm.available_memory_bytes <= vm.memory_limit_bytes
        and vm.reserved_bytes >= 0
        and vm.available_memory_bytes - vm.reserved_bytes
        >= max(2 * _GIB, limits.memory_bytes + _GIB)
    ):
        issues.append("vm_memory")
    if not vm.controllers >= _CONTROLLERS:
        issues.append("vm_controllers")
    if vm.active_motors != int(active):
        issues.append("vm_motor_state")
    return PilotDecision(tuple(issues))


class CgroupFiles(Protocol):
    def proc(self, pid: int, name: Literal["cgroup", "stat"]) -> str: ...
    def read(self, parts: tuple[str, ...], name: str) -> str: ...
    def present(self, parts: tuple[str, ...]) -> bool: ...


def _linux_flags(*names: str) -> int:
    flags = os.O_RDONLY
    for name in names:
        value = getattr(os, name, None)
        if type(value) is not int:
            raise _error("native_cgroup_open_flags_unavailable")
        flags |= value
    return flags


@contextmanager
def _directory(base: Path, parts: tuple[str, ...]) -> Iterator[int]:
    flags = _linux_flags("O_DIRECTORY", "O_NOFOLLOW", "O_CLOEXEC")
    fd = os.open(base.anchor, flags)
    try:
        for part in (*base.parts[1:], *parts):
            if not re.fullmatch(r"[A-Za-z0-9_./-]+", part) or "/" in part or part in (".", ".."):
                raise _error("invalid_cgroup_path")
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def _read_file(root: Path, parts: tuple[str, ...], name: str) -> str:
    with _directory(root, parts) as directory:
        fd = os.open(name, _linux_flags("O_NOFOLLOW", "O_CLOEXEC", "O_NONBLOCK"), dir_fd=directory)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise _error("invalid_kernel_file")
            raw = stream.read(_CAPTURED_READ + 1)
    if len(raw) > _CAPTURED_READ:
        raise _error("kernel_snapshot_too_large")
    return raw.decode("ascii")


class NativeCgroupFiles:
    """Daemon-host namespace only. All production kernel roots are fixed."""

    _CGROUP = Path("/sys/fs/cgroup")
    _PROC = Path("/proc")
    _FILES = frozenset(
        {
            "cgroup.controllers",
            "cgroup.procs",
            "memory.max",
            "memory.swap.max",
            "cpu.max",
            "pids.max",
        }
    )

    def __init__(self) -> None:
        if sys.platform != "linux":
            raise _error("daemon_host_kernel_namespace_required")
        # self is a kernel-owned procfs magic link; use the numeric pid instead.
        raw = _read_file(self._PROC, (str(os.getpid()),), "mountinfo")
        mounts = {}
        for line in raw.splitlines():
            left, _, right = line.partition(" - ")
            fields = left.split()
            kind = right.split()
            if len(fields) >= 5 and kind:
                mounts[fields[4]] = (fields[3], kind[0])
        if mounts.get("/proc") != ("/", "proc") or mounts.get("/sys/fs/cgroup") != ("/", "cgroup2"):
            raise _error("cgroup_mount_unverified")

    def proc(self, pid: int, name: Literal["cgroup", "stat"]) -> str:
        if type(pid) is not int or pid <= 0 or name not in ("stat", "cgroup"):
            raise _error("invalid_container_pid")
        return _read_file(self._PROC, (str(pid),), name)

    def read(self, parts: tuple[str, ...], name: str) -> str:
        if name not in self._FILES or (not parts and name != "cgroup.controllers"):
            raise _error("invalid_cgroup_file")
        if parts:
            _verify_cgroup_parts(parts)
        return _read_file(self._CGROUP, parts, name)

    def present(self, parts: tuple[str, ...]) -> bool:
        _verify_cgroup_parts(parts)
        with _directory(self._CGROUP, ()):
            try:
                with _directory(self._CGROUP, parts):
                    return True
            except FileNotFoundError:
                return False

    def snapshot_vm(
        self, workspace: Path, *, active_motors: int, reserved_bytes: int
    ) -> VmResources:
        total, available = _mem_kib(_read_file(self._PROC, (), "meminfo"))
        controllers = frozenset(self.read((), "cgroup.controllers").split())
        free = shutil.disk_usage(_trusted_workspace(workspace)).free
        return VmResources(
            time.monotonic(), available, total, free, controllers, active_motors, reserved_bytes
        )


def _trusted_workspace(workspace: Path) -> Path:
    if not stat.S_ISDIR(_trusted_path(workspace).st_mode):
        raise _error("unsafe_resource_workspace")
    return workspace


def _num(text: str) -> int:
    if not _UINT.fullmatch(text):
        raise _error("unbounded_or_invalid_cgroup_limit")
    return int(text)


def _cgroup_path(driver: str, cid: str) -> tuple[str, ...]:
    if not _ID.fullmatch(cid):
        raise _error("invalid_container_id")
    if driver == "systemd":
        return "system.slice", f"docker-{cid}.scope"
    if driver == "cgroupfs":
        return "docker", cid
    raise _error("invalid_cgroup_driver")


def _verify_cgroup_parts(parts: tuple[str, ...]) -> None:
    if len(parts) == 2:
        parent, leaf = parts
        if (parent == "docker" and _ID.fullmatch(leaf)) or (
            parent == "system.slice" and re.fullmatch(r"docker-[a-f0-9]{64}\.scope", leaf)
        ):
            return
    raise _error("invalid_cgroup_path")


def _proc_start(files: CgroupFiles, pid: int) -> int:
    raw = files.proc(pid, "stat")
    label, sep, tail = raw.rpartition(")")
    fields = tail.split()
    if not sep or not label.startswith(f"{pid} (") or len(fields) < 20:
        raise _error("invalid_container_pid")
    return _num(fields[19])


def _read_limits(files: CgroupFiles, driver: str, cid: str, pid: int) -> DockerCgroupLimits:
    parts = _cgroup_path(driver, cid)
    expected = "0::/" + "/".join(parts)
    first = _proc_start(files, pid)
    if files.proc(pid, "cgroup").splitlines() != [expected]:
        raise _error("container_cgroup_ownership_mismatch")
    if str(pid) not in files.read(parts, "cgroup.procs").split():
        raise _error("container_cgroup_ownership_mismatch")
    cpu = files.read(parts, "cpu.max").split()
    if len(cpu) != 2:
        raise _error("unbounded_or_invalid_cgroup_limit")
    result = DockerCgroupLimits(
        _num(files.read(parts, "memory.max").strip()),
        _num(files.read(parts, "memory.swap.max").strip()),
        _num(cpu[0]),
        _num(cpu[1]),
        _num(files.read(parts, "pids.max").strip()),
    )
    if _proc_start(files, pid) != first or files.proc(pid, "cgroup").splitlines() != [expected]:
        raise _error("container_pid_changed")
    return result


@dataclass(frozen=True, slots=True)
class MountProof:
    sources: DockerMountSources
    daemon_id: str
    private_paths: bool
    output_quota_bytes: int
    output_quota_inodes: int
    scratch_quota_bytes: int


@dataclass(frozen=True, slots=True)
class PlatformTransition:
    state: str
    run_id: UUID
    engine: Engine
    container_id: str | None
    monotonic_seconds: float


class _AuditedSession:
    def __init__(self, session: EngineSession, provider: DockerPlatformProvider) -> None:
        self._session = session
        self._provider = provider

    def idle(self) -> bool:
        return self._session.idle()

    def run(self, request: StageRequest) -> StageResult:
        result = self._session.run(request)
        if result.process.status is EngineStatus.SUCCEEDED:
            self._provider._note("EVIDENCE_VERIFIED", request)
        return result


class StorageVerifier(Protocol):
    def verify(self, request: StageRequest, sensors: Path, limits: SequentialLimits) -> MountProof:
        """Prove live mapping and hard byte/inode quota in the daemon host."""

    def released(self, request: StageRequest, container_id: str) -> bool:
        """Prove the container's tmpfs and mounts are absent."""


def _lock_identity(info: os.stat_result) -> tuple[int, int, int, int, int]:
    return info.st_dev, info.st_ino, info.st_nlink, info.st_size, info.st_mtime_ns


@contextmanager
def _kernel_lock(path: Path) -> Iterator[tuple[int, int, int, int, int]]:
    """Independent opens contend on the same provisioned, persistent inode."""
    effective_uid = getattr(os, "geteuid", None)
    meta = _trusted_path(path, owners={effective_uid(), 0} if effective_uid is not None else None)
    if (
        not stat.S_ISREG(meta.st_mode)
        or meta.st_nlink != 1
        or meta.st_size != 1
        or (effective_uid is not None and meta.st_mode & 0o022)
    ):
        raise _error("unsafe_lease_file")
    with path.open("r+b") as stream:
        identity = _lock_identity(os.fstat(stream.fileno()))
        if identity != _lock_identity(meta):
            raise _error("lease_identity_changed")
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            elif sys.platform == "linux":
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            else:
                raise _error("platform_lease_unsupported")
        except OSError:
            raise _error("platform_lease_busy") from None
        yield identity


def _version(text: Any) -> tuple[int, int, int]:
    if not isinstance(text, str) or not (
        m := re.fullmatch(r"(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?:[-+][\w.+-]+)?", text)
    ):
        raise _error("invalid_docker_server_version")
    return int(m[1]), int(m[2]), int(m[3])


class DockerPlatformProvider:
    """A2 DockerPlatform implementation and global lease wrapper."""

    def __init__(
        self,
        *,
        transport: CommandTransport,
        files: CgroupFiles,
        storage: StorageVerifier,
        resources: Callable[[], tuple[HostResources, VmResources]],
        authorization: PilotAuthorization,
        lease_root: Path,
        runs_dir: Path,
        sensors_dir: Path,
        images: Mapping[Engine, DockerImage],
    ) -> None:
        self.transport = transport
        self._endpoint = transport.endpoint
        self._files = files
        self._storage = storage
        self._resources = resources
        self._authorization = authorization
        self._lease_root = lease_root
        self._runs_dir = runs_dir
        self._sensors_dir = sensors_dir
        self._images = dict(images)
        self._lease: tuple[int, int, int, int, int] | None = None
        self._stage_lock: tuple[int, int, int] | None = None
        self.capabilities: PlatformCapabilities | None = None
        self._request: StageRequest | None = None
        self._sources: DockerMountSources | None = None
        self._launch: _Launch | None = None
        self._cid: str | None = None
        self._limits: SequentialLimits | None = None
        self.transitions: list[PlatformTransition] = []

    @contextmanager
    def reserve(self, limits: SequentialLimits) -> Iterator[EngineSession]:
        root = _local_path(self._lease_root)
        if isinstance(self.transport, LocalDockerTransport):
            daemon = hashlib.sha256(self._endpoint.daemon_id.encode()).hexdigest()
            if root != Path("/run/agnobet-sequential") / daemon:
                raise _error("noncanonical_daemon_lease")
        with _kernel_lock(root / "provider.lock") as identity:
            try:
                (root / "platform.quarantine").lstat()
            except FileNotFoundError:
                pass
            else:
                raise _error("platform_lease_quarantined")
            self.transitions.clear()
            self._lease = identity
            self._limits = limits
            try:
                adapter = DockerSequentialAdapter(
                    platform=self,
                    lease_root=root,
                    runs_dir=self._runs_dir,
                    sensors_dir=self._sensors_dir,
                    images=self._images,
                )
                with adapter.reserve(limits) as session:
                    yield _AuditedSession(session, self)
            finally:
                self._lease = None
                self._stage_lock = None
                self._request = self._sources = self._launch = self._cid = None
                self._limits = None
                self.capabilities = None

    def _note(self, state: str, request: StageRequest | None = None) -> None:
        scope = request if request is not None else self._request
        if scope is None:
            raise _error("platform_stage_mismatch")
        cid = self._cid
        if state == "EVIDENCE_VERIFIED":
            cid = self.transitions[-1].container_id
        self.transitions.append(
            PlatformTransition(state, scope.scope.run_id, scope.engine, cid, time.monotonic())
        )

    def _guard(self) -> None:
        if self._lease is None or self.transport.endpoint != self._endpoint:
            raise _error("platform_lease_unverified")
        try:
            current = _trusted_path(self._lease_root / "provider.lock")
        except FileNotFoundError:
            self._quarantine()
        if _lock_identity(current) != self._lease or not stat.S_ISREG(current.st_mode):
            self._quarantine()
        try:
            marker = _trusted_path(self._lease_root / "docker-sequential.lock")
        except FileNotFoundError:
            self._quarantine()
        identity = (marker.st_dev, marker.st_ino, 0)
        if not stat.S_ISDIR(marker.st_mode) or (
            self._stage_lock is not None and self._stage_lock != identity
        ):
            self._quarantine()
        self._stage_lock = identity

    def _quarantine(self) -> Never:
        try:
            with (self._lease_root / "platform.quarantine").open("x", encoding="ascii") as stream:
                stream.write("lease_identity_changed\n")
                stream.flush()
                os.fsync(stream.fileno())
        except FileExistsError:
            pass
        raise _error("lease_identity_changed")

    def _call(
        self, command: tuple[str, ...], timeout: float = 10.0, max_bytes: int = 128 * 1024
    ) -> bytes:
        self._guard()
        reply = self.transport.execute(command, timeout=timeout, max_bytes=max_bytes)
        if reply.returncode != 0 or len(reply.stdout) > max_bytes:
            raise _error("docker_cli_failed")
        self._guard()
        return reply.stdout

    def _admit(self, *, active: bool = False) -> None:
        limits = self._limits
        capabilities = self.capabilities
        if limits is None or capabilities is None:
            raise _error("docker_capability_unverified")
        host, vm = self._resources()
        decision = assess_pilot(
            host, vm, self._authorization, limits, now=time.monotonic(), active=active
        )
        if not decision.eligible or vm.memory_limit_bytes != capabilities.vm_memory_bytes:
            raise _error("pilot_resource_gate")

    def verify_daemon(self, limits: SequentialLimits) -> None:
        if limits != self._limits:
            raise _error("platform_lease_unverified")
        ver = _json_object(self._call(("version", "--format", "{{json .Server}}")))
        info = _json_object(self._call(("info", *_FORMAT)))
        controllers = frozenset(self._files.read((), "cgroup.controllers").split())
        _cpu_quota(limits)
        if (
            _version(ver.get("Version")) < (25, 0, 0)
            or not _exact(ver, {"Os": "linux"})
            or not _exact(
                info,
                {
                    "OSType": "linux",
                    "CgroupVersion": "2",
                    "ID": self._endpoint.daemon_id,
                    "DefaultRuntime": "runc",
                    "MemoryLimit": True,
                    "SwapLimit": True,
                    "CpuCfsPeriod": True,
                    "CpuCfsQuota": True,
                    "PidsLimit": True,
                },
            )
            or not isinstance(info.get("Runtimes"), dict)
            or "runc" not in info["Runtimes"]
            or info.get("CgroupDriver") not in ("systemd", "cgroupfs")
            or not isinstance(info.get("OperatingSystem"), str)
            or not info["OperatingSystem"]
            or type(info.get("MemTotal")) is not int
            or info["MemTotal"] <= 0
            or not controllers >= _CONTROLLERS
        ):
            raise _error("docker_capability_unverified")
        security = info.get("SecurityOptions")
        if (
            not isinstance(security, list)
            or not security
            or any(not isinstance(item, str) for item in security)
            or any("rootless" in item for item in security)
        ):
            raise _error("docker_security_mode_unverified")
        backend = (
            "docker-desktop"
            if "docker desktop" in info["OperatingSystem"].lower()
            else "native-linux"
        )
        if backend == "docker-desktop" and isinstance(self._files, NativeCgroupFiles):
            raise _error("docker_desktop_namespace_unverified")
        self.capabilities = PlatformCapabilities(
            ver["Version"],
            backend,
            info["ID"],
            info["DefaultRuntime"],
            info["CgroupDriver"],
            controllers,
            False,
            info["MemTotal"],
        )
        self._admit()

    def prepare_mounts(
        self, request: StageRequest, sensors: Path, limits: SequentialLimits
    ) -> DockerMountSources:
        self._guard()
        self._admit()
        if limits != self._limits or self._launch is not None or request.engine not in self._images:
            raise _error("platform_stage_mismatch")
        proof = self._storage.verify(request, sensors, limits)
        if (
            proof.daemon_id != self._endpoint.daemon_id
            or proof.private_paths is not True
            or not 0 < proof.output_quota_bytes <= limits.output_bytes
            or not 0 < proof.output_quota_inodes <= 64
            or not 0 < proof.scratch_quota_bytes <= limits.scratch_bytes
        ):
            raise _error("storage_quota_unverified")
        if (
            self.capabilities
            and self.capabilities.backend == "native-linux"
            and proof.sources
            != DockerMountSources(
                request.input_path.parent.as_posix(),
                sensors.as_posix(),
                request.output_dir.as_posix(),
            )
        ):
            raise _error("docker_mount_mapping_unverified")
        self._request, self._sources = request, proof.sources
        return proof.sources

    def _image(self, launch: _Launch) -> None:
        obj = _json_object(self._call(("image", "inspect", *_FORMAT, launch.reference)))
        if (
            not _exact(obj, {"Id": launch.image.image_id, "Os": "linux"})
            or not isinstance(obj.get("RepoDigests"), list)
            or launch.reference not in obj["RepoDigests"]
            or not isinstance(obj.get("Config"), dict)
            or obj["Config"].get("Volumes")
        ):
            raise _error("platform_image_identity_changed")

    def _inspect(self, cid: str) -> dict[str, Any]:
        launch = self._launch
        if not _ID.fullmatch(cid) or cid != self._cid or launch is None:
            raise _error("unowned_platform_container")
        value = _json_object(self._call(("container", "inspect", *_FORMAT, cid)))
        conf = value.get("Config")
        if (
            not _exact(
                value, {"Id": cid, "Name": f"/{launch.name}", "Image": launch.image.image_id}
            )
            or not isinstance(conf, dict)
            or not _exact(conf, {"Image": launch.reference})
            or not _exact(conf.get("Labels"), launch.labels)
        ):
            raise _error("platform_container_ownership_mismatch")
        return value

    def _verify_policy(self, launch: _Launch, value: dict[str, Any]) -> None:
        launch.verify_policy(value)
        if self.capabilities is None or not _exact(
            value.get("HostConfig"), {"Runtime": self.capabilities.runtime}
        ):
            raise _error("platform_container_runtime_mismatch")

    def _create(self, cmd: tuple[str, ...], timeout: float, max_bytes: int) -> bytes:
        request, sources, limits = self._request, self._sources, self._limits
        if request is None or sources is None or limits is None or self._launch is not None:
            raise _error("platform_stage_mismatch")
        if "--name" not in cmd or cmd.index("--name") + 1 >= len(cmd):
            raise _error("invalid_platform_create")
        name = cmd[cmd.index("--name") + 1]
        nonce = name.rsplit("-", 1)[-1]
        if (
            not re.fullmatch(r"[a-f0-9]{32}", nonce)
            or name != f"agnobet-seq-{request.engine.value}-{request.scope.run_id.hex}-{nonce}"
        ):
            raise _error("invalid_platform_create")
        launch = _Launch(name, request, self._images[request.engine], sources, limits, nonce)
        if tuple(launch.command()) != cmd:
            raise _error("invalid_platform_create")
        self._image(launch)
        self._admit()
        self._launch = launch
        raw = self._call(cmd, timeout, max_bytes)
        cid = raw.strip().decode("ascii", "replace")
        if not _ID.fullmatch(cid):
            raise _error("invalid_container_id")
        self._cid = cid
        self._note("CREATED")
        return raw

    def _wait(self, cmd: tuple[str, ...], timeout: float, max_bytes: int) -> bytes:
        deadline = monotonic() + timeout
        while (remaining := deadline - monotonic()) > 0:
            self._admit(active=True)
            try:
                return self._call(cmd, min(remaining, 1.0), max_bytes)
            except subprocess.TimeoutExpired:
                continue
        raise subprocess.TimeoutExpired("docker", timeout)

    def execute(
        self, argv: list[str], *, timeout: float, max_bytes: int, shell: Literal[False]
    ) -> DockerReply:
        if (
            type(argv) is not list
            or not argv
            or argv[0] != "docker"
            or shell is not False
            or not math.isfinite(timeout)
            or not 0 < timeout <= 120
            or not 0 < max_bytes <= 128 * 1024
        ):
            raise _error("invalid_platform_argv")
        cmd = tuple(argv[1:])
        if cmd[:2] == ("container", "create"):
            return DockerReply(0, self._create(cmd, timeout, max_bytes))
        if _readonly_command(cmd) and cmd[:2] != ("container", "inspect"):
            return DockerReply(0, self._call(cmd, timeout, max_bytes))
        if not cmd:
            raise _error("invalid_platform_argv")
        cid = cmd[-1]
        mutated = cmd in (
            ("container", "start", cid),
            ("container", "kill", "--signal", "KILL", cid),
            ("container", "rm", cid),
            ("container", "wait", cid),
        )
        inspected = cmd == ("container", "inspect", *_FORMAT, cid)
        if not (mutated or inspected) or self._launch is None:
            raise _error("invalid_platform_argv")
        value = self._inspect(cid)
        if inspected:
            state = _state(value)
            if state["Status"] == "created":
                self._note("INSPECTED")
            elif state["Status"] == "exited":
                self._note("EXITED_OBSERVED")
            return DockerReply(0, _json_bytes(value, max_bytes))
        state = _state(value)
        verb = cmd[1]
        if verb == "start":
            self._verify_policy(self._launch, value)
            self._image(self._launch)
            self._admit()
            if state["Status"] != "created" or state["OOMKilled"] or state["Error"]:
                raise _error("platform_state_mismatch")
            self._note("POLICY_VERIFIED")
        elif (verb == "kill" and not state["Running"]) or (verb == "rm" and state["Running"]):
            raise _error("platform_state_mismatch")
        elif verb == "wait":
            # Wait on an already exited process without requiring an active-resource sample.
            if state["Status"] == "exited":
                return DockerReply(0, self._call(cmd, timeout, max_bytes))
            if state["Status"] != "running":
                raise _error("platform_state_mismatch")
            return DockerReply(0, self._wait(cmd, timeout, max_bytes))
        if verb in ("kill", "rm"):
            self._note("CLEANUP_PENDING")
        raw = self._call(cmd, timeout, max_bytes)
        if verb == "start":
            self._note("STARTED")
        elif verb == "rm":
            self._note("REMOVED")
        return DockerReply(0, raw)

    def read_cgroup(self, container_id: str) -> DockerCgroupLimits:
        cap, limits = self.capabilities, self._limits
        if cap is None or limits is None or self._launch is None:
            raise _error("docker_capability_unverified")
        before = self._inspect(container_id)
        self._verify_policy(self._launch, before)
        state = _state(before)
        if state["Status"] != "running" or state["Error"] or state["OOMKilled"]:
            raise _error("platform_state_mismatch")
        pid = state["Pid"]
        observed = _read_limits(self._files, cap.cgroup_driver, container_id, pid)
        verified = self._inspect(container_id)
        self._verify_policy(self._launch, verified)
        after = _state(verified)
        if not after["Running"] or after["Pid"] != pid:
            raise _error("container_pid_changed")
        if observed != DockerCgroupLimits(
            limits.memory_bytes, 0, _cpu_quota(limits), _PERIOD, limits.process_limit
        ):
            raise _error("platform_cgroup_limit_mismatch")
        self._admit(active=True)
        self._note("RUNNING")
        return observed

    def verify_released(self, container_id: str) -> None:
        cap, request = self.capabilities, self._request
        if cap is None or request is None or container_id != self._cid:
            raise _error("unowned_platform_container")
        path = _cgroup_path(cap.cgroup_driver, container_id)
        if (
            self._call(
                (
                    "container",
                    "ls",
                    "--all",
                    "--no-trunc",
                    "--quiet",
                    "--filter",
                    f"id={container_id}",
                )
            ).strip()
            or self._files.present(path)
            or self._storage.released(request, container_id) is not True
        ):
            raise _error("platform_release_unverified")
        self._note("RESOURCE_RELEASED")
        self._request = self._sources = self._launch = self._cid = None


def _json_bytes(value: dict[str, Any], limit: int) -> bytes:
    raw = json.dumps(value, separators=(",", ":")).encode()
    if len(raw) > limit:
        raise _error("docker_output_limit")
    return raw
