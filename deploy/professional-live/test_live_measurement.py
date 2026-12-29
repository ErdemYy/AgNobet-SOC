"""Scoped capture consent, consented measurement sessions and the address-free benign ledger.

Isolated temp profiles; dumpcap is replaced by an in-memory pcap stream. No packet is captured or sent.
"""

import hashlib
import http.client
import ipaddress
from io import BytesIO
import json
import re
import struct
import threading
from unittest.mock import patch

import pytest

import ids_testkit as kit
import live_ids
import live_measurement as lm
from capture import Capture, capture_args
from live_measurement import BenignLedger, ConsentError, ConsentStore, ValidationStore

HOST = "10.9.0.20"
ADAPTER = {"id": "00000000-0000-4000-8000-00000000F1A7", "name": "Wi-Fi", "description": "lab",
           "device": r"\Device\NPF_{00000000-0000-4000-8000-00000000F1A7}",
           "ready": True, "addresses": frozenset({ipaddress.ip_address(HOST)})}
USER = {"id": "u-admin", "role": "admin", "display_name": "Admin"}
RAW_NETWORK = {"category": "Private", "name": "home-test", "gatewayMac": "02-00-00-00-00-01",
               "prefixes": [f"{HOST}/24"]}


class Clock:
    def __init__(self, now=1_800_000_000.0):
        self.now = now

    def __call__(self):
        return self.now


def body(**over):
    base = {"interface": ADAPTER["id"], "purpose": "benign_measurement", "durationMinutes": 30,
            "condition": "web", "scope": "own laptop, home Wi-Fi, normal browsing", "noRawPcap": True}
    return base | over


def live_pcap(rows):
    """pcap stream exactly as dumpcap writes it with the live snaplen (128)."""
    out = [struct.pack("<IHHiIII", 0xa1b2c3d4, 2, 4, 0, 0, 128, 1)]
    for stamp, data in rows:
        sec = int(stamp)
        cut = data[:128]
        out.append(struct.pack("<IIII", sec, int(round((stamp - sec) * 1e6)), len(cut), len(data)) + cut)
    return b"".join(out)


def benign_rows(start=1_800_000_000.0, minutes=3):
    rows = []
    for m in range(minutes):
        rows += kit.web_sessions(src=HOST, start=start + m * 60, hosts=12)
    return sorted(rows, key=lambda r: r[0])


# ------------------------------------------------------------------ consent store
def test_consent_validation_token_hashing_and_scope(tmp_path):
    store = ConsentStore(tmp_path / "c.json", clock=Clock())
    for bad in (body(purpose="anything"), body(noRawPcap=False), body(durationMinutes=61), body(durationMinutes=0),
                body(durationMinutes=True), body(condition="gaming"), body(scope=" "), body(scope="x" * 201),
                body(purpose="portscan_lab", condition="web"), {"interface": ADAPTER["id"]}):
        assert store.create(bad, USER, [ADAPTER])[0] == 422, bad
    assert store.create(body(interface="other"), USER, [ADAPTER]) == (409, {"error": "interface_not_allowed"})
    code, consent = store.create(body(), USER, [ADAPTER])
    assert code == 201 and consent["state"] == "active" and consent["sessionSeconds"] == 1800
    token = consent["token"]
    stored = (tmp_path / "c.json").read_text(encoding="utf-8")
    assert token not in stored and hashlib.sha256(token.encode()).hexdigest() in stored
    assert all("token" not in c and "tokenSha256" not in c for c in store.list())
    lab = store.create(body(purpose="portscan_lab", condition=None, durationMinutes=90), USER, [ADAPTER])[1]
    assert lab["maxSessions"] == 20 and lab["sessionSeconds"] == 60
    assert store.create(body(purpose="portscan_lab", condition=None, durationMinutes=91), USER, [ADAPTER])[0] == 422


def test_consent_redeem_binds_adapter_expires_and_is_single_use(tmp_path):
    clock = Clock()
    store = ConsentStore(tmp_path / "c.json", clock=clock)
    token = store.create(body(), USER, [ADAPTER])[1]["token"]
    with pytest.raises(ConsentError, match="capture_consent_required"):
        store.redeem("not-a-real-token-but-long-enough", ADAPTER["id"])
    with pytest.raises(ConsentError, match="consent_interface_mismatch"):
        store.redeem(token, "OTHER")
    granted = store.redeem(token, ADAPTER["id"])
    assert granted["grantedSeconds"] == 1800 and granted["purpose"] == "benign_measurement"
    with pytest.raises(ConsentError, match="consent_exhausted"):
        store.redeem(token, ADAPTER["id"])
    store.release(granted["id"], granted["sessionId"])        # capture failed to start: slot returned
    assert store.redeem(token, ADAPTER["id"])["sessionsUsed"] == 1
    # A benign measurement consent must be used within 15 minutes.
    late = store.create(body(), USER, [ADAPTER])[1]["token"]
    clock.now += lm.START_DEADLINE_SECONDS + 1
    with pytest.raises(ConsentError, match="consent_expired"):
        store.redeem(late, ADAPTER["id"])


def test_lab_window_sessions_never_outlive_the_consent_and_revoke_blocks(tmp_path):
    clock = Clock()
    store = ConsentStore(tmp_path / "c.json", clock=clock)
    created = store.create(body(purpose="portscan_lab", condition=None, durationMinutes=2), USER, [ADAPTER])[1]
    clock.now += 100
    assert store.redeem(created["token"], ADAPTER["id"])["grantedSeconds"] == 20
    assert store.revoke(created["id"])[0] == 200
    with pytest.raises(ConsentError, match="consent_revoked"):
        store.redeem(created["token"], ADAPTER["id"])
    assert store.list()[0]["state"] == "revoked"
    # Persisted state survives a restart.
    assert ConsentStore(tmp_path / "c.json", clock=clock).list()[0]["state"] == "revoked"


def test_capture_args_bound_consented_limits():
    assert "duration:1800" in capture_args(ADAPTER, 1800, 5_000_000)
    for seconds, packets in ((0, 10), (3601, 10), (60, 5_000_001)):
        with pytest.raises(Exception, match="capture_limit_invalid"):
            capture_args(ADAPTER, seconds, packets)


# ------------------------------------------------------------------ ledger
def test_ledger_windows_match_live_ids_detectors():
    classes = {"portscan_behavior": live_ids.PortScan, "auth_abuse_rate": live_ids.AuthAbuse,
               "beacon_periodicity": live_ids.Beacon, "dns_anomaly": live_ids.DnsAnomaly,
               "outbound_volume": live_ids.OutboundVolume, "single_source_flood": live_ids.SingleSourceFlood,
               "udp_icmp_flood": live_ids.UdpIcmpFlood, "distributed_flood": live_ids.DistributedFlood}
    assert {k: v.seconds for k, v in classes.items()} == lm.IDS_WINDOWS
    assert set(lm.IDS_WINDOWS) | {lm.DDOS} <= set(live_ids.DETECTORS)


def test_ledger_counts_false_alarms_without_addresses_and_excludes_ddos_warmup():
    ledger = BenignLedger("web")
    consent = {"id": "c1", "sessionId": "s1", "interface": ADAPTER["id"], "sessions": [{"id": "s1", "startedAt": "t"}]}
    pipe = live_ids.LiveIdsPipeline(source="live", mask=str, evidence={}, local={HOST},
                                    sink=lambda s: ledger.signal(s))
    rows = benign_rows() + kit.vertical_scan(src="10.9.0.66", dst=HOST, start=1_800_000_200.0)
    for record in kit.records(sorted(rows, key=lambda r: r[0])):
        ledger.packet(record[0])
        pipe.observe(record)
    pipe.finish()
    for i in range(12):
        ledger.ddos_event({"score": None, "abstentionReason": "INSUFFICIENT_BASELINE", "threshold": 3.1596})
    for i in range(40):
        ledger.ddos_event({"score": 4.0 if i == 7 else 0.5, "abstentionReason": None, "threshold": 3.1596,
                           "trafficSummary": {"packets": 10 + i}})
    ledger.ddos_event(None)
    report = ledger.report(consent, stop_reason="capture_limit", packets=len(rows))
    text = json.dumps(report)
    assert HOST not in text and "10.9.0.66" not in text and "10.9.2." not in text
    assert report["containsAddresses"] is False and report["rawPcapStored"] is False
    assert report["ddosWarmupWindows"] == 12
    ddos = report["summary"][lm.DDOS]
    assert ddos["evaluatedWindows"] == 40 and ddos["falseAlarms"] == 1
    scan = report["summary"]["portscan_behavior"]
    # Only windows that carried traffic are evaluated (3 browsing minutes + the scan window).
    assert scan["falseAlarms"] == 1 and scan["evaluatedWindows"] == 4
    assert report["summary"]["beacon_periodicity"]["falseAlarms"] == 0


def test_ledger_is_bounded():
    ledger = BenignLedger("idle", max_rows=5)
    for i in range(100):
        ledger.packet(1_800_000_000.0 + i * 10)
    assert ledger.rows == 5 and ledger.truncated


def test_validation_store_aggregates_but_never_verifies(tmp_path):
    store = ValidationStore(tmp_path / "validation")
    with pytest.raises(ValueError):
        store.save({"id": "x", "containsAddresses": True})
    for n, cond in enumerate(("web", "media")):
        ledger = BenignLedger(cond)
        for i in range(30):
            ledger.ddos_event({"score": 0.5, "threshold": 3.1596, "abstentionReason": None, "trafficSummary": {"packets": i}})
        ledger.packet(1_800_000_000.0)
        ledger.packet(1_800_003_600.0)
        consent = {"id": f"c{n}", "sessionId": f"s{n}", "interface": "i", "sessions": [{"id": f"s{n}", "startedAt": "t"}]}
        store.save(ledger.report(consent, stop_reason="capture_limit", packets=2))
    agg = store.aggregate()
    assert agg["sessions"] == 2
    ddos = agg["detectors"][lm.DDOS]
    assert ddos["benign"]["evaluatedWindows"] == 60 and ddos["benign"]["hours"] == pytest.approx(2.0)
    assert ddos["gateDecision"]["supportedGate"] == "shadow_ready"
    assert "evaluated_windows_below_300" in ddos["gateDecision"]["reasons"]
    assert all(d["gateDecision"]["supportedGate"] != "live_verified" for d in agg["detectors"].values())
    assert [r["condition"] for r in store.listing()] == ["web", "media"]


# ------------------------------------------------------------------ capture integration (fake dumpcap stream)
def _fake_process(spawn, data):
    process = spawn.return_value
    process.stdout = BytesIO(data)
    process.wait.return_value = 0
    process.poll.return_value = 0
    return process


def test_consented_capture_uses_granted_limits_and_records_the_ledger(tmp_path):
    store = ConsentStore(tmp_path / "c.json")
    token = store.create(body(durationMinutes=45), USER, [ADAPTER])[1]["token"]
    consent = store.redeem(token, ADAPTER["id"])
    capture = Capture(flow_features=True)
    capture.adapters = [ADAPTER]
    ended = []
    capture.ids_sink = lambda s: {"decision": "shadow"}
    capture.session_sink = lambda c, ledger, reason, packets: ended.append((c["id"], ledger.report(c, stop_reason=reason, packets=packets)))
    with patch("capture.discover", return_value=[ADAPTER]), patch("capture.subprocess.Popen") as spawn:
        _fake_process(spawn, live_pcap(benign_rows()))
        capture.start(ADAPTER["id"], consent=consent)
        command = spawn.call_args[0][0]
        assert "duration:2700" in command and command[command.index("-c") + 1] == "5000000"
        assert command[-2:] == ["-w", "-"]
        capture.worker.join(5)
    status = capture.status()
    assert status["limitSeconds"] == 2700 and status["session"]["purpose"] == "benign_measurement"
    assert "_consent" not in json.dumps(status)
    assert len(ended) == 1 and ended[0][0] == consent["id"]
    report = ended[0][1]
    assert report["packets"] == status["packets"] > 0 and HOST not in json.dumps(report)
    assert report["summary"]["portscan_behavior"]["falseAlarms"] == 0


def test_plain_capture_keeps_the_60_second_limit_and_no_ledger(tmp_path):
    capture = Capture()
    capture.adapters = [ADAPTER]
    with patch("capture.discover", return_value=[ADAPTER]), patch("capture.subprocess.Popen") as spawn:
        _fake_process(spawn, live_pcap(benign_rows(minutes=1)))
        capture.start(ADAPTER["id"])
        assert "duration:60" in spawn.call_args[0][0]
        capture.worker.join(5)
    assert capture.status()["session"] is None and capture.status()["measurement"] is None


# ------------------------------------------------------------------ HTTP: RBAC, CSRF, consent-gated start, reports
def test_http_consent_start_and_validation_routes(tmp_path, monkeypatch):
    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    profile = tmp_path / "profile"
    profile.mkdir()
    srv = srv_mod.LabServer(profile)
    monkeypatch.setattr(srv, "reserve", lambda memory: None)
    # Phase 4K: a physical start needs the physical acceptance switch, Npcap PASS, a Private network with a known
    # identity and a network authorization for it. This test exercises the accepted chain with a fake dumpcap.
    import capture as capture_mod
    import live_network
    monkeypatch.setattr(capture_mod, "is_elevated", lambda: True)
    monkeypatch.setattr(srv.spool, "npcap_gate", lambda: {"state": "PASS", "reasons": []})
    discovered = ADAPTER | {"network": RAW_NETWORK}
    with patch("capture.discover", return_value=[discovered]):
        srv.capture.refresh()
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()

    def req(method, path, payload=None, cookie=None, csrf=None, origin=srv_mod.WEB_ORIGIN):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        headers = {"Host": f"127.0.0.1:{port}"}
        if cookie:
            headers["Cookie"] = f"{srv_mod.COOKIE}={cookie}"
        if method == "POST":
            if origin:
                headers["Origin"] = origin
            if csrf:
                headers["X-CSRF-Token"] = csrf
        raw = json.dumps(payload).encode() if payload is not None else b""
        if payload is not None:
            headers |= {"Content-Type": "application/json", "Content-Length": str(len(raw))}
        conn.request(method, path, body=raw, headers=headers)
        resp = conn.getresponse()
        data = resp.read()
        cookie_header = resp.getheader("Set-Cookie") or ""
        conn.close()
        return resp.status, (json.loads(data) if data else None), cookie_header

    def login(role):
        st, sess, set_cookie = req("POST", "/api/v1/auth/login", {"username": role, "password": srv.credentials[role]})
        assert st == 200
        cookie = next(p.split("=", 1)[1] for p in set_cookie.split(";") if p.strip().startswith(srv_mod.COOKIE + "="))
        return cookie, sess["csrf_token"]

    try:
        admin, admin_csrf = login("admin")
        analyst, analyst_csrf = login("analyst")
        consent_path = "/api/v1/windows/live/consents"
        assert req("POST", consent_path, body(), analyst, analyst_csrf)[0] == 403
        assert req("POST", consent_path, body(), admin)[0] == 403                          # CSRF missing
        assert req("POST", consent_path, body(), admin, admin_csrf, origin="https://evil.example")[0] == 403
        assert req("GET", consent_path, cookie=analyst)[0] == 403
        st, refused, _ = req("POST", consent_path, body(durationMinutes=20), admin, admin_csrf)
        assert st == 409 and refused["error"] == "network_authorization_required"
        # The administrator's in-product opt-in (default off), then the six-statement network authorization.
        st, setting, _ = req("POST", "/api/v1/live/settings/physical",
                             {"enabled": True, "acknowledgements": {a: True for a in live_network.SETTING_ACKNOWLEDGEMENTS}},
                             admin, admin_csrf)
        assert st == 200 and setting["enabled"] is True
        st, auth, _ = req("POST", "/api/v1/live/authorizations",
                          {"interface": ADAPTER["id"], "scopeKind": "own_home_network", "scope": "own home Wi-Fi",
                           "attestations": {a: True for a in live_network.ATTESTATIONS}, "durationMinutes": 30},
                          admin, admin_csrf)
        assert st == 201 and auth["networkCategory"] == "Private" and "networkFingerprint" not in auth
        st, created, _ = req("POST", consent_path, body(durationMinutes=20), admin, admin_csrf)
        assert st == 201 and created["token"]
        listed = req("GET", consent_path, cookie=admin)[1]["items"]
        assert listed[0]["id"] == created["id"] and "token" not in json.dumps(listed)
        audit = (profile / "audit.json").read_text(encoding="utf-8") if (profile / "audit.json").exists() else \
            json.dumps(srv.soc.audit_entries)
        assert created["token"] not in audit and "capture.consent" in audit
        # Start with a wrong token, then the right one (fake dumpcap stream).
        with patch("capture.discover", return_value=[discovered]), patch("capture.subprocess.Popen") as spawn:
            _fake_process(spawn, live_pcap(benign_rows()))
            start = "/api/v1/windows/live/start"
            assert req("POST", start, {"interface": ADAPTER["id"], "consent": "x" * 30}, admin, admin_csrf)[0] == 422
            st, status, _ = req("POST", start, {"interface": ADAPTER["id"], "consent": created["token"]}, admin, admin_csrf)
            assert st == 200 and "duration:1200" in spawn.call_args[0][0]
            srv.capture.worker.join(5)
            # Single-use: the authorization (and the token) cannot start a second physical session.
            assert req("POST", start, {"interface": ADAPTER["id"], "consent": created["token"]}, admin, admin_csrf)[1] == \
                {"error": "physical_live_blocked", "reasons": ["network_authorization_required"]}
        st, validation, _ = req("GET", "/api/v1/windows/validation", cookie=analyst)
        assert st == 200 and len(validation["reports"]) == 1
        assert validation["aggregate"]["detectors"]["ddos_relative_window"]["gateDecision"]["supportedGate"] == "shadow_ready"
        report_id = validation["reports"][0]["id"]
        st, report, _ = req("GET", f"/api/v1/windows/validation/{report_id}", cookie=analyst)
        assert st == 200 and report["containsAddresses"] is False and HOST not in json.dumps(report)
        assert req("GET", "/api/v1/windows/validation/missing", cookie=analyst)[0] == 404
        # Revocation is audited and blocks further use.
        assert req("POST", f"{consent_path}/{created['id']}/revoke", {}, admin, admin_csrf)[1]["state"] == "revoked"
        actions = [e["action"] for e in srv.soc.audit_entries]
        assert {"capture.consent", "capture.start", "capture.session_end", "capture.consent_revoke"} <= set(actions)
    finally:
        srv.shutdown()
        srv.server_close()


# ------------------------------------------------------------------ benign measurement: no port numbers in the alert store
def test_redact_ports_removes_port_fields_and_texts_but_keeps_hashes():
    signal = {"detector": "portscan_behavior", "destinationPort": 443, "port": 443,
              "metrics": {"distinctProbedHosts": 30, "port": 443, "destinationPort": 443, "service": "https"},
              "reason": {"en": "30 distinct hosts probed on TCP/443 within 10 s", "tr": "TCP/443 üzerinde"},
              "evidence": {"windowSha256": "a" * 64, "samples": [{"index": 1, "sourcePort": 40000, "destinationPort": 443}]},
              "dedupKey": "d" * 24}
    out = lm.redact_ports(signal)
    assert out["destinationPort"] is None and "port" not in out
    assert out["metrics"] == {"distinctProbedHosts": 30, "service": "https"}
    assert out["reason"] == {"en": "30 distinct hosts probed on TCP/<port> within 10 s", "tr": "TCP/<port> üzerinde"}
    assert out["evidence"]["samples"] == [{"index": 1, "sourcePort": None, "destinationPort": None}]
    assert out["evidence"]["portsRedacted"] is True
    assert out["evidence"]["windowSha256"] == "a" * 64 and out["dedupKey"] == "d" * 24
    assert signal["destinationPort"] == 443 and signal["evidence"]["samples"][0]["sourcePort"] == 40000  # input untouched


def test_benign_session_stores_shadow_and_alerts_without_ports(tmp_path):
    """A consented benign session: beacon (Shadow) and a horizontal sweep (alert) reach the stores port-free."""
    from live_alerts import AlertEngine

    start = 1_800_000_000.0
    beacon = [(start + i * 61.0, kit.frame(HOST, "93.184.216.34", 50000 + i, 8443, flags=kit.SYN)) for i in range(10)]
    sweep = [(start + 30 + i * 0.05, kit.frame(HOST, f"10.9.3.{i + 1}", 51000 + i, 445, flags=kit.SYN)) for i in range(30)]
    rows = sorted(beacon + sweep + benign_rows(start=start + 100, minutes=1), key=lambda r: r[0])
    store = ConsentStore(tmp_path / "c.json")
    consent = store.redeem(store.create(body(durationMinutes=20), USER, [ADAPTER])[1]["token"], ADAPTER["id"])
    engine = AlertEngine(tmp_path / "live-alerts.json")
    capture = Capture(flow_features=True)
    capture.adapters = [ADAPTER]
    capture.ids_sink = engine.ingest
    with patch("capture.discover", return_value=[ADAPTER]), patch("capture.subprocess.Popen") as spawn:
        _fake_process(spawn, live_pcap(rows))
        capture.start(ADAPTER["id"], consent=consent)
        capture.worker.join(5)
    summary = engine.summary()
    stored = (tmp_path / "live-alerts.json").read_text(encoding="utf-8")
    assert summary["alerts"]["live"]["total"] == 2                 # the sweep and the beacon both alert (masked, port-free)
    assert {a["detector"] for a in engine.list()["items"]} == {"portscan_behavior", "beacon_periodicity"}
    data = json.loads(stored)
    for row in data["alerts"] + data["shadow"]:
        assert row["destinationPort"] is None
        assert not any("port" in k.lower() for k in row["metrics"])
        assert "TCP/445" not in json.dumps(row["reason"]) and "8443" not in json.dumps(row)
    for alert in data["alerts"]:
        assert alert["evidence"]["portsRedacted"] is True
        assert all(s["sourcePort"] is None and s["destinationPort"] is None for s in alert["evidence"]["samples"])
    assert HOST not in stored and "93.184.216.34" not in stored


def test_plain_capture_keeps_ports_for_normal_soc_use(tmp_path):
    """Outside a benign measurement the SOC keeps port evidence as before."""
    from live_alerts import AlertEngine

    start = 1_800_000_000.0
    sweep = [(start + i * 0.05, kit.frame(HOST, f"10.9.3.{i + 1}", 51000 + i, 445, flags=kit.SYN)) for i in range(30)]
    engine = AlertEngine(tmp_path / "live-alerts.json")
    capture = Capture()
    capture.adapters = [ADAPTER]
    capture.ids_sink = engine.ingest
    with patch("capture.discover", return_value=[ADAPTER]), patch("capture.subprocess.Popen") as spawn:
        _fake_process(spawn, live_pcap(sweep))
        capture.start(ADAPTER["id"])
        capture.worker.join(5)
    alert = engine.list(source="live", status="", limit=5)["items"][0]
    assert alert["destinationPort"] == 445 and "portsRedacted" not in alert["evidence"]


# ------------------------------------------------------------------ benign measurement: no endpoint tags, no device identifier
TAG = __import__("re").compile(r"·\s*[0-9a-f]{8}")


def test_redact_for_measurement_drops_endpoint_tags_and_rekeys_hashes_per_session():
    signal = {"detector": "beacon_periodicity", "sourceEndpoint": "IPv4 local · 1a2b3c4d",
              "destinationEndpoint": "IPv6 peer · ff00aa11", "destinationPort": 443, "metrics": {"connectionStarts": 9},
              "reason": {"en": "9 TCP connection starts every 61.0 s"},
              "evidence": {"windowSha256": "a" * 64, "captureSession": "c" * 16,
                           "samples": [{"index": 1, "source": "IPv4 local · 1a2b3c4d", "destination": "IPv6 peer · ff00aa11",
                                        "sourcePort": 40000, "destinationPort": 443}]},
              "dedupKey": "d" * 24}
    one, again, other = (lm.redact_for_measurement(signal, salt) for salt in (b"s1" * 16, b"s1" * 16, b"s2" * 16))
    assert one["sourceEndpoint"] == "IPv4 local" and one["destinationEndpoint"] == "IPv6 peer"
    assert one["evidence"]["samples"] == [{"index": 1, "source": "IPv4 local", "destination": "IPv6 peer",
                                           "sourcePort": None, "destinationPort": None}]
    assert one["evidence"]["portsRedacted"] is True and one["evidence"]["endpointsRedacted"] is True
    assert one["destinationPort"] is None and not TAG.search(json.dumps(one))
    # Same session: dedup still works. Another session or a normal SOC record: no linkable value.
    assert one["dedupKey"] == again["dedupKey"] and one["evidence"]["windowSha256"] == again["evidence"]["windowSha256"]
    assert len(one["dedupKey"]) == 24 and len(one["evidence"]["windowSha256"]) == 64
    assert one["dedupKey"] not in (signal["dedupKey"], other["dedupKey"])
    assert one["evidence"]["windowSha256"] not in ("a" * 64, other["evidence"]["windowSha256"])
    assert signal["sourceEndpoint"] == "IPv4 local · 1a2b3c4d" and signal["evidence"]["samples"][0]["sourcePort"] == 40000


def test_benign_session_stores_no_endpoint_tags_or_device_identifier(tmp_path):
    """Consented benign session end to end: alert store and saved report carry no address, tag, port or adapter id."""
    from live_alerts import AlertEngine

    start = 1_800_000_000.0
    beacon = [(start + i * 61.0, kit.frame(HOST, "93.184.216.34", 50000 + i, 8443, flags=kit.SYN)) for i in range(10)]
    sweep = [(start + 30 + i * 0.05, kit.frame(HOST, f"10.9.3.{i + 1}", 51000 + i, 445, flags=kit.SYN)) for i in range(30)]
    rows = sorted(beacon + sweep + benign_rows(start=start + 100, minutes=1), key=lambda r: r[0])
    store = ConsentStore(tmp_path / "c.json")
    consent = store.redeem(store.create(body(durationMinutes=20), USER, [ADAPTER])[1]["token"], ADAPTER["id"])
    engine = AlertEngine(tmp_path / "live-alerts.json")
    validation = ValidationStore(tmp_path / "validation")
    capture = Capture(flow_features=True)
    capture.adapters = [ADAPTER]
    capture.ids_sink = engine.ingest
    capture.session_sink = lambda c, ledger, reason, packets: validation.save(ledger.report(c, stop_reason=reason, packets=packets))
    with patch("capture.discover", return_value=[ADAPTER]), patch("capture.subprocess.Popen") as spawn:
        _fake_process(spawn, live_pcap(rows))
        capture.start(ADAPTER["id"], consent=consent)
        capture.worker.join(5)
    stored = (tmp_path / "live-alerts.json").read_text(encoding="utf-8")
    report_text = next((tmp_path / "validation").glob("benign-*.json")).read_text(encoding="utf-8")
    data = json.loads(stored)
    assert data["alerts"]
    for text in (stored, report_text):
        assert not TAG.search(text)
        assert HOST not in text and "93.184.216.34" not in text and "10.9.3." not in text
        assert ADAPTER["id"] not in text and ADAPTER["id"].lower() not in text
    for row in data["alerts"] + data["shadow"]:
        assert row["sourceEndpoint"] in ("IPv4 local", "IPv4 peer") and row["destinationPort"] is None
    for alert in data["alerts"]:
        assert alert["evidence"]["endpointsRedacted"] is True
        assert all(s["source"] in ("IPv4 local", "IPv4 peer") for s in alert["evidence"]["samples"])
    report = json.loads(report_text)
    assert report["schema"] == "agnobet-benign-ledger-v3"
    assert "adapter" not in report
    for name in ("beacon_periodicity", "portscan_behavior"):
        assert report["measurement"][name]["alertsCreated"] == 1
        assert report["measurement"][name]["rawCandidates"] == 1
    public = validation.public_report(report["id"])
    assert public is not None
    assert public["schema"] == "agnobet-benign-ledger-v2"
    assert "measurement" not in public
    assert report["adapterBoundByConsent"] is True and report["containsEndpointTags"] is False
    assert validation.get(report["id"]) is not None


def test_ddos_ledger_rows_keep_address_free_context_and_episodes():
    ledger = BenignLedger("mixed")
    event = lambda score, packets, **extra: {
        "score": score, "threshold": 3.1596, "abstentionReason": None,
        "trafficSummary": {"packets": packets, "packetsPerSecond": packets / 5, "distinctInboundTuples": 7,
                           "visiblyDistinctSources": 2, "protocolPackets": {"TCP": packets - 1, "UDP": 1}},
        "dataQuality": {"baselineReliability": "warmup_minimal", "incompleteObservation": False},
        "maskedEndpoints": ["target-1"], **extra}
    for score in (0.4, 3.5, 3.9, 3.2, 0.1, 0.2, 3.3, 0.5):
        ledger.ddos_event(event(score, 100))
    consent = {"id": "c1", "sessionId": "s1", "interface": ADAPTER["id"], "sessions": [{"id": "s1", "startedAt": "t"}]}
    report = ledger.report(consent, stop_reason="hard_limit", packets=800)
    rows = report["detectors"][lm.DDOS]["rows"]
    assert rows[2] == {"evaluated": True, "falseAlarm": True, "activity": 100, "score": 3.9,
                       "baselineReliability": "warmup_minimal", "packetsPerSecond": 20.0, "distinctInboundTuples": 7,
                       "visiblyDistinctSources": 2, "protocolShares": {"tcp": 0.99, "udp": 0.01}, "incompleteObservation": False,
                       "sourceCountUncertain": False, "offsetSeconds": None, "baseline": {}}
    assert report["ddosEpisodes"] == {"episodes": 2, "windowsPerEpisode": [3, 1], "maxScorePerEpisode": [3.9, 3.3],
                                      "appliesAutomatically": False}
    assert report["summary"][lm.DDOS]["falseAlarms"] == 4                  # episodes never change the window count
    text = json.dumps(report)
    assert "target-1" not in text and ADAPTER["id"] not in text


def test_existing_v1_reports_stay_readable(tmp_path):
    directory = tmp_path / "validation"
    directory.mkdir()
    legacy = {"schema": "agnobet-benign-ledger-v1", "id": "old", "consentId": "c", "condition": "mixed", "adapter": "x",
              "startedAt": "t", "endedAt": "t", "observedSeconds": 10.0, "packets": 1, "stopReason": "r",
              "ddosWarmupWindows": 0, "truncated": False, "containsAddresses": False,
              "detectors": {lm.DDOS: {"windowSeconds": 5, "rows": [{"evaluated": True, "falseAlarm": False, "activity": 1}]}}}
    (directory / "benign-old.json").write_text(json.dumps(legacy), encoding="utf-8")
    before = (directory / "benign-old.json").read_bytes()
    store = ValidationStore(directory)
    assert store.get("old") is not None and store.aggregate()["sessions"] == 1
    assert (directory / "benign-old.json").read_bytes() == before        # never rewritten


def _ddos_window(start, packets, *, tuples=4, sources=2, tcp_share=0.9, incomplete=0):
    tcp = round(packets * tcp_share)
    return {"start_utc": start, "target": "target-1", "packets": packets, "packets_per_second": packets / 5,
            "monitored_destination_fraction": 1.0, "protocol_packets": {"TCP": tcp, "UDP": packets - tcp},
            "incomplete_transport_headers": incomplete, "distinct_inbound_tuples": None if incomplete else tuples,
            "visibly_distinct_sources": sources, "source_limit_hit": False, "flow_limit_hit": False}


def test_ddos_ledger_records_real_shadow_detector_output_exactly():
    """Real DdosShadowDetector events (warm-up, normal, surge, incomplete, silent gap) end up in the ledger
    unchanged: score, baseline state and statistics, rate, protocol shares, tuple/source counts, quality,
    abstention, episode grouping. The rows carry no address, port, target label or clock time."""
    from ddos_relative_window import DdosShadowDetector, FIXED_DDOS_THRESHOLD

    origin = 1_800_000_000
    windows = [_ddos_window(origin + 5 * i, 50) for i in range(12)]                    # warm-up
    t = origin + 60
    plan = [50] * 5 + ["surge"] * 3 + [50] * 3 + ["incomplete"] + [50] * 2 + ["gap"] + ["surge"] + [50] * 2
    for item in plan:
        if item == "gap":
            t += 120                                                                    # host silent: no windows
            continue
        if item == "surge":                                                             # one-flow bulk download shape
            windows.append(_ddos_window(t, 30_000, tuples=3, sources=1, tcp_share=1.0))
        elif item == "incomplete":
            windows.append(_ddos_window(t, 60, incomplete=3))
        else:
            windows.append(_ddos_window(t, item))
        t += 5
    detector, ledger, events = DdosShadowDetector(source="live"), BenignLedger("mixed"), []
    for w in windows:
        event = detector.observe(w)
        events.append(event)
        ledger.ddos_event(event)
    consent = {"id": "c1", "sessionId": "s1", "interface": ADAPTER["id"], "sessions": [{"id": "s1", "startedAt": "t"}]}
    report = ledger.report(consent, stop_reason="hard_limit", packets=1)
    rows = report["detectors"][lm.DDOS]["rows"]
    evaluated = [(w, e) for w, e in zip(windows, events) if e.get("score") is not None]

    assert report["ddosWarmupWindows"] == 12 and len(rows) == len(evaluated) == 17     # abstention kept out of rows
    first = evaluated[0][0]["start_utc"]
    for row, (w, e) in zip(rows, evaluated):
        assert row["score"] == e["score"] and row["falseAlarm"] is (e["score"] >= FIXED_DDOS_THRESHOLD)
        assert row["activity"] == w["packets"] and row["packetsPerSecond"] == w["packets_per_second"]
        assert row["protocolShares"] == {"tcp": round(w["protocol_packets"]["TCP"] / w["packets"], 4),
                                         "udp": round(w["protocol_packets"]["UDP"] / w["packets"], 4)}
        assert row["distinctInboundTuples"] == w["distinct_inbound_tuples"]
        assert row["visiblyDistinctSources"] == w["visibly_distinct_sources"]
        assert row["incompleteObservation"] is (w["incomplete_transport_headers"] > 0)
        assert row["baselineReliability"] == e["dataQuality"]["baselineReliability"] == "warmup_minimal"
        assert row["sourceCountUncertain"] is True
        assert row["offsetSeconds"] == w["start_utc"] - first
        assert row["baseline"] == {"count": 12, "frozen": True, "ppsMedian": 10.0, "ppsP90": 10.0, "tuplesMedian": 4.0,
                                   "tuplesP90": 4.0, "tcpMean": 0.9, "udpMean": 0.1, "icmpMean": 0.0}
    assert [r["falseAlarm"] for r in rows].count(True) == 4
    assert report["ddosEpisodes"]["windowsPerEpisode"] == [3, 1]                        # surge run + post-gap surge
    summary = detector.summary()
    assert summary["alertsGenerated"] == 0 and summary["incidentsGenerated"] == 0 and summary["shadowMode"] is True

    text = json.dumps(report)
    assert "target-" not in text and str(origin) not in text and ADAPTER["id"] not in text and HOST not in text
    assert not re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b", text)
    assert not any("port" in key.lower() for row in rows for key in row)
    assert not any(k in row for row in rows for k in ("maskedEndpoints", "evidenceRef", "eventId", "timestamp", "startUtc"))


def test_ddos_episodes_end_at_silent_gaps_and_ignore_missing_offsets():
    rows = lambda offsets: [{"falseAlarm": True, "score": 3.3, "offsetSeconds": o} for o in offsets]
    assert lm.ddos_episodes(rows([0, 5, 10, 70, 75]))["windowsPerEpisode"] == [3, 2]
    assert lm.ddos_episodes(rows([None] * 5))["windowsPerEpisode"] == [5]                # v1 rows: order only
    mixed = rows([0, 5]) + [{"falseAlarm": False, "offsetSeconds": 10}] + rows([15])
    assert lm.ddos_episodes(mixed)["windowsPerEpisode"] == [2, 1]


def test_benign_ledger_v2_never_writes_identifiers_even_if_events_carry_them():
    """Detector events carry a target label, event id, evidence hash and timestamp; none reaches the ledger."""
    ledger = BenignLedger("web")
    event = {"score": 3.5, "threshold": 3.1596, "abstentionReason": None, "eventId": "evt-123",
             "timestamp": "2027-01-15T10:00:00+00:00", "maskedEndpoints": ["target-1", "IPv4 local · 1a2b3c4d"],
             "evidenceRef": {"id": "evt-123", "windowSha256": "ab" * 32},
             "trafficSummary": {"startUtc": 1_800_000_000, "packets": 10, "packetsPerSecond": 2.0,
                                "protocolPackets": {"TCP": 10}, "destinationPort": 443, "sourceIp": HOST},
             "dataQuality": {"baselineReliability": "established"},
             "baselineReadiness": {"count": 24, "ppsMedian": 1.0, "interface": ADAPTER["id"]}}
    ledger.ddos_event(event)
    consent = {"id": "c1", "sessionId": "s1", "interface": ADAPTER["id"], "sessions": [{"id": "s1", "startedAt": "t"}]}
    # Validate the full timestamp separately. Its fractional seconds can contain "443".
    with patch.object(lm, "time") as clock:
        clock.time.return_value = 1_700_000_000.443
        report = ledger.report(consent, stop_reason="r", packets=10)
    if report.pop("endedAt") != "2023-11-14T22:13:20.443000Z":
        pytest.fail("Unexpected ledger end time")
    text = json.dumps(report)
    for leaked in (
        "evt-123", "ab" * 32, "target-1", "1a2b3c4d", "destinationPort", "443",
        HOST, ADAPTER["id"], "2027-01-15", "1800000000",
    ):
        assert leaked not in text
