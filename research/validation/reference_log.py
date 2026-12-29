"""DETECT-02A.1. Independent reference label log for lab runs.

The log is written by the side that *runs* a scenario (the generator wrapper or the operator), never
by the sensor. It records what was preregistered to happen, when it happened on two separate clocks
(UTC for alignment with packet time, a monotonic clock for durations), what the sensor was declared
able to see, and whether the run completed. Each line is hash-chained to the previous one.

Offline only: this module writes and reads JSON lines. It never generates traffic. Labels are never
derived from detector output; records that carry sensor fields are rejected.
"""

import json
import math
import os
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NoReturn

from research.validation.lab import COVERAGES, GENESIS, ReferenceLabel, sha256

SCHEMA = "agnobet-lab-reference-label-v1"
# Only a generator-side log written outside the sensor process counts as an independent label.
INDEPENDENT_SOURCES = frozenset({"attacker_generator_log"})
REFERENCE_SOURCES = {
    "attacker_generator_log": "independent",
    "operator_schedule": "schedule_context",
    "synthetic_fixture": "constructed",
}
COMPLETIONS = ("completed", "aborted", "failed_precheck", "cancelled")
# Sensor-side fields. A reference record that carries any of them is not independent of the sensor.
SENSOR_KEYS = frozenset(
    {
        "detector",
        "detectors",
        "signals",
        "alerts",
        "verdict",
        "detected",
        "missed",
        "unexpected",
        "observedClass",
        "capturedPackets",
        "windowSha256",
    }
)
# UTC and monotonic durations of one run must agree within this; otherwise the wall clock stepped.
CLOCK_AGREEMENT_SECONDS = 0.5
_KEYS = {
    "schema",
    "seq",
    "runGroup",
    "scenarioId",
    "scenarioVersion",
    "expectedClass",
    "referenceSource",
    "preregistrationSha256",
    "startedUtc",
    "endedUtc",
    "clock",
    "visibility",
    "completion",
    "counters",
    "prev",
    "hash",
}
_CLOCK_KEYS = {"domain", "startedMonotonic", "endedMonotonic"}
# DETECT-02A.3 (Ü1): optional, so records written before it stay valid.
# PHASE1-FIX: "preregistration" (id, status, sealed) next to the required digest.
_OPTIONAL_KEYS = {"processSession", "preregistration"}
_PREREG_KEYS = {"id", "status", "sealed"}
SEALED_STATUS = "final"
_OPTIONAL_CLOCK_KEYS = {"source"}
CLOCK_SOURCES = ("perf_counter", "monotonic")
_VIS_KEYS = {"coverage", "snaplen", "path"}
_ID = re.compile(r"^[a-z0-9][a-z0-9_.:/-]{0,79}$")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_COUNTER = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,39}$")


class ReferenceLogError(ValueError):
    pass


def _fail(msg: str) -> NoReturn:
    raise ReferenceLogError(msg)


def _utc(value: Any, name: str) -> float:
    if not isinstance(value, str) or not value.endswith("Z"):
        _fail(f"{name} must be an ISO-8601 UTC string ending in Z")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        _fail(f"{name} is not ISO-8601")
    return parsed.timestamp()


def _number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        _fail(f"{name} must be a finite number")
    return float(value)


def _find_sensor_keys(value: Any) -> set[str]:
    if isinstance(value, Mapping):
        found = {k for k in value if k in SENSOR_KEYS}
        for v in value.values():
            found |= _find_sensor_keys(v)
        return found
    if isinstance(value, list):
        out: set[str] = set()
        for v in value:
            out |= _find_sensor_keys(v)
        return out
    return set()


def preregistration_error(info: Any, digest: Any) -> str | None:
    """Check a preregistration identity against its digest; a draft may never claim a seal."""
    if not isinstance(info, Mapping) or set(info) != _PREREG_KEYS:
        return "invalid preregistration identity"
    if not all(isinstance(info[k], str) and _ID.match(info[k]) for k in ("id", "status")):
        return "invalid preregistration identity"
    if info["sealed"] is not (info["status"] == SEALED_STATUS):
        return "preregistration seal does not match its status"
    if not isinstance(digest, str) or not _HEX64.match(digest) or digest == GENESIS:
        return "preregistration identity without a digest"
    return None


def validate(entry: Mapping[str, Any]) -> dict[str, Any]:
    """Strict, fail-closed check of one record (without the chain). Returns derived timing."""
    if not isinstance(entry, Mapping):
        _fail("record must be an object")
    leaked = _find_sensor_keys(entry)
    if leaked:
        _fail("sensor fields in a reference record: " + ",".join(sorted(leaked)))
    if not _KEYS <= set(entry) <= _KEYS | _OPTIONAL_KEYS:
        _fail("unexpected or missing keys")
    if "processSession" in entry and (
        not isinstance(entry["processSession"], str) or not _ID.match(entry["processSession"])
    ):
        _fail("invalid processSession")
    if entry["schema"] != SCHEMA:
        _fail("unknown schema")
    if isinstance(entry["seq"], bool) or not isinstance(entry["seq"], int) or entry["seq"] < 0:
        _fail("invalid seq")
    for key in ("runGroup", "scenarioId"):
        if not isinstance(entry[key], str) or not _ID.match(entry[key]):
            _fail(f"invalid {key}")
    version = entry["scenarioVersion"]
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        _fail("invalid scenarioVersion")
    if entry["expectedClass"] is not None and (
        not isinstance(entry["expectedClass"], str) or not _ID.match(entry["expectedClass"])
    ):
        _fail("invalid expectedClass")
    if entry["referenceSource"] not in REFERENCE_SOURCES:
        _fail("unknown referenceSource")
    for key in ("preregistrationSha256", "prev", "hash"):
        if not isinstance(entry[key], str) or not _HEX64.match(entry[key]):
            _fail(f"invalid {key}")
    if "preregistration" in entry:
        problem = preregistration_error(entry["preregistration"], entry["preregistrationSha256"])
        if problem:
            _fail(problem)
    if entry["completion"] not in COMPLETIONS:
        _fail("invalid completion")
    clock = entry["clock"]
    if not isinstance(clock, Mapping) or not (
        _CLOCK_KEYS <= set(clock) <= _CLOCK_KEYS | _OPTIONAL_CLOCK_KEYS
    ):
        _fail("invalid clock")
    if "source" in clock and clock["source"] not in CLOCK_SOURCES:
        _fail("invalid clock source")
    if not isinstance(clock["domain"], str) or not _ID.match(clock["domain"]):
        _fail("invalid clock domain")
    vis = entry["visibility"]
    if not isinstance(vis, Mapping) or set(vis) != _VIS_KEYS:
        _fail("invalid visibility")
    if vis["coverage"] not in COVERAGES or vis["path"] not in ("loopback", "unknown"):
        _fail("invalid visibility declaration")
    if (
        isinstance(vis["snaplen"], bool)
        or not isinstance(vis["snaplen"], int)
        or vis["snaplen"] < 1
    ):
        _fail("invalid snaplen")
    counters = entry["counters"]
    if not isinstance(counters, Mapping) or len(counters) > 16:
        _fail("invalid counters")
    for k, v in counters.items():
        if not _COUNTER.match(str(k)) or isinstance(v, bool) or not isinstance(v, (int, float)):
            _fail("counters must be named numbers")
    start_utc = _utc(entry["startedUtc"], "startedUtc")
    start_mono = _number(clock["startedMonotonic"], "startedMonotonic")
    completed = entry["completion"] == "completed"
    if entry["endedUtc"] is None or clock["endedMonotonic"] is None:
        if completed:
            _fail("a completed run needs an end on both clocks")
        return {"onsetUtc": start_utc, "endUtc": None, "durationSeconds": None, "clockStep": None}
    end_utc = _utc(entry["endedUtc"], "endedUtc")
    end_mono = _number(clock["endedMonotonic"], "endedMonotonic")
    if end_mono < start_mono:
        _fail("monotonic clock went backwards")
    duration = end_mono - start_mono  # durations come from the monotonic clock only
    step = abs((end_utc - start_utc) - duration)
    return {
        "onsetUtc": start_utc,
        "endUtc": end_utc,
        "durationSeconds": round(duration, 6),
        "clockStep": step > CLOCK_AGREEMENT_SECONDS,
    }


def _seal(body: Mapping[str, Any], prev: str) -> dict[str, Any]:
    record = {k: v for k, v in body.items() if k not in ("prev", "hash")}
    record["prev"] = prev
    record["hash"] = sha256(record)
    return record


def verify(entries: list[dict[str, Any]]) -> bool:
    prev = GENESIS
    for i, e in enumerate(entries):
        body = {k: v for k, v in e.items() if k != "hash"}
        if e.get("prev") != prev or e.get("seq") != i or e.get("hash") != sha256(body):
            return False
        prev = e["hash"]
    return True


def load(path: Path) -> list[dict[str, Any]]:
    """Read and verify a whole log. Any malformed line or broken link rejects the log."""
    entries: list[dict[str, Any]] = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except ValueError:
            _fail(f"line {n}: not JSON")
        validate(item)
        entries.append(item)
    if not verify(entries):
        _fail("reference log integrity check failed")
    return entries


class ReferenceLogWriter:
    """Appends records to a JSONL log. The writer never sees sensor output."""

    def __init__(self, path: Path, preregistration_sha256: str) -> None:
        if not _HEX64.match(preregistration_sha256):
            _fail("invalid preregistration hash")
        self.path = path
        self.prereg = preregistration_sha256
        self.entries = load(path) if path.exists() else []

    def append(self, **fields: Any) -> dict[str, Any]:
        prev = self.entries[-1]["hash"] if self.entries else GENESIS
        body = {
            "schema": SCHEMA,
            "seq": len(self.entries),
            "preregistrationSha256": self.prereg,
            **fields,
            "prev": prev,
            "hash": GENESIS,
        }
        record = _seal(body, prev)
        validate(record)
        with self.path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        self.entries.append(record)
        return record


@dataclass(frozen=True)
class Reference:
    entry: dict[str, Any]
    label: ReferenceLabel
    timing: dict[str, Any]
    usable: bool
    reasons: tuple[str, ...]


def to_reference(entry: dict[str, Any], *, log_sha256: str) -> Reference:
    """Map one verified record to a lab ReferenceLabel. Unusable runs stay visible with reasons."""
    timing = validate(entry)
    reasons: list[str] = []
    if entry["completion"] != "completed":
        reasons.append("run_" + entry["completion"])
    if timing["clockStep"]:
        reasons.append("wall_clock_step")
    source = REFERENCE_SOURCES[entry["referenceSource"]]
    label = ReferenceLabel(
        source=source,  # type: ignore[arg-type]
        label_class=entry["expectedClass"],
        onset=timing["onsetUtc"],
        reference_sha256=sha256({"log": log_sha256, "record": entry["hash"]}),
        # K1: the session group is the server process start (an app restart separates sessions).
        # Records without it fall back to the batch, as before.
        capture_group=entry.get("processSession") or entry["runGroup"],
    )
    return Reference(entry, label, timing, not reasons, tuple(reasons))


def references(entries: Iterable[dict[str, Any]]) -> list[Reference]:
    entries = list(entries)
    if not verify(entries):
        _fail("reference log integrity check failed")
    head = entries[-1]["hash"] if entries else GENESIS
    return [to_reference(e, log_sha256=head) for e in entries]


def iso_utc(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
