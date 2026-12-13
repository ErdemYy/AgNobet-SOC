"""Verdict of the isolated PortScan lab acceptance run (docs/evidence/portscan-lab-final/run_lab_final.py).

The run captures real loopback traffic (127.77.0.10 -> 127.77.0.20 only) with dumpcap and feeds the live
detectors. This module only reads its results file and says, criterion by criterion, whether the chain
"scan -> live alert -> incident" held and every negative stayed silent. It changes nothing.

Usage:  python lab_acceptance.py <results.json>     (exit 0 = PASS, 1 = FAIL)
"""

import json
import sys
from pathlib import Path

POSITIVES = {"positive_medium": "medium", "positive_high": "high"}
NEGATIVES = ("negative_n1_single_service", "negative_n2_slow_ports", "negative_n3_repeated_service")
REFUSALS = ("labAdapterWithoutLabConsent", "labConsentOnPhysicalAdapter", "physicalPurposeOnLabAdapter")


def _items(block):
    return (block or {}).get("items") or []


def evaluate(results: dict) -> list[dict]:
    """One row per criterion: {"id", "ok", "detail"}. Every scenario must be present; a missing one fails."""
    rows = []

    def check(cid, ok, detail):
        rows.append({"id": cid, "ok": bool(ok), "detail": detail})

    error = results.get("error")
    check("run_without_error", not error, error or "no error")
    scenarios = results.get("scenarios") or {}
    seen = set()
    for name in (*POSITIVES, *NEGATIVES):
        sc = scenarios.get(name)
        if sc is None:
            check(name, False, "scenario missing")
            continue
        after = _items(sc.get("alertsAfter"))
        new = [a for a in after if a.get("id") not in seen and a.get("source") == "lab_live"]
        seen |= {a.get("id") for a in after}
        if name in POSITIVES:
            want = POSITIVES[name]
            scans = [a for a in new if a.get("detector") == "portscan_behavior"]
            check(f"{name}.one_alert", len(scans) == 1, f"{len(scans)} new PortScan alert(s)")
            alert = scans[0] if scans else {}
            severity = alert.get("severity")
            check(f"{name}.severity", severity == want, f"severity {severity} (want {want})")
            linked = bool(alert.get("incidentId"))
            check(f"{name}.incident", linked, "linked to an incident" if linked else "no incident")
            if name == "positive_medium":
                # 60 ports across two detector windows must merge into the same alert, not raise two.
                seen_times = alert.get("occurrences") or 0
                check(f"{name}.merged", seen_times >= 2, f"occurrences {seen_times}")
        else:
            check(f"{name}.silent", not new, f"{len(new)} new alert(s)")
        left = sc.get("dumpcapAfterStop")
        check(f"{name}.dumpcap_released", left == 0, f"dumpcap after stop: {left}")
    incidents = [i for i in results.get("incidents") or []
                 if (i.get("summary") or {}).get("origin") == "lab_live"]
    check("lab_incidents", len(incidents) >= len(POSITIVES), f"{len(incidents)} lab incident(s)")
    refusals = results.get("refusals") or {}
    for name in REFUSALS:
        status = (refusals.get(name) or {}).get("status")
        check(f"refused.{name}", status == 409, f"status {status}")
    isolation = results.get("isolation") or []
    check("isolation_verified", bool(isolation) and all(i.get("passed") for i in isolation),
          f"{sum(1 for i in isolation if i.get('passed'))}/{len(isolation)} checks passed")
    at_end = results.get("dumpcapAtEnd")
    check("no_dumpcap_at_end", at_end == 0, f"dumpcap at end: {at_end}")
    return rows


def main(path) -> int:
    rows = evaluate(json.loads(Path(path).read_text(encoding="utf-8")))
    width = max(len(r["id"]) for r in rows)
    for r in rows:
        print(f"{'PASS' if r['ok'] else 'FAIL'}  {r['id']:<{width}}  {r['detail']}")
    ok = all(r["ok"] for r in rows)
    print(f"\nLAB ACCEPTANCE: {'PASS' if ok else 'FAIL'} ({sum(r['ok'] for r in rows)}/{len(rows)})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
