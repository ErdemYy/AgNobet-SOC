"""Run the real Suricata and Zeek engines in locked-down containers.

Every invocation is an argument list (never a shell string), so filenames and
paths cannot be interpreted as commands. Containers run with:

* ``--network none``      — no network at all (offline PCAP analysis only)
* ``--read-only``         — immutable root filesystem (+ small tmpfs scratch)
* ``--cap-drop ALL``, ``--security-opt no-new-privileges``, non-root user
* ``--memory`` / ``--cpus`` / ``--pids-limit`` resource bounds
* exactly three bind mounts: the run's input dir (read-only), the versioned
  sensor config (read-only) and the engine's own output dir (read-write)
* a hard wall-clock timeout, after which the container is killed
"""

from __future__ import annotations

import re
import subprocess
import time
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from agnobet_ingest.config import IngestSettings

UNPRIVILEGED_USER = "65534:65534"  # nobody:nogroup (Zeek)
# jasonish/suricata ships /etc/suricata/* as mode 0600 owned by its own
# unprivileged ``suricata`` account (uid/gid 998). Running as that non-root
# account is the minimal exception that lets Suricata read its stock config;
# capabilities stay dropped and no-new-privileges stays set.
SURICATA_USER = "998:998"
ENGINE_LOG_LIMIT = 64 * 1024
_RUN_NAME = re.compile(r"^[a-f0-9]{32}$")


class Engine(StrEnum):
    SURICATA = "suricata"
    ZEEK = "zeek"


class EngineStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    UNAVAILABLE = "unavailable"


@dataclass(slots=True)
class EngineResult:
    engine: Engine
    version: str | None
    status: EngineStatus
    exit_code: int | None
    duration_seconds: float
    output_dir: Path
    log_files: dict[str, int] = field(default_factory=dict)
    """JSON log file name -> number of non-empty lines."""
    error_code: str | None = None


class EngineError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def engine_user(engine: Engine) -> str:
    """Non-root uid:gid each engine container runs as."""
    return SURICATA_USER if engine is Engine.SURICATA else UNPRIVILEGED_USER


def _docker() -> list[str]:
    return ["docker"]


def _run(args: list[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(  # noqa: S603 - fixed argv, no shell
        args, capture_output=True, timeout=timeout, check=False, shell=False
    )


def engine_version(settings: IngestSettings, engine: Engine) -> str:
    """Ask the engine binary inside the pinned image for its version."""
    image = settings.suricata_image if engine is Engine.SURICATA else settings.zeek_image
    flag = "-V" if engine is Engine.SURICATA else "--version"
    args = [
        *_docker(), "run", "--rm", "--network", "none", "--read-only",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--user", engine_user(engine), "--entrypoint", engine.value, image, flag,
    ]  # fmt: skip
    try:
        proc = _run(args, timeout=120)
    except FileNotFoundError as exc:
        raise EngineError("docker_missing", "docker CLI not found") from exc
    except subprocess.TimeoutExpired as exc:
        raise EngineError("version_timeout", f"{engine} version probe timed out") from exc
    text = (proc.stdout + proc.stderr).decode("utf-8", "replace")
    pattern = (
        r"Suricata version ([0-9][0-9A-Za-z.\-]*)"
        if engine is Engine.SURICATA
        else r"zeek version ([0-9][0-9A-Za-z.\-]*)"
    )
    match = re.search(pattern, text)
    if proc.returncode != 0 or not match:
        raise EngineError("version_unavailable", f"could not determine {engine} version")
    return match.group(1)


def _base_args(settings: IngestSettings, name: str, engine: Engine) -> list[str]:
    return [
        *_docker(), "run", "--rm", "--name", name,
        "--network", "none", "--read-only",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--pids-limit", "256",
        "--memory", settings.engine_memory, "--cpus", str(settings.engine_cpus),
        "--user", engine_user(engine),
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",  # noqa: S108 - container tmpfs, not host
    ]  # fmt: skip


def _mount(source: Path, target: str, *, readonly: bool) -> list[str]:
    spec = f"type=bind,source={source},target={target}"
    return ["--mount", spec + (",readonly" if readonly else "")]


def _count_lines(path: Path) -> int:
    with path.open("rb") as fh:
        return sum(1 for line in fh if line.strip())


def build_command(
    settings: IngestSettings, engine: Engine, run_dir: Path, container_name: str
) -> list[str]:
    input_dir = run_dir / "input"
    out_dir = run_dir / engine.value
    if engine is Engine.SURICATA:
        conf = settings.sensors_dir / "suricata"
        return [
            *_base_args(settings, container_name, engine),
            "--tmpfs", "/var/run/suricata:rw,size=8m",
            "--tmpfs", "/var/log/suricata:rw,size=8m",
            *_mount(input_dir, "/input", readonly=True),
            *_mount(conf, "/agnobet", readonly=True),
            *_mount(out_dir, "/output", readonly=False),
            "--entrypoint", "suricata", settings.suricata_image,
            "-c", "/etc/suricata/suricata.yaml",
            "--include", "/agnobet/agnobet-overrides.yaml",
            "-S", "/agnobet/rules/agnobet-fixture.rules",
            "--init-errors-fatal",
            "--runmode", "single",
            "-r", "/input/capture.pcap",
            "-l", "/output",
        ]  # fmt: skip
    conf = settings.sensors_dir / "zeek"
    return [
        *_base_args(settings, container_name, engine),
        "--workdir", "/output",
        *_mount(input_dir, "/input", readonly=True),
        *_mount(conf, "/agnobet", readonly=True),
        *_mount(out_dir, "/output", readonly=False),
        "--entrypoint", "zeek", settings.zeek_image,
        "-C", "-r", "/input/capture.pcap", "/agnobet/agnobet.zeek",
    ]  # fmt: skip


def run_engine(
    settings: IngestSettings, engine: Engine, run_dir: Path, run_name: str, version: str
) -> EngineResult:
    """Analyse ``run_dir/input/capture.pcap`` with ``engine``. Never raises for
    engine failures; the outcome is reported in the result."""
    if not _RUN_NAME.fullmatch(run_name):
        raise ValueError("run_name must be a 32-char lowercase hex id")
    out_dir = run_dir / engine.value
    out_dir.mkdir(parents=True, exist_ok=False)
    container = f"agnobet-{engine.value}-{run_name}"
    args = build_command(settings, engine, run_dir, container)

    start = time.monotonic()
    status, exit_code, error = EngineStatus.SUCCEEDED, None, None
    stdout = stderr = b""
    try:
        proc = _run(args, timeout=settings.analysis_timeout_seconds)
        exit_code, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
        if proc.returncode != 0:
            status, error = EngineStatus.FAILED, f"{engine.value}_exit_{proc.returncode}"
    except subprocess.TimeoutExpired:
        subprocess.run(  # noqa: S603 - fixed argv
            [*_docker(), "kill", container], capture_output=True, timeout=30, check=False
        )
        status, error = EngineStatus.TIMED_OUT, f"{engine.value}_timeout"
    except FileNotFoundError:
        status, error = EngineStatus.UNAVAILABLE, "docker_missing"
    duration = round(time.monotonic() - start, 3)

    # Bounded engine console output for diagnosis (never parsed as telemetry).
    (out_dir / "engine-console.txt").write_bytes(
        (stdout + b"\n--- stderr ---\n" + stderr)[-ENGINE_LOG_LIMIT:]
    )

    pattern = "eve.json" if engine is Engine.SURICATA else "*.log"
    logs = {p.name: _count_lines(p) for p in sorted(out_dir.glob(pattern)) if p.is_file()}
    if status is EngineStatus.SUCCEEDED and engine is Engine.SURICATA and "eve.json" not in logs:
        status, error = EngineStatus.FAILED, "suricata_no_eve_output"
    return EngineResult(
        engine=engine,
        version=version,
        status=status,
        exit_code=exit_code,
        duration_seconds=duration,
        output_dir=out_dir,
        log_files=logs,
        error_code=error,
    )
