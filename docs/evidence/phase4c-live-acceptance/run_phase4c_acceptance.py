"""AğNöbet Phase 4C — real isolated loopback lab acceptance driver (approved by the person on 2026-12-12).

Run ELEVATED (the person approves the UAC prompt; Npcap AdminOnly=1):
    <repo>\\.venv\\Scripts\\python.exe run_phase4c_acceptance.py <results-dir>

Approved scope and limits (fail-closed: the first failed gate stops the run and goes to cleanup):
- BitLocker re-verified elevated (read-only manage-bde) and accepted through disk_encryption.accept_manage_bde_output;
- isolation measured; the attestation is written to the acceptance profile only if every fact passes;
- one dumpcap at a time, only on \\Device\\NPF_Loopback, filter inside 127.77.0.0/24 (two sequential sessions:
  A = source/permission tests without raw PCAP, B = spool session; each lab session is capped at 90 s by consent);
- raw PCAP only on C: (encryption gate), quota 256 MiB, snaplen 512, retention 1 h;
- PortScan: lab scanner 127.77.0.10 -> lab target 127.77.0.20, at most 100 distinct ports, at most 20 attempts/s,
  under a calibrated packet-rate guard;
- source/permission attestation written only if every real check passes;
- lab_live switches are turned on in THIS process only (no source change) for session B and turned off after;
- Suricata 8.0.8 (native) and Zeek 9.0.2 (WSL, its own 5.5 GiB gate) run only through the spool pipeline;
- at the end: capture stopped, switches off, WSL distribution terminated, remaining PCAP chunks securely deleted
  (ledger entry), server shut down. Nothing touches Docker, other projects or git.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import traceback
import uuid
import winreg
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
LIVE_DIR = REPO / "deploy" / "professional-live"
os.chdir(LIVE_DIR)
for p in (str(LIVE_DIR), str(REPO / "deploy" / "professor-demo"), str(REPO / "docs" / "evidence" / "virtual-lab-portscan")):
    if p not in sys.path:
        sys.path.insert(0, p)

import capture_pipeline as cp  # noqa: E402
import capture_service as cs  # noqa: E402
import disk_encryption as de  # noqa: E402
import ids_engines as ie  # noqa: E402
import native_suricata as ns  # noqa: E402
import soc_engine  # noqa: E402
import virtual_lab as vl  # noqa: E402
import wsl_zeek as wz  # noqa: E402
from capture import LAB_ADAPTER_ID, LAB_PURPOSE, OPTIONS, POWERSHELL  # noqa: E402
from server import LabServer  # noqa: E402
from windows_budget import MIB, snapshot  # noqa: E402
from run_lab import API, LIVE, TARGET, Client, alerts, dumpcap_processes, wait_boundary, wait_state  # noqa: E402

IDS = API + "/windows/ids"
GIB = 1024**3
SCAN_PORTS = list(range(22001, 22100)) + [18080]   # 100 distinct ports in total (99 closed + 1 lab service)
SCAN_RATE = 20                                     # attempts per second (approved maximum)
SPOOL = {"quotaMiB": 256, "snaplen": 512, "retentionHours": 1, "durationMinutes": 5}
WATCHDOG_S = 25 * 60
DRAIN_TIMEOUT_S = 8 * 60

OUT: dict = {"kind": "phase4c_live_lab_acceptance", "startedAt": None, "steps": [], "gates": {}, "limits": {
    "scanPorts": len(SCAN_PORTS), "scanAttemptsPerSecond": SCAN_RATE, "spool": SPOOL, "labSessionMaxSeconds": 90,
    "captureDevice": "\\Device\\NPF_Loopback", "labNetwork": "127.77.0.0/24"}}
RESULTS_DIR: Path
SERVER = None
SECRETS: list[str] = []


def now():
    return datetime.now(UTC).isoformat()


def log(step, **data):
    rec = {"at": now(), "step": step} | data
    OUT["steps"].append(rec)
    print(json.dumps(rec, ensure_ascii=False, default=str)[:600], flush=True)
    try:
        with (RESULTS_DIR / "progress.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(redact(json.dumps(rec, ensure_ascii=False, default=str)) + "\n")
    except Exception:  # noqa: BLE001 - progress is best effort; results.json is authoritative
        pass


def gate(name, passed, **details):
    OUT["gates"][name] = {"state": "PASS" if passed else "FAIL", **details}
    log(f"gate:{name}", state="PASS" if passed else "FAIL", **details)
    if not passed:
        raise RuntimeError(f"gate_failed:{name}")


def redact(text: str) -> str:
    text = re.sub(r"\{?[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}\}?",
                  lambda m: m.group(0) if not m.group(0).startswith("{") else "{redacted-guid}", text)
    text = re.sub(r"NPF_\{[^}]*\}", "NPF_{redacted}", text)

    def ip(m):
        v = m.group(0)
        return v if (v.startswith("127.") or v == "0.0.0.0") else "x.x.x.x"
    text = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", ip, text)
    for s in SECRETS:
        if s:
            text = text.replace(s, "<redacted-secret>")
    return text


def write_results():
    OUT["finishedAt"] = now()
    text = redact(json.dumps(OUT, indent=2, ensure_ascii=False, default=str))
    (RESULTS_DIR / "results.json").write_text(text, encoding="utf-8")


def ps(command, timeout=30):
    raw = subprocess.check_output([str(POWERSHELL), "-NoProfile", "-NonInteractive", "-Command", command],
                                  stderr=subprocess.DEVNULL, timeout=timeout, **OPTIONS)
    text = raw.decode("utf-8", errors="replace").strip()
    return json.loads(text) if text else None


def mem(profile):
    s = snapshot(profile)
    return {"at": now(), "availableMiB": round(s.ram / MIB), "commitFreeMiB": round(s.commit / MIB)}


def reg(path, name, view=0):
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0, winreg.KEY_READ | view) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def items(body):
    if isinstance(body, dict):
        for key in ("items", "signals", "incidents", "events", "entries", "results"):
            if isinstance(body.get(key), list):
                return body[key]
    return body if isinstance(body, list) else []


# ------------------------------------------------------------------ preflight (no capture)
def preflight(profile):
    gate("elevated_session", bool(ctypes.windll.shell32.IsUserAnAdmin()))
    npcap = {"AdminOnly": reg(r"SYSTEM\CurrentControlSet\Services\npcap\Parameters", "AdminOnly"),
             "LoopbackSupport": reg(r"SYSTEM\CurrentControlSet\Services\npcap\Parameters", "LoopbackSupport"),
             "WinPcapCompatible": reg(r"SYSTEM\CurrentControlSet\Services\npcap\Parameters", "WinPcapCompatible")}
    svc = ps("(Get-Service npcap).Status.ToString() | ConvertTo-Json")
    gate("npcap_admin_only", npcap == {"AdminOnly": 1, "LoopbackSupport": 1, "WinPcapCompatible": 0}
         and svc == "Running", registry=npcap, service=svc)

    others = dumpcap_processes()
    gate("no_other_capture_running", not others, dumpcapProcesses=len(others))
    gate("docker_not_running", not wz.docker_desktop_running())

    # BitLocker: elevated read-only probe, then the documented accept procedure on the real raw output.
    live = de.probe_readonly("C:")
    gate("bitlocker_elevated_probe", live["state"] == "PASS", reasons=live["reasons"])
    raw = subprocess.run(["manage-bde", "-status", "C:"], capture_output=True, text=True, timeout=30,
                         creationflags=subprocess.CREATE_NO_WINDOW)
    rec = de.accept_manage_bde_output((raw.stdout or "") + (raw.stderr or ""), "C:", profile / de.ATTESTATION_FILE)
    del raw
    gate("bitlocker_accept_record", rec["state"] == "PASS", reasons=rec["reasons"],
         expiresAt=datetime.fromtimestamp(rec["expires_at"], UTC).isoformat(),
         protectorTypes=rec["fields"].get("key_protector_types"))

    # Isolation: the virtual lab's own route proof plus the attestation facts; written only on PASS.
    iso = vl.verify_isolation()
    facts_raw = ps(r"""
$lab = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -like '127.77.*' -and $_.InterfaceIndex -ne 1 }).Count
$routes = @(Get-NetRoute -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.DestinationPrefix -like '127.*' } | ForEach-Object { $_.InterfaceAlias })
$fwd = @(Get-NetIPInterface -ErrorAction SilentlyContinue | Where-Object { $_.Forwarding -eq 'Enabled' }).Count
@{ lab = $lab; routes = $routes; fwd = $fwd } | ConvertTo-Json -Compress""")
    routes = facts_raw["routes"] if isinstance(facts_raw["routes"], list) else [facts_raw["routes"]]
    facts = {"routes_loopback_only": bool(routes) and all(str(r).startswith("Loopback") for r in routes),
             "lab_addresses_on_adapters": int(facts_raw["lab"]), "forwarding_interfaces": int(facts_raw["fwd"])}
    ok = iso["passed"] and facts == {"routes_loopback_only": True, "lab_addresses_on_adapters": 0,
                                     "forwarding_interfaces": 0}
    OUT["isolation"] = [{"at": now(), "phase": "preflight", "routeProof": iso, "facts": facts}]
    gate("lab_isolation_measured", ok, facts=facts)
    t = int(time.time())
    att = {"schema": "agnobet-lab-isolation-attestation-v1", "accepted_at": t, "expires_at": t + cs.ATTESTATION_TTL_S,
           **facts, "basis": "elevated read-only measurement by the Phase 4C acceptance driver",
           "is_capture_permission": False}
    (profile / cs.ISOLATION_FILE).write_text(json.dumps(att, indent=1), encoding="utf-8")
    log("isolation_attestation_written", file=cs.ISOLATION_FILE)

    m = mem(profile)
    OUT["memory"] = [m | {"phase": "preflight", "wslVm": "down"}]
    gate("memory_preflight", m["availableMiB"] * MIB >= wz.ZEEK_GATE, **m)
    gate("disk_free_C", snapshot(profile).disk >= SPOOL["quotaMiB"] * MIB + cp.DISK_FLOOR,
         freeGiB=round(snapshot(profile).disk / GIB, 1))

    sur, zk = ie.suricata_health(), ie.zeek_health()
    OUT["enginesBefore"] = {"suricata": {k: sur.get(k) for k in ("state", "reason", "expected_version",
                                                                    "binary_verified", "profile_verified")},
                            "zeek": {k: zk.get(k) for k in ("state", "reason", "expected_version", "installed",
                                                             "image_manifest_digest")}}
    gate("suricata_ready", sur.get("state") == "ready" and sur.get("expected_version") == "8.0.8")
    gate("zeek_ready", zk.get("state") == "ready" and zk.get("expected_version") == "9.0.2", reason=zk.get("reason"))
    gate("switches_off_at_start", ie.LAB_LIVE_PUBLISH_ENABLED is False and soc_engine.LAB_LIVE_RUNS_ENABLED is False)


# ------------------------------------------------------------------ session A: source + permission tests
class Control:
    """Non-lab loopback control traffic (127.0.0.1 <-> 127.0.0.1) that the lab capture must NOT see."""

    def __init__(self):
        self.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(32)
        self.port = self.srv.getsockname()[1]
        self.accepted = 0
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while True:
            try:
                c, _ = self.srv.accept()
            except OSError:
                return
            with c:
                self.accepted += 1
                try:
                    c.recv(64)
                    c.sendall(b"ok")
                except OSError:
                    pass

    def burst(self, n):
        done = 0
        for _ in range(n):
            with socket.create_connection(("127.0.0.1", self.port), timeout=2) as s:
                s.sendall(b"control")
                s.recv(8)
                done += 1
            time.sleep(0.05)
        return done

    def close(self):
        self.srv.close()


def dumpcap_shape(procs):
    return [{"loopbackDevice": "\\Device\\NPF_Loopback" in (p.get("CommandLine") or ""),
             "physicalDevice": "NPF_{" in (p.get("CommandLine") or ""),
             "labFilter": "src net 127.77.0.0/24 and dst net 127.77.0.0/24" in (p.get("CommandLine") or ""),
             "nullLinkType": "-y NULL" in (p.get("CommandLine") or ""),
             "snaplen": (re.search(r"-s (\d+)", p.get("CommandLine") or "") or [None, None])[1]} for p in procs]


def session_a(server, admin, analyst, profile, lab_token, physical):
    perms = {}

    def check(name, resp, status, error=None):
        code, body = resp[0], resp[1] or {}
        perms[name] = {"status": code, "error": body.get("error"), "expected": [status, error]}
        return code == status and (error is None or body.get("error") == error)

    rid = lambda: str(uuid.uuid4())  # noqa: E731
    results = [
        check("analystSpoolStartForbidden", analyst.call("POST", IDS + "/spool/start", {
            "interface": LAB_ADAPTER_ID, "consent": "x" * 32, "spoolConsent": "y" * 32, "requestId": rid()}), 403),
        check("analystSpoolConsentForbidden", analyst.call("POST", IDS + "/spool/consents", {}), 403),
        check("labAdapterWithoutLabConsent", admin.call("POST", LIVE + "/start",
                                                        {"interface": LAB_ADAPTER_ID, "authorized": True}), 409),
        check("physicalPurposeOnLabAdapter", admin.call("POST", LIVE + "/consents", {
            "interface": LAB_ADAPTER_ID, "purpose": "portscan_lab", "durationMinutes": 5, "condition": None,
            "scope": "refusal check", "noRawPcap": True}), 409),
        check("spoolStartWhileSwitchesOff", admin.call("POST", IDS + "/spool/start", {
            "interface": LAB_ADAPTER_ID, "consent": lab_token, "spoolConsent": "y" * 32, "requestId": rid()}),
            409, "lab_live_publish_blocked"),
    ]
    if physical:
        results.append(check("labConsentOnPhysicalAdapter", admin.call("POST", LIVE + "/consents", {
            "interface": physical[0], "purpose": LAB_PURPOSE, "durationMinutes": 5, "condition": None,
            "scope": "refusal check", "noRawPcap": True}), 409))
        results.append(check("spoolStartOnPhysicalAdapter", admin.call("POST", IDS + "/spool/start", {
            "interface": physical[0], "consent": "x" * 32, "spoolConsent": "y" * 32, "requestId": rid()}),
            409, "physical_capture_not_accepted"))
    OUT["permissionChecks"] = perms
    OUT["npcapNonAdminDenial"] = {"source": "user_supplied_terminal_2026-12-12",
                                  "result": "non-elevated dumpcap -i \\Device\\NPF_Loopback -L: admin-only helper denied",
                                  "registryAdminOnly": OUT["gates"]["npcap_admin_only"]["registry"]["AdminOnly"]}
    permissions_ok = all(results) and len(dumpcap_processes()) == 0
    log("permission_checks", passed=permissions_ok, checks=len(results))

    # Real capture session A (no raw PCAP): lab packets must be counted, non-lab loopback packets must not.
    ctrl = Control()
    sep = {}
    try:
        with vl.LabTarget() as target:
            code, body, _ = admin.call("POST", LIVE + "/start", {"interface": LAB_ADAPTER_ID, "consent": lab_token})
            sep["start"] = {"status": code, "error": (body or {}).get("error") if code != 200 else None}
            if code != 200:
                raise RuntimeError(f"session_a_start_failed:{code}")
            running = wait_state(admin, {"running"}, 15)
            sep["state"] = (running or {}).get("state")
            procs = dumpcap_processes()
            sep["dumpcap"] = dumpcap_shape(procs)
            time.sleep(2.0)
            p0 = server.capture.packets
            sep["controlConnections"] = ctrl.burst(25)
            time.sleep(2.0)
            p1 = server.capture.packets
            sep["labConnections"] = vl.service_connections(TARGET, 18080, 3, spacing=0.5)
            time.sleep(2.0)
            p2 = server.capture.packets
            sep["packets"] = {"baseline": p0, "afterControl": p1, "afterLab": p2}
            sep["targetAccepted"] = target.accepted
            code, _, _ = admin.call("POST", LIVE + "/stop", {})
            sep["stop"] = code
            sep["afterStop"] = (wait_state(admin, {"stopped", "failed", "idle"}, 15) or {}).get("state")
            sep["dumpcapAfterStop"] = len(dumpcap_processes())
    finally:
        ctrl.close()
    shape = sep.get("dumpcap") or []
    source_ok = (len(shape) == 1 and shape[0]["loopbackDevice"] and not shape[0]["physicalDevice"]
                 and shape[0]["labFilter"] and shape[0]["nullLinkType"]
                 and sep["packets"]["afterControl"] == sep["packets"]["baseline"]
                 and sep["packets"]["afterLab"] > sep["packets"]["afterControl"]
                 and sep["controlConnections"] == 25 and sep["targetAccepted"] >= 3 and sep["dumpcapAfterStop"] == 0)
    OUT["sourceSeparation"] = sep
    gate("source_separation_real", source_ok)
    gate("permissions_real", permissions_ok)
    t = int(time.time())
    att = {"schema": "agnobet-lab-source-tests-attestation-v1", "accepted_at": t, "expires_at": t + cs.ATTESTATION_TTL_S,
           "source_separation": "PASS", "permissions": "PASS",
           "basis": "real session A: lab packets counted, 25 non-lab loopback connections not captured, one dumpcap on "
                    "NPF_Loopback with lab filter; API refusals (RBAC, consent, physical, switches off); Npcap AdminOnly=1",
           "is_capture_permission": False}
    (profile / cs.SOURCE_TESTS_FILE).write_text(json.dumps(att, indent=1), encoding="utf-8")
    log("source_tests_attestation_written", file=cs.SOURCE_TESTS_FILE)


# ------------------------------------------------------------------ session B: spool + engines + SOC
def session_b(server, admin, profile, lab_token):
    ie.LAB_LIVE_PUBLISH_ENABLED = True
    soc_engine.LAB_LIVE_RUNS_ENABLED = True
    OUT["switches"] = [{"at": now(), "engine": True, "soc": True, "scope": "this process only"}]
    log("switches_on_in_process")

    iso = vl.verify_isolation()
    OUT["isolation"].append({"at": now(), "phase": "before_session_b", "routeProof": iso})
    gate("isolation_before_session_b", iso["passed"])
    _, health, _ = admin.call("GET", IDS + "/spool/health")
    OUT["spoolHealthBefore"] = health
    gate("publish_decision_status_view", (health or {}).get("publish", {}).get("decision", {}).get("allowed") is True,
         reasons=(health or {}).get("publish", {}).get("decision", {}).get("reasons"))

    code, consent, _ = admin.call("POST", IDS + "/spool/consents", {
        "interface": LAB_ADAPTER_ID, "durationMinutes": SPOOL["durationMinutes"],
        "scope": "AgNobet Phase 4C live lab acceptance, Npcap loopback 127.77.0.0/24 only",
        "rawPcapToDisk": True, "quotaMiB": SPOOL["quotaMiB"], "retentionHours": SPOOL["retentionHours"],
        "snaplen": SPOOL["snaplen"], "acknowledgement": cp.ACKNOWLEDGEMENT})
    gate("spool_consent_created", code == 201, status=code, error=(consent or {}).get("error"))
    spool_token = consent.pop("token")
    SECRETS.append(spool_token)
    OUT["spoolConsent"] = consent

    m = mem(profile)
    OUT["memory"].append(m | {"phase": "before_session_b", "wslVm": "down"})
    code, body, _ = admin.call("POST", IDS + "/spool/start", {"interface": LAB_ADAPTER_ID, "consent": lab_token,
                                                              "spoolConsent": spool_token,
                                                              "requestId": str(uuid.uuid4())})
    gate("spool_start", code == 200, status=code, error=(body or {}).get("error"), reasons=(body or {}).get("reasons"))
    OUT["spoolStart"] = {"session": (body or {}).get("session"), "capture": (body or {}).get("capture")}
    capture_started = time.monotonic()
    running = wait_state(admin, {"running"}, 15)
    shape = dumpcap_shape(dumpcap_processes())
    OUT["sessionBDumpcap"] = shape
    ok = (len(shape) == 1 and shape[0]["loopbackDevice"] and not shape[0]["physicalDevice"] and shape[0]["labFilter"]
          and shape[0]["snaplen"] == str(SPOOL["snaplen"]) and (running or {}).get("state") == "running")
    if not ok:
        admin.call("POST", IDS + "/spool/stop", {})
    gate("session_b_single_loopback_dumpcap", ok)

    traffic = {}
    with vl.LabTarget() as target:
        guard = vl.PacketRateGuard(lambda: server.capture.packets)
        calibrated = guard.calibrate(lambda: vl.service_connections(TARGET, 18080, 1, spacing=0.5))
        traffic["guardCalibrated"] = calibrated
        if not calibrated:
            admin.call("POST", IDS + "/spool/stop", {})
            gate("rate_guard_calibrated", False, reason=guard.reason)
        boundary = wait_boundary() - 0.3
        time.sleep(max(0, boundary + 0.3 - time.time()))
        t0 = time.monotonic()
        probe = vl.paced_connect_probe(TARGET, SCAN_PORTS, guard=guard, per_second=SCAN_RATE, max_seconds=9)
        probe.pop("attemptOffsets", None)
        traffic["portscan"] = probe | {"seconds": round(time.monotonic() - t0, 2), "windowBoundaryEpoch": boundary}
        traffic["guard"] = {"reason": guard.reason}
        time.sleep(max(0, boundary + 15.5 - time.time()))
        traffic["windowCloseConnection"] = vl.service_connections(TARGET, 18080, 1, spacing=0.5)
        time.sleep(2.0)
        traffic["targetAccepted"] = target.accepted
    OUT["traffic"] = traffic
    _, st, _ = admin.call("GET", LIVE)
    OUT["captureWhileRunning"] = {k: (st or {}).get(k) for k in ("state", "captureScope", "packets", "bytes",
                                                                  "limitSeconds", "rawSpool")}
    OUT["liveAlertsBeforeStop"] = alerts(admin, "lab_live")
    code, body, _ = admin.call("POST", IDS + "/spool/stop", {})
    OUT["captureSeconds"] = round(time.monotonic() - capture_started, 1)
    log("spool_stop", status=code, captureSeconds=OUT["captureSeconds"])
    gate("capture_within_5_minutes", OUT["captureSeconds"] <= 300)

    # Drain: seal -> Suricata + Zeek -> SOC publish -> finalize (server tick every 5 s).
    end = time.monotonic() + DRAIN_TIMEOUT_S
    samples, last = [], None
    while time.monotonic() < end:
        _, h, _ = admin.call("GET", IDS + "/spool/health")
        last = h or {}
        samples.append(mem(profile) | {"pipeline": (last.get("pipeline") or {}).get("state"),
                                       "queue": (last.get("pipeline") or {}).get("queue")})
        if (last.get("pipeline") or {}).get("state") == "finalized" and not last.get("armed"):
            break
        time.sleep(3)
    OUT["memory"] += [s | {"phase": "drain"} for s in samples]
    OUT["spoolHealthAfter"] = last
    OUT["minAvailableMiBDuringDrain"] = min(s["availableMiB"] for s in samples) if samples else None
    gate("spool_drained_and_finalized", (last.get("pipeline") or {}).get("state") == "finalized"
         and not last.get("armed"), tickError=last.get("tickError"))


# ------------------------------------------------------------------ verification of the chain
def verify_chain(admin, profile):
    runs = []
    for mf in sorted((profile / "lab_live_runs").glob("*/manifest.json")):
        m = json.loads(mf.read_text(encoding="utf-8"))
        run_dir = mf.parent
        eng = m.get("engines") or {}
        pub = m.get("lab_live_publish") or {}
        files = {}
        for f in sorted(run_dir.rglob("*")):
            if f.is_file():
                files[f.relative_to(run_dir).as_posix()] = {"bytes": f.stat().st_size, "sha256": sha256(f)}
        ips = set()
        for f in run_dir.rglob("*"):
            if f.is_file() and f.suffix in (".log", ".json") and f.stat().st_size < 32 * 1024**2:
                ips |= set(re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", f.read_text(encoding="utf-8", errors="replace")))
        foreign = sorted(ip for ip in ips if not ip.startswith("127.77.0.") and ip not in ("0.0.0.0",))
        runs.append({"runId": m.get("run_id"), "origin": m.get("origin"), "classification": m.get("classification"),
                     "pcapSha256": (m.get("pcap") or {}).get("sha256"),
                     "pcapBytes": (m.get("pcap") or {}).get("size_bytes"),
                     "status": m.get("status"), "ruleset": m.get("ruleset"),
                     "labLivePublish": {"chunkSha256": pub.get("chunk_sha256"),
                                        "decisionAllowed": (pub.get("decision") or {}).get("allowed")},
                     "engines": {k: {kk: v.get(kk) for kk in ("version", "status", "exit_code", "duration_s",
                                                               "error_code", "image_manifest_digest",
                                                               "memory_peak_bytes", "free_ram_before_vm",
                                                               "free_ram_vm_up", "free_ram_min_during_run",
                                                               "log_files", "binary_sha256", "platform")}
                                 for k, v in eng.items() if isinstance(v, dict)},
                     "ipAddressesInEngineOutput": sorted(ips), "nonLabAddresses": len(foreign),
                     "files": files, "manifestKeys": sorted(m)})
    OUT["runs"] = runs
    ledger = profile / "pcap-spool-ledger.jsonl"
    entries = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip()] \
        if ledger.exists() else []
    OUT["ledger"] = entries
    sealed = {e.get("sha256") for e in entries if e.get("event") == "sealed" and e.get("sha256")}
    hash_ok = bool(runs) and all(r["labLivePublish"]["chunkSha256"] and r["labLivePublish"]["chunkSha256"] in sealed
                                 and r["pcapSha256"] == r["labLivePublish"]["chunkSha256"]
                                 and r["labLivePublish"]["decisionAllowed"] is True for r in runs)
    pinned = all(r["engines"].get("suricata", {}).get("version") == "8.0.8" for r in runs)
    OUT["chain"] = {"runs": len(runs), "evidenceHashesMatchLedger": hash_ok, "suricataPinned": pinned,
                    "zeekSucceeded": all(r["engines"].get("zeek", {}).get("status") == "succeeded" for r in runs),
                    "engineOutputLabOnly": all(r["nonLabAddresses"] == 0 for r in runs)}

    q = "?origin=lab_live&limit=200&page_size=200"
    OUT["soc"] = {
        "signals": items(admin.call("GET", API + "/detections/signals" + q)[1]),
        "incidents": items(admin.call("GET", API + "/incidents" + q)[1]),
        "telemetryEvents": items(admin.call("GET", API + "/telemetry/events" + q)[1])[:50],
        "liveAlerts": alerts(admin, "lab_live"),
        "audit": [a for a in items(admin.call("GET", API + "/admin/audit?limit=200")[1])
                  if str(a.get("action", "")).startswith("capture.")],
    }
    for inc in OUT["soc"]["incidents"][:10]:
        iid = inc.get("id")
        inc["_evidence"] = admin.call("GET", f"{API}/incidents/{iid}/evidence")[1]
    log("chain_verified", **OUT["chain"], signals=len(OUT["soc"]["signals"]), incidents=len(OUT["soc"]["incidents"]))


# ------------------------------------------------------------------ cleanup (always)
def cleanup(server, profile):
    c = {}
    try:
        server.capture.stop("acceptance_finished")
    except Exception as exc:  # noqa: BLE001
        c["captureStopError"] = repr(exc)
    try:
        if server.spool.pipeline.state in ("capturing", "stopping"):
            server.spool._stop("acceptance_finished")
    except Exception as exc:  # noqa: BLE001
        c["spoolStopError"] = repr(exc)
    ie.LAB_LIVE_PUBLISH_ENABLED = False
    soc_engine.LAB_LIVE_RUNS_ENABLED = False
    OUT.setdefault("switches", []).append({"at": now(), "engine": False, "soc": False})
    try:
        wz.terminate()
        c["wslDistributionTerminated"] = True
    except Exception as exc:  # noqa: BLE001
        c["wslTerminateError"] = repr(exc)
    removed = []
    root = profile / "pcap-spool"
    if root.exists():
        for p in sorted(root.rglob("*.pcap")):
            if p.is_file() and not cp.is_reparse(p):
                digest = cp._sha256(p)
                cp.secure_delete(p)
                server.spool.pipeline.ledger.append({"event": "deletion", "reason": "acceptance_cleanup_within_retention_1h",
                                                     "sha256": digest, "session_id": server.spool.pipeline.session_id,
                                                     "at": cp._now()})
                removed.append({"file": p.relative_to(root).as_posix(), "sha256": digest})
    c["pcapRemovedAtCleanup"] = removed
    c["pcapRemaining"] = [p.relative_to(root).as_posix() for p in root.rglob("*.pcap")] if root.exists() else []
    c["dumpcapProcesses"] = len(dumpcap_processes())
    c["switchesOff"] = ie.LAB_LIVE_PUBLISH_ENABLED is False and soc_engine.LAB_LIVE_RUNS_ENABLED is False
    OUT["cleanup"] = c
    log("cleanup", **{k: v for k, v in c.items() if k != "pcapRemovedAtCleanup"}, removed=len(removed))


def main():
    global RESULTS_DIR, SERVER
    RESULTS_DIR = Path(sys.argv[1]).resolve()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    OUT["startedAt"] = now()
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    profile = Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / f"Phase4C-LiveAcceptance-{stamp}"
    profile.mkdir(parents=True, exist_ok=False)
    OUT["profile"] = str(profile).replace(os.environ.get("USERNAME", "\0"), "<user>")

    def watchdog():
        log("watchdog_fired", seconds=WATCHDOG_S)
        try:
            if SERVER is not None:
                cleanup(SERVER, profile)
        finally:
            OUT["error"] = "watchdog_timeout"
            write_results()
            os._exit(3)
    timer = threading.Timer(WATCHDOG_S, watchdog)
    timer.daemon = True
    timer.start()

    try:
        preflight(profile)
    except Exception as exc:  # noqa: BLE001 - recorded, never hidden
        OUT["error"] = f"{type(exc).__name__}: {exc}"
        write_results()
        return 1

    code = 0
    with LabServer(profile) as server:
        SERVER = server
        SECRETS.extend(server.credentials.values())
        serve = threading.Thread(target=server.serve_forever, daemon=True)
        serve.start()
        try:
            admin, analyst = Client(), Client()
            admin.login("admin", server.credentials["admin"])
            analyst.login("analyst", server.credentials["analyst"])
            _, live, _ = admin.call("POST", LIVE + "/adapters", {})
            adapters = (live or {}).get("adapters") or []
            lab = next((a for a in adapters if a["id"] == LAB_ADAPTER_ID), None)
            physical = [a["id"] for a in adapters if a["id"] != LAB_ADAPTER_ID and a.get("ready")]
            OUT["labAdapter"] = lab
            OUT["physicalReadyAdapters"] = len(physical)
            gate("lab_adapter_ready_elevated", bool(lab and lab.get("ready")))
            code_c, consent, _ = admin.call("POST", LIVE + "/consents", {
                "interface": LAB_ADAPTER_ID, "purpose": LAB_PURPOSE, "durationMinutes": 20, "condition": None,
                "scope": "AgNobet Phase 4C live lab acceptance 127.77.0.0/24 (loopback only)", "noRawPcap": True})
            gate("lab_capture_consent_created", code_c == 201, status=code_c)
            lab_token = consent.pop("token")
            SECRETS.append(lab_token)
            OUT["labConsent"] = consent
            session_a(server, admin, analyst, profile, lab_token, physical)
            session_b(server, admin, profile, lab_token)
            verify_chain(admin, profile)
        except Exception as exc:  # noqa: BLE001 - recorded, never hidden
            OUT["error"] = f"{type(exc).__name__}: {exc}"
            OUT["traceback"] = traceback.format_exc()[-2000:]
            code = 1
        finally:
            cleanup(server, profile)
            try:
                _, h, _ = admin.call("GET", IDS + "/spool/health")
                OUT["spoolHealthFinal"] = {"publish": (h or {}).get("publish"), "armed": (h or {}).get("armed"),
                                           "pipeline": ((h or {}).get("pipeline") or {}).get("state")}
            except Exception:  # noqa: BLE001
                pass
            OUT["memory"] = OUT.get("memory", []) + [mem(profile) | {"phase": "end"}]
            server.model_runtime.close()
            server.shutdown()
            serve.join(5)
    OUT["serverStopped"] = True
    timer.cancel()
    write_results()
    print("DONE", flush=True)
    return code


if __name__ == "__main__":
    try:
        rc = main()
    except Exception as exc:  # noqa: BLE001
        OUT["error"] = f"fatal {type(exc).__name__}: {exc}"
        OUT["traceback"] = traceback.format_exc()[-2000:]
        try:
            write_results()
        except Exception:  # noqa: BLE001
            pass
        rc = 2
    if os.environ.get("AGNOBET_ACCEPTANCE_PAUSE") == "1":
        input("Press Enter to close")
    sys.exit(rc)
