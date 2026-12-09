"""AğNöbet PortScan real-time lab — final acceptance driver (medium, high, three negatives).

Usage (from deploy/professional-live, PYTHONPATH=.;../professor-demo):
    python ../../docs/evidence/portscan-lab-final/run_lab_final.py <profile-dir> <results.json> [hold-minutes]

Reuses the helpers of ../virtual-lab-portscan/run_lab.py (HTTP client, dumpcap check, redaction guard).

Scope (approved separately before any traffic):
- scanner 127.77.0.10 -> target 127.77.0.20 only, Npcap loopback only, TCP connect only;
- at most 100 target ports, at most 100 packets/s, each positive scenario at most 60 s;
- two positives (medium, high), three negatives, one capture session each (consent limit 6);
- isolation is re-verified before every session; any failure stops the run.

High needs 100 distinct ports inside one 10 s detector window. The serial probe waits CONNECT_WAIT (0.2 s) on
every closed port, so 100 ports span ~20 s (2026-12-09 run: listener variant stopped at 60 ports near the
packet limit). The high scenario now uses virtual_lab.paced_connect_probe: closed ports, 20 attempts/s, at most
8 sockets in flight, ~5 s, worst case 80 packets/s. A calibrated PacketRateGuard on the session's capture
counter stops new attempts above 95 packets per 1 s window or on unreliable measurement; memory is re-checked
before every session.
Detector thresholds and lab limits are unchanged.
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

MEDIUM_PORTS = list(range(21001, 21061))          # 60 closed ports
HIGH_PORTS = list(range(22001, 22101))            # 100 closed ports
HIGH_RATE = 20                                    # paced attempts/s -> 100 ports in ~5 s
PPS_LIMIT = 100
PPS_ABORT = 95


class RateMonitor:
    """Polls the capture packet counter; records the peak packets in any ~1 s span."""

    def __init__(self, client):
        self.client, self.samples, self.stop_event = client, [], threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)

    def loop(self):
        while not self.stop_event.is_set():
            _, st, _ = self.client.call("GET", LIVE)
            self.samples.append((time.monotonic(), (st or {}).get("packets") or 0))
            time.sleep(0.2)

    def last_second(self):
        if len(self.samples) < 2:
            return 0
        t1, p1 = self.samples[-1]
        older = [s for s in self.samples if t1 - s[0] >= 1.0]
        t0, p0 = older[-1] if older else self.samples[0]
        return (p1 - p0) / max(t1 - t0, 1.0)

    def peak(self):
        best = 0.0
        for i, (t1, p1) in enumerate(self.samples):
            for t0, p0 in reversed(self.samples[:i]):
                if t1 - t0 >= 1.0:
                    best = max(best, (p1 - p0) / (t1 - t0))
                    break
        return round(best, 1)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.stop_event.set()
        self.thread.join(2)


def main(profile, results_path, hold_minutes):
    profile.mkdir(parents=True, exist_ok=False)
    out = {"kind": "portscan_lab_final_acceptance", "startedAt": now(), "resources": [resources(profile)],
           "limits": {"maxPorts": vl.MAX_PORTS, "maxSeconds": vl.MAX_SECONDS, "ppsLimit": PPS_LIMIT,
                      "ppsAbort": PPS_ABORT, "connectWait": vl.CONNECT_WAIT}, "scenarios": {}}
    with LabServer(profile) as server:
        serve = threading.Thread(target=server.serve_forever, daemon=True)
        serve.start()
        (profile / "ui-credentials.json").write_text(json.dumps(server.credentials), encoding="utf-8")
        try:
            run(server, profile, out)
        except Exception as exc:  # recorded, never hidden
            out["error"] = f"{type(exc).__name__}: {exc}"
            server.capture.stop("session_ended")
        finally:
            out["resources"].append(resources(profile))
            out["finishedAt"] = now()
            write(results_path, out, server)
        print("READY_FOR_UI", flush=True)
        server.stop_requested.wait(hold_minutes * 60)
        server.capture.stop("session_ended")
        server.model_runtime.close()
        server.shutdown()
        serve.join(2)
    print("SERVER_STOPPED", flush=True)


def run(server, profile, out):
    admin = Client()
    admin.login("admin", server.credentials["admin"])
    sc = out["scenarios"]

    _, live, _ = admin.call("POST", LIVE + "/adapters", {})
    lab = next((a for a in live["adapters"] if a["id"] == LAB_ADAPTER_ID), None)
    physical = [a["id"] for a in live["adapters"] if a["id"] != LAB_ADAPTER_ID and a["ready"]]
    out["labAdapter"] = lab
    out["physicalReadyAdapters"] = len(physical)
    if not lab or not lab["ready"]:
        raise RuntimeError("lab_adapter_not_ready")
    iso = vl.verify_isolation()
    out["isolation"] = [{"at": now(), "phase": "initial"} | iso]
    if not iso["passed"]:
        raise RuntimeError("isolation_failed")

    refusals = {}
    code, body, _ = admin.call("POST", LIVE + "/start", {"interface": LAB_ADAPTER_ID, "authorized": True})
    refusals["labAdapterWithoutLabConsent"] = {"status": code, "error": (body or {}).get("error")}
    if physical:
        code, body, _ = admin.call("POST", LIVE + "/consents", {
            "interface": physical[0], "purpose": LAB_PURPOSE, "durationMinutes": 5, "condition": None,
            "scope": "refusal check", "noRawPcap": True})
        refusals["labConsentOnPhysicalAdapter"] = {"status": code, "error": (body or {}).get("error")}
    code, body, _ = admin.call("POST", LIVE + "/consents", {
        "interface": LAB_ADAPTER_ID, "purpose": "portscan_lab", "durationMinutes": 5, "condition": None,
        "scope": "refusal check", "noRawPcap": True})
    refusals["physicalPurposeOnLabAdapter"] = {"status": code, "error": (body or {}).get("error")}
    out["refusals"] = refusals
    if any(r["status"] != 409 for r in refusals.values()):
        raise RuntimeError("safety_refusal_failed")

    code, consent, _ = admin.call("POST", LIVE + "/consents", {
        "interface": LAB_ADAPTER_ID, "purpose": LAB_PURPOSE, "durationMinutes": 30, "condition": None,
        "scope": "AgNobet PortScan final lab acceptance 127.77.0.0/24 (loopback only)", "noRawPcap": True})
    if code != 201:
        raise RuntimeError(f"consent_failed:{code}")
    token = consent.pop("token")
    out["consent"] = consent

    def session(name, traffic, *, wait_after=1.0):
        # Memory is re-checked right before every start (the server's /start reserve(96) checks it again).
        mem = snapshot(profile)
        if mem.ram < HOST_RESERVE + 96 * MIB or mem.commit < COMMIT_RESERVE + 96 * MIB:
            raise RuntimeError("memory_gate")
        iso = vl.verify_isolation()
        out["isolation"].append({"at": now(), "phase": name} | iso)
        if not iso["passed"]:
            raise RuntimeError("isolation_failed")
        rec = {"resourcesBefore": resources(profile)}
        code, body, _ = admin.call("POST", LIVE + "/start", {"interface": LAB_ADAPTER_ID, "consent": token})
        rec["start"] = {"status": code, "error": (body or {}).get("error") if code != 200 else None}
        if code != 200:
            sc[name] = rec
            raise RuntimeError(f"{name}_start_failed:{code}")
        running = wait_state(admin, {"running"}, 15)
        rec["stateWhenRunning"] = (running or {}).get("state")
        procs = dumpcap_processes()
        rec["dumpcap"] = [{"loopbackDevice": "\\Device\\NPF_Loopback" in (p.get("CommandLine") or ""),
                           "physicalDevice": "NPF_{" in (p.get("CommandLine") or ""),
                           "labFilter": "host 127.77.0.20 and src net 127.77.0.0/24" in (p.get("CommandLine") or ""),
                           "nullLinkType": "-y NULL" in (p.get("CommandLine") or "")} for p in procs]
        if not rec["dumpcap"] or any(d["physicalDevice"] or not d["loopbackDevice"] for d in rec["dumpcap"]):
            admin.call("POST", LIVE + "/stop", {})
            sc[name] = rec
            raise RuntimeError("dumpcap_not_lab_only")
        with RateMonitor(admin) as monitor:
            rec["traffic"] = traffic(rec, monitor)
            time.sleep(wait_after)
        rec["peakPacketsPerSecond"] = monitor.peak()
        _, mid, _ = admin.call("GET", LIVE)
        rec["whileRunning"] = slim(mid)
        rec["alertsBeforeStop"] = alerts(admin)
        code, _, _ = admin.call("POST", LIVE + "/stop", {})
        rec["stop"] = {"status": code}
        rec["afterStop"] = slim(wait_state(admin, {"stopped", "failed", "idle"}, 15))
        rec["dumpcapAfterStop"] = len(dumpcap_processes())
        rec["resourcesAfter"] = resources(profile)
        rec["alertsAfter"] = alerts(admin)
        rec["liveAlertsAfter"] = alerts(admin, "live")
        sc[name] = rec
        return rec

    def flush_at(at):
        time.sleep(max(0, at - time.time()))
        return vl.service_connections(TARGET, 18080, 1, spacing=0.5)

    with vl.LabTarget() as target:
        # Medium: 60 closed ports from 5 s into a window -> two consecutive windows with >= 20 ports each,
        # which must merge into one alert (dedup + cooldown).
        def medium(rec, monitor):
            boundary = wait_boundary() - 0.3
            time.sleep(max(0, boundary + 5 - time.time()))
            t0, s0 = now(), time.monotonic()
            probe = vl.tcp_connect_probe(TARGET, MEDIUM_PORTS, per_second=25, max_seconds=60)
            t1, s1 = now(), time.monotonic()
            flush = flush_at(boundary + 25.5)
            time.sleep(1.5)
            return {"windowBoundaryEpoch": boundary, "scanStartedAt": t0, "scanEndedAt": t1,
                    "scanSeconds": round(s1 - s0, 2), "probe": probe, "windowCloseConnection": flush,
                    "scenarioSeconds": round(time.monotonic() - s0, 1)}
        session("positive_medium", medium)

        # High: paced parallel TCP connect to 100 closed ports (no listeners), 20 attempts/s -> ~5 s inside one
        # window. Readiness evaluation: test_virtual_lab_paced_probe.py. Worst case 4 packets/attempt -> 80/s.
        def high(rec, monitor):
            # Measured-rate guard on this session's own capture counter; no calibrated measurement, no probe.
            guard = vl.PacketRateGuard(lambda: server.capture.packets)
            if not guard.calibrate(lambda: vl.service_connections(TARGET, 18080, 1, spacing=0.5)):
                raise RuntimeError(f"rate_guard_{guard.reason}")
            boundary = wait_boundary() - 0.3
            time.sleep(max(0, boundary + 0.3 - time.time()))
            t0, s0 = now(), time.monotonic()
            probe = vl.paced_connect_probe(TARGET, HIGH_PORTS, guard=guard, per_second=HIGH_RATE, max_seconds=9)
            t1, s1 = now(), time.monotonic()
            flush = flush_at(boundary + 15.5)
            time.sleep(1.5)
            probe.pop("attemptOffsets", None)
            return {"windowBoundaryEpoch": boundary, "scanStartedAt": t0, "scanEndedAt": t1,
                    "scanSeconds": round(s1 - s0, 2), "probe": probe, "windowCloseConnection": flush,
                    "scenarioSeconds": round(time.monotonic() - s0, 1)}
        session("positive_high", high)

        session("negative_n1_single_service",
                lambda rec, m: {"startedAt": now()} | vl.service_connections(TARGET, 18080, 1, spacing=0.5) | {"endedAt": now()})
        session("negative_n2_slow_ports",
                lambda rec, m: {"startedAt": now()} | vl.slow_ports(TARGET, [18022, 18080, 18443, 21001, 21002], spacing=3.0)
                | {"endedAt": now()})
        session("negative_n3_repeated_service",
                lambda rec, m: {"startedAt": now()} | vl.service_connections(TARGET, 18443, 10, spacing=1.5) | {"endedAt": now()})
        out["targetAccepted"] = target.accepted

    out["ids"] = admin.call("GET", API + "/windows/ids")[1]
    out["alerts"] = {src: alerts(admin, src) for src in ("lab_live", "live", "offline_replay")}
    incidents = admin.call("GET", API + "/incidents")[1]
    items = incidents.get("items", incidents) if isinstance(incidents, dict) else incidents
    out["incidents"] = []
    out["incidentsTotal"] = len(items or [])
    for inc in items or []:
        # Only lab incidents: the profile also holds synthetic seed incidents whose example addresses the
        # redaction guard in write() rightly refuses (the 2026-12-09 run lost its results file this way).
        if inc.get("origin") != "lab_live":
            continue
        inc_id = inc.get("id")
        out["incidents"].append({"summary": inc,
                                 "detail": admin.call("GET", f"{API}/incidents/{inc_id}")[1],
                                 "evidence": admin.call("GET", f"{API}/incidents/{inc_id}/evidence")[1]})
    out["dumpcapAtEnd"] = len(dumpcap_processes())


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3]) if len(sys.argv) > 3 else 45)
