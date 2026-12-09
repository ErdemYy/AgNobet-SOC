"""AğNöbet PortScan live lab — alert/incident merge acceptance. Single session, two paced attempts.

Usage (from deploy/professional-live, PYTHONPATH=.;../professor-demo):
    python ../../docs/evidence/portscan-merge-live/run_merge_lab.py <profile-dir> <results.json>

Scope (must be approved separately by the user before any traffic):
- scanner 127.77.0.10 -> target 127.77.0.20 only, Npcap loopback only, TCP connect to closed ports only;
- ONE capture session (detector masks are per session, so both windows share one dedupKey);
- one calibration connection (127.77.0.20:18080);
- attempt 1, window N:   30 closed ports 22001-22030  -> medium signal -> alert + medium incident;
- attempt 2, window N+1: 100 closed ports 22001-22100 -> high signal  -> merged into the same alert, which must
  update the same incident (medium -> high, last observed extended, timeline 'merged'); no new incident;
- 100 distinct ports in total, 20 attempts/s, <= 8 sockets, each attempt <= 9 s (lab limit 60 s);
- ONE PacketRateGuard for both attempts: > 95 packets per 1 s window or unreliable measurement stops the run.
  A guard stop is recorded and NOT retried; attempt 2 never starts after a stop.
Stopping the capture flushes the last window; no window-closing connection is sent.
"""

import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "virtual-lab-portscan"))

from capture import LAB_ADAPTER_ID, LAB_PURPOSE  # noqa: E402
from server import LabServer  # noqa: E402
from windows_budget import COMMIT_RESERVE, HOST_RESERVE, MIB, snapshot  # noqa: E402
import virtual_lab as vl  # noqa: E402
from run_lab import (API, LIVE, TARGET, Client, alerts, dumpcap_processes, now, resources, slim,  # noqa: E402
                     wait_boundary, wait_state, write)

MEDIUM_PORTS = list(range(22001, 22031))
HIGH_PORTS = list(range(22001, 22101))
HIGH_RATE = 20
MAX_ATTEMPT_SECONDS = 9


def main(profile, results_path):
    profile.mkdir(parents=True, exist_ok=False)
    out = {"kind": "portscan_merge_live_lab_acceptance", "startedAt": now(), "resources": [resources(profile)],
           "limits": {"maxPorts": vl.MAX_PORTS, "maxSeconds": vl.MAX_SECONDS, "attemptsPerSecond": HIGH_RATE,
                      "maxInFlight": vl.MAX_IN_FLIGHT, "ppsStop": vl.PPS_STOP, "rateWindow": vl.RATE_WINDOW,
                      "maxSilence": vl.MAX_SILENCE, "maxLatency": vl.MAX_LATENCY}}
    with LabServer(profile) as server:
        serve = threading.Thread(target=server.serve_forever, daemon=True)
        serve.start()
        try:
            run(server, profile, out)
        except Exception as exc:  # recorded, never hidden
            out["error"] = f"{type(exc).__name__}: {exc}"
        finally:
            server.capture.stop("session_ended")
            out["resources"].append(resources(profile))
            out["finishedAt"] = now()
            out["dumpcapAtEnd"] = len(dumpcap_processes())
            try:
                write(results_path, out, server)
            except RuntimeError as exc:                     # redaction guard refused: keep the reason visible
                print(f"RESULTS_NOT_WRITTEN {exc}", flush=True)
            server.model_runtime.close()
            server.shutdown()
            serve.join(2)
    print("SERVER_STOPPED", flush=True)


def run(server, profile, out):
    admin = Client()
    admin.login("admin", server.credentials["admin"])
    out["mergeWiring"] = getattr(server.ids.on_merge, "__name__", None)

    _, live, _ = admin.call("POST", LIVE + "/adapters", {})
    lab = next((a for a in live["adapters"] if a["id"] == LAB_ADAPTER_ID), None)
    out["labAdapter"] = lab
    if not lab or not lab["ready"]:
        raise RuntimeError("lab_adapter_not_ready")

    code, consent, _ = admin.call("POST", LIVE + "/consents", {
        "interface": LAB_ADAPTER_ID, "purpose": LAB_PURPOSE, "durationMinutes": 10, "condition": None,
        "scope": "AgNobet PortScan live merge acceptance 127.77.0.0/24 (loopback only, two attempts)",
        "noRawPcap": True})
    if code != 201:
        raise RuntimeError(f"consent_failed:{code}")
    token = consent.pop("token")
    out["consent"] = consent

    rec = out["session"] = {}
    mem = snapshot(profile)
    rec["memoryBeforeStart"] = {"freeRamMiB": round(mem.ram / MIB), "freeCommitMiB": round(mem.commit / MIB),
                                "gateRamMiB": round((HOST_RESERVE + 96 * MIB) / MIB),
                                "gateCommitMiB": round((COMMIT_RESERVE + 96 * MIB) / MIB)}
    if mem.ram < HOST_RESERVE + 96 * MIB or mem.commit < COMMIT_RESERVE + 96 * MIB:
        raise RuntimeError("memory_gate")
    iso = vl.verify_isolation()
    rec["isolation"] = iso
    if not iso["passed"]:
        raise RuntimeError("isolation_failed")

    with vl.LabTarget() as target:
        code, body, _ = admin.call("POST", LIVE + "/start", {"interface": LAB_ADAPTER_ID, "consent": token})
        rec["start"] = {"status": code, "error": (body or {}).get("error") if code != 200 else None}
        if code != 200:
            raise RuntimeError(f"start_failed:{code}")
        rec["stateWhenRunning"] = (wait_state(admin, {"running"}, 15) or {}).get("state")
        procs = dumpcap_processes()
        rec["dumpcap"] = [{"loopbackDevice": "\\Device\\NPF_Loopback" in (p.get("CommandLine") or ""),
                           "physicalDevice": "NPF_{" in (p.get("CommandLine") or ""),
                           "labFilter": "host 127.77.0.20 and src net 127.77.0.0/24" in (p.get("CommandLine") or ""),
                           "nullLinkType": "-y NULL" in (p.get("CommandLine") or "")} for p in procs]
        if len(rec["dumpcap"]) != 1 or not all(d["loopbackDevice"] and d["labFilter"] and not d["physicalDevice"]
                                               for d in rec["dumpcap"]):
            raise RuntimeError("dumpcap_not_lab_only")

        guard = vl.PacketRateGuard(lambda: server.capture.packets)
        rec["calibrationAt"] = now()
        calibrated = guard.calibrate(lambda: vl.service_connections(TARGET, 18080, 1, spacing=0.5))
        rec["calibration"] = guard.summary()
        if not calibrated:
            raise RuntimeError(f"rate_guard_{guard.reason}")      # no scan without a verified measurement

        def attempt(ports, boundary):
            time.sleep(max(0, boundary + 0.3 - time.time()))
            t0, s0 = now(), time.monotonic()
            probe = vl.paced_connect_probe(TARGET, ports, guard=guard, per_second=HIGH_RATE,
                                           max_seconds=MAX_ATTEMPT_SECONDS)
            t1, s1 = now(), time.monotonic()
            offsets = probe.pop("attemptOffsets", [])
            return {"windowBoundaryEpoch": boundary, "scanStartedAt": t0, "scanEndedAt": t1,
                    "scanSeconds": round(s1 - s0, 2), "probe": probe,
                    "maxAttemptsInAnySecond": max((sum(1 for u in offsets if t <= u < t + 1) for t in offsets),
                                                  default=0),
                    "lastAttemptOffset": round(offsets[-1], 3) if offsets else None}

        boundary = wait_boundary() - 0.3
        rec["attempts"] = [attempt(MEDIUM_PORTS, boundary)]
        if rec["attempts"][0]["probe"]["stopped"] is None and rec["attempts"][0]["lastAttemptOffset"] < 9.0:
            rec["attempts"].append(attempt(HIGH_PORTS, boundary + 10))
        else:
            rec["secondAttemptSkipped"] = "first_attempt_stopped_or_late"
        time.sleep(1.0)
        _, mid, _ = admin.call("GET", LIVE)
        rec["whileRunning"] = slim(mid)
        rec["alertsBeforeStop"] = alerts(admin)
        code, _, _ = admin.call("POST", LIVE + "/stop", {})
        rec["stop"] = {"status": code}
        rec["afterStop"] = slim(wait_state(admin, {"stopped", "failed", "idle"}, 15))
        rec["dumpcapAfterStop"] = len(dumpcap_processes())
        out["targetAccepted"] = target.accepted

    time.sleep(1.0)
    out["ids"] = admin.call("GET", API + "/windows/ids")[1]
    out["alerts"] = {src: alerts(admin, src) for src in ("lab_live", "live")}
    incidents = admin.call("GET", API + "/incidents")[1]
    items = incidents.get("items", incidents) if isinstance(incidents, dict) else incidents
    out["incidents"] = []
    out["labIncidentCount"] = sum(1 for inc in items or [] if inc.get("origin") == "lab_live")
    out["incidentTimelines"] = {i: [{k: e.get(k) for k in ("kind", "time", "end_time", "details")}
                                    for e in server.soc.incidents_by_id[i].get("timeline", [])]
                                for i in server.soc.incidents_by_id
                                if server.soc.incidents_by_id[i].get("origin") == "lab_live"}
    for inc in items or []:
        if inc.get("origin") != "lab_live":
            continue
        out["incidents"].append({"summary": inc,
                                 "detail": admin.call("GET", f"{API}/incidents/{inc['id']}")[1],
                                 "evidence": admin.call("GET", f"{API}/incidents/{inc['id']}/evidence")[1]})


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
