"""Bind the launcher and its subprocess tree to the launcher lifetime."""

import ctypes as c
from ctypes import wintypes as w
import os

from windows_budget import ExtendedLimit, MIB

API = c.WinDLL("kernel32", use_last_error=True)
API.CreateJobObjectW.argtypes = [w.LPVOID, w.LPCWSTR]
API.CreateJobObjectW.restype = w.HANDLE
API.SetInformationJobObject.argtypes = [w.HANDLE, c.c_int, w.LPVOID, w.DWORD]
API.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
API.GetCurrentProcess.restype = w.HANDLE
API.CloseHandle.argtypes = [w.HANDLE]


def create(memory, kill_on_close=True, may_leave=False):
    handle = API.CreateJobObjectW(None, None)
    if not handle:
        raise c.WinError(c.get_last_error())
    limits = ExtendedLimit()
    limits.basic.flags = 0x200 | (
        0x2000 if kill_on_close else 0
    )  # job memory, kill on last handle close
    limits.basic.flags |= 0x800 if may_leave else 0  # a child may be started outside, if it asks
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


class _Accounting(c.Structure):  # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION; times in 100 ns
    _fields_ = [
        ("user", c.c_longlong),
        ("kernel", c.c_longlong),
        ("period_user", c.c_longlong),
        ("period_kernel", c.c_longlong),
        ("faults", w.DWORD),
        ("processes", w.DWORD),
        ("active", w.DWORD),
        ("terminated", w.DWORD),
    ]


class _CpuRate(c.Structure):  # JOBOBJECT_CPU_RATE_CONTROL_INFORMATION
    _fields_ = [("flags", w.DWORD), ("rate", w.DWORD)]


def cpu_seconds(job):
    """Processor time that all processes of the job have used so far."""
    told = _Accounting()
    if not API.QueryInformationJobObject(job, 1, c.byref(told), c.sizeof(told), None):
        return None
    return (told.user + told.kernel) / 1e7


def limit_cpu(job, cores):
    """A hard limit for the whole job, in logical processors. Windows makes it wait, not end."""
    rate = max(1, min(10_000, round(10_000 * cores / (os.cpu_count() or 1))))
    limits = _CpuRate(0x1 | 0x4, rate)  # enable, hard cap
    if not API.SetInformationJobObject(job, 15, c.byref(limits), c.sizeof(limits)):
        raise c.WinError(c.get_last_error())


def assign(job, process):
    if not API.AssignProcessToJobObject(job, process):
        raise c.WinError(c.get_last_error())


LAUNCHER_MIB = 1152  # shared by the server, the web server, the capture and every analysis
WEB_MIB = 640  # the web server alone: its 448 MiB heap and what Node keeps beside it


def bind_launcher():
    """One memory limit and one end for everything the application starts itself.

    The browser is no part of the application. It is started outside (``least_privilege.open_url``):
    inside, a whole browser counted against this limit, and when it was full the server and the web
    server failed in the same moment (MASTER-18). Closing the application also closed the browser."""
    job = create(LAUNCHER_MIB, may_leave=True)
    try:
        assign(job, API.GetCurrentProcess())
    except OSError:
        API.CloseHandle(job)
        raise
    # Keep the non-inheritable handle open until Windows tears down this process.
    return job
