"""Engine adapter unit tests: command construction and outcome handling.

``subprocess`` is replaced by a fake here (isolated unit tests only). The real
containers are exercised in ``test_ingest_real_engines.py``.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from agnobet_ingest import engines
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.engines import (
    SURICATA_USER,
    UNPRIVILEGED_USER,
    Engine,
    EngineError,
    EngineStatus,
    build_command,
    engine_version,
    run_engine,
)

RUN = "0123456789abcdef0123456789abcdef"


@pytest.fixture
def settings(tmp_path: Path) -> IngestSettings:
    return IngestSettings(_env_file=None, data_dir=tmp_path / "data")


def _run_dir(tmp_path: Path) -> Path:
    run_dir = tmp_path / "data" / "runs" / RUN
    (run_dir / "input").mkdir(parents=True)
    (run_dir / "input" / "capture.pcap").write_bytes(b"x")
    return run_dir


def _value(args: list[str], flag: str) -> list[str]:
    return [args[i + 1] for i, a in enumerate(args) if a == flag]


@pytest.mark.parametrize("engine", list(Engine))
def test_command_is_locked_down(settings: IngestSettings, tmp_path: Path, engine: Engine) -> None:
    run_dir = _run_dir(tmp_path)
    args = build_command(settings, engine, run_dir, f"agnobet-{engine}-{RUN}")
    assert args[:2] == ["docker", "run"]
    assert "--rm" in args
    assert "--read-only" in args
    assert _value(args, "--network") == ["none"]
    assert _value(args, "--cap-drop") == ["ALL"]
    assert _value(args, "--security-opt") == ["no-new-privileges"]
    assert _value(args, "--pids-limit") == ["256"]
    assert _value(args, "--memory") == [settings.engine_memory]
    user = _value(args, "--user")[0]
    assert not user.startswith("0:")
    assert user != "root"
    assert user == (SURICATA_USER if engine is Engine.SURICATA else UNPRIVILEGED_USER)
    for forbidden in ("--privileged", "--cap-add", "--net=host", "--pid", "-v", "--volume"):
        assert forbidden not in args
    assert not any(a.startswith("--network=") for a in args)
    image = settings.suricata_image if engine is Engine.SURICATA else settings.zeek_image
    assert image in args
    assert not image.endswith(":latest")


@pytest.mark.parametrize("engine", list(Engine))
def test_exactly_three_bind_mounts(
    settings: IngestSettings, tmp_path: Path, engine: Engine
) -> None:
    run_dir = _run_dir(tmp_path)
    mounts = _value(build_command(settings, engine, run_dir, "n"), "--mount")
    assert len(mounts) == 3
    specs = {m.split("target=")[1].split(",")[0]: m for m in mounts}
    assert set(specs) == {"/input", "/agnobet", "/output"}
    assert specs["/input"].endswith(",readonly")
    assert specs["/agnobet"].endswith(",readonly")
    assert not specs["/output"].endswith(",readonly")
    assert f"source={run_dir / 'input'}," in specs["/input"]
    assert f"source={run_dir / engine.value}," in specs["/output"]
    assert f"source={settings.sensors_dir / engine.value}," in specs["/agnobet"]


def test_engine_reads_fixed_input_name(settings: IngestSettings, tmp_path: Path) -> None:
    run_dir = _run_dir(tmp_path)
    sur = build_command(settings, Engine.SURICATA, run_dir, "n")
    zeek = build_command(settings, Engine.ZEEK, run_dir, "n")
    assert _value(sur, "-r") == ["/input/capture.pcap"]
    assert _value(zeek, "-r") == ["/input/capture.pcap"]
    assert "--init-errors-fatal" in sur
    assert _value(sur, "-S") == ["/agnobet/rules/agnobet-fixture.rules"]


def test_run_name_validated(settings: IngestSettings, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="run_name"):
        run_engine(settings, Engine.ZEEK, _run_dir(tmp_path), "../../etc", "9.0.1")


def test_unpinned_image_rejected() -> None:
    with pytest.raises(ValueError, match="pinned"):
        IngestSettings(_env_file=None, zeek_image="zeek/zeek:latest")
    with pytest.raises(ValueError, match="pinned"):
        IngestSettings(_env_file=None, suricata_image="jasonish/suricata")


class FakeRun:
    def __init__(self, *, rc: int = 0, writes: dict[str, str] | None = None, exc: Any = None):
        self.rc, self.writes, self.exc = rc, writes or {}, exc
        self.calls: list[list[str]] = []

    def __call__(self, args: list[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
        self.calls.append(args)
        if self.exc is not None:
            raise self.exc
        out_spec = next(m for m in _value(args, "--mount") if "target=/output" in m)
        out = Path(out_spec.split("source=")[1].split(",target")[0])
        for name, text in self.writes.items():
            (out / name).write_text(text, encoding="utf-8")
        return subprocess.CompletedProcess(args, self.rc, b"stdout", b"stderr")


def test_success_counts_output(
    settings: IngestSettings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeRun(writes={"conn.log": '{"a":1}\n{"a":2}\n\n', "dns.log": '{"b":1}\n'})
    monkeypatch.setattr(engines, "_run", fake)
    res = run_engine(settings, Engine.ZEEK, _run_dir(tmp_path), RUN, "9.0.1")
    assert res.status is EngineStatus.SUCCEEDED
    assert res.exit_code == 0
    assert res.log_files == {"conn.log": 2, "dns.log": 1}
    console = (res.output_dir / "engine-console.txt").read_bytes()
    assert b"stdout" in console
    assert b"stderr" in console


def test_nonzero_exit_is_failure(
    settings: IngestSettings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engines, "_run", FakeRun(rc=1))
    res = run_engine(settings, Engine.SURICATA, _run_dir(tmp_path), RUN, "8.0.8")
    assert res.status is EngineStatus.FAILED
    assert res.exit_code == 1
    assert res.error_code == "suricata_exit_1"


def test_suricata_without_eve_is_failure(
    settings: IngestSettings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engines, "_run", FakeRun(rc=0))
    res = run_engine(settings, Engine.SURICATA, _run_dir(tmp_path), RUN, "8.0.8")
    assert res.status is EngineStatus.FAILED
    assert res.error_code == "suricata_no_eve_output"


def test_timeout_kills_container(
    settings: IngestSettings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engines, "_run", FakeRun(exc=subprocess.TimeoutExpired("docker", 1)))
    killed: list[list[str]] = []

    def fake_kill(args: list[str], **_: Any) -> subprocess.CompletedProcess[bytes]:
        killed.append(args)
        return subprocess.CompletedProcess(args, 0, b"", b"")

    monkeypatch.setattr(subprocess, "run", fake_kill)
    res = run_engine(settings, Engine.ZEEK, _run_dir(tmp_path), RUN, "9.0.1")
    assert res.status is EngineStatus.TIMED_OUT
    assert res.error_code == "zeek_timeout"
    assert killed == [["docker", "kill", f"agnobet-zeek-{RUN}"]]


def test_docker_missing(
    settings: IngestSettings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(engines, "_run", FakeRun(exc=FileNotFoundError("docker")))
    res = run_engine(settings, Engine.ZEEK, _run_dir(tmp_path), RUN, "9.0.1")
    assert res.status is EngineStatus.UNAVAILABLE
    assert res.error_code == "docker_missing"


def test_console_output_is_bounded(
    settings: IngestSettings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def noisy(args: list[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(args, 1, b"x" * 500_000, b"y" * 10)

    monkeypatch.setattr(engines, "_run", noisy)
    res = run_engine(settings, Engine.ZEEK, _run_dir(tmp_path), RUN, "9.0.1")
    assert (res.output_dir / "engine-console.txt").stat().st_size == engines.ENGINE_LOG_LIMIT


@pytest.mark.parametrize(
    ("engine", "text", "expected"),
    [
        (Engine.SURICATA, "This is Suricata version 8.0.8 RELEASE\n", "8.0.8"),
        (Engine.ZEEK, "zeek version 9.0.1\n", "9.0.1"),
    ],
)
def test_version_probe(
    settings: IngestSettings,
    monkeypatch: pytest.MonkeyPatch,
    engine: Engine,
    text: str,
    expected: str,
) -> None:
    def fake(args: list[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
        assert _value(args, "--network") == ["none"]
        return subprocess.CompletedProcess(args, 0, text.encode(), b"")

    monkeypatch.setattr(engines, "_run", fake)
    assert engine_version(settings, engine) == expected


def test_version_probe_failures(settings: IngestSettings, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        engines, "_run", lambda a, timeout: subprocess.CompletedProcess(a, 125, b"", b"no image")
    )
    with pytest.raises(EngineError) as exc:
        engine_version(settings, Engine.ZEEK)
    assert exc.value.code == "version_unavailable"
    monkeypatch.setattr(engines, "_run", FakeRun(exc=FileNotFoundError()))
    with pytest.raises(EngineError) as exc:
        engine_version(settings, Engine.ZEEK)
    assert exc.value.code == "docker_missing"
