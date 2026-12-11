"""Who may start a real engine during tests, and only then.

Unit tests never start WSL, Docker, dumpcap/tshark or the native Suricata binary. The root ``conftest.py``
blocks those programs at process creation. A test can reach a real engine only when all of these hold:

* the test carries the ``real_engine`` marker;
* ``AGNOBET_REAL_ENGINES=1`` (on its own this grants nothing);
* ``AGNOBET_REAL_ENGINES_CONSENT`` names a consent file written by ``run_real_engine_tests.py`` after the
  person typed the approval phrase, and ``AGNOBET_REAL_ENGINES_TOKEN`` hashes to the file's token;
* the consent is unexpired (at most 30 minutes), names the engines, is fixture-only and network-free;
* the isolation gates pass right now: Docker Desktop is not running and enough memory is available
  (Zeek: the unchanged 5.5 GiB WSL gate; Suricata: the 2 GiB host reserve).

Capture tools (dumpcap, tshark) and Docker are never allowed in tests, with or without consent.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

PURPOSE = "real_engine_tests"
APPROVAL_PHRASE = "I approve real engine fixture tests"
MAX_TTL_S = 30 * 60
ENGINES = {"suricata": ("suricata",), "zeek": ("wsl",)}
NEVER = frozenset({"dumpcap", "tshark", "docker", "docker desktop", "com.docker.backend", "com.docker.cli",
                   "dockerd", "wslservice", "manage-bde"})
GIB = 1024**3
ZEEK_GATE = int(5.5 * GIB)
HOST_RESERVE = 2 * GIB


class RealEngineBlocked(PermissionError):
    """A test tried to start a program it is not authorised to start."""


def program_name(args, executable=None) -> str:
    """Lower-case base name without .exe of the program a Popen call would start."""
    target = executable
    if target is None:
        if isinstance(args, (list, tuple)):
            target = args[0] if args else ""
        else:
            text = str(args).strip()
            target = text[1:].split('"', 1)[0] if text.startswith('"') else text.split(" ", 1)[0]
    name = os.path.basename(os.fspath(target)).lower()
    return name[:-4] if name.endswith(".exe") else name


def available_bytes() -> int | None:
    class MemoryStatus(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    try:
        status = MemoryStatus()
        status.dwLength = ctypes.sizeof(MemoryStatus)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return None
        return int(status.ullAvailPhys)
    except (AttributeError, OSError):
        return None


def docker_desktop_running(run=subprocess.run) -> bool | None:
    """Read-only process listing. None when it cannot be read (treated as a failed gate)."""
    try:
        out = run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=20,
                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return None
    names = {line.split('","', 1)[0].strip('"').lower() for line in out.stdout.splitlines() if line}
    return any(n.startswith(("docker desktop", "com.docker")) for n in names)


def write_consent(path: Path, engines: list[str], phrase: str, *, ttl_s: int = MAX_TTL_S, now=time.time) -> str:
    """Record a person's approval. Returns the token the runner passes to pytest; only its hash is stored."""
    if phrase != APPROVAL_PHRASE:
        raise RealEngineBlocked("approval_phrase_mismatch")
    if not engines or set(engines) - set(ENGINES):
        raise RealEngineBlocked("engines_invalid")
    if not 0 < ttl_s <= MAX_TTL_S:
        raise RealEngineBlocked("ttl_invalid")
    token = os.urandom(24).hex()
    t = now()
    body = {"purpose": PURPOSE, "engines": sorted(set(engines)), "input": "lab_fixture_only", "network": "none",
            "capture": "never", "docker": "never", "created_at": t, "expires_at": t + ttl_s,
            "token_sha256": hashlib.sha256(token.encode()).hexdigest()}
    Path(path).write_text(json.dumps(body, indent=1), encoding="utf-8")
    return token


def authorization(env=None, *, now=time.time, memory=available_bytes, docker=docker_desktop_running) -> dict:
    """Which engines tests may start right now. Never raises; a refusal carries its reason."""
    env = os.environ if env is None else env
    denied = lambda reason: {"engines": frozenset(), "reason": reason}  # noqa: E731
    if env.get("AGNOBET_REAL_ENGINES") != "1":
        return denied("real_engines_not_requested")
    path, token = env.get("AGNOBET_REAL_ENGINES_CONSENT"), env.get("AGNOBET_REAL_ENGINES_TOKEN")
    if not path or not token:
        return denied("scoped_consent_missing")
    try:
        consent = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return denied("scoped_consent_unreadable")
    if (consent.get("purpose") != PURPOSE or consent.get("input") != "lab_fixture_only"
            or consent.get("network") != "none" or consent.get("capture") != "never"
            or consent.get("docker") != "never"):
        return denied("scoped_consent_scope_invalid")
    if hashlib.sha256(token.encode()).hexdigest() != consent.get("token_sha256"):
        return denied("scoped_consent_token_mismatch")
    t = now()
    created, expires = consent.get("created_at"), consent.get("expires_at")
    if not isinstance(created, (int, float)) or not isinstance(expires, (int, float)):
        return denied("scoped_consent_scope_invalid")
    if expires - created > MAX_TTL_S or not created <= t < expires:
        return denied("scoped_consent_expired")
    engines = frozenset(consent.get("engines") or ())
    if not engines or engines - set(ENGINES):
        return denied("scoped_consent_scope_invalid")
    if docker() is not False:
        return denied("docker_desktop_running_or_unknown")
    free = memory()
    if free is None:
        return denied("memory_unknown")
    if free < (ZEEK_GATE if "zeek" in engines else HOST_RESERVE):
        return denied("memory_gate")
    return {"engines": engines, "reason": None}


def allowed_programs(auth: dict) -> frozenset[str]:
    return frozenset(p for e in auth["engines"] for p in ENGINES[e])
