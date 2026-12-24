"""Three normal starts of a package on isolated loopback: two complete, one is stopped.

    python scripts/lab_session/loopback.py <kit> <zip> <ledger.json> <new folder> \\
        --user-approved-normal-runs

This captures loopback traffic, so it needs the user's approval for exactly this package. Only the
product's ``normal`` scenario runs. Every start is written to the ledger before the button is
pressed, and a start counts even if it fails. The run is refused when the ZIP is not the one in the
ledger, when three starts are used, when less than 10 GiB of disk is free, or when the free memory
falls below 6 GiB at any moment of 30 seconds. The browser runs with a restricted token. Nothing is
sent outside this computer and no packet file is kept.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

from session import HERE, POWERSHELL, ROOT, lp, start_product
from stability import K, c, measure, processes, w

GIB = 2**30
NO_WINDOW = subprocess.CREATE_NO_WINDOW


class MemoryStatus(c.Structure):
    _fields_ = (("size", w.DWORD), ("load", w.DWORD), *((n, c.c_ulonglong) for n in "tapbqve"))


def free_ram():
    status = MemoryStatus(size=c.sizeof(MemoryStatus))
    K.GlobalMemoryStatusEx(c.byref(status))
    return status.a / GIB


def lowest_ram(seconds=30):
    values = []
    for _ in range(seconds * 2):
        values.append(free_ram())
        time.sleep(0.5)
    return round(min(values), 2)


def firewall_rules():
    script = "(Get-NetFirewallRule | Measure-Object).Count"
    command = [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", script]
    done = subprocess.run(command, capture_output=True, text=True, timeout=90, check=True)  # noqa: S603
    return int(done.stdout)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def changed_files(kit):
    rows = json.loads((kit / "WINDOWS_LIVE_MANIFEST.json").read_text("utf-8")).items()
    return len(rows), [name for name, sha in rows if digest(kit / name) != sha]


def capture_interfaces(root):
    """Interfaces that dumpcap or tshark below ``root`` really opened."""
    query = (
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8;@(Get-CimInstance Win32_Process -Filter "
        "\"Name='tshark.exe' or Name='dumpcap.exe'\" | Select-Object ProcessId,CommandLine) "
        "| ConvertTo-Json -Compress"
    )
    command = [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", query]
    out = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=60, check=False)  # noqa: S603
    rows = json.loads(out.stdout or "[]")
    family, tree = {root}, list(processes())
    for _ in range(5):
        family |= {pid for pid, parent, _, _ in tree if parent in family}
    rows = rows if isinstance(rows, list) else [rows]
    return [r["CommandLine"] for r in rows if r["ProcessId"] in family]


class Ledger:
    def __init__(self, path):
        self.path = path

    def read(self):
        return json.loads(self.path.read_text("utf-8"))

    def spend(self, session, plan):
        """Write the attempt to disk before it happens."""
        data = self.read()
        budget = data["loopbackBudget"]
        if budget["used"] >= budget["allowed"]:
            raise SystemExit("no start is left")
        budget["used"] += 1
        budget["attempts"].append(
            {"n": budget["used"], "session": session, "plan": plan, "zip": data["package"]["sha256"],  # noqa: E501
             "at": datetime.now().astimezone().isoformat(timespec="seconds")}
        )  # fmt: skip
        spare = self.path.with_suffix(".tmp")
        with spare.open("w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
            f.flush()
            os.fsync(f.fileno())
        spare.replace(self.path)
        return budget["used"]


def session(name, kit, folder, ledger, passwords, plans):
    lowest = lowest_ram()
    disk = shutil.disk_usage(folder).free / GIB
    proof = {"session": name, "freeRamLowest30sGiB": lowest, "freeDiskGiB": round(disk, 1)}
    if lowest < 6 or disk < 10:
        return proof | {"refused": "resources"}, passwords
    begun = time.monotonic()
    product, shown = start_product(kit, folder / "profile")
    proof["startSeconds"] = round(time.monotonic() - begun, 2)
    passwords = shown or passwords
    driver, samples, over = None, [], threading.Event()
    seen = []

    def watch():
        pid = K.OpenProcess(0x1410, False, product.pid)
        before, clock = measure(w.HANDLE(pid))[0], time.monotonic()
        while not over.wait(1):
            try:
                cpu, working, _, _ = measure(w.HANDLE(pid))
            except OSError:
                break
            now = time.monotonic()
            samples.append((100 * (cpu - before) / (now - clock), working, free_ram()))
            before, clock = cpu, now
        K.CloseHandle(w.HANDLE(pid))

    threading.Thread(target=watch, daemon=True).start()
    try:
        driver = lp.Popen(
            [shutil.which("node"), str(HERE / "loopback.cjs"), name, str(folder)],
            cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", creationflags=NO_WINDOW,
        )  # fmt: skip
        driver.stdin.write(json.dumps(passwords) + "\n")
        driver.stdin.flush()
        for line in driver.stdout:
            if not line.startswith("{"):
                print(line.rstrip()[:300], flush=True)
                continue
            message = json.loads(line)
            if message["event"] == "may_i_start":
                number = ledger.spend(name, plans.pop(0))
                driver.stdin.write(f"{number}\n")
                driver.stdin.flush()
            elif message["event"] == "capturing":
                seen += capture_interfaces(product.pid)
            elif message["event"] == "result":
                proof |= message["proof"]
        proof["driverExit"], proof["productExit"] = driver.wait(30), product.wait(40)
    finally:
        over.set()
        for child in (driver, product):  # only processes started here
            if child is not None and child.poll() is None:
                child.kill()
    cpu, ram = sorted(s[0] for s in samples), [s[1] for s in samples]
    proof["resources"] = {
        "launcherCorePercentMedian": round(cpu[len(cpu) // 2], 1),
        "launcherCorePercentMax": round(cpu[-1], 1), "launcherMiBMax": round(max(ram), 1),
        "freeRamGiBMin": round(min(s[2] for s in samples), 2),
    }  # fmt: skip
    proof["captureCommands"] = seen
    return proof, passwords


def main(kit, archive, ledger_path, folder):
    ledger = Ledger(ledger_path)
    data = ledger.read()
    if digest(archive) != data["package"]["sha256"]:
        raise SystemExit("this ZIP is not the package of the ledger")
    if data["loopbackBudget"]["used"] != 0 or folder.exists():
        raise SystemExit("the budget and the folder must be new")
    folder.mkdir(parents=True)
    total, changed = changed_files(kit)
    if changed:
        raise SystemExit(f"{len(changed)} files of the kit differ from its manifest")
    out = {
        "schema": "agnobet-rc5-loopback-v1", "label": "TEST / LAB", "scenario": "normal",
        "zipSha256": data["package"]["sha256"], "source": data["package"]["sourceCommit"],
        "firewallRules": [firewall_rules()], "sessions": [],
    }  # fmt: skip
    passwords, plans = None, ["complete", "complete", "stop from the interface"]
    try:
        for name in ("A", "B"):
            proof, passwords = session(name, kit, folder, ledger, passwords, plans)
            out["sessions"].append(proof)
            if not proof.get("ok"):
                break
    finally:
        passwords = None
        out["firewallRules"].append(firewall_rules())
        out["filesUnchanged"] = [total - len(changed_files(kit)[1]), total]
        out["packetFiles"] = [
            p.name for p in folder.rglob("*") if p.suffix.lower() in (".pcap", ".pcapng", ".cap")
        ]
        out["starts"] = ledger.read()["loopbackBudget"]
        out["ok"] = len(out["sessions"]) == 2 and all(s.get("ok") for s in out["sessions"])
        text = json.dumps(out, ensure_ascii=False, indent=1) + "\n"
        (folder / "loopback.json").write_text(text, encoding="utf-8", newline="\n")
    print(text[:6000])
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 6 or sys.argv[5] != "--user-approved-normal-runs":
        raise SystemExit(__doc__)
    sys.exit(main(*(Path(a).resolve() for a in sys.argv[1:5])))
