"""Bind the launcher and its subprocess tree to the launcher lifetime."""

import ctypes as c
from ctypes import wintypes as w

from windows_budget import ExtendedLimit, MIB

API = c.WinDLL("kernel32", use_last_error=True)
API.CreateJobObjectW.argtypes = [w.LPVOID, w.LPCWSTR]
API.CreateJobObjectW.restype = w.HANDLE
API.SetInformationJobObject.argtypes = [w.HANDLE, c.c_int, w.LPVOID, w.DWORD]
API.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
API.GetCurrentProcess.restype = w.HANDLE
API.CloseHandle.argtypes = [w.HANDLE]


def create(memory, kill_on_close=True):
    handle = API.CreateJobObjectW(None, None)
    if not handle:
        raise c.WinError(c.get_last_error())
    limits = ExtendedLimit()
    limits.basic.flags = 0x200 | (0x2000 if kill_on_close else 0)  # job memory, kill on last handle close
    limits.job_memory = memory * MIB
    if not API.SetInformationJobObject(handle, 9, c.byref(limits), c.sizeof(limits)):
        error = c.WinError(c.get_last_error())
        API.CloseHandle(handle)
        raise error
    return handle


API.QueryInformationJobObject.argtypes = [w.HANDLE, c.c_int, w.LPVOID, w.DWORD, w.LPVOID]


def peak_bytes(job):
    """Peak committed memory of all processes in the job (JOBOBJECT_EXTENDED_LIMIT_INFORMATION.PeakJobMemoryUsed)."""
    limits = ExtendedLimit()
    if not API.QueryInformationJobObject(job, 9, c.byref(limits), c.sizeof(limits), None):
        return None
    return int(limits.job_peak)


def assign(job, process):
    if not API.AssignProcessToJobObject(job, process):
        raise c.WinError(c.get_last_error())


def bind_launcher():
    job = create(1152)
    try:
        assign(job, API.GetCurrentProcess())
    except OSError:
        API.CloseHandle(job)
        raise
    # Keep the non-inheritable handle open until Windows tears down this process.
    return job
