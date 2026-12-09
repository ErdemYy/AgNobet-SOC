"""Real-engine `suricata -T --init-errors-fatal` matrix for Faz 2B (writes only to a temp log dir)."""
import subprocess, sys, tempfile
from pathlib import Path
sys.path[:0] = [r"%USERPROFILE%\Documents\AgNobet\deploy\professional-live", r"%USERPROFILE%\Documents\AgNobet\deploy\professor-demo"]
import native_suricata as ns
exe = ns.locate(); P = ns.PROFILE_DIR; D = ns.REPO_ROOT / "sensors" / "suricata"
scratch = Path(sys.argv[1])
msi = (scratch / "msi-event-rules.rules"); noics = (scratch / "msi-event-rules-noics.rules")
cases = [
    ("A Windows profile + fixture rule", ["-c", P / ns.PROFILE_FILE], ns.RULES_FILE, P),
    ("B Windows profile + 27 variable-coverage rules", ["-c", P / ns.PROFILE_FILE], P / "validation" / "vars-coverage.rules", P),
    ("C Windows profile + 410 MSI event rules", ["-c", P / ns.PROFILE_FILE], msi, P),
    ("C2 Windows profile + 392 MSI event rules without dnp3/modbus/enip", ["-c", P / ns.PROFILE_FILE], noics, P),
    ("D Windows profile, cwd outside profile dir", ["-c", P / ns.PROFILE_FILE], P / "validation" / "vars-coverage.rules", scratch),
    ("E Docker profile (stock + --include override, read-only) + coverage rules",
     ["-c", exe.parent / "suricata.yaml", "--include", D / "agnobet-overrides.yaml"], P / "validation" / "vars-coverage.rules", P),
]
for name, head, rules, cwd in cases:
    with tempfile.TemporaryDirectory() as logs:
        out = subprocess.run([str(exe), *map(str, head), "-S", str(rules), "-T", "--init-errors-fatal", "-l", logs],
                             cwd=cwd, env=ns.engine_env(), capture_output=True, timeout=120)
    lines = (out.stdout + out.stderr).decode("utf-8", "replace").splitlines()
    msgs = [l for l in lines if l.startswith(("E: ", "W: "))]
    ok = any("successfully loaded" in l for l in lines)
    print(f"== {name}\n   exit={out.returncode} loaded={ok} E={sum(m.startswith('E') for m in msgs)} W={sum(m.startswith('W') for m in msgs)}")
    for m in msgs[:6]:
        print("   " + m[:170])
