"""Phase 4I negative security checks, run against the PACKAGED modules of a clean extraction.

Usage (bundled interpreter, isolated):  <install>\\app\\python\\python.exe -I -B phase4i_negative.py <install> <stage> <work>
  <stage>  an existing build stage (copied, never modified)
  <work>   new scratch directory (must not exist)
Nothing here captures, scans, starts Suricata/Zeek or touches a real profile. The Suricata check only hashes files.
Prints one JSON object. Exit code 1 if any check did not fail closed.
"""
import json
import os
import shutil
import sys
from pathlib import Path

install, stage, work = (Path(p).resolve() for p in sys.argv[1:4])
app = install / "app"
sys.path.insert(0, str(app))
os.chdir(app)
work.mkdir()

import ids_engines  # noqa: E402
import native_suricata as ns  # noqa: E402
import npcap_preflight as npf  # noqa: E402

out, failures = {}, []


def expect(name, ok, detail):
    out[name] = {"status": "PASS" if ok else "FAIL", **detail}
    if not ok:
        failures.append(name)


# ---- N1: forbidden content injected into a copy of the real stage stops archive() before any ZIP exists.
build_src = Path(__file__).resolve().parents[3] / "deploy" / "professional-live"
sys.path.insert(0, str(build_src))
import build  # noqa: E402  (repo build.py: the code under test for packaging)
import package_policy  # noqa: E402

neg = work / "n1-stage"
shutil.copytree(stage, neg)
fake_key = "-----BEGIN " + "PRIVATE KEY-----\nMIIBVQIBADANBg\n-----END " + "PRIVATE KEY-----\n"
injected = {
    "app/soc-state.json": b"{}",                                        # real profile file
    "app/notes/extra.pem": fake_key.encode(),                            # key material by suffix
    "app/notes/leak.txt": ("token " + "ghp_" + "A" * 36).encode(),       # GitHub token pattern
    "app/notes/capture.bin": bytes.fromhex("d4c3b2a1") + b"\x00" * 20,  # PCAP magic under another name
    "app/sensors/suricata/rules/candidates/agnobet-scan-candidate.rules": b"alert tcp any any -> any any (sid:1;)\n",
    "app/pcap-spool/x.txt": b"x",                                       # lab spool directory
    "app/notes/path.txt": os.environ["USERPROFILE"].encode(),            # build user's profile path
}
for rel, data in injected.items():
    target = neg / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
zip_path, extracted = work / "n1.zip", work / "n1-extracted"
try:
    build.archive(neg, zip_path, extracted)
    codes = []
    refused = False
except package_policy.PackagePolicyError as exc:
    refused = True
    codes = sorted({f"{v['code']}:{v['path']}" for v in exc.violations})
expect("N1-forbidden-files-stop-build", refused and not zip_path.exists() and not extracted.exists()
       and len(codes) >= len(injected),
       {"refused": refused, "zipCreated": zip_path.exists(), "extractedCreated": extracted.exists(),
        "violations": [c.replace(os.environ["USERPROFILE"], "<home>") for c in codes]})
shutil.rmtree(neg)

# ---- N2: wrong Suricata pin (packaged native_suricata + ids_engines), offline hash checks only.
sensors = work / "n2-sensors"
shutil.copytree(app / "sensors", sensors)
profile_dir, rules = sensors / "suricata-windows", sensors / "suricata" / "rules" / "agnobet-fixture.rules"
original = rules.read_bytes()


def verdict():
    try:
        ns.verify_profile(profile_dir, rules)
        return "verified"
    except ns.NativeSuricataError as exc:
        return exc.code


baseline = verdict()
variants = {"edited_rule": original + b"# edited\n", "crlf": original.replace(b"\n", b"\r\n"),
            "bom": b"\xef\xbb\xbf" + original, "lone_cr": original.replace(b"\n", b"\r", 1)}
results = {}
for name, data in variants.items():
    rules.write_bytes(data)
    results[name] = {"verify_profile": verdict(),
                     "health": ids_engines.suricata_health(profile_dir=profile_dir, rules=rules).get("reason")}
rules.write_bytes(original)
yaml = profile_dir / "agnobet-windows-offline.yaml"
yaml_original = yaml.read_bytes()
yaml.write_bytes(yaml_original + b"# edited\n")
results["edited_profile_yaml"] = {"verify_profile": verdict()}
yaml.write_bytes(yaml_original)
policy = package_policy.check_engine_config(sensors)  # source-side gate used by build.stage()
rules.write_bytes(original + b"# edited\n")
policy_bad = package_policy.check_engine_config(sensors)
rules.write_bytes(original)
expect("N2-wrong-suricata-pin-fails-closed",
       baseline == "verified"
       and results["edited_rule"]["verify_profile"] == "suricata_config_unverified"
       and all(results[v]["verify_profile"] == "suricata_config_not_canonical" for v in ("crlf", "bom", "lone_cr"))
       and results["edited_profile_yaml"]["verify_profile"] == "suricata_config_unverified"
       and all(results[v]["health"] in ("suricata_config_unverified", "suricata_config_not_canonical")
               for v in variants)
       and policy == [] and any(v["code"] == "engine_config_pin_mismatch" for v in policy_bad),
       {"baseline": baseline, "variants": results, "buildGateClean": policy, "buildGateEdited": policy_bad})

# ---- N3: Npcap misconfiguration, mocked reader (packaged npcap_preflight; registry and SCM untouched).
good = {"version": npf.EXPECTED_VERSION, "software": {"AdminOnly": 1, "WinPcapCompatible": 0},
        "driver": {"AdminOnly": 1, "LoopbackSupport": 1, "WinPcapCompatible": 0, "DltNull": 1}, "service": "Running"}


def mock(**change):
    raw = json.loads(json.dumps(good))
    for key, value in change.items():
        if "." in key:
            part, field = key.split(".")
            raw[part][field] = value
        else:
            raw[key] = value
    return lambda: raw


def unreadable():
    raise OSError("mock")


cases = {
    "good": mock(),
    "not_installed": mock(version=None, driver=None, service="missing"),
    "old_version": mock(version="1.79"),
    "admin_only_off": mock(**{"driver.AdminOnly": 0, "software.AdminOnly": 0}),
    "loopback_off": mock(**{"driver.LoopbackSupport": 0}),
    "winpcap_compat_on": mock(**{"driver.WinPcapCompatible": 1, "software.WinPcapCompatible": 1}),
    "views_disagree": mock(**{"software.AdminOnly": 0}),
    "service_stopped": mock(service="Stopped"),
    "unreadable": unreadable,
}
npcap = {name: npf.check(reader) for name, reader in cases.items()}
summary = {name: {"state": r["state"], "reasons": r["reasons"]} for name, r in npcap.items()}
expect("N3-npcap-misconfiguration-mock",
       summary["good"]["state"] == "PASS"
       and all(v["state"] == "BLOCKED" and v["reasons"] for k, v in summary.items() if k != "good")
       and summary["unreadable"]["reasons"] == ["npcap_state_unknown"],
       {"cases": summary})

# ---- N4: lab switches default off in the packaged modules.
import soc_engine  # noqa: E402

expect("N4-lab-switches-default-off",
       ids_engines.LAB_LIVE_PUBLISH_ENABLED is False and soc_engine.LAB_LIVE_RUNS_ENABLED is False,
       {"LAB_LIVE_PUBLISH_ENABLED": ids_engines.LAB_LIVE_PUBLISH_ENABLED,
        "LAB_LIVE_RUNS_ENABLED": soc_engine.LAB_LIVE_RUNS_ENABLED})

# ---- N5: physical adapter capture path closed (packaged capture_pipeline, no process started).
import capture_pipeline  # noqa: E402

src = (app / "capture_pipeline.py").read_text(encoding="utf-8")
service_src = (app / "capture_service.py").read_text(encoding="utf-8")
lab_only_default = ("lab_only:bool=True" in src.replace(" ", "")
                    and "lab_only=True" in service_src.replace(" ", ""))


class _Probe(capture_pipeline.CapturePipeline):
    """Only _open_session's consent/adapter gate is exercised; nothing is opened or written."""
    def __init__(self):  # noqa: D401 - bypass the real constructor (no spool directory, no producer)
        import threading
        self.lock, self.state, self.lab_only = threading.RLock(), "idle", True


physical = {"id": "wifi0", "lab": False}
consent = {"purpose": capture_pipeline.PURPOSE, "rawPcapToDisk": True, "interface": "wifi0", "adapterKind": "physical"}
try:
    _Probe()._open_session(consent, physical)
    physical_code = "accepted"
except capture_pipeline.PipelineError as exc:
    physical_code = getattr(exc, "code", None) or str(exc).split(":")[0]
expect("N5-physical-capture-refused-in-package", lab_only_default and physical_code == "physical_capture_not_accepted"
       and "physical_capture_not_accepted" in service_src,
       {"labOnlyDefault": lab_only_default, "physicalAdapterResult": physical_code,
        "note": "Behaviour covered by test_capture_pipeline/test_capture_service/test_npcap_preflight (pytest)."})

shutil.rmtree(work)
out["failures"] = failures
print(json.dumps(out, indent=1))
sys.exit(1 if failures else 0)
