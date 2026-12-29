"""Try the real desktop shortcut of a package, with a temporary desktop and profile.

    python scripts/lab_session/shortcut_trial.py <package.zip> <new folder> <report.json>

Unpacks the ZIP into a path with spaces and Turkish letters, writes a real ``.lnk`` there with the
package's own ``shortcut.py`` and opens it through the Windows shell, as a double click does. The
personal Desktop, the personal profile and the shortcut backups are not touched and are compared
before and after. Run it from an elevated console: Windows then shows no UAC prompt, so the prompt
itself is NOT part of this trial. The default browser opens the sign-in page a few times.
"""

import ctypes
import json
import os
import re
import socket
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from restart import Client

WEB, API = "http://127.0.0.1:47631", "http://127.0.0.1:47632"
NO_WINDOW = subprocess.CREATE_NO_WINDOW
PROCESSES = (
    "[Console]::OutputEncoding=[Text.Encoding]::UTF8;@(Get-CimInstance Win32_Process | "
    "Where-Object { $_.CommandLine -and $_.CommandLine.Contains($env:TRIAL_ROOT) } | "
    "Select-Object ProcessId,Name,CommandLine) | ConvertTo-Json -Compress"
)
CTRL_C = (
    "import ctypes,sys,time;k=ctypes.windll.kernel32;k.FreeConsole();"
    "assert k.AttachConsole(int(sys.argv[1]));k.SetConsoleCtrlHandler(None,True);"
    "assert k.GenerateConsoleCtrlEvent(0,0);time.sleep(1)"
)


def powershell(script, **env):
    done = subprocess.run(  # noqa: S603
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],  # noqa: S607
        env=os.environ | env, capture_output=True, encoding="utf-8", check=True, timeout=60,
        creationflags=NO_WINDOW,
    )  # fmt: skip
    return json.loads(done.stdout or "[]")


def running(root):
    """Processes of this unpacked package only, without the query itself."""
    rows = powershell(PROCESSES, TRIAL_ROOT=str(root))
    rows = rows if isinstance(rows, list) else [rows]
    return [r for r in rows if r["Name"].lower() in ("python.exe", "node.exe", "cmd.exe")]


def names(rows):
    return sorted(r["Name"].lower() for r in rows)


def until(test, seconds, what):
    begun = time.monotonic()
    while time.monotonic() - begun < seconds:
        if value := test():
            return value, round(time.monotonic() - begun, 1)
        time.sleep(0.25)
    raise SystemExit(f"timeout: {what}")


def version():
    try:
        with build_opener(ProxyHandler({})).open(API + "/health/ready", timeout=2) as answer:
            found = json.load(answer)["version"]
        with build_opener(ProxyHandler({})).open(WEB + "/login", timeout=2) as page:
            return found if b'id="login-title"' in page.read(512 * 1024) else None
    except OSError:
        return None


def free():
    for port in (47631, 47632):
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                return False
    return True


def personal():
    """What must stay as it is: the real shortcut, its backups and the two personal profiles."""
    base = Path(os.environ["LOCALAPPDATA"]) / "AgNobet"
    sys.modules.pop("shortcut", None)
    import shortcut

    folders = [base / "shortcut-backup", base / "AgNobet-2.0", base / "ProfessionalLive"]
    seen = {f.name: sorted((p.name, p.stat().st_mtime_ns) for p in f.glob("*")) for f in folders}
    return {"link": shortcut.read(), "folders": seen}


def main(archive, base, report):
    if base.exists() or not free():
        raise SystemExit("the folder must be new and no AgNobet may be running")
    # A background shell hands "ignore Ctrl+C" down to what it starts; a double click does not.
    ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)
    root = base / "Kısayol denemesi ğş" / "AgNobet 2.0"  # noqa: RUF001 - Turkish letters are the point
    desktop, profile = base / "Masaüstü ölçümü", base / "Profil çöğüşı İ" / "veri"
    root.mkdir(parents=True)
    desktop.mkdir()
    with zipfile.ZipFile(archive) as z:
        z.extractall(root)
    tops = list(root.iterdir())
    root = tops[0] if len(tops) == 1 else root
    sys.path.insert(0, str(root / "app"))
    before = personal()
    import shortcut

    proof = {"label": "temporary desktop and profile; UAC prompt not covered", "steps": {}}
    step = proof["steps"]
    link = shortcut.install(root, profile, folder=desktop, backups=base / "yedek")
    seen = shortcut.read(desktop)
    step["written"] = {
        "file": link.name, "runAsAdministrator": bool(link.read_bytes()[0x15] & 0x20),
        "targetIsPackage": shortcut.launcher(seen) == root / shortcut.LAUNCHER,
        "profileInArguments": seen["arguments"].endswith(f'" --desktop --profile "{profile}""'),
        "icon": Path(seen["icon"].rsplit(",", 1)[0]) == root / "app" / "agnobet.ico",
    }  # fmt: skip

    def click():
        os.startfile(link)  # noqa: S606

    def close_windows():
        for row in running(root):  # only processes of the package unpacked above
            subprocess.run(  # noqa: S603
                ["taskkill", "/F", "/PID", str(row["ProcessId"])],  # noqa: S607
                capture_output=True, creationflags=NO_WINDOW, check=False,
            )  # fmt: skip

    try:
        click()
        found, seconds = until(version, 90, "first start")
        step["firstStart"] = {
            "version": found, "seconds": seconds, "processes": names(running(root)),
            "profileCreated": profile.is_dir(),
        }  # fmt: skip
        click()
        time.sleep(6)
        step["secondClick"] = {
            "stillAnswers": version() == found,
            "processes": names(running(root)),
        }
        python = next(r for r in running(root) if r["Name"].lower() == "python.exe")
        subprocess.run(  # noqa: S603
            [sys.executable, "-c", CTRL_C, str(python["ProcessId"])],
            check=True, creationflags=NO_WINDOW, timeout=20,
        )  # fmt: skip
        _, seconds = until(free, 30, "Ctrl+C")
        step["ctrlC"] = {"portsFree": True, "seconds": seconds}
        close_windows()  # cmd.exe asks whether to end the batch file
        reset = subprocess.run(  # noqa: S603
            [str(root / "app/python/python.exe"), "-B", str(root / "app/launch.py"),
             "--profile", str(profile), "--reset-password", "admin"],
            capture_output=True, text=True, check=True, timeout=60, creationflags=NO_WINDOW,
        )  # fmt: skip
        password = re.search(r"^admin: (\S+)", reset.stdout, re.M)[1]
        click()
        _, seconds = until(version, 90, "second start")
        user = Client("admin", password)
        state = user.get("/api/v1/live/snapshot")
        step["reopened"] = {
            "seconds": seconds, "signedIn": True,
            "monitoring": state["session"]["state"],
        }  # fmt: skip
        status = user.call("POST", "/api/v1/windows/shutdown", {})[0]
        _, seconds = until(free, 30, "shutdown button")
        time.sleep(1.5)
        step["closedFromInterface"] = {
            "status": status, "seconds": seconds, "processesLeft": names(running(root)),
        }  # fmt: skip
        with socket.socket() as other:  # another program owns the port
            other.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            other.bind(("127.0.0.1", 47631))
            other.listen()
            click()
            time.sleep(8)
            step["portTaken"] = {
                "nothingStarted": "node.exe" not in names(running(root)),
                "windowWaits": "cmd.exe" in names(running(root)),
                "otherProgramKept": other.fileno() != -1,
            }  # fmt: skip
            close_windows()
        click()
        until(version, 90, "third start")
        user = Client("admin", password)  # the same password: the accounts were kept
        status = user.call("POST", "/api/v1/windows/shutdown", {})[0]
        step["afterConflict"] = {"samePasswordWorks": True, "status": status}
        until(free, 30, "last shutdown")
        time.sleep(1.5)
    finally:
        close_windows()
    proof["personalFilesUnchanged"] = personal() == before
    report.write_text(json.dumps(proof, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(proof, ensure_ascii=False))
    return 0 if proof["personalFilesUnchanged"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    sys.exit(main(*(Path(a).absolute() for a in sys.argv[1:])))
