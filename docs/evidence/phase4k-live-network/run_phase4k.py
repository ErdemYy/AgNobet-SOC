"""Phase 4K acceptance: Live Network Studio on the isolated loopback lab only.

Usage (from deploy/professional-live, PYTHONPATH=../professor-demo):
    python ../../docs/evidence/phase4k-live-network/run_phase4k.py <profile-dir (new)> <results.json> <control-dir>

The SOC API runs in-process on 127.0.0.1:47632 with a NEW profile. Test credentials are written only to
<profile-dir>/ui-credentials.json (never printed). Never: a physical capture, a network authorization for a real
network, scanning, attack traffic, raw PCAP. The only traffic is benign: lab client 127.77.0.10 -> lab service
127.77.0.20:18080 (one port, a few HTTP/1.0 requests). Physical adapters appear only in refused requests; their
identifiers, names and network facts are never recorded.

UI phase (driven by phase4k_ui.cjs through files in <control-dir>):
    api-done   -> written here after the API checks; UI takes idle and recorded-demo screenshots
    go-lab     -> written by the UI script; a lab session with benign traffic starts here
    lab-ready  -> written here; UI takes the isolated-lab screenshots
    ui-done    -> written by the UI script; capture stops, the server shuts down and cleanup is verified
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

import live_network
from capture import LAB_ADAPTER_ID, LAB_PURPOSE, OPTIONS, POWERSHELL
from server import API_PORT, LabServer, WEB_ORIGIN
from windows_budget import snapshot
import virtual_lab as vl

API = "/api/v1"
TARGET = "127.77.0.20"
SERVICE_PORT = 18080


def now():
    return datetime.now(UTC).isoformat()


class Client:
    def __init__(self):
        self.cookie = self.csrf = None

    def headers(self):
        h = {"Host": f"127.0.0.1:{API_PORT}", "Origin": WEB_ORIGIN, "Accept": "application/json"}
        if self.cookie:
            h["Cookie"] = self.cookie
        if self.csrf:
            h["X-CSRF-Token"] = self.csrf
        return h

    def call(self, method, path, body=None, *, csrf=True, origin=True):
        conn = http.client.HTTPConnection("127.0.0.1", API_PORT, timeout=30)
        headers = self.headers()
        if not csrf:
            headers.pop("X-CSRF-Token", None)
        if not origin:
            headers["Origin"] = "http://evil.example"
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

    def sse(self, seconds, max_events=6):
        """Read the SSE stream for at most `seconds`; return event names and parsed snapshot summaries."""
        conn = http.client.HTTPConnection("127.0.0.1", API_PORT, timeout=seconds + 5)
        headers = self.headers() | {"Accept": "text/event-stream"}
        conn.request("GET", API + "/live/stream", headers=headers)
        resp = conn.getresponse()
        out = {"status": resp.status, "contentType": resp.getheader("Content-Type"), "events": []}
        if resp.status != 200:
            resp.read()
            conn.close()
            return out
        end = time.time() + seconds
        event, data = None, []
        while time.time() < end and len(out["events"]) < max_events:
            line = resp.fp.readline()
            if not line:
                break
            line = line.decode("utf-8").rstrip("\r\n")
            if line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].strip())
            elif line == "" and event:
                payload = json.loads("".join(data)) if data else None
                if event == "snapshot":
                    out["events"].append({"event": event, "mode": payload["mode"], "state": payload["session"]["state"],
                                          "packets": payload["session"]["packets"]})
                else:
                    out["events"].append({"event": event, "data": payload})
                    if event == "end":
                        break
                event, data = None, []
        conn.close()
        return out


def dumpcap_processes():
    raw = subprocess.check_output(
        [str(POWERSHELL), "-NoProfile", "-NonInteractive", "-Command",
         "@(Get-CimInstance Win32_Process -Filter \"Name='dumpcap.exe'\" | "
         "Select-Object ProcessId, CommandLine) | ConvertTo-Json -Compress"],
        stderr=subprocess.DEVNULL, timeout=20, **OPTIONS)
    text = raw.decode("utf-8", errors="replace").strip()
    rows = json.loads(text) if text else []
    rows = rows if isinstance(rows, list) else [rows]
    return [{"loopback": "\\Device\\NPF_Loopback" in (r.get("CommandLine") or ""),
             "physical": "NPF_{" in (r.get("CommandLine") or ""),
             "stdout": " -w -" in (r.get("CommandLine") or ""),
             # Loopback (NULL link type): 4-byte header + 114 bytes = the 128-byte Ethernet metadata snaplen.
             "snaplen": next((int(m) for m in re.findall(r" -s (\d+)", r.get("CommandLine") or "")), None)} for r in rows]


def wait_state(client, states, timeout):
    """Poll the session view; return the full snapshot once the state is reached (or the last one)."""
    end = time.time() + timeout
    while time.time() < end:
        _, body, _ = client.call("GET", API + "/live/session")
        if body and body["session"]["state"] in states:
            break
        time.sleep(0.25)
    return client.call("GET", API + "/live/snapshot")[1]


def summary(snap):
    if not snap:
        return None
    s = snap["session"]
    return {"mode": snap["mode"], "state": s["state"], "reason": s["reason"], "captureSource": s["captureSource"],
            "packets": s["packets"], "bytes": s["bytes"], "payloadRetention": s["payloadRetention"], "rawPcap": s["rawPcap"],
            "snaplenBytes": s["snaplenBytes"], "seriesPoints": len(snap["traffic"]["series"]),
            "seriesSample": snap["traffic"]["series"][-5:], "pps": snap["traffic"]["pps"], "bps": snap["traffic"]["bps"],
            "protocols": snap["protocols"], "connectionsActive": snap["connections"]["active"],
            "connectionSample": snap["connections"]["items"][:3], "connectionsRestricted": snap["connections"]["restricted"],
            "devices": {k: v for k, v in snap["devices"].items() if k != "items"} | {"items": len(snap["devices"].get("items") or [])},
            "pairs": snap["pairs"][:3], "events": snap["events"]["items"], "eventCounts": snap["events"]["counts"],
            "liveAlertDetectors": [d["id"] for d in snap["events"]["liveDetectors"] if d["liveAlert"]],
            "timeline": [{k: v for k, v in r.items() if k != "at"} for r in snap["timeline"]],
            "engines": snap["engines"], "authorization": snap["authorization"]}


class Traffic(threading.Thread):
    """Benign lab traffic: one HTTP/1.0 request every `spacing` seconds to one lab port, until stopped."""

    def __init__(self, spacing=0.5, limit_s=600):
        spacing = max(spacing, 0.5)  # the lab helper's own pacing floor
        super().__init__(daemon=True)
        self.spacing, self.limit_s, self.stop_flag, self.sent = spacing, limit_s, threading.Event(), 0

    def run(self):
        end = time.time() + self.limit_s
        while not self.stop_flag.is_set() and time.time() < end:
            r = vl.service_connections(TARGET, SERVICE_PORT, 1, spacing=0.5)
            self.sent += r["connections"]
            self.stop_flag.wait(self.spacing)


def main(profile, results_path, control):
    profile.mkdir(parents=True, exist_ok=False)
    control.mkdir(parents=True, exist_ok=True)
    out = {"kind": "phase4k_live_network_acceptance", "startedAt": now(), "physicalLiveAccepted": live_network.PHYSICAL_LIVE_ACCEPTED,
           "resources": [snapshot(profile)], "checks": {}}
    with LabServer(profile) as server:
        serve = threading.Thread(target=server.serve_forever, daemon=True)
        serve.start()
        (profile / "ui-credentials.json").write_text(json.dumps(server.credentials), encoding="utf-8")
        try:
            with vl.LabTarget() as target:
                run(server, out, control)
                out["targetAccepted"] = target.accepted
        except Exception as exc:  # recorded, never hidden
            out["error"] = f"{type(exc).__name__}: {exc}"
            server.capture.stop("session_ended")
        finally:
            out["dumpcapBeforeShutdown"] = dumpcap_processes()
            out["stateAtShutdown"] = server.capture.status().get("state") if hasattr(server.capture, "status") else None
            server.shutdown()          # stop the HTTP loop first, then server_close() must stop any capture
            serve.join(5)
            server.server_close()
            time.sleep(1.0)
            out["dumpcapAfterShutdown"] = dumpcap_processes()
            out["resources"].append(snapshot(profile))
            out["finishedAt"] = now()
            write(results_path, out, server)
    print("SERVER_STOPPED", flush=True)


def check(out, name, ok, detail):
    out["checks"][name] = {**detail, "status": "PASS" if ok else "FAIL"}
    if not ok:
        print(f"CHECK_FAIL {name}", flush=True)


def run(server, out, control):
    import os
    if os.environ.get("PHASE4K_UI_ONLY") == "1":
        # Non-elevated run: no discovery, no capture. Only the idle and recorded-demo UI is exercised.
        out["mode"] = "ui_only_not_elevated"
        (control / "api-done").write_text(now(), encoding="utf-8")
        print("API_DONE", flush=True)
        wait_file(control / "ui-done", 900)
        return
    admin, analyst = Client(), Client()
    admin.login("admin", server.credentials["admin"])
    analyst.login("analyst", server.credentials["analyst"])

    # 0. Idle: nothing runs at start-up, no adapter was discovered, the contract reports zeros.
    code, idle, _ = admin.call("GET", API + "/live/snapshot")
    check(out, "idle_no_autostart", code == 200 and idle["mode"] == "idle" and idle["session"]["state"] == "idle"
          and idle["adapters"] == [] and idle["traffic"]["series"] == [] and idle["authorization"]["autoStart"] is False
          and dumpcap_processes() == [], {"snapshot": summary(idle)})

    # 1. Explicit discovery only.
    code, body, _ = admin.call("POST", API + "/live/adapters/refresh", {})
    _, snap, _ = admin.call("GET", API + "/live/snapshot")
    lab = next((a for a in snap["adapters"] if a["id"] == LAB_ADAPTER_ID), None)
    physical = [a for a in snap["adapters"] if a["kind"] == "physical"]
    out["adapters"] = {"lab": lab, "physicalCount": len(physical),
                       "physical": [{"ready": a["ready"], "category": (a.get("network") or {}).get("category"),
                                     "decision": a["decision"]} for a in physical]}
    check(out, "refresh_explicit", code == 200 and lab is not None and lab["ready"], {"status": code})
    check(out, "physical_blocked_in_contract", all(not a["decision"]["allowed"]
          and "physical_live_not_accepted" in a["decision"]["reasons"] for a in physical) and snap["authorization"]["physicalLive"] == "BLOCKED",
          {"physicalCount": len(physical)})

    # 2. Physical refusals: no token is spent, no dumpcap starts. No authorization is created for a real network.
    refusals = {}
    if physical:
        pid = physical[0]["id"]
        before = dumpcap_processes()
        c, b, _ = admin.call("POST", API + "/live/session/start", {"interface": pid, "consent": "x" * 43})
        refusals["startPhysical"] = {"status": c, "error": (b or {}).get("error"), "reasons": (b or {}).get("reasons")}
        c, b, _ = admin.call("POST", API + "/windows/live/start", {"interface": pid, "authorized": True})
        refusals["legacyAuthorizedTrue"] = {"status": c, "error": (b or {}).get("error"), "reasons": (b or {}).get("reasons")}
        c, b, _ = admin.call("POST", API + "/windows/live/consents", {"interface": pid, "purpose": live_network.PHYSICAL_PURPOSE,
                             "durationMinutes": 5, "condition": None, "scope": "refusal check", "noRawPcap": True})
        refusals["physicalConsentWithoutAuthorization"] = {"status": c, "error": (b or {}).get("error")}
        c, b, _ = admin.call("POST", API + "/windows/live/consents", {"interface": pid, "purpose": LAB_PURPOSE,
                             "durationMinutes": 5, "condition": None, "scope": "refusal check", "noRawPcap": True})
        refusals["labConsentOnPhysical"] = {"status": c, "error": (b or {}).get("error")}
        c, b, _ = admin.call("POST", API + "/live/authorizations", {"interface": pid, "scopeKind": "own_home_network",
                             "scope": "refusal check", "ownerAttestation": False, "passiveOnly": True, "durationMinutes": 60})
        refusals["authorizationWithoutAttestation"] = {"status": c, "error": (b or {}).get("error")}
        c, b, _ = analyst.call("POST", API + "/live/session/start", {"interface": pid, "consent": "x" * 43})
        refusals["analystStart"] = {"status": c, "error": (b or {}).get("error")}
        c, b, _ = admin.call("POST", API + "/live/session/start", {"interface": pid, "consent": "x" * 43}, csrf=False)
        refusals["noCsrf"] = {"status": c, "error": (b or {}).get("error")}
        c, b, _ = admin.call("POST", API + "/live/session/start", {"interface": pid, "consent": "x" * 43}, origin=False)
        refusals["foreignOrigin"] = {"status": c, "error": (b or {}).get("error")}
        after = dumpcap_processes()
        out["refusals"] = refusals
        _, audit, _ = admin.call("GET", API + "/live/session")
        check(out, "physical_refused", refusals["startPhysical"]["status"] == 409 and refusals["startPhysical"]["error"] == "physical_live_blocked"
              and refusals["legacyAuthorizedTrue"]["status"] in (409, 422)
              and refusals["physicalConsentWithoutAuthorization"]["error"] == "network_authorization_required"
              and refusals["labConsentOnPhysical"]["status"] == 409
              and refusals["authorizationWithoutAttestation"]["error"] == "attestation_required"
              and refusals["analystStart"]["status"] == 403 and refusals["noCsrf"]["status"] == 403
              and refusals["foreignOrigin"]["status"] == 403 and before == [] and after == []
              and audit["session"]["state"] == "idle", {"dumpcapBefore": before, "dumpcapAfter": after})
    else:
        out["refusals"] = {"skipped": "no physical adapter listed"}

    # 3. Lab session 1: real loopback telemetry, SSE, role views, benign traffic raises no alert.
    iso = vl.verify_isolation()
    out["isolation"] = [{"at": now(), "phase": "lab1"} | iso]
    if not iso["passed"]:
        raise RuntimeError("isolation_failed")
    c, consent, _ = admin.call("POST", API + "/windows/live/consents", {"interface": LAB_ADAPTER_ID, "purpose": LAB_PURPOSE,
                                "durationMinutes": 30, "condition": None, "noRawPcap": True,
                                "scope": "Phase 4K isolated loopback lab 127.77.0.0/24, benign service requests only"})
    if c != 201:
        raise RuntimeError(f"lab_consent_failed:{c}")
    token = consent.pop("token")
    c, b, _ = admin.call("POST", API + "/live/session/start", {"interface": LAB_ADAPTER_ID, "consent": token})
    running = wait_state(admin, {"running"}, 15)
    procs = dumpcap_processes()
    traffic = Traffic(spacing=0.4, limit_s=60)
    traffic.start()
    time.sleep(8)
    stream = admin.sse(4, max_events=3)
    _, snap_admin, _ = admin.call("GET", API + "/live/snapshot")
    _, snap_analyst, _ = analyst.call("GET", API + "/live/snapshot")
    views = {p: admin.call("GET", API + p)[0] for p in live_network.LiveNetworkStudio.VIEWS}
    _, auth_list_analyst, _ = analyst.call("GET", API + "/live/authorizations")
    analyst_auth_status = analyst.call("GET", API + "/live/authorizations")[0]
    traffic.stop_flag.set()
    traffic.join(5)
    c_stop, _, _ = admin.call("POST", API + "/live/session/stop", {})
    stopped = wait_state(admin, {"stopped", "failed", "idle"}, 15)
    after_stop = dumpcap_processes()
    a, n = summary(snap_admin), summary(snap_analyst)
    out["lab1"] = {"start": c, "running": (running or {}).get("session", {}).get("state"), "dumpcap": procs,
                   "requestsSent": traffic.sent, "sse": stream, "admin": a, "analyst": n, "views": views,
                   "analystAuthorizationsStatus": analyst_auth_status, "stop": c_stop, "afterStop": summary(stopped),
                   "dumpcapAfterStop": after_stop}
    check(out, "lab_capture_loopback_only", c == 200 and len(procs) == 1 and procs[0]["loopback"] and not procs[0]["physical"]
          and procs[0]["stdout"] and procs[0]["snaplen"] == 118, {"dumpcap": procs})
    check(out, "lab_real_telemetry", a["mode"] == "isolated_lab" and a["captureSource"] == "lab_live" and a["packets"] > 0
          and a["seriesPoints"] > 0 and a["connectionsActive"] > 0 and any(p["protocol"] == "TCP" for p in a["protocols"])
          and a["payloadRetention"] == "none" and a["snaplenBytes"] == 128, {"packets": a["packets"], "seriesPoints": a["seriesPoints"]})
    check(out, "benign_no_alert", a["events"] == [] and a["liveAlertDetectors"] == ["portscan_behavior"], {"events": len(a["events"])})
    check(out, "sse_stream", stream["status"] == 200 and (stream["contentType"] or "").startswith("text/event-stream")
          and len(stream["events"]) >= 2 and all(e.get("mode") == "isolated_lab" for e in stream["events"]), {"events": len(stream["events"])})
    check(out, "role_views", n["devices"]["items"] == 0 and n["devices"]["restricted"] and n["connectionsRestricted"]
          and all("·" not in (x.get("source") or "") for x in n["connectionSample"]) and analyst_auth_status == 403
          and all(v == 200 for v in views.values()), {"views": views})
    check(out, "stop_cleanup", c_stop == 200 and (stopped or {}).get("session", {}).get("state") in ("stopped", "idle")
          and after_stop == [], {"dumpcapAfterStop": after_stop})

    # 4. Logout stops the capture (session-owner guard), no orphan dumpcap.
    c, consent2, _ = admin.call("POST", API + "/windows/live/consents", {"interface": LAB_ADAPTER_ID, "purpose": LAB_PURPOSE,
                                 "durationMinutes": 10, "condition": None, "noRawPcap": True, "scope": "Phase 4K logout cleanup check"})
    token2 = consent2.pop("token")
    # One session per user: the owner is the admin client itself; the analyst observes. Afterwards admin logs in again.
    c_start, _, _ = admin.call("POST", API + "/live/session/start", {"interface": LAB_ADAPTER_ID, "consent": token2})
    wait_state(analyst, {"running"}, 15)
    running_procs = dumpcap_processes()
    t0 = time.time()
    admin.call("POST", API + "/auth/logout", {})
    ended = wait_state(analyst, {"stopped", "failed", "idle"}, 10)
    elapsed = round(time.time() - t0, 2)
    time.sleep(0.5)
    after_logout = dumpcap_processes()
    out["logout"] = {"start": c_start, "dumpcapRunning": running_procs, "stoppedAfterSeconds": elapsed,
                     "state": summary(ended), "dumpcapAfterLogout": after_logout}
    admin = Client()
    admin.login("admin", server.credentials["admin"])
    check(out, "logout_stops_capture", c_start == 200 and len(running_procs) == 1 and (ended or {}).get("session", {}).get("reason") == "session_ended"
          and after_logout == [], {"seconds": elapsed})

    # 5. UI phase.
    (control / "api-done").write_text(now(), encoding="utf-8")
    print("API_DONE", flush=True)
    # The browser logs in as admin (one session per user, so this client's admin session ends) and starts the lab
    # session itself through the UI: Refresh -> lab adapter -> lab consent -> Start. Here only benign traffic is sent.
    wait_file(control / "go-lab", 900)
    iso = vl.verify_isolation()
    out["isolation"].append({"at": now(), "phase": "ui"} | iso)
    if not iso["passed"]:
        raise RuntimeError("isolation_failed")
    ui_running = wait_state(analyst, {"running"}, 15)
    ui_procs = dumpcap_processes()
    c_ui = (ui_running or {}).get("session", {}).get("state")
    check(out, "ui_started_lab_only", c_ui == "running" and (ui_running or {}).get("mode") == "isolated_lab"
          and len(ui_procs) == 1 and ui_procs[0]["loopback"] and not ui_procs[0]["physical"], {"dumpcap": ui_procs})
    ui_traffic = Traffic(spacing=0.35, limit_s=540)
    ui_traffic.start()
    time.sleep(20)
    (control / "lab-ready").write_text(now(), encoding="utf-8")
    print("LAB_READY", flush=True)
    wait_file(control / "ui-done", 540)
    ui_traffic.stop_flag.set()
    ui_traffic.join(5)
    # The UI logged in as analyst too (one session per user): log in again to observe the final state.
    analyst = Client()
    analyst.login("analyst", server.credentials["analyst"])
    _, last, _ = analyst.call("GET", API + "/live/snapshot")
    out["ui"] = {"state": c_ui, "requestsSent": ui_traffic.sent, "lastSnapshot": summary(last)}
    # Shutdown with the capture still running: server_close must stop it (checked in main()).
    out["shutdownWhileRunning"] = (last or {}).get("session", {}).get("state")


def wait_file(path, timeout):
    end = time.time() + timeout
    while time.time() < end and not path.exists():
        time.sleep(0.5)
    if not path.exists():
        raise RuntimeError(f"timeout_waiting_{path.name}")


def write(path, out, server):
    text = json.dumps(out, indent=2, ensure_ascii=False, default=str)
    if re.search(r"\{?[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-", text):
        raise RuntimeError("guid_in_results")
    for ip in re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", text):
        if not (ip.startswith("127.77.0.") or ip in ("0.0.0.0", "127.0.0.0", "127.0.0.1")):
            raise RuntimeError("non_lab_ip_in_results")
    if re.search(r"(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}", text, re.I):
        raise RuntimeError("mac_in_results")
    if any(secret in text for secret in server.credentials.values()):
        raise RuntimeError("credential_in_results")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():  # never overwrite earlier evidence
        path = path.with_name(f"{path.stem}-{datetime.now(UTC).strftime('%Y%m%dT%H%M%S')}{path.suffix}")
    with path.open("x", encoding="utf-8") as fh:
        fh.write(text)
    print(f"RESULTS {path.name}", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
