"""Phase 4I-R (B2): no network-adapter discovery at startup; only an admin's explicit refresh runs it."""
import ast
import http.client
import json
from pathlib import Path
import threading

import pytest

import capture

HERE = Path(__file__).resolve().parent


def test_launcher_never_starts_adapter_discovery():
    tree = ast.parse((HERE / "launch.py").read_text(encoding="utf-8"))
    # Any reference to the discovery entry points (called or handed to a thread) counts.
    attrs = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    assert not attrs & {"refresh", "discover", "lab_adapter", "adapters"}
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))
                for alias in node.names}
    assert not imported & {"discover", "lab_adapter", "probe"}


def test_new_capture_is_not_scanned_and_runs_nothing(monkeypatch):
    def forbidden(*_a, **_k):
        raise AssertionError("adapter discovery ran without an explicit refresh")

    monkeypatch.setattr(capture, "probe", forbidden)
    monkeypatch.setattr(capture, "discover", forbidden)
    cap = capture.Capture()
    assert cap.adapters == [] and cap.dependency == "not_scanned"
    status = cap.status()
    assert status["dependency"] == "not_scanned" and status["adapters"] == []


def test_start_before_any_refresh_is_refused_without_discovery(monkeypatch):
    calls = []
    monkeypatch.setattr(capture, "discover", lambda: calls.append(1) or [])
    cap = capture.Capture()
    with pytest.raises(capture.CaptureError, match="interface_not_allowed"):
        cap.start("anything", consent=None)
    assert calls == [] and cap.proc is None


@pytest.fixture()
def api(tmp_path, monkeypatch):
    import server as srv_mod

    calls = []
    monkeypatch.setattr(capture, "discover", lambda: calls.append("discover") or [])
    monkeypatch.setattr(capture, "probe", lambda *a, **k: calls.append("probe") or "")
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
        payload = b""
        if method == "POST":
            headers["Origin"] = srv_mod.WEB_ORIGIN
            if csrf:
                headers["X-CSRF-Token"] = csrf
            payload = json.dumps(body if body is not None else {}).encode()
            headers["Content-Type"] = "application/json; charset=utf-8"
            headers["Content-Length"] = str(len(payload))
        conn.request(method, path, body=payload, headers=headers)
        resp = conn.getresponse()
        raw, cookie_header = resp.read(), resp.getheader("Set-Cookie") or ""
        conn.close()
        return resp.status, (json.loads(raw) if raw else None), cookie_header

    def login(role):
        status, session, header = req("POST", "/api/v1/auth/login",
                                      {"username": role, "password": srv.credentials[role]})
        assert status == 200
        token = next(p.split("=", 1)[1] for p in (s.strip() for s in header.split(";"))
                     if p.startswith(srv_mod.COOKIE + "="))
        return token, session["csrf_token"]

    try:
        yield req, login, calls
    finally:
        srv.shutdown()
        srv.server_close()
        srv.model_runtime.close()
        srv.capture.stop("test_done")


def test_reading_every_live_and_demo_surface_never_discovers(api):
    req, login, calls = api
    cookie, _ = login("admin")
    for path in ("/health/ready", "/api/v1/windows/live", "/api/v1/windows/ids", "/api/v1/windows/ids/spool/health",
                 "/api/v1/demo/catalog", "/api/v1/demo/health"):
        status, body, _ = req("GET", path, cookie=cookie)
        assert status == 200, path
    status, live, _ = req("GET", "/api/v1/windows/live", cookie=cookie)
    assert live["dependency"] == "not_scanned"
    assert calls == []


def test_only_an_admin_refresh_with_csrf_discovers(api):
    req, login, calls = api
    an_cookie, an_csrf = login("analyst")
    assert req("POST", "/api/v1/windows/live/adapters", {}, an_cookie, an_csrf)[0] == 403
    ad_cookie, ad_csrf = login("admin")
    assert req("POST", "/api/v1/windows/live/adapters", {}, ad_cookie, None)[0] in (401, 403)
    assert calls == []
    status, body, _ = req("POST", "/api/v1/windows/live/adapters", {}, ad_cookie, ad_csrf)
    assert status == 200 and calls == ["discover"]
    assert body["dependency"] == "wifi_unavailable" and body["adapters"] == []


def test_one_refresh_lists_interfaces_once(tmp_path, monkeypatch):
    """Phase 4J: a refresh runs `tshark -D` once; its listing serves the physical and the lab adapter."""
    for name in ("tshark.exe", "dumpcap.exe"):
        (tmp_path / name).write_bytes(b"")
    monkeypatch.setattr(capture, "WIRESHARK", tmp_path)
    monkeypatch.setattr(capture, "is_elevated", lambda: True)     # Npcap AdminOnly: discovery runs elevated
    guid = "12345678-1234-1234-1234-123456789ABC"
    calls = []

    def fake_probe(*command):
        calls.append([Path(str(command[0])).name, *command[1:]])
        if Path(str(command[0])) == capture.POWERSHELL:
            return json.dumps({"npcap": "Running", "adapters": [
                {"id": "{" + guid + "}", "name": "Wi-Fi", "description": "test", "ips": ["192.0.2.10"]}]})
        if command[1:] == ("-D",):
            return f"1. \\Device\\NPF_{{{guid}}} (Wi-Fi)\n2. {capture.LAB_DEVICE} (Adapter for loopback traffic capture)\n"
        if command[1:3] == ("-i", capture.LAB_DEVICE):
            return "Data link types of interface:\n  NULL (BSD loopback)\n"
        return "Data link types of interface:\n  EN10MB (Ethernet)\n"

    monkeypatch.setattr(capture, "probe", fake_probe)
    adapters = capture.discover()
    assert [c for c in calls if c[0] == "tshark.exe"] == [["tshark.exe", "-D"]]
    assert sorted(c[2] for c in calls if c[0] == "dumpcap.exe") == sorted([f"\\Device\\NPF_{{{guid}}}", capture.LAB_DEVICE])
    assert all(c[0] != "dumpcap.exe" or c[3:] == ["-L"] for c in calls)        # listing only, never a capture
    assert [a["id"] for a in adapters] == [guid.upper(), capture.LAB_ADAPTER_ID] and all(a["ready"] for a in adapters)


def test_a_normal_session_is_reported_as_needing_administrator_rights(tmp_path, monkeypatch):
    """Npcap AdminOnly hides every adapter from a non-elevated process. That is reported as
    ``administrator_required`` (an operating-system permission), not ``wifi_unavailable``, and nothing is probed."""
    for name in ("tshark.exe", "dumpcap.exe"):
        (tmp_path / name).write_bytes(b"")
    monkeypatch.setattr(capture, "WIRESHARK", tmp_path)
    monkeypatch.setattr(capture, "is_elevated", lambda: False)
    probed = []
    monkeypatch.setattr(capture, "probe", lambda *command: probed.append(command) or "")
    with pytest.raises(capture.CaptureError, match="administrator_required"):
        capture.discover()
    cap = capture.Capture()
    cap.refresh()
    assert probed == [] and cap.adapters == [] and cap.dependency == "administrator_required"
