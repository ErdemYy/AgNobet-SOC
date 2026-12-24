"""Low-memory preparation acceptance with signed fake data and no daemon access."""

from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import replace
from pathlib import Path, PurePosixPath
from typing import Any
from uuid import UUID, uuid4

import pytest

from agnobet_ingest import cli, runtime_lease
from agnobet_ingest.docker_platform import HostResources, PilotAuthorization
from agnobet_ingest.runtime_bridge import (
    AdmissionFacts,
    GuestSample,
    PlatformIdentity,
    RuntimeBridge,
    SignedGuestSample,
    assess_preparation,
)
from agnobet_ingest.runtime_lease import (
    LeaseDenied,
    LeaseScope,
    LeaseStore,
    StageRelease,
    provision_lease,
)
from agnobet_ingest.runtime_quota import (
    InspectMount,
    KernelMount,
    KernelQuota,
    QuotaScope,
    QuotaSnapshot,
    ReleaseObservation,
    RuntimeLayout,
    release_verified,
    verify_quota,
)
from agnobet_ingest.sequential import SequentialLimits

GIB = 1024**3
MIB = 1024**2
NS = 10**9
KEY = bytes(range(32))
CID = "a" * 64
LIMITS = SequentialLimits()
AUTH = PilotAuthorization("4M-A3.2", True, True)
IDENTITY = PlatformIdentity(
    "host-qa",
    UUID(int=1),
    "docker-daemon-id",
    "desktop-linux",
    "npipe:////./pipe/dockerDesktopLinuxEngine",
    UUID(int=2),
    UUID(int=3),
    "guest-procfs:4026531840",
    "guest-cgroup:4026531835",
    "guest-mnt:4026531841",
    "vm-fs:synthetic",
)


def _signed(sample: GuestSample) -> SignedGuestSample:
    return SignedGuestSample(sample, hmac.new(KEY, sample.message(), hashlib.sha256).hexdigest())


def _bridge() -> Any:
    now = [100 * NS]
    provider = RuntimeBridge(IDENTITY, KEY, lambda: now[0])
    challenge = provider.challenge()
    host = HostResources(100.5, 16 * GIB, 5 * GIB, 5 * GIB, 11 * GIB, 22, 8, 9 * GIB, 85 * MIB)
    sample = GuestSample(
        challenge.nonce,
        IDENTITY,
        7 * NS,
        7 * NS + 10000,
        7 * NS + 20000,
        3 * 1024**2,
        4 * 1024**2,
        4 * GIB,
        ("cpu", "memory", "pids"),
        0,
        0,
    )
    now[0] += NS
    return provider, now, host, sample


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("daemon", "foreign-daemon"),
        ("endpoint", "unix:///run/other.sock"),
        ("context", "wrong-context"),
        ("wsl_instance", UUID(int=22)),
        ("vm_boot", UUID(int=33)),
        ("memory_namespace", "foreign-mem"),
        ("cgroup_namespace", "foreign-cgroup"),
        ("mount_namespace", "foreign-mount"),
        ("filesystem_namespace", "foreign-fs"),
        ("host_boot", UUID(int=99)),
    ],
)
def test_bridge_identity_mismatches(field: str, bad: Any) -> None:
    provider, _, host, sample = _bridge()
    other = replace(IDENTITY, **{field: bad})
    assert (
        provider.verify(other, host, _signed(replace(sample, identity=other))).reason
        == "namespace_identity_mismatch"
    )


@pytest.mark.parametrize(
    ("fault", "reason"),
    [
        ("stale", "stale_or_wrong_challenge"),
        ("nonce", "stale_or_wrong_challenge"),
        ("host_clock", "host_clock_misaligned"),
        ("guest_clock", "guest_clock_misaligned"),
        ("overlong", "guest_clock_misaligned"),
        ("controllers", "missing_cgroup_controller"),
        ("missing", "missing_snapshot"),
        ("signature", "unverified_attestation"),
        ("memory", "invalid_guest_resources"),
        ("no_key", "unverified_attester"),
    ],
)
def test_bridge_freshness_and_attestation(fault: str, reason: str) -> None:
    provider, now, host, sample = _bridge()
    if fault == "stale":
        now[0] += 2 * NS
    if fault == "nonce":
        sample = replace(sample, nonce=uuid4())
    if fault == "host_clock":
        host = replace(host, sampled_at=99)
    if fault == "guest_clock":
        sample = replace(sample, sample_vm_ns=1)
    if fault == "overlong":
        sample = replace(sample, response_vm_ns=20 * NS)
    if fault == "controllers":
        sample = replace(sample, controllers=("cpu", "memory"))
    if fault == "memory":
        sample = replace(sample, available_kib=sample.total_kib + 1)
    envelope = _signed(sample)
    if fault == "signature":
        envelope = replace(envelope, signature="0" * 64)
    if fault == "no_key":
        provider = RuntimeBridge(IDENTITY, None, lambda: now[0])
        provider.challenge()
    result = provider.verify(IDENTITY, host, None if fault == "missing" else envelope)
    assert result.reason == reason
    assert not result.verified


def test_bridge_valid_resource_units_and_replay() -> None:
    provider, _, host, sample = _bridge()
    result = provider.verify(IDENTITY, host, _signed(sample))
    assert result.verified
    assert result.host == host
    assert result.vm is not None
    assert result.vm.available_memory_bytes == 3 * GIB
    assert result.vm.sampled_at == 100
    assert result.host.sampled_at == 100.5
    assert result.expires_ns == 105 * NS
    assert not provider.verify(IDENTITY, host, _signed(sample)).verified


@pytest.fixture
def quota_fixture(tmp_path: Path) -> Any:
    run_id = UUID(int=4)
    root = tmp_path / "runs"
    capture = root / run_id.hex / "input" / "capture.pcap"
    output = root / run_id.hex / "suricata"
    sensors = tmp_path / "sensors"
    capture.parent.mkdir(parents=True)
    capture.write_bytes(b"private synthetic capture, never replayed")
    output.mkdir()
    sensors.mkdir()
    layout = RuntimeLayout(
        root,
        capture,
        sensors,
        output,
        PurePosixPath("/private/input"),
        PurePosixPath("/private/sensors"),
        PurePosixPath("/private/output"),
        "ext4-output-fs",
    )
    scope = QuotaScope(
        UUID(int=5),
        IDENTITY.fingerprint,
        IDENTITY.filesystem_namespace,
        IDENTITY.mount_namespace,
        CID,
        run_id,
        "suricata",
    )
    binds = tuple(
        InspectMount(f"/{target}", str(source), target == "output")
        for target, source in zip(
            ("input", "agnobet", "output"),
            (layout.daemon_input, layout.daemon_sensors, layout.daemon_output),
            strict=True,
        )
    )
    ext = KernelQuota("project", "project-7", 16 * MIB, 32, 0, 0, True, True)
    kernel = [
        KernelMount(
            item.target,
            item.source,
            item.writable,
            number,
            "ext4-output-fs" if item.writable else "readonly-fs",
            "ext4",
            ext if item.writable else None,
        )
        for number, item in enumerate(binds, 1)
    ]
    for number, dest in enumerate(
        ("/tmp", "/dev/shm", "/var/run/suricata", "/var/log/suricata"),  # noqa: S108
        4,
    ):
        kernel.append(
            KernelMount(
                dest,
                "tmpfs",
                True,
                number,
                f"scratch-{number}",
                "tmpfs",
                KernelQuota("tmpfs", f"scratch-{number}", 8 * MIB, 32, 0, 0, True, True),
            )
        )
    kernel.append(KernelMount("/", "overlay", False, 50, "isolated-rootfs", "overlay"))
    return layout, scope, QuotaSnapshot(scope, True, True, binds, tuple(kernel))


@pytest.mark.parametrize(
    ("fault", "reason"),
    [
        ("extra_writable", "mount_layout_mismatch"),
        ("root_overlay", "mount_layout_mismatch"),
        ("missing_root", "mount_layout_mismatch"),
        ("filesystem", "unverified_filesystem_identity"),
        ("bytes", "hard_quota_unverified"),
        ("inode", "hard_quota_unverified"),
        ("mount", "mount_layout_mismatch"),
        ("input_rw", "mount_layout_mismatch"),
        ("unsupported", "hard_quota_unverified"),
        ("soft", "hard_quota_unverified"),
        ("enforced", "hard_quota_unverified"),
        ("missing_quota", "hard_quota_unverified"),
        ("namespace", "unverified_mount_namespace"),
        ("no_snapshot", "unverified_mount_namespace"),
        ("incomplete", "unverified_mount_namespace"),
        ("scratch", "scratch_budget_exceeded"),
        ("shared", "shared_quota_domain"),
        ("overlap", "unsafe_writable_layout"),
    ],
)
def test_quota_rejects_unproven_writable_roots(quota_fixture: Any, fault: str, reason: str) -> None:
    layout, scope, snapshot = quota_fixture
    mounts = list(snapshot.kernel_mounts)
    output = mounts[2]
    assert output.quota is not None
    if fault == "extra_writable":
        mounts.append(replace(output, target="/overlay", mount_id=35))
    if fault == "root_overlay":
        mounts[-1] = replace(mounts[-1], writable=True)
    if fault == "missing_root":
        mounts.pop()
    if fault == "filesystem":
        mounts[2] = replace(output, fs_identity="other-filesystem")
    if fault == "bytes":
        mounts[2] = replace(output, quota=replace(output.quota, hard_bytes=LIMITS.output_bytes + 1))
    if fault == "inode":
        mounts[2] = replace(output, quota=replace(output.quota, hard_inodes=0))
    if fault == "mount":
        mounts[2] = replace(output, source="/foreign")
    if fault == "input_rw":
        mounts[0] = replace(mounts[0], writable=True)
    if fault == "unsupported":
        mounts[2] = replace(output, fs_type="9p")
    if fault == "soft":
        mounts[2] = replace(output, quota=replace(output.quota, mechanism="soft"))
    if fault == "enforced":
        mounts[2] = replace(output, quota=replace(output.quota, enforced=False))
    if fault == "missing_quota":
        mounts[2] = replace(output, quota=None)
    if fault == "namespace":
        snapshot = replace(snapshot, scope=replace(scope, mount_namespace="unrelated"))
    if fault == "incomplete":
        snapshot = replace(snapshot, complete=False)
    if fault == "scratch":
        mounts[3] = replace(mounts[3], quota=replace(mounts[3].quota, hard_bytes=10 * MIB))
    if fault == "shared":
        mounts[4] = replace(mounts[3], mount_id=5, target="/dev/shm")  # noqa: S108
    if fault == "overlap":
        layout = replace(layout, daemon_output=layout.daemon_input / "writable")
    result = verify_quota(
        layout,
        scope,
        None if fault == "no_snapshot" else replace(snapshot, kernel_mounts=tuple(mounts)),
        LIMITS,
    )
    assert result.reason == reason
    assert result.real_quota_accepted is False


def test_quota_reparse_and_traversal(quota_fixture: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    layout, scope, snapshot = quota_fixture
    assert (
        verify_quota(
            replace(layout, output=layout.output / ".." / "suricata"), scope, snapshot, LIMITS
        ).reason
        == "unsafe_writable_layout"
    )
    old = Path.lstat

    def reparse(path: Path) -> Any:
        if path == layout.output:
            return SimpleNamespace(st_mode=0, st_file_attributes=0x400)
        return old(path)

    monkeypatch.setattr(Path, "lstat", reparse)
    assert verify_quota(layout, scope, snapshot, LIMITS).reason == "unsafe_writable_layout"


def test_quota_valid_mock_and_cleanup(quota_fixture: Any) -> None:
    layout, scope, snapshot = quota_fixture
    out = verify_quota(layout, scope, snapshot, LIMITS)
    assert out.verified
    assert out.real_quota_accepted is False
    released = ReleaseObservation(scope, True, True, frozenset(), True, True)
    assert release_verified(out, released)
    assert not release_verified(out, replace(released, remaining_mount_ids=frozenset({3})))
    assert not release_verified(out, replace(released, cgroup_absent=False))
    assert not release_verified(out, replace(released, container_absent=False))
    assert not release_verified(out, replace(released, evidence_preserved=False))
    assert not release_verified(out, replace(released, namespace_observation_complete=False))
    assert not release_verified(out, replace(released, scope=replace(scope, container_id="d" * 64)))


@pytest.fixture
def store_fixture(tmp_path: Path) -> Any:
    scope = LeaseScope(IDENTITY.daemon, IDENTITY.fingerprint)
    pin = provision_lease(tmp_path, scope, KEY)
    return LeaseStore(tmp_path, scope, pin, KEY), scope, pin, tmp_path / scope.slot


def _proof(record: Any, **changes: Any) -> Any:
    base = StageRelease(
        record.run_id, record.nonce, record.engine, record.container_id, True, True, "b" * 64
    )
    return replace(base, **changes)


def test_lease_owner_continuity_and_release(store_fixture: Any) -> None:
    store, _, _, _ = store_fixture
    run = uuid4()
    with store.reserve(run) as lease:
        first = lease.assert_current()
        assert first.pid == os.getpid()
        assert first.process_start > 0
        assert first.acquired_ns > 0
        with pytest.raises(LeaseDenied, match="engine_handoff_unverified"):
            lease.advance(_proof(first))
        lease.mark_launch()
        with pytest.raises(LeaseDenied, match="engine_already_reserved"):
            lease.mark_launch()
        with pytest.raises(LeaseDenied, match="release_unverified"):
            lease.release(_proof(lease.assert_current()))
        lease.attach_container(CID)
        current = lease.assert_current()
        with pytest.raises(LeaseDenied, match="release_unverified"):
            lease.advance(_proof(current, nonce=uuid4()))
        with pytest.raises(LeaseDenied, match="release_unverified"):
            lease.advance(_proof(current, resources_released=False))
        next_engine = lease.advance(_proof(current))
        assert (next_engine.engine, next_engine.nonce, next_engine.run_id) == (
            "zeek",
            first.nonce,
            run,
        )
        with pytest.raises(LeaseDenied, match="lease_busy"), store.reserve(run):
            pytest.fail("engine gap released the lease")
        lease.release(_proof(next_engine))
    with store.reserve(run) as second:
        after = second.assert_current()
        assert (after.engine, after.run_id) == ("suricata", run)
        assert after.nonce != first.nonce
        second.release(_proof(after))


def test_lease_stale_quarantine(store_fixture: Any) -> None:
    store, _, _, root = store_fixture
    with store.reserve(uuid4()) as lease:
        lease.mark_launch()
    with pytest.raises(LeaseDenied, match="lease_quarantined"), store.reserve(uuid4()):
        pytest.fail("released OS handle silently admitted stale state")
    assert (root / "lease.quarantine").is_file()


@pytest.mark.parametrize(
    "fault",
    [
        "pid_reuse",
        "nonce_tamper",
        "same_inode_tamper",
        "daemon_change",
        "namespace_change",
        "root_link",
    ],
)
def test_lease_scope_and_tampering(
    store_fixture: Any, fault: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, scope, pin, root = store_fixture
    if fault in {"daemon_change", "namespace_change"}:
        changed = replace(
            scope,
            **({"daemon": "other-daemon"} if fault == "daemon_change" else {"namespace": "d" * 64}),
        )
        with (
            pytest.raises(LeaseDenied, match=r"lease_pin_changed|lease_scope_mismatch"),
            LeaseStore(root.parent, changed, pin, KEY).reserve(uuid4()),
        ):
            pytest.fail("foreign identity admitted")
        return
    with store.reserve(uuid4()) as lease:
        record = lease.assert_current()
        if fault == "pid_reuse":
            monkeypatch.setattr(runtime_lease, "_owner_start", lambda: record.process_start + 1)
        if fault in {"nonce_tamper", "same_inode_tamper"}:
            state = root / "lease.json"
            value = state.read_bytes()
            state.write_bytes(
                value.replace(str(record.nonce).encode(), str(uuid4()).encode())
                if fault == "nonce_tamper"
                else value + b" "
            )
        if fault == "root_link":
            from types import SimpleNamespace

            old = Path.lstat
            monkeypatch.setattr(
                Path,
                "lstat",
                lambda path: (
                    SimpleNamespace(st_mode=0, st_file_attributes=0x400)
                    if path == root
                    else old(path)
                ),
            )
        with pytest.raises(
            LeaseDenied, match=r"lease_owner_changed|lease_state_changed|lease_pin_changed"
        ):
            lease.assert_current()


def test_lease_timeout_and_cancellation(store_fixture: Any) -> None:
    store, _, _, _ = store_fixture
    with (
        pytest.raises(LeaseDenied, match="lease_cancelled"),
        store.reserve(uuid4(), cancelled=lambda: True),
    ):
        pytest.fail("cancelled claimant accepted")
    with store.reserve(uuid4()) as lease:
        with (
            pytest.raises(LeaseDenied, match="lease_timeout"),
            store.reserve(uuid4(), timeout=0.03),
        ):
            pytest.fail("busy claimant accepted")
        lease.release(_proof(lease.assert_current()))


def test_lease_pending_writer_is_busy_not_abandoned(store_fixture: Any) -> None:
    store, _, _, root = store_fixture
    with store.reserve(uuid4()) as lease:
        pending = root / "lease.pending"
        pending.write_bytes(b"simulated owner is publishing")
        with pytest.raises(LeaseDenied, match="lease_busy"), store.reserve(uuid4()):
            pytest.fail("concurrent claimant admitted during journal publication")
        pending.unlink()
        lease.release(_proof(lease.assert_current()))


@pytest.mark.parametrize(
    ("fault", "issue"),
    [
        ("none", None),
        ("host", "host_memory"),
        ("vm", "vm_memory"),
        ("stale", "bridge_unverified"),
        ("quota", "quota_unverified"),
        ("lease", "lease_unverified"),
        ("orphan", "container_orphan_unverified"),
        ("image", "image_unverified"),
        ("policy", "container_policy_unverified"),
        ("cgroup", "container_cgroup_host_mismatch"),
        ("container", "lease_scope_mismatch"),
    ],
)
def test_admission_linkage(
    quota_fixture: Any, store_fixture: Any, fault: str, issue: str | None
) -> None:
    layout, scope, snapshot = quota_fixture
    store, _, _, _ = store_fixture
    bridge, now, host, sample = _bridge()
    if fault == "host":
        host = replace(host, available_memory_bytes=3 * GIB)
    if fault == "vm":
        sample = replace(sample, available_kib=1024**2)
    observed = bridge.verify(IDENTITY, host, _signed(sample))
    scope = replace(scope, bridge_nonce=sample.nonce)
    quota = verify_quota(
        layout, scope, None if fault == "quota" else replace(snapshot, scope=scope), LIMITS
    )
    facts = AdmissionFacts(
        IDENTITY,
        scope.run_id,
        scope.engine,
        CID,
        "foreign-cgroup" if fault == "cgroup" else IDENTITY.cgroup_namespace,
        fault != "orphan",
        fault != "image",
        fault != "policy",
    )
    if fault == "stale":
        now[0] += 5 * NS
    with store.reserve(scope.run_id) as reservation:
        reservation.mark_launch()
        reservation.attach_container("c" * 64 if fault == "container" else CID)
        decision = assess_preparation(
            observed,
            quota,
            None if fault == "lease" else reservation,
            facts,
            AUTH,
            LIMITS,
            now_ns=now[0],
        )
        assert decision.runtime_pilot_allowed is False
        assert decision.issues == (() if issue is None else (issue,))
        assert decision.prepared == (issue is None)
        reservation.release(_proof(reservation.assert_current()))


def test_admission_product_cli_locked(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def forbidden(*args: Any) -> None:
        pytest.fail("live CLI dependency reached")

    for key in ("get_settings", "get_ingest_settings", "_redis", "create_engine"):
        monkeypatch.setattr(cli, key, forbidden)
    monkeypatch.setattr(os, "environ", {})
    assert (
        cli.main(
            [
                "analyze",
                "synthetic.pcap",
                "--classification",
                "lab_fixture",
                "--engine-mode",
                "sequential",
            ]
        )
        == 3
    )
    assert '"code": "sequential_runner_unavailable"' in capsys.readouterr().out
