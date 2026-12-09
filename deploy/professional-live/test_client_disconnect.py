"""A client that disconnects mid-response must not trigger a second response or a traceback."""

import http.client
import threading

import pytest


@pytest.fixture()
def server(tmp_path, monkeypatch):
    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    srv = srv_mod.LabServer(tmp_path)
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    yield srv_mod, srv, port
    srv.shutdown()
    srv.server_close()
    srv.model_runtime.close()
    srv.capture.stop("test_done")


def _get(port, path="/api/v1/telemetry/summary"):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("GET", path, headers={"Host": f"127.0.0.1:{port}"})
        resp = conn.getresponse()
        return resp.status, resp.read()
    finally:
        conn.close()


def _wait(predicate):
    import time
    end = time.monotonic() + 5
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.02)
    return False


@pytest.mark.parametrize("error", [ConnectionAbortedError, BrokenPipeError, ConnectionResetError])
def test_disconnect_writes_once_and_stays_quiet(server, monkeypatch, capfd, error):
    srv_mod, srv, port = server
    writes = []
    original = srv_mod.Handler._write_reply

    def failing(self, code, payload, cookie):
        writes.append(code)
        if len(writes) == 1:
            raise error(10053, "client aborted")
        return original(self, code, payload, cookie)

    monkeypatch.setattr(srv_mod.Handler, "_write_reply", failing)
    with pytest.raises((http.client.RemoteDisconnected, ConnectionError)):
        _get(port)
    assert _wait(lambda: getattr(srv, "client_disconnects", 0) == 1)
    assert writes == [401]  # no second (503) response was attempted on the closed socket
    assert "Traceback" not in capfd.readouterr().err
    # The server keeps serving later requests.
    assert _get(port)[0] == 401


def test_real_service_errors_are_not_swallowed(server, monkeypatch, capfd):
    srv_mod, srv, port = server

    def broken(self):
        raise RuntimeError("unexpected handler failure")

    monkeypatch.setattr(srv_mod.Handler, "route", broken)
    with pytest.raises((http.client.RemoteDisconnected, ConnectionError)):
        _get(port)
    seen = []
    assert _wait(lambda: seen.append(capfd.readouterr().err) or "unexpected handler failure" in "".join(seen))
    assert "Traceback" in "".join(seen)
    assert getattr(srv, "client_disconnects", 0) == 0


def test_storage_oserror_still_returns_503(server, monkeypatch):
    srv_mod, srv, port = server
    import soc_engine

    session = {"user": {"id": "u", "role": "admin", "username": "admin"}, "csrf_token": "x"}
    monkeypatch.setattr(srv_mod.Handler, "session", lambda self: ("token", session))

    def unavailable(self, *_):
        raise OSError("disk unavailable")

    monkeypatch.setattr(soc_engine.LocalSocStore, "telemetry_summary", unavailable, raising=False)
    status, body = _get(port)
    assert status == 503 and b"local_evidence_unavailable" in body
    assert getattr(srv, "client_disconnects", 0) == 0
