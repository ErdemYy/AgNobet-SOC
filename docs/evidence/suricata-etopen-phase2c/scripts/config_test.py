"""Real-engine config test of an ET Open pack under the unchanged 512 MiB Job Object; reports peak memory and rule counts."""
import ctypes, json, re, subprocess, sys, tempfile, time
from ctypes import wintypes
from pathlib import Path
sys.path[:0] = [r"%USERPROFILE%\Documents\AgNobet\deploy\professional-live", r"%USERPROFILE%\Documents\AgNobet\deploy\professor-demo"]
import native_suricata as ns, windows_job
class PMC(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in (
        "PeakWorkingSetSize", "WorkingSetSize", "a", "b", "c", "d", "PagefileUsage", "PeakPagefileUsage")]
rules, fatal = Path(sys.argv[1]), sys.argv[2] == "fatal"
exe = ns.locate(); ns.verify(exe); ns.verify_profile()   # pinned engine + unchanged pinned profile
with tempfile.TemporaryDirectory() as logs:
    cmd = [str(exe), "-c", str(ns.PROFILE_DIR / ns.PROFILE_FILE), "-S", str(rules), "-T", "-l", logs] + (["--init-errors-fatal"] if fatal else [])
    job = windows_job.create(ns.JOB_MEMORY_MIB)
    t0 = time.perf_counter()
    p = subprocess.Popen(cmd, cwd=ns.PROFILE_DIR, env=ns.engine_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=ns.CREATE_NO_WINDOW)
    windows_job.assign(job, int(p._handle))
    try: out = p.communicate(timeout=600)[0].decode("utf-8", "replace")
    except subprocess.TimeoutExpired: p.kill(); out = p.communicate()[0].decode("utf-8", "replace") + "\nTIMEOUT"
    dur = time.perf_counter() - t0
    c = PMC(); c.cb = ctypes.sizeof(c); ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(int(p._handle)), ctypes.byref(c), c.cb)
    windows_job.API.CloseHandle(job)
    englog = (Path(logs) / 'suricata.log').read_text(encoding='utf-8', errors='replace') if (Path(logs) / 'suricata.log').exists() else ''
lines = out.splitlines() + englog.splitlines()
summary = {"rules_file": rules.name, "fatal": fatal, "exit_code": p.returncode, "exit_hex": f"{p.returncode & 0xffffffff:#x}", "seconds": round(dur, 2),
           "peak_working_set_mib": round(c.PeakWorkingSetSize / 2**20, 1), "peak_commit_mib": round(c.PeakPagefileUsage / 2**20, 1),
           "loaded": any("successfully loaded" in l for l in lines),
           "rule_stats": [l for l in lines if re.search(r"rules? (successfully loaded|failed|skipped)|signatures processed|rule files processed", l)],
           "errors": sum(l.startswith("E: ") for l in lines), "warnings": sum(l.startswith("W: ") for l in lines)}
print(json.dumps(summary, indent=1))
Path(sys.argv[3]).write_text(out + "\n==== suricata.log\n" + englog, encoding="utf-8")
