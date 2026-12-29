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
_exe_lock = threading.Lock()
EXE_CACHE_S = 600  # an unchanged file is read again after this long, whatever its date says


def _sha256(path: Path) -> str:
    return ns._sha256(path)


def _cached_exe_sha(exe: Path) -> str:
    """The hash of exactly this file. Askers at the same time share one reading; a file that is not
    the same one any more, or that changed while it was read, is never answered from memory, and
    after ``EXE_CACHE_S`` it is read again in any case. Only the display uses it:
    every engine run reads the whole file again (``native_suricata.verify``)."""
    def mark():
        st = exe.stat()
        return str(exe), st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns

    with _exe_lock:
        before = mark()
        fresh = time.monotonic() - _exe_cache.get("at", -1e18) < EXE_CACHE_S
        if _exe_cache.get("key") == before and fresh:
            return _exe_cache["sha"]
        _exe_cache.clear()
        sha = _sha256(exe)
        if mark() == before:
            _exe_cache.update(key=before, sha=sha, at=time.monotonic())
        return sha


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
    except MemoryError:  # not verified is not trusted: the engine stays off until the next look
        return base | {"state": "unknown", "reason": "suricata_not_verified_low_memory"}
    if sha != ns.EXPECTED_EXE_SHA256:
        return base | {"state": "blocked", "reason": "suricata_binary_unverified", "binary_sha256": sha}
    base |= {"binary_sha256": sha, "binary_verified": True}
    try:
        ns.verify_profile(profile_dir, rules)
    except ns.NativeSuricataError as exc:
        state = "unavailable" if exc.code == "suricata_config_missing" else "blocked"
        return base | {"state": state, "reason": exc.code}
    except (OSError, MemoryError) as exc:
        if isinstance(exc, MemoryError):
            return base | {"state": "unknown", "reason": "suricata_not_verified_low_memory"}
        return base | {"state": "unavailable", "reason": "suricata_config_unreadable"}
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
    except (OSError, MemoryError):
        docker = True  # unknown is treated as unsafe
    if docker:
        return base | {"state": "blocked", "reason": "docker_desktop_running"}
    return base | {"state": "ready", "reason": None}


def zeek_installed() -> bool:
    """Only the registry entry; ``zeek_health`` also asks about Docker Desktop, which is slower."""
    try:
        return wz is not None and wz.installed() is not None
    except OSError:
        return False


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


# ------------------------------------------------------------------ lab_live publishing (prepared, not active)

# Phase 4C: the mechanism exists so the acceptance step is a reviewed one-line change, not new code. While
# this is False every lab_live engine run is refused, whatever the other conditions say. Turning it on needs
# the person's explicit approval; physical "live" engine runs stay refused either way.
LAB_LIVE_PUBLISH_ENABLED = False
LAB_ISOLATION_FACTS = ("routes_loopback_only", "lab_addresses_on_adapters", "forwarding_interfaces")


def lab_live_publish_decision(*, session: dict | None, encryption: dict | None, isolation: dict | None,
                              source_tests: dict | None, enabled: bool | None = None) -> dict:
    """Whether one lab_live engine run may be published. Every condition is checked and reported."""
    reasons = []
    if not (LAB_LIVE_PUBLISH_ENABLED if enabled is None else enabled):
        reasons.append("lab_live_publish_disabled")
    s = session or {}
    if s.get("origin") != "lab_live" or s.get("adapterKind") != "lab" or s.get("interface") != LAB_ADAPTER_ID:
        reasons.append("not_an_isolated_lab_session")
    if (encryption or {}).get("state") != "PASS":
        reasons.append("disk_encryption_not_verified")
    iso = isolation or {}
    if not (iso.get("routes_loopback_only") is True and iso.get("lab_addresses_on_adapters") == 0
            and iso.get("forwarding_interfaces") == 0):
        reasons.append("lab_isolation_not_verified")
    t = source_tests or {}
    if not (t.get("source_separation") == "PASS" and t.get("permissions") == "PASS"):
        reasons.append("source_and_permission_tests_not_passed")
    return {"allowed": not reasons, "reasons": reasons}


LAB_ADAPTER_ID = "AGNOBET-VIRTUAL-LAB-LOOPBACK"  # capture.LAB_ADAPTER_ID (capture imports Windows tooling)


def analyze_offline(pcap, runs_dir, *, origin, classification, display_name=None, require_zeek=False,
                    suricata=ns.analyze, zeek=None, zeek_state=None, state_dir=None, lab_live_decision=None) -> dict:
    if origin == "lab_live":
        if not (lab_live_decision or {}).get("allowed") or not LAB_LIVE_PUBLISH_ENABLED:
            raise ValueError("origin 'lab_live' is not offline and not accepted: "
                             + ",".join((lab_live_decision or {}).get("reasons") or ["lab_live_publish_disabled"]))
    elif origin not in soc_engine.EVIDENCE_ORIGINS:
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
        if zeek_wanted:
            # A Suricata-only run of the same bytes gets Zeek added in place: a second Suricata run would
            # publish every Suricata record twice.
            earlier = find_suricata_only(runs_dir, pcap_sha, ns.EXPECTED_VERSION)
            if earlier is not None:
                try:
                    return _complete_zeek_locked(pcap, earlier, zeek_fn, state_dir)
                except Exception:
                    if require_zeek:
                        raise
                    m = json.loads((earlier / "manifest.json").read_bytes())
                    return {"run_dir": earlier, "run_id": m["run_id"], "duplicate": True, "engines": _summary(m)}
        t0 = time.perf_counter()
        with ns.inherited_staging_dir(runs_dir.parent) as tmp:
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
        if origin == "lab_live":
            # The SOC re-checks this record (soc_engine.lab_live_run_problems) before it loads the run.
            manifest["lab_live_publish"] = {"decision": dict(lab_live_decision), "chunk_sha256": pcap_sha}
        tmp_manifest = run_dir / "manifest.json.tmp"
        tmp_manifest.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        os.replace(tmp_manifest, manifest_path)
        return {"run_dir": run_dir, "run_id": manifest["run_id"], "duplicate": False, "engines": _summary(manifest)}
    finally:
        _lock.release()


def _summary(manifest: dict) -> dict:
    return {k: {"status": v.get("status"), "version": v.get("version"), "error_code": v.get("error_code")}
            for k, v in (manifest.get("engines") or {}).items()}


def find_suricata_only(runs_dir: Path, pcap_sha: str, suricata_version: str) -> Path | None:
    """A published run of these bytes where Suricata succeeded and Zeek did not."""
    runs_dir = Path(runs_dir)
    if not runs_dir.is_dir():
        return None
    for sub in sorted(runs_dir.iterdir()):
        try:
            m = json.loads((sub / "manifest.json").read_bytes())
        except (OSError, ValueError):
            continue
        eng = m.get("engines") or {}
        if ((m.get("pcap") or {}).get("sha256") == pcap_sha
                and (eng.get("suricata") or {}).get("version") == suricata_version
                and (eng.get("suricata") or {}).get("status") == "succeeded"
                and (eng.get("zeek") or {}).get("status") != "succeeded"):
            return sub
    return None


def run_dir_for(runs_dir: Path, run_id: str) -> Path | None:
    runs_dir = Path(runs_dir)
    for sub in sorted(runs_dir.iterdir()) if runs_dir.is_dir() else ():
        try:
            if json.loads((sub / "manifest.json").read_bytes()).get("run_id") == run_id:
                return sub
        except (OSError, ValueError):
            continue
    return None


def complete_zeek(pcap, run_dir, *, zeek=None, zeek_state=None, state_dir=None) -> dict:
    """Add Zeek to a published Suricata-only run of the same bytes, in place (same run id).

    Suricata is not run again, so its records are never published twice and its result is never lost: a Zeek
    failure leaves the run exactly as it was, apart from the recorded attempt. The PCAP must hash to the
    run's recorded SHA-256 and the run's origin must be offline evidence.
    """
    zh = zeek_state if zeek_state is not None else zeek_health()
    zeek_fn = zeek if zeek is not None else (wz.run_zeek if wz else None)
    if zh["state"] != "ready" or zeek_fn is None:
        raise ns.NativeSuricataError(zh.get("reason") or "zeek_unavailable")
    if not _lock.acquire(blocking=False):
        raise ns.NativeSuricataError("engine_busy")
    try:
        return _complete_zeek_locked(Path(pcap), Path(run_dir), zeek_fn, state_dir)
    finally:
        _lock.release()


def _complete_zeek_locked(pcap: Path, run_dir: Path, zeek_fn, state_dir) -> dict:
    manifest_path = run_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    lab_live_ok = (manifest.get("origin") == "lab_live" and LAB_LIVE_PUBLISH_ENABLED
                   and ((manifest.get("lab_live_publish") or {}).get("decision") or {}).get("allowed") is True)
    if manifest.get("origin") not in soc_engine.EVIDENCE_ORIGINS and not lab_live_ok:
        raise ValueError(f"origin {manifest.get('origin')!r} is not offline")
    if (manifest.get("pcap") or {}).get("sha256") != _sha256(pcap):
        raise ns.NativeSuricataError("pcap_hash_mismatch")
    engines = manifest.get("engines") or {}
    if (engines.get("suricata") or {}).get("status") != "succeeded":
        raise ns.NativeSuricataError("suricata_result_missing")
    if (engines.get("zeek") or {}).get("status") == "succeeded":
        return {"run_dir": run_dir, "run_id": manifest["run_id"], "duplicate": True, "engines": _summary(manifest)}
    if (run_dir / "zeek").exists():
        raise ns.NativeSuricataError("zeek_output_exists")
    previous = engines.get("zeek") or {}
    attempt = int(previous.get("completion_attempts") or 0) + 1
    t0 = time.perf_counter()
    with ns.inherited_staging_dir(run_dir.parent.parent) as tmp:
        staged = Path(tmp) / "zeek"
        try:
            record = zeek_fn(pcap, staged, Path(state_dir or run_dir.parent.parent))
        except Exception as exc:
            record = {"version": None, "status": "failed", "error_code": getattr(exc, "code", type(exc).__name__),
                      "platform": "wsl2-linux"}
            _write_manifest(manifest_path, manifest, record | {"completion_attempts": attempt})
            raise
        if record.get("status") != "succeeded":
            _write_manifest(manifest_path, manifest, record | {"completion_attempts": attempt})
            raise ns.NativeSuricataError(record.get("error_code") or "zeek_failed")
        shutil.move(str(staged), str(run_dir / "zeek"))
    manifest.setdefault("unified", {})["zeek_completion"] = {
        "attempt": attempt, "duration_s": round(time.perf_counter() - t0, 3), "suricata_rerun": False}
    _write_manifest(manifest_path, manifest, record | {"completion_attempts": attempt})
    return {"run_dir": run_dir, "run_id": manifest["run_id"], "duplicate": False, "completed": "zeek",
            "engines": _summary(manifest)}


def _write_manifest(path: Path, manifest: dict, zeek_record: dict) -> None:
    manifest["engines"]["zeek"] = zeek_record
    tmp = path.with_name("manifest.json.tmp")
    tmp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    os.replace(tmp, path)
