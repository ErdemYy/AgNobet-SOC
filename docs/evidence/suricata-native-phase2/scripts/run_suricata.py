"""Run native Windows Suricata 8.0.8 offline on the deterministic AgNobet lab fixture PCAP."""
import hashlib, json, os, subprocess, sys, time, shutil
from pathlib import Path
import ctypes
from ctypes import wintypes

class PMC(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
        (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
        "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]

class MSX(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD)] + [
        (n, ctypes.c_ulonglong) for n in ("total", "avail", "tpf", "apf", "tv", "av", "aev")]

def avail():
    m = MSX(); m.dwLength = ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.avail

def peak(handle):
    c = PMC(); c.cb = ctypes.sizeof(c)
    ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(int(handle)), ctypes.byref(c), c.cb)
    return c.PeakWorkingSetSize, c.PeakPagefileUsage
from agnobet_ingest.fixture import write_fixture

REPO = Path(r"%USERPROFILE%\Documents\AgNobet")
EXE = Path(r"C:\Program Files\Suricata\suricata.exe")
base = Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / "suricata-phase2" / "runs" / sys.argv[1]
if base.exists():
    raise SystemExit(f"refusing to reuse {base}")
(inp := base / "input").mkdir(parents=True); (out := base / "suricata").mkdir()
pcap = inp / "capture.pcap"; write_fixture(pcap)
sha = hashlib.sha256(pcap.read_bytes()).hexdigest()
assert sha == "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c", sha
conf = REPO / "sensors" / "suricata"
override = Path(os.environ.get("AGNOBET_OVERRIDE") or conf / "agnobet-overrides.yaml")
cmd = [str(EXE), "-c", str(EXE.parent / "suricata.yaml"), "--include", str(override),
       "-S", str(conf / "rules" / "agnobet-fixture.rules"), "--init-errors-fatal", "--runmode", "single",
       "-r", str(pcap), "-l", str(out)]
env = dict(os.environ, PATH=r"C:\Windows\System32\Npcap;" + os.environ["PATH"])
vm0 = avail()
t0 = time.perf_counter()
p = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=base,
                     creationflags=subprocess.CREATE_NO_WINDOW)
p.wait(); dur = time.perf_counter() - t0
pk_ws, pk_commit = peak(p._handle)
log = p.stdout.read().decode("utf-8", "replace")
(base / "suricata-stdout.log").write_text(log, encoding="utf-8")
files = {f.name: f.stat().st_size for f in out.iterdir()}
eve = out / "eve.json"
lines = [l for l in eve.read_bytes().splitlines() if l.strip()] if eve.exists() else []
alive = subprocess.run(["tasklist", "/FI", "IMAGENAME eq suricata.exe", "/NH"], capture_output=True, text=True).stdout.strip()
summary = {"run_dir": str(base), "pcap_sha256": sha, "cmd": cmd, "exit_code": p.returncode,
           "duration_s": round(dur, 3), "peak_working_set_mib": round(pk_ws / 2**20, 1), "peak_private_commit_mib": round(pk_commit / 2**20, 1),
           "host_available_before_gib": round(vm0 / 2**30, 2), "output_files": files,
           "output_bytes": sum(files.values()), "eve_records": len(lines),
           "suricata_processes_after_exit": alive}
(base / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(json.dumps(summary, indent=2)); print("---- log tail"); print("\n".join(log.splitlines()[-25:]))
