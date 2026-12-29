"""Persistent local accounts: scrypt hashes only, shown-once passwords, survive restarts."""
import http.client
import json
import threading

import pytest

import capture
from account_store import AccountStore, check_password, hash_password
from shortcut import set_run_as_admin

ADMIN = {"id": "u1", "username": "admin", "display_name": "A", "role": "admin", "is_active": True,
         "created_at": "t", "password_changed_at": "t", "last_login_at": None}


def test_the_file_keeps_only_a_salted_hash(tmp_path):
    store = AccountStore(tmp_path / "accounts.json")
    password = store.bootstrap({"admin": ADMIN})["admin"]
    text = (tmp_path / "accounts.json").read_text(encoding="utf-8")
    assert password not in text and "scrypt$" in text
    assert hash_password("same") != hash_password("same")  # salted


def test_passwords_survive_a_restart_and_are_shown_only_once(tmp_path):
    password = AccountStore(tmp_path / "accounts.json").bootstrap({"admin": ADMIN})["admin"]
    again = AccountStore(tmp_path / "accounts.json")
    assert again.bootstrap({"admin": ADMIN}) == {}
    assert again.verify("admin", password)
    assert not again.verify("admin", password + "x")
    assert not again.verify("nobody", password)


def test_a_reset_replaces_the_old_password_and_reactivates(tmp_path):
    store = AccountStore(tmp_path / "accounts.json")
    old = store.bootstrap({"admin": ADMIN})["admin"]
    store.users["admin"]["is_active"] = False
    new = store.reset("admin")
    reread = AccountStore(tmp_path / "accounts.json")
    assert reread.verify("admin", new) and not reread.verify("admin", old)
    assert reread.users["admin"]["is_active"] is True
    with pytest.raises(KeyError):
        store.reset("nobody")


@pytest.mark.parametrize("stored", ["", "plain", "md5$1$2$3$4$5", "scrypt$x$8$1$AA==$AA=="])
def test_a_malformed_hash_never_matches(stored):
    assert not check_password("anything", stored)


def test_an_unknown_schema_is_refused(tmp_path):
    (tmp_path / "accounts.json").write_text(json.dumps({"schema": "other", "users": []}), encoding="utf-8")
    with pytest.raises(ValueError):
        AccountStore(tmp_path / "accounts.json")


def test_the_shortcut_gets_the_run_as_administrator_flag():
    header = bytearray(b"\x4c\x00\x00\x00" + bytes(0x4C - 4))
    assert set_run_as_admin(bytes(header))[0x15] & 0x20
    with pytest.raises(ValueError):
        set_run_as_admin(b"not a link")


@pytest.fixture()
def server_factory(tmp_path, monkeypatch):
    import server as srv_mod

    monkeypatch.setattr(capture, "discover", lambda: [])
    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    opened = []

    def start():
        srv = srv_mod.LabServer(tmp_path)
        port = srv.server_address[1]
        monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        opened.append(srv)

        def req(method, path, body=None, cookie=None, csrf=None):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            headers = {"Host": f"127.0.0.1:{port}"}
            if cookie:
                headers["Cookie"] = f"{srv_mod.COOKIE}={cookie}"
            payload = b""
            if method == "POST":
                headers |= {"Origin": srv_mod.WEB_ORIGIN, "Content-Type": "application/json"}
                if csrf:
                    headers["X-CSRF-Token"] = csrf
                payload = json.dumps(body or {}).encode()
            conn.request(method, path, body=payload, headers=headers)
            resp = conn.getresponse()
            raw, cookie_header = resp.read(), resp.getheader("Set-Cookie") or ""
            conn.close()
            token = next((p.split("=", 1)[1] for p in (s.strip() for s in cookie_header.split(";"))
                          if p.startswith(srv_mod.COOKIE + "=")), None)
            return resp.status, (json.loads(raw) if raw else None), token

        return srv, req

    def stop(srv):
        srv.shutdown()
        srv.server_close()
        srv.model_runtime.close()
        srv.capture.stop("test_done")
        opened.remove(srv)

    yield start, stop
    for srv in list(opened):
        stop(srv)


def test_accounts_and_a_created_user_survive_a_restart(server_factory):
    start, stop = server_factory
    srv, req = start()
    admin_password = srv.credentials["admin"]
    status, session, token = req("POST", "/api/v1/auth/login", {"username": "admin", "password": admin_password})
    assert status == 200
    status, created, _ = req("POST", "/api/v1/admin/users",
                             {"username": "hoca", "display_name": "Hoca", "role": "analyst",
                              "password": "uzun-ve-guclu-parola-1"}, cookie=token, csrf=session["csrf_token"])
    assert status == 201
    stop(srv)

    srv, req = start()
    assert srv.credentials == {}  # nothing new to show on a later start
    assert req("POST", "/api/v1/auth/login", {"username": "admin", "password": admin_password})[0] == 200
    status, session, _ = req("POST", "/api/v1/auth/login", {"username": "hoca", "password": "uzun-ve-guclu-parola-1"})
    assert status == 200 and session["user"]["id"] == created["id"]
    assert req("POST", "/api/v1/auth/login", {"username": "admin", "password": "wrong-password-123"})[0] == 401


def test_only_the_first_sign_in_of_an_account_is_called_the_first(server_factory):
    start, stop = server_factory
    srv, req = start()
    login = {"username": "analyst", "password": srv.credentials["analyst"]}
    refused = req("POST", "/api/v1/auth/login", login | {"password": "wrong-password-123"})
    assert refused[1] == {"error": "invalid_credentials"}
    status, session, token = req("POST", "/api/v1/auth/login", login)
    assert status == 200
    assert session["first_login"] is True
    assert "first_login" not in req("GET", "/api/v1/auth/session", cookie=token)[1]
    assert req("POST", "/api/v1/auth/login", login)[1]["first_login"] is False
    stop(srv)
    srv, req = start()  # another start of the application is not a first sign-in either
    assert req("POST", "/api/v1/auth/login", login)[1]["first_login"] is False


def test_a_failed_write_leaves_the_old_accounts_and_no_half_file(tmp_path, monkeypatch):
    path = tmp_path / "accounts.json"
    store = AccountStore(path)
    password = store.bootstrap({"admin": ADMIN})["admin"]
    before, synced = path.read_bytes(), []

    def full(fd):
        synced.append(fd)
        raise OSError(28, "no space left")

    monkeypatch.setattr("account_store.os.fsync", full)
    with pytest.raises(OSError):
        store.save()
    assert synced and path.read_bytes() == before            # flushed to the disk before the replacement
    assert [p.name for p in tmp_path.iterdir()] == ["accounts.json"]
    assert AccountStore(path).verify("admin", password)
