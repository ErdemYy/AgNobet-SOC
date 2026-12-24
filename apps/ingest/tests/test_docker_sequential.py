"""Synthetic Docker CLI/daemon and kernel observations. No subprocess executor."""

from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path
from subprocess import TimeoutExpired
from typing import Any, Literal
from uuid import uuid4

import pytest

from agnobet_ingest import cli
from agnobet_ingest.docker_sequential import (
    DockerCgroupLimits,
    DockerImage,
    DockerMountSources,
    DockerReply,
    DockerSequentialAdapter,
)
from agnobet_ingest.engines import Engine, EngineError
from agnobet_ingest.pcap import validate_pcap
from agnobet_ingest.sequential import (
    OfflineScope,
    SequentialLimits,
    StageRequest,
    analyze_sequential,
)
from agnobet_schema import Origin

SURICATA = {
    "timestamp": "2026-12-03T12:00:00+0300",
    "event_type": "flow",
    "src_ip": "192.0.2.1",
    "dest_ip": "198.51.100.2",
    "proto": "TCP",
}
ZEEK = {
    "ts": 1796288400,
    "uid": "synthetic",
    "id.orig_h": "192.0.2.1",
    "id.resp_h": "198.51.100.2",
    "proto": "tcp",
}
LABEL = "org.agnobet.sequential"
IMAGES = {
    engine: DockerImage("sha256:" + token * 64, "sha256:" + ident * 64, version)
    for engine, token, ident, version in (
        (Engine.SURICATA, "a", "c", "8.0.8"),
        (Engine.ZEEK, "b", "d", "9.0.1"),
    )
}


def _error() -> EngineError:
    return EngineError("fake_policy_gate", "fake_policy_gate")


def _json(value: Any) -> DockerReply:
    return DockerReply(0, json.dumps(value).encode())


def _options(args: list[str], flag: str) -> list[str]:
    return [args[i + 1] for i, token in enumerate(args[:-1]) if token == flag]


class FakeDocker:
    def __init__(self, *, fault: str = "") -> None:
        self.fault = fault
        self.calls: list[list[str]] = []
        self.events: list[str] = []
        self.created: list[dict[str, Any]] = []
        self.container: dict[str, Any] | None = None
        self.requests: list[StageRequest] = []
        self.limits = SequentialLimits()

    def verify_daemon(self, limits: SequentialLimits) -> None:
        self.events.append("preflight")
        self.limits = limits
        if self.fault == "daemon":
            raise _error()

    def prepare_mounts(
        self, request: StageRequest, sensors: Path, limits: SequentialLimits
    ) -> DockerMountSources:
        assert sensors.name == request.engine.value
        assert limits == self.limits
        self.requests.append(request)
        if self.fault == "quota":
            raise _error()
        capture = "/isolated/input data"
        if self.fault == "mount_injection":
            capture = "/isolated/input,target=/var/run/docker.sock"
        if self.fault == "mount_overlap":
            capture = "/isolated/output/subdir"
        return DockerMountSources(capture, "/isolated/sensors", "/isolated/output")

    def read_cgroup(self, container_id: str) -> DockerCgroupLimits:
        container = self.container
        assert container is not None
        assert container_id == container["Id"]
        assert container["State"]["Running"]
        host = container["HostConfig"]
        self.events.append("cgroup")
        return DockerCgroupLimits(
            0 if self.fault == "cgroup" else host["Memory"],
            host["MemorySwap"] - host["Memory"],
            host["CpuQuota"],
            host["CpuPeriod"],
            host["PidsLimit"],
        )

    def verify_released(self, container_id: str) -> None:
        assert self.container is None
        if self.fault == "release":
            raise _error()
        self.events.append(f"released:{container_id}")

    def _create(self, args: list[str]) -> DockerReply:
        assert self.container is None, "attempted to overlap engines"
        labels = dict(arg.split("=", 1) for arg in _options(args, "--label"))
        engine = Engine(labels[f"{LABEL}.engine"])
        ident = ("1" if engine is Engine.SURICATA else "2") * 64
        reference = IMAGES[engine].reference(engine)
        payload = args[args.index(reference) + 1 :]
        mounts = []
        observed = []
        for spec in _options(args, "--mount"):
            options = spec.split(",")
            fields = dict(opt.split("=", 1) for opt in options if "=" in opt)
            mounts.append(
                {
                    "Type": fields["type"],
                    "Source": fields["source"],
                    "Target": fields["target"],
                    "ReadOnly": "readonly" in options,
                    "BindOptions": {"NonRecursive": fields["bind-recursive"] == "disabled"},
                }
            )
            observed.append(
                {
                    "Type": fields["type"],
                    "Source": fields["source"],
                    "Destination": fields["target"],
                    "RW": "readonly" not in options,
                    "Propagation": "rprivate",
                }
            )
        self.container = {
            "Id": ident,
            "Image": IMAGES[engine].image_id,
            "Name": "/" + _options(args, "--name")[0],
            "RestartCount": 0,
            "Mounts": observed,
            "NetworkSettings": {"Networks": {}},
            "Config": {
                "Image": reference,
                "Labels": labels,
                "User": _options(args, "--user")[0],
                "Entrypoint": _options(args, "--entrypoint"),
                "Cmd": payload,
                "WorkingDir": _options(args, "--workdir")[0],
                "OpenStdin": False,
                "Tty": False,
                "Healthcheck": {"Test": ["NONE"]},
            },
            "HostConfig": {
                "Memory": int(_options(args, "--memory")[0]),
                "MemorySwap": int(_options(args, "--memory-swap")[0]),
                "CpuPeriod": int(_options(args, "--cpu-period")[0]),
                "CpuQuota": int(_options(args, "--cpu-quota")[0]),
                "PidsLimit": int(_options(args, "--pids-limit")[0]),
                "NanoCpus": 0,
                "NetworkMode": _options(args, "--network")[0],
                "ReadonlyRootfs": "--read-only" in args,
                "Privileged": False,
                "CapDrop": _options(args, "--cap-drop"),
                "SecurityOpt": _options(args, "--security-opt"),
                "AutoRemove": False,
                "RestartPolicy": {"Name": _options(args, "--restart")[0], "MaximumRetryCount": 0},
                "PublishAllPorts": False,
                "IpcMode": "private",
                "PidMode": "",
                "UTSMode": "",
                "Tmpfs": dict(spec.split(":", 1) for spec in _options(args, "--tmpfs")),
                "ShmSize": int(_options(args, "--shm-size")[0]),
                "LogConfig": {"Type": _options(args, "--log-driver")[0], "Config": {}},
                "Mounts": mounts,
            },
            "State": {
                "Status": "created",
                "Running": False,
                "Paused": False,
                "Restarting": False,
                "Dead": False,
                "OOMKilled": False,
                "ExitCode": 0,
                "Pid": 0,
                "Error": "",
            },
        }
        self.created.append(self.container)
        self.events.append(f"create:{engine.value}")
        if self.fault == "cancel_create":
            raise KeyboardInterrupt
        if self.fault == "create_timeout":
            raise TimeoutExpired("fake Docker create", 1)
        return DockerReply(0, b"abc" if self.fault == "bad_id" else ident.encode())

    def execute(
        self, argv: list[str], *, timeout: float, max_bytes: int, shell: Literal[False]
    ) -> DockerReply:
        assert type(argv) is list
        assert argv[0] == "docker"
        assert shell is False
        assert 0 < timeout <= 120
        assert max_bytes == 128 * 1024
        self.calls.append(list(argv))
        kind, verb = argv[1:3]
        args = argv[3:]
        if (kind, verb) == ("image", "inspect"):
            ref = args[-1]
            img = next(image for engine, image in IMAGES.items() if ref == image.reference(engine))
            return _json(
                {
                    "Id": img.image_id,
                    "Os": "linux",
                    "Config": {"Volumes": {"/data": {}} if self.fault == "image_volume" else None},
                    "RepoDigests": [] if self.fault == "image" else [ref],
                }
            )
        assert kind == "container"
        if verb == "ls":
            if self.fault == "orphan":
                return DockerReply(0, b"8" * 64)
            if args[-1].startswith("id=") and self.fault == "residue":
                return DockerReply(0, args[-1][3:].encode())
            return DockerReply(0, b"" if self.container is None else self.container["Id"].encode())
        if verb == "create":
            return self._create(args)
        container = self.container
        assert container is not None
        assert args[-1] == container["Id"], "lifecycle must address the full created ID"
        state = container["State"]
        engine = container["Config"]["Labels"][f"{LABEL}.engine"]
        if verb == "inspect":
            view = json.loads(json.dumps(container))
            if self.fault == "foreign" or (
                self.fault in {"owner_at_cleanup", "owner_after_kill"}
                and state["Status"] == "exited"
            ):
                view["Config"]["Labels"][f"{LABEL}.token"] = "foreign"
            if self.fault == "id_swap":
                view["Id"] = "f" * 64
            if self.fault == "post_start_inspect" and state["Running"]:
                return DockerReply(1, b"inspect failed")
            if self.fault == "missing_inspect":
                view.pop("HostConfig")
            changes = {
                "network": ("NetworkMode", "bridge"),
                "root": ("ReadonlyRootfs", False),
                "caps": ("CapDrop", []),
                "memory": ("Memory", 0),
                "cpu": ("CpuQuota", 0),
                "pids": ("PidsLimit", 0),
                "restart": ("RestartPolicy", {"Name": "always"}),
            }
            if self.fault in changes:
                key, value = changes[self.fault]
                view["HostConfig"][key] = value
            if self.fault == "mount":
                view["Mounts"][0]["RW"] = True
            if self.fault == "user":
                view["Config"]["User"] = "0:0"
            return _json(view)
        if verb == "start":
            if self.fault == "start_error":
                return DockerReply(1, b"canary.invalid")
            self.events.append(f"start:{engine}")
            if self.fault == "fast_exit":
                state.update(Status="exited")
            else:
                state.update(Running=True, Status="running", Pid=100)
        elif verb == "wait":
            if self.fault in {"timeout", "kill_stuck", "owner_after_kill"} and state["Running"]:
                raise TimeoutExpired("fake Docker wait", 1)
            if self.fault == "cancel":
                raise KeyboardInterrupt
            if self.fault == "cli_error":
                return DockerReply(1, b"opaque-fake-error.invalid")
            if self.fault == "running":
                return DockerReply(0, b"0")
            code = 7 if self.fault in {"nonzero", "exit_mismatch"} else 0
            state.update(Running=False, Status="exited", Pid=0, ExitCode=code)
            self.events.append(f"exit:{engine}")
            request = self.requests[-1]
            name, record = ("eve.json", SURICATA) if engine == "suricata" else ("conn.log", ZEEK)
            if self.fault == "tamper" and engine == "zeek":
                (self.requests[0].output_dir / "eve.json").write_bytes(b'{"changed":true}\n')
            raw = (
                b'{"timestamp":'
                if self.fault == "partial"
                else (json.dumps(record) + "\n").encode()
            )
            (request.output_dir / name).write_bytes(raw)
            return DockerReply(0, b"0" if self.fault == "exit_mismatch" else str(code).encode())
        elif verb == "kill":
            assert state["Running"]
            self.events.append(f"kill:{engine}")
            if self.fault != "kill_stuck":
                state.update(Running=False, Status="exited", Pid=0, ExitCode=137)
        elif verb == "rm":
            assert not state["Running"]
            self.events.append(f"rm:{engine}")
            if self.fault == "rm_failure":
                return DockerReply(1, b"rm failed")
            self.container = None
        else:
            pytest.fail(f"unexpected synthetic Docker verb {verb}")
        return DockerReply(0, b"")


@pytest.fixture
def layout(tmp_path: Path) -> Path:
    header = bytes.fromhex("d4c3b2a1020004000000000000000000ffff000001000000")
    packet = bytes.fromhex("01000000000000003c0000003c000000") + bytes(60)
    (tmp_path / "synthetic.pcap").write_bytes(header + packet)
    for directory in ("runs", "lease", "sensors/suricata", "sensors/zeek"):
        (tmp_path / directory).mkdir(parents=True)
    return tmp_path


def _adapter(
    layout: Path, fake: FakeDocker, images: dict[Engine, DockerImage] | None = None
) -> Any:
    return DockerSequentialAdapter(
        platform=fake,
        images=IMAGES if images is None else images,
        runs_dir=layout / "runs",
        sensors_dir=layout / "sensors",
        lease_root=layout / "lease",
    )


def _analyze(layout: Path, fake: FakeDocker) -> Any:
    return analyze_sequential(
        layout / "synthetic.pcap",
        Origin.LAB_SIMULATION,
        runs_dir=layout / "runs",
        ruleset="synthetic",
        adapter=_adapter(layout, fake),
    )


def _handoffs(layout: Path) -> list[Path]:
    return list((layout / "runs").rglob("handoff.json"))


def _quarantined(layout: Path) -> bool:
    return (layout / "lease" / "docker-sequential.lock").is_dir()


def _verbs(fake: FakeDocker, *verbs: str) -> list[list[str]]:
    return [cmd for cmd in fake.calls if cmd[1] == "container" and cmd[2] in verbs]


def _request(layout: Path, engine: Engine) -> StageRequest:
    run_id = uuid4()
    run = layout / "runs" / run_id.hex
    (run / "input").mkdir(parents=True)
    output = run / engine.value
    output.mkdir()
    path = run / "input" / "capture.pcap"
    path.write_bytes((layout / "synthetic.pcap").read_bytes())
    return StageRequest(
        OfflineScope(run_id, validate_pcap(path, max_bytes=1024), Origin.LAB_SIMULATION),
        engine,
        path,
        output,
    )


def test_adapt01_command_builder(layout: Path) -> None:
    fake = FakeDocker()
    _analyze(layout, fake)
    assert len(_verbs(fake, "create")) == 2
    for args in _verbs(fake, "create"):
        assert _options(args, "--pull") == ["never"]
        assert _options(args, "--log-driver") == ["none"]
        assert _options(args, "--memory-swap") == [str(512 * 1024**2)]
        assert "--no-healthcheck" in args
        assert "--rm" not in args
    verbs = {" ".join(arg[1:3]) for arg in fake.calls}
    assert verbs == {
        "image inspect",
        "container ls",
        "container inspect",
        "container create",
        "container start",
        "container wait",
        "container rm",
    }


@pytest.mark.parametrize("fault", ["mount_injection", "mount_overlap"])
def test_adapt02_rejects_mount_argument_injection(layout: Path, fault: str) -> None:
    fake = FakeDocker(fault=fault)
    with pytest.raises(EngineError):
        _analyze(layout, fake)
    assert _verbs(fake, "create") == []
    assert _handoffs(layout) == []


@pytest.mark.parametrize("fault", ["image", "image_volume", "tag", "version"])
def test_adapt03_digest_validation(layout: Path, fault: str) -> None:
    fake = FakeDocker(fault=fault)
    images = dict(IMAGES)
    if fault in {"tag", "version"}:
        image = images[Engine.SURICATA]
        images[Engine.SURICATA] = (
            replace(image, digest="latest")
            if fault == "tag"
            else replace(image, version="bad version")
        )
    with (
        pytest.raises(EngineError),
        _adapter(layout, fake, images).reserve(SequentialLimits()) as session,
    ):
        session.run(_request(layout, Engine.SURICATA))
    assert _verbs(fake, "create") == []


@pytest.mark.parametrize(
    "fault", ["network", "root", "user", "caps", "memory", "cpu", "pids", "mount"]
)
def test_adapt04_to_11_policy_mismatch(layout: Path, fault: str) -> None:
    fake = FakeDocker(fault=fault)
    with pytest.raises(EngineError):
        _analyze(layout, fake)
    assert len(_verbs(fake, "create")) == 1
    assert _verbs(fake, "start", "kill") == []
    assert len(_verbs(fake, "rm")) == 1
    assert _handoffs(layout) == []
    assert not _quarantined(layout)


@pytest.mark.parametrize("cores", [1.0, 0.29])
def test_adapt09_cpu_period_and_quota(layout: Path, cores: float) -> None:
    fake = FakeDocker()
    with _adapter(layout, fake).reserve(replace(SequentialLimits(), cpu_cores=cores)) as session:
        session.run(_request(layout, Engine.SURICATA))
    args = _verbs(fake, "create")[0]
    assert _options(args, "--cpu-period") == ["100000"]
    assert _options(args, "--cpu-quota") == ["100000" if cores == 1 else "29000"]


def test_adapt12_labels_tie_run_capture_and_engine(layout: Path) -> None:
    fake = FakeDocker()
    result = _analyze(layout, fake)
    nonce = set()
    for container in fake.created:
        labels = container["Config"]["Labels"]
        assert labels[LABEL] == "v1"
        assert labels[f"{LABEL}.run"] == result.scope.run_id.hex
        assert labels[f"{LABEL}.capture"] == result.scope.pcap.sha256
        assert labels[f"{LABEL}.engine"] in {"suricata", "zeek"}
        nonce.add(labels[f"{LABEL}.token"])
    assert len(nonce) == 2


@pytest.mark.parametrize("fault", ["bad_id", "id_swap", "foreign", "owner_at_cleanup"])
def test_adapt13_14_deny_unowned_mutation(layout: Path, fault: str) -> None:
    fake = FakeDocker(fault=fault)
    with pytest.raises(EngineError):
        _analyze(layout, fake)
    assert _verbs(fake, "kill", "rm") == []
    assert len(_verbs(fake, "start")) == (1 if fault == "owner_at_cleanup" else 0)
    assert _quarantined(layout)
    assert _handoffs(layout) == []


@pytest.mark.parametrize(
    "fault",
    ["missing_inspect", "post_start_inspect", "restart", "cgroup", "quota", "daemon", "fast_exit"],
)
def test_adapt15_16_require_stage_proofs(layout: Path, fault: str) -> None:
    fake = FakeDocker(fault=fault)
    with pytest.raises(EngineError):
        _analyze(layout, fake)
    assert len(_verbs(fake, "start")) == (
        1 if fault in {"post_start_inspect", "cgroup", "fast_exit"} else 0
    )
    if fault == "post_start_inspect":
        assert _verbs(fake, "kill", "rm") == []
        assert _quarantined(layout)
    assert _handoffs(layout) == []


def test_adapt17_18_20_order_release_and_global_lease(layout: Path) -> None:
    fake = FakeDocker()
    adapter = _adapter(layout, fake)
    with adapter.reserve(SequentialLimits()) as first:
        with (
            pytest.raises(EngineError, match="docker_lease_unavailable"),
            adapter.reserve(SequentialLimits()),
        ):
            pytest.fail("lease was acquired twice")
        assert first.idle()
    result = _analyze(layout, fake)
    first_release = fake.events.index("released:" + "1" * 64)
    assert fake.events.index("exit:suricata") < fake.events.index("rm:suricata") < first_release
    assert first_release < fake.events.index("create:zeek")
    assert result.manifest.is_file()


@pytest.mark.parametrize(
    "fault", ["residue", "rm_failure", "release", "kill_stuck", "orphan", "running"]
)
def test_adapt19_cleanup_uncertain_or_no_verified_exit(layout: Path, fault: str) -> None:
    fake = FakeDocker(fault=fault)
    with pytest.raises(EngineError):
        _analyze(layout, fake)
    assert len(_verbs(fake, "create")) == (0 if fault == "orphan" else 1)
    assert _handoffs(layout) == []
    if fault != "running":
        assert _quarantined(layout)
        with (
            pytest.raises(EngineError, match="docker_lease_unavailable"),
            _adapter(layout, FakeDocker()).reserve(SequentialLimits()),
        ):
            pytest.fail("quarantined lease was acquired")


@pytest.mark.parametrize("fault", ["timeout", "create_timeout"])
def test_adapt21_timeout(layout: Path, fault: str) -> None:
    fake = FakeDocker(fault=fault)
    with pytest.raises(EngineError):
        _analyze(layout, fake)
    if fault == "timeout":
        assert len(_verbs(fake, "kill")) == len(_verbs(fake, "rm")) == 1
        assert not _quarantined(layout)
    else:
        assert _verbs(fake, "kill", "rm") == []
        assert _quarantined(layout)
    assert _handoffs(layout) == []


def test_adapt22_cancellation(layout: Path) -> None:
    fake = FakeDocker(fault="cancel")
    with pytest.raises(KeyboardInterrupt):
        _analyze(layout, fake)
    assert len(_verbs(fake, "kill", "rm")) == 2
    assert not _quarantined(layout)
    assert _handoffs(layout) == []


def test_adapt22_cancel_create_quarantines_unknown_id(layout: Path) -> None:
    fake = FakeDocker(fault="cancel_create")
    with pytest.raises(KeyboardInterrupt):
        _analyze(layout, fake)
    assert _verbs(fake, "kill", "rm") == []
    assert _quarantined(layout)
    assert _handoffs(layout) == []


def test_adapt14_rechecks_owner_before_rm_after_kill(layout: Path) -> None:
    fake = FakeDocker(fault="owner_after_kill")
    with pytest.raises(EngineError):
        _analyze(layout, fake)
    assert len(_verbs(fake, "kill")) == 1
    assert _verbs(fake, "rm") == []
    assert _quarantined(layout)
    assert _handoffs(layout) == []


@pytest.mark.parametrize("fault", ["cli_error", "start_error", "nonzero", "exit_mismatch"])
def test_adapt23_24_error_paths(layout: Path, fault: str) -> None:
    fake = FakeDocker(fault=fault)
    with pytest.raises(EngineError) as exc:
        _analyze(layout, fake)
    assert ".invalid" not in str(exc.value)
    assert len(_verbs(fake, "create", "rm")) == 2
    assert not _quarantined(layout)
    assert _handoffs(layout) == []


@pytest.mark.parametrize("fault", ["tamper", "partial"])
def test_adapt25_27_handoff_rejects_output_changes(layout: Path, fault: str) -> None:
    fake = FakeDocker(fault=fault)
    with pytest.raises(EngineError):
        _analyze(layout, fake)
    assert len(_verbs(fake, "create")) == (2 if fault == "tamper" else 1)
    assert _handoffs(layout) == []


def test_adapt26_scope_mismatch(layout: Path) -> None:
    fake = FakeDocker()
    with _adapter(layout, fake).reserve(SequentialLimits()) as session:
        session.run(_request(layout, Engine.SURICATA))
        with pytest.raises(EngineError, match="docker_scope_mismatch"):
            session.run(_request(layout, Engine.ZEEK))
    assert len(_verbs(fake, "create")) == 1


def test_adapt20_rechecks_first_output_before_zeek(layout: Path) -> None:
    fake = FakeDocker()
    first = _request(layout, Engine.SURICATA)
    zeek_dir = first.output_dir.parent / "zeek"
    zeek_dir.mkdir()
    second = replace(first, engine=Engine.ZEEK, output_dir=zeek_dir)
    with _adapter(layout, fake).reserve(SequentialLimits()) as session:
        session.run(first)
        log = first.output_dir / "eve.json"
        log.write_bytes(log.read_bytes().replace(b"192.0.2.1", b"192.0.2.9"))
        with pytest.raises(EngineError, match="docker_prior_output_changed"):
            session.run(second)
    assert len(_verbs(fake, "create")) == 1
    assert _handoffs(layout) == []


def test_adapt27_atomic_manifest(layout: Path) -> None:
    result = _analyze(layout, FakeDocker())
    assert _handoffs(layout) == [result.manifest]
    payload = json.loads(result.manifest.read_text(encoding="utf-8"))
    assert payload["pcap"]["sha256"] == payload["capture_id"]
    assert [stage["engine"] for stage in payload["engines"]] == ["suricata", "zeek"]
    assert [stage["version"] for stage in payload["engines"]] == ["8.0.8", "9.0.1"]
    assert all(stage["run_id"] == payload["run_id"] for stage in payload["engines"])
    assert not list((layout / "runs").rglob("handoff.pending"))


def test_adapt29_30_cli_gate(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def forbidden(*args: Any) -> None:
        pytest.fail("live dependency function invoked")

    for name in ("create_engine", "_redis", "get_settings", "get_ingest_settings"):
        monkeypatch.setattr(cli, name, forbidden)
    monkeypatch.setattr(os, "environ", {})
    args = [
        "analyze",
        "synthetic.pcap",
        "--classification",
        "lab_fixture",
        "--engine-mode",
        "sequential",
    ]
    assert cli.main(args) == 3
    assert json.loads(capsys.readouterr().out) == {
        "status": "failed",
        "code": "sequential_runner_unavailable",
    }
