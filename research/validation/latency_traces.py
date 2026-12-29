"""Builds the latency traces of a lab study from recorded stamps (input of ``study.assess_study``).

Offline and read-only. The contract (``latency.py``) and validity rule K5 (``preregistration.py``)
are sealed and used as they are; this module only fills them. One trace is written for every
completed attack run, so a run without a usable measurement stays visible as unmeasured:

    onset      reference log: the generator started
    observed   sensor read the packet that led to the decision
    decision   detector emitted the signal
    persisted  alert record created (used for K5, the earlier of the two store times)
    stored     alert file replaced (used for the persistence segment when present)
    served     API answered with the page that first carried the alert
    visible    the alert's row was attached to the page (at most one frame before it is painted)

Not measured: a repeated detection that the alert engine merges into an open alert creates no new
row, so its run has no visible time.
"""

import json
import math
import sys
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from research.validation import attack_lab_adapter as ad
from research.validation import preregistration as pr
from research.validation import reference_log
from research.validation.latency import SEGMENTS, Clock, Stamp, interval, measure, summarise

EXPORT_SCHEMA = "agnobet-latency-export-v1"
# The preregistration states about +-20 ms between server and browser on one host: 10 ms per side.
HOST_SYNC_ERROR_SECONDS = 0.01
LOOPBACK = frozenset({"127.0.0.1", "localhost", "::1"})
type Reading = tuple[float, float, str]  # UTC epoch, monotonic seconds, monotonic clock domain


def _reading(utc: Any, monotonic: Any, domain: Any) -> Reading | None:
    """A complete pair of clock readings, or None. Nothing is repaired or guessed."""
    if not isinstance(utc, str) or not isinstance(domain, str) or not domain:
        return None
    if isinstance(monotonic, bool) or not isinstance(monotonic, (int, float, str)):
        return None
    try:
        when, mono = datetime.fromisoformat(utc.replace("Z", "+00:00")), float(monotonic)
    except ValueError:
        return None
    if when.tzinfo is None or not math.isfinite(mono):
        return None
    return when.timestamp(), mono, domain


def _stamp_reading(stamp: Any) -> Reading | None:
    if not isinstance(stamp, Mapping):
        return None
    return _reading(stamp.get("utc"), stamp.get("monotonic"), stamp.get("clockDomain"))


def _stamps(stage: str, r: Reading | None, source: str, utc_domain: str) -> list[Stamp]:
    if r is None:
        return []
    return [
        Stamp(stage, r[0], Clock("utc", utc_domain, HOST_SYNC_ERROR_SECONDS), source),
        Stamp(stage, r[1], Clock("monotonic", r[2]), source),
    ]


def _disagreement(sensor: Sequence[Reading], browser: Reading | None) -> float | None:
    """Largest difference between elapsed UTC and elapsed monotonic time, over both processes."""
    if len(sensor) < 2 or len({r[2] for r in sensor}) != 1 or browser is None:
        return None
    offsets = [r[0] - r[1] for r in sensor]
    try:  # "browser/<performance.timeOrigin in ms>": the page's UTC at monotonic zero
        origin = float(browser[2].removeprefix("browser/")) / 1000
    except ValueError:
        return None
    return round(max(max(offsets) - min(offsets), abs(browser[0] - origin - browser[1])), 6)


def _trace(
    reference: Mapping[str, Any],
    alert: Mapping[str, Any] | None,
    row: Mapping[str, Any] | None,
    same_host: bool,
) -> dict[str, Any]:
    clock = reference["clock"]
    onset = _reading(reference["startedUtc"], clock["startedMonotonic"], clock["domain"])
    ended = _reading(reference["endedUtc"], clock["endedMonotonic"], clock["domain"])
    timing = (alert or {}).get("latency") or {}
    observed, decision, persisted, stored = (
        _stamp_reading(timing.get(k)) for k in ("observed", "decision", "persisted", "stored")
    )
    row = row or {}
    served = _reading(row.get("servedUtc"), row.get("servedMonotonic"), row.get("servedClock"))
    visible = _reading(row.get("visibleUtc"), row.get("visibleMonotonic"), row.get("visibleClock"))
    host, browser = "sensor-host-utc", "browser-utc"
    trace = measure(
        "lab_live",
        [
            *_stamps("reference_onset", onset, "reference_log", host),
            *_stamps("packet_observed", observed, "sensor_read", host),
            *_stamps("detector_decision", decision, "live_ids", host),
            *_stamps("alert_persisted", stored or persisted, "alert_store", host),
            *_stamps("frontend_visible", visible, "frontend", browser),
        ],
    )
    # The API stage lies inside the sealed "presentation" segment; it is reported beside it.
    written = _stamps("alert_persisted", stored or persisted, "alert_store", host)
    page = _stamps("alert_persisted", served, "api", host)
    shown = _stamps("frontend_visible", visible, "frontend", browser)
    missing = {"seconds": None, "uncertainty": None, "status": "stage_missing"}
    transport = {
        "stored_to_served": interval(written[1], page[1]) if written and page else missing,
        "served_to_visible": interval(page[0], shown[0]) if page and shown else missing,
    }
    if alert is None:
        return trace | {"transport": transport, "conditions": None}
    sensor = [r for r in (onset, ended, observed, decision, persisted, stored, served) if r]
    drift = _disagreement(sensor, visible)
    # A stage that ends before it began cannot happen: the clocks of this trace are not usable.
    impossible = any(
        s["status"] == "negative_interval"
        for s in [*trace["segments"].values(), *transport.values()]
    )
    limit = pr.LATENCY_VALIDITY["max_utc_monotonic_disagreement_seconds"]
    return trace | {
        "transport": transport,
        "conditions": {
            "sameHost": same_host,
            "visibilityState": row.get("visibleState"),
            "visibleSinceUtc": row.get("visibleSinceUtc"),
            "persistedUtc": (timing.get("persisted") or {}).get("utc") if persisted else None,
            "clockStep": None if drift is None else impossible or drift > limit,
            "utcMonotonicDisagreementSeconds": drift,
        },
    }


def build(
    exports: Iterable[Mapping[str, Any]],
    runs: Sequence[Mapping[str, Any]],
    references: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """One trace per completed attack run, in run order."""
    alerts: dict[str, tuple[Mapping[str, Any], Mapping[str, Any] | None, bool]] = {}
    for export in exports:
        if export.get("schema") != EXPORT_SCHEMA:
            raise ValueError("unknown export schema")
        rows = {r.get("alertId"): r for r in export["rows"]}
        local = urlsplit(str(export.get("origin"))).hostname in LOOPBACK
        for alert in export["alerts"]:
            known = alerts.get(alert["id"])
            if alert["source"] == "lab_live" and (known is None or known[1] is None):
                alerts[alert["id"]] = alert, rows.get(alert["id"]), local
    decided = []
    for item in alerts.values():
        reading = _stamp_reading((item[0].get("latency") or {}).get("decision"))
        if reading is not None:
            decided.append((reading, item))
    decided.sort(key=lambda d: d[0][1])
    refs = {e["hash"]: e for e in references}
    out = []
    for run in sorted(runs, key=lambda r: r["seq"]):
        spec = ad.SCENARIOS[run["scenario"]]
        reference = refs.get((run.get("reference") or {}).get("hash"))
        if not spec["class"] or reference is None or reference["completion"] != "completed":
            continue
        domain, start = reference["clock"]["domain"], reference["clock"]["startedMonotonic"]
        # The run's decisions end where the next run of the same process begins.
        end = min(
            (
                e["clock"]["startedMonotonic"]
                for e in references
                if e["clock"]["domain"] == domain and e["clock"]["startedMonotonic"] > start
            ),
            default=math.inf,
        )
        mine = [
            (r, item)
            for r, item in decided
            if r[2] == domain and item[0]["detector"] in spec["detectors"]
        ]
        found = next((item for r, item in mine if start <= r[1] < end), None)
        note = None
        if found is None:
            earlier = any(r[1] < start for r, _ in mine)
            note = "no_new_alert_earlier_alert_exists" if earlier else "no_alert"
        trace = _trace(reference, *(found or (None, None, False)))
        out.append(
            trace
            | {
                "run": {
                    "runId": run["runId"],
                    "scenario": run["scenario"],
                    "alertId": found[0]["id"] if found else None,
                    "note": note,
                }
            }
        )
    return out


def report(traces: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Every segment, plus the end-to-end result after the sealed K5 rule."""
    return {
        "segments": {name: summarise(traces, name) for name in SEGMENTS},
        "endToEndAfterK5": summarise(pr._k5_filter(traces)),
        "k5": [pr.latency_trace_reasons(t["conditions"]) for t in traces],
    }


def main(profile: str, *exports: str) -> int:
    root = Path(profile)
    references = reference_log.load(root / "attack-lab-reference.jsonl")
    files = (root / "attack-lab-runs").glob("*.json")
    runs = sorted(
        (json.loads(p.read_text(encoding="utf-8")) for p in files), key=lambda r: r["seq"]
    )
    if not reference_log.verify(references) or not ad.verify_archive(runs):
        print("chain_broken", file=sys.stderr)
        return 1
    data = [json.loads(Path(p).read_text(encoding="utf-8")) for p in exports]
    traces = build(data, runs, references)
    print(json.dumps({"traces": traces, "report": report(traces)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
