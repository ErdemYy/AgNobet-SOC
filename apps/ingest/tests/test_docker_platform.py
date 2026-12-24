"""Phase A3.1 synthetic platform tests. All daemon commands are fake data."""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import selectors
import subprocess
import sys
import time
from collections import deque
from dataclasses import replace
from pathlib import Path, PurePosixPath
from types import SimpleNamespace
from typing import Any, cast

import pytest

from agnobet_ingest import cli
from agnobet_ingest import docker_platform as platform
from agnobet_ingest import docker_transport as transport
from agnobet_ingest.docker_sequential import DockerReply
from agnobet_ingest.engines import Engine, EngineError
from agnobet_ingest.sequential import SequentialLimits, analyze_sequential
from agnobet_schema import Origin

from .test_docker_sequential import IMAGES, FakeDocker

MIB = 1024**2
GIB = 1024 * MIB
DAEMON = transport.LocalDockerEndpoint(
    PurePosixPath("/run/agnobet-test/docker.sock"), "synthetic-daemon-id"
)
PERMIT = platform.PilotAuthorization("4M-A3.2", True, True)
CREATE_ID = "1" * 64


def _descriptor_stamp(path: Path) -> tuple[int, int, int, int, int]:
    with path.open("rb") as stream:
        return transport._stamp(os.fstat(stream.fileno()))


def samples() -> tuple[platform.HostResources, platform.VmResources]:
    now = time.monotonic()
    return (
        platform.HostResources(
            now, 16 * GIB, 5 * GIB, 5 * GIB, 12 * GIB, 25, 8, 10 * GIB, 70 * MIB
        ),
        platform.VmResources(
            now, 3 * GIB, 4 * GIB, 8 * GIB, frozenset({"cpu", "memory", "pids"}), 0, 0
        ),
    )


class FakeTransport:
    def __init__(self, fault: str = "") -> None:
        self.endpoint = DAEMON
        self.fault = fault
        self.docker = FakeDocker(fault=fault)
        self.calls: list[tuple[str, ...]] = []
        self.last: tuple[str, ...] = ()
        self.waits = 0

    def _json(self, data: dict[str, Any]) -> DockerReply:
        return DockerReply(0, json.dumps(data).encode())

    def execute(self, command: tuple[str, ...], *, timeout: float, max_bytes: int) -> DockerReply:
        self.calls.append(command)
        self.last = command
        if command[0] == "version":
            return self._json(
                {
                    "Version": "24.0.0" if self.fault == "version" else "27.5.1",
                    "Os": "windows" if self.fault == "windows" else "linux",
                }
            )
        if command[0] == "info":
            if self.fault == "daemon":
                return DockerReply(1, b"synthetic error")
            data = {
                "ID": DAEMON.daemon_id,
                "OSType": "linux",
                "DefaultRuntime": "runc",
                "Runtimes": {"runc": {}},
                "CgroupVersion": "2",
                "CgroupDriver": "systemd",
                "OperatingSystem": "Docker Desktop",
                "MemTotal": 4 * GIB,
                "MemoryLimit": True,
                "SwapLimit": True,
                "CpuCfsPeriod": True,
                "CpuCfsQuota": True,
                "PidsLimit": True,
                "SecurityOptions": ["name=seccomp", "name=cgroupns"],
            }
            if self.fault == "cgroup_version":
                data["CgroupVersion"] = "1"
            if self.fault == "rootless":
                data["SecurityOptions"] = ["name=rootless"]
            if self.fault == "daemon_id":
                data["ID"] = "some-other-daemon-id"
            if self.fault == "missing_swap":
                del data["SwapLimit"]
            if self.fault == "wrong_runtime":
                data["DefaultRuntime"] = "unknown"
            return self._json(data)
        if command[:2] == ("container", "wait"):
            self.waits += 1
            if self.fault == "midwait_drop":
                raise subprocess.TimeoutExpired("fake wait", timeout)
        reply = self.docker.execute(
            ["docker", *command], timeout=timeout, max_bytes=max_bytes, shell=False
        )
        if command[:2] == ("image", "inspect") and self.fault == "image_mutation":
            create_seen = any(c[:2] == ("container", "create") for c in self.calls)
            if create_seen:
                raw = json.loads(reply.stdout)
                raw["Id"] = "sha256:" + "e" * 64
                return self._json(raw)
        if command[:2] == ("container", "inspect") and reply.returncode == 0:
            raw = json.loads(reply.stdout)
            policy = raw.get("HostConfig")
            if policy is not None:
                policy["Runtime"] = "other" if self.fault == "container_runtime" else "runc"
                if self.fault == "swap":
                    policy["MemorySwap"] = -1
                if self.fault == "privileged":
                    policy["Privileged"] = True
            return self._json(raw)
        return reply


class FakeKernel:
    def __init__(self, endpoint: FakeTransport) -> None:
        self.endpoint = endpoint
        self.reads: list[tuple[tuple[str, ...], str]] = []
        self.stat_reads = 0

    def proc(self, pid: int, name: str) -> str:
        assert pid == 100
        if name == "stat":
            self.stat_reads += 1
            start = 2 if self.endpoint.fault == "pid_recycled" and self.stat_reads == 2 else 1
            return f"{pid} (fake worker) R " + "0 " * 18 + f"{start} 0"
        current = self.endpoint.docker.container
        assert current is not None
        cid = current["Id"]
        if self.endpoint.fault == "foreign_cgroup":
            cid = "e" * 64
        if self.endpoint.fault == "traversal":
            return f"0::/system.slice/../docker-{cid}.scope\n"
        return f"0::/system.slice/docker-{cid}.scope\n"

    def read(self, parts: tuple[str, ...], name: str) -> str:
        self.reads.append((parts, name))
        if not parts:
            return (
                "cpu memory" if self.endpoint.fault == "missing_controller" else "cpu memory pids"
            )
        current = self.endpoint.docker.container
        assert current is not None
        assert parts == ("system.slice", f"docker-{current['Id']}.scope")
        host = current["HostConfig"]
        baseline = {
            "cgroup.procs": "100",
            "memory.max": str(host["Memory"]),
            "memory.swap.max": str(host["MemorySwap"] - host["Memory"]),
            "cpu.max": f"{host['CpuQuota']} {host['CpuPeriod']}",
            "pids.max": str(host["PidsLimit"]),
        }
        fault = self.endpoint.fault
        if fault == "missing_value" and name == "pids.max":
            raise FileNotFoundError
        if fault == "foreign_pid":
            baseline["cgroup.procs"] = "101"
        if fault in ("memory.max", "memory.swap.max", "pids.max"):
            baseline[fault] = "1"
        if fault == "cpu.max":
            baseline["cpu.max"] = "max 100000"
        return baseline[name]

    def present(self, parts: tuple[str, ...]) -> bool:
        assert len(parts) == 2
        return self.endpoint.fault == "cgroup_residue"


class FakeStorage:
    def __init__(self, endpoint: FakeTransport) -> None:
        self.endpoint = endpoint

    def verify(self, request: Any, sensors: Any, limits: Any) -> platform.MountProof:
        src = self.endpoint.docker.prepare_mounts(request, sensors, limits)
        return platform.MountProof(
            src,
            DAEMON.daemon_id,
            self.endpoint.fault != "shared",
            0 if self.endpoint.fault == "quota_absent" else limits.output_bytes,
            64,
            limits.scratch_bytes,
        )

    def released(self, request: Any, container_id: str) -> bool:
        return self.endpoint.fault != "mount_residue"


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    header = bytes.fromhex("d4c3b2a1020004000000000000000000ffff000001000000")
    packet = bytes.fromhex("01000000000000003c0000003c000000") + bytes(60)
    (tmp_path / "synthetic.pcap").write_bytes(header + packet)
    for folder in ("runs", "lease", "sensors/suricata", "sensors/zeek"):
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / "lease/provider.lock").write_bytes(b"0")
    return tmp_path


def _provider(root: Path, wire: FakeTransport) -> platform.DockerPlatformProvider:
    def resources() -> Any:
        host, vm = samples()
        current = wire.docker.container
        active = current is not None and current["State"]["Running"]
        return (
            replace(host, available_memory_bytes=GIB)
            if wire.waits and wire.fault == "midwait_drop"
            else host,
            replace(vm, active_motors=int(active)),
        )

    return platform.DockerPlatformProvider(
        transport=wire,
        files=FakeKernel(wire),
        storage=FakeStorage(wire),
        resources=resources,
        authorization=PERMIT,
        lease_root=root / "lease",
        runs_dir=root / "runs",
        sensors_dir=root / "sensors",
        images=IMAGES,
    )


def _run(root: Path, provider: platform.DockerPlatformProvider) -> Any:
    return analyze_sequential(
        root / "synthetic.pcap",
        Origin.LAB_SIMULATION,
        runs_dir=root / "runs",
        adapter=provider,
        ruleset="synthetic-platform",
    )


def _verbs(wire: FakeTransport, *verbs: str) -> list[tuple[str, ...]]:
    return [cmd for cmd in wire.calls if cmd[0] == "container" and cmd[1] in verbs]


def test_plat01_absolute_path_and_pin(workspace: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(EngineError, match="unsafe_platform_path"):
        transport._trusted_path(Path("docker"))
    executable = workspace / "docker"
    executable.write_bytes(b"synthetic docker executable")
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(
        transport.LocalDockerTransport,
        "_paths",
        lambda _: (_descriptor_stamp(executable), (0, 1, 0, 0, 0)),
    )
    with pytest.raises(EngineError, match="docker_executable_pin_mismatch"):
        transport.LocalDockerTransport(executable, "0" * 64, DAEMON, workspace)
    assert (
        transport.LocalDockerTransport(
            executable, hashlib.sha256(executable.read_bytes()).hexdigest(), DAEMON, workspace
        ).endpoint
        == DAEMON
    )


@pytest.mark.parametrize(
    "key", ["DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG", "LD_PRELOAD", "WSLENV"]
)
def test_plat02_rejects_environment(key: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(key, "synthetic override")
    with pytest.raises(EngineError, match="docker_environment_override"):
        transport._safe_environment()


@pytest.mark.parametrize("path", ["relative.sock", "//server/docker.sock", "/run/../docker.sock"])
def test_plat03_rejects_invalid_endpoints(path: str) -> None:
    with pytest.raises(EngineError, match="unsafe_docker_endpoint"):
        transport.LocalDockerEndpoint(PurePosixPath(path), DAEMON.daemon_id)


def test_plat03_04_pins_argv_and_blocks_live_mutations(
    workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = workspace / "docker"
    executable.write_bytes(b"docker")
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(transport, "_safe_environment", lambda: {"LANG": "C"})
    monkeypatch.setattr(
        transport.LocalDockerTransport,
        "_paths",
        lambda _: (_descriptor_stamp(executable), (0, 1, 0, 0, 0)),
    )
    paths: list[list[Any]] = [[], []]

    def fake_popen(args: list[str], **kwargs: Any) -> object:
        paths[0].extend(args)
        paths[1].append(kwargs)
        return object()

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    monkeypatch.setattr(transport, "_collect", lambda *args: DockerReply(0, b"{}"))
    binary = transport.LocalDockerTransport(
        executable, hashlib.sha256(b"docker").hexdigest(), DAEMON, workspace
    )
    with pytest.raises(EngineError, match="docker_runtime_locked"):
        binary.execute(("container", "create", "test"), timeout=1, max_bytes=50)
    with pytest.raises(EngineError, match="docker_runtime_locked"):
        binary.execute(("--context", "different", "info"), timeout=1, max_bytes=50)
    assert paths == [[], []]
    binary.execute(("info", "--format", "{{json .}}"), timeout=1, max_bytes=50)
    assert paths[0] == [
        str(executable),
        "--host",
        f"unix://{DAEMON.socket}",
        "--config",
        str(workspace),
        "info",
        "--format",
        "{{json .}}",
    ]
    assert paths[1][0]["shell"] is False
    assert paths[1][0]["start_new_session"] is True
    assert paths[1][0]["env"] == {"LANG": "C"}


@pytest.mark.parametrize(
    "fault", ["timeout", "stderr_limit", "combined_limit", "cancel", "success"]
)
def test_plat05_06_07_collect_guard(monkeypatch: pytest.MonkeyPatch, fault: str) -> None:
    stops, closed = [], []
    proc: Any = SimpleNamespace(
        stdout=SimpleNamespace(fileno=lambda: 11, close=lambda: closed.append(11)),
        stderr=SimpleNamespace(fileno=lambda: 12, close=lambda: closed.append(12)),
        wait=lambda timeout: 0,
    )
    monkeypatch.setattr(transport, "_stop_group", lambda process: stops.append(process))
    data = {11: deque([b"ok", b""]), 12: deque([b"", b""])}
    if fault == "stderr_limit":
        data[12] = deque([b"secret-long-error"])
    if fault == "combined_limit":
        data[12] = deque([b"err"])
    monkeypatch.setattr(os, "read", lambda fd, n: data[fd].popleft()[:n])

    class Selector:
        def __init__(self) -> None:
            self.entries: dict[Any, Any] = {}

        def __enter__(self) -> Any:
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def register(self, stream: Any, events: Any, captures: Any) -> None:
            self.entries[stream.fileno()] = SimpleNamespace(fileobj=stream, data=captures)

        def unregister(self, stream: Any) -> None:
            self.entries.pop(stream.fileno())

        def get_map(self) -> Any:
            return self.entries

        def select(self, remaining: Any) -> Any:
            if fault == "cancel":
                raise KeyboardInterrupt
            return [] if fault == "timeout" else [(item, 1) for item in self.entries.values()]

    monkeypatch.setattr(selectors, "DefaultSelector", Selector)
    if fault == "success":
        assert transport._collect(proc, 1, 4) == DockerReply(0, b"ok")
        assert stops == []
    else:
        error_type = {"timeout": subprocess.TimeoutExpired, "cancel": KeyboardInterrupt}.get(
            fault, EngineError
        )
        with pytest.raises(error_type) as err:
            transport._collect(proc, 1, 4)
        assert "secret" not in str(err.value)
        assert stops == [proc]
    assert closed == [11, 12]


@pytest.mark.parametrize(
    "fault",
    [
        "version",
        "windows",
        "cgroup_version",
        "rootless",
        "daemon_id",
        "missing_swap",
        "wrong_runtime",
        "missing_controller",
        "daemon",
    ],
)
def test_plat08_09_10_41_capability_failure(workspace: Path, fault: str) -> None:
    wire = FakeTransport(fault)
    with pytest.raises(EngineError), _provider(workspace, wire).reserve(SequentialLimits()):
        pytest.fail("capability mismatch admitted")
    assert _verbs(wire, "create", "start", "kill", "rm") == []


def test_plat11_12_13_14_resource_snapshots() -> None:
    host, vm = samples()
    total, available = platform._mem_kib("MemTotal: 4194304 kB\nMemAvailable: 3145728 kB\n")
    assert (total, available) == (vm.memory_limit_bytes, vm.available_memory_bytes)
    assert host.total_memory_bytes != vm.memory_limit_bytes
    decision = platform.assess_pilot(host, vm, PERMIT, SequentialLimits(), now=host.sampled_at)
    assert decision.eligible
    assert decision.runtime_enabled is False


@pytest.mark.skipif(sys.platform != "win32", reason="the host probe exists only on Windows")
def test_plat11_windows_counter_units(workspace: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ticks = iter(((500, 900, 100), (550, 1000, 150)))

    def times(idle: Any, kernel: Any, user: Any) -> int:
        for pointer, count in zip((idle, kernel, user), next(ticks), strict=True):
            pointer._obj.dwLowDateTime = count
        return 1

    def memory(out: Any, _size: Any) -> int:
        data = out._obj
        data.page_size = 4096
        data.physical = 4_194_304
        data.available = 1_310_720
        data.commit = 1_048_576
        data.commit_limit = 3_145_728
        return 1

    def working_set(_handle: Any, out: Any, _size: Any) -> int:
        out._obj.ws = 65 * MIB
        return 1

    def get_handle() -> int:
        return -1

    libraries = {
        "kernel32": SimpleNamespace(GetSystemTimes=times, GetCurrentProcess=get_handle),
        "psapi": SimpleNamespace(GetPerformanceInfo=memory, GetProcessMemoryInfo=working_set),
    }
    monkeypatch.setattr(ctypes, "WinDLL", lambda name, **_: libraries[name], raising=False)
    result = platform.WindowsHostProbe(workspace).snapshot()
    assert result.total_memory_bytes == 16 * GIB
    assert result.available_memory_bytes == 5 * GIB
    assert result.commit_bytes == 4 * GIB
    assert result.commit_limit_bytes == 12 * GIB
    assert result.probe_working_set_bytes == 65 * MIB
    assert result.cpu_percent == pytest.approx(100 * 2 / 3)


@pytest.mark.parametrize(
    ("target", "field", "value", "issue"),
    [
        ("host", "available_memory_bytes", 3 * GIB, "host_memory"),
        ("host", "commit_bytes", 12 * GIB, "host_memory"),
        ("host", "cpu_percent", 76, "host_cpu"),
        ("host", "disk_free_bytes", GIB, "workspace_disk"),
        ("vm", "disk_free_bytes", GIB, "workspace_disk"),
        ("vm", "available_memory_bytes", GIB, "vm_memory"),
        ("vm", "memory_limit_bytes", 2 * GIB, "vm_memory"),
        ("vm", "reserved_bytes", 2 * GIB, "vm_memory"),
        ("vm", "active_motors", 1, "vm_motor_state"),
        ("vm", "controllers", frozenset({"cpu"}), "vm_controllers"),
    ],
)
def test_plat15_independent_admission(target: str, field: str, value: Any, issue: str) -> None:
    host, vm = samples()
    if target == "host":
        host = replace(host, **{field: value})
    else:
        vm = replace(vm, **{field: value})
    out = platform.assess_pilot(host, vm, PERMIT, SequentialLimits(), now=host.sampled_at)
    assert issue in out.issues
    assert out.runtime_enabled is False


@pytest.mark.parametrize(
    "fault", ["stale_host", "stale_vm", "wrong_phase", "unapproved", "not_lab"]
)
def test_plat15_fresh_and_authorized(fault: str) -> None:
    host, vm = samples()
    permit = PERMIT
    if fault == "stale_host":
        host = replace(host, sampled_at=host.sampled_at - 6)
    if fault == "stale_vm":
        vm = replace(vm, sampled_at=vm.sampled_at + 6)
    if fault == "wrong_phase":
        permit = replace(PERMIT, phase="4M-A3.1")
    if fault == "unapproved":
        permit = replace(PERMIT, approved=False)
    if fault == "not_lab":
        permit = replace(PERMIT, lab_only=False)
    assert not platform.assess_pilot(
        host, vm, permit, SequentialLimits(), now=time.monotonic()
    ).eligible


@pytest.mark.parametrize(
    "fault",
    [
        "image",
        "image_mutation",
        "mount",
        "shared",
        "quota_absent",
        "network",
        "memory",
        "swap",
        "cpu",
        "pids",
        "root",
        "privileged",
        "caps",
        "user",
        "restart",
        "foreign",
        "id_swap",
        "missing_inspect",
        "post_start_inspect",
        "container_runtime",
    ],
)
def test_plat16_to_29_and_42_43_inspect_policy(workspace: Path, fault: str) -> None:
    wire = FakeTransport(fault)
    with pytest.raises(EngineError):
        _run(workspace, _provider(workspace, wire))
    assert len(_verbs(wire, "start")) == (1 if fault == "post_start_inspect" else 0)
    assert not list((workspace / "runs").rglob("handoff.json"))


@pytest.mark.parametrize(
    "fault",
    [
        "memory.max",
        "memory.swap.max",
        "cpu.max",
        "pids.max",
        "foreign_cgroup",
        "foreign_pid",
        "traversal",
        "pid_recycled",
        "missing_value",
    ],
)
def test_plat30_to_35_cgroup_readback(workspace: Path, fault: str) -> None:
    wire = FakeTransport(fault)
    with pytest.raises(EngineError):
        _run(workspace, _provider(workspace, wire))
    assert len(_verbs(wire, "start", "kill", "rm")) == 3
    assert not list((workspace / "runs").rglob("handoff.json"))


def test_plat35_nofollow_components(monkeypatch: pytest.MonkeyPatch) -> None:
    opened = []
    monkeypatch.setattr(os, "O_DIRECTORY", 0x1000, raising=False)
    monkeypatch.setattr(os, "O_NOFOLLOW", 0x2000, raising=False)
    monkeypatch.setattr(os, "O_CLOEXEC", 0x4000, raising=False)

    def open_stub(path: str, flags: int, *, dir_fd: Any = None) -> Any:
        assert flags & 0x2000
        opened.append((str(path), dir_fd))
        if path == "redirect":
            raise OSError("synthetic link refusal")
        return len(opened) + 100

    monkeypatch.setattr(os, "open", open_stub)
    monkeypatch.setattr(os, "close", lambda _: None)
    with (
        pytest.raises(OSError, match="synthetic link refusal"),
        platform._directory(cast(Path, PurePosixPath("/fake")), ("redirect",)),
    ):
        pytest.fail("a redirected cgroup component opened")
    assert opened[-1] == ("redirect", 102)


def test_plat35_noncanonical_cgroup_never_opens_host_file(monkeypatch: pytest.MonkeyPatch) -> None:
    files = object.__new__(platform.NativeCgroupFiles)

    def forbidden(*args: Any) -> None:
        pytest.fail("arbitrary cgroup path reached filesystem")

    monkeypatch.setattr(platform, "_read_file", forbidden)
    with pytest.raises(EngineError, match="invalid_cgroup_path"):
        files.read(("user.slice", "unrelated.scope"), "memory.max")
    with pytest.raises(EngineError, match="invalid_cgroup_file"):
        files.read((), "memory.max")


@pytest.mark.parametrize(
    "fault",
    [
        "nonzero",
        "running",
        "residue",
        "cgroup_residue",
        "mount_residue",
        "kill_stuck",
        "timeout",
        "rm_failure",
        "start_error",
        "midwait_drop",
    ],
)
def test_plat36_to_38_and_44_cleanup(
    workspace: Path, fault: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    wire = FakeTransport(fault)
    if fault in {"kill_stuck", "timeout"}:
        ticks = iter((0.0, 0.0, 121.0))
        monkeypatch.setattr(platform, "monotonic", lambda: next(ticks))
    with pytest.raises(EngineError):
        _run(workspace, _provider(workspace, wire))
    assert len(_verbs(wire, "create")) == 1
    assert not list((workspace / "runs").rglob("handoff.json"))
    if fault in {"residue", "cgroup_residue", "mount_residue", "kill_stuck", "rm_failure"}:
        assert (workspace / "lease/docker-sequential.lock").is_dir()
    if fault in {"midwait_drop", "timeout"}:
        assert wire.waits == 1
        assert len(_verbs(wire, "kill", "rm")) == 2


def test_plat39_independent_lock_handles(workspace: Path) -> None:
    first = _provider(workspace, FakeTransport())
    second = _provider(workspace, FakeTransport())
    with (
        first.reserve(SequentialLimits()),
        pytest.raises(EngineError, match="platform_lease_busy"),
        second.reserve(SequentialLimits()),
    ):
        pytest.fail("two independent handles held the same daemon lease")
    with second.reserve(SequentialLimits()) as session:
        assert session.idle()


def test_plat40_stale_and_replaced_lease(workspace: Path) -> None:
    stale = workspace / "lease/docker-sequential.lock"
    stale.mkdir()
    with (
        pytest.raises(EngineError, match="docker_lease_unavailable"),
        _provider(workspace, FakeTransport()).reserve(SequentialLimits()),
    ):
        pytest.fail("stale lease admitted")
    stale.rmdir()
    provider = _provider(workspace, FakeTransport())
    with provider.reserve(SequentialLimits()):
        stale.rename(stale.with_name("other"))
        stale.mkdir()
        with pytest.raises(EngineError, match="lease_identity_changed"):
            provider.execute(
                ["docker", "info", "--format", "{{json .}}"], timeout=1, max_bytes=100, shell=False
            )
    assert (workspace / "lease/platform.quarantine").is_file()
    with (
        pytest.raises(EngineError, match="platform_lease_quarantined"),
        _provider(workspace, FakeTransport()).reserve(SequentialLimits()),
    ):
        pytest.fail("changed lease was adopted")


def test_plat45_cancellation_cleanup(workspace: Path) -> None:
    wire = FakeTransport("cancel")
    with pytest.raises(KeyboardInterrupt):
        _run(workspace, _provider(workspace, wire))
    assert len(_verbs(wire, "kill", "rm")) == 2
    assert not (workspace / "lease/docker-sequential.lock").exists()


def test_plat46_47_order_and_handoff(workspace: Path) -> None:
    wire = FakeTransport()
    provider = _provider(workspace, wire)
    result = _run(workspace, provider)
    states = [(event.engine, event.state) for event in provider.transitions]
    assert states.index((Engine.SURICATA, "RESOURCE_RELEASED")) < states.index(
        (Engine.SURICATA, "EVIDENCE_VERIFIED")
    )
    assert states.index((Engine.SURICATA, "EVIDENCE_VERIFIED")) < states.index(
        (Engine.ZEEK, "CREATED")
    )
    assert states.index((Engine.ZEEK, "RUNNING")) < states.index((Engine.ZEEK, "RESOURCE_RELEASED"))
    payload = json.loads(result.manifest.read_text(encoding="utf8"))
    assert payload["pcap"]["sha256"] == payload["capture_id"]
    assert [stage["engine"] for stage in payload["engines"]] == ["suricata", "zeek"]
    assert payload["status"] == "accepted"


def test_plat47_rejects_changed_first_engine_output(workspace: Path) -> None:
    wire = FakeTransport("tamper")
    with pytest.raises(EngineError):
        _run(workspace, _provider(workspace, wire))
    assert len(_verbs(wire, "create")) == 2
    assert not list((workspace / "runs").rglob("handoff.json"))


def test_plat48_50_no_cli_provider_or_live_dependencies(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def forbidden(*args: Any, **kwargs: Any) -> None:
        pytest.fail("live function reached")

    for name in ("get_settings", "get_ingest_settings", "_redis", "create_engine"):
        monkeypatch.setattr(cli, name, forbidden)
    monkeypatch.setattr(os, "environ", {})
    monkeypatch.setattr(platform.DockerPlatformProvider, "reserve", forbidden)
    assert (
        cli.main(
            [
                "analyze",
                "toy.pcap",
                "--classification",
                "lab_fixture",
                "--engine-mode",
                "sequential",
            ]
        )
        == 3
    )
    assert json.loads(capsys.readouterr().out)["code"] == "sequential_runner_unavailable"
