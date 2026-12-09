"""Regression tests for separate Windows and WSL admission budgets."""

# ruff: noqa: S101

import time
from dataclasses import replace

import pytest
from adaptive_resource import GIB, GateError, Sample, Stage, Workload, admission, continuation
from controller import MIB


@pytest.fixture
def baseline():
    t = time.monotonic() - 3
    sample = Sample(
        at=t, daemon="qa-daemon", boot_id="qa-boot", bridge_id="qa-bridge",
        host_ram=4 * GIB, host_commit=4 * GIB,
        host_cpu=10, host_cores=8, vm_rss=GIB, vm_commit=GIB, pageins=100,
        guest_ram=5 * GIB, guest_total=7 * GIB, guest_cores=8, guest_commit=4 * GIB,
        guest_swap_used=0, guest_swap_io=0, guest_oom=0, guest_pressure=0,
        host_disk=8 * GIB, guest_disk=8 * GIB,
    )
    return sample, replace(sample, at=t + 1), replace(sample, at=t + 2)


STAGE = Stage((Workload(512 * MIB, 105 * MIB, 750, 64),), GIB, 8 * MIB, 12 * MIB)


def test_under_six_gib_uses_stage_limits_and_baseline_variation(baseline):
    low = replace(baseline[-1], host_ram=baseline[-1].host_ram - 128 * MIB)
    report = admission(STAGE, (*baseline[:2], low))
    assert report["host_ram"] == 3 * GIB + 128 * MIB
    assert report["guest_ram"] == 2 * GIB + 512 * MIB
    assert report["cgroup_memory"] == 512 * MIB


@pytest.mark.parametrize(("field", "amount"), [
    ("host_ram", 2 * GIB), ("guest_ram", 2 * GIB), ("host_commit", GIB),
    ("guest_commit", GIB), ("guest_disk", GIB), ("host_disk", GIB),
])
def test_each_resource_has_its_own_budget(baseline, field, amount):
    with pytest.raises(GateError, match=field):
        admission(STAGE, tuple(replace(s, **{field: amount}) for s in baseline))


@pytest.mark.parametrize(("field", "value", "reason"), [
    ("guest_swap_io", 1, "swap"), ("guest_oom", 1, "OOM"),
    ("guest_pressure", 0.1, "stalls"), ("pageins", 20_000, "paging"),
    ("daemon", "different-daemon", "daemon"), ("host_cpu", 90, "CPU"),
    ("vm_rss", 0, "WSL"),
    ("boot_id", "another-boot", "WSL boot"), ("bridge_id", "another-bridge", "Docker bridge"),
])
def test_pressure_or_change_blocks_continuation(baseline, field, value, reason):
    with pytest.raises(GateError, match=reason):
        continuation(baseline[-2], replace(baseline[-1], **{field: value}))


def test_missing_stage_measurement_is_rejected(baseline):
    unmeasured = replace(STAGE, workloads=(replace(STAGE.workloads[0], peak=0),))
    with pytest.raises(GateError, match="measured peaks"):
        admission(unmeasured, baseline)


def test_does_not_admit_from_expired_baseline(baseline):
    stale = tuple(replace(s, at=s.at - 60) for s in baseline)
    with pytest.raises(GateError, match="fresh"):
        admission(STAGE, stale)


@pytest.mark.parametrize(("field", "value", "reason"), [
    ("guest_pressure", 0.1, "stalls"), ("vm_commit", 0, "WSL"),
])
def test_first_baseline_sample_must_also_be_stable(baseline, field, value, reason):
    first = replace(baseline[0], **{field: value})
    with pytest.raises(GateError, match=reason):
        admission(STAGE, (first, *baseline[1:]))
