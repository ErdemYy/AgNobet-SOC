"""Read-only Npcap security preflight (Phase 4F).

The isolated loopback lab may capture only when the installed Npcap matches the reviewed configuration:

* Npcap 1.89 (``NpcapInst`` uninstall entry, 32-bit registry view: the installer is 32-bit);
* ``AdminOnly=1`` (only elevated processes may open adapters), ``LoopbackSupport=1`` (the lab adapter exists),
  ``WinPcapCompatible=0`` (no legacy WinPcap API surface);
* the ``npcap`` driver service in state Running.

The driver reads its settings from ``HKLM\\SYSTEM\\CurrentControlSet\\Services\\npcap\\Parameters`` (native view);
the installer also records ``AdminOnly`` / ``WinPcapCompatible`` under ``SOFTWARE\\Npcap`` (WOW6432Node). Both are
read; the driver values decide, and a disagreement between the two views is itself a refusal.

Nothing here writes the registry, starts or stops a service, opens an adapter or captures a packet. The service
state is read through the Service Control Manager (``SERVICE_QUERY_STATUS``), without starting a process.
"""

from __future__ import annotations

import ctypes
import sys

EXPECTED_VERSION = "1.89"
EXPECTED = {"AdminOnly": 1, "LoopbackSupport": 1, "WinPcapCompatible": 0}
REASON = {"AdminOnly": "npcap_admin_only_disabled", "LoopbackSupport": "npcap_loopback_disabled",
          "WinPcapCompatible": "npcap_winpcap_compatible_enabled"}
SOFTWARE_KEY = r"SOFTWARE\Npcap"
DRIVER_KEY = r"SYSTEM\CurrentControlSet\Services\npcap\Parameters"
UNINSTALL_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\NpcapInst"
SERVICE_STATES = {1: "Stopped", 2: "StartPending", 3: "StopPending", 4: "Running", 5: "ContinuePending",
                  6: "PausePending", 7: "Paused"}
REASONS = ("npcap_not_installed", "npcap_version_unexpected", "npcap_admin_only_disabled", "npcap_loopback_disabled",
           "npcap_winpcap_compatible_enabled", "npcap_service_not_running", "npcap_registry_views_disagree",
           "npcap_state_unknown")


def _read_key(path: str, names, view: str) -> dict | None:
    """Values of ``names`` under HKLM\\``path`` in the 32- or 64-bit view; None when the key is absent."""
    import winreg

    flag = winreg.KEY_WOW64_32KEY if view == "32" else winreg.KEY_WOW64_64KEY
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0, winreg.KEY_READ | flag)
    except FileNotFoundError:
        return None
    out = {}
    with key:
        for name in names:
            try:
                out[name] = winreg.QueryValueEx(key, name)[0]
            except FileNotFoundError:
                out[name] = None
    return out


def _service_state(name: str = "npcap") -> str:
    """'Running', 'Stopped', ... or 'missing'. Query-only access to the Service Control Manager."""
    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    advapi.OpenSCManagerW.restype = ctypes.c_void_p
    advapi.OpenServiceW.restype = ctypes.c_void_p
    advapi.OpenServiceW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32]
    advapi.CloseServiceHandle.argtypes = [ctypes.c_void_p]
    advapi.QueryServiceStatus.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

    class ServiceStatus(ctypes.Structure):
        _fields_ = [(f, ctypes.c_uint32) for f in ("type", "state", "accepted", "exit", "svc_exit", "check", "wait")]

    scm = advapi.OpenSCManagerW(None, None, 0x0001)          # SC_MANAGER_CONNECT
    if not scm:
        raise OSError(ctypes.get_last_error(), "OpenSCManager failed")
    try:
        svc = advapi.OpenServiceW(scm, name, 0x0004)          # SERVICE_QUERY_STATUS
        if not svc:
            if ctypes.get_last_error() == 1060:               # ERROR_SERVICE_DOES_NOT_EXIST
                return "missing"
            raise OSError(ctypes.get_last_error(), "OpenService failed")
        try:
            status = ServiceStatus()
            if not advapi.QueryServiceStatus(svc, ctypes.byref(status)):
                raise OSError(ctypes.get_last_error(), "QueryServiceStatus failed")
            return SERVICE_STATES.get(status.state, f"state_{status.state}")
        finally:
            advapi.CloseServiceHandle(svc)
    finally:
        advapi.CloseServiceHandle(scm)


def read_state() -> dict:
    """Raw, read-only observation of this machine. Raises OSError when Windows cannot be asked."""
    if sys.platform != "win32":
        raise OSError("npcap_preflight_requires_windows")
    install = _read_key(UNINSTALL_KEY, ("DisplayVersion",), "32") or _read_key(UNINSTALL_KEY, ("DisplayVersion",), "64")
    software = _read_key(SOFTWARE_KEY, ("AdminOnly", "WinPcapCompatible"), "32")
    if software is None:
        software = _read_key(SOFTWARE_KEY, ("AdminOnly", "WinPcapCompatible"), "64")
    driver = _read_key(DRIVER_KEY, ("AdminOnly", "LoopbackSupport", "WinPcapCompatible", "DltNull"), "64")
    return {"version": (install or {}).get("DisplayVersion"), "software": software, "driver": driver,
            "service": _service_state()}


def evaluate(raw: dict) -> dict:
    """PASS only when every expected value is observed; each failure is named. Never raises."""
    driver, software = raw.get("driver"), raw.get("software") or {}
    reasons, checks = [], []

    def check(cid, expected, actual, reason):
        ok = actual == expected
        checks.append({"id": cid, "expected": expected, "actual": actual, "ok": ok})
        if not ok and reason not in reasons:
            reasons.append(reason)

    if raw.get("version") is None and driver is None and raw.get("service") in (None, "missing"):
        reasons.append("npcap_not_installed")
        checks.append({"id": "installed", "expected": True, "actual": False, "ok": False})
    else:
        check("version", EXPECTED_VERSION, raw.get("version"), "npcap_version_unexpected")
        for name, expected in EXPECTED.items():
            check(name, expected, (driver or {}).get(name), REASON[name])
            sw = software.get(name)
            if sw is not None and driver is not None and driver.get(name) is not None and sw != driver.get(name):
                checks.append({"id": f"{name}.views", "expected": driver.get(name), "actual": sw, "ok": False})
                if "npcap_registry_views_disagree" not in reasons:
                    reasons.append("npcap_registry_views_disagree")
        check("service", "Running", raw.get("service"), "npcap_service_not_running")
    return {"state": "PASS" if not reasons else "BLOCKED", "reasons": reasons, "checks": checks,
            "expected": {"version": EXPECTED_VERSION, **EXPECTED, "service": "Running"}, "readOnly": True}


def check(reader=read_state) -> dict:
    """The preflight result for this machine. A failure to read is BLOCKED (fail-closed), never PASS."""
    try:
        raw = reader()
    except (OSError, ValueError) as exc:
        return {"state": "BLOCKED", "reasons": ["npcap_state_unknown"], "checks": [],
                "error": type(exc).__name__, "readOnly": True,
                "expected": {"version": EXPECTED_VERSION, **EXPECTED, "service": "Running"}}
    return evaluate(raw)


__all__ = ["EXPECTED", "EXPECTED_VERSION", "REASONS", "check", "evaluate", "read_state"]
