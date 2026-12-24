"""DETECT-02A.1. Offline adapter: Attack Lab run reports into the validation ledger.

Input is the Attack Lab state file (``attack-lab.json``: ``results`` per scenario and a short
``history``) and, optionally, an independent reference label log (``reference_log``). The adapter
never runs the lab and never generates traffic.

Separation of sources:
- the *label* comes from the reference log when one matches; otherwise from the lab's own scenario
  schedule, which is recorded as ``schedule_context`` and can never satisfy the metric gate;
- the *observation* comes from the sensor side of the report (``detected``/``unexpected``);
- *visibility* comes from the reference log's declaration, else ``unknown``.

Missing, failed or malformed runs are not dropped silently: each one is listed under ``rejected``
with a reason and counted in the report.
"""

import argparse
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from research.validation import lab
from research.validation import preregistration as prereg
from research.validation.reference_log import (
    Reference,
    load,
    preregistration_error,
    references,
)

SCHEMA = "agnobet-attack-lab-adapter-v1"
MECHANISM = "v1_lab_live"
# Restated from deploy/professional-live/attack_lab.py SCENARIOS (pinned by a test that parses that
# file). Classes are the validation vocabulary; required coverage follows DETECT-01B: a UDP flood
# is only distinguishable from a legitimate stream when both directions are visible.
SCENARIOS: dict[str, dict[str, Any]] = {
    "normal": {"class": None, "detectors": (), "coverage": "unknown"},
    "portscan": {"class": "portscan", "detectors": ("portscan_behavior",), "coverage": "unknown"},
    "ssh_bruteforce": {
        "class": "bruteforce",
        "detectors": ("auth_abuse_rate",),
        "coverage": "unknown",
    },
    "dns_tunnel": {"class": "dns_tunnel", "detectors": ("dns_anomaly",), "coverage": "unknown"},
    "beacon": {"class": "c2_beacon", "detectors": ("beacon_periodicity",), "coverage": "unknown"},
    "exfil_upload": {
        "class": "exfiltration",
        "detectors": ("outbound_volume",),
        "coverage": "unknown",
    },
    "syn_flood": {"class": "dos", "detectors": ("single_source_flood",), "coverage": "unknown"},
    "udp_flood": {
        "class": "dos",
        "detectors": ("udp_icmp_flood",),
        "coverage": "both_directions",
    },
    "ddos": {"class": "ddos", "detectors": ("distributed_flood",), "coverage": "unknown"},
}
DETECTOR_CLASS = {d: s["class"] for s in SCENARIOS.values() for d in s["detectors"]}
_RESULT_KEYS = {
    "scenario",
    "startedAt",
    "durationSeconds",
    "isolation",
    "generator",
    "error",
    "expected",
    "detected",
    "missed",
    "unexpected",
    "verdict",
    "capturedPackets",
}
# Added by the DETECT-02A.2 runtime; optional so state files written before it still load.
_OPTIONAL_KEYS = {
    "runId",
    "batchId",
    "captureStopReason",
    "reference",
    "archive",
    "archiveError",
    "processSession",  # DETECT-02A.3 (Ü1): the server process start, the K1 session group
    "cancellation",  # PHASE1-FIX: what a stop met; None unless the run was stopped
}
ARCHIVE_SCHEMA = "agnobet-lab-run-v1"
_VERDICTS = ("pass", "pass_with_extra", "fail", "error", "cancelled")
LAB_SNAPLEN = 128


def registry() -> lab.ScenarioRegistry:
    reg = lab.ScenarioRegistry()
    for sid, spec in SCENARIOS.items():
        reg.register(
            lab.Scenario(
                id="attack_lab/" + sid,
                version=1,
                kind="attack" if spec["class"] else "negative_control",
                expected_class=spec["class"],
                expected_detectors=spec["detectors"],
                required_coverage=spec["coverage"],
                description="Attack Lab loopback scenario " + sid,
            )
        )
    return reg


def _epoch(value: Any) -> float | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.timestamp() if parsed.tzinfo else None


def check_result(result: Any) -> str | None:
    """Return a rejection reason for a run that cannot be evaluated, else None."""
    if (
        not isinstance(result, Mapping)
        or not set(result) >= _RESULT_KEYS
        or not set(result) - _RESULT_KEYS <= _OPTIONAL_KEYS
    ):
        return "malformed_record"
    if result["scenario"] not in SCENARIOS:
        return "unknown_scenario"
    spec = SCENARIOS[result["scenario"]]
    if list(result["expected"]) != list(spec["detectors"]):
        return "expected_detectors_mismatch"
    if result["verdict"] not in _VERDICTS:
        return "unknown_verdict"
    if result["isolation"] is not True:
        return "isolation_not_verified"
    if result["verdict"] in ("error", "cancelled") or result["error"]:
        return "run_" + str(result["error"] or result["verdict"])
    if _epoch(result["startedAt"]) is None:
        return "invalid_started_at"
    if not isinstance(result["capturedPackets"], int) or result["capturedPackets"] <= 0:
        return "no_captured_packets"
    for item in [*result["detected"], *result["unexpected"]]:
        if not isinstance(item, Mapping) or item.get("detector") not in DETECTOR_CLASS:
            return "unknown_detector"
        if _epoch(item.get("firstWindowEnd")) is None:
            return "candidate_without_decision_time"
    return None


def observation(result: Mapping[str, Any]) -> lab.Observation:
    fired = [*result["detected"], *result["unexpected"]]
    if not fired:
        return lab.Observation("no_candidate", None, (), None)
    # The class the sensor decided: the expected detector if it fired, else the earliest other one.
    # Its window end is the decision time used for latency.
    first = min(fired, key=lambda d: (_epoch(d["firstWindowEnd"]), d["detector"]))
    chosen = result["detected"][0] if result["detected"] else first
    return lab.Observation(
        "candidate",
        DETECTOR_CLASS[chosen["detector"]],
        tuple(sorted(d["detector"] for d in fired)),
        _epoch(chosen["firstWindowEnd"]),
    )


def _match(result: Mapping[str, Any], refs: list[Reference]) -> list[Reference]:
    """Reference records for this scenario whose run lies inside the report's run window."""
    start = _epoch(result["startedAt"])
    if start is None:
        return []
    end = start + float(result["durationSeconds"] or 0)
    sid = "attack_lab/" + result["scenario"]
    return [
        r
        for r in refs
        if r.entry["scenarioId"] == sid
        and start <= r.timing["onsetUtc"] <= end
        and (r.timing["endUtc"] is None or r.timing["endUtc"] <= end)
    ]


def _references_for(
    result: Mapping[str, Any], refs: list[Reference], ref_hash: str | None
) -> list[Reference]:
    if ref_hash is not None:
        # A run archive names its reference record exactly; no time-window guess is needed.
        return [r for r in refs if r.entry["hash"] == ref_hash]
    return _match(result, refs)


def _adapt(
    items: Sequence[tuple[str, Any, str | None]],
    refs: list[Reference],
    source: dict[str, Any],
    *,
    check_key: bool,
    preregistration: str | None,
) -> dict[str, Any]:
    reg = registry()
    ledger = lab.Ledger(reg)
    rejected: list[dict[str, Any]] = []
    used: set[str] = set()
    for key, result, ref_hash in items:
        scenario = result.get("scenario") if isinstance(result, Mapping) else None
        reason = (
            str(result["_reject"])
            if isinstance(result, Mapping) and "_reject" in result
            else check_result(result)
        )
        if reason is None and check_key and scenario != key:
            reason = "scenario_key_mismatch"
        if reason:
            rejected.append({"scenario": key, "reason": reason})
            continue
        name = str(scenario)
        spec = SCENARIOS[name]
        matches = _references_for(result, refs, ref_hash)
        if len(matches) > 1:
            rejected.append({"scenario": key, "reason": "ambiguous_reference"})
            continue
        if (refs or ref_hash) and not matches:
            rejected.append({"scenario": key, "reason": "no_matching_reference"})
            continue
        if matches:
            ref = matches[0]
            if not ref.usable:
                rejected.append({"scenario": key, "reason": "reference_" + "+".join(ref.reasons)})
                continue
            if ref.entry["expectedClass"] != spec["class"]:
                rejected.append({"scenario": key, "reason": "reference_class_mismatch"})
                continue
            run_session, ref_session = result.get("processSession"), ref.entry.get("processSession")
            if run_session and ref_session and run_session != ref_session:
                rejected.append({"scenario": key, "reason": "process_session_mismatch"})
                continue
            if (
                preregistration is not None
                and ref.entry["preregistrationSha256"] != preregistration
            ):
                rejected.append({"scenario": key, "reason": "preregistration_mismatch"})
                continue
            label = ref.label
            vis = ref.entry["visibility"]
            visibility = lab.Visibility(vis["coverage"], vis["snaplen"], "ok")
            used.add(ref.entry["hash"])
        else:
            # No reference log: the lab's own schedule is context, never an independent label.
            label = lab.ReferenceLabel(
                source="schedule_context",
                label_class=spec["class"],
                onset=None,
                reference_sha256=lab.sha256({"source": source["name"], "result": result}),
                capture_group=str(
                    result.get("processSession")
                    or "attack-lab-report/" + str(result["startedAt"])[:10]
                ),
            )
            visibility = lab.Visibility("unknown", LAB_SNAPLEN, "unknown")
        session = lab.Session(
            scenario_id="attack_lab/" + name,
            scenario_version=1,
            mechanism=MECHANISM,
            reference=label,
            visibility=visibility,
            observation=observation(result),
            input_sha256=lab.sha256(result),
        )
        try:
            ledger.append(session)
        except ValueError as exc:
            rejected.append({"scenario": key, "reason": _reason(exc)})
    unmatched = [r.entry["scenarioId"] for r in refs if r.entry["hash"] not in used]
    return {
        "schema": SCHEMA,
        "source": source | {"referenceRecords": len(refs)},
        "accepted": len(ledger.entries),
        "rejected": rejected,
        "rejectedByReason": dict(sorted(Counter(r["reason"] for r in rejected).items())),
        "referencesWithoutRun": sorted(unmatched),
        "ledger": ledger.entries,
        "report": lab.report(ledger, (MECHANISM,)),
    }


def adapt(
    report: Mapping[str, Any],
    reference_entries: list[dict[str, Any]] | None = None,
    *,
    source_name: str = "attack-lab.json",
    preregistration: str | None = None,
) -> dict[str, Any]:
    """Attack Lab state file (last result per scenario)."""
    if not isinstance(report, Mapping) or not isinstance(report.get("results"), Mapping):
        raise ValueError("not an Attack Lab state file")
    refs = references(reference_entries) if reference_entries else []
    history = report.get("history", [])
    source = {
        "name": source_name,
        "kind": "state_file",
        "sha256": lab.sha256(report),
        "results": len(report["results"]),
        # History rows keep only scenario, verdict and time; they cannot be evaluated.
        "historySummaryOnly": len(history) if isinstance(history, list) else 0,
    }
    items = [(k, report["results"][k], None) for k in sorted(report["results"])]
    return _adapt(items, refs, source, check_key=True, preregistration=preregistration)


def verify_archive(records: list[dict[str, Any]]) -> bool:
    """Chain check of deploy/professional-live/lab_run_archive.py records (seq, prev, hash)."""
    prev = lab.GENESIS
    for n, item in enumerate(sorted(records, key=lambda r: r.get("seq", -1))):
        body = {k: v for k, v in item.items() if k != "hash"}
        if item.get("seq") != n or item.get("prev") != prev or item.get("hash") != lab.sha256(body):
            return False
        prev = item["hash"]
    return True


def archive_result(record: Mapping[str, Any]) -> dict[str, Any]:
    """An archive record in the state-file result shape (the archive keeps a summary only)."""
    obs, ev = record["observation"], record["evidence"]
    return {
        "scenario": record["scenario"],
        "startedAt": record["startedAt"],
        "durationSeconds": record["durationSeconds"],
        "isolation": record["isolation"],
        "generator": ev.get("generator", {}),
        "error": record["error"],
        "expected": obs["expected"],
        "detected": obs["detected"],
        "missed": obs["missed"],
        "unexpected": obs["unexpected"],
        "verdict": obs["verdict"],
        "capturedPackets": ev["capturedPackets"],
        **({"processSession": record["processSession"]} if record.get("processSession") else {}),
    }


def preregistration_problem(
    record: Mapping[str, Any], reference: Mapping[str, Any] | None, expected: str | None
) -> str | None:
    """Archive record, reference record and expected digest must name one preregistration."""
    digest = record.get("preregistrationSha256")
    missing = digest is None or digest == lab.GENESIS
    if expected is not None and missing:
        return "preregistration_missing"
    if expected is not None and digest != expected:
        return "preregistration_mismatch"
    info = record.get("preregistration")
    if info is not None and preregistration_error(info, digest):
        return "preregistration_identity_invalid"
    if reference is not None:
        ref_digest = reference["preregistrationSha256"]
        same = ref_digest == (lab.GENESIS if missing else digest)
        if not same or reference.get("preregistration") != info:
            return "preregistration_link_mismatch"
    # The runtime may not claim another status (for example a seal) for a known digest.
    known = prereg.known_identities().get(str(digest))
    if info is not None and known is not None and dict(info) != known:
        return "preregistration_status_mismatch"
    return None


def adapt_archive(
    records: list[dict[str, Any]],
    reference_entries: list[dict[str, Any]] | None = None,
    *,
    source_name: str = "attack-lab-runs",
    preregistration: str | None = None,
) -> dict[str, Any]:
    """One immutable record per run (DETECT-02A.2). Every run is a unit; nothing is overwritten."""
    if not verify_archive(records):
        raise ValueError("run archive integrity check failed")
    refs = references(reference_entries) if reference_entries else []
    ordered = sorted(records, key=lambda r: r["seq"])
    items: list[tuple[str, Any, str | None]] = []
    for rec in ordered:
        if rec.get("schema") != ARCHIVE_SCHEMA:
            items.append((str(rec.get("runId")), {"_reject": "unknown_archive_schema"}, None))
            continue
        ref = rec.get("reference") or {}
        linked = next((r.entry for r in refs if r.entry["hash"] == ref.get("hash")), None)
        problem = preregistration_problem(rec, linked, preregistration)
        if problem:
            items.append((str(rec["runId"]), {"_reject": problem}, None))
            continue
        items.append((rec["runId"], archive_result(rec), ref.get("hash") if refs else None))
    source = {
        "name": source_name,
        "kind": "run_archive",
        "sha256": lab.sha256(ordered),
        "results": len(ordered),
        "historySummaryOnly": 0,
        "archiveHead": ordered[-1]["hash"] if ordered else lab.GENESIS,
        # Chain heads to anchor outside the server (committed evidence): a writer that rewrites a
        # whole chain consistently is then still detectable.
        "referenceHead": refs[-1].entry["hash"] if refs else None,
        # Without an expected digest nothing was checked against a preregistration; say so.
        "preregistrationVerified": preregistration is not None,
        "preregistrationStatuses": sorted(
            {str((r.get("preregistration") or {}).get("status") or "not_recorded") for r in ordered}
        ),
    }
    return _adapt(items, refs, source, check_key=False, preregistration=preregistration)


def _reason(exc: ValueError) -> str:
    text = str(exc)
    if "both directions" in text:
        return "coverage_requirement_unmet"
    if "duplicate" in text:
        return "duplicate_session"
    return "invalid_session"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("report", type=Path)
    parser.add_argument("--reference-log", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    data = json.loads(args.report.read_text(encoding="utf-8"))
    refs = load(args.reference_log) if args.reference_log else None
    out = adapt(data, refs, source_name=args.report.name)
    text = json.dumps(out, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
