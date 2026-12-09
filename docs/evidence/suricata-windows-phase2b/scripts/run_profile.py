import ctypes, json, os, sys, time
from ctypes import wintypes
from pathlib import Path
sys.path[:0] = [r"%USERPROFILE%\Documents\AgNobet\deploy\professional-live",
                r"%USERPROFILE%\Documents\AgNobet\deploy\professor-demo"]
import native_suricata as ns
from agnobet_ingest.fixture import write_fixture

class MSX(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD)] + [
        (n, ctypes.c_ulonglong) for n in ("total", "avail", "tpf", "apf", "tv", "av", "aev")]
def avail():
    m = MSX(); m.dwLength = ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.avail

base = Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / "suricata-phase2b"
if base.exists(): raise SystemExit("refusing to reuse " + str(base))
(base / "input").mkdir(parents=True)
pcap = base / "input" / "capture.pcap"; write_fixture(pcap)
cfg = ns.check_config()
print("check_config:", json.dumps(cfg))
a0 = avail()
# sample peak working set of suricata.exe while analyze() runs
import threading, subprocess
peak = {"ws": 0}
stop = threading.Event()
def sampler():
    while not stop.is_set():
        out = subprocess.run(["powershell", "-NoProfile", "-Command",
            "(Get-Process suricata -ErrorAction SilentlyContinue | Measure-Object PeakWorkingSet64 -Maximum).Maximum"],
            capture_output=True, text=True).stdout.strip()
        if out: peak["ws"] = max(peak["ws"], int(out))
t = threading.Thread(target=sampler, daemon=True); t.start()
t0 = time.perf_counter()
run_dir = ns.analyze(pcap, base / "root" / "ids_runs", origin="lab_simulation", classification="lab_fixture",
                     display_name="agnobet-lab-fixture.pcap")
dur = time.perf_counter() - t0
stop.set(); t.join()
m = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
size = sum(f.stat().st_size for f in run_dir.rglob("*") if f.is_file())
summary = {"run_dir": str(run_dir), "wall_s": round(dur, 3), "engine": m["engines"]["suricata"], "config": m["config"],
           "sampled_peak_ws_mib": round(peak["ws"] / 2**20, 1), "host_avail_before_gib": round(a0 / 2**30, 2),
           "run_bytes": size, "files": sorted(str(f.relative_to(run_dir)) for f in run_dir.rglob("*") if f.is_file()),
           "console": (run_dir / "suricata-console.log").read_text(encoding="utf-8")}
(base / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(json.dumps(summary, indent=2))
