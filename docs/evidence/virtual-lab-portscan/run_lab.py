"""AğNöbet isolated virtual PortScan lab: real loopback packets -> dumpcap -> portscan_behavior -> SOC.

Usage (from deploy/professional-live, PYTHONPATH=../professor-demo):
    python ../../docs/evidence/virtual-lab-portscan/run_lab.py <profile-dir> <results.json> [hold-minutes]

The SOC API runs in-process on 127.0.0.1:47632 with a fresh temporary profile. UI test credentials are
written only to <profile-dir>/ui-credentials.json (never printed). After the scenarios the server stays up
for the UI walkthrough until POST /api/v1/windows/shutdown or the hold time ends.

Safety: every scenario re-runs verify_isolation first and stops on failure; the only active traffic is
virtual_lab.py (lab scanner 127.77.0.10 -> lab target 127.77.0.20, TCP connect, bounded). No physical
adapter capture is ever started; physical adapters appear only in refused consent requests.
"""

import http.client
import json
import re
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

from capture import LAB_ADAPTER_ID, LAB_PURPOSE, OPTIONS, POWERSHELL
from server import API_PORT, LabServer, WEB_ORIGIN
from windows_budget import MIB, snapshot
import virtual_lab as vl

API = "/api/v1"
LIVE = API + "/windows/live"
TARGET = "127.77.0.20"


def now():
    return datetime.now(UTC).isoformat()


class Client:
    def __init__(self):
        self.cookie = self.csrf = None

    def call(self, method, path, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", API_PORT, timeout=30)
        headers = {"Host": f"127.0.0.1:{API_PORT}", "Origin": WEB_ORIGIN, "Accept": "application/json"}
        if self.cookie:
            headers["Cookie"] = self.cookie
        if self.csrf:
            headers["X-CSRF-Token"] = self.csrf
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        conn.request(method, path, body=data, headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        cookie = resp.getheader("Set-Cookie")
        conn.close()
        try:
            payload = json.loads(raw) if raw else None
        except ValueError:
            payload = None
        return resp.status, payload, cookie

    def login(self, username, password):
        status, payload, cookie = self.call("POST", API + "/auth/login", {"username": username, "password": password})
        if status != 200:
            raise RuntimeError(f"login_failed:{status}")
        self.cookie = cookie.split(";", 1)[0]
        self.csrf = payload["csrf_token"]


def dumpcap_processes():
    raw = subprocess.check_output(
        [str(POWERSHELL), "-NoProfile", "-NonInteractive", "-Command",
         "@(Get-CimInstance Win32_Process -Filter \"Name='dumpcap.exe'\" | "
         "Select-Object ProcessId, CommandLine) | ConvertTo-Json -Compress"],
        stderr=subprocess.DEVNULL, timeout=20, **OPTIONS)
    text = raw.decode("utf-8", errors="replace").strip()
    rows = json.loads(text) if text else []
    return rows if isinstance(rows, list) else [rows]


def resources(profile):
    s = snapshot(profile)
    return {"at": now(), "freeRamMiB": round(s.ram / MIB), "freeCommitMiB": round(s.commit / MIB)}


def slim(status):
    keep = ("state", "reason", "captureScope", "source", "selected", "packets", "bytes", "limitSeconds", "session",
            "protocols", "capacityTelemetry", "ddosShadow", "liveIds")
    return {k: status.get(k) for k in keep}


def wait_state(client, states, timeout):
    end = time.monotonic() + timeout
    status = None
    while time.monotonic() < end:
        _, status, _ = client.call("GET", LIVE)
        if status and status.get("state") in states:
            return status
        time.sleep(0.25)
    return status


def wait_boundary(offset=0.3):
    t = time.time()
    target = (int(t // 10) + 1) * 10 + offset
    if target - t < 1.5:
        target += 10
    time.sleep(target - time.time())
    return target


def main(profile, results_path, hold_minutes):
    profile.mkdir(parents=True, exist_ok=False)
    out = {"kind": "virtual_lab_validation", "startedAt": now(), "resources": [resources(profile)], "scenarios": {}}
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

    # Adapter discovery (lab adapter only is recorded; physical adapters are never stored).
    status, live, _ = admin.call("POST", LIVE + "/adapters", {})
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

    # Safety refusals (nothing is captured).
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
        "scope": "AgNobet isolated virtual PortScan lab 127.77.0.0/24 (loopback only)", "noRawPcap": True})
    if code != 201:
        raise RuntimeError(f"consent_failed:{code}")
    token = consent.pop("token")
    out["consent"] = consent

    def session(name, traffic, *, wait_after=1.0):
        iso = vl.verify_isolation()
        out["isolation"].append({"at": now(), "phase": name} | iso)
        if not iso["passed"]:
            raise RuntimeError("isolation_failed")
        rec = {"isolationRechecked": True, "resourcesBefore": resources(profile)}
        code, body, _ = admin.call("POST", LIVE + "/start", {"interface": LAB_ADAPTER_ID, "consent": token})
        rec["start"] = {"status": code, "error": (body or {}).get("error") if code != 200 else None}
        if code != 200:
            sc[name] = rec
            raise RuntimeError(f"{name}_start_failed:{code}")
        running = wait_state(admin, {"running"}, 15)
        rec["runningAt"] = now()
        procs = dumpcap_processes()
        rec["dumpcap"] = [{"loopbackDevice": "\\Device\\NPF_Loopback" in (p.get("CommandLine") or ""),
                           "physicalDevice": "NPF_{" in (p.get("CommandLine") or ""),
                           "labFilter": "host 127.77.0.20 and src net 127.77.0.0/24" in (p.get("CommandLine") or ""),
                           "nullLinkType": "-y NULL" in (p.get("CommandLine") or "")} for p in procs]
        rec["stateWhenRunning"] = (running or {}).get("state")
        rec["traffic"] = traffic(rec)
        time.sleep(wait_after)
        _, mid, _ = admin.call("GET", LIVE)
        rec["whileRunning"] = slim(mid)
        rec["packetsRecentSample"] = (mid or {}).get("packetsRecent", [])[:6]
        code, body, _ = admin.call("POST", LIVE + "/stop", {})
        rec["stop"] = {"status": code}
        final = wait_state(admin, {"stopped", "failed", "idle"}, 15)
        rec["afterStop"] = slim(final)
        rec["dumpcapAfterStop"] = len(dumpcap_processes())
        rec["resourcesAfter"] = resources(profile)
        rec["alertsAfter"] = alerts(admin)
        sc[name] = rec
        return rec

    with vl.LabTarget() as target:
        # 1. Capture validation: a few normal service connections.
        session("capture_validation",
                lambda rec: {"startedAt": now()} | vl.service_connections(TARGET, 18080, 3, spacing=0.5) | {"endedAt": now()})

        # 2. Positive: one aligned 100-port TCP connect probe; one later normal connection lets the window close live.
        def positive(rec):
            boundary = wait_boundary()
            t0 = now()
            probe = vl.tcp_connect_probe(TARGET, range(20001, 20101), per_second=25, max_seconds=60)
            t1 = now()
            time.sleep(max(0, boundary + 15.5 - time.time()))
            flush = vl.service_connections(TARGET, 18080, 1, spacing=0.5)
            time.sleep(1.5)
            live_alerts = alerts(admin)
            return {"windowBoundaryEpoch": boundary - 0.3, "scanStartedAt": t0, "scanEndedAt": t1, "probe": probe,
                    "windowCloseConnection": flush, "alertsBeforeStop": live_alerts}
        session("positive_portscan", positive)

        # 3. Negatives (separate sessions, small controls, not an FPR study).
        session("negative_n1_single_service",
                lambda rec: {"startedAt": now()} | vl.service_connections(TARGET, 18080, 1, spacing=0.5) | {"endedAt": now()})
        session("negative_n2_slow_ports",
                lambda rec: {"startedAt": now()} | vl.slow_ports(TARGET, [18022, 18080, 18443, 21001, 21002], spacing=3.0)
                | {"endedAt": now()})
        session("negative_n3_repeated_service",
                lambda rec: {"startedAt": now()} | vl.service_connections(TARGET, 18443, 10, spacing=1.5) | {"endedAt": now()})
        out["targetAccepted"] = target.accepted

    # SOC chain from the API.
    out["ids"] = admin.call("GET", API + "/windows/ids")[1]
    out["alerts"] = {src: alerts(admin, src) for src in ("lab_live", "live", "offline_replay")}
    incidents = admin.call("GET", API + "/incidents")[1]
    items = incidents.get("items", incidents) if isinstance(incidents, dict) else incidents
    out["incidents"] = []
    out["incidentsTotal"] = len(items or [])
    for inc in items or []:
        if "lab_live" not in json.dumps(inc) and "virtual lab" not in json.dumps(inc).lower():
            continue
        inc_id = inc.get("id")
        out["incidents"].append({"summary": inc,
                                 "detail": admin.call("GET", f"{API}/incidents/{inc_id}")[1],
                                 "evidence": admin.call("GET", f"{API}/incidents/{inc_id}/evidence")[1]})
    out["dumpcapAtEnd"] = len(dumpcap_processes())


def alerts(client, source="lab_live"):
    code, body, _ = client.call("GET", f"{API}/windows/ids/alerts?source={source}")
    return body if code == 200 else {"status": code}


def write(path, out, server):
    text = json.dumps(out, indent=2, ensure_ascii=False, default=str)
    # Nothing outside the lab may be written: no adapter GUIDs, no non-lab IPv4 addresses, no credentials.
    if re.search(r"\{[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-", text):
        raise RuntimeError("guid_in_results")
    for ip in re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", text):
        if not (ip.startswith("127.77.0.") or ip in ("0.0.0.0", "127.0.0.0", "127.0.0.1")):
            raise RuntimeError("non_lab_ip_in_results")
    if any(secret in text for secret in server.credentials.values()):
        raise RuntimeError("credential_in_results")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3]) if len(sys.argv) > 3 else 45)
