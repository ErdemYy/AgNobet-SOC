"""INTEG-01. Disposable loopback server, no interface discovery or capture."""
import http.client
import json
from types import SimpleNamespace

import pytest

from research.detection.tests.test_par008 import local as local
from research.detection.tests.test_par008 import win as win


@pytest.mark.parametrize("role", ["admin", "analyst"])
def test_runtime_views_and_revocation(local: SimpleNamespace, win: SimpleNamespace, role: str) -> None:
    url = "/live/snapshot?view=runtime-v2"
    for path in (url, "/windows/measurement/v3", "/windows/research/v1"):
        assert local.request(path)[0] == 401
    cookie, csrf = local.login(role)
    assert local.request("/live/snapshot?view=runtime-v9", cookie)[0] == 400
    assert local.request("/live/snapshot", cookie)[1]["contract"] == "agnobet.live.v1"
    catalog = local.request("/detections/detectors", cookie)[1]["detectors"]
    assert catalog and all(bool(d["config"]) == (role == "admin") for d in catalog)
    assert local.request("/windows/research/v1", cookie)[1]["llmAnalyst"] == "unavailable"
    capture = local.server.capture
    # Simulate the state under the real capture lock. No worker or external process.
    with capture.lock:
        capture.lab = True
        capture.started = win.cap.time.monotonic() - 4
        capture.quality.start("lab_live")
        capture.state = "stopped"
        capture.packets = 1
        capture.records_observed = 2
        # One outgoing packet of 380 bytes, in the form in which the capture keeps a second.
        capture.series.append([int(capture.started), 1, 380, 1797854713.125, 380, 0])
        capture.quality_tick()
    code, view, _ = local.request(url, cookie)
    assert code == 200 and view["role"] == role
    assert view["snapshot"]["mode"] == "idle"
    traffic = view["snapshot"]["traffic"]
    assert traffic["accounting"] == {"recordsObserved": 2, "packetsProcessed": 1,
                                     "physicalDropCounters": "unsupported", "telemetrySamplesLost": None}
    point = traffic["series"][0]
    assert point["measuredAt"] == "2026-12-21T12:05:13.125000+00:00"
    assert point["measuredAt"] != view["snapshot"]["generatedAt"]
    legacy = local.request("/live/snapshot", cookie)[1]["traffic"]
    assert "accounting" not in legacy and "measuredAt" not in legacy["series"][0]
    assert (point["outboundBytes"], point["inboundBytes"], point["bytes"]) == (380, 0, 380)
    assert not {"outboundBytes", "inboundBytes"} & legacy["series"][0].keys()
    assert view["quality"]["phase"] == "stopped"
    assert view["quality"]["sample"]["counters"]["kernelDropped"] is None
    assert view["snapshot"]["authorization"]["canStart"] == (role == "admin")
    for attempt in range(2):
        conn = http.client.HTTPConnection("127.0.0.1", local.server.server_address[1], timeout=5)
        try:
            conn.request("GET", "/api/v1/live/stream?view=runtime-v2",
                         headers={"Cookie": cookie, "Host": win.server.API_HOST})
            r = conn.getresponse()
            assert r.status == 200
            assert r.readline().startswith(b"retry:") and r.readline() == b"\n"
            assert r.readline() == b"event: snapshot\n"
            frame = json.loads(r.readline().removeprefix(b"data: "))
            assert frame["snapshot"]["traffic"] == traffic
            for field in ("quality", "startedAt", "role", "contract", "schemaVersion"):
                assert frame[field] == view[field]
            for field in ("mode", "session", "authorization"):
                assert frame["snapshot"][field] == view["snapshot"][field]
            if attempt:
                assert local.request("/auth/logout", cookie, {}, csrf)[0] == 204
                assert b"session_ended" in r.read()
        finally:
            conn.close()
    assert local.request(url, cookie)[0] == 401


def test_read_only_measurement(local: SimpleNamespace, win: SimpleNamespace) -> None:
    token, _ = local.login("analyst")
    path = "/windows/measurement/v3?detector=portscan_behavior"
    assert local.request(path, token)[0] == 404
    assert local.request(path + "&detector=other", token)[0] == 400
    ledger = win.ledger.BenignLedger("mixed")
    ledger.packet(1.0)
    ledger.packet(4.0)
    ledger.interrupt()
    consent = {"id": "private", "sessionId": "s", "sessions": [{"startedAt": "t"}]}
    report = ledger.report(consent, stop_reason="capture_failed", packets=2)
    local.server.validation.save(report)
    code, data, _ = local.request(path, token)
    assert code == 200 and data == win.views.measurement_v3(report, "portscan_behavior")
    assert data["observedSeconds"] is data["confirmedFalseAlertsPerHour"] is None
    assert "private" not in json.dumps(data)
    assert local.request("/windows/validation/s", token)[1]["schema"] == "agnobet-benign-ledger-v2"
    assert local.request(path, token, {})[0] == 403
    assert local.server.validation.get("s") == report
