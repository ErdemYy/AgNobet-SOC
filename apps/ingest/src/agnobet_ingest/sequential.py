"""Fail-closed sequential handoff for explicitly provisioned offline adapters."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import sys
import time
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, BinaryIO, Protocol
from uuid import UUID, uuid4

from agnobet_ingest.engines import Engine, EngineError, EngineResult, EngineStatus
from agnobet_ingest.normalize import (
    MAX_LINE_BYTES,
    ZEEK_KINDS,
    NormalizationResult,
    NormalizeContext,
    _suricata_ts,
    _zeek_ts,
    normalize_suricata,
    normalize_zeek,
)
from agnobet_ingest.pcap import PcapInfo, PcapRejected, validate_pcap
from agnobet_schema import Origin

_MIB = 1024**2
_ALLOWED = {
    Engine.SURICATA: {"eve.json", "suricata.log", "stats.log", "engine-console.txt"},
    Engine.ZEEK: {
        *(f"{kind}.log" for kind in ZEEK_KINDS),
        "files.log",
        "packet_filter.log",
        "weird.log",
        "notice.log",
        "analyzer.log",
        "capture_loss.log",
        "reporter.log",
        "engine-console.txt",
    },
}
_VERSION = re.compile(r"[0-9][0-9A-Za-z.-]{0,63}")


@dataclass(frozen=True, slots=True)
class SequentialLimits:
    active_engines: int = 1
    process_limit: int = 64
    memory_bytes: int = 512 * _MIB
    cpu_cores: float = 1.0
    timeout_seconds: int = 120
    scratch_bytes: int = 32 * _MIB
    input_bytes: int = 16 * _MIB
    file_bytes: int = 8 * _MIB
    output_bytes: int = 16 * _MIB
    output_records: int = 10_000


@dataclass(frozen=True, slots=True)
class OfflineScope:
    run_id: UUID
    pcap: PcapInfo
    origin: Origin

    @property
    def capture_domain(self) -> str:
        tag = "lab" if self.origin is Origin.LAB_SIMULATION else "real"
        return f"{tag}:pcap:{self.pcap.sha256}"


@dataclass(frozen=True, slots=True)
class StageRequest:
    scope: OfflineScope
    engine: Engine
    input_path: Path
    output_dir: Path


@dataclass(frozen=True, slots=True)
class StageResult:
    run_id: UUID
    capture_id: str
    capture_domain: str
    process: EngineResult


class EngineSession(Protocol):
    def idle(self) -> bool:
        """Verify that no process in the owned scope is running or can restart."""

    def run(self, request: StageRequest) -> StageResult:
        """Run within the enforced limits. Never include console text in errors."""


class SequentialAdapter(Protocol):
    def reserve(self, limits: SequentialLimits) -> AbstractContextManager[EngineSession]:
        """Acquire an exclusive lease and verify hard limits before yielding.

        On every exit (including interruption), stop the owned process tree and
        prove it is idle before releasing the lease. Fail closed if containment,
        local filesystem isolation, or cleanup cannot be proved. The adapter
        retains the lease on uncertain cleanup. The adapter is trusted code
        provisioned by the caller, never discovered from the environment.
        """


@dataclass(frozen=True, slots=True)
class OfflineOutcome:
    scope: OfflineScope
    manifest: Path
    normalization: dict[str, NormalizationResult]


class _SequentialError(EngineError):
    pass


def _reject(code: str) -> _SequentialError:
    return _SequentialError(code, code)


def _local_path(path: Path) -> Path:
    if ".." in path.parts or (path.drive and not path.is_absolute()):
        raise _reject("unsafe_local_path")
    path = path.absolute()
    if sys.platform == "win32":  # this form, not os.name, lets mypy skip ctypes.windll on Linux
        import ctypes

        # Only fixed local drives. UNC, device namespaces and mapped SMB are excluded.
        if (
            len(path.drive) != 2
            or ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(path.anchor)) != 3
        ):
            raise _reject("unsafe_local_path")
        if any(":" in part or part.endswith((".", " ")) for part in path.parts[1:]):
            raise _reject("unsafe_local_path")
    for part in (*reversed(path.parents), path):
        metadata = part.lstat()
        if stat.S_ISLNK(metadata.st_mode) or (
            getattr(metadata, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise _reject("unsafe_local_path")
    return path


def _file_stat(path: Path) -> os.stat_result:
    result = _local_path(path).lstat()
    if not stat.S_ISREG(result.st_mode) or result.st_nlink != 1:
        raise _reject("unsafe_file")
    return result


def _fingerprint(meta: os.stat_result) -> tuple[int, int, int, int, int]:
    return meta.st_dev, meta.st_ino, meta.st_size, meta.st_mtime_ns, stat.S_IMODE(meta.st_mode)


@contextmanager
def _checked_reader(path: Path, before: os.stat_result, code: str) -> Iterator[BinaryIO]:
    def opener(name: str, flags: int) -> int:
        flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        return os.open(name, flags)

    with open(path, "rb", opener=opener) as stream:
        identity = _fingerprint(before)
        opened = os.fstat(stream.fileno())
        if identity != _fingerprint(opened):
            raise _reject(code)
        yield stream
        after = os.fstat(stream.fileno())
        # Windows path stats and descriptor stats can report different ctime semantics.
        if (
            identity != _fingerprint(after)
            or opened.st_ctime_ns != after.st_ctime_ns
            or identity != _fingerprint(_file_stat(path))
        ):
            raise _reject(code)


def _stage_input(source: Path, target: Path, limit: int) -> str:
    before = _file_stat(source)
    if before.st_size > limit:
        raise _reject("input_limit")
    digest = hashlib.sha256()
    with _checked_reader(source, before, "input_changed") as src, target.open("xb") as dst:
        remaining = limit
        while chunk := src.read(min(64 * 1024, remaining + 1)):
            remaining -= len(chunk)
            if remaining < 0:
                raise _reject("input_limit")
            dst.write(chunk)
            digest.update(chunk)
        if limit - remaining != before.st_size:
            raise _reject("input_changed")
        dst.flush()
        os.fsync(dst.fileno())
    return digest.hexdigest()


def _check_input(request: StageRequest) -> None:
    info = request.scope.pcap
    metadata = _file_stat(request.input_path)
    if metadata.st_size != info.size_bytes:
        raise _reject("input_changed")
    with _checked_reader(request.input_path, metadata, "input_changed") as stream:
        digest = hashlib.sha256()
        remaining = info.size_bytes
        while chunk := stream.read(min(64 * 1024, remaining + 1)):
            remaining -= len(chunk)
            if remaining < 0:
                raise _reject("input_changed")
            digest.update(chunk)
        if remaining or digest.hexdigest() != info.sha256:
            raise _reject("input_changed")


def _invalid_constant(_: str) -> Any:
    raise ValueError("non-finite JSON constant")


def _record(raw: bytes, engine: Engine) -> None:
    if not raw.endswith(b"\n") or len(raw.rstrip(b"\r\n")) > MAX_LINE_BYTES:
        raise _reject("invalid_engine_output")
    data = json.loads(raw.decode("utf-8"), parse_constant=_invalid_constant)
    if not isinstance(data, dict):
        raise _reject("invalid_engine_output")
    if engine is Engine.SURICATA:
        if not isinstance(data.get("event_type"), str) or not data["event_type"]:
            raise _reject("invalid_engine_output")
        _suricata_ts(data.get("timestamp"))
    else:
        _zeek_ts(data.get("ts"))


def _snapshot(
    request: StageRequest, result: EngineResult, order: int, limits: SequentialLimits
) -> dict[str, Any]:
    if result.engine is not request.engine or result.output_dir != request.output_dir:
        raise _reject("engine_scope_mismatch")
    if result.status is EngineStatus.TIMED_OUT:
        raise _reject("engine_timeout")
    if result.status is not EngineStatus.SUCCEEDED or result.exit_code != 0 or result.error_code:
        raise _reject("engine_failed")
    if not result.version or not _VERSION.fullmatch(result.version):
        raise _reject("invalid_engine_version")
    if not 0 <= result.duration_seconds <= limits.timeout_seconds:
        raise _reject("engine_timeout")

    files: dict[str, Any] = {}
    total_bytes = records = 0
    _local_path(request.output_dir)
    for path in sorted(request.output_dir.iterdir()):
        if path.name not in _ALLOWED[request.engine]:
            raise _reject("unexpected_engine_output")
        metadata = _file_stat(path)
        total_bytes += metadata.st_size
        if metadata.st_size > limits.file_bytes or total_bytes > limits.output_bytes:
            raise _reject("engine_output_limit")
        telemetry = path.name == "eve.json" or (
            request.engine is Engine.ZEEK and path.suffix == ".log"
        )
        count = size = 0
        digest = hashlib.sha256()
        with _checked_reader(path, metadata, "engine_output_changed") as stream:
            while raw := stream.readline(MAX_LINE_BYTES + 3) if telemetry else stream.read(65536):
                size += len(raw)
                if size > metadata.st_size:
                    raise _reject("engine_output_changed")
                digest.update(raw)
                if telemetry:
                    _record(raw, request.engine)
                    count += 1
                    records += 1
                    if records > limits.output_records:
                        raise _reject("engine_output_limit")
            if size != metadata.st_size:
                raise _reject("engine_output_changed")
        files[path.name] = {
            "size_bytes": size,
            "sha256": digest.hexdigest(),
            "records": count if telemetry else None,
            "format": "ndjson" if telemetry else "diagnostic",
        }

    counts = {
        name: value["records"] for name, value in files.items() if value["records"] is not None
    }
    if (request.engine is Engine.SURICATA and "eve.json" not in counts) or not counts:
        raise _reject("missing_engine_output")
    if counts != result.log_files:
        raise _reject("engine_record_mismatch")
    scope = request.scope
    return {
        "engine": request.engine.value,
        "version": result.version,
        "order": order,
        "run_id": str(scope.run_id),
        "capture_id": scope.pcap.sha256,
        "capture_domain": scope.capture_domain,
        "pcap_sha256": scope.pcap.sha256,
        "status": "succeeded",
        "exit_code": 0,
        "error_code": None,
        "timed_out": False,
        "duration_seconds": result.duration_seconds,
        "records": records,
        "files": files,
    }


def _publish(path: Path, payload: dict[str, Any]) -> None:
    pending = path.with_suffix(".pending")
    stream = pending.open("x", encoding="utf-8")
    try:
        with stream:
            json.dump(payload, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        if path.exists():
            raise _reject("run_collision")
        # Same filesystem, inside an exclusively created, operator-private run.
        pending.rename(path)
    finally:
        pending.unlink(missing_ok=True)


def analyze_sequential(
    pcap_path: Path,
    origin: Origin,
    *,
    runs_dir: Path,
    adapter: SequentialAdapter | None = None,
    ruleset: str,
) -> OfflineOutcome:
    """Validate both engines and return local observations without a publisher."""
    if adapter is None:
        raise _reject("sequential_runner_unavailable")
    if origin not in (Origin.LAB_SIMULATION, Origin.PCAP_REPLAY):
        raise _reject("invalid_offline_origin")
    limits = SequentialLimits()
    try:
        source = _local_path(pcap_path)
        root = _local_path(runs_dir)
        run_dir = root / uuid4().hex
        try:
            run_dir.mkdir(mode=0o700)
        except FileExistsError:
            raise _reject("run_collision") from None
        input_dir = run_dir / "input"
        input_dir.mkdir(mode=0o700)
        target = input_dir / "capture.pcap"
        digest = _stage_input(source, target, limits.input_bytes)
        info = validate_pcap(target, max_bytes=limits.input_bytes)
        if info.sha256 != digest:
            raise _reject("input_changed")
        target.chmod(stat.S_IREAD)
        scope = OfflineScope(UUID(hex=run_dir.name), info, origin)
        stages: list[tuple[StageRequest, EngineResult, dict[str, Any]]] = []
        with adapter.reserve(limits) as session:
            for order, engine in enumerate((Engine.SURICATA, Engine.ZEEK), 1):
                if not session.idle():
                    raise _reject("engine_process_remaining")
                output_dir = run_dir / engine.value
                output_dir.mkdir(mode=0o700)
                request = StageRequest(scope, engine, target, output_dir)
                _check_input(request)
                started = datetime.now(UTC)
                t0 = time.monotonic()
                completion = session.run(request)
                finished = datetime.now(UTC)
                if not session.idle():
                    raise _reject("engine_process_remaining")
                if time.monotonic() - t0 > limits.timeout_seconds:
                    raise _reject("engine_timeout")
                if (
                    completion.run_id != scope.run_id
                    or completion.capture_id != info.sha256
                    or completion.capture_domain != scope.capture_domain
                ):
                    raise _reject("engine_scope_mismatch")
                _check_input(request)
                result = completion.process
                snapshot = _snapshot(request, result, order, limits)
                snapshot["started_at"] = started.isoformat()
                snapshot["finished_at"] = finished.isoformat()
                stages.append((request, result, snapshot))
        if len(stages) != 2:
            raise _reject("incomplete_engine_handoff")
        for request, result, snapshot in stages:
            verified = _snapshot(request, result, snapshot["order"], limits)
            if any(snapshot[key] != value for key, value in verified.items()):
                raise _reject("engine_output_changed")
        analyzed = datetime.now(UTC)
        normalization = {}
        for request, result, snapshot in stages:
            _check_input(request)
            ctx = NormalizeContext(
                scope.run_id,
                info.sha256,
                origin,
                analyzed,
                snapshot["version"],
                ruleset if request.engine is Engine.SURICATA else None,
            )
            if request.engine is Engine.SURICATA:
                normalized = normalize_suricata(request.output_dir / "eve.json", ctx)
            else:
                normalized = normalize_zeek(request.output_dir, ctx)
            if normalized.rejections or normalized.records != snapshot["records"]:
                raise _reject("normalization_rejected")
            normalization[request.engine.value] = normalized
            verified = _snapshot(request, result, snapshot["order"], limits)
            if any(snapshot[key] != value for key, value in verified.items()):
                raise _reject("engine_output_changed")
        manifest = run_dir / "handoff.json"
        _publish(
            manifest,
            {
                "schema_version": 1,
                "status": "accepted",
                "run_id": str(scope.run_id),
                "capture_id": info.sha256,
                "capture_domain": scope.capture_domain,
                "origin": origin.value,
                "ruleset": ruleset,
                "analyzed_at": analyzed.isoformat(),
                "pcap": {
                    "sha256": info.sha256,
                    "size_bytes": info.size_bytes,
                    "format": info.format.value,
                    "packet_count": info.packet_count,
                },
                "limits": asdict(limits),
                "engines": [snapshot for _, _, snapshot in stages],
                "observations": {key: len(value.events) for key, value in normalization.items()},
            },
        )
        return OfflineOutcome(scope, manifest, normalization)
    except _SequentialError:
        raise
    except PcapRejected:
        raise _reject("invalid_sequential_pcap") from None
    except EngineError:
        raise _reject("sequential_adapter_failed") from None
    except Exception:
        raise _reject("sequential_validation_failed") from None
