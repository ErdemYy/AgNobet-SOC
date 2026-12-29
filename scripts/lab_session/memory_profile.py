r"""Memory, handles, CPU and answer times of a packaged candidate (MASTER-18). Loopback only.

    python scripts/lab_session/memory_profile.py <kit> <new profile> <out.json> [no-heap]

The kit is started as a person starts it, without a browser. Its own process tree is read through
Windows every 0.2 seconds: at start, idle without a page, while status is asked repeatedly, and with
the main pages open one after another in an unprivileged Edge that is not a child of the product.
Nothing is captured, no lab run is started and no memory is filled. No other process is touched or
named. The V8 heap is read once through the web server's own inspector, on this computer.
"""

import ctypes as c
import json
import os
import re
import statistics
import subprocess
import sys
import threading
import time
from ctypes import wintypes as w
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "deploy/professor-demo")]
from restart import Client  # noqa: E402
from windows_budget import Performance  # noqa: E402

MIB = 2**20
K, P = c.WinDLL("kernel32", use_last_error=True), c.WinDLL("psapi")
K.CreateToolhelp32Snapshot.restype = K.OpenProcess.restype = w.HANDLE
K.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
K.CloseHandle.argtypes = [w.HANDLE]
API = ("/api/v1/live/engines", "/api/v1/live/snapshot", "/api/v1/windows/ids", "/health/ready")
PAGES = ("live", "live/traffic", "devices", "threats", "ml", "sensors", "command-center")


class Entry(c.Structure):
    _fields_ = [
        ("size", w.DWORD),
        ("usage", w.DWORD),
        ("pid", w.DWORD),
        ("heap", c.c_size_t),
        ("module", w.DWORD),
        ("threads", w.DWORD),
        ("parent", w.DWORD),
        ("priority", w.LONG),
        ("flags", w.DWORD),
        ("name", w.WCHAR * 260),
    ]


class Memory(c.Structure):
    _fields_ = [("cb", w.DWORD), ("faults", w.DWORD)] + [
        (n, c.c_size_t)
        for n in ("peak_ws", "ws", "q1", "q2", "q3", "q4", "pagefile", "peak_private", "private")
    ]


def system():
    v = Performance(cb=c.sizeof(Performance))
    P.GetPerformanceInfo(c.byref(v), v.cb)
    mib = v.page / MIB
    return {
        "availableMiB": round(v.available * mib),
        "commitLimitMiB": round(v.limit * mib),
        "commitMiB": round(v.commit * mib),
        "commitFreeMiB": round((v.limit - v.commit) * mib),
    }


def tree(root):
    """The product's own processes: name, memory, CPU seconds, threads and handles."""
    snap, entry, rows = w.HANDLE(K.CreateToolhelp32Snapshot(2, 0)), Entry(size=c.sizeof(Entry)), []
    more = K.Process32FirstW(snap, c.byref(entry))
    while more:
        rows.append((entry.pid, entry.parent, entry.name, entry.threads))
        more = K.Process32NextW(snap, c.byref(entry))
    K.CloseHandle(snap)
    own, grown = {root}, True
    while grown:
        grown = False
        for pid, parent, *_ in rows:
            if parent in own and pid not in own:
                own.add(pid)
                grown = True
    out = []
    for pid, _, name, threads in rows:
        if pid not in own or name.lower() in ("cmd.exe", "conhost.exe"):
            continue
        h = w.HANDLE(K.OpenProcess(0x1000, False, pid))
        if not h:
            continue
        m, n, t = Memory(cb=c.sizeof(Memory)), w.DWORD(), [w.FILETIME() for _ in range(4)]
        P.GetProcessMemoryInfo(h, c.byref(m), m.cb)
        K.GetProcessHandleCount(h, c.byref(n))
        K.GetProcessTimes(h, *(c.byref(x) for x in t))
        K.CloseHandle(h)
        cpu = sum((x.dwHighDateTime << 32 | x.dwLowDateTime) for x in t[2:]) / 1e7
        out.append(
            {
                "pid": pid,
                "name": name.lower(),
                "wsMiB": m.ws / MIB,
                "privateMiB": m.private / MIB,
                "peakPrivateMiB": m.peak_private / MIB,
                "threads": threads,
                "handles": n.value,
                "cpu": cpu,
            }
        )
    return out


class Watch:
    def __init__(self, root):
        self.root, self.part, self.rows, self.on = root, "start", [], True
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        while self.on:
            self.rows.append((self.part, time.monotonic(), tree(self.root)))
            time.sleep(0.2)

    def phase(self, name):
        rows = [r for r in self.rows if r[0] == name and r[2]]
        found = {
            "seconds": round(rows[-1][1] - rows[0][1], 1),
            "processesMost": max(len(r[2]) for r in rows),
            "sumPrivatePeakMiB": round(max(sum(p["privateMiB"] for p in r[2]) for r in rows), 1),
            "sumPrivateEndMiB": round(sum(p["privateMiB"] for p in rows[-1][2]), 1),
        }
        for kind in ("python.exe", "node.exe"):
            seen = [[p for p in r[2] if p["name"] == kind] for r in rows]
            seen = [s for s in seen if s]
            if not seen:
                continue
            first, last = seen[0], seen[-1]
            found[kind[:-4]] = {
                "processes": max(len(s) for s in seen),
                "privateStartMiB": round(sum(p["privateMiB"] for p in first), 1),
                "privateEndMiB": round(sum(p["privateMiB"] for p in last), 1),
                "privatePeakMiB": round(max(sum(p["privateMiB"] for p in s) for s in seen), 1),
                "workingSetEndMiB": round(sum(p["wsMiB"] for p in last), 1),
                "threadsEnd": sum(p["threads"] for p in last),
                "handlesEnd": sum(p["handles"] for p in last),
                "cpuSeconds": round(sum(p["cpu"] for p in last) - sum(p["cpu"] for p in first), 2),
            }
        return found


def heap(node, pid):
    done = subprocess.run(  # noqa: S603
        [str(node), str(HERE / "node_heap.cjs"), str(pid)], capture_output=True, timeout=30
    )
    try:
        return json.loads(done.stdout)
    except ValueError:
        return {"error": "not measured"}


def main(kit, profile, out, *parts):
    if profile.exists() or out.exists():
        raise SystemExit("profile and output must be new")
    found, begun = {"schema": "agnobet-memory-profile-v1", "before": system()}, time.monotonic()
    p = subprocess.Popen(  # noqa: S603
        [  # noqa: S607
            "cmd.exe",
            "/c",
            str(kit / "Agnobet-Professional-SOC.cmd"),
            "--no-browser",
            "--profile",
            str(profile),
        ],
        cwd=kit,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    watch, said, up, words = Watch(p.pid), [], threading.Event(), {}

    def read():
        for raw in p.stdout:
            line = raw.decode("utf-8", "replace")
            if m := re.match(r"(admin|analyst): (\S{10,})", line):
                words[m[1]] = m[2]
            else:
                said.append(line.rstrip())
            if "Ctrl+C" in line:
                up.set()

    threading.Thread(target=read, daemon=True).start()
    try:
        if not up.wait(60):
            raise SystemExit("not started: " + " | ".join(said[-4:]))
        found["startSeconds"] = round(time.monotonic() - begun, 1)
        watch.part = "idle"
        time.sleep(30)
        watch.part = "status"
        admin, times = Client("admin", words["admin"]), {}
        for i in range(240):
            path, t = API[i % len(API)], time.perf_counter()
            status, _, _ = admin.call("GET", path)
            times.setdefault(path, []).append((time.perf_counter() - t) * 1000)
            found.setdefault("answers", {}).setdefault(path, {}).setdefault(str(status), 0)
            found["answers"][path][str(status)] += 1
            time.sleep(0.11)
        found["answerMs"] = {
            k: {
                "median": round(statistics.median(v), 1),
                "p95": round(sorted(v)[int(len(v) * 0.95)], 1),
                "worst": round(max(v), 1),
            }
            for k, v in times.items()
        }
        watch.part = "pages"
        env = os.environ | {"AGNOBET_ADMIN": words["admin"]}
        drive = subprocess.run(  # noqa: S603
            ["node", str(HERE / "memory_pages.cjs"), *PAGES],  # noqa: S607
            env=env,
            capture_output=True,
            timeout=240,
        )
        found["browser"] = (
            json.loads(drive.stdout)
            if drive.returncode == 0
            else {"error": drive.stderr.decode("utf-8", "replace")[-600:]}
        )
        watch.part = "after"
        web = [x["pid"] for x in tree(p.pid) if x["name"] == "node.exe"]
        if "no-heap" not in parts:
            found["v8"] = heap(kit / "app/node/node.exe", web[0])
        time.sleep(15)
        found["during"] = system()
        watch.part = "end"
        admin = Client("admin", words["admin"])  # the browser signed in after the first one
        found["shutdown"] = admin.call("POST", "/api/v1/windows/shutdown", {})[0]
        asked = time.monotonic()
        try:
            found["exit"] = p.wait(60)
        except subprocess.TimeoutExpired:
            found["exit"], found["stillThere"] = None, [x["name"] for x in tree(p.pid)]
        found["stopSeconds"] = round(time.monotonic() - asked, 1)
        found["phases"] = {k: watch.phase(k) for k in ("start", "idle", "status", "pages", "after")}
    finally:
        watch.on = False
        if p.poll() is None:
            for x in tree(p.pid):
                subprocess.run(["taskkill", "/F", "/PID", str(x["pid"])], capture_output=True)  # noqa: S603, S607
    found["said"] = [x for x in said if "stopped" in x or "Error" in x]
    out.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(found, indent=1))


if __name__ == "__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:4]), *sys.argv[4:])
