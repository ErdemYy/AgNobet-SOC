"""Offline Zeek 9.0.2 analysis in a dedicated WSL distribution, without Docker Desktop (Faz 3B).

The distribution ``agnobet-zeek-9.0.2`` is built by ``sensors/zeek-wsl/build_rootfs.py`` from the official,
digest-pinned ``zeek/zeek:9.0.2`` image and imported only with the user's approval. This module never installs,
imports or configures anything and never starts Docker Desktop. It refuses to run when:

* the origin is not an offline evidence origin;
* Docker Desktop is running (its VM would be shared with AFET360 workloads);
* free Windows RAM is below the unchanged 5.5 GiB Zeek gate, before or after the WSL VM is up;
* the files inside the distribution differ from the pins in the repository.

While Zeek runs, free RAM below the 2 GiB host reserve (or commit below 1 GiB) terminates the distribution.
Inside, ``sandbox.sh`` runs Zeek as 65534:65534 without capabilities or network, on a read-only root, in a
512 MiB / 1 CPU / 64-task cgroup, writing logs to a 16 MiB tmpfs that is streamed out as base64 tar.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import winreg
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
if (REPO_ROOT / "deploy" / "professor-demo").is_dir():  # source tree; the package ships it next to the runtime
    sys.path.append(str(REPO_ROOT / "deploy" / "professor-demo"))

import native_suricata as ns
import windows_budget as wb
from soc_engine import SENSORS_ROOT

DISTRO = "agnobet-zeek-9.0.2"
ENGINE_VERSION = "9.0.2"
IMAGE_MANIFEST = "sha256:72ce114e08861889004732ca3f65744eb9b5b6ac69940e9633c58a496eb0f320"
SENSOR_DIR = SENSORS_ROOT / "zeek-wsl"
PINS = {  # path inside the distribution -> file in the repository
    "/opt/agnobet/sandbox.sh": SENSOR_DIR / "sandbox.sh",
    "/etc/wsl.conf": SENSOR_DIR / "wsl.conf",
    "/opt/agnobet/agnobet.zeek": SENSORS_ROOT / "zeek" / "agnobet.zeek",
}
GIB = 1024**3
ZEEK_GATE = int(5.5 * GIB)          # unchanged Faz 3 gate: free RAM with the VM up, before Zeek starts
MAX_PCAP = 6 * 1024**2              # stays well inside the 8 MiB input tmpfs after base64 decoding
MAX_LOGS = 16 * 1024**2
# A larger classic PCAP is analysed in pieces of at most MAX_PCAP, one sandbox run each, without changing the pinned
# sandbox. Up to 11 pieces covers the 64 MiB Demo Studio upload limit; the merged logs stay under MAX_MERGED_LOGS.
MAX_CHUNKS = 11
MAX_MERGED_LOGS = MAX_CHUNKS * MAX_LOGS
PCAP_MAGICS = {b"\xd4\xc3\xb2\xa1": "<", b"\xa1\xb2\xc3\xd4": ">", b"\x4d\x3c\xb2\xa1": "<", b"\xa1\xb2\x3c\x4d": ">"}
TIMEOUT_S = 180
EVIDENCE_ORIGINS = ns.EVIDENCE_ORIGINS
CREATE_NO_WINDOW = 0x08000000


class WslZeekError(RuntimeError):
    def __init__(self, code, detail=""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code


def wsl_exe() -> Path:
    for p in (Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "WSL" / "wsl.exe",
              Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "wsl.exe"):
        if p.is_file():
            return p
    raise WslZeekError("wsl_missing")


def installed() -> dict | None:
    """Return the registered distribution (read-only registry lookup) or None."""
    try:
        root = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Lxss")
    except OSError:
        return None
    with root:
        for i in range(winreg.QueryInfoKey(root)[0]):
            guid = winreg.EnumKey(root, i)
            with winreg.OpenKey(root, guid) as key:
                try:
                    name = winreg.QueryValueEx(key, "DistributionName")[0]
                except OSError:
                    continue
                if name == DISTRO:
                    return {"guid": guid, "base_path": winreg.QueryValueEx(key, "BasePath")[0],
                            "version": winreg.QueryValueEx(key, "Version")[0]}
    return None


def docker_desktop_running() -> bool:
    if os.path.exists(r"\\.\pipe\dockerDesktopLinuxEngine"):
        return True
    listing = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                             creationflags=CREATE_NO_WINDOW).stdout.lower()
    return '"com.docker.backend.exe"' in listing or '"docker desktop.exe"' in listing


def free_snapshot(state_dir: Path) -> wb.Snapshot:
    return wb.snapshot(state_dir)


def gate(state_dir: Path, when: str) -> int:
    snap = free_snapshot(state_dir)
    if snap.ram < ZEEK_GATE:
        raise WslZeekError("insufficient_memory", f"{when}: {snap.ram / GIB:.2f} GiB free < 5.50 GiB")
    if snap.commit < wb.COMMIT_RESERVE + 512 * 1024**2:
        raise WslZeekError("insufficient_commit", when)
    return snap.ram


def _wsl(*args, timeout=60, stdin=None):
    return subprocess.run([str(wsl_exe()), "-d", DISTRO, "--user", "root", "--exec", *args], input=stdin,
                          capture_output=True, timeout=timeout, creationflags=CREATE_NO_WINDOW)


def terminate() -> None:
    """Stop only this distribution (never ``wsl --shutdown``)."""
    subprocess.run([str(wsl_exe()), "--terminate", DISTRO], capture_output=True, timeout=60,
                   creationflags=CREATE_NO_WINDOW)


def verify_pins() -> dict:
    expected = {inside: hashlib.sha256(src.read_bytes()).hexdigest() for inside, src in PINS.items()}
    r = _wsl("/usr/bin/sha256sum", *expected)
    if r.returncode != 0:
        raise WslZeekError("distribution_unreadable", r.stderr.decode(errors="replace")[:200])
    found = {}
    for line in r.stdout.decode().splitlines():
        digest, _, path = line.partition("  ")
        found[path.strip()] = digest
    if found != expected:
        raise WslZeekError("distribution_pin_mismatch", json.dumps({"expected": expected, "found": found}))
    return expected


def parse_stderr(text: str) -> dict:
    info = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep and key in ("zeek_exit", "output_bytes", "memory.peak", "pids.peak", "memory.events",
                                 "cpu.stat"):
            info[key] = value.strip()
    raw = info.get("memory.events", "").split()
    events = {raw[i]: int(raw[i + 1]) for i in range(0, len(raw) - 1, 2) if raw[i + 1].isdigit()}
    raw = info.get("cpu.stat", "").split()
    cpu = {raw[i]: int(raw[i + 1]) for i in range(0, len(raw) - 1, 2) if raw[i + 1].isdigit()}
    return {"zeek_exit": int(info["zeek_exit"]) if info.get("zeek_exit", "").lstrip("-").isdigit() else None,
            "output_bytes": int(info["output_bytes"]) if info.get("output_bytes", "").isdigit() else None,
            "memory_peak_bytes": int(info["memory.peak"]) if info.get("memory.peak", "").isdigit() else None,
            "pids_peak": int(info["pids.peak"]) if info.get("pids.peak", "").isdigit() else None,
            "oom_kill": events.get("oom_kill"), "memory_events": events,
            "cpu_usage_usec": cpu.get("usage_usec"), "cpu_nr_throttled": cpu.get("nr_throttled")}


def extract_logs(stdout: bytes, dest: Path) -> dict:
    """Decode the base64 tar from the sandbox and write only plain ``*.log`` files (16 MiB in total)."""
    if len(stdout) > MAX_LOGS * 4 // 3 + 4096:
        raise WslZeekError("zeek_output_too_large")
    try:
        blob = base64.b64decode(b"".join(stdout.split()), validate=True)
    except ValueError:
        raise WslZeekError("zeek_output_not_base64") from None
    dest.mkdir(parents=True, exist_ok=False)
    files, total = {}, 0
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:") as tf:
        for m in tf.getmembers():
            name = m.name[2:] if m.name.startswith("./") else m.name
            if m.isdir() and name in ("", "."):
                continue
            if not m.isreg() or "/" in name or "\\" in name or not name.endswith(".log") or name.startswith("."):
                raise WslZeekError("zeek_output_unexpected_member", m.name)
            total += m.size
            if total > MAX_LOGS:
                raise WslZeekError("zeek_output_too_large")
            data = tf.extractfile(m).read()
            (dest / name).write_bytes(data)
            files[name] = sum(1 for line in data.splitlines() if line.strip() and not line.startswith(b"#"))
    if "conn.log" not in files:
        raise WslZeekError("zeek_output_incomplete", "conn.log missing")
    return files


class _Watch(threading.Thread):
    """Terminate the distribution if Windows falls below the host reserve while Zeek runs."""

    def __init__(self, state_dir: Path):
        super().__init__(daemon=True)
        self.state_dir, self.stop, self.tripped, self.min_ram = state_dir, threading.Event(), None, None

    def run(self):
        while not self.stop.wait(0.5):
            snap = free_snapshot(self.state_dir)
            self.min_ram = snap.ram if self.min_ram is None else min(self.min_ram, snap.ram)
            try:
                wb.keep_running(snap)
            except wb.BudgetError as exc:
                self.tripped = str(exc)
                terminate()
                return


def split_pcap(data: bytes, limit: int = MAX_PCAP) -> list[bytes]:
    """Split a classic libpcap file into whole-record pieces of at most ``limit`` bytes, each with the original
    global header. pcapng, a truncated record or a single record larger than a piece is refused."""
    import struct
    order = PCAP_MAGICS.get(data[:4])
    if order is None or len(data) < 24:
        raise WslZeekError("pcap_size", "only a classic PCAP larger than one piece can be split")
    header, pieces, current, pos = data[:24], [], bytearray(), 24
    while pos < len(data):
        if pos + 16 > len(data):
            raise WslZeekError("pcap_truncated", str(pos))
        incl = struct.unpack_from(order + "I", data, pos + 8)[0]
        end = pos + 16 + incl
        if end > len(data):
            raise WslZeekError("pcap_truncated", str(pos))
        if 24 + (end - pos) > limit:
            raise WslZeekError("pcap_size", "record larger than one piece")
        if current and 24 + len(current) + (end - pos) > limit:
            pieces.append(header + bytes(current))
            current = bytearray()
        current += data[pos:end]
        pos = end
    if current:
        pieces.append(header + bytes(current))
    return pieces


def merge_logs(parts: list[Path], dest: Path) -> dict:
    """Concatenate the JSON-line logs of every piece, in order, into ``dest``. Connections that cross a piece
    boundary appear as two records; nothing else changes."""
    dest.mkdir(parents=True, exist_ok=False)
    files, total = {}, 0
    for part in parts:
        for log in sorted(part.glob("*.log")):
            data = log.read_bytes()
            total += len(data)
            if total > MAX_MERGED_LOGS:
                raise WslZeekError("zeek_output_too_large")
            if data and not data.endswith(b"\n"):
                data += b"\n"
            with (dest / log.name).open("ab") as out:
                out.write(data)
            files[log.name] = files.get(log.name, 0) + sum(
                1 for line in data.splitlines() if line.strip() and not line.startswith(b"#"))
    if "conn.log" not in files:
        raise WslZeekError("zeek_output_incomplete", "conn.log missing")
    return files


def run_zeek(pcap: Path, dest: Path, state_dir: Path, timeout: int = TIMEOUT_S) -> dict:
    """Run the pinned sandbox and write the Zeek logs to ``dest``. A PCAP larger than one sandbox input is split
    into whole-record pieces run one after another in the same VM, and their logs are merged. Returns the engine
    record."""
    pcap = Path(pcap)
    data = pcap.read_bytes()
    if not data:
        raise WslZeekError("pcap_size", "0")
    pieces = [data] if len(data) <= MAX_PCAP else split_pcap(data, MAX_PCAP)
    if len(pieces) > MAX_CHUNKS:
        raise WslZeekError("pcap_size", f"{len(data)} bytes needs {len(pieces)} pieces, at most {MAX_CHUNKS}")
    if installed() is None:
        raise WslZeekError("zeek_wsl_not_installed", DISTRO)
    if docker_desktop_running():
        raise WslZeekError("docker_desktop_running", "close Docker Desktop first; it would share the WSL VM")
    ram_before_vm = gate(state_dir, "before the WSL VM starts")
    t0 = time.perf_counter()
    try:
        pins = verify_pins()                      # also boots the distribution
        ram_vm_up = gate(state_dir, "with the WSL VM up")
        diags, consoles, min_ram = [], [], None
        part_dirs = [dest.parent / f".{dest.name}-piece-{i:02d}" for i in range(len(pieces))] if len(pieces) > 1 \
            else [dest]
        try:
            for piece, part_dir in zip(pieces, part_dirs, strict=True):
                watch = _Watch(state_dir)
                watch.start()
                try:
                    r = _wsl("/bin/sh", "/opt/agnobet/sandbox.sh", stdin=base64.b64encode(piece), timeout=timeout)
                except subprocess.TimeoutExpired:
                    raise WslZeekError("zeek_timeout", f"{timeout}s") from None
                finally:
                    watch.stop.set()
                    watch.join(5)
                stderr = r.stderr.decode(errors="replace")
                diag = parse_stderr(stderr)
                if watch.tripped:
                    raise WslZeekError("host_memory_reserve", watch.tripped)
                if r.returncode != 0 or diag["zeek_exit"] != 0:
                    raise WslZeekError("zeek_failed", f"exit {r.returncode}; {stderr[-300:]}")
                if diag["oom_kill"]:
                    raise WslZeekError("zeek_oom_killed")
                logs = extract_logs(r.stdout, part_dir)
                diags.append(diag)
                consoles.append(stderr)
                if watch.min_ram is not None:
                    min_ram = watch.min_ram if min_ram is None else min(min_ram, watch.min_ram)
            if len(pieces) > 1:
                logs = merge_logs(part_dirs, dest)
        finally:
            if len(pieces) > 1:
                for part_dir in part_dirs:
                    shutil.rmtree(part_dir, ignore_errors=True)
        (dest / "engine-console.txt").write_text("\n".join(consoles), encoding="utf-8")
        peaks = [d["memory_peak_bytes"] for d in diags if d["memory_peak_bytes"] is not None]
        pids = [d["pids_peak"] for d in diags if d["pids_peak"] is not None]
        cpus = [d["cpu_usage_usec"] for d in diags if d["cpu_usage_usec"] is not None]
        diag = {"memory_peak_bytes": max(peaks) if peaks else None, "pids_peak": max(pids) if pids else None,
                "cpu_usage_usec": sum(cpus) if cpus else None, "oom_kill": sum(d["oom_kill"] or 0 for d in diags)}
    finally:
        terminate()
    return {"version": ENGINE_VERSION, "status": "succeeded", "exit_code": 0, "pieces": len(pieces),
            "duration_s": round(time.perf_counter() - t0, 3), "log_files": logs, "error_code": None,
            "platform": "wsl2-linux", "distribution": DISTRO, "image_manifest_digest": IMAGE_MANIFEST,
            "pins": pins, "memory_peak_bytes": diag["memory_peak_bytes"], "pids_peak": diag["pids_peak"],
            "cpu_usage_usec": diag["cpu_usage_usec"], "oom_kill": diag["oom_kill"],
            "memory_limit_bytes": 512 * 1024**2, "free_ram_before_vm": ram_before_vm,
            "free_ram_vm_up": ram_vm_up, "free_ram_min_during_run": min_ram}


def analyze(pcap, runs_dir, *, origin, classification, display_name=None, zeek=run_zeek, suricata=ns.analyze):
    """Zeek (WSL) and native Suricata on one recorded PCAP, published as one run. Zeek runs first; if it
    fails nothing is published. The manifest is replaced atomically once the Zeek logs are in place."""
    if origin not in EVIDENCE_ORIGINS:
        raise ValueError(f"WSL Zeek analyses recorded PCAPs only; origin {origin!r} is not offline")
    runs_dir = Path(runs_dir)
    # Engine output is always staged inside the profile with its inherited ACL, never in a 0o700 mkdtemp
    # directory (protected DACL, unreadable from the person's normal session when created elevated).
    runs_dir.parent.mkdir(parents=True, exist_ok=True)
    with ns.inherited_staging_dir(runs_dir.parent) as tmp:
        staged = Path(tmp) / "zeek"
        engine = zeek(Path(pcap), staged, runs_dir.parent)
        run_dir = suricata(pcap, runs_dir, origin=origin, classification=classification, display_name=display_name)
        shutil.move(str(staged), str(run_dir / "zeek"))
    manifest_path = run_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["engines"]["zeek"] = engine
    tmp_manifest = run_dir / "manifest.json.tmp"
    tmp_manifest.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    os.replace(tmp_manifest, manifest_path)
    return run_dir
