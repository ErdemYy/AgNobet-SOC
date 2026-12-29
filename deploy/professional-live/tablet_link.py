"""Lets the owner's paired tablet use the local SOC over their own Tailscale network.

The SOC itself stays bound to 127.0.0.1. Nothing listens until the administrator adds a tablet on
the PC; from then on the link opens by itself whenever AgNobet and Tailscale run, and closes with
them.

* Listens on the PC's own Tailscale address only, never on Wi-Fi, Ethernet or every address.
* Answers only devices that Tailscale itself says belong to the same Tailscale user (``tailscale
  whois``); anything it cannot decide is refused. Tailscale encrypts the way; TLS with a pinned
  certificate comes on top of it.
* A tablet is added once with a 16-digit code (10 minutes, 5 tries, one use). It then holds a random
  token; only the SHA-256 of the token is stored. A tablet that stays away for 90 days has to be
  added again.
* The tablet works as the administrator who added it, in a sign-in of its own that never leaves this
  process. Every rule of the SOC (CSRF, Origin, roles, audit, permission to monitor) applies
  unchanged. Accounts, adding tablets and closing the application stay on the PC; the server refuses
  them for a tablet's sign-in.
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import hmac
import http.client
import ipaddress
import json
import os
import secrets
import socket
import ssl
import subprocess
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

PORT = 47643
DEVICE_COOKIE = "__Host-agnobet_tablet"
SESSION_COOKIE = "__Host-agnobet_session"
DEVICE_DAYS = 90  # since the tablet was last seen
COOKIE_DAYS = 400  # the longest a browser keeps one; the server decides
MAX_DEVICES = 3
CODE_SECONDS = 600
CODE_TRIES = 5
HOME = "/live"
RECHECK_SECONDS = 15  # is Tailscale still up with the same address?
RETRY_SECONDS = 10  # a tablet is wanted, but Tailscale is not up yet
OWNER_SECONDS = 300  # how long an answer of `whois` is kept
ONLINE_SECONDS = 90
HANDSHAKE_SECONDS = 10
# A kept connection without a new request; the browser opens another when it needs one.
IDLE_SECONDS = 75
MAX_BODY = 64 * 1024
MAX_SKIP = 1024 * 1024  # of a refused request
HOP = frozenset(
    {
        "connection",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailer",
        "transfer-encoding",
        "upgrade",
        "host",
        "content-length",
    }
)
TAILNET = ipaddress.ip_network("100.64.0.0/10")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# The files of the Wi-Fi bridge that this link replaces (up to 2.0.0-rc.8).
OLD_FILES = ("tablet-devices.json", "tablet-cert.pem", "tablet-key.pem", "tablet-cert.json")


class LinkError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# -------------------- Tailscale
class Tailscale:
    """The few facts needed from Tailscale's own command line program. Changes no setting."""

    def __init__(self, program: Path | None = None):
        base = (
            os.environ.get("PROGRAMW6432") or os.environ.get("PROGRAMFILES") or r"C:\Program Files"
        )
        self.program = program or Path(base) / "Tailscale" / "tailscale.exe"
        self.user = None

    def _ask(self, *arguments: str) -> dict | None:
        try:
            out = subprocess.run(  # noqa: S603 - fixed program, no shell
                [str(self.program), *arguments],
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=10,
                creationflags=NO_WINDOW,
                check=False,
                stdin=subprocess.DEVNULL,
            )
            value = json.loads(out.stdout)
        except (OSError, ValueError, subprocess.SubprocessError):
            return None
        return value if isinstance(value, dict) else None

    def address(self) -> str:
        """This PC's Tailscale IPv4 address; LinkError while it is missing or not connected."""
        if not self.program.is_file():
            raise LinkError("tailscale_missing")
        status = self._ask("status", "--json", "--peers=false") or {}
        own = status.get("Self") or {}
        found = [a for a in own.get("TailscaleIPs") or [] if in_tailnet(a)]
        if status.get("BackendState") != "Running" or not found or own.get("UserID") is None:
            raise LinkError("tailscale_off")
        self.user = own["UserID"]
        return found[0]

    def is_mine(self, address: str) -> bool:
        """Whether the device at `address` belongs to this PC's Tailscale user. Unknown means no."""
        if self.user is None or not in_tailnet(address):
            return False
        owner = ((self._ask("whois", "--json", address) or {}).get("UserProfile") or {}).get("ID")
        return owner is not None and owner == self.user


def in_tailnet(address) -> bool:
    try:
        return ipaddress.ip_address(address) in TAILNET
    except ValueError:
        return False


# -------------------- the code typed on the tablet
def _check_digit(digits: str) -> str:
    """Luhn: catches a wrong digit and nearly every swapped pair before anything is sent."""
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d) * (2 if i % 2 == 0 else 1)
        total += n - 9 if n > 9 else n
    return str(-total % 10)


def setup_code(address: str, secret: str) -> str:
    """All a tablet needs in one number: 7 digits address, 8 digits secret, 1 check digit."""
    digits = f"{int(ipaddress.ip_address(address)) - int(TAILNET.network_address):07d}{secret}"
    return digits + _check_digit(digits)


# Self-signed RSA-2048 certificate made in memory by Windows' own .NET CertificateRequest: nothing
# goes to a certificate store and no third-party crypto library is shipped. The PowerShell prints
# the certificate and the RSA parameters once; Python stores them in the owner-only profile.
CERT_PS = r"""
$ErrorActionPreference = 'Stop'
$rsa = [System.Security.Cryptography.RSA]::Create(2048)
$x509 = 'System.Security.Cryptography.X509Certificates'
$name = New-Object "$x509.X500DistinguishedName" 'CN=AgNobet tablet link'
$req = New-Object "$x509.CertificateRequest" -ArgumentList $name, $rsa,
    ([System.Security.Cryptography.HashAlgorithmName]::SHA256),
    ([System.Security.Cryptography.RSASignaturePadding]::Pkcs1)
$san = New-Object "$x509.SubjectAlternativeNameBuilder"
$san.AddIpAddress([System.Net.IPAddress]::Parse($env:AGNOBET_TABLET_IP))
$req.CertificateExtensions.Add($san.Build())
$req.CertificateExtensions.Add((New-Object "$x509.X509BasicConstraintsExtension" -ArgumentList `
    $false, $false, 0, $true))
$now = [DateTimeOffset]::UtcNow
$cert = $req.CreateSelfSigned($now.AddMinutes(-5), $now.AddDays(825))
$p = $rsa.ExportParameters($true)
$b = { param($x) [Convert]::ToBase64String($x) }
@{ cert = (& $b $cert.RawData); n = (& $b $p.Modulus); e = (& $b $p.Exponent); d = (& $b $p.D)
   p = (& $b $p.P); q = (& $b $p.Q); dp = (& $b $p.DP); dq = (& $b $p.DQ)
   qi = (& $b $p.InverseQ) } | ConvertTo-Json -Compress
"""
CERT_DAYS = 825


def _der_len(n: int) -> bytes:
    if n < 0x80:
        return bytes([n])
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(raw)]) + raw


def _der_int(raw: bytes) -> bytes:
    raw = raw.lstrip(b"\x00") or b"\x00"
    if raw[0] & 0x80:
        raw = b"\x00" + raw
    return b"\x02" + _der_len(len(raw)) + raw


def _pem(kind: str, der: bytes) -> bytes:
    body = base64.encodebytes(der)
    # Assembled at run time: the source holds no key header for the secret scan to mistake.
    return (
        b"-----BEGIN "
        + kind.encode()
        + b"-----\n"
        + body
        + b"-----END "
        + kind.encode()
        + b"-----\n"
    )


def ensure_certificate(folder: Path, address: str, maker=None) -> tuple[Path, Path, str]:
    """Certificate for `address`, reused while the address is the same and it has 30+ days left.
    Returns cert path, key path and the SHA-256 fingerprint of the certificate (hex)."""
    folder.mkdir(parents=True, exist_ok=True)
    cert_path, key_path, meta_path = (
        folder / "link-cert.pem",
        folder / "link-key.pem",
        folder / "link-cert.json",
    )
    with contextlib.suppress(ValueError, OSError, KeyError):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if (
            meta["address"] == address
            and meta["notAfter"] - time.time() > 30 * 86400
            and cert_path.is_file()
            and key_path.is_file()
        ):
            der = ssl.PEM_cert_to_DER_cert(cert_path.read_text(encoding="ascii"))
            if hashlib.sha256(der).hexdigest() == meta["fingerprint"]:
                return cert_path, key_path, meta["fingerprint"]
    raw = (maker or _make_certificate)(address)
    parts = {k: base64.b64decode(v) for k, v in raw.items()}
    der = parts["cert"]
    key = b"".join(_der_int(parts[k]) for k in ("n", "e", "d", "p", "q", "dp", "dq", "qi"))
    key = (
        b"\x30" + _der_len(len(key) + 3) + b"\x02\x01\x00" + key
    )  # RSAPrivateKey, version 0 (PKCS #1)
    key_path.write_bytes(_pem("RSA PRIVATE KEY", key))
    cert_path.write_bytes(_pem("CERTIFICATE", der))
    fingerprint = hashlib.sha256(der).hexdigest()
    meta_path.write_text(
        json.dumps(
            {
                "address": address,
                "notAfter": time.time() + CERT_DAYS * 86400,
                "fingerprint": fingerprint,
            }
        ),
        encoding="utf-8",
    )
    return cert_path, key_path, fingerprint


def _make_certificate(address: str) -> dict:
    out = subprocess.run(  # noqa: S603 - constant script, no shell
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", CERT_PS],  # noqa: S607
        env=os.environ | {"AGNOBET_TABLET_IP": address},
        capture_output=True,
        text=True,
        timeout=60,
        creationflags=NO_WINDOW,
        check=True,
    )
    return json.loads(out.stdout.strip().splitlines()[-1])


# -------------------- paired tablets
class DeviceStore:
    """Paired tablets. Of each token only the SHA-256 is kept."""

    def __init__(self, path: Path, clock=time.time):
        self.path, self.clock, self.lock = path, clock, threading.Lock()
        self.devices: list[dict] = []
        if path.is_file():
            with contextlib.suppress(ValueError, OSError, AttributeError, TypeError):
                rows = json.loads(path.read_text(encoding="utf-8")).get("devices", [])
                self.devices = [
                    d
                    for d in rows
                    if isinstance(d, dict)
                    and {"id", "userId", "tokenSha256", "pairedAt", "lastSeen", "expiresAt"}
                    <= set(d)
                ]

    def _save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"schema": "agnobet.tablet-link.v1", "devices": self.devices}, indent=1),
            encoding="utf-8",
        )
        os.replace(tmp, self.path)

    def add(self, user_id: str) -> str:
        token, now = secrets.token_urlsafe(32), self.clock()
        with self.lock:
            self.devices = [d for d in self.devices if d["expiresAt"] > now][-(MAX_DEVICES - 1) :]
            self.devices.append(
                {
                    "id": secrets.token_hex(4),
                    "userId": user_id,
                    "tokenSha256": hashlib.sha256(token.encode()).hexdigest(),
                    "pairedAt": now,
                    "lastSeen": now,
                    "expiresAt": now + DEVICE_DAYS * 86400,
                }
            )
            self._save()
        return token

    def find(self, token: str | None) -> dict | None:
        if not token:
            return None
        digest, now = hashlib.sha256(token.encode()).hexdigest(), self.clock()
        with self.lock:
            for d in self.devices:
                if d["expiresAt"] > now and hmac.compare_digest(d["tokenSha256"], digest):
                    d["lastSeen"] = now
                    # Being used keeps it valid. Written once a day, not with every request.
                    if d["expiresAt"] < now + (DEVICE_DAYS - 1) * 86400:
                        d["expiresAt"] = now + DEVICE_DAYS * 86400
                        with contextlib.suppress(OSError):
                            self._save()
                    return dict(d)
        return None

    def active(self) -> list[dict]:
        now = self.clock()
        with self.lock:
            return [dict(d) for d in self.devices if d["expiresAt"] > now]

    def remove(self, user_id: str | None = None) -> list[str]:
        """Forgets every tablet, or those added by one account. Returns their ids."""
        with self.lock:
            gone = [d["id"] for d in self.devices if user_id in (None, d["userId"])]
            if gone:
                self.devices = [d for d in self.devices if d["id"] not in gone]
                self._save()
        return gone


# -------------------- the link
class TabletLink:
    """``session(device)`` gives the token of the tablet's own sign-in, or None when its account may
    not have one; ``ended(ids)`` ends the sign-ins of tablets that were removed."""

    def __init__(
        self,
        profile: Path,
        web_port: int,
        web_origin: str,
        *,
        session,
        ended=lambda ids: None,
        port: int = PORT,
        clock=time.time,
        tailscale=None,
        audit=None,
    ):
        self.folder = Path(profile) / "tablet"
        self.folder.mkdir(parents=True, exist_ok=True)
        for name in OLD_FILES:
            with contextlib.suppress(OSError):
                (self.folder / name).unlink(missing_ok=True)
        self.web_port, self.web_origin, self.port, self.clock = web_port, web_origin, port, clock
        self.session, self.ended = session, ended
        self.tailscale = tailscale or Tailscale()
        self.audit = audit or (lambda action, **details: None)
        self.devices = DeviceStore(self.folder / "link-devices.json", clock)
        self.lock = threading.RLock()
        self.turn = threading.Lock()  # one opening or closing at a time
        self.server = self.address = self.fingerprint = self.problem = None
        self.code: dict | None = None
        self.owners: dict[str, tuple[bool, float]] = {}
        self.wake, self.closing = threading.Event(), threading.Event()
        self.worker = threading.Thread(target=self._run, daemon=True)

    # -------------------- opening and closing
    def begin(self) -> None:
        self.worker.start()

    def _run(self):
        while not self.closing.is_set():
            with contextlib.suppress(
                Exception
            ):  # a failed look is repeated; it must not end the watching
                self.look()
            wait = None if not self.wanted() else RECHECK_SECONDS if self.server else RETRY_SECONDS
            self.wake.wait(wait)
            self.wake.clear()

    def _code_active(self) -> bool:
        code = self.code
        return code is not None and self.clock() <= code["until"]

    def wanted(self) -> bool:
        return self._code_active() or bool(self.devices.active())

    def look(self) -> None:
        """Opens, keeps or closes the link: open while a tablet is wanted and Tailscale is up."""
        with self.turn:
            if self.closing.is_set() or not self.wanted():
                self.problem = None
                return self._close("no_tablet")
            try:
                address = self.tailscale.address()
            except LinkError as exc:
                self.problem = exc.code
                return self._close(exc.code)
            if self.server is not None and address != self.address:
                self._close("address_changed")
            if self.server is None:
                self._open(address)

    def _open(self, address: str) -> None:
        cert, key, fingerprint = ensure_certificate(self.folder, address)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(cert, key)
        try:
            server = _LinkServer((address, self.port), _Handler, self)
        except OSError:
            self.problem = "port_in_use"
            return
        server.socket = context.wrap_socket(
            server.socket, server_side=True, do_handshake_on_connect=False
        )
        with self.lock:
            self.server, self.address, self.fingerprint, self.problem = (
                server,
                address,
                fingerprint,
                None,
            )
            self.port = server.server_address[1]
            self.owners.clear()
        threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.25}, daemon=True
        ).start()
        self.audit("tablet.link_open")

    def _close(self, reason: str) -> None:
        with self.lock:
            server, self.server = self.server, None
        if server is None:
            return
        server.shutdown()
        server.server_close()
        server.drop()
        self.audit("tablet.link_close", reason=reason)

    def close(self) -> None:
        self.closing.set()
        self.wake.set()
        with self.turn:
            self.code = None
            self._close("server_shutdown")

    # -------------------- adding and removing a tablet
    def add(self, user_id: str) -> dict:
        address = self.tailscale.address()  # says at once what is missing
        with self.lock:
            secret = f"{secrets.randbelow(10**8):08d}"
            self.code = {
                "secret": secret,
                "until": self.clock() + CODE_SECONDS,
                "tries": CODE_TRIES,
                "userId": user_id,
            }
        self.look()
        if self.server is None:
            self.code = None
            raise LinkError(self.problem or "tailscale_off")
        self.wake.set()
        return self.status() | {
            "code": {"digits": setup_code(address, secret), "expiresInSeconds": CODE_SECONDS}
        }

    def cancel(self) -> dict:
        self.code = None
        self.look()
        return self.status()

    def redeem(self, digits: str) -> str | None:
        with self.lock:
            code = self.code
            if code is None or self.clock() > code["until"]:
                self.code = None
                return None
            if not hmac.compare_digest(code["secret"].encode(), digits.strip().encode()):
                code["tries"] -= 1
                if code["tries"] <= 0:
                    self.code = None
                return None
            self.code = None
            token = self.devices.add(code["userId"])
        self.audit("tablet.paired")
        return token

    def remove(self, user_id: str | None = None) -> int:
        """Forgets the tablets, ends their sign-ins and cuts their open connections."""
        gone = self.devices.remove(user_id)
        if gone:
            self.ended(gone)
            server = self.server
            if server is not None:
                server.drop()
            self.wake.set()
        return len(gone)

    def status(self) -> dict:
        now, code = self.clock(), self.code
        tablets = [
            {
                "id": d["id"],
                "pairedAt": int(d["pairedAt"]),
                "lastSeen": int(d["lastSeen"]),
                "online": self.server is not None and now - d["lastSeen"] <= ONLINE_SECONDS,
            }
            for d in self.devices.active()
        ]
        state = (
            "open"
            if self.server is not None
            else self.problem or ("opening" if self.wanted() else "none")
        )
        waiting = (
            {"digits": None, "expiresInSeconds": int(code["until"] - now)}
            if code and self._code_active()
            else None
        )
        return {"state": state, "tablets": tablets, "code": waiting}

    # -------------------- who asks
    def is_mine(self, address: str) -> bool:
        with self.lock:
            known = self.owners.get(address)
        if known and time.monotonic() - known[1] < OWNER_SECONDS:
            return known[0]
        mine = self.tailscale.is_mine(address)
        with self.lock:
            if mine:  # a "no" may only mean that Tailscale did not answer: asked again next time
                self.owners[address] = (True, time.monotonic())
            else:
                self.owners.pop(address, None)
        return mine


class _LinkServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False  # on Windows this would let a second program share the port

    def __init__(self, address, handler, link):
        self.link, self.open_connections, self.guard = link, set(), threading.Lock()
        super().__init__(address, handler)

    def finish_request(self, request, client_address):
        # Runs in the connection's own thread.
        # In accept() one silent connection would hold up every other one,
        # and a tablet's browser opens such spare connections by itself.
        with self.guard:
            self.open_connections.add(request)
        try:
            request.settimeout(HANDSHAKE_SECONDS)
            request.do_handshake()
            super().finish_request(request, client_address)
        finally:
            with self.guard:
                self.open_connections.discard(request)

    def drop(self):
        """Ends every open connection, also an event stream of a tablet that was just removed."""
        with self.guard:
            connections = list(self.open_connections)
        for connection in connections:
            with contextlib.suppress(OSError):
                connection.shutdown(socket.SHUT_RDWR)

    def handle_error(
        self, request, client_address
    ):  # broken handshakes and connections: stay quiet
        pass


class _Handler(BaseHTTPRequestHandler):
    server_version = "AgNobetTablet"
    sys_version = ""
    protocol_version = "HTTP/1.1"
    timeout = IDLE_SECONDS

    def log_message(self, *args):  # no request log: paths could reveal what is being watched
        pass

    @property
    def link(self) -> TabletLink:
        return self.server.link

    def parse_request(self):
        self.unread = True
        return super().parse_request()

    def _read(self, length: int) -> bytes:
        self.unread = False
        return self.rfile.read(length)

    def _skip(self):
        """Lets a refused request finish sending: closing before that resets the connection, and the
        tablet would see a broken connection instead of the reason."""
        raw = self.headers.get("Content-Length") or ""
        left = min(int(raw), MAX_SKIP) if self.unread and raw.isdigit() else 0
        with contextlib.suppress(OSError):
            self.connection.settimeout(2)
            while left > 0 and (part := self.rfile.read1(min(left, 65536))):
                left -= len(part)

    def _refuse(self, status, code):
        # The body of a refused request is not used. On a kept connection it would be taken for the
        # next request, so the connection ends here and the browser opens a new one.
        body = json.dumps({"error": code}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        self._skip()

    def _go(self, place, *cookies):
        self.send_response(303)
        for cookie in cookies:
            self.send_header("Set-Cookie", cookie)
        self.send_header("Location", place)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _device(self) -> dict | None:
        jar = SimpleCookie()
        with contextlib.suppress(CookieError):
            jar.load(self.headers.get("Cookie", ""))
        morsel = jar.get(DEVICE_COOKIE)
        return self.link.devices.find(morsel.value if morsel else None)

    def _serve(self):
        if not self.link.is_mine(self.client_address[0]):
            return self._refuse(403, "not_your_device")
        path = urlsplit(self.path).path
        if path == "/__tablet/pair":
            return (
                self._pair() if self.command == "POST" else self._refuse(405, "method_not_allowed")
            )
        device = self._device()
        if device is None:
            return self._refuse(401, "tablet_not_paired")
        if path in ("/", "/login") and self.command in ("GET", "HEAD"):
            return self._go(HOME)  # the tablet is always signed in
        token = self.link.session(device)
        if token is None:
            return self._refuse(401, "tablet_not_paired")
        self._forward(device, token)

    def do_GET(self):
        self._serve()

    def do_HEAD(self):
        self._serve()

    def do_POST(self):
        self._serve()

    def do_PATCH(self):
        self._serve()

    def do_PUT(self):
        self._refuse(405, "method_not_allowed")

    def do_DELETE(self):
        self._refuse(405, "method_not_allowed")

    def do_OPTIONS(self):
        self._refuse(405, "method_not_allowed")

    def _pair(self):
        raw = self.headers.get("Content-Length") or ""
        if not raw.isdigit() or not 0 < int(raw) <= 256:
            return self._refuse(413, "invalid_input")
        form = parse_qs(self._read(int(raw)).decode("ascii", "replace"))
        token = self.link.redeem((form.get("code") or [""])[0])
        if token is None:
            return self._refuse(401, "code_invalid")
        self._go(
            HOME,
            f"{DEVICE_COOKIE}={token}; Path=/; Secure; HttpOnly; SameSite=Strict; "
            f"Max-Age={COOKIE_DAYS * 86400}",
        )

    def _request_headers(self, token) -> dict | None:
        """The headers for the local web app, or None when the request names another origin."""
        mine, headers = f"https://{self.link.address}:{self.link.port}", {}
        for key, value in self.headers.items():
            low = key.lower()
            if low in HOP or low in ("cookie", "forwarded") or low.startswith("x-forwarded-"):
                continue
            if low == "origin":
                if value != mine:
                    return None
                value = self.link.web_origin
            elif low == "referer":
                if not value.startswith(mine + "/"):
                    continue
                value = self.link.web_origin + value[len(mine) :]
            headers[key] = value
        # Its own cookies without its token; the sign-in is added here and never reaches the tablet.
        own = [
            p
            for p in (s.strip() for s in self.headers.get("Cookie", "").split(";"))
            if p and not p.startswith((DEVICE_COOKIE + "=", SESSION_COOKIE + "="))
        ]
        headers["Cookie"] = "; ".join([*own, f"{SESSION_COOKIE}={token}"])
        headers["Host"] = f"127.0.0.1:{self.link.web_port}"
        return headers

    def _body(self, headers) -> tuple[bool, bytes | None]:
        if self.command not in ("POST", "PATCH"):
            return True, None
        raw = self.headers.get("Content-Length") or "0"
        if self.headers.get("Transfer-Encoding") or not raw.isdigit() or int(raw) > MAX_BODY:
            return False, None
        body = self._read(int(raw))
        headers["Content-Length"] = str(len(body))
        return True, body

    def _forward(self, device, token):
        headers = self._request_headers(token)
        if headers is None:
            return self._refuse(403, "csrf_origin")
        fine, body = self._body(headers)
        if not fine:
            return self._refuse(413, "invalid_input")
        stream = "text/event-stream" in self.headers.get("Accept", "")
        upstream = http.client.HTTPConnection(
            "127.0.0.1", self.link.web_port, timeout=None if stream else 60
        )
        try:
            try:
                upstream.request(self.command, self.path, body=body, headers=headers)
                reply = upstream.getresponse()
            except (OSError, http.client.HTTPException):
                return self._refuse(503, "starting")  # the tablet application waits and asks again
            self._answer(reply, device)
        except (OSError, http.client.HTTPException):
            self.close_connection = True
        finally:
            upstream.close()

    def _answer(self, reply, device):
        self.send_response(reply.status, reply.reason)
        length = reply.getheader("Content-Length")
        chunked = length is None and self.command != "HEAD" and reply.status not in (204, 304)
        for key, value in reply.getheaders():
            low = key.lower()
            if low in HOP or (low == "set-cookie" and value.startswith(SESSION_COOKIE + "=")):
                continue
            if low == "location" and value.startswith(self.link.web_origin):
                value = value[len(self.link.web_origin) :] or "/"
            self.send_header(key, value)
        if chunked:
            self.send_header("Transfer-Encoding", "chunked")
        elif length is not None:
            self.send_header("Content-Length", length)
        self.end_headers()
        if self.command == "HEAD":
            return
        checked = time.monotonic()
        while data := reply.read1(65536):
            self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n" if chunked else data)
            self.wfile.flush()
            if time.monotonic() - checked > 30:  # a long event stream: still a paired tablet?
                checked = time.monotonic()
                known = self._device()
                if known is None or self.link.session(known) is None:
                    self.close_connection = True
                    return
        if chunked:
            self.wfile.write(b"0\r\n\r\n")
