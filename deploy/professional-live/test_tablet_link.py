"""The owner's tablet over Tailscale: who is let in, the one-time code, its own sign-in, and what
stays on the PC. Tailscale is a double here; no test asks the real one or leaves this computer."""

import hashlib
import http.client
import json
import socket
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from urllib.parse import urlencode

import pytest
import tablet_link as tl

WEB = "http://127.0.0.1:47631"
HERE = "127.0.0.1"


class FakeTailscale:
    def __init__(self):
        self.problem, self.mine, self.asked, self.at = None, True, 0, HERE

    def address(self):
        if self.problem:
            raise tl.LinkError(self.problem)
        return self.at

    def is_mine(self, _address):
        self.asked += 1
        return self.mine


class Upstream(BaseHTTPRequestHandler):
    """Stands in for the local web app and records what reaches it."""

    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def _reply(self, status, body, *headers):
        self.send_response(status)
        for key, value in headers:
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _record(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.server.seen.append(
            SimpleNamespace(
                method=self.command, path=self.path, headers=dict(self.headers), body=body
            )
        )

    def do_GET(self):
        self._record()
        if self.path == "/stream":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for i in range(self.server.events):
                self.wfile.write(f"data: {i}\n\n".encode())
                self.wfile.flush()
                time.sleep(0.4)
            self.close_connection = True
        elif self.path == "/moved":
            self._reply(307, b"", ("Location", WEB + "/live/devices"))
        else:
            self._reply(
                200,
                b"<html>soc</html>",
                ("Set-Cookie", tl.SESSION_COOKIE + "=leak; Path=/; Secure; HttpOnly"),
                ("Set-Cookie", "agnobet_locale=en; Path=/"),
            )

    def do_POST(self):
        self._record()
        self._reply(200, b'{"ok":true}', ("Content-Type", "application/json"))

    def do_PATCH(self):
        self.do_POST()


@pytest.fixture
def world(tmp_path):
    upstream = ThreadingHTTPServer((HERE, 0), Upstream)
    upstream.seen, upstream.events = [], 3
    threading.Thread(
        target=upstream.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
    ).start()
    w = SimpleNamespace(
        now=1_800_000_000.0,
        tailscale=FakeTailscale(),
        upstream=upstream,
        seen=upstream.seen,
        folder=tmp_path / "tablet",
        audit=[],
        ended=[],
        token="s" * 43,
    )

    def build():
        return tl.TabletLink(
            tmp_path,
            upstream.server_address[1],
            WEB,
            session=lambda _device: w.token,
            ended=w.ended.extend,
            port=0,
            clock=lambda: w.now,
            tailscale=w.tailscale,
            audit=lambda action, **details: w.audit.append((action, details)),
        )

    w.build, w.link = build, build()
    yield w
    w.link.close()
    upstream.shutdown()
    upstream.server_close()


def tls():
    context = ssl.create_default_context()
    context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
    return context


def call(link, method, path, body=None, headers=None, *, form=False):
    conn = http.client.HTTPSConnection(HERE, link.port, context=tls(), timeout=10)
    sent, payload = dict(headers or {}), None
    if body is not None:
        payload = urlencode(body).encode() if form else json.dumps(body).encode()
        sent["Content-Type"] = "application/x-www-form-urlencoded" if form else "application/json"
    conn.request(method, path, body=payload, headers=sent)
    # What the tablet application does after the first time: only the known certificate counts.
    assert (
        hashlib.sha256(conn.sock.getpeercert(binary_form=True)).hexdigest()
        == link.fingerprint.replace(":", "").lower()
    )
    reply = conn.getresponse()
    data = reply.read()
    conn.close()
    return reply, data


def error(answer):
    reply, data = answer
    return reply.status, json.loads(data)["error"]


def secret(status):
    """The part of the 16 digits that is sent; the rest is the address and the check digit."""
    return status["code"]["digits"][-9:-1]


def send_code(link, digits):
    return call(link, "POST", "/__tablet/pair", {"code": digits}, form=True)


def pair(link, user="u-1"):
    reply, _ = send_code(link, secret(link.add(user)))
    assert (reply.status, reply.getheader("Location")) == (303, "/live")
    return {"Cookie": reply.getheader("Set-Cookie").split(";")[0]}


def until(true, seconds=5):
    end = time.monotonic() + seconds
    while not true() and time.monotonic() < end:
        time.sleep(0.02)
    return true()


# -------------------- when it is open
def test_nothing_listens_and_tailscale_is_not_asked_until_a_tablet_is_added(world):
    world.tailscale.problem = "tailscale_missing"
    world.link.begin()
    time.sleep(0.2)
    assert world.link.server is None
    assert world.link.status() == {"state": "none", "tablets": [], "code": None}
    assert world.audit == []


def test_it_opens_by_itself_when_agnobet_starts_again(world):
    cookie = pair(world.link)
    world.link.close()
    assert world.link.server is None

    world.link = world.build()
    world.link.begin()
    assert until(lambda: world.link.server is not None)
    assert world.link.status()["state"] == "open"
    assert call(world.link, "GET", "/live", headers=cookie)[0].status == 200


def test_it_waits_for_tailscale_and_closes_with_it(world, monkeypatch):
    monkeypatch.setattr(tl, "RETRY_SECONDS", 0.05)
    monkeypatch.setattr(tl, "RECHECK_SECONDS", 0.05)
    pair(world.link)
    world.link.close()
    world.tailscale.problem = "tailscale_off"
    world.link = world.build()
    world.link.begin()
    assert until(lambda: world.link.status()["state"] == "tailscale_off")
    assert world.link.server is None

    world.tailscale.problem = None  # nobody has to press anything
    assert until(lambda: world.link.status()["state"] == "open")
    world.tailscale.problem = "tailscale_off"
    assert until(lambda: world.link.server is None)
    assert until(lambda: ("tablet.link_close", {"reason": "tailscale_off"}) in world.audit)


@pytest.mark.parametrize("problem", ["tailscale_missing", "tailscale_off"])
def test_adding_says_at_once_what_is_missing(world, problem):
    world.tailscale.problem = problem
    with pytest.raises(tl.LinkError, match=problem):
        world.link.add("u-1")
    assert world.link.code is None
    assert world.link.server is None


def test_a_used_port_is_said_and_never_shared(world):
    with socket.create_server((HERE, 0)) as other:
        world.link.port = other.getsockname()[1]
        with pytest.raises(tl.LinkError, match="port_in_use"):
            world.link.add("u-1")


def test_taking_the_code_back_closes_the_link_again(world):
    digits = secret(world.link.add("u-1"))
    assert world.link.status()["code"] == {"digits": None, "expiresInSeconds": 600}  # shown once
    assert world.link.cancel() == {"state": "none", "tablets": [], "code": None}
    assert world.link.server is None
    assert world.link.redeem(digits) is None


def test_the_files_of_the_old_bridge_are_removed(world):
    for name in tl.OLD_FILES:
        (world.folder / name).write_text("old", encoding="utf-8")
    other = world.folder / "something-else.txt"
    other.write_text("kept", encoding="utf-8")
    world.build()
    assert not any((world.folder / name).exists() for name in tl.OLD_FILES)
    assert other.exists()


# -------------------- who is let in
def test_a_device_of_somebody_else_learns_nothing(world):
    cookie = pair(world.link)
    world.link.owners.clear()
    world.tailscale.mine = False
    assert error(call(world.link, "GET", "/live", headers=cookie)) == (403, "not_your_device")
    code = secret(world.link.add("u-1"))
    assert error(send_code(world.link, code)) == (403, "not_your_device")
    assert world.link.code["tries"] == tl.CODE_TRIES  # it does not even use up a try
    assert world.seen == []


def test_a_yes_of_tailscale_is_kept_for_minutes_and_a_no_is_asked_again(world, monkeypatch):
    assert world.link.is_mine(HERE)
    assert world.link.is_mine(HERE)
    assert world.tailscale.asked == 1
    monkeypatch.setattr(tl, "OWNER_SECONDS", 0)
    world.tailscale.mine = False
    assert not world.link.is_mine(HERE)
    assert not world.link.is_mine(HERE)
    assert world.tailscale.asked == 3


def test_an_unknown_tablet_reaches_nothing(world):
    world.link.add("u-1")
    for headers in ({}, {"Cookie": tl.DEVICE_COOKIE + "=guess"}):
        for path in ("/", "/login", "/live", "/api/v1/auth/session", "/_next/static/x.js"):
            assert error(call(world.link, "GET", path, headers=headers)) == (
                401,
                "tablet_not_paired",
            )
    assert error(call(world.link, "GET", "/__tablet/pair")) == (405, "method_not_allowed")
    assert world.seen == []


def test_a_silent_connection_does_not_keep_the_tablet_waiting(world, monkeypatch):
    monkeypatch.setattr(tl, "HANDSHAKE_SECONDS", 1)
    cookie = pair(world.link)
    spare = [socket.create_connection((HERE, world.link.port)) for _ in range(3)]
    try:
        time.sleep(0.2)
        started = time.monotonic()
        assert call(world.link, "GET", "/live", headers=cookie)[0].status == 200
        assert time.monotonic() - started < 3
        spare[0].settimeout(5)
        assert spare[0].recv(1) == b""  # one that never speaks is closed, not kept
    finally:
        for one in spare:
            one.close()


# -------------------- the code
def test_the_code_works_once_for_ten_minutes_and_five_tries(world):
    right = secret(world.link.add("u-1"))
    wrong = f"{(int(right) + 1) % 10**8:08d}"
    for _ in range(tl.CODE_TRIES):
        assert error(send_code(world.link, wrong)) == (401, "code_invalid")
    assert error(send_code(world.link, right)) == (401, "code_invalid")  # used up

    right = secret(world.link.add("u-1"))
    world.now += tl.CODE_SECONDS + 1
    assert error(send_code(world.link, right)) == (401, "code_invalid")

    right = secret(world.link.add("u-1"))
    reply, _ = send_code(world.link, right)
    cookie = reply.getheader("Set-Cookie")
    assert cookie.startswith(tl.DEVICE_COOKIE + "=")
    for flag in ("Secure", "HttpOnly", "SameSite=Strict", "Path=/"):
        assert flag in cookie
    assert error(send_code(world.link, right)) == (401, "code_invalid")
    token = cookie.split(";")[0].split("=", 1)[1]
    stored = (world.folder / "link-devices.json").read_text(encoding="utf-8")
    assert token not in stored
    assert hashlib.sha256(token.encode()).hexdigest() in stored


@pytest.mark.parametrize("length", ["0", "257", "x"])
def test_a_strange_pairing_request_is_refused(world, length):
    world.link.add("u-1")
    raw = tls().wrap_socket(socket.create_connection((HERE, world.link.port), timeout=10))
    raw.sendall(f"POST /__tablet/pair HTTP/1.1\r\nContent-Length: {length}\r\n\r\n".encode())
    assert raw.recv(4096).startswith(b"HTTP/1.1 413")
    raw.close()


@pytest.mark.parametrize(
    ("address", "number", "digits"),
    [
        ("100.64.0.0", "00000000", "0000000000000000"),
        ("100.100.100.100", "12345678", "2384996123456783"),
        ("100.127.255.254", "99999999", "4194302999999996"),
    ],
)
def test_the_sixteen_digits_hold_the_address_and_a_check(address, number, digits):
    """The tablet application is checked with the same three examples."""
    made = tl.setup_code(address, number)
    assert (len(made), made[:-1]) == (16, digits[:-1])
    assert made == digits
    for i in range(16):  # any single wrong digit is noticed before something is sent
        for other in "0123456789":
            slip = made[:i] + other + made[i + 1 :]
            assert (slip == made) == (tl._check_digit(slip[:-1]) == slip[-1])


# -------------------- a paired tablet
def test_a_paired_tablet_is_signed_in_without_a_password(world):
    cookie = pair(world.link)
    for path in ("/", "/login?next=%2Fincidents"):
        reply, _ = call(world.link, "GET", path, headers=cookie)
        assert (reply.status, reply.getheader("Location")) == (303, "/live")
    sent = {
        "Cookie": f"{cookie['Cookie']}; agnobet_locale=tr; {tl.SESSION_COOKIE}=forged",
        "X-Forwarded-For": "10.0.0.1",
        "Referer": f"https://{HERE}:{world.link.port}/live",
    }
    reply, data = call(world.link, "GET", "/live/devices", headers=sent)
    assert (reply.status, data) == (200, b"<html>soc</html>")
    got = world.seen[-1].headers
    assert got["Cookie"] == f"agnobet_locale=tr; {tl.SESSION_COOKIE}={world.token}"
    assert got["Host"] == f"127.0.0.1:{world.link.web_port}"
    assert got["Referer"] == WEB + "/live"
    assert "X-Forwarded-For" not in got
    # The sign-in itself never reaches the tablet; other cookies of the web app do.
    assert reply.headers.get_all("Set-Cookie") == ["agnobet_locale=en; Path=/"]
    reply, _ = call(world.link, "GET", "/moved", headers=cookie)
    assert reply.getheader("Location") == "/live/devices"


def test_a_tablet_may_act_but_only_from_its_own_pages(world):
    cookie = pair(world.link)
    mine = cookie | {"Origin": f"https://{HERE}:{world.link.port}", "X-CSRF-Token": "t"}
    for method in ("POST", "PATCH"):
        reply, _ = call(world.link, method, "/api/v1/windows/live/start", {"a": 1}, mine)
        assert reply.status == 200
        seen = world.seen[-1]
        assert (seen.method, seen.body) == (method, b'{"a": 1}')
        assert (seen.headers["Origin"], seen.headers["X-CSRF-Token"]) == (WEB, "t")
    count = len(world.seen)
    for origin in ("https://example.org", WEB, "null"):
        other = mine | {"Origin": origin}
        assert error(call(world.link, "POST", "/api/v1/alerts", {}, other)) == (403, "csrf_origin")
    big = {"x": "y" * tl.MAX_BODY}
    assert error(call(world.link, "POST", "/api/v1/alerts", big, mine)) == (413, "invalid_input")
    for method in ("PUT", "DELETE", "OPTIONS"):
        assert error(call(world.link, method, "/api/v1/x", headers=mine)) == (
            405,
            "method_not_allowed",
        )
    assert len(world.seen) == count


def test_an_account_that_may_not_sign_in_is_turned_away(world):
    cookie = pair(world.link)
    world.token = None
    assert error(call(world.link, "GET", "/live", headers=cookie)) == (401, "tablet_not_paired")
    assert world.seen == []


def test_the_tablet_hears_that_the_pages_are_still_starting(world):
    cookie = pair(world.link)
    with socket.create_server((HERE, 0)) as closed:
        world.link.web_port = closed.getsockname()[1]
    assert error(call(world.link, "GET", "/live", headers=cookie)) == (503, "starting")


def stream(link, cookie):
    raw = tls().wrap_socket(socket.create_connection((HERE, link.port), timeout=10))
    raw.sendall(
        "GET /stream HTTP/1.1\r\nHost: x\r\nAccept: text/event-stream\r\n"
        f"Cookie: {cookie['Cookie']}\r\n\r\n".encode()
    )
    return raw


def read_until(raw, words):
    got = b""
    while words not in got and (part := raw.recv(4096)):
        got += part
    return got


def test_live_events_arrive_one_by_one(world):
    raw = stream(world.link, pair(world.link))
    started = time.monotonic()
    assert b"data: 2" not in read_until(raw, b"data: 0")
    assert time.monotonic() - started < 0.7  # all three together take 1.2 seconds
    assert b"data: 2" in read_until(raw, b"data: 2")
    raw.close()


def test_removing_a_tablet_ends_it_at_once_even_in_the_middle_of_a_stream(world):
    world.upstream.events = 50
    cookie = pair(world.link)
    raw = stream(world.link, cookie)
    read_until(raw, b"data: 0")
    known = world.link.status()["tablets"][0]["id"]
    assert world.link.remove() == 1
    assert world.ended == [known]
    started = time.monotonic()
    try:
        while raw.recv(4096):
            pass
    except OSError:
        pass
    assert time.monotonic() - started < 3
    assert world.link.status()["tablets"] == []
    world.link.add("u-1")  # opens the link again; the old token stays worthless
    assert error(call(world.link, "GET", "/live", headers=cookie)) == (401, "tablet_not_paired")


def test_the_pinned_certificate_stays_the_same(world):
    pair(world.link)
    first = world.link.fingerprint
    world.link.close()
    world.link = world.build()
    world.link.look()
    assert world.link.fingerprint == first


# -------------------- the list of tablets
def test_a_tablet_stays_known_while_it_is_used_and_is_forgotten_after_ninety_days(tmp_path):
    now = [1_800_000_000.0]
    path = tmp_path / "d.json"
    store = tl.DeviceStore(path, lambda: now[0])
    token = store.add("u-1")
    for _ in range(4):
        now[0] += 60 * 86400
        assert store.find(token)["userId"] == "u-1"
    assert tl.DeviceStore(path, lambda: now[0]).find(token)  # it survived a restart
    now[0] += 91 * 86400
    assert store.find(token) is None
    assert store.active() == []


def test_only_three_tablets_are_kept_and_one_account_can_lose_its_own(tmp_path):
    store = tl.DeviceStore(tmp_path / "d.json")
    tokens = [store.add(f"u-{i}") for i in range(4)]
    assert [bool(store.find(t)) for t in tokens] == [False, True, True, True]
    assert len(store.remove("u-2")) == 1
    assert [bool(store.find(t)) for t in tokens] == [False, True, False, True]


@pytest.mark.parametrize("text", ["", "[]", '{"devices": [{"id": "x"}, 5]}', '{"devices": 5}'])
def test_a_broken_list_is_an_empty_list(tmp_path, text):
    path = tmp_path / "d.json"
    path.write_text(text, encoding="utf-8")
    assert tl.DeviceStore(path).active() == []


# -------------------- what Tailscale's program says
def answers(monkeypatch, tmp_path, **replies):
    program = tmp_path / "tailscale.exe"
    program.write_bytes(b"")
    tailscale = tl.Tailscale(program)
    monkeypatch.setattr(tailscale, "_ask", lambda command, *_: replies.get(command))
    return tailscale


UP = {
    "BackendState": "Running",
    "Self": {"UserID": 7, "TailscaleIPs": ["fd7a:115c:a1e0::1", "100.100.1.2"]},
}


def test_the_address_is_the_tailscale_one_and_nothing_else(monkeypatch, tmp_path):
    assert answers(monkeypatch, tmp_path, status=UP).address() == "100.100.1.2"
    for bad in (
        None,
        {},
        UP | {"BackendState": "Stopped"},
        UP | {"Self": None},
        UP | {"Self": {"UserID": 7, "TailscaleIPs": ["192.168.1.5"]}},
        UP | {"Self": {"TailscaleIPs": ["100.100.1.2"]}},
    ):
        with pytest.raises(tl.LinkError, match="tailscale_off"):
            answers(monkeypatch, tmp_path, status=bad).address()
    with pytest.raises(tl.LinkError, match="tailscale_missing"):
        tl.Tailscale(tmp_path / "nowhere.exe").address()


@pytest.mark.parametrize(
    ("whois", "mine"),
    [
        ({"UserProfile": {"ID": 7}}, True),
        ({"UserProfile": {"ID": 8}}, False),
        ({"UserProfile": {}}, False),
        ({}, False),
        (None, False),
    ],
)
def test_only_the_same_tailscale_user_counts(monkeypatch, tmp_path, whois, mine):
    tailscale = answers(monkeypatch, tmp_path, status=UP, whois=whois)
    assert not tailscale.is_mine("100.100.1.3")  # its own user is not known yet
    tailscale.address()
    assert tailscale.is_mine("100.100.1.3") is mine
    assert not tailscale.is_mine("192.168.1.5")
    assert not tailscale.is_mine("fd7a:115c:a1e0::1")


# -------------------- together with the server
@pytest.fixture
def soc(tmp_path, monkeypatch):
    import capture
    import server as srv_mod

    monkeypatch.setattr(capture, "discover", list)
    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    monkeypatch.setattr(tl, "Tailscale", FakeTailscale)
    srv = srv_mod.LabServer(tmp_path)
    srv.tablet.port = 0
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def req(method, path, token=None, csrf=None, body=None):
        conn = http.client.HTTPConnection(HERE, port, timeout=10)
        headers = {"Host": f"127.0.0.1:{port}"}
        if token:
            headers["Cookie"] = f"{srv_mod.COOKIE}={token}"
        if csrf:
            headers["X-CSRF-Token"] = csrf
        payload = b""
        if method != "GET":
            headers |= {"Origin": srv_mod.WEB_ORIGIN, "Content-Type": "application/json"}
            payload = json.dumps(body or {}).encode()
        conn.request(method, "/api/v1" + path, body=payload, headers=headers)
        reply = conn.getresponse()
        raw, cookie = reply.read(), reply.getheader("Set-Cookie") or ""
        conn.close()
        value = cookie.partition(srv_mod.COOKIE + "=")[2].partition(";")[0]
        return reply.status, json.loads(raw) if raw else None, value

    def sign_in(name="admin"):
        login = {"username": name, "password": srv.credentials[name]}
        status, session, token = req("POST", "/auth/login", body=login)
        assert status == 200
        return token, session["csrf_token"]

    stops, status = [], srv.capture.status
    monkeypatch.setattr(srv.capture, "stop", lambda reason, *_, **__: stops.append(reason))

    def monitoring_by(owner):
        """As if this sign-in had started to monitor; the server's guard looks every second."""
        srv.live_owner = owner
        monkeypatch.setattr(srv.capture, "status", lambda: status() | {"state": "running"})
        srv.live_owner = owner

    yield SimpleNamespace(
        srv=srv, req=req, sign_in=sign_in, stops=stops, monitoring_by=monitoring_by
    )
    srv.shutdown()
    srv.server_close()
    srv.model_runtime.close()


def add_tablet(soc):
    """Adds a tablet as the administrator does. Returns the tablet's own sign-in."""
    token, csrf = soc.sign_in()
    status, payload, _ = soc.req("POST", "/admin/tablet/add", token, csrf)
    assert (status, payload["state"]) == (200, "open")
    pair_cookie = send_code(soc.srv.tablet, secret(payload))[0].getheader("Set-Cookie")
    device = soc.srv.tablet.devices.find(pair_cookie.split(";")[0].split("=", 1)[1])
    own = soc.srv.tablet_session(device)
    csrf_own = soc.req("GET", "/auth/session", own)[1]["csrf_token"]
    return SimpleNamespace(token=own, csrf=csrf_own, device=device), (token, csrf)


def test_only_an_administrator_adds_and_removes_tablets(soc):
    analyst, csrf = soc.sign_in("analyst")
    assert soc.req("GET", "/admin/tablet", analyst)[0] == 403
    assert soc.req("POST", "/admin/tablet/add", analyst, csrf)[0] == 403
    assert soc.srv.tablet.server is None

    admin, csrf = soc.sign_in()
    assert soc.req("GET", "/admin/tablet", admin)[1]["state"] == "none"
    soc.srv.tablet.tailscale.problem = "tailscale_off"
    status, payload, _ = soc.req("POST", "/admin/tablet/add", admin, csrf)
    assert (status, payload["error"]) == (409, "tailscale_off")
    soc.srv.tablet.tailscale.problem = None
    assert soc.req("POST", "/admin/tablet/add", admin, csrf)[1]["code"]["digits"]
    assert soc.req("GET", "/admin/tablet", admin)[1]["code"]["digits"] is None
    assert soc.req("POST", "/admin/tablet/cancel", admin, csrf)[1]["code"] is None
    assert soc.req("POST", "/admin/tablet/start", admin, csrf)[0] == 404
    assert soc.req("POST", "/admin/tablet/remove", admin, csrf, {"x": 1})[0] == 422
    assert soc.req("POST", "/admin/tablet/remove", admin, csrf)[1]["tablets"] == []
    entries = [(e["action"], e["outcome"]) for e in soc.srv.soc.audit_entries]
    assert ("tablet.add", "denied") in entries
    assert {("tablet.add", "success"), ("tablet.cancel", "success")} <= set(entries)


def test_a_tablet_works_as_the_administrator_who_added_it(soc):
    tablet, _ = add_tablet(soc)
    session = soc.req("GET", "/auth/session", tablet.token)[1]
    assert session["user"]["role"] == "admin"
    assert session["device"] == "tablet"
    assert soc.srv.tablet_session(tablet.device) == tablet.token  # one sign-in, used again
    with soc.srv.lock:  # it ran out, or AgNobet was restarted: an open page may still act
        soc.srv.sessions.pop(tablet.token)
    tablet.token = soc.srv.tablet_session(tablet.device)
    assert soc.req("GET", "/auth/session", tablet.token)[1]["csrf_token"] == tablet.csrf
    status, _, _ = soc.req("POST", "/live/stop", tablet.token, tablet.csrf)
    assert status != 403


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/admin/users"),
        ("PATCH", "/admin/users/x"),
        ("POST", "/admin/tablet/add"),
        ("POST", "/admin/tablet/remove"),
        ("POST", "/auth/logout"),
        ("POST", "/windows/shutdown"),
    ],
)
def test_what_stays_on_the_pc_is_refused_for_a_tablet(soc, method, path):
    tablet, (admin, _) = add_tablet(soc)
    status, payload, _ = soc.req(method, path, tablet.token, tablet.csrf)
    assert (status, payload["error"]) == (403, "computer_only")
    entry = next(e for e in soc.srv.soc.audit_entries if e["action"] == "access.computer_only")
    assert (entry["outcome"], entry["details"]["device"]) == ("denied", "tablet")
    assert soc.req("GET", "/auth/session", tablet.token)[0] == 200
    assert soc.req("GET", "/auth/session", admin)[0] == 200
    # An entry made for the PC afterwards does not carry the tablet's mark.
    soc.sign_in("analyst")
    assert "device" not in soc.srv.soc.audit_entries[0]["details"]


def test_no_password_is_tried_from_a_tablet(soc):
    tablet, (admin, _) = add_tablet(soc)
    for password in ("guess", soc.srv.credentials["admin"]):
        body = {"username": "admin", "password": password}
        status, payload, cookie = soc.req("POST", "/auth/login", tablet.token, body=body)
        assert (status, payload["error"], cookie) == (403, "computer_only", "")
    assert not soc.srv.bad_logins
    assert soc.req("GET", "/auth/session", admin)[0] == 200  # the PC keeps its sign-in


def test_the_pc_and_the_tablet_do_not_end_each_others_monitoring(soc):
    tablet, (admin, csrf) = add_tablet(soc)
    soc.monitoring_by(tablet.token)
    assert soc.req("POST", "/auth/logout", admin, csrf)[0] in (200, 204)
    admin, csrf = soc.sign_in()
    admin, csrf = soc.sign_in()  # signing in again replaces the sign-in of the PC only
    assert soc.stops == []
    assert soc.req("GET", "/auth/session", tablet.token)[0] == 200

    time.sleep(1.2)  # the guard has looked in the meantime
    assert soc.stops == []

    soc.monitoring_by(admin)
    assert soc.req("POST", "/admin/tablet/remove", admin, csrf)[0] == 200
    assert soc.req("GET", "/auth/session", tablet.token)[0] == 401
    assert soc.stops == []
    soc.req("POST", "/auth/logout", admin, csrf)
    assert set(soc.stops) == {"session_ended"}


def test_removing_the_tablet_that_started_monitoring_stops_it(soc):
    tablet, (admin, csrf) = add_tablet(soc)
    soc.monitoring_by(tablet.token)
    assert soc.req("POST", "/admin/tablet/remove", admin, csrf)[0] == 200
    assert set(soc.stops) == {"session_ended"}


def test_an_account_that_loses_its_sign_ins_loses_its_tablets(soc):
    tablet, _ = add_tablet(soc)
    uid = tablet.device["userId"]
    user = next(u for u in soc.srv.users.values() if u["id"] == uid)
    user["is_active"] = False
    with soc.srv.lock:
        soc.srv.sessions.pop(tablet.token)
    assert soc.srv.tablet_session(tablet.device) is None
    user["is_active"] = True
    assert soc.srv.tablet_session(tablet.device)
    soc.srv.tablet.remove(uid)
    assert soc.srv.tablet.devices.active() == []
    assert soc.srv.tablet_tokens == {}
