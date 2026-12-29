"""Offline PCAP analysis with the natively installed Windows Suricata (Faz 2).

Only ``-r <pcap>`` is ever used: no capture interface, no service, no network access. The result is a run
directory (``<runs_dir>/<run hex>/manifest.json`` + ``suricata/eve.json``) in the same layout as the recorded
container runs, so ``soc_engine._parse_run_events`` reads it unchanged. Its origin can only be an offline one
(``EVIDENCE_ORIGINS``); the manifest records that a native Windows engine produced it.
"""

import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from soc_engine import EVIDENCE_ORIGINS, SENSORS_ROOT

EXPECTED_VERSION = "8.0.8"
# suricata.exe installed from the OISF-signed Suricata-8.0.8-1-64bit.msi
# (MSI SHA-256 7c6b302e51a166c5b87b383ff2550406bc72faba9d690bd3a0532869a95dd084, verified 2026-12-09).
# The executable itself carries no Authenticode signature, so it is pinned by hash.
EXPECTED_EXE_SHA256 = "5afc463e0e4f11634a2a1ed100d79e908506902e49f1f3633b5ce0d6b42a6672"
# Windows offline profile (sensors/suricata-windows, Faz 2B): derived from the verified 8.0.8 MSI suricata.yaml
# by build_profile.py with every stock address/port group kept. The Docker profile (sensors/suricata) is
# separate and stays pinned to the 4M acceptance reference. Auxiliary paths in the profile are relative, so
# the engine always runs with the profile directory as its working directory.
PROFILE_VERSION = "agnobet-suricata-windows-offline-v1"
PROFILE_DIR = SENSORS_ROOT / "suricata-windows"
PROFILE_FILE = "agnobet-windows-offline.yaml"
PROFILE_PINS = {
    PROFILE_FILE: "42689462fa88a408bd1336dc6f90bfb701064c8c8150918dde3329ce5c957241",
    "classification.config": "54c5b94ba7cb7e1371c1c967dd8c3b95960938eaed6cecb8788195c19622cbd6",
    "reference.config": "5b911ec14b8138eb7c5d6d28d51ab1bf154571a94a420c8860ebd72bb6410772",
    "threshold.config": "bed55a0e5e31f01ba98edc33be445f1a6d5011baaf5f89e7112b29a8ea6585a9",
}
RULES_FILE = SENSORS_ROOT / "suricata" / "rules" / "agnobet-fixture.rules"
RULES_SHA256 = "502d69d60071ccc77e40a87be2b12beaeb6b360000e6d6aa45e0da04a8086c82"
# Flags that would make the engine touch a live interface or the network stack. Never passed.
LIVE_FLAGS = frozenset({"-i", "--pcap", "--windivert", "--windivert-forward", "--af-packet", "--netmap",
                        "--pfring", "-q", "--service-install", "--service-run", "--unix-socket"})
JOB_MEMORY_MIB = 512
TIMEOUT_S = 120
MAX_EVE_BYTES = 16 * 1024 * 1024
CREATE_NO_WINDOW = 0x08000000


class NativeSuricataError(Exception):
    def __init__(self, code, detail=""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code


def _now():
    return datetime.now(UTC).isoformat()


def _sha256(path):
    """One small buffer for the whole file, whatever its size."""
    digest, buffer = hashlib.sha256(), bytearray(1 << 17)
    view = memoryview(buffer)
    with open(path, "rb", buffering=0) as fh:
        while size := fh.readinto(buffer):
            digest.update(view[:size])
    return digest.hexdigest()


def locate():
    """Default MSI install location, or None when Suricata is not installed."""
    base = os.environ.get("ProgramW6432") or os.environ.get("ProgramFiles") or r"C:\Program Files"
    exe = Path(base) / "Suricata" / "suricata.exe"
    return exe if exe.is_file() else None


def engine_env():
    """Npcap installed without WinPcap compatibility keeps wpcap.dll in System32\\Npcap; expose it to this
    child process only (no system PATH change)."""
    env = dict(os.environ)
    npcap = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "Npcap"
    if npcap.is_dir():
        env["PATH"] = f"{npcap};{env.get('PATH', '')}"
    return env


def verify(exe):
    """The binary must be the pinned 8.0.8 release; returns its identity for the manifest."""
    exe = Path(exe)
    if not exe.is_file():
        raise NativeSuricataError("suricata_not_installed", str(exe))
    sha = _sha256(exe)
    if sha != EXPECTED_EXE_SHA256:
        raise NativeSuricataError("suricata_binary_unverified", sha)
    try:
        out = subprocess.run([str(exe), "-V"], env=engine_env(), capture_output=True, timeout=20,
                             creationflags=CREATE_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise NativeSuricataError("suricata_version_failed", type(exc).__name__) from None
    match = re.search(r"Suricata version (\S+) RELEASE", (out.stdout + out.stderr).decode("utf-8", "replace"))
    if out.returncode != 0 or not match:
        raise NativeSuricataError("suricata_version_failed", f"exit {out.returncode:#x}")
    if match.group(1) != EXPECTED_VERSION:
        raise NativeSuricataError("suricata_version_mismatch", match.group(1))
    return {"path": str(exe), "sha256": sha, "version": match.group(1)}


@contextlib.contextmanager
def inherited_staging_dir(parent):
    """A scratch directory inside ``parent`` that inherits ``parent``'s ACL.

    ``tempfile.mkdtemp`` creates its directory with mode 0o700. Since the CVE-2024-4030 fix (Python 3.12.4+,
    3.13) that mode makes Windows apply a protected DACL granting only SYSTEM, Administrators and the owner. In an
    elevated session the owner is BUILTIN\\Administrators, so engine output staged there and moved into a run
    directory stayed unreadable for the same person's normal (non-elevated) session. Engine output is staged here
    instead: the directory lives in the private profile and gets exactly the profile's inherited permissions, no
    more (never Everyone) and no less. It is removed on exit.
    """
    parent = Path(parent)
    parent.mkdir(parents=True, exist_ok=True)
    path = parent / f".staging-{uuid.uuid4().hex}"
    path.mkdir()
    try:
        yield str(path)
    finally:
        shutil.rmtree(path, ignore_errors=True)


def non_canonical(data: bytes) -> str | None:
    """Pinned configuration is canonical LF UTF-8 without BOM; anything else is named, never normalised."""
    if data.startswith(b"\xef\xbb\xbf"):
        return "bom"
    if b"\r" in data:
        return "crlf" if b"\r\n" in data else "cr"
    return None


def verify_profile(profile_dir=PROFILE_DIR, rules=RULES_FILE):
    """Every configuration input must be the pinned file; any edit refuses the run before the engine starts."""
    profile_dir, rules = Path(profile_dir), Path(rules)
    for name, expected in [*PROFILE_PINS.items(), (rules, RULES_SHA256)]:
        path = name if isinstance(name, Path) else profile_dir / name
        if not path.is_file():
            raise NativeSuricataError("suricata_config_missing", path.name)
        problem = non_canonical(path.read_bytes())
        if problem:  # named apart from a pin mismatch: a CRLF checkout is not an edited rule (Phase 4F)
            raise NativeSuricataError("suricata_config_not_canonical", f"{path.name}:{problem}")
        if _sha256(path) != expected:
            raise NativeSuricataError("suricata_config_unverified", path.name)
    return {"profile": PROFILE_VERSION, "profile_sha256": PROFILE_PINS[PROFILE_FILE], "rules_sha256": RULES_SHA256}


def command(exe, pcap, out_dir, profile_dir=PROFILE_DIR, rules=RULES_FILE):
    cmd = [str(exe), "-c", str(Path(profile_dir) / PROFILE_FILE), "-S", str(rules), "--init-errors-fatal",
           "--runmode", "single", "-r", str(pcap), "-l", str(out_dir)]
    assert not LIVE_FLAGS.intersection(cmd), "offline adapter must never pass a capture flag"
    return cmd


def engine_messages(console_log):
    """(errors, warnings) from the engine's console output ("E: ..." / "W: ..." lines)."""
    text = Path(console_log).read_text(encoding="utf-8", errors="replace") if Path(console_log).is_file() else ""
    lines = [line.strip() for line in text.splitlines()]
    return [x for x in lines if x.startswith("E: ")], [x for x in lines if x.startswith("W: ")]


# Startup warnings that are inherent to the Windows build and carry no security meaning.
BENIGN_WARNINGS = ("W: suricata: setrlimit unavailable.",)


def check_config(exe=None, profile_dir=PROFILE_DIR, rules=RULES_FILE, timeout=60):
    """Real-engine configuration test (suricata -T --init-errors-fatal) of the pinned profile."""
    exe = Path(exe) if exe else locate()
    if exe is None:
        raise NativeSuricataError("suricata_not_installed")
    verify(exe)
    verify_profile(profile_dir, rules)
    # -T still opens the outputs; a throwaway -l keeps it away from the stock Program Files log directory.
    with tempfile.TemporaryDirectory(prefix="agnobet-suricata-T-") as logs:
        out = subprocess.run([str(exe), "-c", str(Path(profile_dir) / PROFILE_FILE), "-S", str(rules), "-T",
                              "--init-errors-fatal", "-l", logs], cwd=profile_dir, env=engine_env(),
                             capture_output=True, timeout=timeout, creationflags=CREATE_NO_WINDOW)
    text = (out.stdout + out.stderr).decode("utf-8", "replace").splitlines()
    return {"exit_code": out.returncode,
            "loaded": any("Configuration provided was successfully loaded" in x for x in text),
            "errors": [x.strip() for x in text if x.startswith("E: ")],
            "warnings": [x.strip() for x in text if x.startswith("W: ")]}


def _count_eve(eve):
    if not eve.is_file():
        raise NativeSuricataError("suricata_no_eve_output")
    if eve.stat().st_size > MAX_EVE_BYTES:
        raise NativeSuricataError("suricata_eve_too_large", str(eve.stat().st_size))
    count = 0
    with eve.open("rb") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except ValueError:
                raise NativeSuricataError("suricata_eve_invalid_json", f"record {count + 1}") from None
            if not isinstance(record, dict) or not isinstance(record.get("event_type"), str):
                raise NativeSuricataError("suricata_eve_invalid_record", f"record {count + 1}")
            count += 1
    return count


def _lab_live_accepted() -> bool:
    """Isolated loopback lab chunks are analysed only while the reviewed publish switch is on (Phase 4C)."""
    import ids_engines

    return ids_engines.LAB_LIVE_PUBLISH_ENABLED is True


def analyze(pcap, runs_dir, *, origin, classification, exe=None, profile_dir=PROFILE_DIR, rules=RULES_FILE,
            display_name=None, timeout=TIMEOUT_S):
    """Analyse ``pcap`` offline and publish a run directory under ``runs_dir``. A failed analysis raises and
    publishes no manifest, so the SOC never loads a partial run."""
    if origin not in EVIDENCE_ORIGINS and not (origin == "lab_live" and _lab_live_accepted()):
        raise ValueError(f"native Suricata analyses recorded PCAPs only; origin {origin!r} is not offline")
    pcap = Path(pcap)
    if not pcap.is_file():
        raise NativeSuricataError("pcap_missing", str(pcap))
    exe = Path(exe) if exe else locate()
    if exe is None:
        raise NativeSuricataError("suricata_not_installed")
    identity = verify(exe)
    config = verify_profile(profile_dir, rules)

    import windows_job  # Windows only; imported late so the module stays importable for unit tests

    run_id = uuid.uuid4()
    run_dir = Path(runs_dir) / run_id.hex
    out_dir = run_dir / "suricata"
    out_dir.mkdir(parents=True)
    pcap_sha = _sha256(pcap)
    started_at = _now()
    cmd = command(exe, pcap, out_dir, profile_dir, rules)
    job = windows_job.create(JOB_MEMORY_MIB)
    peak = None
    t0 = time.perf_counter()
    try:
        with open(run_dir / "suricata-console.log", "wb") as console:
            proc = subprocess.Popen(cmd, cwd=profile_dir, env=engine_env(), stdin=subprocess.DEVNULL, stdout=console,
                                    stderr=subprocess.STDOUT, creationflags=CREATE_NO_WINDOW)
            try:
                windows_job.assign(job, int(proc._handle))
            except OSError:
                proc.kill()
                proc.wait()
                raise NativeSuricataError("suricata_job_assign_failed") from None
            try:
                exit_code = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                raise NativeSuricataError("suricata_timeout", f"{timeout}s") from None
        peak = windows_job.peak_bytes(job)  # measured, not inferred: the job's own accounting
    finally:
        windows_job.API.CloseHandle(job)  # kill-on-close: nothing the engine started outlives the analysis
    duration = round(time.perf_counter() - t0, 3)
    if exit_code != 0:
        raise NativeSuricataError("suricata_failed", f"exit {exit_code:#x}")
    errors, warnings = engine_messages(run_dir / "suricata-console.log")
    if errors:
        raise NativeSuricataError("suricata_engine_errors", errors[0])
    unexpected = [w for w in warnings if w not in BENIGN_WARNINGS]
    if unexpected:
        raise NativeSuricataError("suricata_engine_warnings", unexpected[0])
    records = _count_eve(out_dir / "eve.json")

    manifest = {
        "run_id": str(run_id),
        "status": "published",
        "error_code": None,
        "classification": classification,
        "origin": origin,
        "pcap": {"display_name": display_name or pcap.name, "sha256": pcap_sha, "size_bytes": pcap.stat().st_size,
                 "format": "pcap"},
        "started_at": started_at,
        "analyzed_at": _now(),
        "ruleset": f"agnobet-local-fixture-v1@sha256:{RULES_SHA256[:12]}",
        "config": config | {"engine_warnings": warnings},
        "engines": {
            "suricata": {"version": identity["version"], "status": "succeeded", "exit_code": exit_code,
                         "duration_s": duration, "memory_peak_bytes": peak, "memory_limit_mib": JOB_MEMORY_MIB,
                         "log_files": {"eve.json": records}, "error_code": None,
                         "platform": "windows-native", "binary_sha256": identity["sha256"]},
            "zeek": {"version": None, "status": "not_run"},
        },
    }
    tmp = run_dir / "manifest.json.tmp"
    tmp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    os.replace(tmp, run_dir / "manifest.json")
    return run_dir
