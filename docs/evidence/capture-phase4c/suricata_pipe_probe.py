"""Research only: can the pinned Suricata read a PCAP from a Windows named pipe (no PCAP file on disk)?
Uses the verified lab fixture, the pinned offline profile, no network interface and no WSL."""
import _winapi, hashlib, json, subprocess, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import native_suricata as ns, ids_engines as ie
out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as t:
    data = ie.fixture_pcap(Path(t)).read_bytes()   # held in memory; the temp copy is removed with the dir
assert hashlib.sha256(data).hexdigest() == ie.FIXTURE_SHA256
name = chr(92) * 2 + "." + chr(92) + "pipe" + chr(92) + "agnobet-probe-" + hashlib.sha256(str(time.time()).encode()).hexdigest()[:8]
served = {"connects": 0}
def serve():
    for _ in range(4):  # Suricata may open the path more than once (stat + open)
        h = _winapi.CreateNamedPipe(name, 0x00000002, 0, 4, 1 << 20, 1 << 20, 0, _winapi.NULL)
        try:
            _winapi.ConnectNamedPipe(h, _winapi.NULL)
            served["connects"] += 1
            try:
                _winapi.WriteFile(h, data)
            except OSError:
                pass
        except OSError:
            pass
        finally:
            _winapi.CloseHandle(h)
th = threading.Thread(target=serve, daemon=True); th.start(); time.sleep(0.3)
exe = ns.locate(); ns.verify(exe); ns.verify_profile(ns.PROFILE_DIR, ns.RULES_FILE)
cmd = ns.command(exe, Path(name), out, ns.PROFILE_DIR, ns.RULES_FILE)
assert not set(cmd) & ns.LIVE_FLAGS
r = subprocess.run(cmd, cwd=ns.PROFILE_DIR, env=ns.engine_env(), stdin=subprocess.DEVNULL, capture_output=True,
                   text=True, timeout=60, creationflags=0x08000000)
eve = out / "eve.json"
lines = eve.read_text(encoding="utf-8").splitlines() if eve.is_file() else []
print(json.dumps({"exit_code": r.returncode, "pipe_connects": served["connects"], "eve_records": len(lines),
                  "event_types": sorted({json.loads(l).get("event_type") for l in lines}),
                  "stderr_tail": [l[-160:] for l in (r.stdout + r.stderr).splitlines()[-4:]]}, indent=1))
