"""Docker lifecycle for the sequential adapter. No default Docker transport."""

from __future__ import annotations

import json
import math
import os
import re
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path, PurePosixPath
from subprocess import TimeoutExpired
from threading import Lock
from typing import Any, Literal, Protocol
from uuid import uuid4

from agnobet_ingest.config import SURICATA_IMAGE, ZEEK_IMAGE
from agnobet_ingest.engines import Engine, EngineError, EngineResult, EngineStatus, engine_user
from agnobet_ingest.normalize import MAX_LINE_BYTES
from agnobet_ingest.sequential import (
    _ALLOWED,
    _VERSION,
    OfflineScope,
    SequentialLimits,
    StageRequest,
    StageResult,
    _check_input,
    _checked_reader,
    _file_stat,
    _local_path,
    _snapshot,
)

_MANAGED = "org.agnobet.sequential"
_ID = re.compile(r"[a-f0-9]{64}")
_DIGEST = re.compile(r"sha256:[a-f0-9]{64}")
_SOURCE = re.compile(r"/[A-Za-z0-9_. /-]+")
_EXIT = re.compile(rb"[0-9]{1,3}")
_REPOS = {Engine.SURICATA: SURICATA_IMAGE.split(":")[0], Engine.ZEEK: ZEEK_IMAGE.split(":")[0]}
_PERIOD = 100_000
_CONTROL_TIMEOUT = 10.0
_REPLY_BYTES = 128 * 1024


def _error(code: str) -> EngineError:
    return EngineError(code, code)


@dataclass(frozen=True, slots=True)
class DockerReply:
    returncode: int
    stdout: bytes


@dataclass(frozen=True, slots=True)
class DockerMountSources:
    """Canonical absolute Linux daemon paths for the three attested host directories."""

    capture: str
    sensors: str
    output: str


@dataclass(frozen=True, slots=True)
class DockerCgroupLimits:
    """Readback of the owned cgroup v2 memory.max, swap.max, cpu.max and pids.max."""

    memory_bytes: int
    swap_bytes: int
    cpu_quota: int
    cpu_period: int
    pids: int


class DockerPlatform(Protocol):
    """Trusted, explicitly provisioned boundary pinned to one local Linux daemon.

    All calls use the same verified endpoint and sanitized environment. The
    transport applies the wall clock and reply bounds while reading, including
    stderr, and terminates and reaps its own CLI process on interruption.
    The privileged readbacks are bounded and raise on unavailable evidence.
    """

    def execute(
        self, argv: list[str], *, timeout: float, max_bytes: int, shell: Literal[False]
    ) -> DockerReply: ...

    def verify_daemon(self, limits: SequentialLimits) -> None:
        """Require a local isolated daemon, supported Linux cgroups and mount policy."""

    def prepare_mounts(
        self, request: StageRequest, sensors: Path, limits: SequentialLimits
    ) -> DockerMountSources:
        """Prove host-to-daemon mapping, private ACLs and bounded, stage-local writes.

        Output quota covers bytes and entries while the engine writes and stays
        active through handoff. Config, input and output have disjoint daemon
        mounts. Raise on missing filesystem or quota evidence.
        """

    def read_cgroup(self, container_id: str) -> DockerCgroupLimits:
        """Read the running container's actual cgroup v2 limits by verified identity."""

    def verify_released(self, container_id: str) -> None:
        """Verify release of the container's processes, cgroup and scratch mounts."""


@dataclass(frozen=True, slots=True)
class DockerImage:
    """Immutable, provisioned repository digest, image config ID and verified version."""

    digest: str
    image_id: str
    version: str

    def reference(self, engine: Engine) -> str:
        if (
            not _DIGEST.fullmatch(self.digest)
            or not _DIGEST.fullmatch(self.image_id)
            or not _VERSION.fullmatch(self.version)
        ):
            raise _error("invalid_docker_image")
        return f"{_REPOS[engine]}@{self.digest}"


def _cpu_quota(limits: SequentialLimits) -> int:
    if not math.isfinite(limits.cpu_cores) or not 0.01 <= limits.cpu_cores <= 1:
        raise _error("invalid_docker_limits")
    quota = int(Decimal(str(limits.cpu_cores)) * _PERIOD)
    if not (
        limits.active_engines == 1
        and 0 < limits.process_limit <= 64
        and 6 * 1024**2 <= limits.scratch_bytes <= 32 * 1024**2
        and limits.scratch_bytes <= limits.memory_bytes <= 512 * 1024**2
        and 0 < limits.timeout_seconds <= 120
        and 0 < limits.file_bytes <= limits.output_bytes <= 16 * 1024**2
        and 0 < limits.output_records <= 10_000
    ):
        raise _error("invalid_docker_limits")
    return quota


def _canonical_source(value: str) -> PurePosixPath:
    path = PurePosixPath(value)
    if (
        not _SOURCE.fullmatch(value)
        or value.startswith("//")
        or ".." in path.parts
        or str(path) != value
    ):
        raise _error("unsafe_docker_mount")
    return path


def _json_object(raw: bytes) -> dict[str, Any]:
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("duplicate Docker inspect field")
        return result

    try:
        data = json.loads(raw, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise _error("invalid_docker_reply") from None
    if not isinstance(data, dict):
        raise _error("invalid_docker_reply")
    return data


def _exact(fields: Any, required: Mapping[str, Any]) -> bool:
    return isinstance(fields, dict) and all(
        key in fields and type(fields[key]) is type(value) and fields[key] == value
        for key, value in required.items()
    )


@dataclass(frozen=True, slots=True)
class _Launch:
    name: str
    request: StageRequest
    image: DockerImage
    sources: DockerMountSources
    limits: SequentialLimits
    nonce: str

    @property
    def reference(self) -> str:
        return self.image.reference(self.request.engine)

    @property
    def labels(self) -> dict[str, str]:
        return {
            _MANAGED: "v1",
            f"{_MANAGED}.run": self.request.scope.run_id.hex,
            f"{_MANAGED}.token": self.nonce,
            f"{_MANAGED}.engine": self.request.engine.value,
            f"{_MANAGED}.capture": self.request.scope.pcap.sha256,
        }

    @property
    def mounts(self) -> tuple[tuple[str, str, bool], ...]:
        return (
            (self.sources.capture, "/input", False),
            (self.sources.sensors, "/agnobet", False),
            (self.sources.output, "/output", True),
        )

    @property
    def workdir(self) -> str:
        return "/output" if self.request.engine is Engine.ZEEK else "/"

    @property
    def scratch(self) -> tuple[dict[str, str], int]:
        # shm, /tmp and Suricata's two stock locations share the scratch budget.
        section = self.limits.scratch_bytes // 4
        shm = section
        dirs = {"/tmp": section}  # noqa: S108 - size-limited container tmpfs
        if self.request.engine is Engine.SURICATA:
            dirs |= {"/var/run/suricata": section, "/var/log/suricata": section}
        return ({path: f"rw,noexec,nosuid,nodev,size={size}" for path, size in dirs.items()}, shm)

    @property
    def engine_args(self) -> list[str]:
        if self.request.engine is Engine.SURICATA:
            return [
                "-c", "/etc/suricata/suricata.yaml",
                "--include", "/agnobet/agnobet-overrides.yaml",
                "-S", "/agnobet/rules/agnobet-fixture.rules",
                "--init-errors-fatal", "--runmode", "single",
                "-r", "/input/capture.pcap", "-l", "/output",
            ]  # fmt: skip
        return ["-C", "-r", "/input/capture.pcap", "/agnobet/agnobet.zeek"]

    def command(self) -> list[str]:
        if not re.fullmatch(r"agnobet-seq-(suricata|zeek)-[a-f0-9]{32}-[a-f0-9]{32}", self.name):
            raise _error("invalid_docker_name")
        tmpfs, shm = self.scratch
        args = [
            "container", "create", "--pull", "never", "--name", self.name,
            "--platform", "linux", "--network", "none", "--read-only", "--restart", "no",
            "--no-healthcheck", "--log-driver", "none", "--ipc", "private",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
            "--user", engine_user(self.request.engine), "--workdir", self.workdir,
            "--memory", str(self.limits.memory_bytes),
            "--memory-swap", str(self.limits.memory_bytes),
            "--cpu-period", str(_PERIOD), "--cpu-quota", str(_cpu_quota(self.limits)),
            "--pids-limit", str(self.limits.process_limit), "--shm-size", str(shm),
        ]  # fmt: skip
        for key, value in self.labels.items():
            args.extend(("--label", f"{key}={value}"))
        paths = [_canonical_source(source) for source, _, _ in self.mounts]
        for index, lhs in enumerate(paths):
            if any(lhs == rhs or lhs in rhs.parents or rhs in lhs.parents for rhs in paths[:index]):
                raise _error("overlapping_docker_mounts")
        for source, target, writable in self.mounts:
            spec = f"type=bind,source={source},target={target},bind-recursive=disabled"
            args.extend(("--mount", spec if writable else f"{spec},readonly"))
        for path, options in tmpfs.items():
            args.extend(("--tmpfs", f"{path}:{options}"))
        return [*args, "--entrypoint", self.request.engine.value, self.reference, *self.engine_args]

    def verify_policy(self, container: dict[str, Any]) -> None:
        engine = self.request.engine
        config = container.get("Config")
        if not _exact(
            config,
            {
                "User": engine_user(engine),
                "Entrypoint": [engine.value],
                "Cmd": self.engine_args,
                "WorkingDir": self.workdir,
                "Healthcheck": {"Test": ["NONE"]},
                "OpenStdin": False,
                "Tty": False,
            },
        ):
            raise _error("docker_config_mismatch")
        host = container.get("HostConfig")
        if not isinstance(host, dict):
            raise _error("docker_policy_mismatch")
        tmpfs, shm = self.scratch
        if not _exact(
            host,
            {
                "Memory": self.limits.memory_bytes,
                "MemorySwap": self.limits.memory_bytes,
                "CpuPeriod": _PERIOD,
                "CpuQuota": _cpu_quota(self.limits),
                "NanoCpus": 0,
                "PidsLimit": self.limits.process_limit,
                "NetworkMode": "none",
                "ReadonlyRootfs": True,
                "Privileged": False,
                "CapDrop": ["ALL"],
                "SecurityOpt": ["no-new-privileges:true"],
                "AutoRemove": False,
                "RestartPolicy": {"Name": "no", "MaximumRetryCount": 0},
                "PublishAllPorts": False,
                "IpcMode": "private",
                "PidMode": "",
                "UTSMode": "",
                "ShmSize": shm,
                "Tmpfs": tmpfs,
                "LogConfig": {"Type": "none", "Config": {}},
            },
        ):
            raise _error("docker_policy_mismatch")
        if any(
            host.get(name)
            for name in (
                "Binds",
                "VolumesFrom",
                "Devices",
                "DeviceRequests",
                "DeviceCgroupRules",
                "CapAdd",
                "PortBindings",
                "Links",
                "OomKillDisable",
            )
        ):
            raise _error("docker_policy_mismatch")
        networks = container.get("NetworkSettings")
        if not isinstance(networks, dict):
            raise _error("docker_policy_mismatch")
        attached = networks.get("Networks")
        if not isinstance(attached, dict) or any(key != "none" for key in attached):
            raise _error("docker_policy_mismatch")
        self._verify_mounts(host.get("Mounts"), container.get("Mounts"))

    def _verify_mounts(self, planned: Any, observed: Any) -> None:
        if not isinstance(planned, list) or len(planned) != len(self.mounts):
            raise _error("docker_mount_mismatch")
        if not isinstance(observed, list) or len(observed) != len(self.mounts):
            raise _error("docker_mount_mismatch")
        for source, target, writable in self.mounts:
            if not any(
                _exact(mount, {"Type": "bind", "Source": source, "Target": target})
                and mount.get("ReadOnly", False) is (not writable)
                and _exact(mount.get("BindOptions"), {"NonRecursive": True})
                and mount["BindOptions"].get("Propagation", "rprivate") in ("rprivate", "")
                and not mount["BindOptions"].get("CreateMountpoint", False)
                for mount in planned
            ) or not any(
                _exact(
                    mount,
                    {
                        "Type": "bind",
                        "Source": source,
                        "Destination": target,
                        "RW": writable,
                        "Propagation": "rprivate",
                    },
                )
                for mount in observed
            ):
                raise _error("docker_mount_mismatch")


def _state(container: dict[str, Any]) -> dict[str, Any]:
    value = container.get("State")
    if (
        not isinstance(value, dict)
        or not all(
            type(value.get(key)) is bool
            for key in ("Running", "Restarting", "Paused", "Dead", "OOMKilled")
        )
        or value["Restarting"]
        or value["Paused"]
        or value["Dead"]
        or type(value.get("Pid")) is not int
        or type(value.get("ExitCode")) is not int
        or not 0 <= value["ExitCode"] <= 255
        or not isinstance(value.get("Error"), str)
        or value.get("Status") not in ("created", "running", "exited")
        or value["Running"] != (value["Status"] == "running")
        or (value["Pid"] <= 0 if value["Running"] else value["Pid"] != 0)
        or not _exact(container, {"RestartCount": 0})
    ):
        raise _error("docker_state_uncertain")
    return value


def _record(path: Path, value: str) -> None:
    with path.open("x", encoding="utf-8") as stream:
        stream.write(value)
        stream.flush()
        os.fsync(stream.fileno())


def _records(request: StageRequest, limits: SequentialLimits) -> dict[str, int]:
    counts: dict[str, int] = {}
    total = records = 0
    for path in _local_path(request.output_dir).iterdir():
        if path.name not in _ALLOWED[request.engine]:
            raise _error("unexpected_docker_output")
        metadata = _file_stat(path)
        total += metadata.st_size
        if metadata.st_size > limits.file_bytes or total > limits.output_bytes:
            raise _error("docker_output_limit")
        if not (
            path.name == "eve.json" or (request.engine is Engine.ZEEK and path.suffix == ".log")
        ):
            continue
        size = count = 0
        with _checked_reader(path, metadata, "docker_output_changed") as stream:
            while line := stream.readline(MAX_LINE_BYTES + 3):
                size += len(line)
                records += 1
                count += 1
                if size > metadata.st_size or records > limits.output_records:
                    raise _error("docker_output_limit")
        if size != metadata.st_size:
            raise _error("docker_output_changed")
        counts[path.name] = count
    return counts


class DockerSequentialAdapter:
    """Bridges one local daemon to the sequential pipeline with a persistent lease.

    The caller provisions one private lease root per daemon, shared by every
    adapter instance. There is no environment discovery or product CLI binding.
    """

    def __init__(
        self,
        *,
        platform: DockerPlatform,
        images: Mapping[Engine, DockerImage],
        sensors_dir: Path,
        runs_dir: Path,
        lease_root: Path,
    ) -> None:
        self._platform = platform
        self._images = dict(images)
        self._sensors_dir = sensors_dir
        self._runs_dir = runs_dir
        self._lease_root = lease_root

    @contextmanager
    def reserve(self, limits: SequentialLimits) -> Iterator[_DockerSession]:
        _cpu_quota(limits)
        if set(self._images) != set(Engine):
            raise _error("invalid_docker_image")
        for engine, image in self._images.items():
            image.reference(engine)
        root = _local_path(self._lease_root)
        if not root.is_dir() or not _local_path(self._runs_dir).is_dir():
            raise _error("invalid_docker_root")
        lock = root / "docker-sequential.lock"
        try:
            lock.mkdir(mode=0o700)
        except FileExistsError:
            raise _error("docker_lease_unavailable") from None
        session = _DockerSession(self, lock, limits)
        try:
            self._platform.verify_daemon(limits)
            session.check_no_orphans()
            yield session
        finally:
            session.close()
            if session.idle():
                lock.rmdir()


class _DockerSession:
    def __init__(
        self, adapter: DockerSequentialAdapter, lock: Path, limits: SequentialLimits
    ) -> None:
        self._adapter = adapter
        self._lock = lock
        self._limits = limits
        self._scope: OfflineScope | None = None
        self._first: tuple[StageRequest, EngineResult, dict[str, Any]] | None = None
        self._completed = 0
        self._busy = False
        self._gate = Lock()
        self._quarantined = False
        self._closed = False

    def idle(self) -> bool:
        return not self._busy and not self._quarantined

    def close(self) -> None:
        self._closed = True

    def _call(self, *args: str, timeout: float = _CONTROL_TIMEOUT) -> bytes:
        if not math.isfinite(timeout) or timeout <= 0:
            raise TimeoutExpired("docker", timeout)
        try:
            reply = self._adapter._platform.execute(
                ["docker", *args], timeout=timeout, max_bytes=_REPLY_BYTES, shell=False
            )
        except TimeoutExpired:
            raise
        except Exception:
            raise _error("docker_cli_failed") from None
        if reply.returncode != 0 or len(reply.stdout) > _REPLY_BYTES:
            raise _error("docker_cli_failed")
        return reply.stdout

    def _list(self, filter_by: str) -> bytes:
        return self._call(
            "container", "ls", "--all", "--no-trunc", "--quiet", "--filter", filter_by
        )

    def check_no_orphans(self) -> None:
        try:
            if self._list(f"label={_MANAGED}=v1").strip():
                raise _error("docker_orphan_detected")
        except BaseException:
            self._quarantined = True
            raise

    def _owned(
        self, container_id: str, launch: _Launch, timeout: float = _CONTROL_TIMEOUT
    ) -> dict[str, Any]:
        if not _ID.fullmatch(container_id):
            raise _error("invalid_container_id")
        view = _json_object(
            self._call(
                "container", "inspect", "--format", "{{json .}}", container_id, timeout=timeout
            )
        )
        config = view.get("Config")
        if not _exact(
            view, {"Id": container_id, "Name": f"/{launch.name}", "Image": launch.image.image_id}
        ):
            raise _error("docker_ownership_mismatch")
        if (
            not isinstance(config, dict)
            or not _exact(config, {"Image": launch.reference})
            or not _exact(config.get("Labels"), launch.labels)
        ):
            raise _error("docker_ownership_mismatch")
        return view

    def _remove(self, container_id: str, launch: _Launch) -> None:
        # Fresh identity checks at each mutation. Never resolve a target by name.
        state = _state(self._owned(container_id, launch))
        if state["Running"]:
            self._call("container", "kill", "--signal", "KILL", container_id)
            state = _state(self._owned(container_id, launch))
        if state["Running"] or state["Status"] not in ("created", "exited"):
            raise _error("docker_cleanup_uncertain")
        self._call("container", "rm", container_id)
        if self._list(f"id={container_id}").strip():
            raise _error("docker_cleanup_uncertain")
        self._adapter._platform.verify_released(container_id)

    def _plan(self, request: StageRequest) -> _Launch:
        if self._scope is not None and self._scope != request.scope:
            raise _error("docker_scope_mismatch")
        if not _ID.fullmatch(request.scope.pcap.sha256):
            raise _error("docker_scope_mismatch")
        root = _local_path(self._adapter._runs_dir)
        run = root / request.scope.run_id.hex
        input_path = _local_path(request.input_path)
        output = _local_path(request.output_dir)
        sensors = _local_path(self._adapter._sensors_dir / request.engine.value)
        if (
            input_path != run / "input" / "capture.pcap"
            or input_path != request.scope.pcap.path
            or output != run / request.engine.value
            or not output.is_dir()
            or not sensors.is_dir()
            or set(input_path.parent.iterdir()) != {input_path}
            or any(output.iterdir())
        ):
            raise _error("unsafe_docker_mount")
        _check_input(request)
        sources = self._adapter._platform.prepare_mounts(request, sensors, self._limits)
        token = uuid4().hex
        return _Launch(
            f"agnobet-seq-{request.engine.value}-{request.scope.run_id.hex}-{token}",
            request,
            self._adapter._images[request.engine],
            sources,
            self._limits,
            token,
        )

    def run(self, request: StageRequest) -> StageResult:
        if not self._gate.acquire(blocking=False):
            raise _error("invalid_docker_stage")
        try:
            return self._run_reserved(request)
        finally:
            self._gate.release()

    def _run_reserved(self, request: StageRequest) -> StageResult:
        order = (Engine.SURICATA, Engine.ZEEK)
        if (
            self._closed
            or not self.idle()
            or self._completed >= 2
            or order[self._completed] is not request.engine
        ):
            raise _error("invalid_docker_stage")
        self._busy = True
        try:
            self.check_no_orphans()
            if self._first is not None:
                prior_request, prior_process, prior_snapshot = self._first
                if _snapshot(prior_request, prior_process, 1, self._limits) != prior_snapshot:
                    raise _error("docker_prior_output_changed")
            result = self._run(request)
            if result.process.status is EngineStatus.SUCCEEDED:
                _check_input(request)
                snapshot = _snapshot(request, result.process, self._completed + 1, self._limits)
                if self._completed == 0:
                    self._first = (request, result.process, snapshot)
        except BaseException:
            self._closed = True
            raise
        finally:
            self._busy = False
        if result.process.status is EngineStatus.SUCCEEDED:
            self._scope = request.scope
            self._completed += 1
        else:
            self._closed = True
        return result

    def _run(self, request: StageRequest) -> StageResult:
        launch = self._plan(request)
        args = launch.command()
        start = time.monotonic()

        def budget() -> float:
            return min(_CONTROL_TIMEOUT, self._limits.timeout_seconds - (time.monotonic() - start))

        image = _json_object(
            self._call(
                "image", "inspect", "--format", "{{json .}}", launch.reference, timeout=budget()
            )
        )
        if (
            not _exact(image, {"Id": launch.image.image_id, "Os": "linux"})
            or not isinstance(image.get("RepoDigests"), list)
            or launch.reference not in image["RepoDigests"]
            or not isinstance(image.get("Config"), dict)
            or image["Config"].get("Volumes")
        ):
            raise _error("docker_image_mismatch")

        # Record the attempt before create. A lost reply can leave a container
        # behind. It cannot safely be adopted by name, so the lease stays locked.
        attempt = self._lock / "attempt.json"
        cid_path = self._lock / "container-id"
        self._quarantined = True
        _record(
            attempt,
            json.dumps({"name": launch.name, "labels": launch.labels, "image": launch.reference}),
        )
        cid = ""
        status = EngineStatus.FAILED
        exit_code: int | None = None
        try:
            candidate = self._call(*args, timeout=budget()).strip().decode("ascii", "replace")
            if not _ID.fullmatch(candidate):
                raise _error("invalid_container_id")
            cid = candidate
            _record(cid_path, cid)
            created = self._owned(cid, launch, budget())
            launch.verify_policy(created)
            state = _state(created)
            if state["Status"] != "created" or state["Error"] or state["OOMKilled"]:
                raise _error("docker_state_uncertain")

            self._call("container", "start", cid, timeout=budget())
            running = self._owned(cid, launch, budget())
            launch.verify_policy(running)
            state = _state(running)
            if state["Status"] != "running" or state["Error"] or state["OOMKilled"]:
                raise _error("docker_runtime_limits_unverified")
            expected = DockerCgroupLimits(
                self._limits.memory_bytes,
                0,
                _cpu_quota(self._limits),
                _PERIOD,
                self._limits.process_limit,
            )
            if self._adapter._platform.read_cgroup(cid) != expected:
                raise _error("docker_cgroup_mismatch")
            wait = self._call(
                "container",
                "wait",
                cid,
                timeout=self._limits.timeout_seconds - (time.monotonic() - start),
            ).strip()
            exited = self._owned(cid, launch, budget())
            launch.verify_policy(exited)
            state = _state(exited)
            if (
                not _EXIT.fullmatch(wait)
                or state["Status"] != "exited"
                or int(wait) != state["ExitCode"]
                or state["Error"]
                or state["OOMKilled"]
            ):
                raise _error("docker_exit_unverified")
            exit_code = state["ExitCode"]
            status = EngineStatus.SUCCEEDED if exit_code == 0 else EngineStatus.FAILED
        except TimeoutExpired:
            if not cid:
                raise _error("docker_create_uncertain") from None
            status = EngineStatus.TIMED_OUT
        finally:
            if cid:
                self._remove(cid, launch)
                cid_path.unlink()
                attempt.unlink()
                self._quarantined = False

        duration = time.monotonic() - start
        if duration > self._limits.timeout_seconds:
            status = EngineStatus.TIMED_OUT
        counts = _records(request, self._limits) if status is EngineStatus.SUCCEEDED else {}
        scope = request.scope
        return StageResult(
            scope.run_id,
            scope.pcap.sha256,
            scope.capture_domain,
            EngineResult(
                request.engine,
                launch.image.version,
                status,
                exit_code,
                duration,
                request.output_dir,
                counts,
                None if status is EngineStatus.SUCCEEDED else status.value,
            ),
        )
