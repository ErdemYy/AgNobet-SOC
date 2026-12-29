"""In-process acceptance for the offline handoff. No engine binaries or services."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import stat
from contextlib import contextmanager
from datetime import UTC
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest

from agnobet_ingest import cli, sequential
from agnobet_ingest.engines import Engine, EngineError, EngineResult, EngineStatus
from agnobet_ingest.pcap import validate_pcap
from agnobet_ingest.sequential import (
    OfflineOutcome,
    SequentialLimits,
    StageRequest,
    StageResult,
    analyze_sequential,
)
from agnobet_schema import Origin

SUR = {
    "timestamp": "2026-12-03T12:00:00+0300",
    "event_type": "flow",
    "src_ip": "192.0.2.1",
    "dest_ip": "198.51.100.2",
    "src_port": 12000,
    "dest_port": 80,
    "proto": "TCP",
}
ZEEK = {
    "ts": 1796288400,
    "uid": "synthetic",
    "id.orig_h": "192.0.2.1",
    "id.resp_h": "198.51.100.2",
    "id.orig_p": 12000,
    "id.resp_p": 80,
    "proto": "tcp",
}
SECRET = "redis://user:private-password@example.invalid"  # noqa: S105 - synthetic canary
CLI_ARGS = ["analyze", "synthetic.pcap", "--classification", "lab_fixture"]


class FakeAdapter:
    def __init__(self, fault: str = "") -> None:
        self.fault = fault
        self.trace: list[str] = []
        self.requests: list[StageRequest] = []
        self.active = False
        self.limits: SequentialLimits | None = None

    @contextmanager
    def reserve(self, limits: SequentialLimits) -> Any:
        self.trace.append("reserve")
        self.limits = limits
        if self.fault in {"cpu", "ram", "disk"}:
            raise EngineError(SECRET, SECRET)
        try:
            yield self
        finally:
            self.active = False
            self.trace.append("released")
            if self.fault == "cleanup":
                raise EngineError(SECRET, SECRET)

    def idle(self) -> bool:
        self.trace.append("active" if self.active else "idle")
        return not self.active

    def run(self, request: StageRequest) -> StageResult:
        assert not self.active
        self.requests.append(request)
        self.active = True
        self.trace.append(request.engine.value)
        if self.fault == "interrupt":
            raise KeyboardInterrupt
        if self.fault == "exception":
            raise RuntimeError(SECRET)
        suricata = request.engine is Engine.SURICATA
        name, record = ("eve.json", SUR) if suricata else ("conn.log", ZEEK)
        line = (json.dumps(record, sort_keys=True) + "\n").encode()
        data = line * 2
        if suricata and self.fault == "malformed":
            data = b'{"event_type":"flow"}\n'
        if suricata and self.fault == "timestamp":
            data = line.replace(b"+0300", b"") * 2
        if suricata and self.fault == "truncated":
            data = data[:-1]
        if suricata and self.fault == "normalizer":
            data = line.replace(b"192.0.2.1", b"invalid-ip") * 2
        if self.fault != "missing":
            (request.output_dir / name).write_bytes(data)
        if self.fault == "output_size":
            assert self.limits is not None
            with (request.output_dir / name).open("r+b") as stream:
                stream.truncate(self.limits.file_bytes + 1)
        if self.fault == "unexpected":
            (request.output_dir / "rogue.log").write_bytes(line)
        if suricata and self.fault == "input_mutation":
            request.input_path.chmod(0o600)
            request.input_path.write_bytes(b"modified")
        if not suricata and self.fault == "cross_stage":
            target = self.requests[0].output_dir / "eve.json"
            target.write_bytes(target.read_bytes().replace(b"192.0.2.1", b"192.0.2.8"))
        if not suricata and self.fault == "manifest_collision":
            (request.output_dir.parent / "handoff.pending").write_bytes(b"preexisting")

        self.active = self.fault == "residue"
        exit_code: int | None = 0
        status, error = EngineStatus.SUCCEEDED, None
        if self.fault == "timeout":
            status, exit_code, error = EngineStatus.TIMED_OUT, None, SECRET
        if not suricata and self.fault == "second":
            status, exit_code, error = EngineStatus.FAILED, 1, SECRET
        scope = request.scope
        return StageResult(
            UUID(int=1) if self.fault == "scope" else scope.run_id,
            scope.pcap.sha256,
            scope.capture_domain,
            EngineResult(
                request.engine,
                SECRET if self.fault == "version" else "1.0",
                status,
                exit_code,
                0.01,
                request.output_dir,
                {name: 1 if self.fault == "count" else 2},
                error,
            ),
        )


@pytest.fixture
def capture(tmp_path: Path) -> Path:
    # One Ethernet frame with a synthetic EtherType and zero payload. No protocol
    # stack, live traffic or engine dependency.
    path = tmp_path / "capture.pcap"
    header = bytes.fromhex("d4c3b2a1020004000000000000000000ffff000001000000")
    packet = bytes.fromhex("01000000000000003c0000003c000000") + bytes(60)
    path.write_bytes(header + packet)
    (tmp_path / "runs").mkdir()
    return path


def _run(
    capture: Path, adapter: FakeAdapter, origin: Origin = Origin.LAB_SIMULATION
) -> OfflineOutcome:
    return analyze_sequential(
        capture, origin, runs_dir=capture.parent / "runs", adapter=adapter, ruleset="synthetic-v1"
    )


def _payload(result: OfflineOutcome) -> Any:
    return json.loads(result.manifest.read_text(encoding="utf-8"))


def _no_handoff(capture: Path) -> None:
    assert not list((capture.parent / "runs").rglob("handoff.json"))


def test_seq01_default_parallel(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "get_settings", lambda: type("Settings", (), {"log_level": "INFO"})())
    monkeypatch.setattr(cli, "get_ingest_settings", lambda: object())
    monkeypatch.setattr(cli, "configure_logging", lambda _: None)

    async def parallel(args: Any, settings: Any) -> int:
        assert args.engine_mode == "parallel"
        return 0

    def run(coro: Any) -> Any:
        with pytest.raises(StopIteration) as completed:
            coro.send(None)
        return completed.value.value

    monkeypatch.setattr(cli, "cmd_analyze", parallel)
    monkeypatch.setattr(asyncio, "run", run)
    assert cli.main(CLI_ARGS) == cli.main([*CLI_ARGS, "--engine-mode", "parallel"]) == 0


def test_seq02_explicit_sequential(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for key in list(os.environ):
        if key.upper().startswith(("AGNOBET_", "DOCKER_", "COMPOSE_")):
            monkeypatch.delenv(key)

    def forbidden() -> None:
        pytest.fail("live settings accessed")

    monkeypatch.setattr(cli, "get_settings", forbidden)
    assert cli.main([*CLI_ARGS, "--engine-mode", "sequential"]) == 3
    assert json.loads(capsys.readouterr().out)["code"] == "sequential_runner_unavailable"
    with pytest.raises(SystemExit, match="2"):
        cli.main([*CLI_ARGS, "--engine-mode", "sequential", "--reuse-existing"])


def test_seq03_order(capture: Path) -> None:
    adapter = FakeAdapter()
    _run(capture, adapter)
    assert adapter.trace == [
        "reserve",
        "idle",
        "suricata",
        "idle",
        "idle",
        "zeek",
        "idle",
        "released",
    ]


def test_seq04_cleanup(capture: Path) -> None:
    adapter = FakeAdapter("residue")
    with pytest.raises(EngineError, match="engine_process_remaining"):
        _run(capture, adapter)
    assert adapter.trace[-2:] == ["active", "released"]
    assert not adapter.active
    assert [request.engine for request in adapter.requests] == [Engine.SURICATA]
    _no_handoff(capture)


@pytest.mark.parametrize("fault", ["", "input_mutation"])
def test_seq05_input_identity(capture: Path, fault: str) -> None:
    adapter = FakeAdapter(fault)
    expected = validate_pcap(capture, max_bytes=1024)
    if fault:
        with pytest.raises(EngineError, match="input_changed"):
            _run(capture, adapter)
        assert len(adapter.requests) == 1
        _no_handoff(capture)
    else:
        result = _run(capture, adapter)
        assert result.scope.pcap.sha256 == expected.sha256
        assert _payload(result)["capture_id"] == expected.sha256
        assert adapter.requests[0].input_path == adapter.requests[1].input_path
    assert validate_pcap(capture, max_bytes=1024) == expected


@pytest.mark.parametrize("origin", [Origin.LAB_SIMULATION, Origin.PCAP_REPLAY])
def test_seq06_run_scope(capture: Path, origin: Origin) -> None:
    adapter = FakeAdapter()
    result = _run(capture, adapter, origin)
    scope = result.scope
    tag = "lab" if origin is Origin.LAB_SIMULATION else "real"
    assert scope.capture_domain == f"{tag}:pcap:{scope.pcap.sha256}"
    assert all(r.scope == scope for r in adapter.requests)
    for normalized in result.normalization.values():
        (event,) = normalized.events
        assert event.source is not None
        assert event.source.run_id == scope.run_id
        assert event.source.pcap_sha256 == scope.pcap.sha256
        assert event.observed_at.tzinfo is UTC
        assert event.observed_at.hour == 9
        assert event.provenance.origin is origin


def test_seq07_manifest(capture: Path) -> None:
    result = _run(capture, FakeAdapter())
    payload = _payload(result)
    assert payload["status"] == "accepted"
    for index, stage in enumerate(payload["engines"], 1):
        assert stage["run_id"] == str(result.scope.run_id)
        assert stage["capture_domain"] == result.scope.capture_domain
        assert stage["pcap_sha256"] == result.scope.pcap.sha256
        assert (stage["order"], stage["exit_code"], stage["timed_out"], stage["records"]) == (
            index,
            0,
            False,
            2,
        )
        (name,) = stage["files"]
        data = (result.manifest.parent / stage["engine"] / name).read_bytes()
        assert stage["files"][name] == {
            "sha256": hashlib.sha256(data).hexdigest(),
            "size_bytes": len(data),
            "format": "ndjson",
            "records": 2,
        }


@pytest.mark.parametrize(
    ("fault", "code"),
    [
        ("missing", "missing_engine_output"),
        ("malformed", "sequential_validation_failed"),
        ("timestamp", "sequential_validation_failed"),
        ("truncated", "invalid_engine_output"),
        ("count", "engine_record_mismatch"),
        ("unexpected", "unexpected_engine_output"),
        ("scope", "engine_scope_mismatch"),
        ("cross_stage", "engine_output_changed"),
        ("normalizer", "normalization_rejected"),
    ],
)
def test_seq08_bad_output(capture: Path, fault: str, code: str) -> None:
    with pytest.raises(EngineError, match=code):
        _run(capture, FakeAdapter(fault))
    _no_handoff(capture)


def test_seq09_timeout(capture: Path) -> None:
    adapter = FakeAdapter("timeout")
    with pytest.raises(EngineError, match="engine_timeout"):
        _run(capture, adapter)
    assert len(adapter.requests) == 1
    assert adapter.trace[-1] == "released"
    _no_handoff(capture)


def test_seq10_zeek_failure(capture: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: Any) -> None:
        pytest.fail("normalization started before both engine outputs were accepted")

    monkeypatch.setattr(sequential, "normalize_suricata", forbidden)
    monkeypatch.setattr(sequential, "normalize_zeek", forbidden)
    adapter = FakeAdapter("second")
    with pytest.raises(EngineError, match="engine_failed"):
        _run(capture, adapter)
    assert len(adapter.requests) == 2
    assert (adapter.requests[0].output_dir / "eve.json").is_file()
    _no_handoff(capture)


def test_seq11_replay(capture: Path) -> None:
    first = _run(capture, FakeAdapter())
    second = _run(capture, FakeAdapter())
    assert first.scope.capture_domain == second.scope.capture_domain
    for engine in first.normalization:
        a, b = first.normalization[engine], second.normalization[engine]
        assert (a.duplicates, b.duplicates) == (1, 1)
        assert a.events[0].id != b.events[0].id


def test_seq12_collision(capture: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run_id = UUID(int=1)
    monkeypatch.setattr(sequential, "uuid4", lambda: run_id)
    first = _run(capture, FakeAdapter())
    content = first.manifest.read_bytes()
    adapter = FakeAdapter()
    with pytest.raises(EngineError, match="run_collision"):
        _run(capture, adapter)
    assert adapter.trace == []
    assert first.manifest.read_bytes() == content


@pytest.mark.parametrize("fault", ["cpu", "ram", "disk", "output_size"])
def test_seq13_limits(capture: Path, fault: str) -> None:
    adapter = FakeAdapter(fault)
    code = "engine_output_limit" if fault == "output_size" else "sequential_adapter_failed"
    with pytest.raises(EngineError, match=code):
        _run(capture, adapter)
    assert adapter.limits == SequentialLimits()
    assert len(adapter.requests) == (1 if fault == "output_size" else 0)
    _no_handoff(capture)


@pytest.mark.parametrize("fault", ["exception", "version", "timeout", "second", "cleanup"])
def test_seq14_secret(capture: Path, fault: str, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(EngineError) as exc:
        _run(capture, FakeAdapter(fault))
    rendered = str(exc.value) + exc.value.code + "".join(capsys.readouterr())
    assert "private-password" not in rendered
    assert "example.invalid" not in rendered
    _no_handoff(capture)


def test_seq16_no_live_dependencies(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("AGNOBET_REDIS_URL", SECRET)

    def forbidden(*args: Any) -> None:
        pytest.fail("live dependency used")

    for name in ("get_settings", "get_ingest_settings", "create_engine", "_redis"):
        monkeypatch.setattr(cli, name, forbidden)
    assert cli.main([*CLI_ARGS, "--engine-mode", "sequential"]) == 2
    output = capsys.readouterr()
    assert json.loads(output.out)["code"] == "sequential_environment_override"
    assert SECRET not in "".join(output)


@pytest.mark.parametrize("fault", ["interrupt", "manifest_collision", "cleanup"])
def test_seq17_atomic(capture: Path, fault: str) -> None:
    adapter = FakeAdapter(fault)
    with pytest.raises(KeyboardInterrupt if fault == "interrupt" else EngineError):
        _run(capture, adapter)
    _no_handoff(capture)
    assert adapter.trace[-1] == "released"
    assert not adapter.active
    if fault == "manifest_collision":
        assert next(iter(capture.parent.rglob("handoff.pending"))).read_bytes() == b"preexisting"


def test_seq18_deterministic_evidence(capture: Path) -> None:
    first = _run(capture, FakeAdapter())
    second = _run(capture, FakeAdapter())
    for key in first.normalization:
        a = first.normalization[key].events[0]
        b = second.normalization[key].events[0]
        assert a.source is not None
        assert b.source is not None
        assert a.source.record_sha256 == b.source.record_sha256
        assert a.source.line_number == b.source.line_number == 1
        assert a.source.engine_record_id == b.source.engine_record_id
    assert [s["files"] for s in _payload(first)["engines"]] == [
        s["files"] for s in _payload(second)["engines"]
    ]


def test_cli_delivers_with_injected_adapter(
    capture: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for key in list(os.environ):
        if key.upper().startswith(("AGNOBET_", "DOCKER_", "COMPOSE_")):
            monkeypatch.delenv(key)
    adapter = FakeAdapter()

    def run(path: Path, origin: Origin, **kwargs: Any) -> OfflineOutcome:
        assert path == capture
        return _run(path, adapter, origin)

    monkeypatch.setattr(cli, "analyze_sequential", run)
    assert cli.main(["analyze", str(capture), *CLI_ARGS[2:], "--engine-mode", "sequential"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert reply["status"] == "accepted"
    assert reply["run_id"] == str(adapter.requests[0].scope.run_id)
    assert Path(reply["manifest"]).is_file()


@pytest.mark.parametrize("link_mode", [stat.S_IFLNK, stat.S_IFDIR])
def test_rejects_link_ancestor(
    capture: Path, monkeypatch: pytest.MonkeyPatch, link_mode: int
) -> None:
    lstat = Path.lstat

    def mock_lstat(path: Path) -> Any:
        if path == capture.parent:
            return SimpleNamespace(
                st_mode=link_mode,
                st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT
                if link_mode == stat.S_IFDIR
                else 0,
            )
        return lstat(path)

    monkeypatch.setattr(Path, "lstat", mock_lstat)
    adapter = FakeAdapter()
    with pytest.raises(EngineError, match="unsafe_local_path"):
        _run(capture, adapter)
    assert adapter.trace == []


def test_rejects_traversal_and_bad_pcap(capture: Path) -> None:
    adapter = FakeAdapter()
    with pytest.raises(EngineError, match="unsafe_local_path"):
        _run(capture.parent / ".." / capture.parent.name / capture.name, adapter)
    capture.write_bytes(b"invalid")
    with pytest.raises(EngineError, match="invalid_sequential_pcap"):
        _run(capture, adapter)
    assert adapter.trace == []
    _no_handoff(capture)
