r"""Long run of a packaged candidate without capture: resources, answer times, stream, browser.

    python scripts/lab_session/stability.py <kit> <new profile> <new out.json> [idle load rest]

The packaged server runs through ``state_server.py`` (no capture, no lab run, nothing sent) and one
unprivileged browser keeps /live open. The three numbers are minutes: without input, with
constructed records in sessions of at most eight minutes, and without input again (default 8 16 8).
Every ten seconds the launcher and the web server are measured from outside. CPU is reported as
per cent of one logical processor and of the whole machine. Other programs are not stopped, so the
answer times are those of a computer in ordinary use.
"""

import ctypes as c
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from ctypes import wintypes as w
from pathlib import Path

from restart import Client
from session import HERE, ROOT, lp, start_product

STEP, SESSION = 10, 480
PATHS = (
    "/api/v1/live/snapshot?view=runtime-v2",
    "/api/v1/windows/ids",
    "/api/v1/windows/live",
    "/api/v1/windows/ids/alerts?source=lab_live",
)
K = c.WinDLL("kernel32", use_last_error=True)
K.OpenProcess.restype = K.CreateToolhelp32Snapshot.restype = w.HANDLE
K.OpenProcess.argtypes = (w.DWORD, w.BOOL, w.DWORD)
K.CloseHandle.argtypes = (w.HANDLE,)


class Entry(c.Structure):
    _fields_ = (
        ("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD), ("heap", c.c_void_p),
        ("module", w.DWORD), ("threads", w.DWORD), ("parent", w.DWORD), ("priority", w.LONG),
        ("flags", w.DWORD), ("name", w.WCHAR * 260),
    )  # fmt: skip


class Memory(c.Structure):
    _fields_ = (
        ("size", w.DWORD), ("faults", w.DWORD),
        *((n, c.c_size_t) for n in ("peak", "working", "pp", "p", "np", "n", "page", "pagepeak",
                                    "private")),
    )  # fmt: skip


def processes():
    snapshot, entry = K.CreateToolhelp32Snapshot(2, 0), Entry(size=c.sizeof(Entry))
    try:
        more = K.Process32FirstW(w.HANDLE(snapshot), c.byref(entry))
        while more:
            yield entry.pid, entry.parent, entry.name.lower(), entry.threads
            more = K.Process32NextW(w.HANDLE(snapshot), c.byref(entry))
    finally:
        K.CloseHandle(snapshot)


def ticks(*values):
    return sum(v.dwHighDateTime << 32 | v.dwLowDateTime for v in values) / 1e7


def measure(handle):
    """CPU seconds so far, working set and private memory in MiB, open handles."""
    times, memory, handles = (
        [w.FILETIME() for _ in range(4)],
        Memory(size=c.sizeof(Memory)),
        w.DWORD(),
    )
    if not (
        K.GetProcessTimes(handle, *map(c.byref, times))
        and K.K32GetProcessMemoryInfo(handle, c.byref(memory), c.sizeof(memory))
        and K.GetProcessHandleCount(handle, c.byref(handles))
    ):
        raise OSError(c.get_last_error(), "a measured process is gone")
    return ticks(*times[2:]), memory.working / 2**20, memory.private / 2**20, handles.value


def machine():
    idle, kernel, user = (w.FILETIME() for _ in range(3))
    K.GetSystemTimes(c.byref(idle), c.byref(kernel), c.byref(user))
    return ticks(kernel, user), ticks(idle)


def quantile(values, share):
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(share * len(ordered)))], 2) if ordered else None


def summary(rows, answers):
    out = {"samples": len(rows)}
    for name in ("launcher", "web"):
        out[name] = {
            key: {"first": rows[0][name][key], "last": rows[-1][name][key],
                  "p50": quantile([r[name][key] for r in rows], 0.5),
                  "max": max(r[name][key] for r in rows)}
            for key in rows[0][name]
        }  # fmt: skip
    out["machineCpuPercent"] = quantile([r["machineCpuPercent"] for r in rows], 0.5)
    out["answersMs"] = {
        path: {"n": len(v), "p50": quantile(v, 0.5), "p95": quantile(v, 0.95),
               "max": quantile(v, 1)}
        for path, v in answers.items()
    }  # fmt: skip
    return out


def main(kit, profile, out, minutes=(8, 16, 8)):
    if profile.exists() or out.exists():
        raise SystemExit("profile and output must be new")
    begun = time.monotonic()
    product, passwords = start_product(kit.resolve(), profile.absolute(), HERE / "state_server.py")
    proof = {
        "mode": "stability", "label": "TEST / OFFLINE, no capture", "version": None,
        "startSeconds": round(time.monotonic() - begun, 2), "minutes": minutes, "phases": {},
    }  # fmt: skip
    browser, handles, page = None, {}, []
    say = lambda text: (product.stdin.write(f"{text}\n".encode()), product.stdin.flush())  # noqa: E731
    try:
        web = next(p for p, parent, name, _ in processes()
                   if parent == product.pid and name == "node.exe")  # fmt: skip
        pids = {"launcher": product.pid, "web": web}
        handles = {n: w.HANDLE(K.OpenProcess(0x1410, False, p)) for n, p in pids.items()}
        browser = lp.Popen(
            [shutil.which("node"), str(HERE / "stability.cjs")],
            cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW,
        )  # fmt: skip
        browser.stdin.write(json.dumps(passwords) + "\n")
        browser.stdin.flush()
        threading.Thread(
            target=lambda: page.extend(json.loads(x) for x in browser.stdout if x[0] == "{"),
            daemon=True,
        ).start()
        admin = Client("admin", passwords["admin"])
        proof["version"] = json.loads((kit / "RELEASE.json").read_text("utf-8")).get("version")
        cores, series, packets = os.cpu_count(), [], 0
        for phase, length in zip(("idle", "load", "rest"), minutes, strict=True):
            rows, answers = [], {p: [] for p in PATHS}
            end, session = time.monotonic() + 60 * length, None
            before, system = {n: measure(h)[0] for n, h in handles.items()}, machine()
            clock = time.monotonic()
            while (now := time.monotonic()) < end:
                if phase == "load" and (session is None or now - session > SESSION):
                    if session is not None:
                        say("stop")
                        time.sleep(3)
                    say("normal")
                    session = now
                time.sleep(max(0.0, STEP - (time.monotonic() - clock)))
                for path in PATHS:
                    t = time.perf_counter()
                    body = admin.get(path)
                    answers[path].append((time.perf_counter() - t) * 1e3)
                    if path == PATHS[1] and body["liveCapture"]["pipeline"]:
                        packets = body["liveCapture"]["pipeline"]["packets"]
                count = {p: n for p, _, _, n in processes()}
                span, clock = time.monotonic() - clock, time.monotonic()
                row, after = {"minute": round((clock - begun) / 60, 2)}, machine()
                for name, handle in handles.items():
                    cpu, working, private, opened = measure(handle)
                    core = 100 * (cpu - before[name]) / span
                    before[name] = cpu
                    row[name] = {
                        "corePercent": round(core, 2), "machinePercent": round(core / cores, 2),
                        "workingMiB": round(working, 1), "privateMiB": round(private, 1),
                        "handles": opened, "threads": count[pids[name]],
                    }  # fmt: skip
                total, idle = (a - b for a, b in zip(after, system, strict=True))
                row["machineCpuPercent"], system = round(100 * (1 - idle / total), 1), after
                rows.append(row)
            if phase == "load":
                proof["packetsInLastSession"] = packets
                say("stop")
                time.sleep(3)
            proof["phases"][phase] = summary(rows, answers)
            series += [{"phase": phase} | r for r in rows]
        proof["logicalProcessors"] = cores
        browser.stdin.write("end\n")
        browser.stdin.flush()
        proof["browserExit"] = browser.wait(60)
        t = time.monotonic()
        proof["shutdown"] = admin.call("POST", "/api/v1/windows/shutdown", {})[0]
        proof["productExit"] = product.wait(40)
        proof["stopSeconds"] = round(time.monotonic() - t, 2)
        proof["page"] = page[-1]
        proof["minutesMeasured"] = round((time.monotonic() - begun) / 60, 1)
        proof["ok"] = (proof["browserExit"], proof["shutdown"], proof["productExit"]) == (0, 204, 0)
        proof["series"] = series
    finally:
        for handle in handles.values():
            K.CloseHandle(handle)
        for child in (browser, product):  # only processes started here
            if child is not None and child.poll() is None:
                child.kill()
        out.write_text(json.dumps(proof, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in proof.items() if k != "series"}))
    return 0 if proof.get("ok") else 1


if __name__ == "__main__":
    if len(sys.argv) not in (4, 7):
        raise SystemExit(__doc__)
    sys.exit(
        main(
            *map(Path, sys.argv[1:4]), *([tuple(map(float, sys.argv[4:]))] if sys.argv[4:] else [])
        )
    )
