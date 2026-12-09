"""Sensor update atomicity, optimistic locking and restart consistency (isolated temp profiles)."""

import http.client
import json
from pathlib import Path
import threading

import pytest

from soc_engine import LocalSocStore
from test_soc_engine_and_api import _make_users

APP = Path(__file__).resolve().parent


@pytest.fixture()
def store(tmp_path):
    return LocalSocStore(tmp_path, APP, _make_users())


def _register(store, name="lab-sensor-a", **extra):
    code, sensor = store.sensor_create({"name": name, "kind": "zeek", "mode": "remote", **extra}, _make_users()["admin"])
    assert code == 201, sensor
    return sensor


def test_stale_version_conflicts_and_changes_nothing(store):
    admin = _make_users()["admin"]
    sensor = _register(store)
    code, body = store.sensor_patch(sensor["id"], {"name": "renamed", "expected_updated_at": "2000-01-01T00:00:00Z"}, admin)
    assert (code, body) == (409, {"error": "sensor_changed"})
    assert store.sensor_get(sensor["id"], admin) == sensor


def test_invalid_scope_with_new_name_rejects_without_partial_write(store):
    admin = _make_users()["admin"]
    sensor = _register(store)
    code, body = store.sensor_patch(sensor["id"], {"name": "new-name", "network_scope": "10.0.0.1/8",
                                                    "expected_updated_at": sensor["updated_at"]}, admin)
    assert (code, body) == (422, {"error": "invalid_network_scope"})
    assert store.sensor_get(sensor["id"], admin) == sensor


@pytest.mark.parametrize("hostname", ["bad host", "-leading.example", "a" * 64 + ".example", "under_score.example"])
def test_hostname_rules_match_create_and_update(store, hostname):
    admin = _make_users()["admin"]
    assert store.sensor_create({"name": "lab-sensor-h", "kind": "zeek", "mode": "remote", "hostname": hostname}, admin) \
        == (422, {"error": "invalid_hostname"})
    sensor = _register(store)
    assert store.sensor_patch(sensor["id"], {"hostname": hostname, "expected_updated_at": sensor["updated_at"]}, admin) \
        == (422, {"error": "invalid_hostname"})
    assert store.sensor_get(sensor["id"], admin) == sensor


def test_duplicate_name_on_rename_is_rejected_case_insensitively(store):
    admin = _make_users()["admin"]
    _register(store, "lab-sensor-a")
    other = _register(store, "lab-sensor-b")
    code, body = store.sensor_patch(other["id"], {"name": "LAB-sensor-A", "expected_updated_at": other["updated_at"]}, admin)
    assert (code, body) == (409, {"error": "sensor_exists"})
    assert store.sensor_get(other["id"], admin)["name"] == "lab-sensor-b"
    # Renaming to its own name in another case is allowed.
    code, same = store.sensor_patch(other["id"], {"name": "LAB-SENSOR-B", "expected_updated_at": other["updated_at"]}, admin)
    assert code == 200 and same["name"] == "LAB-SENSOR-B"


def test_expected_version_is_mandatory_and_body_is_strict(store):
    admin = _make_users()["admin"]
    sensor = _register(store)
    for body in ({"name": "x-renamed"}, {"name": "x-renamed", "expected_updated_at": ""},
                 {"name": "x-renamed", "expected_updated_at": None},
                 {"status": "active", "expected_updated_at": sensor["updated_at"]},
                 {"enabled": "false", "expected_updated_at": sensor["updated_at"]}):
        assert store.sensor_patch(sensor["id"], body, admin)[0] == 422
    assert store.sensor_patch(sensor["id"], {"expected_updated_at": sensor["updated_at"]}, admin) == (422, {"error": "no_changes"})
    assert store.sensor_get(sensor["id"], admin) == sensor


def test_successful_update_persists_and_survives_restart(tmp_path):
    users = _make_users()
    admin = users["admin"]
    store = LocalSocStore(tmp_path, APP, users)
    sensor = _register(store)
    code, updated = store.sensor_patch(sensor["id"], {
        "name": "lab-sensor-renamed", "hostname": "sensor01.lab.example", "network_scope": "10.20.0.0/16",
        "description": "  edge tap  ", "engine_version": "8.0.8", "enabled": False,
        "expected_updated_at": sensor["updated_at"]}, admin)
    assert code == 200
    assert updated["updated_at"] > sensor["updated_at"]
    assert (updated["name"], updated["hostname"], updated["network_scope"], updated["description"],
            updated["status"]) == ("lab-sensor-renamed", "sensor01.lab.example", "10.20.0.0/16", "edge tap", "disabled")
    # The previous version can no longer be used.
    assert store.sensor_patch(sensor["id"], {"enabled": True, "expected_updated_at": sensor["updated_at"]}, admin)[0] == 409
    # A failed write after a reload leaves the persisted record untouched.
    reloaded = LocalSocStore(tmp_path, APP, users)
    assert reloaded.sensor_get(sensor["id"], admin) == updated
    assert reloaded.sensor_patch(sensor["id"], {"name": "x-bad", "network_scope": "nope",
                                                "expected_updated_at": updated["updated_at"]}, admin)[0] == 422
    again = LocalSocStore(tmp_path, APP, users)
    assert again.sensor_get(sensor["id"], admin) == updated
    audit = again.audit_list({"action": "sensor", "limit": "50", "offset": "0"})
    assert [e["action"] for e in audit["items"]].count("sensor.update") == 1


def test_http_sensor_update_contract(tmp_path, monkeypatch):
    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    srv = srv_mod.LabServer(tmp_path)
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()

    def req(method, path, body=None, cookie=None, csrf=None):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        headers = {"Host": f"127.0.0.1:{port}"}
        if cookie:
            headers["Cookie"] = f"{srv_mod.COOKIE}={cookie}"
        if method in ("POST", "PATCH"):
            headers["Origin"] = srv_mod.WEB_ORIGIN
            if csrf:
                headers["X-CSRF-Token"] = csrf
        payload = json.dumps(body).encode() if body is not None else b""
        if body is not None:
            headers["Content-Type"] = "application/json"
            headers["Content-Length"] = str(len(payload))
        conn.request(method, path, body=payload, headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        cookie_header = resp.getheader("Set-Cookie") or ""
        conn.close()
        return resp.status, (json.loads(raw) if raw else None), cookie_header

    try:
        st, sess, set_cookie = req("POST", "/api/v1/auth/login", {"username": "admin", "password": srv.credentials["admin"]})
        assert st == 200
        cookie = next(p.split("=", 1)[1] for p in set_cookie.split(";") if p.strip().startswith(srv_mod.COOKIE + "="))
        csrf = sess["csrf_token"]
        st, a, _ = req("POST", "/api/v1/admin/sensors", {"name": "http-a", "kind": "zeek", "mode": "remote"}, cookie, csrf)
        assert st == 201
        st, b, _ = req("POST", "/api/v1/admin/sensors", {"name": "http-b", "kind": "zeek", "mode": "remote"}, cookie, csrf)
        assert st == 201
        assert req("POST", "/api/v1/admin/sensors", {"name": "HTTP-A", "kind": "zeek", "mode": "remote"}, cookie, csrf)[:2] \
            == (409, {"error": "sensor_exists"})
        path = f"/api/v1/admin/sensors/{b['id']}"
        assert req("PATCH", path, {"name": "http-a", "expected_updated_at": b["updated_at"]}, cookie, csrf)[:2] \
            == (409, {"error": "sensor_exists"})
        assert req("PATCH", path, {"name": "http-c", "network_scope": "10.0.0.1/8",
                                   "expected_updated_at": b["updated_at"]}, cookie, csrf)[:2] \
            == (422, {"error": "invalid_network_scope"})
        assert req("PATCH", path, {"hostname": "bad host", "expected_updated_at": b["updated_at"]}, cookie, csrf)[:2] \
            == (422, {"error": "invalid_hostname"})
        assert req("PATCH", path, {"name": "http-c"}, cookie, csrf)[0] == 422
        assert req("GET", f"/api/v1/sensors/{b['id']}", cookie=cookie)[1] == b
        st, c, _ = req("PATCH", path, {"name": "http-c", "expected_updated_at": b["updated_at"]}, cookie, csrf)
        assert st == 200 and c["name"] == "http-c"
        assert req("PATCH", path, {"name": "http-d", "expected_updated_at": b["updated_at"]}, cookie, csrf)[:2] \
            == (409, {"error": "sensor_changed"})
        assert req("GET", f"/api/v1/sensors/{b['id']}", cookie=cookie)[1]["name"] == "http-c"
    finally:
        srv.shutdown()
        srv.server_close()
        srv.model_runtime.close()
        srv.capture.stop("test_done")
    # Restart on the same profile: the committed change is still there.
    restarted = LocalSocStore(tmp_path, APP, _make_users())
    assert restarted.sensor_get(b["id"], _make_users()["admin"])["name"] == "http-c"
