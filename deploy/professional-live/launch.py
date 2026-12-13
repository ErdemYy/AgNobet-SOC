"""Start the original web app and the local API without Docker or a database."""

import argparse
from contextlib import contextmanager
import msvcrt
import os
from pathlib import Path
import socket
import stat
import subprocess
import sys
import threading
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from account_store import AccountStore
import secure_profile
import shortcut
from server import LabServer, WEB_ORIGIN, WEB_PORT
from windows_budget import BudgetError, MIB, HOST_RESERVE, COMMIT_RESERVE, cpu_between, keep_running, startup_window, snapshot
from windows_job import bind_launcher

ROOT = Path(__file__).resolve().parent


@contextmanager
def profile_lock(profile):
    for path in (*reversed(profile.parents), profile, profile / "launch.lock", profile / "model-evidence.json"):
        if path.exists() or path.is_symlink():
            if path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                raise ValueError("Profile reparse point")
    # A new profile root gets the protected AgNobet DACL atomically; an existing one is only assessed (4G-R).
    secure_profile.ensure_profile(profile)
    with (profile / "launch.lock").open("a+b") as stream:
        if not stream.tell():
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def verify_web_port():
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        probe.bind(("127.0.0.1", WEB_PORT))


def await_ui(web):
    opener = build_opener(ProxyHandler({}))
    for _ in range(100):
        if web.poll() is not None:
            break
        try:
            with opener.open(f"{WEB_ORIGIN}/login", timeout=1) as response:
                if response.status == 200 and b'id="login-title"' in response.read(512 * 1024):
                    return
        except (OSError, URLError):
            time.sleep(0.2)
    raise RuntimeError("Original SOC UI did not start")


def stopped(reason):
    """Say why the app stopped on its own; otherwise the browser only loses the connection."""
    print(f"AgNobet durduruldu / stopped: {reason}", file=sys.stderr, flush=True)


def monitor(server, web, initial):
    high_cpu = 0
    previous = initial
    while not server.stop_requested.wait(2):
        if web.poll() is not None:
            stopped(f"web server exited with code {web.returncode}")
            break
        try:
            current = snapshot(server.profile)
            keep_running(current)
            high_cpu = high_cpu + 1 if cpu_between(previous, current) > 95 else 0
            previous = current
            if high_cpu >= 3:
                raise BudgetError("Sustained CPU pressure")
        except (OSError, BudgetError) as exc:
            stopped(f"resource safety gate: {exc}")
            server.capture.stop("resource_pressure")
            break
        server.model_runtime.expire_idle()
        with server.lock:
            expired = [key for key, (expires, _) in server.sessions.items() if expires <= time.monotonic()]
            for key in expired:
                _, session = server.sessions.pop(key)
                if session["user"]["role"] == "admin":
                    server.capture.stop("session_ended")


def reset_password(profile, username):
    """Local-console reset. It takes the profile lock, so it refuses while the SOC is running."""
    with profile_lock(profile):
        accounts = AccountStore(profile / "accounts.json")
        try:
            return accounts.reset(username)
        except KeyError:
            raise ValueError(f"unknown user: {username}") from None


def main(profile, open_browser):
    with profile_lock(profile):
        first, initial = startup_window(profile)
        keep_running(initial)
        startup_mib = 896 if open_browser else 384
        if min(first.ram, initial.ram) < HOST_RESERVE + startup_mib * MIB or (
            min(first.commit, initial.commit) < COMMIT_RESERVE + startup_mib * MIB
        ) or cpu_between(first, initial) > 90:
            raise BudgetError("Insufficient Windows RAM / commit / CPU reserve")
        verify_web_port()
        job = bind_launcher()
        with LabServer(profile) as server:
            serve = threading.Thread(target=server.serve_forever, daemon=True)
            serve.start()
            web = None
            try:
                webroot = ROOT / "web" / "apps" / "web"
                env = os.environ | {
                    "HOSTNAME": "127.0.0.1", "PORT": str(WEB_PORT), "NEXT_TELEMETRY_DISABLED": "1",
                    "AGNOBET_API_INTERNAL_URL": "http://127.0.0.1:47632",
                    "NODE_OPTIONS": "--max-old-space-size=448", "NODE_ENV": "production",
                }
                for key in ("NODE_PATH", "NODE_EXTRA_CA_CERTS", "NODE_COMPILE_CACHE", "NEXT_PRIVATE_STANDALONE_CONFIG"):
                    env.pop(key, None)
                web = subprocess.Popen([str(ROOT / "node" / "node.exe"), str(webroot / "server.js")],
                                       cwd=webroot, stdin=subprocess.DEVNULL, env=env)
                await_ui(web)
                # No adapter discovery at startup (Phase 4I-R, B2): tshark/dumpcap run only on the admin's explicit
                # "Refresh" (POST /windows/live/adapters). Until then the adapter list is empty and start is refused.
                print(f"URL: {WEB_ORIGIN}/login?next=%2Foverview", flush=True)
                if server.credentials:
                    print("Ilk acilis: parolalar bir kez gosterilir, saklayin / First start: shown once, keep them",
                          flush=True)
                    for role, password in server.credentials.items():
                        print(f"{role}: {password}", flush=True)
                else:
                    print("Giris: kayitli parolanizla / Sign in with your saved password "
                          "(unutulursa / if forgotten: --reset-password admin)", flush=True)
                print("Kapatmak icin / To stop: Ctrl+C", flush=True)
                if open_browser:
                    os.startfile(f"{WEB_ORIGIN}/login?next=%2Foverview")
                monitor(server, web, initial)
            finally:
                server.capture.stop("session_ended")
                server.model_runtime.close()
                server.shutdown()
                serve.join(2)
                if web is not None and web.poll() is None:
                    web.terminate()
                    web.wait(5)
        # The launcher remains in its job until its last handle is closed by Windows.
        return job


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--profile", type=Path, default=Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / "ProfessionalLive")
    parser.add_argument("--reset-password", metavar="USER", help="new random password for USER, shown once")
    parser.add_argument("--install-shortcut", action="store_true", help="create the desktop shortcut")
    arguments = parser.parse_args()
    try:
        if arguments.install_shortcut:
            print(f"Masaustu kisayolu / Desktop shortcut: {shortcut.install(ROOT.parent)}")
            sys.exit(0)
        if arguments.reset_password:
            print(f"{arguments.reset_password}: {reset_password(arguments.profile.absolute(), arguments.reset_password)}")
            print("Yeni parola bir kez gosterilir / The new password is shown once.")
            sys.exit(0)
        main(arguments.profile.absolute(), not arguments.no_browser)
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit(f"AgNobet Professional SOC: {exc}")
