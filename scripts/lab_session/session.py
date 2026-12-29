r"""Run a packaged candidate for an acceptance session with separated rights (A1).

    python scripts/lab_session/session.py smoke <kit> <new profile> <out.json>
    python scripts/lab_session/session.py stop <kit> <new profile> <out.json> \
        --user-approved-normal-runs
    python scripts/lab_session/session.py synthetic <kit> <new profile> <out.json>

Only this small starter and the product's API and capture run with the rights of the calling
shell. The driver (Node) and the browser get a restricted token: Administrators disabled, medium
integrity. Both sides check it and refuse otherwise. The first-start passwords go to the driver
through a pipe and are written nowhere.

``smoke`` uses HTTP and the browser only: no capture, no lab run. ``stop`` runs only the
``normal`` scenario, at most six times, and stops each one; it needs a separate user approval.
``synthetic`` starts the packaged server through ``synthetic_server.py``, which disables capture and
the lab, and feeds constructed packet records to the packaged detector in memory: nothing is sent or
captured. There is no mode for attack scenarios.
"""

import argparse
import ctypes as c
import json
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "deploy" / "professional-live"))
import least_privilege as lp  # noqa: E402

lp.K.OpenProcess.restype = c.c_void_p
QUERY_LIMITED, TOKEN_QUERY = 0x1000, 0x8
POWERSHELL = "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"


def tree(root):
    """(name, pid, integrity) of a process and its descendants; read-only."""
    script = (
        "Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,Name"
        " | ConvertTo-Json -Compress"
    )
    command = [POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", script]
    listing = subprocess.check_output(command, stdin=subprocess.DEVNULL, timeout=60)  # noqa: S603
    rows = json.loads(listing)
    wanted, out = {root}, []
    for _ in rows:  # parents may be listed after their children
        more = {r["ProcessId"] for r in rows if r["ParentProcessId"] in wanted} - wanted
        if not more:
            break
        wanted |= more
    for row in rows:
        if row["ProcessId"] not in wanted:
            continue
        process, token, level = (
            lp.K.OpenProcess(QUERY_LIMITED, False, row["ProcessId"]),
            lp.w.HANDLE(),
            None,
        )
        if process:
            if lp.A.OpenProcessToken(lp.w.HANDLE(process), TOKEN_QUERY, c.byref(token)):
                level = hex(lp.integrity(token))
                lp.K.CloseHandle(token)
            lp.K.CloseHandle(lp.w.HANDLE(process))
        out.append({"name": row["Name"].lower(), "integrity": level})
    return sorted(out, key=lambda r: (r["name"], str(r["integrity"])))


def start_product(kit, profile, entry="app/launch.py"):
    child = subprocess.Popen(  # noqa: S603
        [
            str(kit / "app/python/python.exe"),
            "-B",
            str(entry),
            "--no-browser",
            "--profile",
            str(profile),
        ],
        cwd=kit,
        stdin=subprocess.DEVNULL if entry == "app/launch.py" else subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=None,  # why it stopped or refused to start goes to this tool's own log
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    lines, ready = [], threading.Event()

    def read():
        for raw in child.stdout:
            lines.append(raw.decode("utf-8", "replace"))
            if "Ctrl+C" in lines[-1]:
                ready.set()

    threading.Thread(target=read, daemon=True).start()
    deadline = time.monotonic() + 60
    while not ready.wait(0.2):
        if child.poll() is not None or time.monotonic() > deadline:
            child.kill()
            raise SystemExit("product did not start")
    found = (re.match(r"(admin|analyst): ([\w-]+)\s*$", line) for line in lines)
    passwords = {m[1]: m[2] for m in found if m}
    lines.clear()
    return child, passwords


def evaluate_chain(profile, export):
    """Hand the page export to the trace builder, the independent check and the sealed study."""
    sys.path.insert(0, str(ROOT))
    from research.validation import attack_lab_adapter as ad
    from research.validation import latency_check, latency_traces, reference_log, study

    if export is None:
        return {"ok": False, "error": "no_export"}
    references = reference_log.load(profile / "attack-lab-reference.jsonl")
    files = (profile / "attack-lab-runs").glob("*.json")
    runs = sorted((json.loads(p.read_text("utf-8")) for p in files), key=lambda r: r["seq"])
    traces = latency_traces.build([export], runs, references)
    checked = latency_check.check(traces, [export], runs, references, synthetic=True)
    refused = latency_check.check(traces, [export], runs, references)
    sealed = study.assess_study(runs, references, latency_traces=traces)
    out = {
        "chainsValid": reference_log.verify(references) and ad.verify_archive(runs),
        "segments": traces[0]["segments"],
        "transport": traces[0]["transport"],
        "conditions": traces[0]["conditions"],
        "check": {k: checked[k] for k in ("consistent", "usable", "problems", "coverage")},
        "asRecordedData": refused["problems"],
        "sealedStudyVerdict": sealed["verdict"],
    }
    out["ok"] = (
        out["chainsValid"]
        and all(s["status"] == "measured" for s in traces[0]["segments"].values())
        and checked["consistent"]
        and not checked["usable"]
        and checked["coverage"]["measured"] == 1
        and checked["coverage"]["unmeasured"] == {"merged_into_open_alert": 1}
        and any(p.startswith("synthetic_and_recorded_data_mixed") for p in refused["problems"])
        and sealed["verdict"] == "NOT_EVALUABLE"
    )
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("smoke", "stop", "synthetic"))
    parser.add_argument("kit", type=Path)
    parser.add_argument("profile", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--user-approved-normal-runs", action="store_true")
    args = parser.parse_args()
    if args.mode == "stop" and not args.user_approved_normal_runs:
        raise SystemExit(
            "the stop mode captures loopback traffic and needs the user's separate approval"
        )
    if args.profile.exists() or args.out.exists():
        raise SystemExit("profile and output must be new")
    entry = HERE / "synthetic_server.py" if args.mode == "synthetic" else "app/launch.py"
    product, passwords = start_product(args.kit.resolve(), args.profile.absolute(), entry)
    driver, proof = None, {"mode": args.mode, "starterIntegrity": hex(lp.integrity())}
    try:
        driver = lp.Popen(
            [shutil.which("node"), str(HERE / "driver.cjs"), args.mode],
            cwd=ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        driver.stdin.write(json.dumps(passwords) + "\n")
        driver.stdin.flush()
        passwords = None
        for line in driver.stdout:
            message = (
                json.loads(line)
                if line.startswith("{")
                else {"event": "log", "text": line.strip()[:300]}
            )
            if message["event"] == "browser_ready":
                proof["productProcesses"], proof["driverProcesses"] = (
                    tree(product.pid),
                    tree(driver.pid),
                )
                driver.stdin.write("go\n")
                driver.stdin.flush()
            elif message["event"] == "inject" and args.mode == "synthetic":
                product.stdin.write(b"inject\n")
                product.stdin.flush()
            elif message["event"] == "result":
                proof["driver"] = message["proof"]
            else:
                print(message, flush=True)
        proof["driverExit"] = driver.wait(30)
        proof["productExit"] = product.wait(40)
    finally:
        for child in (driver, product):  # only processes started here
            if child is not None and child.poll() is None:
                child.kill()
    above = [
        p
        for p in proof.get("driverProcesses", [{"integrity": None}])
        if p["integrity"] is None or int(p["integrity"], 16) > lp.MEDIUM
    ]
    web = [p for p in proof.get("productProcesses", []) if p["name"] == "node.exe"]
    proof["separated"] = (
        not above and bool(web) and all(int(p["integrity"], 16) <= lp.MEDIUM for p in web)
    )
    proof["ok"] = (
        proof["separated"]
        and proof["driverExit"] == 0
        and proof["productExit"] == 0
        and proof.get("driver", {}).get("ok") is True
    )
    if args.mode == "synthetic":
        proof["chain"] = evaluate_chain(args.profile, proof["driver"].pop("export", None))
        proof["ok"] = proof["ok"] and proof["chain"]["ok"]
    args.out.write_text(
        json.dumps(proof, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(proof, ensure_ascii=False))
    return 0 if proof["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
