"""User administration on the Windows server follows the main API's rules (MASTER-FINAL F4).

The interface already explains ``last_admin``; the Windows server did not enforce it, and a password
reset left the old sessions signed in.
"""

import http.client
import json
import threading

import capture
import pytest

STRONG = "uzun-ve-guclu-parola-1"


@pytest.fixture()
def api(tmp_path, monkeypatch):
    import server as srv_mod

    monkeypatch.setattr(capture, "discover", lambda: [])
    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    srv = srv_mod.LabServer(tmp_path)
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def req(method, path, body=None, who=None):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        headers = {"Host": f"127.0.0.1:{port}", "Origin": srv_mod.WEB_ORIGIN,
                   "Content-Type": "application/json"}
        if who:
            headers |= {"Cookie": f"{srv_mod.COOKIE}={who['token']}", "X-CSRF-Token": who["csrf"]}
        conn.request(method, "/api/v1" + path, json.dumps(body or {}).encode(), headers)
        resp = conn.getresponse()
        raw, cookie = resp.read(), resp.getheader("Set-Cookie") or ""
        conn.close()
        return resp.status, (json.loads(raw) if raw else None), cookie

    def login(username, password):
        status, session, cookie = req("POST", "/auth/login", {"username": username, "password": password})
        assert status == 200, session
        token = cookie.split(";")[0].split("=", 1)[1]
        return {"token": token, "csrf": session["csrf_token"], "id": session["user"]["id"]}

    yield srv, req, login
    srv.shutdown()
    srv.server_close()
    srv.model_runtime.close()


def add(req, admin, username, role):
    status, user, _ = req("POST", "/admin/users", {"username": username, "display_name": username,
                                                   "role": role, "password": STRONG}, admin)
    assert status == 201
    return user


@pytest.mark.parametrize("change", [{"is_active": False}, {"role": "analyst"}])
def test_the_last_active_administrator_cannot_be_locked_out(api, change):
    srv, req, login = api
    admin = login("admin", srv.credentials["admin"])
    status, body, _ = req("PATCH", f"/admin/users/{admin['id']}", change, admin)
    assert (status, body) == (409, {"error": "last_admin"})
    user = srv.users["admin"]
    assert user["role"] == "admin" and user["is_active"] is True
    assert req("GET", "/admin/users", who=admin)[0] == 200


def test_a_refused_change_changes_nothing_at_all(api):
    srv, req, login = api
    admin = login("admin", srv.credentials["admin"])
    before = dict(srv.users["admin"])
    assert req("PATCH", f"/admin/users/{admin['id']}", {"display_name": "X", "is_active": False}, admin)[0] == 409
    assert req("PATCH", f"/admin/users/{admin['id']}", {"display_name": "X", "role": "root"}, admin)[0] == 422
    assert srv.users["admin"] == before


def test_an_administrator_may_step_down_when_another_one_is_active(api):
    srv, req, login = api
    admin = login("admin", srv.credentials["admin"])
    second = add(req, admin, "ikinci", "admin")
    assert req("PATCH", f"/admin/users/{admin['id']}", {"role": "analyst"}, admin)[0] == 200
    other = login("ikinci", STRONG)
    assert req("PATCH", f"/admin/users/{second['id']}", {"is_active": False}, other)[0] == 409


def test_a_role_change_ends_the_sessions_that_carry_the_old_role(api):
    srv, req, login = api
    admin = login("admin", srv.credentials["admin"])
    add(req, admin, "ikinci", "admin")
    other = login("ikinci", STRONG)
    assert req("PATCH", f"/admin/users/{other['id']}", {"role": "analyst"}, admin)[0] == 200
    assert req("GET", "/auth/session", who=other)[0] == 401


def test_a_password_reset_signs_the_account_out_everywhere(api):
    srv, req, login = api
    admin = login("admin", srv.credentials["admin"])
    user = add(req, admin, "analist2", "analyst")
    session = login("analist2", STRONG)
    assert req("GET", "/auth/session", who=session)[0] == 200
    status, _, _ = req("POST", f"/admin/users/{user['id']}/password", {"password": "yeni-ve-guclu-parola-2"}, admin)
    assert status == 204
    assert req("GET", "/auth/session", who=session)[0] == 401
    login("analist2", "yeni-ve-guclu-parola-2")


@pytest.mark.parametrize("value", ["false", 0, None, "yes"])
def test_is_active_must_be_a_real_boolean(api, value):
    srv, req, login = api
    admin = login("admin", srv.credentials["admin"])
    user = add(req, admin, "analist2", "analyst")
    assert req("PATCH", f"/admin/users/{user['id']}", {"is_active": value}, admin)[0] == 422
    assert srv.users["analist2"]["is_active"] is True
