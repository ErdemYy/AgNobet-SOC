"""Fail-closed validation of mount and kernel hard-quota evidence."""

from __future__ import annotations

import re
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal
from uuid import UUID

from agnobet_ingest.engines import EngineError
from agnobet_ingest.sequential import SequentialLimits, _local_path

_ENGINE = Literal["suricata", "zeek"]
_HEX64 = re.compile(r"[a-f0-9]{64}")


@dataclass(frozen=True, slots=True)
class QuotaScope:
    bridge_nonce: UUID
    platform_fingerprint: str
    fs_namespace: str
    mount_namespace: str
    container_id: str
    run_id: UUID
    engine: _ENGINE


@dataclass(frozen=True, slots=True)
class RuntimeLayout:
    run_root: Path
    capture: Path
    sensors: Path
    output: Path
    daemon_input: PurePosixPath
    daemon_sensors: PurePosixPath
    daemon_output: PurePosixPath
    output_fs_identity: str


@dataclass(frozen=True, slots=True)
class KernelQuota:
    mechanism: Literal["project", "dedicated", "tmpfs", "soft"]
    domain: str
    hard_bytes: int
    hard_inodes: int
    used_bytes: int
    used_inodes: int
    enforced: bool
    exclusive: bool


@dataclass(frozen=True, slots=True)
class InspectMount:
    target: str
    source: str
    writable: bool


@dataclass(frozen=True, slots=True)
class KernelMount:
    target: str
    source: str
    writable: bool
    mount_id: int
    fs_identity: str
    fs_type: str
    quota: KernelQuota | None = None


@dataclass(frozen=True, slots=True)
class QuotaSnapshot:
    scope: QuotaScope
    complete: bool
    root_read_only: bool
    inspect_mounts: tuple[InspectMount, ...]
    kernel_mounts: tuple[KernelMount, ...]


@dataclass(frozen=True, slots=True)
class QuotaDecision:
    reason: str
    scope: QuotaScope | None = None
    writable_mount_ids: frozenset[int] = frozenset()

    @property
    def verified(self) -> bool:
        return (
            self.reason == "verified" and self.scope is not None and bool(self.writable_mount_ids)
        )

    @property
    def real_quota_accepted(self) -> Literal[False]:
        return False


@dataclass(frozen=True, slots=True)
class ReleaseObservation:
    scope: QuotaScope
    container_absent: bool
    cgroup_absent: bool
    remaining_mount_ids: frozenset[int]
    evidence_preserved: bool
    namespace_observation_complete: bool


def _canonical_linux(path: str) -> bool:
    parsed = PurePosixPath(path)
    return (
        bool(re.fullmatch(r"/[A-Za-z0-9_./ -]*", path))
        and parsed.anchor == "/"
        and str(parsed) == path
        and ".." not in parsed.parts
    )


def _layout(layout: RuntimeLayout, scope: QuotaScope) -> bool:
    try:
        root = _local_path(layout.run_root)
        paths = tuple(_local_path(p) for p in (layout.capture, layout.sensors, layout.output))
    except OSError:
        return False
    # _local_path also raises EngineError for traversals and links. It is handled by the caller.
    capture, sensors, output = paths
    run = root / scope.run_id.hex
    daemon_paths = tuple(
        map(str, (layout.daemon_input, layout.daemon_sensors, layout.daemon_output))
    )
    return (
        capture == run / "input" / "capture.pcap"
        and output == run / scope.engine
        and stat.S_ISREG(capture.lstat().st_mode)
        and capture.lstat().st_nlink == 1
        and stat.S_ISDIR(sensors.lstat().st_mode)
        and stat.S_ISDIR(output.lstat().st_mode)
        and output not in sensors.parents
        and sensors not in output.parents
        and sensors != output
        and all(path != "/" and _canonical_linux(path) for path in daemon_paths)
        and all(
            left != right and left not in right.parents and right not in left.parents
            for index, left in enumerate(
                (layout.daemon_input, layout.daemon_sensors, layout.daemon_output)
            )
            for right in (layout.daemon_input, layout.daemon_sensors, layout.daemon_output)[:index]
        )
    )


def _valid_quota(mount: KernelMount, *, maximum_bytes: int) -> bool:
    quota = mount.quota
    if quota is None or quota.enforced is not True or quota.exclusive is not True:
        return False
    if not quota.domain or any(
        type(value) is not int
        for value in (
            quota.hard_bytes,
            quota.hard_inodes,
            quota.used_bytes,
            quota.used_inodes,
        )
    ):
        return False
    if not (
        0 <= quota.used_bytes < quota.hard_bytes <= maximum_bytes
        and 0 <= quota.used_inodes < quota.hard_inodes <= 64
    ):
        return False
    if mount.target == "/output":
        return quota.mechanism in {"project", "dedicated"} and mount.fs_type in {"ext4", "xfs"}
    return quota.mechanism == "tmpfs" and mount.fs_type == "tmpfs"


def verify_quota(
    layout: RuntimeLayout,
    expected: QuotaScope,
    snapshot: QuotaSnapshot | None,
    limits: SequentialLimits,
) -> QuotaDecision:
    if (
        snapshot is None
        or snapshot.scope != expected
        or not _HEX64.fullmatch(expected.container_id)
        or not _HEX64.fullmatch(expected.platform_fingerprint)
        or expected.run_id.int == 0
        or expected.bridge_nonce.int == 0
        or expected.engine not in ("suricata", "zeek")
        or not expected.fs_namespace
        or not expected.mount_namespace
        or snapshot.complete is not True
        or snapshot.root_read_only is not True
    ):
        return QuotaDecision("unverified_mount_namespace")
    try:
        if not _layout(layout, expected):
            return QuotaDecision("unsafe_writable_layout")
    except (OSError, EngineError):
        return QuotaDecision("unsafe_writable_layout")

    binds = {
        "/input": (str(layout.daemon_input), False),
        "/agnobet": (str(layout.daemon_sensors), False),
        "/output": (str(layout.daemon_output), True),
    }
    scratch = {"/tmp", "/dev/shm"}  # noqa: S108 - container mount targets, not host paths
    if expected.engine == "suricata":
        scratch |= {"/var/run/suricata", "/var/log/suricata"}
    inspected = {item.target: (item.source, item.writable) for item in snapshot.inspect_mounts}
    kernel = {item.target: item for item in snapshot.kernel_mounts}
    if (
        len(inspected) != len(snapshot.inspect_mounts)
        or len(kernel) != len(snapshot.kernel_mounts)
        or inspected != binds
        or "/" not in kernel
        or kernel["/"].writable is not False
        or not (set(binds) | scratch).issubset(kernel)
        or any(type(item.writable) is not bool for item in snapshot.inspect_mounts)
        or any(type(item.writable) is not bool for item in snapshot.kernel_mounts)
        or any(
            (kernel[target].source, kernel[target].writable) != contract
            for target, contract in binds.items()
        )
        or {item.target for item in kernel.values() if item.writable} != (scratch | {"/output"})
    ):
        return QuotaDecision("mount_layout_mismatch")
    ids = {item.mount_id for item in kernel.values()}
    if (
        kernel["/output"].fs_identity != layout.output_fs_identity
        or len(ids) != len(kernel)
        or any(
            type(item.mount_id) is not int
            or item.mount_id <= 0
            or not item.fs_identity
            or not _canonical_linux(item.target)
            for item in kernel.values()
        )
    ):
        return QuotaDecision("unverified_filesystem_identity")

    writable = [item for item in kernel.values() if item.writable]
    scratch_bytes = 0
    quota_keys = set()
    for item in writable:
        ceiling = limits.output_bytes if item.target == "/output" else limits.scratch_bytes
        if not _valid_quota(item, maximum_bytes=ceiling) or item.quota is None:
            return QuotaDecision("hard_quota_unverified")
        key = item.fs_identity, item.quota.domain
        if key in quota_keys:
            return QuotaDecision("shared_quota_domain")
        quota_keys.add(key)
        if item.target != "/output":
            scratch_bytes += item.quota.hard_bytes
    if scratch_bytes > limits.scratch_bytes:
        return QuotaDecision("scratch_budget_exceeded")
    return QuotaDecision("verified", expected, frozenset(item.mount_id for item in writable))


def release_verified(quota: QuotaDecision, observed: ReleaseObservation) -> bool:
    return (
        quota.verified
        and observed.scope == quota.scope
        and observed.namespace_observation_complete is True
        and observed.container_absent is True
        and observed.cgroup_absent is True
        and observed.evidence_preserved is True
        and not quota.writable_mount_ids.intersection(observed.remaining_mount_ids)
    )
