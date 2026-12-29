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
import resource_state
from windows_budget import BudgetError, MIB, HOST_RESERVE, COMMIT_RESERVE, cpu_between, keep_running, startup_window, snapshot
from windows_job import API, LAUNCHER_MIB, WEB_MIB, assign, bind_launcher, create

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
            (show or least_privilege.open_url)(f"{WEB_ORIGIN}/login?next=%2Flive")
            return True
        pause(1)
    return False


def failure_text(exc):
    """What went wrong at start and what to do, in both languages.

    ASCII only: the console code page is unknown."""
    if isinstance(exc, (BudgetError, MemoryError)):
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
            raise RuntimeError(f"web server exited with code {web.returncode}")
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


class WebServer:
    """The web server under a memory limit of its own, so that it can never use up what the
    monitoring needs. If it ends by itself, it is started again, at most twice in ten minutes."""

    RESTARTS, WITHIN = 2, 600

    def __init__(self, command, cwd, env, clock=time.monotonic):
        self.command, self.cwd, self.env, self.clock = command, cwd, env, clock
        self.process = self.job = None
        self.restarts = []

    def start(self):
        self.release()
        # It needs no administrator rights; only the API and the capture keep them.
        self.process = least_privilege.Popen(self.command, cwd=self.cwd, stdin=subprocess.DEVNULL, env=self.env)
        try:
            self.job = create(WEB_MIB)
            assign(self.job, int(self.process._handle))
        except OSError:
            self.process.kill()
            self.process.wait(5)
            raise
        return self.process

    def release(self):
        job, self.job = self.job, None
        if job is not None:
            API.CloseHandle(job)

    def poll(self):
        return self.process.poll()

    @property
    def returncode(self):
        return self.process.returncode

    def restart(self):
        now = self.clock()
        self.restarts = [at for at in self.restarts if now - at < self.WITHIN]
        if len(self.restarts) >= self.RESTARTS:
            return False
        self.restarts.append(now)
        try:
            self.start()
        except (OSError, MemoryError):
            return False
        return True

    def close(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            self.process.wait(5)
        self.release()


UNREADABLE = 5  # readings in a row that failed: what cannot be measured cannot be guarded
STEP_TEXT = {
    resource_state.NORMAL: "normal",
    resource_state.SAVING:
        "tasarruf: ekran daha seyrek yenilenir / saving: the screens refresh less often",
    resource_state.CRITICAL: "kritik: deneysel modeller kapatildi, izleme suruyor / "
                             "critical: experimental models were ended, monitoring goes on",
}


def monitor(server, web, initial, job=None):
    """Every two seconds: the room that is left, the web server, and what has expired."""
    unreadable, previous = 0, initial
    while not server.stop_requested.wait(2):
        try:
            current = snapshot(server.profile)
            unreadable = 0
        except (OSError, BudgetError, MemoryError) as exc:
            unreadable += 1
            if unreadable >= UNREADABLE:
                stopped(f"resource safety gate: {exc}")
                server.capture.stop("resource_pressure")
                break
        else:
            try:
                cpu = cpu_between(previous, current)
            except BudgetError:
                cpu = 0.0
            previous = current
            reading = resource_state.Reading(current.ram, current.commit, current.disk,
                                             resource_state.own_use(job, LAUNCHER_MIB), cpu)
            step, _ = server.resources.feed(reading)
            if (why := server.resources.over(reading)) is not None:
                stopped(f"resource safety gate: {why}")
                server.capture.stop("resource_pressure")
                break
            # Also after a failed allocation, which no reading shows.
            if step != server.resource_step:
                print(f"Kaynak durumu / Resources: {STEP_TEXT[step]}", flush=True)
                if step == resource_state.CRITICAL:
                    server.shed()
                server.resource_step = step
        if web.poll() is not None:
            code = web.returncode
            if not web.restart():
                stopped(f"web server exited with code {code}")
                break
            print("Web sunucusu yeniden baslatildi / "
                  f"Web server restarted (code {code})", flush=True)
        server.model_runtime.expire_idle()
        with server.lock:
            expired = [key for key, (expires, _) in server.sessions.items() if expires <= time.monotonic()]
            for key in expired:
                _, session = server.sessions.pop(key)
                if session["user"]["role"] == "admin" and server.owns_capture([key]):
                    server.capture.stop("session_ended")


def check_start(first, initial, startup_mib):
    """Enough room to open, or the numbers that say what is missing."""
    ram, commit = min(first.ram, initial.ram), min(first.commit, initial.commit)
    for name, free, need in (("Bos RAM / free RAM", ram, HOST_RESERVE + startup_mib * MIB),
                             ("Ayrilabilir bellek / free commit", commit, COMMIT_RESERVE + startup_mib * MIB)):
        if free < need:
            raise BudgetError(f"{name}: {free // MIB} MB; gereken / needed: {need // MIB} MB")
    if (cpu := cpu_between(first, initial)) > 90:
        raise BudgetError(f"CPU: %{cpu:.0f}; en cok / at most: %90")
    keep_running(initial)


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
        check_start(first, initial, 896 if open_browser else 384)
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
                web = WebServer([str(ROOT / "node" / "node.exe"), str(webroot / "server.js")], webroot, env)
                await_ui(web.start())
                # No adapter discovery at startup (Phase 4I-R, B2): tshark/dumpcap run only on the admin's explicit
                # "Refresh" (POST /windows/live/adapters). Until then the adapter list is empty and start is refused.
                print(f"AgNobet {release_version.runtime_version(ROOT) or '(surum bilinmiyor / version unknown)'}", flush=True)
                print(f"URL: {WEB_ORIGIN}/login?next=%2Flive", flush=True)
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
                        least_privilege.open_url(f"{WEB_ORIGIN}/login?next=%2Flive", outside=True)
                    except OSError:
                        # Never an elevated browser, and never one inside the memory limit of the application.
                        print("Tarayici acilamadi; yukaridaki adresi tarayiciniza yazin / "
                              "The browser was not opened; type the address above into it.", flush=True)
                monitor(server, web, initial, job)
            finally:
                server.capture.stop("server_shutdown")
                server.model_runtime.close()
                server.shutdown()
                serve.join(2)
                if web is not None:
                    web.close()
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
    except (OSError, ValueError, RuntimeError, MemoryError) as exc:
        if arguments.desktop and profile_is_open(exc) and show_running():
            print("AgNobet zaten acik; giris sayfasi gosterildi / already running, page opened.")
            sys.exit(0)
        sys.exit(failure_text(exc))
