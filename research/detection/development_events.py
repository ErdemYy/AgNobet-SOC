"""MASTER-05. Tables for ``offline_events`` from the seven IoT-23 development recordings.

    python -m research.detection.development_events <release_parity folder> <new empty folder>

The V1 signals and alerts come from ``release_parity run ... --recordings``, the labels from the
10 s label windows of AI-01B; no recording is read again. All of it was used in AI-01B, AI-02A,
AI-02B and the choice of the spread rule, and the publisher derived the labels from the same
traffic: counts only, never a rate. Reserved recordings are not named here and cannot be reached.
Written outside the repository; the tables hold no address.
"""

import hashlib
import json
import sys
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Any

from research.ai import iot23
from research.validation.offline_events import FIELDS, SCHEMA

STEP = 10  # seconds of one label window of AI-01B
LICENCE = "CC BY 2.0 (dataset page); some READMEs ask for permission"
# Published detail -> class. Everything else that is malicious stays outside the classes.
LABELS: dict[str, str | None] = {
    "PartOfAHorizontalPortScan": "port_scan",
    "C&C-PartOfAHorizontalPortScan": "port_scan",
    "DDoS": "ddos",
    "C&C-HeartBeat": "c2_beacon",
    "C&C": "c2_beacon",
    "C&C-Torii": "c2_beacon",
    "other_malicious": None,
}
Row = dict[str, Any]


def runs(starts: Iterable[int]) -> list[Row]:
    """Neighbouring windows as one span: an event is an episode, not a window."""
    out: list[Row] = []
    for at in sorted(starts):
        if out and at == out[-1]["end"]:
            out[-1]["end"] = at + STEP
        else:
            out.append({"start": at, "end": at + STEP})
    return out


def stamp(text: str) -> float:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def direction(alert: Row) -> str:
    flags = alert["dataQuality"].get("flags", [])
    return "one_way" if any("one_way" in f or "direction" in f for f in flags) else "unknown"


def build(windows: list[Row], followed: Row) -> Row:
    at: dict[str, set[int]] = {}
    states: dict[str, set[int]] = {}
    for w in windows:
        for name in w["details"]:
            verdict, _, detail = name.partition(":")
            if verdict == "malicious":
                label = detail if detail in LABELS else "other_malicious"
                at.setdefault(label, set()).add(w["start"])
        # The published label of an uninfected device; unflagged time of an infected one is unknown.
        if w["label"] == "benign":
            at.setdefault("", set()).add(w["start"])
        whole = w["quality"]["status"] == "ok" and w["quality"]["bothDirectionsSeen"]
        state = "ok" if whole else "lost" if w["quality"]["status"] != "ok" else "one_way"
        states.setdefault(state, set()).add(w["start"])
    normal = runs(at.pop("", ()))
    events = [
        {"id": f"{label}-{i}", "label": label, "status": "confirmed"} | span
        for label, starts in sorted(at.items())
        for i, span in enumerate(runs(starts))
    ]
    signals = [
        {"id": f"s{i}", "detector": s["detector"], "start": stamp(s["window"]["start"]),
         "end": stamp(s["window"]["end"]), "decision": s["decision"]}
        for i, s in enumerate(followed["signals"])
    ]  # fmt: skip
    # The end of the first window is when V1 could decide first; the book keeps only the newest one.
    alerts = [
        {"id": f"a{i}", "detector": a["detector"], "start": stamp(a["firstSeen"]),
         "end": stamp(a["lastSeen"]), "decidedAt": None, "direction": direction(a)}
        for i, a in enumerate(followed["alerts"])
    ]  # fmt: skip
    ends = [r["end"] for r in (*signals, *alerts)] + [windows[-1]["start"] + STEP]
    begins = [r["start"] for r in (*signals, *alerts)] + [windows[0]["start"]]
    return {
        "observed": {"start": min(begins), "end": max(ends)},
        "events": events, "normal": normal, "signals": signals, "alerts": alerts,
        "visibility": [{"state": s} | span for s, k in sorted(states.items()) for span in runs(k)],
    }  # fmt: skip


def main(parity: Path, folder: Path) -> Path:
    folder.mkdir(parents=True)
    given = iot23.load_manifest()["scenarios"]
    sources = []
    for scenario in iot23.SCENARIOS:
        key = scenario.key
        [followed] = json.loads((parity / f"{key}-new.json").read_text(encoding="utf-8"))
        text = json.dumps(build(iot23.load(key), followed)) + "\n"
        (folder / f"{key}.json").write_text(text, encoding="utf-8", newline="\n")
        files = given[key]["files"]
        sources.append({
            "id": key, "version": "IoT-23 as downloaded for AI-01B", "file": f"{key}.json",
            "sha256": hashlib.sha256(text.encode()).hexdigest(), "license": LICENCE,
            "origin": f"IoT-23 {scenario.folder}, recording {files['recording']['sha256'][:16]}, "
                      f"labels {files['labels']['sha256'][:16]}",
            "environment": f"Stratosphere laboratory, {key}", "unit": "episode of 10 s windows",
            "timezone": "UTC", "labelMethod": "publisher_from_same_traffic",
            "labelledBy": ["Zeek flows with the publisher's rules"], "classMap": LABELS,
            "groupId": scenario.folder, "captureId": scenario.folder,
            "seenIn": ["AI-01B", "AI-02A", "AI-02B", "DETECT-03A"],
            "chosenByLooking": ["spread rule of AI-02A"], "use": "development", "synthetic": False,
            "permission": "DATA_LOCAL, 23 December 2026, development counts only",
        })  # fmt: skip
        if set(sources[-1]) != set(FIELDS):
            raise ValueError("unknown manifest field")
    path = folder / "manifest.json"
    text = json.dumps({"schema": SCHEMA, "sources": sources}, indent=1) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(main(Path(sys.argv[1]), Path(sys.argv[2])))
