"""DETECT-02A.1. Detection latency measurement contract.

A trace holds timestamps for the stages of one detection:

    reference_onset -> packet_observed -> detector_decision -> alert_persisted -> frontend_visible

Every timestamp names its clock. Two kinds of clock never mix:
- ``utc``: wall-clock epoch seconds, comparable across hosts only when both clocks declare a
  bounded sync error; the result then carries that error as uncertainty;
- ``monotonic``: seconds on one clock domain (one process or one boot); comparable only inside the
  same domain, never with UTC and never across domains.

A trace from an offline replay gives ``offline_processing`` durations only. Physical detection
latency (``end_to_end``) is reported only for ``lab_live`` or ``real_live`` traces; offline traces
answer ``requires_live_lab``. Nothing here measures anything live: it is the contract the next,
separately approved lab run must satisfy.
"""

import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

SCHEMA = "agnobet-detection-latency-v1"
STAGES = (
    "reference_onset",
    "packet_observed",
    "detector_decision",
    "alert_persisted",
    "frontend_visible",
)
SEGMENTS = {
    "detection": ("packet_observed", "detector_decision"),
    "persistence": ("detector_decision", "alert_persisted"),
    "presentation": ("alert_persisted", "frontend_visible"),
    "onset_to_decision": ("reference_onset", "detector_decision"),
    "end_to_end": ("reference_onset", "frontend_visible"),
}
ENVIRONMENTS = ("offline_replay", "lab_live", "real_live")
LIVE = frozenset({"lab_live", "real_live"})
MAX_SYNC_ERROR_SECONDS = 0.25  # a UTC clock with a larger declared error is not usable across hosts
# Checks that only a live run can do. They belong to the DETECT-02B acceptance run.
LIVE_ONLY_CHECKS = (
    "sensor_and_generator_clock_sync_measured",
    "frontend_visibility_timestamp_from_browser",
    "alert_store_write_timestamp_instrumented",
    "capture_drop_counter_during_run",
)
type ClockKind = Literal["utc", "monotonic"]


class LatencyContractError(ValueError):
    pass


@dataclass(frozen=True)
class Clock:
    kind: ClockKind
    domain: str  # e.g. "sensor-host/boot-1", "generator-host/boot-7", "browser/tab-3"
    sync_error_seconds: float | None = None  # UTC only; None = not synchronised / unknown

    def __post_init__(self) -> None:
        if self.kind not in ("utc", "monotonic") or not self.domain:
            raise LatencyContractError("invalid clock")
        if self.kind == "monotonic" and self.sync_error_seconds is not None:
            raise LatencyContractError("a monotonic clock has no sync error")
        if self.sync_error_seconds is not None and not (
            math.isfinite(self.sync_error_seconds) and self.sync_error_seconds >= 0
        ):
            raise LatencyContractError("invalid sync error")


@dataclass(frozen=True)
class Stamp:
    stage: str
    seconds: float
    clock: Clock
    source: str  # who recorded it: "reference_log", "pcap_header", "live_ids", "alert_store", ...

    def __post_init__(self) -> None:
        if self.stage not in STAGES or not math.isfinite(self.seconds) or not self.source:
            raise LatencyContractError("invalid stamp")
        if self.stage == "reference_onset" and self.source in (
            "live_ids",
            "alert_store",
            "frontend",
        ):
            raise LatencyContractError("the onset must come from outside the sensor")


def interval(a: Stamp, b: Stamp) -> dict[str, Any]:
    """b - a, or a reason why it cannot be computed. Never mixes clock kinds."""
    if a.clock.kind != b.clock.kind:
        return {"seconds": None, "uncertainty": None, "status": "clock_kind_mismatch"}
    if a.clock.kind == "monotonic":
        if a.clock.domain != b.clock.domain:
            return {"seconds": None, "uncertainty": None, "status": "monotonic_domain_mismatch"}
        value, error = b.seconds - a.seconds, 0.0
    else:
        if a.clock.domain == b.clock.domain:
            error = 0.0
        elif a.clock.sync_error_seconds is None or b.clock.sync_error_seconds is None:
            return {"seconds": None, "uncertainty": None, "status": "utc_not_synchronised"}
        else:
            error = a.clock.sync_error_seconds + b.clock.sync_error_seconds
            if error > MAX_SYNC_ERROR_SECONDS * 2:
                return {"seconds": None, "uncertainty": None, "status": "utc_sync_error_too_large"}
        value = b.seconds - a.seconds
    if value < -error:
        return {"seconds": None, "uncertainty": None, "status": "negative_interval"}
    return {"seconds": round(value, 6), "uncertainty": round(error, 6), "status": "measured"}


def _pick(
    stamps: Sequence[Stamp], stage: str, prefer: ClockKind, other: Stamp | None
) -> Stamp | None:
    """Choose the stamp for ``stage`` whose clock can be compared with ``other``."""
    cands = [s for s in stamps if s.stage == stage]
    if other is not None:
        same = [
            s
            for s in cands
            if s.clock.kind == other.clock.kind
            and (s.clock.kind == "utc" or s.clock.domain == other.clock.domain)
        ]
        if same:
            return min(same, key=lambda s: s.clock.kind != prefer)
    return min(cands, key=lambda s: s.clock.kind != prefer) if cands else None


def measure(environment: str, stamps: Sequence[Stamp]) -> dict[str, Any]:
    """All segments of one trace. Monotonic is preferred inside one domain, UTC across domains."""
    if environment not in ENVIRONMENTS:
        raise LatencyContractError("unknown environment")
    out: dict[str, Any] = {"schema": SCHEMA, "environment": environment, "segments": {}}
    for name, (first, second) in SEGMENTS.items():
        a = _pick(stamps, first, "monotonic", None)
        b = _pick(stamps, second, "monotonic", a)
        if (
            a is not None
            and b is not None
            and (a.clock.kind != b.clock.kind or a.clock.domain != b.clock.domain)
        ):
            # Different domains: fall back to UTC on both sides if available.
            a = _pick(stamps, first, "utc", None)
            b = _pick(stamps, second, "utc", a)
        if a is None or b is None:
            seg = {"seconds": None, "uncertainty": None, "status": "stage_missing"}
        else:
            seg = interval(a, b)
            seg["clock"] = a.clock.kind
        if environment == "offline_replay":
            # Offline stamps are processing times of a replay; they are not physical latency.
            seg["kind"] = "offline_processing"
            if name in ("end_to_end", "onset_to_decision", "presentation"):
                seg = {"seconds": None, "uncertainty": None, "status": "requires_live_lab"}
                seg["kind"] = "offline_processing"
        else:
            seg["kind"] = "detection_latency"
        out["segments"][name] = seg
    return out


def summarise(traces: Sequence[Mapping[str, Any]], segment: str = "end_to_end") -> dict[str, Any]:
    """Median and spread of one segment over traces. Unmeasured traces are counted, not hidden."""
    values = [
        t["segments"][segment]["seconds"]
        for t in traces
        if t["environment"] in LIVE and t["segments"][segment]["status"] == "measured"
    ]
    reasons: dict[str, int] = {}
    for t in traces:
        seg = t["segments"][segment]
        if not (t["environment"] in LIVE and seg["status"] == "measured"):
            key = seg["status"] if t["environment"] in LIVE else "not_live"
            reasons[key] = reasons.get(key, 0) + 1
    worst_uncertainty = max(
        (
            t["segments"][segment]["uncertainty"]
            for t in traces
            if t["environment"] in LIVE and t["segments"][segment]["status"] == "measured"
        ),
        default=None,
    )
    return {
        "segment": segment,
        "traces": len(traces),
        "measured": len(values),
        "unmeasured": reasons,
        "medianSeconds": round(statistics.median(values), 6) if values else None,
        "maxSeconds": max(values) if values else None,
        "maxUncertaintySeconds": worst_uncertainty,
        "medianCi95Ranks": median_ci_ranks(len(values)),
        "medianCi95Seconds": _median_ci(values),
    }


def median_ci_ranks(n: int) -> list[int] | None:
    """1-based order-statistic ranks of an exact, distribution-free >=95% CI for the median."""
    lo, tail = 0, 0.0
    while lo < n and tail + math.comb(n, lo) / 2**n <= 0.025:
        tail += math.comb(n, lo) / 2**n
        lo += 1
    if lo == 0:
        return None  # too few values: no pair of order statistics reaches 95% coverage
    return [lo, n + 1 - lo]


def _median_ci(values: Sequence[float]) -> list[float] | None:
    ranks = median_ci_ranks(len(values))
    if ranks is None:
        return None
    ordered = sorted(values)
    return [ordered[ranks[0] - 1], ordered[ranks[1] - 1]]
