"""One contract for the two real offline IDS/NDR engines (Faz 4A).

* Suricata 8.0.8: native Windows executable, pinned binary + pinned config profile (``native_suricata``).
* Zeek 9.0.2: dedicated WSL2 distribution built from the digest-pinned official image (``wsl_zeek``).

``health()`` only reads state that is already there (file hashes, the WSL registry key, whether Docker Desktop
runs). It never installs, imports, starts or configures an engine, and it never raises: a missing or refused
engine is reported as ``unavailable`` or ``blocked`` with a reason code, so the Windows package keeps working
without either engine.

``analyze_offline()`` runs both engines on one recorded PCAP and publishes one run. Policy:

* Suricata is required; without it nothing is published.
* Zeek runs first when it is ready. If it is not ready, or it fails (memory gate, Docker Desktop running,
  sandbox refusal), Suricata still publishes and the run records Zeek's real status and reason; Zeek output is
  never invented. With ``require_zeek=True`` a Zeek failure publishes nothing.
* A PCAP already analysed with the same engine versions is not analysed again (no duplicate SOC records).
* Only offline evidence origins are accepted; live capture is outside this module.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import time
from pathlib import Path

import native_suricata as ns
import soc_engine

try:  # Windows-only module (winreg); the rest of the contract still works where it is absent
    import wsl_zeek as wz
except ImportError:  # pragma: no cover - non-Windows interpreters
    wz = None

ENGINE_STATES = ("ready", "unavailable", "blocked")
FIXTURE_SHA256 = "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c"
FIXTURE_NAME = "agnobet-lab-fixture.pcap"
OFFLINE_CASES = ("lab_fixture",)
_lock = threading.Lock()
_exe_cache: dict = {}


def _sha256(path: Path) -> str:
    return ns._sha256(path)


def _cached_exe_sha(exe: Path) -> str:
    st = exe.stat()
    key = (str(exe), st.st_size, st.st_mtime_ns)
    if _exe_cache.get("key") != key:
        _exe_cache.update(key=key, sha=_sha256(exe))
    return _exe_cache["sha"]


def suricata_health(*, exe=None, profile_dir=None, rules=None) -> dict:
    profile_dir = Path(profile_dir or ns.PROFILE_DIR)
    rules = Path(rules or ns.RULES_FILE)
    base = {"engine": "suricata", "expected_version": ns.EXPECTED_VERSION, "platform": "windows-native",
            "profile": ns.PROFILE_VERSION, "mode": "offline_pcap", "live": "blocked",
            "limits": {"memory_mib": ns.JOB_MEMORY_MIB, "timeout_s": ns.TIMEOUT_S,
                       "eve_max_bytes": ns.MAX_EVE_BYTES, "mechanism": "windows_job_object"},
            "binary_sha256": None, "binary_verified": False, "profile_verified": False}
    exe = Path(exe) if exe else ns.locate()
    if exe is None or not exe.is_file():
        return base | {"state": "unavailable", "reason": "suricata_not_installed"}
    try:
        sha = _cached_exe_sha(exe)
    except OSError:
        return base | {"state": "unavailable", "reason": "suricata_binary_unreadable"}
    if sha != ns.EXPECTED_EXE_SHA256:
        return base | {"state": "blocked", "reason": "suricata_binary_unverified", "binary_sha256": sha}
    base |= {"binary_sha256": sha, "binary_verified": True}
    try:
        ns.verify_profile(profile_dir, rules)
    except ns.NativeSuricataError as exc:
        state = "unavailable" if exc.code == "suricata_config_missing" else "blocked"
        return base | {"state": state, "reason": exc.code}
    return base | {"state": "ready", "reason": None, "profile_verified": True}


def zeek_health() -> dict:
    base = {"engine": "zeek", "expected_version": "9.0.2", "platform": "wsl2-linux", "mode": "offline_pcap",
            "live": "blocked", "distribution": "agnobet-zeek-9.0.2", "installed": False,
            "image_manifest_digest": None,
            "limits": {"memory_mib": 512, "cpus": 1, "tasks": 64, "log_tmpfs_mib": 16, "timeout_s": 120,
                       "mechanism": "cgroup_v2_namespaces"},
            "isolation": {"network": "empty_namespace", "windows_drives": "not_mounted", "interop": "disabled",
                          "user": "65534_no_capabilities", "root_fs": "read_only"},
            "pins_verified_at": "each_run"}
    if wz is None:
        return base | {"state": "unavailable", "reason": "zeek_wsl_unsupported_platform"}
    base["image_manifest_digest"] = wz.IMAGE_MANIFEST
    missing = [p.name for p in wz.PINS.values() if not p.is_file()]
    if missing:
        return base | {"state": "unavailable", "reason": "zeek_pins_missing"}
    try:
        info = wz.installed()
    except OSError:
        info = None
    if info is None:
        return base | {"state": "unavailable", "reason": "zeek_wsl_not_installed"}
    base["installed"] = True
    try:
        docker = wz.docker_desktop_running()
    except OSError:
        docker = True  # unknown is treated as unsafe
    if docker:
        return base | {"state": "blocked", "reason": "docker_desktop_running"}
    return base | {"state": "ready", "reason": None}


def health() -> dict:
    return {"engines": {"suricata": suricata_health(), "zeek": zeek_health()},
            "checked_at": soc_engine.datetime.now(soc_engine.UTC).isoformat().replace("+00:00", "Z"),
            "auto_install": False, "auto_start": False, "live_capture": "requires_separate_consent"}


# ------------------------------------------------------------------ fixture and deduplication


def fixture_pcap(dest_dir: Path) -> Path:
    """The deterministic lab fixture, regenerated and checked against its pinned SHA-256."""
    dest = Path(dest_dir) / FIXTURE_NAME
    shipped = soc_engine.SOURCE_DIR / "fixtures" / FIXTURE_NAME
    if shipped.is_file():
        shutil.copyfile(shipped, dest)
    else:
        try:
            from agnobet_ingest.fixture import write_fixture
        except ImportError:
            raise ns.NativeSuricataError("fixture_unavailable") from None
        write_fixture(dest)
    if _sha256(dest) != FIXTURE_SHA256:
        raise ns.NativeSuricataError("fixture_integrity")
    return dest


def find_duplicate(runs_dir: Path, pcap_sha: str, suricata_version: str, zeek_wanted: bool) -> Path | None:
    """A published run of the same PCAP with the same engine versions. A Suricata-only run does not hide a
    later run that also has Zeek, so the second engine can still be added once it becomes ready."""
    runs_dir = Path(runs_dir)
    if not runs_dir.is_dir():
        return None
    for sub in sorted(runs_dir.iterdir()):
        try:
            m = json.loads((sub / "manifest.json").read_bytes())
        except (OSError, ValueError):
            continue
        eng = m.get("engines") or {}
        if (m.get("pcap") or {}).get("sha256") != pcap_sha:
            continue
        if (eng.get("suricata") or {}).get("version") != suricata_version:
            continue
        zeek_ok = (eng.get("zeek") or {}).get("status") == "succeeded"
        if zeek_ok or not zeek_wanted:
            return sub
    return None


# ------------------------------------------------------------------ unified offline analysis


def analyze_offline(pcap, runs_dir, *, origin, classification, display_name=None, require_zeek=False,
                    suricata=ns.analyze, zeek=None, zeek_state=None, state_dir=None) -> dict:
    if origin not in soc_engine.EVIDENCE_ORIGINS:
        raise ValueError(f"offline engines analyse recorded PCAPs only; origin {origin!r} is not offline")
    if not _lock.acquire(blocking=False):
        raise ns.NativeSuricataError("engine_busy")
    try:
        runs_dir = Path(runs_dir)
        runs_dir.mkdir(parents=True, exist_ok=True)
        pcap = Path(pcap)
        pcap_sha = _sha256(pcap)
        zh = zeek_state if zeek_state is not None else zeek_health()
        zeek_fn = zeek if zeek is not None else (wz.run_zeek if wz else None)
        zeek_wanted = zh["state"] == "ready" and zeek_fn is not None
        if require_zeek and not zeek_wanted:
            raise ns.NativeSuricataError(zh.get("reason") or "zeek_unavailable")
        dup = find_duplicate(runs_dir, pcap_sha, ns.EXPECTED_VERSION, zeek_wanted)
        if dup is not None:
            return {"run_dir": dup, "run_id": json.loads((dup / "manifest.json").read_bytes())["run_id"],
                    "duplicate": True, "engines": {}}
        t0 = time.perf_counter()
        with tempfile.TemporaryDirectory(dir=runs_dir.parent) as tmp:
            staged = Path(tmp) / "zeek"
            if zeek_wanted:
                try:
                    zeek_record = zeek_fn(pcap, staged, Path(state_dir or runs_dir.parent))
                except Exception as exc:  # noqa: BLE001 - every Zeek refusal is recorded, never hidden
                    if require_zeek:
                        raise
                    code = getattr(exc, "code", type(exc).__name__)
                    zeek_record = {"version": None, "status": "failed", "error_code": code,
                                   "platform": "wsl2-linux"}
                    shutil.rmtree(staged, ignore_errors=True)
            else:
                zeek_record = {"version": None, "status": "not_run", "error_code": zh.get("reason"),
                               "platform": "wsl2-linux"}
            run_dir = suricata(pcap, runs_dir, origin=origin, classification=classification,
                               display_name=display_name)
            if zeek_record.get("status") == "succeeded":
                shutil.move(str(staged), str(run_dir / "zeek"))
        manifest_path = run_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["engines"]["zeek"] = zeek_record
        manifest["unified"] = {"contract": "agnobet-ids-engines-v1", "duration_s": round(time.perf_counter() - t0, 3)}
        tmp_manifest = run_dir / "manifest.json.tmp"
        tmp_manifest.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        os.replace(tmp_manifest, manifest_path)
        return {"run_dir": run_dir, "run_id": manifest["run_id"], "duplicate": False,
                "engines": {k: {"status": v.get("status"), "version": v.get("version"),
                                "error_code": v.get("error_code")} for k, v in manifest["engines"].items()}}
    finally:
        _lock.release()
