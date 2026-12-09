"""Verify a clean extraction of a Windows delivery ZIP against its manifest and the source tree.

Run with the repository venv:  python -I verify_clean_install.py <zip> <clean-install-dir>
The ZIP must already be extracted (independently, e.g. PowerShell Expand-Archive) into <clean-install-dir>.
Prints one JSON object; never prints file contents.
"""
import filecmp
import hashlib
import json
import subprocess
import sys
from pathlib import Path

zip_path, root = Path(sys.argv[1]), Path(sys.argv[2])
repo = Path(__file__).resolve().parents[3]
source = repo / "deploy" / "professional-live"
out = {"zip": str(zip_path), "zipSha256": hashlib.sha256(zip_path.read_bytes()).hexdigest(),
       "zipBytes": zip_path.stat().st_size}

manifest = json.loads((root / "WINDOWS_LIVE_MANIFEST.json").read_text(encoding="utf-8"))
files = [p for p in root.rglob("*") if p.is_file()]
out["manifestEntries"] = len(manifest)
out["filesOnDisk"] = len(files)
out["hashMismatches"] = [k for k, v in manifest.items() if hashlib.sha256((root / k).read_bytes()).hexdigest() != v]
out["unlistedFiles"] = sorted({p.relative_to(root).as_posix() for p in files} - set(manifest) - {"WINDOWS_LIVE_MANIFEST.json"})

routes = next(root.glob("app/web/apps/web/.next-*/routes-manifest.json"))
out["apiRewrites"] = [r["destination"] for r in json.loads(routes.read_text(encoding="utf-8"))["rewrites"]["afterFiles"]]
out["fontLicenses"] = sorted(p.name for p in root.glob("app/web/apps/web/public/licenses/fonts/*"))

app = root / "app"
py = sorted(p.name for p in app.glob("*.py"))
out["pythonModules"] = py
out["sourceMismatch"] = [n for n in py if not filecmp.cmp(
    app / n, (repo / "deploy" / "professor-demo" / n) if n == "windows_budget.py" else source / n, shallow=False)]
risky = ("virtual_lab", ".env", ".pem", ".key", ".pyc", "soc-state", "audit-log", "qa-", "live-alerts",
         "model-evidence", "launch.lock", "consents")
out["forbiddenFiles"] = [p.relative_to(root).as_posix() for p in files
                         if any(p.name.lower().startswith(r) or p.name.lower().endswith(r) for r in risky)]
# AğNöbet's own tests must not ship (third-party packages keep their upstream conftest.py files).
out["appTestFiles"] = sorted(p.name for p in app.glob("*.py") if p.name.startswith("test_") or p.name == "conftest.py")
out["thirdPartyConftest"] = sorted(p.relative_to(root).as_posix() for p in (app / "python" / "packages").rglob("conftest.py"))

probe = r"""
import sys, os, json
app = sys.argv[1]; os.chdir(app); sys.path.insert(0, app)
import launch, server, model_worker, live_ids, live_alerts, live_measurement, live_validation, showcase
import soc_engine, model_lab, model_runtime, windows_budget, numpy, lightgbm, scipy
root = os.path.dirname(app).lower()
outside = sorted({m.__file__ for m in list(sys.modules.values())
                  if getattr(m, "__file__", None) and not m.__file__.lower().startswith(root)})
print(json.dumps({"python": sys.version.split()[0], "modulesLoaded": len(sys.modules), "modulesOutsideInstall": outside,
                  "sysPathOutside": [p for p in sys.path if p and not p.lower().startswith(root)],
                  "hostReserveMiB": windows_budget.HOST_RESERVE >> 20, "commitReserveMiB": windows_budget.COMMIT_RESERVE >> 20,
                  "workerMemoryMiB": model_runtime.MEMORY_MIB,
                  "liveAlertDetectors": [k for k, v in live_ids.DETECTORS.items() if v["liveAlert"]],
                  "corruptPreservation": hasattr(soc_engine.LocalSocStore, "_preserve_unreadable")}))
"""
env = {k: v for k, v in __import__("os").environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
result = subprocess.run([str(app / "python" / "python.exe"), "-B", "-c", probe, str(app)],
                        capture_output=True, text=True, env=env, cwd=str(app), timeout=300)
out["embeddedImport"] = json.loads(result.stdout) if result.returncode == 0 else {"error": result.stderr[-800:]}
print(json.dumps(out, indent=2))
