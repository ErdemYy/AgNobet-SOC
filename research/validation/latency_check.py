"""Independent, read-only check of latency traces before they reach the sealed study.

``study.assess_study`` is sealed and does not ask which run a trace came from. This check does. It
does not call the trace builder: it reads the raw reference log, run archive and page exports and
confirms for every trace that

- it belongs to exactly one completed attack run, and every such run has one;
- the alert was decided by the same server process, inside that run, by a detector of that
  scenario, and serves no other run; the page that showed it was served by the same process;
- the numbers follow from the raw stamps, including the visibility and clock conditions;
- a run without a measurement says why: merged into an open alert, or not detected.

It decides whether the traces may be used, never whether a target is met, and changes no rule. The
alert engine's 300 s merge stays as it is: merged runs have no latency, so every latency number
describes the measured runs only and is printed with their share.

    python -m research.validation.latency_check <profile> <traces.json> <export.json...>
"""

import json
import math
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from research.validation import attack_lab_adapter as ad
from research.validation import preregistration as pr
from research.validation import reference_log

SCHEMA = "agnobet-latency-check-v1"
SYNTHETIC_SCOPE = "synthetic_fixture"
STAGES = ("observed", "decision", "persisted", "stored")
TOLERANCE = 2e-6  # stamps are rounded to the microsecond
STEP = pr.LATENCY_VALIDITY["max_utc_monotonic_disagreement_seconds"]


def _utc(value: Any) -> float | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.timestamp() if parsed.tzinfo else None


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        out = float(value)
    except ValueError:
        return None
    return out if math.isfinite(out) else None


def is_synthetic(alert: Mapping[str, Any]) -> bool:
    return (alert.get("evidence") or {}).get("captureScope") == SYNTHETIC_SCOPE


def _index(
    exports: Sequence[Mapping[str, Any]], problems: list[str]
) -> tuple[dict[str, Any], dict[str, Any], dict[str, bool]]:
    alerts: dict[str, Any] = {}
    rows: dict[str, Any] = {}
    local: dict[str, bool] = {}
    for export in exports:
        same_host = urlsplit(str(export.get("origin"))).hostname in (
            "127.0.0.1",
            "localhost",
            "::1",
        )
        for alert in export["alerts"]:
            known = alerts.setdefault(alert["id"], alert)
            # Occurrences grow while an alert is open; its stamps never change.
            if known.get("latency") != alert.get("latency"):
                problems.append(f"alert_stamps_differ_between_exports:{alert['id']}")
            if int(alert.get("occurrences") or 1) > int(known.get("occurrences") or 1):
                alerts[alert["id"]] = alert
        seen: set[str] = set()
        for row in export["rows"]:
            name = str(row.get("alertId"))
            if name in seen:
                problems.append(f"duplicate_row_in_export:{name}")
            seen.add(name)
            if name in rows and rows[name] != row:
                problems.append(f"row_differs_between_exports:{name}")
            rows.setdefault(name, row)
            local.setdefault(name, same_host)
    return alerts, rows, local


def _stamp_problems(alert: Mapping[str, Any], domain: str) -> list[str]:
    """Same process, complete readings, possible order."""
    out, order = [], []
    timing = alert.get("latency") or {}
    for stage in STAGES:
        stamp = timing.get(stage)
        if stamp is None:
            if stage in ("decision", "persisted"):
                out.append(f"stamp_missing:{stage}")
            continue
        at = _number(stamp.get("monotonic"))
        if at is None or _utc(stamp.get("utc")) is None:
            out.append(f"stamp_invalid:{stage}")
        elif stamp.get("clockDomain") != domain:
            out.append(f"stamp_of_another_process:{stage}")
        else:
            order.append(at)
    return out + (["stamps_out_of_order"] if order != sorted(order) else [])


def _row_problems(row: Mapping[str, Any], domain: str) -> list[str]:
    out = []
    if row.get("source") != "lab_live":
        out.append("row_of_another_source")
    if row.get("servedClock") != domain:
        out.append("page_served_by_another_process")
    if not str(row.get("visibleClock", "")).startswith("browser/"):
        out.append("visible_stamp_not_from_a_browser")
    return out


def _condition_problems(
    trace: Mapping[str, Any], alert: Mapping[str, Any], row: Mapping[str, Any], local: bool
) -> list[str]:
    """The K5 facts in the trace must be the recorded ones; the sealed rule then judges them."""
    said = trace.get("conditions") or {}
    persisted = ((alert.get("latency") or {}).get("persisted") or {}).get("utc")
    facts = {
        "sameHost": local,
        "visibilityState": row.get("visibleState"),
        "visibleSinceUtc": row.get("visibleSinceUtc"),
        "persistedUtc": persisted,
    }
    out = [f"condition_differs:{k}" for k, v in facts.items() if said.get(k) != v]
    # A wall-clock step in the page: elapsed UTC against elapsed monotonic since it opened.
    shown, mono = _utc(row.get("visibleUtc")), _number(row.get("visibleMonotonic"))
    origin = _number(str(row.get("visibleClock", "")).removeprefix("browser/"))
    if None not in (shown, mono, origin):
        drift = abs((shown or 0) - (origin or 0) / 1000 - (mono or 0))
        if drift > STEP and said.get("clockStep") is not True:
            out.append("clock_step_not_reported")
    return out


def _value_problems(
    trace: Mapping[str, Any],
    reference: Mapping[str, Any],
    alert: Mapping[str, Any],
    row: Mapping[str, Any],
) -> list[str]:
    """Recompute the reported seconds from the raw stamps."""
    segments, timing = trace["segments"], alert.get("latency") or {}
    out = []
    onset, shown = _utc(reference["startedUtc"]), _utc(row.get("visibleUtc"))
    total = segments["end_to_end"]
    if total["status"] == "measured" and (
        onset is None or shown is None or abs(shown - onset - total["seconds"]) > TOLERANCE
    ):
        out.append("end_to_end_not_from_these_stamps")
    begun = _number(reference["clock"]["startedMonotonic"])
    decided = _number((timing.get("decision") or {}).get("monotonic"))
    first = segments["onset_to_decision"]
    if first["status"] == "measured" and (
        begun is None or decided is None or abs(decided - begun - first["seconds"]) > TOLERANCE
    ):
        out.append("decision_time_not_from_these_stamps")
    return out


def _unmeasured_reason(
    run: Mapping[str, Any],
    start: float,
    domain: str,
    alerts: Mapping[str, Any],
) -> str:
    """Why a run opened no alert of its own, from the archive and the open alerts."""
    detectors = ad.SCENARIOS[run["scenario"]]["detectors"]
    found = {d.get("detector") for d in (run.get("observation") or {}).get("detected") or []}
    if not found & set(detectors):
        return "not_detected"
    for alert in alerts.values():
        stamp = (alert.get("latency") or {}).get("decision") or {}
        at = _number(stamp.get("monotonic"))
        if (
            alert.get("detector") in detectors
            and stamp.get("clockDomain") == domain
            and at is not None
            and at < start
            and int(alert.get("occurrences") or 1) > 1
        ):
            return "merged_into_open_alert"
    return "detected_without_alert_record"


def check(
    traces: Sequence[Mapping[str, Any]],
    exports: Sequence[Mapping[str, Any]],
    runs: Sequence[Mapping[str, Any]],
    references: Sequence[Mapping[str, Any]],
    *,
    synthetic: bool = False,
) -> dict[str, Any]:
    """``usable`` is False on any problem: then no latency number may be reported.

    ``synthetic=True`` checks a fixture chain; such data can never be ``usable`` for the study.
    """
    problems: list[str] = []
    alerts, rows, local = _index(exports, problems)
    refs = {e["hash"]: e for e in references}
    starts = sorted((e["clock"]["domain"], e["clock"]["startedMonotonic"]) for e in references)
    owed = {}
    for run in runs:
        reference = refs.get((run.get("reference") or {}).get("hash"))
        if reference is None:
            problems.append(f"run_without_reference:{run['runId']}")
        elif ad.SCENARIOS[run["scenario"]]["class"] and reference["completion"] == "completed":
            owed[run["runId"]] = run, reference
    counted = Counter(t["run"]["runId"] for t in traces)
    problems += [f"run_without_trace:{r}" for r in owed if r not in counted]
    problems += [f"several_traces_for_run:{r}" for r, n in counted.items() if n > 1]
    used = Counter(t["run"]["alertId"] for t in traces if t["run"]["alertId"])
    problems += [f"alert_used_for_several_runs:{a}" for a, n in used.items() if n > 1]
    units = []
    for trace in traces:
        name, alert_id = trace["run"]["runId"], trace["run"]["alertId"]
        if name not in owed:
            problems.append(f"trace_of_no_completed_attack_run:{name}")
            continue
        run, reference = owed[name]
        found: list[str] = []
        clock = reference["clock"]
        domain, start = clock["domain"], clock["startedMonotonic"]
        if trace["run"]["scenario"] != run["scenario"] or trace["environment"] != "lab_live":
            found.append("scenario_or_environment_differs")
        session = run.get("processSession")
        if session != reference.get("processSession"):
            found.append("run_and_reference_sessions_differ")
        measured = trace["segments"]["end_to_end"]["status"] == "measured"
        reason = None
        alert = alerts.get(alert_id) if alert_id else None
        if alert_id is None:
            if any(s["status"] == "measured" for s in trace["segments"].values()):
                found.append("measured_without_alert")
            reason = _unmeasured_reason(run, start, domain, alerts)
        elif alert is None:
            found.append("alert_not_in_exports")
        else:
            row = rows.get(alert_id, {})
            if alert.get("source") != "lab_live":
                found.append("alert_of_another_source")
            if is_synthetic(alert) != synthetic:
                found.append("synthetic_and_recorded_data_mixed")
            if alert.get("detector") not in ad.SCENARIOS[run["scenario"]]["detectors"]:
                found.append("detector_not_of_this_scenario")
            found += _stamp_problems(alert, domain)
            stamp = (alert.get("latency") or {}).get("decision") or {}
            at = _number(stamp.get("monotonic"))
            following = min((s for d, s in starts if d == domain and s > start), default=math.inf)
            if at is not None and not start <= at < following:
                found.append("decision_outside_this_run")
            if row:
                found += _row_problems(row, domain)
                found += _condition_problems(trace, alert, row, local[alert_id])
            elif measured:
                found.append("measured_without_a_visible_row")
            found += _value_problems(trace, reference, alert, row)
            invalid = pr.latency_trace_reasons(trace.get("conditions"))
            if not measured:
                reason = trace["segments"]["end_to_end"]["status"]
            elif invalid:
                measured, reason = False, invalid[0]
        problems += [f"{p}:{name}" for p in found]
        units.append({
            "runId": name, "scenario": run["scenario"], "session": session,
            "measured": measured and not found, "reason": found[0] if found else reason,
        })  # fmt: skip
    return {
        "schema": SCHEMA,
        "synthetic": synthetic,
        "consistent": not problems,
        "usable": not problems and not synthetic,
        "problems": sorted(set(problems)),
        "coverage": coverage(units, len(owed)),
        "units": units,
    }


def coverage(units: Sequence[Mapping[str, Any]], total: int) -> dict[str, Any]:
    def share(rows: Sequence[Mapping[str, Any]], count: int) -> dict[str, Any]:
        measured = sum(bool(u["measured"]) for u in rows)
        return {
            "runs": count,
            "measured": measured,
            "coveragePercent": round(100 * measured / count, 1) if count else None,
            "unmeasured": dict(
                sorted(Counter(u["reason"] for u in rows if not u["measured"]).items())
            ),
        }

    names = sorted({u["scenario"] for u in units})
    parts = {n: [u for u in units if u["scenario"] == n] for n in names}
    whole = share(units, total)
    return whole | {
        "byScenario": {n: share(rows, len(rows)) for n, rows in parts.items()},
        "represents": "measured_runs_only",
        "statement": (
            f"Latency describes {whole['measured']} of {total} completed attack runs. "
            "The other runs have no latency and are not assumed to be similar."
        ),
    }


def main(profile: str, traces: str, *exports: str) -> int:
    root = Path(profile)
    references = reference_log.load(root / "attack-lab-reference.jsonl")
    files = (root / "attack-lab-runs").glob("*.json")
    runs = sorted(
        (json.loads(p.read_text(encoding="utf-8")) for p in files), key=lambda r: r["seq"]
    )
    if not reference_log.verify(references) or not ad.verify_archive(runs):
        print("chain_broken", file=sys.stderr)
        return 1
    data = json.loads(Path(traces).read_text(encoding="utf-8"))["traces"]
    pages = [json.loads(Path(p).read_text(encoding="utf-8")) for p in exports]
    out = check(data, pages, runs, references)
    print(json.dumps(out, indent=1))
    return 0 if out["usable"] else 1


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
