"""Read-only tablet bridge: private-network gate, pinned TLS, one-time pairing, read-only forwarding, live streams."""
import hashlib
import http.client
import json
import socket
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlencode

import pytest

import tablet_bridge as tb

WEB_ORIGIN_FAKE = "http://127.0.0.1:47631"


class Upstream(BaseHTTPRequestHandler):
    """Stands in for the local web app: records every request it receives."""
    protocol_version = "HTTP/1.1"
    seen: list = []

    def log_message(self, *a):
        pass

    def _record(self, body=b""):
        Upstream.seen.append({"method": self.command, "path": self.path, "headers": dict(self.headers), "body": body})

    def do_GET(self):
        self._record()
        if self.path == "/stream":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for i in range(3):
                self.wfile.write(f"data: {i}\n\n".encode())
                self.wfile.flush()
                time.sleep(0.4)
            self.close_connection = True
            return
        if self.path == "/redirect":
            self.send_response(307)
            self.send_header("Location", WEB_ORIGIN_FAKE + "/login?next=%2Foverview")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        body = b"<html>soc</html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Set-Cookie", "__Host-agnobet_session=s1; Path=/; Secure; HttpOnly; SameSite=Strict")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self._record(body)
        out = b'{"ok":true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)


@pytest.fixture()
def env(tmp_path, monkeypatch):
    Upstream.seen = []
    upstream = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    threading.Thread(target=upstream.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    real = tb.is_private_lan
    monkeypatch.setattr(tb, "is_private_lan", lambda a: a.startswith("127.") or real(a))
    state = {"lan": "127.0.0.1", "category": "Private", "now": 1000.0}
    bridge = tb.TabletBridge(tmp_path, upstream.server_address[1], WEB_ORIGIN_FAKE, port=0,
                             clock=lambda: state["now"], lan=lambda: state["lan"],
                             category=lambda _a: state["category"])
    bridge.web_origin = WEB_ORIGIN_FAKE
    yield bridge, state, tmp_path
    bridge.stop("test_done")
    upstream.shutdown()
    upstream.server_close()


def call(bridge, method, path, body=None, headers=None, form=False, pin=True):
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    conn = http.client.HTTPSConnection("127.0.0.1", bridge.port, context=context, timeout=10)
    h = dict(headers or {})
    payload = None
    if body is not None:
        payload = urlencode(body).encode() if form else json.dumps(body).encode()
        h["Content-Type"] = "application/x-www-form-urlencoded" if form else "application/json"
    conn.request(method, path, body=payload, headers=h)
    if pin:  # what the tablet app does: the presented certificate must be the one shown on the PC
        der = conn.sock.getpeercert(binary_form=True)
        assert hashlib.sha256(der).hexdigest() == bridge.fingerprint
    resp = conn.getresponse()
    data = resp.read()
    conn.close()
    return resp, data


def pair(bridge):
    code = bridge.new_code()["pairing"]["code"]
    resp, _ = call(bridge, "POST", "/__tablet/pair", {"code": code}, form=True)
    assert resp.status == 303
    cookie = resp.getheader("Set-Cookie")
    return cookie.split(";")[0]


def test_it_only_starts_on_a_private_lan_that_windows_calls_private(env):
    bridge, state, _ = env
    for lan, category, error in (("8.8.8.8", "Private", "no_private_lan_address"), (None, "Private",
                                 "no_private_lan_address"), ("127.0.0.1", "Public", "network_not_private"),
                                 ("127.0.0.1", "none", "network_not_private")):
        state["lan"], state["category"] = lan, category
        with pytest.raises(tb.BridgeError, match=error):
            bridge.start()
        assert bridge.server is None
    assert tb.is_private_lan("192.168.1.5") and tb.is_private_lan("10.0.0.2") and tb.is_private_lan("172.20.1.1")
    assert not tb.is_private_lan("172.32.0.1") and not tb.is_private_lan("169.254.1.1")


def test_an_unpaired_device_sees_only_the_pairing_page(env):
    bridge, _, _ = env
    bridge.start()
    resp, _ = call(bridge, "GET", "/overview")
    assert resp.status == 303 and resp.getheader("Location") == "/__tablet/pair"
    resp, data = call(bridge, "POST", "/api/v1/auth/login", {"username": "admin", "password": "x"})
    assert resp.status == 403 and json.loads(data)["error"] == "tablet_not_paired"
    resp, data = call(bridge, "GET", "/__tablet/pair")
    assert resp.status == 200 and "8 haneli" in data.decode()
    assert Upstream.seen == []


def test_pairing_is_one_time_short_lived_and_limited(env, tmp_path):
    bridge, state, _ = env
    bridge.start()
    code = bridge.new_code()["pairing"]["code"]
    for _ in range(tb.CODE_TRIES):
        assert call(bridge, "POST", "/__tablet/pair", {"code": "00000000" if code != "00000000" else "11111111"},
                    form=True)[0].status == 401
    assert call(bridge, "POST", "/__tablet/pair", {"code": code}, form=True)[0].status == 401  # burnt

    code = bridge.new_code()["pairing"]["code"]
    state["now"] += tb.CODE_SECONDS + 1
    assert call(bridge, "POST", "/__tablet/pair", {"code": code}, form=True)[0].status == 401  # expired

    cookie = pair(bridge)
    name, token = cookie.split("=", 1)
    assert name == tb.DEVICE_COOKIE
    stored = (tmp_path / "tablet" / "tablet-devices.json").read_text(encoding="utf-8")
    assert token not in stored and hashlib.sha256(token.encode()).hexdigest() in stored
    assert bridge.status()["pairing"] is None  # the code was used up


def test_a_paired_tablet_follows_the_soc_as_if_it_were_local(env):
    bridge, _, _ = env
    bridge.start()
    cookie = pair(bridge)
    resp, data = call(bridge, "GET", "/overview", headers={"Cookie": f"{cookie}; agnobet_locale=tr"})
    assert resp.status == 200 and data == b"<html>soc</html>"
    assert "__Host-agnobet_session=s1" in resp.getheader("Set-Cookie")
    seen = Upstream.seen[-1]
    assert seen["headers"]["Host"] == "127.0.0.1:" + str(bridge.web_port)
    assert seen["headers"]["Cookie"] == "agnobet_locale=tr"  # the device token never reaches the SOC
    resp, _ = call(bridge, "GET", "/redirect", headers={"Cookie": cookie})
    assert resp.getheader("Location") == f"https://127.0.0.1:{bridge.port}/login?next=%2Foverview"


def test_a_tablet_starts_on_the_command_centre(env):
    bridge, _, _ = env
    bridge.start()
    code = bridge.new_code()["pairing"]["code"]
    resp, _ = call(bridge, "POST", "/__tablet/pair", {"code": code}, form=True)
    assert resp.getheader("Location") == "/login?next=%2Fcommand-center"
    cookie = resp.getheader("Set-Cookie").split(";")[0]
    # The v1.4.0 viewer opens /overview by itself when it starts.
    first = {"Cookie": cookie, "Sec-Fetch-Site": "none"}
    resp, _ = call(bridge, "GET", "/overview", headers=first)
    assert (resp.status, resp.getheader("Location")) == (303, "/command-center")
    assert Upstream.seen == []
    # The menu still reaches the old overview.
    menu = {"Cookie": cookie, "Sec-Fetch-Site": "same-origin"}
    assert call(bridge, "GET", "/overview", headers=menu)[0].status == 200
    assert Upstream.seen[-1]["path"] == "/overview"
    # An unpaired device learns nothing about the pages.
    resp, _ = call(bridge, "GET", "/overview", headers={"Sec-Fetch-Site": "none"})
    assert resp.getheader("Location") == "/__tablet/pair"


def test_the_tablet_is_read_only_whatever_account_it_uses(env):
    bridge, _, _ = env
    bridge.start()
    cookie = pair(bridge)
    origin = f"https://127.0.0.1:{bridge.port}"
    for path in ("/api/v1/windows/live/start", "/api/v1/live/settings/physical", "/api/v1/live/authorizations",
                 "/api/v1/admin/users", "/api/v1/admin/tablet/pair", "/overview"):
        resp, data = call(bridge, "POST", path, {}, headers={"Cookie": cookie, "Origin": origin})
        assert resp.status == 403 and json.loads(data)["error"] == "tablet_read_only"
    for method in ("PUT", "PATCH", "DELETE"):
        resp, _ = call(bridge, method, "/api/v1/admin/users/x", {}, headers={"Cookie": cookie})
        assert resp.status == 405
        assert resp.getheader("Connection") == "close"  # the body was not read
    assert Upstream.seen == []

    resp, _ = call(bridge, "POST", "/api/v1/auth/login", {"username": "analyst", "password": "p"},
                   headers={"Cookie": cookie, "Origin": origin})
    assert resp.status == 200
    assert Upstream.seen[-1]["headers"]["Origin"] == WEB_ORIGIN_FAKE
    resp, data = call(bridge, "POST", "/api/v1/auth/login", {}, headers={"Cookie": cookie, "Origin": "https://evil"})
    assert resp.status == 403 and json.loads(data)["error"] == "csrf_origin"


def test_live_event_streams_arrive_chunk_by_chunk(env):
    bridge, _, _ = env
    bridge.start()
    cookie = pair(bridge)
    context = ssl.create_default_context()
    context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
    raw = context.wrap_socket(socket.create_connection(("127.0.0.1", bridge.port), timeout=10))
    raw.sendall(f"GET /stream HTTP/1.1\r\nHost: x\r\nAccept: text/event-stream\r\nCookie: {cookie}\r\n\r\n".encode())
    started = time.monotonic()
    first = b""
    while b"data: 0" not in first:
        first += raw.recv(4096)
    assert time.monotonic() - started < 0.35  # the first event arrives before the upstream finishes (~1.2 s)
    rest = first
    while b"data: 2" not in rest:
        rest += raw.recv(4096)
    raw.close()


def test_a_network_that_turns_public_stops_the_bridge(env, monkeypatch):
    monkeypatch.setattr(tb, "RECHECK_SECONDS", 0.1)
    bridge, state, _ = env
    bridge.start()
    state["category"] = "Public"
    deadline = time.monotonic() + 3
    while bridge.server is not None and time.monotonic() < deadline:
        time.sleep(0.05)
    assert bridge.server is None and bridge.status()["stoppedReason"] == "network_not_private"


def test_revoking_devices_locks_every_tablet_out_and_the_certificate_is_kept(env):
    bridge, _, _ = env
    status = bridge.start()
    assert len(status["certificate"]) == 19 and status["certificate"].count("-") == 3
    cookie = pair(bridge)
    assert call(bridge, "GET", "/overview", headers={"Cookie": cookie})[0].status == 200
    bridge.revoke()
    assert call(bridge, "GET", "/overview", headers={"Cookie": cookie})[0].status == 303
    first = bridge.fingerprint
    bridge.stop()
    bridge.start()
    assert bridge.fingerprint == first  # the pin on the tablet stays valid for the same address


def test_only_an_admin_controls_the_bridge_and_every_action_is_audited(tmp_path, monkeypatch):
    import capture
    import server as srv_mod

    monkeypatch.setattr(capture, "discover", lambda: [])
    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    real = tb.is_private_lan
    monkeypatch.setattr(tb, "is_private_lan", lambda a: a.startswith("127.") or real(a))
    srv = srv_mod.LabServer(tmp_path)
    srv.tablet.port, srv.tablet.lan, srv.tablet.category = 0, (lambda: "127.0.0.1"), (lambda _a: "Private")
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def req(method, path, body=None, token=None, csrf=None):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        headers = {"Host": f"127.0.0.1:{port}"}
        if token:
            headers["Cookie"] = f"{srv_mod.COOKIE}={token}"
        payload = b""
        if method == "POST":
            headers |= {"Origin": srv_mod.WEB_ORIGIN, "Content-Type": "application/json"}
            if csrf:
                headers["X-CSRF-Token"] = csrf
            payload = json.dumps(body if body is not None else {}).encode()
        conn.request(method, path, body=payload, headers=headers)
        resp = conn.getresponse()
        raw, cookie = resp.read(), resp.getheader("Set-Cookie") or ""
        conn.close()
        tok = next((p.split("=", 1)[1] for p in (s.strip() for s in cookie.split(";"))
                    if p.startswith(srv_mod.COOKIE + "=")), None)
        return resp.status, (json.loads(raw) if raw else None), tok

    try:
        _, session, analyst = req("POST", "/api/v1/auth/login", {"username": "analyst",
                                                                 "password": srv.credentials["analyst"]})
        assert req("GET", "/api/v1/admin/tablet", token=analyst)[0] == 403
        assert req("POST", "/api/v1/admin/tablet/start", {}, analyst, session["csrf_token"])[0] == 403
        assert srv.tablet.server is None

        _, session, admin = req("POST", "/api/v1/auth/login", {"username": "admin",
                                                               "password": srv.credentials["admin"]})
        csrf = session["csrf_token"]
        status, payload, _ = req("GET", "/api/v1/admin/tablet", token=admin)
        assert status == 200 and payload["running"] is False
        status, payload, _ = req("POST", "/api/v1/admin/tablet/start", {}, admin, csrf)
        assert status == 200 and payload["running"] and payload["certificate"]
        status, payload, _ = req("POST", "/api/v1/admin/tablet/pair", {}, admin, csrf)
        assert status == 200 and len(payload["pairing"]["code"]) == 8
        assert req("GET", "/api/v1/admin/tablet", token=admin)[1]["pairing"]["code"] is None  # shown once
        assert req("POST", "/api/v1/admin/tablet/nope", {}, admin, csrf)[0] == 404
        assert req("POST", "/api/v1/admin/tablet/stop", {"x": 1}, admin, csrf)[0] == 422
        status, payload, _ = req("POST", "/api/v1/admin/tablet/stop", {}, admin, csrf)
        assert status == 200 and payload["running"] is False
        actions = {e["action"] for e in srv.soc.audit_entries}
        assert {"tablet.start", "tablet.pair", "tablet.stop", "tablet.bridge_start", "tablet.bridge_stop"} <= actions
    finally:
        srv.shutdown()
        srv.server_close()
        srv.model_runtime.close()
