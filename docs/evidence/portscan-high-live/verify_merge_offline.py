"""Offline check of the alert -> incident merge fix on a COPY of the live High lab profile. No network traffic.

Usage (from deploy/professional-live, PYTHONPATH=.;../professor-demo):
    python ../../docs/evidence/portscan-high-live/verify_merge_offline.py <live-profile> <scratch-copy> <out.json>

The live run produced exactly one High alert and one incident. A later window of the same scan is simulated by
re-ingesting the real alert record as a signal 60 s later (same dedupKey, same capture session masks, new window
hash), once weaker (medium, 40 ports) and once again high. The engine is wired exactly as in server.py
(on_alert=ingest_live_alert, on_merge=refresh_live_alert). The original profile is never written.
"""

import copy
import hashlib
import json
import shutil
import sys
from datetime import timedelta
from pathlib import Path

from live_alerts import AlertEngine, parse_iso
from server import ROOT
from soc_engine import LocalSocStore
from test_soc_engine_and_api import _make_users

ENGINE_FIELDS = ("id", "incidentId", "history", "occurrences", "createdAt", "updatedAt", "status", "version",
                 "evidenceRefs", "incidentError")


def shifted(alert, seconds, *, severity, ports):
    sig = {k: copy.deepcopy(v) for k, v in alert.items() if k not in ENGINE_FIELDS}
    iso = lambda s: (parse_iso(s) + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")  # noqa: E731
    sig["firstSeen"], sig["lastSeen"] = iso(alert["firstSeen"]), iso(alert["lastSeen"])
    sig["window"] = sig["window"] | {"start": iso(alert["window"]["start"]), "end": iso(alert["window"]["end"])}
    sig["severity"] = severity
    sig["metrics"] = sig["metrics"] | {"distinctProbedPorts": ports}
    sig["evidence"] = sig["evidence"] | {
        "windowSha256": hashlib.sha256(f"offline-merge-{seconds}".encode()).hexdigest()}
    return sig


def main(live, scratch, out_path):
    shutil.copytree(live, scratch)
    before_live = {p.name: p.read_bytes() for p in live.iterdir() if p.is_file()}
    store = LocalSocStore(scratch, ROOT, _make_users())
    engine = AlertEngine(scratch / "live-alerts.json", on_alert=store.ingest_live_alert,
                         on_merge=store.refresh_live_alert)
    alert = engine.alerts[0]
    inc_id = alert["incidentId"]
    inc0 = copy.deepcopy(store.incidents_by_id[inc_id])
    out = {"alertId": alert["id"], "incidentId": inc_id,
           "before": {"occurrences": alert["occurrences"], "alertLastSeen": alert["lastSeen"],
                      "incidentLastObserved": inc0["last_observed_at"], "incidentSeverity": inc0["severity"],
                      "timeline": len(inc0["timeline"]), "version": inc0["version"]}, "steps": []}
    for seconds, severity, ports in ((60, "medium", 40), (120, "high", 100)):
        res = engine.ingest(shifted(alert, seconds, severity=severity, ports=ports))
        cur = engine.get(alert["id"])
        inc = store.incidents_by_id[inc_id]
        out["steps"].append({"offsetSeconds": seconds, "signalSeverity": severity, "decision": res.get("decision"),
                             "sameAlert": res.get("alertId") == alert["id"], "occurrences": cur["occurrences"],
                             "alertSeverity": cur["severity"], "alertLastSeen": cur["lastSeen"],
                             "incidentLastObserved": inc["last_observed_at"], "incidentSeverity": inc["severity"],
                             "incidentStatus": inc["status"], "timeline": len(inc["timeline"]),
                             "lastTimeline": {k: inc["timeline"][-1].get(k) for k in ("type", "details")},
                             "incidentError": cur.get("incidentError"),
                             "labIncidents": sum(1 for i in store.incidents_by_id.values() if i["origin"] == "lab_live")})
    restarted = LocalSocStore(scratch, ROOT, _make_users())
    out["afterRestart"] = {"incidentLastObserved": restarted.incidents_by_id[inc_id]["last_observed_at"],
                           "timeline": len(restarted.incidents_by_id[inc_id]["timeline"])}
    out["liveProfileUnchanged"] = before_live == {p.name: p.read_bytes() for p in live.iterdir() if p.is_file()}
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
