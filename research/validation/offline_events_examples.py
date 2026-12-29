"""Rebuild the small invented tables in ``fixtures/offline_events``: no real traffic, no address.

    python -m research.validation.offline_events_examples <new empty folder>

Times are plain seconds. Every expected count was worked out by hand; see the test file.
"""

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from research.validation.offline_events import FIELDS, SCHEMA

Row = dict[str, Any]


def alert(name: str, detector: str, start: float, end: float, **more: Any) -> Row:
    return {
        "id": name, "detector": detector, "start": start, "end": end, "decidedAt": end,
        "direction": "both",
    } | more  # fmt: skip


def signal(name: str, detector: str, start: float, end: float, decision: str = "alerted") -> Row:
    return {"id": name, "detector": detector, "start": start, "end": end, "decision": decision}


def event(name: str, label: str, start: float, end: float, status: str = "confirmed") -> Row:
    return {"id": name, "label": label, "start": start, "end": end, "status": status}


def table(start: float, end: float, **more: list[Row]) -> Row:
    empty: Row = {"events": [], "normal": [], "signals": [], "alerts": [], "visibility": []}
    return {"observed": {"start": start, "end": end}} | empty | more


def source(name: str, text: str, **more: Any) -> Row:
    made = {
        "id": name, "version": "1", "file": f"{name}.json",
        "sha256": hashlib.sha256(text.encode()).hexdigest(), "license": "project",
        "origin": "invented by hand", "environment": f"none-{name}", "unit": "event",
        "timezone": "UTC", "labelMethod": "constructed", "labelledBy": [],
        "classMap": {"scan": "port_scan", "flood": "dos", "tunnel": "dns_tunnel", "bot": "botnet",
                     "other": None},
        "groupId": name, "captureId": name, "seenIn": [], "chosenByLooking": [],
        "use": "development", "synthetic": True, "permission": None,
    } | more  # fmt: skip
    if set(made) != set(FIELDS):
        raise ValueError("unknown manifest field")
    return made


def example() -> dict[str, Row]:
    scan, flood = "portscan_behavior", "single_source_flood"
    everyday = table(
        0, 7200,
        events=[
            event("e1", "scan", 100, 160),  # hit, with one repeat notice
            event("e2", "scan", 1000, 1010),  # missed, sensor fine, no signal
            event("e3", "flood", 2000, 2060),  # reported as a scan: wrong class and a miss
            event("e4", "scan", 6900, 6960),  # missed while the sensor was blind
            event("e5", "scan", 5000, 5030, "uncertain"),
        ],
        normal=[{"start": 2400, "end": 4200}],
        signals=[
            signal("s1", scan, 100, 110), signal("s2", scan, 130, 140),
            signal("s3", scan, 2000, 2010), signal("s4", flood, 3000, 3010),
            signal("s5", scan, 5000, 5010), signal("s6", flood, 6000, 6010),
        ],
        alerts=[
            alert("a1", scan, 100, 110), alert("a2", scan, 130, 140),
            alert("a3", scan, 2000, 2010), alert("a4", flood, 3000, 3010),
            alert("a5", scan, 5000, 5010), alert("a6", flood, 6000, 6010, direction="unknown"),
        ],
        visibility=[{"start": 0, "end": 6900, "state": "ok"},
                    {"start": 6900, "end": 7000, "state": "lost"}],
    )  # fmt: skip
    quiet = table(
        0, 3600, normal=[{"start": 0, "end": 3600}],
        visibility=[{"start": 0, "end": 3600, "state": "ok"}],
    )  # fmt: skip
    return {"example-everyday": everyday, "example-quiet": quiet}


def write(folder: Path, tables: dict[str, Row], **more: Row) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    sources = []
    for name, rows in tables.items():
        text = json.dumps(rows, indent=1) + "\n"
        (folder / f"{name}.json").write_text(text, encoding="utf-8", newline="\n")
        sources.append(source(name, text, **more.get(name.replace("-", "_"), {})))
    path = folder / "manifest.json"
    text = json.dumps({"schema": SCHEMA, "sources": sources}, indent=1) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(write(Path(sys.argv[1]), example()))
