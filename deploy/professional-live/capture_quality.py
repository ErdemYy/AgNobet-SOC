"""Passive, session-scoped counter snapshots. No capture, system probes or API hooks."""

import math
import sys
import time
from collections import Counter
from collections.abc import Callable, Mapping
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

COUNTERS = (
    "kernelDropped",
    "interfaceDropped",
    "queueDropped",
    "normalizationRejected",
    "parseErrors",
    "featureCapacityDrops",
    "flowTableEvicted",
    "idsCapacityEvents",
    "duplicateRecords",
    "idsErrors",
)
# Packets are stamped by the capture driver, readings by this process: two clocks. A packet may look at most this
# much newer than the reading. One second is one reading interval, so the stale limit moves by one reading at most.
CLOCK_TOLERANCE = timedelta(seconds=1)
LOSS_KEYS = (*COUNTERS[:2], "featureCapacityDrops", "flowTableEvicted")


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timezone required")
    return value.astimezone(UTC)


class ReadingError(ValueError):
    """A reading that cannot be used. `code` is a fixed word: it never carries data of the capture."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _utc_now() -> datetime:
    """Before Python 3.13 the Windows wall clock moves in steps of up to 15.6 ms; packet stamps do not."""
    if sys.platform == "win32" and sys.version_info < (3, 13):
        import ctypes
        from ctypes import wintypes

        now = wintypes.FILETIME()
        ctypes.windll.kernel32.GetSystemTimePreciseAsFileTime(ctypes.byref(now))
        ticks = (now.dwHighDateTime << 32) | now.dwLowDateTime     # 100 ns since 1601
        return datetime(1601, 1, 1, tzinfo=UTC) + timedelta(microseconds=ticks // 10)
    return datetime.now(UTC)


def _valid(value: float) -> bool:
    return type(value) in (float, int) and math.isfinite(value) and value >= 0


@dataclass(frozen=True)
class Sample:
    # Use a new opaque token for every acquisition epoch. Never supply a device identifier.
    session: str
    measured_at: datetime
    counters: Mapping[str, int | None] = field(default_factory=dict)
    last_data_at: datetime | None = None
    processing_ms: float | None = None

    @classmethod
    def from_status(
        cls, session: str, measured_at: datetime, status: Mapping[str, Any]
    ) -> "Sample":
        """Read a supplied Capture.status() snapshot only. Non-IP is not a parse failure."""
        capacity = status.get("capacityTelemetry") or {}
        ids = status.get("liveIds") or {}
        last = ids.get("lastPacketAt")
        return cls(
            session,
            measured_at,
            {
                "featureCapacityDrops": capacity.get("featureCapacityDrops"),
                "flowTableEvicted": capacity.get("flowTableEvicted"),
                "idsCapacityEvents": ids.get("capacityEvents"),
                "idsErrors": ids.get("errors"),
                "parseErrors": status.get("parseErrors"),
            },
            datetime.fromisoformat(last) if last else None,
        )


class QualityMonitor:
    """Single consumer. Providers own timestamps and the scope of cumulative counters."""

    def __init__(self, provider: Callable[[], Sample], *, stale_seconds: float) -> None:
        if not _valid(stale_seconds) or not stale_seconds:
            raise ValueError("invalid freshness threshold")
        self.provider = provider
        self.stale_seconds = stale_seconds
        self.previous: tuple[str, datetime, dict[str, int | None]] | None = None
        self.ahead_ms = 0.0        # how much newer than the last reading its newest packet looked

    def poll(self) -> dict[str, Any]:
        sample = self.provider()
        now = _utc(sample.measured_at)
        last = _utc(sample.last_data_at) if sample.last_data_at else None
        if not sample.session:
            raise ReadingError("invalid_session", "invalid session or data time")
        ahead = max(timedelta(0), last - now) if last else None
        if ahead is not None and ahead > CLOCK_TOLERANCE:
            raise ReadingError("data_time_ahead", "invalid session or data time")
        if sample.processing_ms is not None and not _valid(sample.processing_ms):
            raise ReadingError("invalid_latency", "invalid latency")
        if sample.counters.keys() - set(COUNTERS):
            raise ReadingError("unknown_counter", "unknown counter")
        counts = {key: sample.counters.get(key) for key in COUNTERS}
        if any(v is not None and (type(v) is not int or v < 0) for v in counts.values()):
            raise ReadingError("invalid_counter", "invalid counter")
        previous = self.previous
        same = previous is not None and previous[0] == sample.session
        if same and previous and now <= previous[1]:
            raise ReadingError("sample_time_not_increasing", "non-increasing sample time")
        deltas: dict[str, int | None] = {}
        resets = []
        for key, value in counts.items():
            old = previous[2][key] if previous and same else None
            if value is not None and old is not None and value < old:
                resets.append(key)
                old = None
            deltas[key] = value - old if value is not None and old is not None else None
        self.previous = sample.session, now, counts.copy()
        self.ahead_ms = ahead / timedelta(milliseconds=1) if ahead is not None else 0.0
        age = max(0.0, (now - last).total_seconds()) if last else None
        unavailable = [key for key, value in counts.items() if value is None]
        activity = [key for key in COUNTERS if (deltas[key] or 0) > 0]
        if age is not None and age > self.stale_seconds:
            health = "stale"
        elif resets or activity:
            health = "degraded"
        elif age is None or all(value is None for value in counts.values()):
            health = "unknown"
        elif unavailable or None in deltas.values() or sample.processing_ms is None:
            health = "partial"
        else:
            health = "healthy"
        return {
            "schema": "agnobet-capture-quality-v1",
            "measuredAt": now.isoformat(),
            "lastDataAt": last.isoformat() if last else None,
            "dataAgeSeconds": age,
            "processingLatencyMs": sample.processing_ms,
            "health": health,
            "counters": counts,
            "deltas": deltas,
            "resets": resets,
            "unavailable": unavailable,
            "increased": activity,
            "intervalSeconds": (now - previous[1]).total_seconds() if previous and same else None,
        }


def proposed_capture_loss(snapshot: Mapping[str, Any]) -> dict[str, Any] | None:
    """Foundation §2.3 requires both application counters. Never replace null with zero."""
    counts = snapshot["counters"]
    if any(counts[key] is None for key in LOSS_KEYS[2:]):
        return None
    return {key: counts[key] for key in LOSS_KEYS} | {"measuredAt": snapshot["measuredAt"]}


def _session_clock() -> Callable[[], datetime]:
    # Adjacent Windows wall-clock reads can be identical on short streams. Use the measured
    # monotonic elapsed time from one UTC anchor without inventing a sampling interval.
    anchor = _utc_now()
    start = time.perf_counter_ns()
    return lambda: anchor + timedelta(microseconds=(time.perf_counter_ns() - start) // 1000)


class RuntimeQuality:
    """One per Capture.reset. The capture lock serializes ticks and snapshot reads."""

    def __init__(
        self,
        provider: Callable[[], Mapping[str, Any]],
        *,
        clock: Callable[[], datetime] | None = None,
        stale_seconds: float = 5.0,
    ) -> None:
        self.provider = provider
        self.clock = clock or _session_clock()
        self.monitor = QualityMonitor(self._read, stale_seconds=stale_seconds)
        self.started: datetime | None = None
        self.source: str | None = None
        self.phase = "idle"
        self.last: dict[str, Any] | None = None
        self.gap = False
        self.failures = 0
        self.failure_reasons: Counter[str] = Counter()     # why readings failed, as fixed words
        self.failed_at: datetime | None = None
        self.clock_ahead = 0                               # readings with a packet newer than the reading
        self.clock_ahead_ms = 0.0
        self.transitions = 0
        self.health = "unknown"

    def _read(self) -> Sample:
        status = self.provider()
        if not isinstance(status, Mapping):
            raise ValueError("invalid provider")
        # The monitor itself is replaced on each capture. No device/session key is exported.
        return Sample.from_status("current", self.clock(), status)

    def start(self, source: str) -> None:
        if self.phase != "idle" or source not in ("lab_live", "live"):
            raise ValueError("invalid capture session")
        self.source = source
        self.started = _utc(self.clock())
        self.phase = "starting"

    def tick(self, phase: str) -> None:
        if self.phase in ("idle", "stopped", "failed"):
            return
        if phase not in ("starting", "running", "stopping", "stopped", "failed"):
            raise ValueError("invalid capture phase")
        self.phase = phase
        try:
            sample = self.monitor.poll()
        except (
            OSError,
            RuntimeError,
            ValueError,
            TypeError,
            AttributeError,
            OverflowError,
            KeyError,
        ) as error:
            # Never retain the last good counters or expose an exception containing raw data.
            self.monitor.previous = None
            self.failures += 1
            self.failure_reasons[getattr(error, "code", None) or type(error).__name__] += 1
            self.failed_at = _utc_now()
            self.gap = True
            self.last = None
            health = "unavailable"
        else:
            if self.last is not None:
                # A counter disappearing mid-session breaks continuity. A driver that never
                # supported one is reported separately as unavailable throughout.
                self.gap |= bool(set(sample["unavailable"]) - set(self.last["unavailable"]))
            self.last = sample
            if self.monitor.ahead_ms:
                self.clock_ahead += 1
                self.clock_ahead_ms = max(self.clock_ahead_ms, self.monitor.ahead_ms)
            self.gap |= bool(sample["resets"])
            health = sample["health"]
            if sample["lastDataAt"] is None and self.started is not None:
                elapsed = datetime.fromisoformat(sample["measuredAt"]) - self.started
                if elapsed.total_seconds() > self.monitor.stale_seconds:
                    health = "stale"
        if phase == "failed":
            self.gap = True
            health = "failed"
        if self.health != health:
            self.transitions += 1
            self.health = health

    def snapshot(self) -> dict[str, Any]:
        """Internal versioned preview. The current HTTP/SSE wire formats stay unchanged."""
        return {
            "schema": "agnobet-runtime-quality-v1",
            "source": self.source,
            "phase": self.phase,
            "health": self.health,
            "healthChanges": self.transitions,
            "providerFailures": self.failures,
            "coverageUncertain": self.gap,
            "sample": deepcopy(self.last),
            "captureLoss": proposed_capture_loss(self.last) if self.last else None,
            "physicalVerification": "not_verified",
        }

    def diagnostics(self) -> dict[str, Any]:
        """How the readings went (LIVE-04A): fixed words, counts and clock distance. Nothing about the traffic."""
        return {
            "schema": "agnobet-quality-diagnostics-v1",
            "failures": self.failures,
            "failureReasons": dict(self.failure_reasons),
            "lastFailureAt": self.failed_at.isoformat() if self.failed_at else None,
            "clockAhead": {"readings": self.clock_ahead, "maxMs": round(self.clock_ahead_ms, 3)},
        }
