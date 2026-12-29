"""AI-01A. Memory and disk guards for local research runs (Windows; no extra dependency)."""

import ctypes
import multiprocessing as mp
import shutil
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any


class ResourceLimit(RuntimeError):
    pass


class _Memory(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
        (n, ctypes.c_ulonglong) for n in ("total", "free", "a", "b", "c", "d", "e")
    ]


class _Process(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
        (n, ctypes.c_size_t) for n in ("peak", "rss", "a", "b", "c", "d", "e", "f")
    ]


def free_ram() -> int:
    if sys.platform != "win32":
        raise OSError("Windows only")
    state = _Memory(length=ctypes.sizeof(_Memory))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state))
    return int(state.free)


def peak_rss() -> int:
    if sys.platform != "win32":
        raise OSError("Windows only")
    state = _Process(cb=ctypes.sizeof(_Process))
    current = ctypes.windll.kernel32.GetCurrentProcess
    current.restype = ctypes.c_void_p
    ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(current()), ctypes.byref(state), state.cb
    )
    return int(state.peak)


def require(folder: Path, ram: int, disk: int) -> dict[str, float]:
    """Refuse to start a step below the limits."""
    folder.mkdir(parents=True, exist_ok=True)
    memory, space = free_ram(), shutil.disk_usage(folder).free
    if memory < ram:
        raise ResourceLimit(f"free RAM {memory >> 20} MiB is below {ram >> 20} MiB")
    if space < disk:
        raise ResourceLimit(f"free disk {space >> 20} MiB is below {disk >> 20} MiB")
    return {"freeRamGiB": round(memory / 2**30, 2), "freeDiskGiB": round(space / 2**30, 2)}


def _child(pipe: Any, job: Callable[..., Any], args: tuple[Any, ...]) -> None:
    before = peak_rss()
    begun = time.perf_counter()
    try:
        result = job(*args)
        seconds = time.perf_counter() - begun
        pipe.send((True, result, seconds, before, peak_rss()))
    except Exception as exc:  # handed to the parent, which raises
        pipe.send((False, f"{type(exc).__name__}: {exc}", 0.0, before, peak_rss()))


def guarded(
    job: Callable[..., Any], *args: Any, ram: int, max_seconds: float = 600.0
) -> tuple[Any, dict[str, Any]]:
    """Run one job in its own process; end that process if memory or time runs out."""
    context = mp.get_context("spawn")
    ours, theirs = context.Pipe(duplex=False)
    child = context.Process(target=_child, args=(theirs, job, args))
    child.start()
    theirs.close()
    begun, lowest = time.perf_counter(), free_ram()
    try:
        while not ours.poll(0.1):
            lowest = min(lowest, free_ram())
            if lowest < ram:
                raise ResourceLimit("stopped: free RAM fell below the limit")
            if time.perf_counter() - begun > max_seconds:
                raise ResourceLimit("stopped: time limit")
            if not child.is_alive() and not ours.poll(0.5):
                raise RuntimeError("research job ended without a result")
        ok, result, seconds, before, peak = ours.recv()
    finally:
        if child.is_alive():
            child.join(5)
        if child.is_alive():
            child.terminate()
        ours.close()
    if not ok:
        raise RuntimeError(result)
    return result, {
        "seconds": round(seconds, 3),
        "peakRssMiB": round(peak / 2**20, 1),
        "startRssMiB": round(before / 2**20, 1),
        "lowestFreeRamGiB": round(lowest / 2**30, 2),
    }
