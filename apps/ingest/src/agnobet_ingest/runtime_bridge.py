"""Challenge-bound Docker Desktop/WSL observations and a closed pilot gate."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Literal
from uuid import UUID, uuid4

from agnobet_ingest.docker_platform import (
    HostResources,
    PilotAuthorization,
    VmResources,
    assess_pilot,
)
from agnobet_ingest.runtime_lease import Lease, LeaseDenied
from agnobet_ingest.runtime_quota import QuotaDecision
from agnobet_ingest.sequential import SequentialLimits

_NS = 1_000_000_000
_REQUIRED = {"cpu", "memory", "pids"}


@dataclass(frozen=True, slots=True)
class PlatformIdentity:
    host: str
    host_boot: UUID
    daemon: str
    context: str
    endpoint: str
    wsl_instance: UUID
    vm_boot: UUID
    memory_namespace: str
    cgroup_namespace: str
    mount_namespace: str
    filesystem_namespace: str

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(_canonical(asdict(self))).hexdigest()

    def valid(self) -> bool:
        tokens = (
            self.host,
            self.daemon,
            self.context,
            self.memory_namespace,
            self.cgroup_namespace,
            self.mount_namespace,
            self.filesystem_namespace,
        )
        return (
            all(re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", value) for value in tokens)
            and all(value.int != 0 for value in (self.host_boot, self.wsl_instance, self.vm_boot))
            and (
                self.endpoint == "npipe:////./pipe/dockerDesktopLinuxEngine"
                or bool(
                    re.fullmatch(
                        r"unix:///run/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*\.sock", self.endpoint
                    )
                )
            )
            and ".." not in self.endpoint.split("/")
        )


@dataclass(frozen=True, slots=True)
class GuestChallenge:
    nonce: UUID
    opened_ns: int


@dataclass(frozen=True, slots=True)
class GuestSample:
    nonce: UUID
    identity: PlatformIdentity
    request_vm_ns: int
    sample_vm_ns: int
    response_vm_ns: int
    available_kib: int
    total_kib: int
    disk_free_bytes: int
    controllers: tuple[str, ...]
    active_motors: int
    reserved_bytes: int

    def message(self) -> bytes:
        return b"agnobet/runtime-bridge/v1\x00" + _canonical(asdict(self))


@dataclass(frozen=True, slots=True)
class SignedGuestSample:
    sample: GuestSample
    signature: str


@dataclass(frozen=True, slots=True)
class BridgeDecision:
    reason: str
    identity: PlatformIdentity | None = None
    challenge_nonce: UUID | None = None
    expires_ns: int = 0
    host: HostResources | None = None
    vm: VmResources | None = None

    @property
    def verified(self) -> bool:
        return (
            self.reason == "verified"
            and self.identity is not None
            and self.challenge_nonce is not None
            and self.host is not None
            and self.vm is not None
        )


def _canonical(value: object) -> bytes:
    return json.dumps(value, default=str, separators=(",", ":"), sort_keys=True).encode("utf-8")


class RuntimeBridge:
    """Verify a provisioned local guest attester. No guest is discovered by name."""

    def __init__(
        self,
        expected: PlatformIdentity,
        attestation_key: bytes | None,
        clock_ns: Callable[[], int] = time.monotonic_ns,
    ) -> None:
        self._expected = expected
        self._key = attestation_key
        self._clock = clock_ns
        self._pending: GuestChallenge | None = None

    def challenge(self) -> GuestChallenge:
        self._pending = GuestChallenge(uuid4(), self._clock())
        return self._pending

    def verify(
        self,
        observed: PlatformIdentity | None,
        host: HostResources | None,
        signed: SignedGuestSample | None,
    ) -> BridgeDecision:
        pending, self._pending = self._pending, None
        now = self._clock()
        if pending is None or observed is None or host is None or signed is None:
            return BridgeDecision("missing_snapshot")
        if self._key is None or len(self._key) < 32:
            return BridgeDecision("unverified_attester")
        sample = signed.sample
        if not self._expected.valid() or observed != self._expected or sample.identity != observed:
            return BridgeDecision("namespace_identity_mismatch")
        digest = hmac.new(self._key, sample.message(), hashlib.sha256).hexdigest()
        if not re.fullmatch(r"[0-9a-f]{64}", signed.signature) or not hmac.compare_digest(
            digest, signed.signature
        ):
            return BridgeDecision("unverified_attestation")
        if sample.nonce != pending.nonce or not 0 <= now - pending.opened_ns <= 2 * _NS:
            return BridgeDecision("stale_or_wrong_challenge")
        if not pending.opened_ns / _NS <= host.sampled_at <= now / _NS:
            return BridgeDecision("host_clock_misaligned")
        # Compare elapsed intervals. Host and guest monotonic epochs are independent.
        ticks = (sample.request_vm_ns, sample.sample_vm_ns, sample.response_vm_ns)
        if (
            not all(type(tick) is int for tick in ticks)
            or not 0 <= ticks[0] <= ticks[1] <= ticks[2]
            or ticks[2] - ticks[0] > now - pending.opened_ns
        ):
            return BridgeDecision("guest_clock_misaligned")
        if (
            type(sample.available_kib) is not int
            or type(sample.total_kib) is not int
            or not 0 < sample.available_kib <= sample.total_kib <= 2**40
            or type(sample.disk_free_bytes) is not int
            or not 0 <= sample.disk_free_bytes <= 2**63 - 1
            or type(sample.active_motors) is not int
            or sample.active_motors < 0
            or type(sample.reserved_bytes) is not int
            or sample.reserved_bytes < 0
        ):
            return BridgeDecision("invalid_guest_resources")
        controllers = frozenset(sample.controllers)
        if not controllers.issuperset(_REQUIRED):
            return BridgeDecision("missing_cgroup_controller")
        vm = VmResources(
            pending.opened_ns / _NS,
            sample.available_kib * 1024,
            sample.total_kib * 1024,
            sample.disk_free_bytes,
            controllers,
            sample.active_motors,
            sample.reserved_bytes,
        )
        return BridgeDecision(
            "verified", observed, pending.nonce, pending.opened_ns + 5 * _NS, host, vm
        )


@dataclass(frozen=True, slots=True)
class AdmissionFacts:
    current_identity: PlatformIdentity
    run_id: UUID
    engine: Literal["suricata", "zeek"]
    container_id: str
    container_cgroup_namespace: str
    no_orphan: bool
    image_verified: bool
    policy_verified: bool


@dataclass(frozen=True, slots=True)
class PreparationDecision:
    issues: tuple[str, ...]

    @property
    def prepared(self) -> bool:
        return not self.issues

    @property
    def runtime_pilot_allowed(self) -> Literal[False]:
        return False


def assess_preparation(
    bridge: BridgeDecision,
    quota: QuotaDecision,
    lease: Lease | None,
    facts: AdmissionFacts,
    authorization: PilotAuthorization,
    limits: SequentialLimits,
    *,
    now_ns: int,
) -> PreparationDecision:
    issues: list[str] = []
    if (
        not bridge.verified
        or bridge.identity != facts.current_identity
        or bridge.host is None
        or bridge.vm is None
        or now_ns > bridge.expires_ns
    ):
        issues.append("bridge_unverified")
    else:
        issues.extend(
            assess_pilot(bridge.host, bridge.vm, authorization, limits, now=now_ns / _NS).issues
        )
    if (
        not quota.verified
        or quota.scope is None
        or quota.scope.bridge_nonce != bridge.challenge_nonce
        or quota.scope.container_id != facts.container_id
        or quota.scope.run_id != facts.run_id
        or quota.scope.engine != facts.engine
        or quota.scope.platform_fingerprint != facts.current_identity.fingerprint
        or quota.scope.fs_namespace != facts.current_identity.filesystem_namespace
        or quota.scope.mount_namespace != facts.current_identity.mount_namespace
    ):
        issues.append("quota_unverified")
    if lease is None:
        issues.append("lease_unverified")
    else:
        try:
            record = lease.assert_current()
            if (
                record.scope.daemon != facts.current_identity.daemon
                or record.scope.namespace != facts.current_identity.fingerprint
                or record.run_id != facts.run_id
                or record.engine != facts.engine
                or record.container_id != facts.container_id
                or record.launch_pending
            ):
                issues.append("lease_scope_mismatch")
        except (LeaseDenied, OSError):
            issues.append("lease_unverified")
    if facts.no_orphan is not True:
        issues.append("container_orphan_unverified")
    if facts.image_verified is not True:
        issues.append("image_unverified")
    if facts.policy_verified is not True:
        issues.append("container_policy_unverified")
    if facts.container_cgroup_namespace != facts.current_identity.cgroup_namespace:
        issues.append("container_cgroup_host_mismatch")
    return PreparationDecision(tuple(issues))
