"""Offline fixture analysis with the experimental ET Open rule pack, under the unchanged 512 MiB Job Object and pinned profile."""
import collections, ctypes, hashlib, json, os, subprocess, sys, time
from ctypes import wintypes
from pathlib import Path
sys.path[:0] = [r"%USERPROFILE%\Documents\AgNobet\deploy\professional-live", r"%USERPROFILE%\Documents\AgNobet\deploy\professor-demo"]
import native_suricata as ns, windows_job
from agnobet_ingest.fixture import write_fixture
from agnobet_ingest import normalize
class PMC(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in (
        "PeakWorkingSetSize", "WorkingSetSize", "a", "b", "c", "d", "PagefileUsage", "PeakPagefileUsage")]
B = Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / "suricata-etopen" / "11352"
pack = B / "pack" / "etopen-experimental.rules"
combined = B / "pack" / "agnobet-fixture+etopen-experimental.rules"
combined.write_bytes(ns.RULES_FILE.read_bytes() + b"\n" + pack.read_bytes())
run = B / "runs" / sys.argv[1]
if run.exists(): raise SystemExit("refusing to reuse " + str(run))
(run / "suricata").mkdir(parents=True)
pcap = run / "capture.pcap"; write_fixture(pcap)
exe = ns.locate(); ident = ns.verify(exe)
ns.verify_profile()  # the pinned yaml/aux files are untouched; only -S differs
cmd = ns.command(exe, pcap, run / "suricata", rules=combined)
job = windows_job.create(ns.JOB_MEMORY_MIB); t0 = time.perf_counter()
with open(run / "suricata-console.log", "wb") as con:
    p = subprocess.Popen(cmd, cwd=ns.PROFILE_DIR, env=ns.engine_env(), stdin=subprocess.DEVNULL, stdout=con, stderr=subprocess.STDOUT,
                         creationflags=ns.CREATE_NO_WINDOW)
    windows_job.assign(job, int(p._handle))
    try: rc = p.wait(timeout=ns.TIMEOUT_S)
    except subprocess.TimeoutExpired: p.kill(); rc = p.wait(); print("TIMEOUT")
    c = PMC(); c.cb = ctypes.sizeof(c); ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(int(p._handle)), ctypes.byref(c), c.cb)
windows_job.API.CloseHandle(job); dur = time.perf_counter() - t0
errors, warnings = ns.engine_messages(run / "suricata-console.log")
eve = run / "suricata" / "eve.json"
recs = [json.loads(l) for l in eve.read_bytes().splitlines() if l.strip()] if eve.exists() else []
alerts = [r for r in recs if r["event_type"] == "alert"]
summary = {"cmd_flags": [a for a in cmd if a.startswith("-")], "exit_hex": f"{rc & 0xffffffff:#x}", "seconds": round(dur, 2),
           "peak_working_set_mib": round(c.PeakWorkingSetSize / 2**20, 1), "peak_commit_mib": round(c.PeakPagefileUsage / 2**20, 1),
           "errors": errors, "warnings": warnings, "unexpected_warnings": [w for w in warnings if w not in ns.BENIGN_WARNINGS],
           "combined_rules_sha256": hashlib.sha256(combined.read_bytes()).hexdigest(), "pcap_sha256": hashlib.sha256(pcap.read_bytes()).hexdigest(),
           "records": len(recs), "event_types": dict(collections.Counter(r["event_type"] for r in recs)),
           "alerts": [{"sid": a["alert"]["signature_id"], "msg": a["alert"]["signature"], "src": f'{a["src_ip"]}:{a.get("src_port")}',
                       "dst": f'{a["dest_ip"]}:{a.get("dest_port")}', "proto": a.get("app_proto")} for a in alerts]}
(run / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(json.dumps(summary, indent=2))
