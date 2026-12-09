"""Measure Windows capacity without contacting Docker or another project."""

import ctypes as c
from ctypes import wintypes as w
from dataclasses import dataclass
import shutil
import time

MIB = 1024**2
GIB = 1024**3
HOST_RESERVE = 2 * GIB
COMMIT_RESERVE = GIB
DISK_RESERVE = 512 * MIB
SERVER_LIMIT = 192 * MIB
# The first Chromium QA process tree reached 766 MiB summed peak working set.
# Budget its observed peak plus margin for a visible window.
DEMO_BUDGET = SERVER_LIMIT + 896 * MIB


class BudgetError(ValueError):
    pass


@dataclass(frozen=True)
class Snapshot:
    ram: int
    commit: int
    disk: int
    idle: int
    total: int


class Performance(c.Structure):
    _fields_ = [("cb", w.DWORD)] + [
        (name, c.c_size_t)
        for name in ("commit", "limit", "peak", "physical", "available", "cache", "kernel",
                     "paged", "nonpaged", "page")
    ] + [(name, w.DWORD) for name in ("handles", "processes", "threads")]


class BasicLimit(c.Structure):
    _fields_ = [
        ("process_time", c.c_int64), ("job_time", c.c_int64), ("flags", w.DWORD),
        ("min_working", c.c_size_t), ("max_working", c.c_size_t), ("processes", w.DWORD),
        ("affinity", c.c_size_t), ("priority", w.DWORD), ("schedule", w.DWORD),
    ]


class ExtendedLimit(c.Structure):
    _fields_ = [
        ("basic", BasicLimit), ("io", c.c_uint64 * 6), ("process_memory", c.c_size_t),
        ("job_memory", c.c_size_t), ("process_peak", c.c_size_t), ("job_peak", c.c_size_t),
    ]


def snapshot(state) -> Snapshot:
    values = Performance()
    values.cb = c.sizeof(values)
    if not c.windll.psapi.GetPerformanceInfo(c.byref(values), values.cb):
        raise BudgetError("Windows bellek ve commit bilgisi okunamadı.")
    idle, kernel, user = w.FILETIME(), w.FILETIME(), w.FILETIME()
    if not c.windll.kernel32.GetSystemTimes(c.byref(idle), c.byref(kernel), c.byref(user)):
        raise BudgetError("Windows CPU yükü ölçülemedi.")

    def count(value):
        return (value.dwHighDateTime << 32) | value.dwLowDateTime

    if values.page == 0 or values.limit < values.commit:
        raise BudgetError("Windows bellek ölçümü geçersiz.")
    return Snapshot(values.available * values.page, (values.limit - values.commit) * values.page,
                    shutil.disk_usage(state).free, count(idle), count(kernel) + count(user))


def cpu_between(first: Snapshot, last: Snapshot) -> float:
    elapsed, idle = last.total - first.total, last.idle - first.idle
    if elapsed <= 0 or not 0 <= idle <= elapsed:
        raise BudgetError("Windows CPU ölçümü geçersiz.")
    return 100 * (elapsed - idle) / elapsed


def startup_window(state) -> tuple[Snapshot, Snapshot]:
    first = snapshot(state)
    for _attempt in range(3):
        time.sleep(0.7)
        last = snapshot(state)
        try:
            cpu_between(first, last)
        except BudgetError:
            first = last
        else:
            return first, last
    raise BudgetError("Kararlı Windows CPU ölçümü alınamadı. Demoyu yeniden açın.")


def admit(first: Snapshot, last: Snapshot) -> None:
    if min(first.ram, last.ram) < HOST_RESERVE + DEMO_BUDGET + abs(first.ram - last.ram):
        raise BudgetError("Demo bütçesi ve Windows rezervi için yeterli boş RAM yok.")
    if min(first.commit, last.commit) < COMMIT_RESERVE + DEMO_BUDGET + abs(first.commit - last.commit):
        raise BudgetError("Windows commit payı demo açılışına yetmiyor.")
    if min(first.disk, last.disk) < DISK_RESERVE:
        raise BudgetError("Demo veri sürücüsünde en az 512 MiB boş alan gerekli.")
    if cpu_between(first, last) > 85:
        raise BudgetError("Windows CPU yükü yüksek. Yük düştüğünde demoyu yeniden açın.")


def keep_running(current: Snapshot) -> None:
    if current.ram < HOST_RESERVE or current.commit < COMMIT_RESERVE:
        raise BudgetError("Windows bellek rezervi azaldı. Demo güvenli biçimde durduruldu.")
    if current.disk < DISK_RESERVE:
        raise BudgetError("Disk rezervi azaldı. Demo güvenli biçimde durduruldu.")


def cap_server_memory():
    """Apply a per-process memory limit to the demo server's own Windows job."""
    api = c.WinDLL("kernel32", use_last_error=True)
    api.CreateJobObjectW.argtypes = [w.LPVOID, w.LPCWSTR]
    api.CreateJobObjectW.restype = w.HANDLE
    api.SetInformationJobObject.argtypes = [w.HANDLE, c.c_int, w.LPVOID, w.DWORD]
    api.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    api.GetCurrentProcess.restype = w.HANDLE
    api.CloseHandle.argtypes = [w.HANDLE]
    handle = api.CreateJobObjectW(None, None)
    limits = ExtendedLimit()
    limits.basic.flags = 0x100  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
    limits.process_memory = SERVER_LIMIT
    if not handle:
        raise BudgetError("Demo için Windows bellek sınırı oluşturulamadı.")
    try:
        if not api.SetInformationJobObject(handle, 9, c.byref(limits), c.sizeof(limits)):
            raise BudgetError("Demo için Windows bellek sınırı ayarlanamadı.")
        if not api.AssignProcessToJobObject(handle, api.GetCurrentProcess()):
            raise BudgetError("Bu Windows oturumunda demo bellek sınırı uygulanamadı.")
        api.QueryInformationJobObject.argtypes = [w.HANDLE, c.c_int, w.LPVOID, w.DWORD, w.LPVOID]
        actual = ExtendedLimit()
        if (not api.QueryInformationJobObject(handle, 9, c.byref(actual), c.sizeof(actual), None)
                or actual.process_memory != SERVER_LIMIT or not actual.basic.flags & 0x100):
            raise BudgetError("Windows demo bellek sınırı doğrulanamadı.")
    finally:
        api.CloseHandle(handle)
