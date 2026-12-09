"""Windows loopback-only, read-only professor demonstration."""

import argparse
from contextlib import contextmanager
import hashlib
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import msvcrt
import os
from pathlib import Path
import secrets
import socket
import stat
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from windows_budget import (  # noqa: E402
    MIB, SERVER_LIMIT, BudgetError, admit, cap_server_memory, cpu_between, keep_running, snapshot,
    startup_window,
)

ROOT = Path(__file__).resolve().parent
COOKIE = "agnobet_demo_session"
MAX_BODY = 1024
MAX_STATE = 4096
SESSION_SECONDS = 3600
RESTRICT_POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
)
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/demo.js": ("demo.js", "text/javascript; charset=utf-8"),
    "/demo.css": ("demo.css", "text/css; charset=utf-8"),
    "/soc.css": ("soc.css", "text/css; charset=utf-8"),
    "/icon.svg": ("icon.svg", "image/svg+xml"),
}


class DemoError(ValueError):
    pass


def plain_path(path):
    if path.exists() or path.is_symlink():
        if path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise DemoError("Demo profilinde dolaylı dosya yolu kullanılamaz.")


@contextmanager
def lock_profile(profile):
    for directory in (*reversed(profile.parents), profile):
        plain_path(directory)
    profile.mkdir(parents=True, exist_ok=True)
    mutex_file = profile / "launch.lock"
    plain_path(mutex_file)
    with mutex_file.open("a+b") as lock:
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise DemoError("Demo zaten açık. Açık pencereyi kullanın.") from exc
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def load_fixture():
    raw = (ROOT / "fixture.json").read_bytes()
    expected = (ROOT / "fixture.sha256").read_text(encoding="ascii").strip()
    if len(raw) > 64 * 1024 or not secrets.compare_digest(hashlib.sha256(raw).hexdigest(), expected):
        raise DemoError("Demo veri dosyasının özeti eşleşmedi. ZIP'i yeniden açın.")
    data = json.loads(raw)
    if data["origin"] != "synthetic_demo":
        raise DemoError("Demo veri kaynağı işareti geçersiz.")
    keys = {}
    for group in ("sensors", "runs", "observations", "detections", "incidents"):
        ids = {row["id"] for row in data[group]}
        if len(ids) != len(data[group]):
            raise DemoError("Demo kayıt kimlikleri çakışıyor.")
        keys[group] = ids
    for obs in data["observations"]:
        if obs["sensor"] not in keys["sensors"] or obs["run"] not in keys["runs"]:
            raise DemoError("Demo gözleminin kaynak zinciri eksik.")
    for sig in data["detections"]:
        if not sig["observations"] or not set(sig["observations"]) <= keys["observations"]:
            raise DemoError("Demo tespitinin gözlem zinciri eksik.")
    for case in data["incidents"]:
        if not case["detections"] or not set(case["detections"]) <= keys["detections"]:
            raise DemoError("Demo vakanın tespit zinciri eksik.")
    return data, expected


class Preferences:
    def __init__(self, profile, case_ids):
        self.path = profile / "preferences.json"
        self.cases = case_ids
        plain_path(self.path)
        self.value = {"language": "tr", "bookmarks": []}
        if self.path.exists():
            if self.path.stat().st_size > MAX_STATE:
                raise DemoError("Demo tercih dosyası beklenenden büyük.")
            self.value = self.validate(json.loads(self.path.read_bytes()))

    def validate(self, value):
        if (type(value) is not dict or set(value) != {"language", "bookmarks"}
                or value["language"] not in ("tr", "en") or type(value["bookmarks"]) is not list
                or len(value["bookmarks"]) > len(self.cases)
                or not all(isinstance(item, str) and item in self.cases for item in value["bookmarks"])):
            raise DemoError("Demo tercihleri geçersiz.")
        return {"language": value["language"], "bookmarks": sorted(set(value["bookmarks"]))}

    def save(self, value):
        current = self.validate(value)
        plain_path(self.path)
        temporary = self.path.with_suffix(".pending")
        plain_path(temporary)
        with temporary.open("wb") as output:
            output.write(json.dumps(current).encode("utf-8"))
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(self.path)
        self.value = current


class DemoServer(ThreadingHTTPServer):
    allow_reuse_address = False
    request_queue_size = 8
    daemon_threads = True

    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def __init__(self, port, profile, fixture, fixture_hash, prefs, initial):
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"
        self.profile, self.fixture, self.fixture_hash, self.prefs = profile, fixture, fixture_hash, prefs
        self.ticket = secrets.token_urlsafe(32)
        self.session = None
        self.expires = time.monotonic() + SESSION_SECONDS
        self.bad_logins = 0
        self.lock = threading.Lock()
        self.clients = threading.BoundedSemaphore(8)
        self.stop_event = threading.Event()
        self.metrics = initial
        self.stopping = False

    def get_request(self):
        conn, address = super().get_request()
        conn.settimeout(3)
        return conn, address

    def process_request(self, request, address):
        if not self.clients.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.clients.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.clients.release()

    def stop(self):
        with self.lock:
            if self.stopping:
                return
            self.stopping = True
            self.session = None
        self.stop_event.set()
        threading.Thread(target=self.shutdown, daemon=True).start()

    def monitor(self):
        previous = self.metrics
        high_cpu = 0
        while not self.stop_event.wait(3):
            try:
                current = snapshot(self.profile)
                keep_running(current)
                high_cpu = high_cpu + 1 if cpu_between(previous, current) > 95 else 0
                if high_cpu >= 3:
                    raise BudgetError("Windows CPU baskısı sürüyor. Demo güvenli biçimde durduruldu.")
                if time.monotonic() >= self.expires:
                    raise BudgetError("Demo oturumu sona erdi.")
                self.metrics = current
                previous = current
            except (OSError, BudgetError) as exc:
                print(str(exc), file=sys.stderr, flush=True)
                self.stop()
                return


class Handler(BaseHTTPRequestHandler):
    server_version = "AgNobetDemo"
    sys_version = ""

    def log_message(self, *_):
        # A launch credential in a URL must never be logged.
        return

    def response(self, status, body, kind, cookie=None):
        self.send_response(status)
        for header, value in {
            "Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-store",
            "Content-Security-Policy": RESTRICT_POLICY, "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
        }.items():
            self.send_header(header, value)
        if cookie is not None:
            self.send_header("Set-Cookie", f"{COOKIE}={cookie}; Path=/; HttpOnly; SameSite=Strict")
        self.end_headers()
        self.wfile.write(body)

    def reply(self, status, value, cookie=None):
        self.response(status, json.dumps(value, ensure_ascii=False).encode("utf-8"),
                      "application/json; charset=utf-8", cookie)

    def gate(self, write=False):
        if self.headers.get_all("Host") != [self.server.host]:
            self.reply(HTTPStatus.FORBIDDEN, {"error": "local_only"})
            return False
        if write and (self.headers.get_all("Origin") != [self.server.origin]
                      or self.headers.get("Content-Type") != "application/json"):
            self.reply(HTTPStatus.FORBIDDEN, {"error": "origin_required"})
            return False
        return True

    def authorized(self):
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except CookieError:
            return False
        item = jar.get(COOKIE)
        session = self.server.session
        return bool(item and session and item.value.isascii()
                    and secrets.compare_digest(item.value, session)
                    and time.monotonic() < self.server.expires)

    def do_GET(self):  # noqa: N802
        if not self.gate():
            return
        if self.path in ASSETS:
            filename, media = ASSETS[self.path]
            self.response(HTTPStatus.OK, (ROOT / "web" / filename).read_bytes(), media)
        elif self.path == "/api/demo":
            if not self.authorized():
                self.reply(HTTPStatus.UNAUTHORIZED, {"error": "session_required"})
                return
            current = self.server.metrics
            self.reply(HTTPStatus.OK, {
                "data": self.server.fixture, "sha256": self.server.fixture_hash,
                "preferences": self.server.prefs.value, "profile": "DEMO_LOW_MEMORY",
                "resources": {"available_mib": current.ram // MIB, "commit_mib": current.commit // MIB,
                              "disk_mib": current.disk // MIB, "server_limit_mib": SERVER_LIMIT // MIB,
                              "guest_budget_mib": 0},
            })
        else:
            self.reply(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    def do_POST(self):  # noqa: N802
        if not self.gate(write=True):
            return
        if self.path not in {"/api/login", "/api/preferences", "/api/shutdown"}:
            self.reply(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            return
        try:
            lengths = self.headers.get_all("Content-Length", [])
            if (len(lengths) != 1 or self.headers.get("Transfer-Encoding")
                    or not 2 <= int(lengths[0]) <= MAX_BODY):
                raise ValueError
            body = json.loads(self.rfile.read(int(lengths[0])))
            if type(body) is not dict:
                raise ValueError
        except (OSError, ValueError):
            self.reply(HTTPStatus.BAD_REQUEST, {"error": "invalid_request"})
            return
        with self.server.lock:
            if self.path == "/api/login":
                ticket = body.get("ticket")
                expected = self.server.ticket
                if (self.server.bad_logins >= 10 or not expected or time.monotonic() >= self.server.expires
                        or not isinstance(ticket, str) or not ticket.isascii()
                        or not secrets.compare_digest(ticket, expected)):
                    self.server.bad_logins += 1
                    self.reply(HTTPStatus.UNAUTHORIZED, {"error": "invalid_launch_ticket"})
                    return
                self.server.ticket = None
                self.server.session = secrets.token_urlsafe(32)
                self.reply(HTTPStatus.OK, {"ok": True}, self.server.session)
                return
            if not self.authorized():
                self.reply(HTTPStatus.UNAUTHORIZED, {"error": "session_required"})
                return
            if self.path == "/api/preferences":
                try:
                    keep_running(snapshot(self.server.profile))
                    self.server.prefs.save(body)
                except (DemoError, OSError, BudgetError):
                    self.reply(HTTPStatus.CONFLICT, {"error": "preferences_unavailable"})
                    return
            self.reply(HTTPStatus.OK, {"ok": True}, "" if self.path == "/api/shutdown" else None)
        if self.path == "/api/shutdown":
            self.server.stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile-dir", type=Path, default=None)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if args.port and not 1024 <= args.port <= 65535:
        raise DemoError("Demo portu 1024–65535 aralığında olmalı.")
    default_profile = Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / "ProfessorDemo"
    profile = args.profile_dir or default_profile
    if not profile.is_absolute() or not profile.drive or str(profile).startswith("\\"):
        raise DemoError("Demo profili için yerel bir Windows yolu gerekli.")
    with lock_profile(profile):
        first, initial = startup_window(profile)
        admit(first, initial)
        cap_server_memory()
        fixture, fixture_hash = load_fixture()
        prefs = Preferences(profile, {case["id"] for case in fixture["incidents"]})
        try:
            server = DemoServer(args.port, profile, fixture, fixture_hash, prefs, initial)
        except OSError as exc:
            raise DemoError("Demo portu açılamadı. Başka bir portla yeniden deneyin.") from exc
        with server:
            link = f"{server.origin}/#access={server.ticket}"
            print("AğNöbet demo yerel olarak açıldı. Kapatmak için uygulamadaki Güvenli kapat düğmesini kullanın.",
                  flush=True)
            if args.no_browser:
                print(link, flush=True)
            else:
                try:
                    os.startfile(link)
                except OSError as exc:
                    raise DemoError("Varsayılan tarayıcı açılamadı. Edge veya Chrome'u varsayılan yapın.") from exc
            threading.Thread(target=server.monitor, daemon=True).start()
            try:
                server.serve_forever(poll_interval=0.2)
            except KeyboardInterrupt:
                print("Demo kapatıldı.", flush=True)
            finally:
                server.stop_event.set()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (DemoError, BudgetError, OSError, KeyError, json.JSONDecodeError) as error:
        if isinstance(error, (DemoError, BudgetError)):
            print(f"AğNöbet Demo: {error}", file=sys.stderr)
        else:
            print("AğNöbet Demo: Dosya veya Windows profili okunamadı. ZIP'i yerel bir klasöre yeniden açın.",
                  file=sys.stderr)
        raise SystemExit(1) from None
