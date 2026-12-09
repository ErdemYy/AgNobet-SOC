"""Pinned local Docker CLI transport. A3.1 permits real read-only queries only."""

from __future__ import annotations

import contextlib
import hashlib
import math
import os
import re
import selectors
import signal
import stat
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from agnobet_ingest.docker_sequential import _ID, DockerReply, _error

_IMAGE_REF = re.compile(r"agnobet-(?:suricata|zeek)@sha256:[a-f0-9]{64}")
_DAEMON_ID = re.compile(r"[A-Za-z0-9:.-]{12,128}")
_ENV = {"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin"}
_FORMAT = ("--format", "{{json .}}")


@dataclass(frozen=True, slots=True)
class LocalDockerEndpoint:
    socket: PurePosixPath
    daemon_id: str

    def __post_init__(self) -> None:
        if (
            not self.socket.is_absolute()
            or self.socket.anchor != "/"
            or ".." in self.socket.parts
            or not re.fullmatch(r"/[A-Za-z0-9/_.-]+\.sock", str(self.socket))
            or not _DAEMON_ID.fullmatch(self.daemon_id)
        ):
            raise _error("unsafe_docker_endpoint")


def _safe_environment() -> dict[str, str]:
    if any(
        key.upper().startswith(("DOCKER_", "LD_", "DYLD_"))
        or key.upper() in {"CONTAINER_HOST", "WSLENV", "XDG_CONFIG_HOME"}
        for key in os.environ
    ):
        raise _error("docker_environment_override")
    return dict(_ENV)


def _trusted_path(path: Path, *, owners: set[int] | None = None) -> os.stat_result:
    if not path.is_absolute() or ".." in path.parts:
        raise _error("unsafe_platform_path")
    for entry in (*reversed(path.parents), path):
        info = entry.lstat()
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise _error("unsafe_platform_path")
        if owners is not None and (
            info.st_uid not in owners or info.st_mode & (0o022 if entry != path else 0o002)
        ):
            raise _error("untrusted_platform_path")
    return info


def _readonly_command(command: tuple[str, ...]) -> bool:
    if command in (("info", *_FORMAT), ("version", "--format", "{{json .Server}}")):
        return True
    if command[:4] == ("image", "inspect", *_FORMAT):
        return len(command) == 5 and bool(_IMAGE_REF.fullmatch(command[-1]))
    if command[:4] == ("container", "inspect", *_FORMAT):
        return len(command) == 5 and bool(_ID.fullmatch(command[-1]))
    if command[:6] == ("container", "ls", "--all", "--no-trunc", "--quiet", "--filter"):
        return len(command) == 7 and bool(
            re.fullmatch(r"(?:id=[a-f0-9]{64}|label=org\.agnobet\.sequential=v1)", command[-1])
        )
    return False


def _stop_group(process: subprocess.Popen[bytes]) -> None:
    # The dedicated POSIX session contains this Docker CLI and its helpers.
    # Container cleanup remains a separate, owner-verified daemon operation.
    kill_group = getattr(os, "killpg", None)
    sigkill = getattr(signal, "SIGKILL", None)
    if kill_group is None or sigkill is None:
        raise _error("posix_process_group_unavailable")
    with contextlib.suppress(ProcessLookupError):
        kill_group(process.pid, sigkill)
    process.wait(timeout=5)


def _collect(process: subprocess.Popen[bytes], timeout: float, max_bytes: int) -> DockerReply:
    deadline = time.monotonic() + timeout
    stdout = bytearray()
    received = 0
    out, err = process.stdout, process.stderr
    if out is None or err is None:
        _stop_group(process)
        raise _error("docker_pipes_unavailable")
    try:
        with selectors.DefaultSelector() as ready:
            ready.register(out, selectors.EVENT_READ, True)
            ready.register(err, selectors.EVENT_READ, False)
            while ready.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not (events := ready.select(remaining)):
                    raise subprocess.TimeoutExpired("docker", timeout)
                for key, _ in events:
                    stream: BinaryIO = key.fileobj  # type: ignore[assignment]
                    data = os.read(stream.fileno(), min(65536, max_bytes - received + 1))
                    if not data:
                        ready.unregister(stream)
                    received += len(data)
                    if received > max_bytes:
                        raise _error("docker_output_limit")
                    if key.data:
                        stdout.extend(data)
        if (remaining := deadline - time.monotonic()) <= 0:
            raise subprocess.TimeoutExpired("docker", timeout)
        return DockerReply(process.wait(timeout=remaining), bytes(stdout))
    except BaseException:
        _stop_group(process)
        raise
    finally:
        out.close()
        err.close()


def _stamp(info: os.stat_result) -> tuple[int, int, int, int, int]:
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


class LocalDockerTransport:
    """Use an absolute, SHA-256 pinned executable and a local Unix socket."""

    endpoint: LocalDockerEndpoint
    _executable: Path
    _config_dir: Path
    _file_stamp: tuple[int, int, int, int, int]
    _socket_stamp: tuple[int, int, int, int, int]

    def __init__(
        self,
        executable: Path,
        executable_sha256: str,
        endpoint: LocalDockerEndpoint,
        config_dir: Path,
    ) -> None:
        if sys.platform != "linux":
            raise _error("native_linux_docker_transport_required")
        self.endpoint = endpoint
        self._executable = executable
        self._config_dir = config_dir
        self._file_stamp, self._socket_stamp = self._paths()
        if not _ID.fullmatch(executable_sha256):
            raise _error("invalid_docker_executable_pin")
        with executable.open("rb") as stream:
            if (
                _stamp(os.fstat(stream.fileno())) != self._file_stamp
                or hashlib.file_digest(stream, "sha256").hexdigest() != executable_sha256
                or _stamp(os.fstat(stream.fileno())) != self._file_stamp
            ):
                raise _error("docker_executable_pin_mismatch")

    def _paths(self) -> tuple[tuple[int, int, int, int, int], tuple[int, int, int, int, int]]:
        if self._executable.name != "docker":
            raise _error("unsafe_docker_executable")
        executable = _trusted_path(self._executable, owners={0})
        sock = _trusted_path(Path(self.endpoint.socket), owners={0})
        conf = _trusted_path(self._config_dir, owners={0})
        if (
            not stat.S_ISREG(executable.st_mode)
            or executable.st_mode & (stat.S_ISUID | stat.S_ISGID | 0o020)
            or executable.st_nlink != 1
            or not executable.st_mode & stat.S_IXUSR
            or not stat.S_ISSOCK(sock.st_mode)
            or not stat.S_ISDIR(conf.st_mode)
            or conf.st_mode & 0o022
            or any(self._config_dir.iterdir())
        ):
            raise _error("unsafe_docker_transport_path")
        return _stamp(executable), _stamp(sock)

    def execute(self, command: tuple[str, ...], *, timeout: float, max_bytes: int) -> DockerReply:
        if not _readonly_command(command):
            raise _error("docker_runtime_locked")
        if not math.isfinite(timeout) or not 0 < timeout <= 120 or not 0 < max_bytes <= 128 * 1024:
            raise _error("invalid_docker_transport_budget")
        env = _safe_environment()
        if self._paths() != (self._file_stamp, self._socket_stamp):
            raise _error("docker_transport_identity_changed")
        args = [
            str(self._executable),
            "--host",
            f"unix://{self.endpoint.socket}",
            "--config",
            str(self._config_dir),
            *command,
        ]
        proc = subprocess.Popen(  # noqa: S603 - checked absolute executable and read-only argv
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            cwd="/",
            shell=False,
            start_new_session=True,
            close_fds=True,
        )
        reply = _collect(proc, timeout, max_bytes)
        if self._paths() != (self._file_stamp, self._socket_stamp):
            raise _error("docker_transport_identity_changed")
        if reply.returncode != 0:
            raise _error("docker_cli_failed")
        return reply
