"""Can one Zeek log still be read? Kept apart from the state of the sensor itself (B18).

A finished Zeek run always leaves ``conn.log`` when it saw a connection. If that file is gone later,
the other logs still read well and nothing looks wrong, so the loss has to be named. A quiet network
is different: Zeek writes no file when there was nothing to write, and that is not a fault.

This is a data-quality notice, never an event, a signal or an alarm. No path, user name or
system error text leaves this module. Standard library only: the Windows package ships this file.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

# A file that could be read a moment ago may be locked for a short time (rotation, backup, virus
# scan). Assumption of B18, not a measured value: the notice waits this long, the state does not.
CONFIRM_SECONDS = 30.0
STREAMS = ("conn", "dns", "http", "ssh", "ssl")
STATES = (
    "not_installed", "disabled", "not_configured",  # nothing is expected from this source
    "waiting",  # nothing written yet, and no sign that anything was lost
    "ok", "interrupted", "missing", "unreadable", "incomplete",
)  # fmt: skip
FAULTS = ("missing", "unreadable", "incomplete")


@dataclass(frozen=True)
class Reading:
    """One look at one stream. ``records`` is what was read, ``expected`` what the engine wrote."""

    kind: str  # ok | waiting | missing | unreadable | incomplete
    records: int = 0
    expected: int | None = None
    rotated: int = 0


def parts(folder: Path, stream: str) -> list[Path]:
    """Rotated pieces in time order, then the current file. Zeek names a piece ``conn-26-12-23_15…``
    or ``conn.2026-12-23…``; the time in the name sorts as text."""
    old = re.compile(rf"{re.escape(stream)}[.-]\d[\d._-]*\.log")
    found = sorted(p for p in folder.glob(f"{stream}*.log") if old.fullmatch(p.name))
    current = folder / f"{stream}.log"
    return [*found, current] if current.exists() else found


def stream_of(name: str) -> str | None:
    """The supported stream a log file belongs to, also after rotation."""
    found = re.fullmatch(r"([a-z]+)(?:[.-]\d[\d._-]*)?\.log", name)
    return found[1] if found and found[1] in STREAMS else None


def written(recorded: Mapping[str, Any] | None, stream: str) -> int | None:
    """Lines the engine reported for a stream when it ended; None when it kept no record."""
    if not recorded:
        return None
    counts = [n for name, n in recorded.items() if stream_of(name) == stream]
    return sum(n for n in counts if isinstance(n, int))


def judge(
    stream: str, records: int | None, *, files: int, recorded: Mapping[str, Any] | None,
    others: int = 0,
) -> Reading:  # fmt: skip
    """``records`` is None when a file is there but could not be read. ``others`` counts records of
    protocols that Zeek never logs without a connection."""
    expected = written(recorded, stream)
    rotated = max(0, files - 1)
    if records is None:
        return Reading("unreadable", 0, expected, rotated)
    if not files:
        lost = bool(expected) or (stream == "conn" and others > 0)
        return Reading("missing" if lost else "waiting", 0, expected)
    if expected is not None and records < expected:
        return Reading("incomplete", records, expected, rotated)
    if not records:
        return Reading("missing" if stream == "conn" and others else "waiting", 0, expected)
    return Reading("ok", records, expected, rotated)


def count(paths: list[Path]) -> int | None:
    """Data lines in all pieces; None when one of them cannot be read."""
    total = 0
    try:
        for path in paths:
            with path.open("rb") as lines:
                total += sum(1 for line in lines if line.strip() and not line.startswith(b"#"))
    except OSError:
        return None
    return total


def look(folder: Path, recorded: Mapping[str, Any] | None, stream: str = "conn") -> Reading:
    """Read one stream of a finished run from disk."""
    try:
        mine = parts(folder, stream)
        others = sum(count(parts(folder, s)) or 0 for s in STREAMS if s != stream)
    except OSError:
        return judge(stream, None, files=1, recorded=recorded)
    return judge(stream, count(mine), files=len(mine), recorded=recorded, others=others)


@dataclass
class Reader:
    """``look`` for a source asked about often: unchanged files are opened, not read again."""

    folder: Path
    recorded: Mapping[str, Any] | None
    _seen: tuple[Any, ...] | None = None
    _last: Reading | None = None

    def look(self) -> Reading:
        try:
            files = [p for s in STREAMS for p in parts(self.folder, s)]
            now = tuple((p.name, p.stat().st_size, p.stat().st_mtime_ns) for p in files)
            for path in parts(self.folder, "conn"):
                path.open("rb").close()
        except OSError:
            now = None
        if self._last is None or now is None or now != self._seen:
            self._last, self._seen = look(self.folder, self.recorded), now
        return self._last


@dataclass
class SourceWatch:
    """The state of one source over time. One outage is one notice, however often it is seen."""

    clock: Callable[[], datetime]
    last_ok_at: datetime | None = None
    state: str = "not_configured"
    since: datetime | None = None
    outages: int = 0
    confirm_seconds: float = CONFIRM_SECONDS
    _bad_since: datetime | None = field(default=None, repr=False)
    _was_ok: bool = field(default=False, repr=False)

    def observe(
        self, reading: Reading | None, *, installed: bool = True, enabled: bool = True
    ) -> dict[str, Any]:
        now = self.clock()
        if not enabled:
            state = "disabled"
        elif reading is None:
            state = "not_configured" if installed else "not_installed"
        elif reading.kind in FAULTS:
            self._bad_since = self._bad_since or now
            waited = (now - self._bad_since).total_seconds()
            # Only a source that was just read gets the benefit of the doubt.
            state = (
                "interrupted" if self._was_ok and 0 <= waited < self.confirm_seconds
                else reading.kind
            )  # fmt: skip
        else:
            state = reading.kind
        if state not in (*FAULTS, "interrupted"):
            self._bad_since = None
            self._was_ok = state == "ok"
        if state == "ok":
            self.last_ok_at = now
        if state != self.state:
            if state in FAULTS and self.state not in FAULTS:
                self.outages += 1
            if not (state in FAULTS and self.state in FAULTS):
                self.since = self._bad_since or now
            self.state = state
        return self.public(reading)

    def public(self, reading: Reading | None) -> dict[str, Any]:
        """What the API may show: states, counts and times only."""
        return {
            "source": "connection_log", "state": self.state, "warning": self.state in FAULTS,
            "since": _iso(self.since), "last_ok_at": _iso(self.last_ok_at),
            "records": reading.records if reading else None,
            "expected_records": reading.expected if reading else None,
            "outages": self.outages,
        }  # fmt: skip


def _iso(value: datetime | None) -> str | None:
    return value.isoformat().replace("+00:00", "Z") if value else None
