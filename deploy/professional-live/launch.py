"""Start the original web app and the local API without Docker or a database."""

import argparse
from contextlib import contextmanager
import errno
import json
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
import least_privilege
import release_version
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


def profile_is_open(exc):
    """The lock of this profile is held, so another AgNobet window already uses it."""
    return (isinstance(exc, OSError) and exc.filename is None
            and exc.errno in (errno.EACCES, errno.EDEADLK))


def running_version(opener=None):
    """Version of the AgNobet that answers on both local addresses, or None.

    Another program on the same port does not pass: the API must name its version and
    the kind of its store, and the web page must be the sign-in page."""
    opener = opener or build_opener(ProxyHandler({}))
    try:
        with opener.open("http://127.0.0.1:47632/health/ready", timeout=2) as response:
            state = json.loads(response.read(64 * 1024))
        with opener.open(f"{WEB_ORIGIN}/login", timeout=2) as response:
            page = response.read(512 * 1024)
        store = state["checks"]["database"]["kind"]
        same = store == "local_json_store" and b'id="login-title"' in page
        return state["version"] if same and isinstance(state["version"], str) else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def show_running(wait=40, opener=None, show=None, pause=time.sleep):
    """Second double click: open the sign-in page of the copy that already runs. Starts nothing."""
    own = release_version.runtime_version(ROOT)
    for _ in range(wait):                    # the first window may still be starting
        if (version := running_version(opener)) is not None:
            if version != own:
                return False                 # an older or newer copy: say so instead of opening it
            (show or least_privilege.open_url)(f"{WEB_ORIGIN}/login?next=%2Fcommand-center")
            return True
        pause(1)
    return False


def failure_text(exc):
    """What went wrong at start and what to do, in both languages.

    ASCII only: the console code page is unknown."""
    if isinstance(exc, BudgetError):
        what = ("Bos bellek veya islemci yetersiz. Baska programlari kapatip yeniden acin.",
                "Not enough free memory or CPU. Close other programs and start again.")
    elif isinstance(exc, OSError) and getattr(exc, "winerror", None) in (10013, 10048):
        what = ("Gerekli yerel port kullaniliyor. AgNobet zaten acik olabilir; "
                "acik pencereyi kapatin.",
                "A required local port is in use. AgNobet may already be running; "
                "close that window.")
    elif profile_is_open(exc):
        what = ("Bu profil baska bir AgNobet penceresinde acik. Once onu kapatin.",
                "This profile is open in another AgNobet window. Close it first.")
    elif isinstance(exc, secure_profile.ProfileSecurityError):
        what = ("Profil klasorunun izinleri guvenli degil; uygulama acilmadi.",
                "The permissions of the profile folder are not safe; "
                "the application was not started.")
    else:
        what = ("Uygulama acilamadi.", "The application could not be started.")
    return "\n".join(("AgNobet:", *what, f"Ayrinti / Detail: {exc}"))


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
    raise RuntimeError("web interface did not answer")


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
                # The web server needs no administrator rights; only the API and the capture keep them.
                web = least_privilege.Popen([str(ROOT / "node" / "node.exe"), str(webroot / "server.js")],
                                            cwd=webroot, stdin=subprocess.DEVNULL, env=env)
                await_ui(web)
                # No adapter discovery at startup (Phase 4I-R, B2): tshark/dumpcap run only on the admin's explicit
                # "Refresh" (POST /windows/live/adapters). Until then the adapter list is empty and start is refused.
                print(f"AgNobet {release_version.runtime_version(ROOT) or '(surum bilinmiyor / version unknown)'}", flush=True)
                print(f"URL: {WEB_ORIGIN}/login?next=%2Fcommand-center", flush=True)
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
                    try:
                        least_privilege.open_url(f"{WEB_ORIGIN}/login?next=%2Fcommand-center")
                    except OSError:
                        pass                     # the address is printed above; never fall back to an elevated browser
                monitor(server, web, initial)
            finally:
                server.capture.stop("server_shutdown")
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
    parser.add_argument("--profile", type=Path, help="folder of the accounts, alerts and settings")
    parser.add_argument("--desktop", action="store_true",
                        help="desktop shortcut: if this profile is already open, only show it")
    parser.add_argument("--reset-password", metavar="USER", help="new random password for USER, shown once")
    parser.add_argument("--install-shortcut", action="store_true", help="create the desktop shortcut")
    parser.add_argument("--restore-shortcut", action="store_true",
                        help="put the previous desktop shortcut back")
    arguments = parser.parse_args()
    default = Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / "ProfessionalLive"
    profile = (arguments.profile or default).absolute()
    try:
        if arguments.install_shortcut:
            link = shortcut.install(ROOT.parent, arguments.profile)
            print(f"Masaustu kisayolu / Desktop shortcut: {link}")
            sys.exit(0)
        if arguments.restore_shortcut:
            print(f"Onceki kisayol geri kondu / Previous shortcut restored: {shortcut.restore()}")
            sys.exit(0)
        if arguments.reset_password:
            user = arguments.reset_password
            print(f"{user}: {reset_password(profile, user)}")
            print("Yeni parola bir kez gosterilir / The new password is shown once.")
            sys.exit(0)
        main(profile, not arguments.no_browser)
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, RuntimeError) as exc:
        if arguments.desktop and profile_is_open(exc) and show_running():
            print("AgNobet zaten acik; giris sayfasi gosterildi / already running, page opened.")
            sys.exit(0)
        sys.exit(failure_text(exc))
