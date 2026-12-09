"""AğNöbet High PortScan live lab acceptance — single session, single attempt.

Usage (from deploy/professional-live, PYTHONPATH=.;../professor-demo):
    python ../../docs/evidence/portscan-high-live/run_high_lab.py <profile-dir> <results.json>

Scope (approved separately by the user before any traffic):
- scanner 127.77.0.10 -> target 127.77.0.20 only, Npcap loopback only, TCP connect only;
- ONE capture session: one calibration connection (127.77.0.20:18080) and at most ONE High attempt:
  virtual_lab.paced_connect_probe, 100 closed ports (22001-22100), 20 attempts/s, <= 8 sockets in flight,
  max 9 s (hard lab limit 60 s);
- the PacketRateGuard on this session's capture counter stops new attempts above 95 packets per 1 s window or on
  unreliable measurement. A guard stop is recorded and NOT retried;
- memory and isolation are re-checked right before the start; dumpcap must run on the loopback device only.
No window-closing connection is sent: stopping the capture flushes the detector windows (capture.consume ->
LiveIdsPipeline.finish).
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

HIGH_PORTS = list(range(22001, 22101))
HIGH_RATE = 20
MAX_ATTEMPT_SECONDS = 9


def main(profile, results_path):
    profile.mkdir(parents=True, exist_ok=False)
    out = {"kind": "portscan_high_live_lab_acceptance", "startedAt": now(), "resources": [resources(profile)],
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
        "scope": "AgNobet High PortScan live lab acceptance 127.77.0.0/24 (loopback only, one attempt)",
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

        boundary = wait_boundary() - 0.3
        t0, s0 = now(), time.monotonic()
        probe = vl.paced_connect_probe(TARGET, HIGH_PORTS, guard=guard, per_second=HIGH_RATE,
                                       max_seconds=MAX_ATTEMPT_SECONDS)
        t1, s1 = now(), time.monotonic()
        offsets = probe.pop("attemptOffsets", [])
        rec["attempt"] = {"windowBoundaryEpoch": boundary, "scanStartedAt": t0, "scanEndedAt": t1,
                          "scanSeconds": round(s1 - s0, 2), "probe": probe,
                          "maxAttemptsInAnySecond": max((sum(1 for u in offsets if t <= u < t + 1) for t in offsets),
                                                        default=0),
                          "lastAttemptOffset": round(offsets[-1], 3) if offsets else None}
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
    for inc in items or []:
        if inc.get("origin") != "lab_live":
            continue
        out["incidents"].append({"summary": inc,
                                 "detail": admin.call("GET", f"{API}/incidents/{inc['id']}")[1],
                                 "evidence": admin.call("GET", f"{API}/incidents/{inc['id']}/evidence")[1]})


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
