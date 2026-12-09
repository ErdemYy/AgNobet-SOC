import ctypes, os, subprocess, sys, tempfile
from ctypes import wintypes
from pathlib import Path
sys.path[:0] = [r"%USERPROFILE%\Documents\AgNobet\deploy\professional-live", r"%USERPROFILE%\Documents\AgNobet\deploy\professor-demo"]
import native_suricata as ns
class PMC(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in (
        "PeakWorkingSetSize", "WorkingSetSize", "a", "b", "c", "d", "PagefileUsage", "PeakPagefileUsage")]
pcap = Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / "suricata-phase2b" / "input" / "capture.pcap"
for rules_name, rules in (("fixture", ns.RULES_FILE), ("vars-coverage", ns.PROFILE_DIR / "validation" / "vars-coverage.rules")):
    with tempfile.TemporaryDirectory() as out:
        cmd = ns.command(ns.locate(), pcap, out, rules=rules)
        p = subprocess.Popen(cmd, cwd=ns.PROFILE_DIR, env=ns.engine_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=ns.CREATE_NO_WINDOW)
        p.wait(); c = PMC(); c.cb = ctypes.sizeof(c)
        ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(int(p._handle)), ctypes.byref(c), c.cb)
        eve = Path(out) / "eve.json"
        n = sum(1 for l in eve.read_bytes().splitlines() if l.strip())
        alerts = eve.read_text().count('"event_type":"alert"')
        print(f"{rules_name}: exit={p.returncode} peak_ws={c.PeakWorkingSetSize/2**20:.1f} MiB peak_commit={c.PeakPagefileUsage/2**20:.1f} MiB eve={n} alerts={alerts}")
