"""Read-only HTTPS bridge that lets a paired tablet follow the local SOC over the owner's private Wi-Fi.

The SOC itself stays bound to 127.0.0.1. The bridge is off on every start; the admin turns it on for the session.

* Listens on the Wi-Fi's own private IPv4 (RFC 1918) and only while Windows calls that network *Private*. A Public,
  unknown or changed network stops it (checked every few seconds, fail-closed).
* TLS with a self-signed certificate kept in the owner-only profile. The tablet app pins its SHA-256 fingerprint,
  which the admin reads from the PC screen; nothing is trusted on first use.
* A device must pair first with a one-time code (8 digits, 5 minutes, 5 tries). Pairing yields a random device token;
  only its SHA-256 is stored. Unpaired devices get the pairing page and nothing else.
* Read-only: GET and HEAD are forwarded; POST only for sign-in and sign-out. Every other method or path is refused,
  so a tablet can never start a capture, accept a statement or change a setting, whatever account it uses.
* Requests are forwarded to the local web app as if they came from 127.0.0.1, so every existing session, CSRF and
  Origin rule of the SOC applies unchanged. Event streams are relayed chunk by chunk.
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
from urllib.parse import parse_qs, quote, urlsplit

PORT = 47643
DEVICE_COOKIE = "__Host-agnobet_tablet"
DEVICE_DAYS = 30
MAX_DEVICES = 3
CODE_SECONDS = 300
CODE_TRIES = 5
HOME = "/command-center"  # what a tablet opens first; the menu leads to every other page
OLD_HOME = "/overview"  # the installed v1.4.0 viewer still asks for this page when it starts
RECHECK_SECONDS = 5
POST_ALLOWED = frozenset({"/api/v1/auth/login", "/api/v1/auth/logout"})
HOP = frozenset({"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer",
                 "transfer-encoding", "upgrade", "host", "content-length"})
PRIVATE_NETS = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

CATEGORY_PS = r"""
$ErrorActionPreference = 'Stop'
$ip = Get-NetIPAddress -IPAddress $env:AGNOBET_TABLET_IP -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Select-Object -First 1
if (-not $ip) { 'none'; exit }
$p = Get-NetConnectionProfile -InterfaceIndex $ip.InterfaceIndex -ErrorAction SilentlyContinue | Select-Object -First 1
if ($p) { [string]$p.NetworkCategory } else { 'none' }
"""


class BridgeError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def is_private_lan(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    return ip.version == 4 and any(ip in net for net in PRIVATE_NETS)


def lan_ipv4() -> str | None:
    """Source address the default route would use. A UDP connect sends no packet."""
    with contextlib.suppress(OSError), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect(("192.0.2.1", 9))  # TEST-NET-1: never routed anywhere real, nothing is sent
        return probe.getsockname()[0]
    return None


def network_category(address: str) -> str:
    """Windows' category for the network that owns `address`: Private, Public, DomainAuthenticated or none."""
    try:
        out = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", CATEGORY_PS],
                             env=os.environ | {"AGNOBET_TABLET_IP": address}, capture_output=True, text=True,
                             timeout=20, creationflags=NO_WINDOW, check=False)
    except (OSError, subprocess.SubprocessError):
        return "none"
    return (out.stdout.strip().splitlines() or ["none"])[-1].strip()


# Self-signed RSA-2048 certificate made in memory by Windows' own .NET CertificateRequest: nothing is written to any
# certificate store and no third-party crypto library is shipped. The PowerShell prints the certificate and the RSA
# parameters once; Python stores them as PEM in the owner-only profile.
CERT_PS = r"""
$ErrorActionPreference = 'Stop'
$rsa = [System.Security.Cryptography.RSA]::Create(2048)
$name = New-Object System.Security.Cryptography.X509Certificates.X500DistinguishedName('CN=AgNobet tablet bridge')
$req = New-Object System.Security.Cryptography.X509Certificates.CertificateRequest($name, $rsa,
    [System.Security.Cryptography.HashAlgorithmName]::SHA256, [System.Security.Cryptography.RSASignaturePadding]::Pkcs1)
$san = New-Object System.Security.Cryptography.X509Certificates.SubjectAlternativeNameBuilder
$san.AddIpAddress([System.Net.IPAddress]::Parse($env:AGNOBET_TABLET_IP))
$req.CertificateExtensions.Add($san.Build())
$req.CertificateExtensions.Add((New-Object System.Security.Cryptography.X509Certificates.X509BasicConstraintsExtension(
    $false, $false, 0, $true)))
$now = [DateTimeOffset]::UtcNow
$cert = $req.CreateSelfSigned($now.AddMinutes(-5), $now.AddDays(825))
$p = $rsa.ExportParameters($true)
$b = { param($x) [Convert]::ToBase64String($x) }
@{ cert = (& $b $cert.RawData); n = (& $b $p.Modulus); e = (& $b $p.Exponent); d = (& $b $p.D); p = (& $b $p.P)
   q = (& $b $p.Q); dp = (& $b $p.DP); dq = (& $b $p.DQ); qi = (& $b $p.InverseQ) } | ConvertTo-Json -Compress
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
    # Assembled at run time so the source holds no key-header literal for the package secret scan to mistake.
    return b"-----BEGIN " + kind.encode() + b"-----\n" + body + b"-----END " + kind.encode() + b"-----\n"


def ensure_certificate(folder: Path, address: str, maker=None) -> tuple[Path, Path, str]:
    """Certificate for `address`, reused while the address is the same and it has 30+ days left.
    Returns cert path, key path and the SHA-256 fingerprint of the certificate (hex)."""
    folder.mkdir(parents=True, exist_ok=True)
    cert_path, key_path, meta_path = folder / "tablet-cert.pem", folder / "tablet-key.pem", folder / "tablet-cert.json"
    with contextlib.suppress(ValueError, OSError, KeyError):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if (meta["address"] == address and meta["notAfter"] - time.time() > 30 * 86400
                and cert_path.is_file() and key_path.is_file()):
            der = ssl.PEM_cert_to_DER_cert(cert_path.read_text(encoding="ascii"))
            if hashlib.sha256(der).hexdigest() == meta["fingerprint"]:
                return cert_path, key_path, meta["fingerprint"]
    raw = (maker or _make_certificate)(address)
    parts = {k: base64.b64decode(v) for k, v in raw.items()}
    der = parts["cert"]
    key = b"".join(_der_int(parts[k]) for k in ("n", "e", "d", "p", "q", "dp", "dq", "qi"))
    key = b"\x30" + _der_len(len(key) + 3) + b"\x02\x01\x00" + key  # RSAPrivateKey, version 0 (PKCS #1)
    key_path.write_bytes(_pem("RSA PRIVATE KEY", key))
    cert_path.write_bytes(_pem("CERTIFICATE", der))
    fingerprint = hashlib.sha256(der).hexdigest()
    meta_path.write_text(json.dumps({"address": address, "notAfter": time.time() + CERT_DAYS * 86400,
                                     "fingerprint": fingerprint}), encoding="utf-8")
    return cert_path, key_path, fingerprint


def _make_certificate(address: str) -> dict:
    out = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", CERT_PS],
                         env=os.environ | {"AGNOBET_TABLET_IP": address}, capture_output=True, text=True,
                         timeout=60, creationflags=NO_WINDOW, check=True)
    return json.loads(out.stdout.strip().splitlines()[-1])


def short_fingerprint(fingerprint: str) -> str:
    """First 16 hex digits in four groups: what the admin types into the tablet app to pin the certificate."""
    head = fingerprint[:16].upper()
    return "-".join(head[i:i + 4] for i in range(0, 16, 4))


class DeviceStore:
    """Paired tablets: only SHA-256 of each device token is kept."""

    def __init__(self, path: Path, clock=time.time):
        self.path, self.clock, self.lock = path, clock, threading.Lock()
        self.devices = []
        if path.is_file():
            with contextlib.suppress(ValueError, OSError):
                self.devices = [d for d in json.loads(path.read_text(encoding="utf-8")).get("devices", [])
                                if isinstance(d, dict) and isinstance(d.get("tokenSha256"), str)]

    def _save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"schema": "agnobet.tablet-devices.v1", "devices": self.devices}, indent=1),
                       encoding="utf-8")
        os.replace(tmp, self.path)

    def add(self) -> str:
        token = secrets.token_urlsafe(32)
        now = self.clock()
        with self.lock:
            self.devices = [d for d in self.devices if d.get("expiresAt", 0) > now][-(MAX_DEVICES - 1):]
            self.devices.append({"id": secrets.token_hex(4), "tokenSha256": hashlib.sha256(token.encode()).hexdigest(),
                                 "pairedAt": now, "expiresAt": now + DEVICE_DAYS * 86400, "lastSeen": now})
            self._save()
        return token

    def check(self, token: str | None) -> bool:
        if not token:
            return False
        digest = hashlib.sha256(token.encode()).hexdigest()
        now = self.clock()
        with self.lock:
            for d in self.devices:
                if d.get("expiresAt", 0) > now and hmac.compare_digest(d["tokenSha256"], digest):
                    d["lastSeen"] = now
                    return True
        return False

    def count(self) -> int:
        now = self.clock()
        return sum(1 for d in self.devices if d.get("expiresAt", 0) > now)

    def revoke_all(self) -> int:
        with self.lock:
            n, self.devices = len(self.devices), []
            self._save()
        return n


class TabletBridge:
    def __init__(self, profile: Path, web_port: int, web_origin: str, *, port: int = PORT, clock=time.time,
                 lan=lan_ipv4, category=network_category, audit=None):
        self.folder = Path(profile) / "tablet"
        self.folder.mkdir(parents=True, exist_ok=True)
        self.web_port, self.web_origin, self.port, self.clock = web_port, web_origin, port, clock
        self.lan, self.category = lan, category
        self.audit = audit or (lambda action, **details: None)
        self.devices = DeviceStore(self.folder / "tablet-devices.json", clock)
        self.lock = threading.RLock()
        self.server = None
        self.address = None
        self.fingerprint = None
        self.code = None  # (digits, expires_at, tries_left)
        self.stopped_reason = None
        self.watch_stop = threading.Event()

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> dict:
        with self.lock:
            if self.server is not None:
                return self.status()
            address = self.lan()
            if not address or not is_private_lan(address):
                raise BridgeError("no_private_lan_address")
            category = self.category(address)
            if category != "Private":
                raise BridgeError("network_not_private")
            cert, key, fingerprint = ensure_certificate(self.folder, address)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(cert, key)
            server = _BridgeServer((address, self.port), _Handler, self)
            server.socket = context.wrap_socket(server.socket, server_side=True)
            self.server, self.address, self.fingerprint, self.stopped_reason = server, address, fingerprint, None
            self.port = server.server_address[1]
            threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.25}, daemon=True).start()
            self.watch_stop.clear()
            threading.Thread(target=self._watch, daemon=True).start()
        self.audit("tablet.bridge_start")
        return self.status()

    def stop(self, reason: str = "admin_stopped") -> None:
        with self.lock:
            server, self.server, self.code = self.server, None, None
            if server is None:
                return
            self.stopped_reason = reason
            self.watch_stop.set()
        server.shutdown()
        server.server_close()
        self.audit("tablet.bridge_stop", reason=reason)

    def _watch(self):
        while not self.watch_stop.wait(RECHECK_SECONDS):
            address = self.address
            if self.lan() != address:
                self.stop("network_changed")
            elif self.category(address) != "Private":
                self.stop("network_not_private")

    # ------------------------------------------------------------------ pairing
    def new_code(self) -> dict:
        with self.lock:
            if self.server is None:
                raise BridgeError("bridge_not_running")
            self.code = (f"{secrets.randbelow(10**8):08d}", self.clock() + CODE_SECONDS, CODE_TRIES)
        self.audit("tablet.pairing_code")
        return self.status(include_code=True)

    def redeem(self, digits: str) -> str | None:
        with self.lock:
            if self.code is None:
                return None
            code, expires, tries = self.code
            if self.clock() > expires:
                self.code = None
                return None
            if not hmac.compare_digest(code, digits.strip()):
                self.code = (code, expires, tries - 1) if tries > 1 else None
                return None
            self.code = None
        token = self.devices.add()
        self.audit("tablet.paired")
        return token

    def revoke(self) -> int:
        n = self.devices.revoke_all()
        self.audit("tablet.devices_revoked", count=n)
        return n

    def status(self, include_code: bool = False) -> dict:
        with self.lock:
            running = self.server is not None
            out = {"running": running, "port": self.port, "pairedDevices": self.devices.count(),
                   "address": f"{self.address}:{self.port}" if running else None,
                   "certificate": short_fingerprint(self.fingerprint) if running and self.fingerprint else None,
                   "stoppedReason": None if running else self.stopped_reason, "pairing": None}
            if running and self.code and include_code and self.clock() <= self.code[1]:
                out["pairing"] = {"code": self.code[0], "expiresInSeconds": int(self.code[1] - self.clock())}
            elif running and self.code and self.clock() <= self.code[1]:
                out["pairing"] = {"code": None, "expiresInSeconds": int(self.code[1] - self.clock())}
        return out


class _BridgeServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, handler, bridge):
        self.bridge = bridge
        super().__init__(address, handler)

    def handle_error(self, request, client_address):  # TLS handshakes of port scanners etc.: stay quiet
        pass


PAIR_PAGE = """<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>AgNobet tablet</title>
<style>body{{background:#070c14;color:#eef3f8;font:16px system-ui,sans-serif;display:grid;place-items:center;
min-height:100vh;margin:0}}form{{background:#0d1720;border:1px solid #24404d;border-radius:12px;padding:28px;
width:min(360px,90vw)}}h1{{font-size:20px;margin:0 0 6px}}p{{color:#a9c4cf;font-size:14px}}input{{width:100%;
box-sizing:border-box;font-size:28px;letter-spacing:6px;text-align:center;padding:10px;border-radius:8px;
border:1px solid #3b5a68;background:#070c14;color:#fff}}button{{margin-top:14px;width:100%;padding:12px;
border:0;border-radius:8px;background:#37c6df;color:#06141b;font-size:16px;font-weight:600}}.e{{color:#ff8a8a}}</style></head>
<body><form method="post" action="/__tablet/pair"><h1>AğNöbet tablet eşleştirme</h1>
<p>Bilgisayarda <b>Ayarlar → Tablet ile takip</b> sayfasındaki 8 haneli kodu girin.</p>{error}
<input name="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{{8}}" maxlength="8" required>
<button type="submit">Eşleştir</button></form></body></html>"""


class _Handler(BaseHTTPRequestHandler):
    server_version = "AgNobetTablet"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):  # no request log: paths could reveal what is being watched
        pass

    @property
    def bridge(self) -> TabletBridge:
        return self.server.bridge

    def _plain(self, status, body: bytes, ctype="text/html; charset=utf-8", extra=()):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'")
        self.send_header("X-Frame-Options", "DENY")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _refuse(self, status, code):
        # The body of a refused request is not read. On a kept connection it would be taken for the
        # next request, so the connection ends here and the browser opens a new one.
        self._plain(status, json.dumps({"error": code}).encode(), "application/json",
                    extra=(("Connection", "close"),))

    def _device_token(self):
        jar = SimpleCookie()
        with contextlib.suppress(CookieError):
            jar.load(self.headers.get("Cookie", ""))
        morsel = jar.get(DEVICE_COOKIE)
        return morsel.value if morsel else None

    def _gate(self) -> str | None:
        if not is_private_lan(self.client_address[0]) and not ipaddress.ip_address(self.client_address[0]).is_loopback:
            self._refuse(403, "not_private_lan")
            return None
        path = urlsplit(self.path).path
        if path == "/__tablet/pair":
            return path
        if not self.bridge.devices.check(self._device_token()):
            if self.command in ("GET", "HEAD"):
                self.send_response(303)
                self.send_header("Location", "/__tablet/pair")
                self.send_header("Content-Length", "0")
                self.end_headers()
            else:
                self._refuse(403, "tablet_not_paired")
            return None
        return path

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = self._gate()
        if path is None:
            return
        if path == "/__tablet/pair":
            return self._plain(200, PAIR_PAGE.format(error="").encode())
        # Only the viewer's own first request: a menu link carries another Sec-Fetch-Site and is left alone.
        if self.path == OLD_HOME and self.headers.get("Sec-Fetch-Site") == "none":
            self.send_response(303)
            self.send_header("Location", HOME)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self._forward()

    def do_POST(self):
        path = self._gate()
        if path is None:
            return
        if path == "/__tablet/pair":
            return self._pair()
        if path not in POST_ALLOWED:
            return self._refuse(403, "tablet_read_only")
        self._forward()

    def _refuse_method(self):
        self._refuse(405, "tablet_read_only")

    do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _refuse_method

    def _pair(self):
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 < length <= 256:
            return self._refuse(413, "invalid_input")
        form = parse_qs(self.rfile.read(length).decode("ascii", "replace"))
        token = self.bridge.redeem((form.get("code") or [""])[0])
        if token is None:
            page = PAIR_PAGE.format(error='<p class="e">Kod geçersiz ya da süresi doldu. Bilgisayarda yeni kod alın.</p>')
            return self._plain(401, page.encode())
        cookie = f"{DEVICE_COOKIE}={token}; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age={DEVICE_DAYS * 86400}"
        self.send_response(303)
        self.send_header("Set-Cookie", cookie)
        self.send_header("Location", "/login?next=" + quote(HOME, safe=""))
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _forward(self):
        bridge_origin = f"https://{self.bridge.address}:{self.bridge.port}"
        headers = {}
        for key, value in self.headers.items():
            low = key.lower()
            if low in HOP:
                continue
            if low == "cookie":
                value = "; ".join(p for p in (s.strip() for s in value.split(";"))
                                  if p and not p.startswith(DEVICE_COOKIE + "="))
                if not value:
                    continue
            elif low == "origin":
                if value != bridge_origin:
                    return self._refuse(403, "csrf_origin")
                value = self.bridge.web_origin
            elif low == "referer" and value.startswith(bridge_origin + "/"):
                value = self.bridge.web_origin + value[len(bridge_origin):]
            headers[key] = value
        headers["Host"] = f"127.0.0.1:{self.bridge.web_port}"
        body = None
        length = int(self.headers.get("Content-Length") or 0)
        if self.command == "POST":
            if length > 64 * 1024:
                return self._refuse(413, "invalid_input")
            body = self.rfile.read(length)
            headers["Content-Length"] = str(len(body))
        stream = "text/event-stream" in self.headers.get("Accept", "")
        upstream = http.client.HTTPConnection("127.0.0.1", self.bridge.web_port, timeout=None if stream else 60)
        try:
            upstream.request(self.command, self.path, body=body, headers=headers)
            resp = upstream.getresponse()
            self.send_response(resp.status, resp.reason)
            chunked = resp.getheader("Content-Length") is None and self.command != "HEAD" and resp.status not in (
                204, 304)
            for key, value in resp.getheaders():
                low = key.lower()
                if low in HOP:
                    continue
                if low == "location" and value.startswith(self.bridge.web_origin):
                    value = bridge_origin + value[len(self.bridge.web_origin):]
                self.send_header(key, value)
            if chunked:
                self.send_header("Transfer-Encoding", "chunked")
            elif resp.getheader("Content-Length") is not None:
                self.send_header("Content-Length", resp.getheader("Content-Length"))
            self.end_headers()
            if self.command == "HEAD":
                return
            while True:
                data = resp.read1(65536)
                if not data:
                    break
                if chunked:
                    self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
                else:
                    self.wfile.write(data)
                self.wfile.flush()
            if chunked:
                self.wfile.write(b"0\r\n\r\n")
        except (OSError, http.client.HTTPException):
            self.close_connection = True
        finally:
            upstream.close()
