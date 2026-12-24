"""Phase 4K Live Network Studio: physical gates, network authorization, agnobet.live.v1 views, SSE and cleanup.

Isolated temp profiles. dumpcap is replaced by an in-memory pcap stream; no adapter is opened, no packet is captured
or sent. The only real process started here is a short Python sleeper used to prove the kill-on-close job object.
"""

import hashlib
import http.client
import ipaddress
from io import BytesIO
import json
import struct
import subprocess
import sys
import threading
import time
from unittest.mock import patch

import pytest

import capture as capture_mod
import ids_testkit as kit
import live_measurement
import live_network as ln
from capture import LAB_ADAPTER_ID, LAB_DEVICE, LAB_SCANNER, LAB_TARGET, Capture, CaptureError

HOST = "10.9.0.20"
GUID = "00000000-0000-4000-8000-00000000F1A7"
RAW_NETWORK = {"category": "Private", "name": "home-test", "gatewayMac": "02-00-00-00-00-01", "prefixes": [f"{HOST}/24"]}
PHYSICAL = {"id": GUID, "name": "Wi-Fi", "description": "lab", "device": rf"\Device\NPF_{{{GUID}}}", "ready": True,
            "addresses": frozenset({ipaddress.ip_address(HOST)}), "network": RAW_NETWORK}
LAB = {"id": LAB_ADAPTER_ID, "name": "AğNöbet virtual lab", "description": "lab", "device": LAB_DEVICE, "lab": True,
       "ready": True, "addresses": frozenset({LAB_TARGET})}
USER = {"id": "u-admin", "role": "admin"}
KEY = b"k" * 32
PASS = {"state": "PASS", "reasons": []}


ALL_ATTESTED = {a: True for a in ln.ATTESTATIONS}
ALL_ACKNOWLEDGED = {a: True for a in ln.SETTING_ACKNOWLEDGEMENTS}


def auth_body(**over):
    return {"interface": GUID, "scopeKind": "own_home_network", "scope": "own home Wi-Fi, own devices",
            "attestations": dict(ALL_ATTESTED), "durationMinutes": 5} | over


def without(name):
    """An authorization body with one of the six statements unticked."""
    return auth_body(attestations=ALL_ATTESTED | {name: False})


def identity(raw=RAW_NETWORK, key=KEY):
    return ln.network_identity(raw, GUID, key)


def adapter(**network):
    return PHYSICAL | {"network": identity(RAW_NETWORK | network) if network else identity()}


def eth_pcap(rows):
    out = [struct.pack("<IHHiIII", 0xa1b2c3d4, 2, 4, 0, 0, 128, 1)]
    for stamp, data in rows:
        sec, cut = int(stamp), data[:128]
        out.append(struct.pack("<IIII", sec, int(round((stamp - sec) * 1e6)), len(cut), len(data)) + cut)
    return b"".join(out)


def null_pcap(rows, snaplen=118):
    out = [struct.pack("<IHHiIII", 0xa1b2c3d4, 2, 4, 0, 0, snaplen, 0)]
    for stamp, eth in rows:
        data = struct.pack("<I", 2) + eth[14:]
        cut, sec = data[:snaplen], int(stamp)
        out.append(struct.pack("<IIII", sec, int(round((stamp - sec) * 1e6)), len(cut), len(data)) + cut)
    return b"".join(out)


def fake(spawn, data, poll=0):
    process = spawn.return_value
    process.stdout = BytesIO(data)
    process.wait.return_value = 0
    process.poll.return_value = poll
    return process


# ------------------------------------------------------------------ defaults and pure gates
def test_physical_live_is_blocked_by_default_and_never_starts_on_its_own():
    assert ln.PHYSICAL_LIVE_ACCEPTED is False
    assert ln.CONTRACT == "agnobet.live.v1" and ln.SCHEMA_VERSION == 1
    capture = Capture()
    assert capture.adapters == [] and capture.proc is None and capture.status()["state"] == "idle"


def test_network_identity_is_a_keyed_fingerprint_without_name_or_mac():
    one = identity()
    assert one["category"] == "Private" and len(one["fingerprint"]) == 32
    assert "home-test" not in json.dumps(one) and "02-00" not in json.dumps(one)
    assert identity(RAW_NETWORK | {"name": "campus"})["fingerprint"] != one["fingerprint"]
    assert identity(RAW_NETWORK | {"gatewayMac": "02-00-00-00-00-02"})["fingerprint"] != one["fingerprint"]
    assert identity(key=b"x" * 32)["fingerprint"] != one["fingerprint"]
    for missing in ({"name": ""}, {"gatewayMac": None}, {"prefixes": []}):
        assert identity(RAW_NETWORK | missing)["fingerprint"] is None
    assert identity(RAW_NETWORK | {"category": "Weird"})["category"] == "Unknown"
    assert ln.network_identity(None, GUID, KEY) == {"category": "Unknown", "fingerprint": None}


def test_physical_decision_lists_every_reason_and_needs_the_acceptance_switch():
    a = adapter()
    auth = {"interface": GUID, "networkFingerprint": a["network"]["fingerprint"]}
    assert ln.physical_decision(a, authorization=auth, npcap=PASS) == {
        "allowed": False, "reasons": ["physical_live_not_accepted"], "physicalLive": "BLOCKED"}
    assert ln.physical_decision(a, authorization=auth, npcap=PASS, accepted=True)["allowed"] is True
    worst = ln.physical_decision(adapter(category="Unknown", name="") | {"ready": False},
                                 authorization=None, npcap={"state": "FAIL"})
    assert worst["reasons"] == ["adapter_not_ready", "network_category_not_private", "network_identity_unknown",
                                "network_authorization_required", "npcap_not_verified", "physical_live_not_accepted"]
    moved = adapter(name="school-wifi")          # same adapter, another network: the authorization no longer applies
    assert "network_authorization_mismatch" in ln.physical_decision(moved, authorization=auth, npcap=PASS,
                                                                     accepted=True)["reasons"]
    # Owner decision (2026-12-14): any Windows category may be monitored with the user's authorization.
    for category in ("Public", "DomainAuthenticated"):
        other = adapter(category=category)
        same = {"interface": GUID, "networkFingerprint": other["network"]["fingerprint"]}
        assert ln.physical_decision(other, authorization=same, npcap=PASS, accepted=True)["allowed"] is True
    assert ln.physical_decision(LAB, authorization=None, npcap=PASS, accepted=True)["reasons"] == ["adapter_is_isolated_lab"]
    assert ln.physical_decision(None, authorization=None, npcap=PASS, accepted=True)["reasons"] == ["adapter_not_selected"]
    assert ln.lab_decision(LAB, npcap={"state": "FAIL"})["reasons"] == ["npcap_not_verified"]
    assert ln.lab_decision(a, npcap=PASS)["reasons"] == ["adapter_not_isolated_lab"]


def test_network_authorization_requires_attestations_and_a_private_known_network(tmp_path):
    store = ln.NetworkAuthorizationStore(tmp_path / "auth.json")
    a = adapter()
    for name in ln.ATTESTATIONS:                                  # every statement is required on its own
        code, refused = store.create(without(name), USER, a)
        assert code == 422 and refused == {"error": "attestation_required", "missing": [name]}, name
    for bad in (auth_body(attestations={}), auth_body(attestations=ALL_ATTESTED | {"extra": True}),
                auth_body(attestations=ALL_ATTESTED | {"householdInformed": "yes"}), auth_body(scopeKind="school"),
                auth_body(durationMinutes=31), auth_body(durationMinutes=0), auth_body(durationMinutes=True),
                auth_body(scope=" "), {"interface": GUID},
                {k: v for k, v in auth_body().items() if k != "attestations"} | {"ownerAttestation": True,
                                                                                 "passiveOnly": True}):
        assert store.create(bad, USER, a)[0] == 422, bad
    assert store.list() == []                                     # nothing was created
    assert store.create(auth_body(), USER, LAB) == (409, {"error": "interface_not_allowed"})
    assert store.create(auth_body(), USER, None) == (409, {"error": "interface_not_allowed"})
    assert store.create(auth_body(), USER, adapter(category="Unknown")) == (409, {"error": "network_category_not_private"})
    assert store.create(auth_body(), USER, adapter(gatewayMac=None)) == (409, {"error": "network_identity_unknown"})
    code, first = store.create(auth_body(), USER, a)
    assert code == 201 and first["state"] == "active" and first["networkTag"] == a["network"]["fingerprint"][:8]
    assert "networkFingerprint" not in first
    code, second = store.create(auth_body(scopeKind="written_permission"), USER, a)
    states = {x["id"]: x["state"] for x in store.list()}
    assert states == {first["id"]: "revoked", second["id"]: "active"}        # one active per adapter
    saved = (tmp_path / "auth.json").read_text(encoding="utf-8")
    assert "home-test" not in saved and "02-00-00" not in saved and HOST not in saved
    assert store.revoke(second["id"])[1]["state"] == "revoked" and store.active(GUID) is None
    assert store.revoke("missing")[0] == 404


def test_network_identity_survives_address_rotation_on_the_same_network():
    """DHCP renewals and IPv6 temporary (privacy) addresses rotate the host part on the *same* network: the fingerprint
    is built from network prefixes, so an authorization made at home is not lost to ``mismatch`` an hour later."""
    # As Windows lists them: the temporary IPv6 address with prefix length 128, the stable SLAAC one with 64.
    home = RAW_NETWORK | {"prefixes": ["10.9.0.20/24", "2001:db8:1:2:a::1/64", "2001:db8:1:2:b::7/128", "fe80::1%5/64"]}
    rotated = RAW_NETWORK | {"prefixes": ["10.9.0.57/24", "2001:db8:1:2:a::1/64", "2001:db8:1:2:c::9/128", "fe80::99%5/64"]}
    assert ln.network_prefixes(home["prefixes"]) == ["10.9.0.0/24", "2001:db8:1:2::/64"]      # link-local dropped
    assert identity(home)["fingerprint"] == identity(rotated)["fingerprint"]
    other_subnet = RAW_NETWORK | {"prefixes": ["10.9.1.20/24", "2001:db8:1:2:a::1/64"]}
    assert identity(other_subnet)["fingerprint"] != identity(home)["fingerprint"]
    only_link_local = RAW_NETWORK | {"prefixes": ["fe80::1%5/64", "169.254.3.4/16", "not-an-ip/24"]}
    assert identity(only_link_local)["fingerprint"] is None
    for incomplete in ("00-00-00-00-00-00", "FF-FF-FF-FF-FF-FF", "", "000000000000"):      # unresolved neighbour entry
        assert identity(RAW_NETWORK | {"gatewayMac": incomplete})["fingerprint"] is None
    assert identity(RAW_NETWORK | {"gatewayMac": "02-00-00-00-00-01"}) == identity(RAW_NETWORK | {"gatewayMac": "02-00-00-00-00-01".lower()})


def test_running_physical_check_stops_on_expiry_disconnect_and_network_change():
    a = identity()
    auth = {"interface": GUID, "networkFingerprint": a["fingerprint"]}
    assert ln.running_physical_check(auth, a) is None
    assert ln.running_physical_check(None, a) == "authorization_expired"
    assert ln.running_physical_check(auth, None) == "adapter_unavailable"                   # adapter gone or down
    # the same network relabelled Public by Windows keeps running; only another network stops it
    assert ln.running_physical_check(auth, identity(RAW_NETWORK | {"category": "Public"})) is None
    assert ln.running_physical_check(auth, identity(RAW_NETWORK | {"name": "cafe"})) == "network_changed"
    assert ln.running_physical_check(auth, {"category": "Unknown", "fingerprint": None}) == "network_changed"


def test_authorization_end_reason_distinguishes_revoked_from_expired(tmp_path):
    now = [1_000_000.0]
    store = ln.NetworkAuthorizationStore(tmp_path / "auth.json", clock=lambda: now[0])
    assert store.ended(GUID) == "authorization_expired"                                       # never authorized
    code, item = store.create(auth_body(durationMinutes=5), USER, adapter())
    assert code == 201 and store.active(GUID) is not None
    now[0] += 5 * 60
    assert store.active(GUID) is None and store.ended(GUID) == "authorization_expired"
    code, item = store.create(auth_body(durationMinutes=5), USER, adapter())
    store.revoke(item["id"])
    assert store.ended(GUID) == "authorization_revoked"


def test_adapter_network_probe_takes_only_a_guid(monkeypatch):
    probed = []
    monkeypatch.setattr(capture_mod, "probe", lambda *c: probed.append(c) or '{"up": false}')
    for bad in ("'; Remove-Item x", "Wi-Fi", None, GUID + "x"):
        assert capture_mod.adapter_network(bad) is None
    assert probed == []
    assert capture_mod.adapter_network(GUID) is None and len(probed) == 1                    # adapter not up
    assert "{" + GUID + "}" in probed[0][-1] and "__GUID__" not in probed[0][-1]
    monkeypatch.setattr(capture_mod, "probe", lambda *c: json.dumps({"up": True, "network": RAW_NETWORK}))
    cap = Capture()
    cap.network_key = KEY
    assert cap.current_network(GUID) == identity()
    monkeypatch.setattr(capture_mod, "probe", lambda *c: (_ for _ in ()).throw(subprocess.TimeoutExpired("ps", 8)))
    assert cap.current_network(GUID) == {"category": "Unknown", "fingerprint": None}       # unreadable: fail closed


def test_rate_limiter_and_stream_slots():
    now = [0.0]
    limiter = ln.RateLimiter(capacity=3, rate=1.0, clock=lambda: now[0])
    assert [limiter.allow("a") for _ in range(4)] == [True, True, True, False]
    assert limiter.allow("b") is True
    now[0] = 1.0
    assert limiter.allow("a") is True and limiter.allow("a") is False
    slots = ln.StreamSlots(total=3, per_session=2)
    assert slots.acquire("a") and slots.acquire("a") and not slots.acquire("a")
    assert slots.acquire("b") and not slots.acquire("c")
    slots.release("a")
    assert slots.acquire("c") and slots.count() == 3


# ------------------------------------------------------------------ capture telemetry
def test_record_accounting_and_packet_clock_are_independent_of_response_time():
    capture = Capture()
    capture.started = 100.2
    frame = kit.frame(str(LAB_SCANNER), str(LAB_TARGET), 40000, 8080, flags=kit.ACK)
    with patch("capture.endpoints", return_value=None):
        capture.observe((1000.0, len(frame), frame), {LAB_TARGET}, 100.3)
    for tick, stamp in ((101.1, 1700000000.25), (101.5, 1700000000.75), (103.1, 1700000002.25)):
        capture.observe((stamp, len(frame), frame), {LAB_TARGET}, tick)
    with patch("capture.time.monotonic", return_value=104.5):
        data = capture.telemetry(admin=False)
    assert data["recordsObserved"] == 4 and capture.packets == 3
    assert [(p["offset"], p["packets"]) for p in data["series"]] == [(1, 2), (3, 1)]
    assert data["bucketTimes"][101] == "2023-11-14T22:13:20.250000+00:00"
    with patch("capture.time.monotonic", return_value=500):
        assert capture.telemetry(admin=False)["bucketTimes"] == {}
    capture.reset()
    assert not capture.series and capture.records_observed == 0


def _lab_capture(rows, **kw):
    capture = Capture()
    capture.adapters = [LAB]
    consent = {"id": "c", "sessionId": "s", "purpose": "virtual_lab_portscan", "condition": None,
               "interface": LAB_ADAPTER_ID, "grantedSeconds": 30, "maxPackets": 1000}
    with patch("capture.discover", return_value=[LAB]), patch("capture.subprocess.Popen") as spawn:
        fake(spawn, null_pcap(rows), **kw)
        capture.start(LAB_ADAPTER_ID, consent=consent)
        capture.worker.join(5)
    return capture


def benign_lab_rows(start=1_800_000_000.0):
    rows = []
    for i in range(20):  # 20 short connections to ONE service port: benign, never a scan
        t = start + i * 0.4
        sport = 40000 + i
        rows += [(t, kit.frame(str(LAB_SCANNER), str(LAB_TARGET), sport, 8080, flags=kit.SYN)),
                 (t + 0.01, kit.frame(str(LAB_TARGET), str(LAB_SCANNER), 8080, sport, flags=kit.SYN | kit.ACK)),
                 (t + 0.02, kit.frame(str(LAB_SCANNER), str(LAB_TARGET), sport, 8080, flags=kit.ACK,
                                      payload=b"GET / HTTP/1.1\r\n\r\n"))]
    return rows


def test_telemetry_is_real_bounded_and_role_based():
    idle = Capture().telemetry(admin=True)
    assert idle["series"] == [] and idle["protocols"] == [] and idle["devices"]["count"] == 0
    assert idle["connections"] == {"active": 0, "items": [], "restricted": False, "evicted": 0}
    capture = _lab_capture(benign_lab_rows())
    assert capture.status()["state"] == "stopped" and capture.packets == 60
    admin, analyst = capture.telemetry(admin=True), capture.telemetry(admin=False)
    assert admin["protocols"] == [{"protocol": "TCP", "packets": 60, "share": 1.0}]
    assert sum(r["packets"] for r in admin["series"]) <= 60 and all(r["bytes"] > 0 for r in admin["series"])
    assert admin["devices"]["count"] == 2 and {d["addressClass"] for d in admin["devices"]["items"]} == {"loopback"}
    assert {d["role"] for d in admin["devices"]["items"]} == {"local", "peer"}
    assert "items" not in analyst["devices"] and analyst["devices"]["restricted"] is True
    assert analyst["devices"]["local"] == 1 and analyst["devices"]["peer"] == 1
    text = json.dumps(admin) + json.dumps(analyst)
    assert "127.77" not in text and "GET /" not in text                          # tags only, no payload
    assert admin["limits"]["maxPacketsPerSecond"] == capture_mod.MAX_PPS and admin["limits"]["snaplenBytes"] == 128


def test_benign_lab_traffic_raises_no_alert():
    from live_alerts import AlertEngine

    engine = AlertEngine(None)
    capture = Capture()
    capture.ids_sink = engine.ingest
    capture.adapters = [LAB]
    consent = {"id": "c", "sessionId": "s", "purpose": "virtual_lab_portscan", "condition": None,
               "interface": LAB_ADAPTER_ID, "grantedSeconds": 30, "maxPackets": 1000}
    with patch("capture.discover", return_value=[LAB]), patch("capture.subprocess.Popen") as spawn:
        fake(spawn, null_pcap(benign_lab_rows()))
        capture.start(LAB_ADAPTER_ID, consent=consent)
        capture.worker.join(5)
    assert engine.list()["items"] == [] and capture.status()["liveIds"]["errors"] == 0


def test_packet_rate_above_the_ceiling_stops_the_capture(monkeypatch):
    monkeypatch.setattr(capture_mod, "MAX_PPS", 10)
    rows = [(1_800_000_000.0 + i * 0.001, kit.frame(str(LAB_SCANNER), str(LAB_TARGET), 40000, 8080, flags=kit.ACK))
            for i in range(30)]
    capture = _lab_capture(rows, poll=None)
    assert capture.rate_limited is True
    assert capture.status()["reason"] == "packet_rate_limit" and capture.status()["state"] == "stopped"


def test_dumpcap_job_object_kills_the_process_when_the_handle_closes():
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        job = capture_mod.bind_to_job(proc)
        assert job is not None and proc.poll() is None
        capture_mod.close_job(job)                    # what Windows does when the server process ends
        assert proc.wait(10) is not None
    finally:
        if proc.poll() is None:
            proc.kill()
    assert capture_mod.bind_to_job(object()) is None  # test doubles are not bound


def test_job_failure_is_fail_closed(monkeypatch):
    capture = Capture()
    capture.adapters = [LAB]
    consent = {"id": "c", "sessionId": "s", "purpose": "virtual_lab_portscan", "condition": None,
               "interface": LAB_ADAPTER_ID, "grantedSeconds": 30, "maxPackets": 1000}

    def boom(proc):
        raise OSError("no job")

    monkeypatch.setattr(capture_mod, "bind_to_job", boom)
    with patch("capture.discover", return_value=[LAB]), patch("capture.subprocess.Popen") as spawn:
        process = fake(spawn, b"")
        with pytest.raises(CaptureError, match="capture_job_unavailable"):
            capture.start(LAB_ADAPTER_ID, consent=consent)
    process.kill.assert_called_once()
    assert capture.proc is None and capture.status()["state"] == "failed"


def test_verify_callback_sees_the_freshly_discovered_adapter():
    capture = Capture()
    capture.network_key = KEY
    with patch("capture.discover", return_value=[PHYSICAL]):
        capture.refresh()
    seen = []

    def verify(a):
        seen.append(a["network"])
        raise CaptureError("physical_live_blocked")

    moved = PHYSICAL | {"network": RAW_NETWORK | {"name": "school-wifi"}}
    with patch("capture.discover", return_value=[moved]), patch("capture.subprocess.Popen") as spawn:
        with pytest.raises(CaptureError, match="physical_live_blocked"):
            capture.start(GUID, verify=verify)
        spawn.assert_not_called()
    assert seen[0]["fingerprint"] == identity(RAW_NETWORK | {"name": "school-wifi"})["fingerprint"]
    assert PHYSICAL["network"] == RAW_NETWORK                         # discovery output is never mutated


# ------------------------------------------------------------------ HTTP: gates, RBAC, contract, SSE, cleanup
@pytest.fixture
def server(tmp_path, monkeypatch):
    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    profile = tmp_path / "profile"
    profile.mkdir()
    srv = srv_mod.LabServer(profile)
    monkeypatch.setattr(srv, "reserve", lambda memory: None)
    npcap = {"value": PASS}
    monkeypatch.setattr(srv.spool, "npcap_gate", lambda: npcap["value"])
    with patch("capture.discover", return_value=[PHYSICAL, LAB]):
        srv.capture.refresh()
    # The running-capture guard re-reads the adapter's network; here it stays on the authorized test network and no
    # PowerShell probe is run.
    monkeypatch.setattr(srv.capture, "current_network", lambda interface: identity(key=srv.capture.network_key))
    monkeypatch.setattr(capture_mod, "is_elevated", lambda: True)       # the reviewed setup runs elevated
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()

    def req(method, path, payload=None, cookie=None, csrf=None, origin=srv_mod.WEB_ORIGIN, raw=False):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
        headers = {"Host": f"127.0.0.1:{port}"}
        if cookie:
            headers["Cookie"] = f"{srv_mod.COOKIE}={cookie}"
        if method == "POST":
            if origin:
                headers["Origin"] = origin
            if csrf:
                headers["X-CSRF-Token"] = csrf
        data = json.dumps(payload).encode() if payload is not None else b""
        if payload is not None:
            headers |= {"Content-Type": "application/json", "Content-Length": str(len(data))}
        conn.request(method, path, body=data, headers=headers)
        resp = conn.getresponse()
        if raw:
            return resp, conn
        body = resp.read()
        conn.close()
        return resp.status, (json.loads(body) if body else None), resp.getheader("Set-Cookie") or ""

    def login(role):
        st, sess, cookie = req("POST", "/api/v1/auth/login", {"username": role, "password": srv.credentials[role]})
        assert st == 200
        token = next(p.split("=", 1)[1] for p in cookie.split(";") if p.strip().startswith(srv_mod.COOKIE + "="))
        return token, sess["csrf_token"]

    yield srv, req, login, npcap, profile
    srv.shutdown()
    srv.server_close()


def enable_physical(req, admin, csrf):
    """The administrator's explicit, acknowledged opt-in (as the settings panel sends it)."""
    st, body, _ = req("POST", "/api/v1/live/settings/physical", {"enabled": True, "acknowledgements": ALL_ACKNOWLEDGED},
                      admin, csrf)
    assert st == 200 and body["enabled"] is True, body


def _audit(srv, action):
    return [e for e in srv.soc.audit_entries if e["action"] == action]


def test_physical_start_is_refused_before_any_token_is_spent(server):
    srv, req, login, _, _ = server
    admin, csrf = login("admin")
    st, auth, _ = req("POST", "/api/v1/live/authorizations", auth_body(), admin, csrf)
    assert st == 201
    consent_body = {"interface": GUID, "purpose": "physical_live_monitoring", "durationMinutes": 10,
                    "condition": None, "scope": "own home Wi-Fi", "noRawPcap": True}
    st, consent, _ = req("POST", "/api/v1/windows/live/consents", consent_body, admin, csrf)
    assert st == 201 and consent["maxSessions"] == 1 and consent["sessionSeconds"] == 600
    with patch("capture.subprocess.Popen") as spawn:
        for path, body in (("/api/v1/windows/live/start", {"interface": GUID, "consent": consent["token"]}),
                           ("/api/v1/live/session/start", {"interface": GUID, "consent": consent["token"]}),
                           ("/api/v1/windows/live/start", {"interface": GUID, "authorized": True})):
            st, refused, _ = req("POST", path, body, admin, csrf)
            assert st == 409 and refused == {"error": "physical_live_blocked", "reasons": ["physical_live_not_accepted"]}
        spawn.assert_not_called()
    listed = req("GET", "/api/v1/windows/live/consents", cookie=admin)[1]["items"]
    assert listed[0]["sessionsUsed"] == 0 and listed[0]["state"] == "active"         # token not spent
    denied = _audit(srv, "capture.start")
    assert denied and all(e["outcome"] == "denied" for e in denied) and consent["token"] not in json.dumps(denied)
    assert "physical_live_not_accepted" in req("GET", "/health/ready")[1]["restrictions"]


def test_physical_consent_needs_a_network_authorization(server):
    srv, req, login, _, _ = server
    admin, csrf = login("admin")
    body = {"interface": GUID, "purpose": "physical_live_monitoring", "durationMinutes": 10, "condition": None,
            "scope": "own home Wi-Fi", "noRawPcap": True}
    st, refused, _ = req("POST", "/api/v1/windows/live/consents", body, admin, csrf)
    assert st == 409 and refused["reasons"] == ["network_authorization_required"]
    assert req("POST", "/api/v1/windows/live/consents", body | {"durationMinutes": 31}, admin, csrf)[0] == 409
    assert _audit(srv, "capture.consent")[-1]["outcome"] == "denied"


def test_authorization_api_is_admin_csrf_and_origin_bound(server):
    srv, req, login, _, _ = server
    admin, csrf = login("admin")
    analyst, analyst_csrf = login("analyst")
    path = "/api/v1/live/authorizations"
    assert req("POST", path, auth_body(), analyst, analyst_csrf)[0] == 403
    assert req("POST", path, auth_body(), admin)[0] == 403                                # CSRF missing
    assert req("POST", path, auth_body(), admin, csrf, origin="https://evil.example")[0] == 403
    assert req("POST", path, auth_body())[0] == 401
    assert req("GET", path, cookie=analyst)[0] == 403
    st, auth, _ = req("POST", path, auth_body(), admin, csrf)
    assert st == 201
    assert req("GET", path, cookie=admin)[1]["items"][0]["id"] == auth["id"]
    assert req("POST", f"{path}/{auth['id']}/revoke", {}, admin, csrf)[1]["state"] == "revoked"
    actions = {e["action"]: e["outcome"] for e in srv.soc.audit_entries if e["action"].startswith("live.")}
    assert actions == {"live.network_authorization": "success", "live.network_authorization_revoke": "success"}


def test_lab_start_needs_npcap_and_a_lab_consent(server):
    srv, req, login, npcap, _ = server
    admin, csrf = login("admin")
    npcap["value"] = {"state": "FAIL", "reasons": ["npcap_admin_only_disabled"]}
    with patch("capture.discover", return_value=[PHYSICAL, LAB]), patch("capture.subprocess.Popen") as spawn:
        st, refused, _ = req("POST", "/api/v1/windows/live/start", {"interface": LAB_ADAPTER_ID, "authorized": True},
                             admin, csrf)
        assert st == 409 and refused == {"error": "lab_capture_blocked", "reasons": ["npcap_not_verified"]}
        npcap["value"] = PASS
        st, refused, _ = req("POST", "/api/v1/windows/live/start", {"interface": LAB_ADAPTER_ID, "authorized": True},
                             admin, csrf)
        assert st == 409 and refused == {"error": "lab_consent_required"}
        spawn.assert_not_called()


def test_live_views_follow_the_contract_and_show_no_invented_numbers(server):
    srv, req, login, _, _ = server
    analyst, _ = login("analyst")
    admin, _ = login("admin")
    snap = req("GET", "/api/v1/live/snapshot", cookie=analyst)[1]
    assert snap["contract"] == "agnobet.live.v1" and snap["schemaVersion"] == 1 and snap["mode"] == "idle"
    assert snap["session"]["state"] == "idle" and snap["traffic"]["series"] == [] and snap["traffic"]["pps"] == 0
    assert snap["protocols"] == [] and snap["events"]["items"] == [] and snap["devices"]["count"] == 0
    assert snap["authorization"] == {"physicalLive": "BLOCKED", "npcap": "PASS", "canStart": False, "canStop": False,
                                     "autoStart": False}
    assert all("network" not in a and "decision" not in a for a in snap["adapters"])     # analyst: no network facts
    admin_snap = req("GET", "/api/v1/live/snapshot", cookie=admin)[1]
    physical = next(a for a in admin_snap["adapters"] if a["kind"] == "physical")
    assert physical["network"]["category"] == "Private" and len(physical["network"]["tag"]) == 8
    assert physical["decision"]["reasons"] == ["network_authorization_required", "physical_live_not_accepted"]
    detectors = {d["id"]: d["liveAlert"] for d in admin_snap["events"]["liveDetectors"]}
    assert {k for k, v in detectors.items() if v} == {"portscan_behavior", "auth_abuse_rate", "beacon_periodicity", "dns_anomaly", "outbound_volume", "single_source_flood", "udp_icmp_flood", "distributed_flood"}   # every deterministic detector alerts live
    assert "home-test" not in json.dumps(admin_snap) and "02-00-00" not in json.dumps(admin_snap)
    for view, keys in ln.LiveNetworkStudio.VIEWS.items():
        st, body, _ = req("GET", "/api/v1" + view, cookie=analyst)
        assert st == 200 and set(body) == set(keys), view
    assert req("GET", "/api/v1/live/unknown", cookie=analyst)[0] == 404
    assert req("GET", "/api/v1/live/snapshot")[0] == 401


def test_live_reads_are_rate_limited(server):
    srv, req, login, _, _ = server
    analyst, _ = login("analyst")
    srv.studio.rate = ln.RateLimiter(capacity=2, rate=0.001)
    codes = [req("GET", "/api/v1/live/session", cookie=analyst)[0] for _ in range(3)]
    assert codes == [200, 200, 429]


def _read_events(resp, count):
    events, buffer = [], b""
    while len(events) < count:
        line = resp.fp.readline()
        if not line:
            break
        if line == b"\n":
            if buffer.startswith(b"event:"):
                name, data = buffer.split(b"\n", 1)
                events.append((name.split(b":", 1)[1].strip().decode(), json.loads(data.split(b":", 1)[1])))
            buffer = b""
        else:
            buffer += line
    return events


def test_stream_sends_snapshots_ends_on_logout_and_is_capped(server, monkeypatch):
    srv, req, login, _, _ = server
    monkeypatch.setattr(ln, "STREAM_INTERVAL_S", 0.05)
    srv.studio.streams = ln.StreamSlots(total=4, per_session=1)
    admin, csrf = login("admin")
    resp, conn = req("GET", "/api/v1/live/stream", cookie=admin, raw=True)
    assert resp.status == 200 and resp.getheader("Content-Type").startswith("text/event-stream")
    first = _read_events(resp, 2)
    assert [e[0] for e in first] == ["snapshot", "snapshot"] and first[0][1]["contract"] == "agnobet.live.v1"
    assert req("GET", "/api/v1/live/stream", cookie=admin)[0] == 429                       # one stream per session
    assert req("POST", "/api/v1/auth/logout", {}, admin, csrf)[0] == 204
    tail = _read_events(resp, 50)
    assert tail and tail[-1] == ("end", {"reason": "session_ended"})
    conn.close()
    deadline = time.time() + 5
    while srv.studio.streams.count() and time.time() < deadline:
        time.sleep(0.05)
    assert srv.studio.streams.count() == 0


def test_stream_slot_is_freed_as_soon_as_the_client_leaves(server, monkeypatch):
    """Fast page changes: a closed SSE connection must release its slot at once, not after the next interval's
    failed write. Limits are unchanged: the per-session ceiling still refuses a concurrent second stream."""
    srv, req, login, _, _ = server
    monkeypatch.setattr(ln, "STREAM_INTERVAL_S", 5.0)          # long interval: the old code held the slot >= 5 s
    srv.studio.streams = ln.StreamSlots(total=4, per_session=1)
    admin, _ = login("admin")
    resp, conn = req("GET", "/api/v1/live/stream", cookie=admin, raw=True)
    assert resp.status == 200 and _read_events(resp, 1)[0][0] == "snapshot"
    assert req("GET", "/api/v1/live/stream", cookie=admin)[0] == 429                       # ceiling still enforced
    t0 = time.time()
    resp.close()                                                                             # the browser leaves
    conn.close()
    while srv.studio.streams.count() and time.time() - t0 < 4:
        time.sleep(0.02)
    freed = time.time() - t0
    assert srv.studio.streams.count() == 0 and freed < 1.0, freed
    resp2, conn2 = req("GET", "/api/v1/live/stream", cookie=admin, raw=True)                # the next page connects
    assert resp2.status == 200 and _read_events(resp2, 1)[0][0] == "snapshot"
    conn2.close()
    analyst_stream = req("GET", "/api/v1/live/stream")[0]                                   # still needs a session
    assert analyst_stream == 401


def _start_lab(req, admin, csrf, rows, poll=None):
    consent = {"interface": LAB_ADAPTER_ID, "purpose": "virtual_lab_portscan", "durationMinutes": 10,
               "condition": None, "scope": "own laptop, loopback lab only", "noRawPcap": True}
    st, created, _ = req("POST", "/api/v1/windows/live/consents", consent, admin, csrf)
    assert st == 201
    return created["token"]


def test_lab_session_feeds_the_studio_and_stops_when_the_session_ends(server):
    srv, req, login, _, _ = server
    admin, csrf = login("admin")
    token = _start_lab(req, admin, csrf, benign_lab_rows())
    started = threading.Event()

    class Stream(BytesIO):
        """A dumpcap stdout that stays open after its packets until the capture is stopped."""

        def read(self, n=-1):
            data = super().read(n)
            if not data:
                started.set()
                while srv.capture.status()["state"] not in ("stopping", "stopped"):
                    time.sleep(0.02)
            return data

    with patch("capture.discover", return_value=[PHYSICAL, LAB]), patch("capture.subprocess.Popen") as spawn:
        process = spawn.return_value
        process.stdout = Stream(null_pcap(benign_lab_rows()))
        process.wait.return_value = 0
        process.poll.return_value = None
        st, body, _ = req("POST", "/api/v1/live/session/start", {"interface": LAB_ADAPTER_ID, "consent": token},
                          admin, csrf)
        assert st == 200 and body["captureSource"] == "lab_live"
        assert started.wait(5)
        st, snap, _ = req("GET", "/api/v1/live/snapshot", cookie=admin)
        assert st == 200, snap
        assert snap["mode"] == "isolated_lab" and snap["session"]["captureSource"] == "lab_live"
        assert snap["session"]["packets"] == 60 and snap["protocols"][0]["protocol"] == "TCP"
        assert snap["session"]["payloadRetention"] == "none" and snap["session"]["rawPcap"] == "not_recorded"
        assert snap["events"]["items"] == []                                              # benign: no alert
        assert snap["timeline"][0]["kind"] == "session_started" and snap["timeline"][0]["source"] == "lab_live"
        # The administrator session disappears (expiry / revocation): the guard stops the capture.
        with srv.lock:
            srv.sessions.clear()
        assert srv.live_guard() == "session_ended"
        srv.capture.worker.join(5)
    assert srv.capture.status()["state"] == "stopped" and srv.capture.status()["reason"] == "session_ended"
    assert srv.studio.timeline[0] == srv.studio.timeline[0] | {"kind": "session_stopped", "reason": "session_ended"}
    process.kill.assert_called()


def test_accepted_chain_starts_physical_only_on_the_authorized_network(server, monkeypatch):
    """With the switch on (as after the physical acceptance), the gate chain lets the start through on the authorized
    network and refuses it once the adapter is on another network."""
    srv, req, login, _, _ = server
    admin, csrf = login("admin")
    enable_physical(req, admin, csrf)
    assert req("POST", "/api/v1/live/authorizations", auth_body(), admin, csrf)[0] == 201
    body = {"interface": GUID, "purpose": "physical_live_monitoring", "durationMinutes": 10, "condition": None,
            "scope": "own home Wi-Fi", "noRawPcap": True}
    token = req("POST", "/api/v1/windows/live/consents", body, admin, csrf)[1]["token"]
    moved = PHYSICAL | {"network": RAW_NETWORK | {"name": "school-wifi"}}
    with patch("capture.discover", return_value=[moved, LAB]), patch("capture.subprocess.Popen") as spawn:
        st, refused, _ = req("POST", "/api/v1/windows/live/start", {"interface": GUID, "consent": token}, admin, csrf)
        assert st == 409 and refused == {"error": "physical_live_blocked"}                # verify on fresh discovery
        spawn.assert_not_called()
    listed = req("GET", "/api/v1/windows/live/consents", cookie=admin)[1]["items"]
    assert listed[0]["sessionsUsed"] == 0                                                 # released
    with patch("capture.discover", return_value=[PHYSICAL, LAB]), patch("capture.subprocess.Popen") as spawn:
        srv.capture.refresh()                         # the administrator refreshes on the authorized network again
        fake(spawn, eth_pcap(kit.web_sessions(src=HOST, start=1_800_000_000.0, hosts=4)))
        st, status, _ = req("POST", "/api/v1/windows/live/start", {"interface": GUID, "consent": token}, admin, csrf)
        assert st == 200, status
        args = spawn.call_args[0][0]
        assert status["captureSource"] == "live" and args[args.index("-a") + 1] in ("duration:599", "duration:600")
        assert "-w" in args and args[args.index("-w") + 1] == "-" and args[args.index("-s") + 1] == "128"
        srv.capture.worker.join(5)
    assert req("GET", "/api/v1/live/session", cookie=admin)[1]["mode"] == "real_live"


def _run_physical(srv, req, login, monkeypatch):
    """Start an accepted physical capture (switch patched on, as after the acceptance) whose fake dumpcap stdout stays
    open until the capture is stopped. Returns the admin cookie/csrf and the Popen double."""
    srv.live_guard_stop.set()           # the test drives live_guard() itself: no background tick races it
    admin, csrf = login("admin")
    enable_physical(req, admin, csrf)
    st, auth, _ = req("POST", "/api/v1/live/authorizations", auth_body(durationMinutes=5), admin, csrf)
    assert st == 201
    body = {"interface": GUID, "purpose": "physical_live_monitoring", "durationMinutes": 10, "condition": None,
            "scope": "own home Wi-Fi", "noRawPcap": True}
    token = req("POST", "/api/v1/windows/live/consents", body, admin, csrf)[1]["token"]

    class Stream(BytesIO):
        def read(self, n=-1):
            data = super().read(n)
            if not data:
                while srv.capture.status()["state"] not in ("stopping", "stopped"):
                    time.sleep(0.02)
            return data

    spawn = patch("capture.subprocess.Popen").start()
    process = spawn.return_value
    process.stdout = Stream(eth_pcap(kit.web_sessions(src=HOST, start=1_800_000_000.0, hosts=2)))
    process.wait.return_value = 0
    process.poll.return_value = None
    with patch("capture.discover", return_value=[PHYSICAL, LAB]):
        st, status, _ = req("POST", "/api/v1/windows/live/start", {"interface": GUID, "consent": token}, admin, csrf)
    assert st == 200 and status["captureSource"] == "live", status
    return auth, process, admin, csrf


@pytest.mark.parametrize(("event", "reason"), [
    ("expire", "authorization_expired"),
    ("roam", "network_changed"),
    ("unplug", "adapter_unavailable"),
])
def test_running_physical_capture_stops_when_its_conditions_end(server, monkeypatch, event, reason):
    """Authorization runs out, Wi-Fi roams to another (or a Public) network, or the adapter disconnects: the guard
    stops dumpcap and records why. No real adapter is opened; dumpcap is a double."""
    srv, req, login, _, _ = server
    try:
        _, process, _, _ = _run_physical(srv, req, login, monkeypatch)
        srv.network_checked = -1e18
        assert srv.live_guard() is None                                   # still on the authorized home network
        assert srv.capture.status()["state"] in ("starting", "running")
        if event == "expire":
            later = time.time() + 6 * 60
            srv.authorizations.clock = lambda: later
        else:
            key = srv.capture.network_key
            moved = {"roam": identity(RAW_NETWORK | {"name": "cafe", "gatewayMac": "02-00-00-00-00-99"}, key),
                     "public": identity(RAW_NETWORK | {"category": "Public"}, key), "unplug": None}[event]
            monkeypatch.setattr(srv.capture, "current_network", lambda interface: moved)
            srv.network_checked = -1e18
        assert srv.live_guard() == reason
        srv.capture.worker.join(5)
        assert srv.capture.status()["state"] == "stopped" and srv.capture.status()["reason"] == reason
        process.kill.assert_called()
        assert srv.studio.timeline[0]["kind"] == "session_stopped" and srv.studio.timeline[0]["reason"] == reason
        assert any(e["action"] == "capture.stop" and e["details"].get("reason") == reason for e in srv.soc.audit_entries)
    finally:
        patch.stopall()
        srv.capture.stop("test_done")


def test_revoking_the_authorization_stops_a_running_physical_capture(server, monkeypatch):
    srv, req, login, _, _ = server
    try:
        auth, _, admin, csrf = _run_physical(srv, req, login, monkeypatch)
        assert req("POST", f"/api/v1/live/authorizations/{auth['id']}/revoke", {}, admin, csrf)[0] == 200
        srv.capture.worker.join(5)
        assert srv.capture.status()["reason"] == "authorization_revoked"
        assert srv.authorizations.ended(GUID) == "authorization_revoked"
    finally:
        patch.stopall()
        srv.capture.stop("test_done")


def test_the_network_probe_is_rate_limited_and_never_runs_for_the_lab(server, monkeypatch):
    """The physical guard re-reads the network at most every NETWORK_RECHECK_S; a lab session never triggers it
    (the modes do not mix)."""
    srv, req, login, _, _ = server
    calls = []
    monkeypatch.setattr(srv.capture, "current_network",
                        lambda interface: calls.append(interface) or identity(key=srv.capture.network_key))
    try:
        _run_physical(srv, req, login, monkeypatch)
        srv.network_checked = -1e18
        for _ in range(5):
            assert srv.live_guard() is None
        assert calls.count(GUID) == 1
    finally:
        patch.stopall()
        srv.capture.stop("test_done")
        srv.capture.worker.join(5)
    calls.clear()
    admin, csrf = login("admin")                        # the physical part's session is replaced; fine for the lab
    token = _start_lab(req, admin, csrf, None)
    with patch("capture.discover", return_value=[PHYSICAL, LAB]), patch("capture.subprocess.Popen") as spawn:
        process = spawn.return_value
        stop = threading.Event()

        class Held(BytesIO):
            def read(self, n=-1):
                data = super().read(n)
                if not data:
                    stop.wait(5)
                return data

        process.stdout = Held(null_pcap(benign_lab_rows()))
        process.wait.return_value = 0
        process.poll.return_value = None
        st, body, _ = req("POST", "/api/v1/live/session/start", {"interface": LAB_ADAPTER_ID, "consent": token},
                          admin, csrf)
        assert st == 200 and body["captureSource"] == "lab_live"
        srv.network_checked = -1e18
        assert srv.live_guard() is None and calls == []
        stop.set()
        srv.capture.stop("test_done")
        srv.capture.worker.join(5)


def test_server_close_stops_a_running_capture(tmp_path, monkeypatch):
    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    profile = tmp_path / "p"
    profile.mkdir()
    srv = srv_mod.LabServer(profile)
    stopped = []
    monkeypatch.setattr(srv.capture, "stop", lambda reason="user_stopped", expected_process=None: stopped.append(reason))
    srv.server_close()
    assert stopped == ["server_shutdown"]


def test_engine_health_is_cached_and_failure_tolerant():
    calls = []

    def health():
        calls.append(1)
        if len(calls) == 1:
            raise OSError("tasklist unavailable")
        return {"engines": {"suricata": {"state": "ready", "expected_version": "8.0.8"}}}

    studio = ln.LiveNetworkStudio(capture=Capture(), alerts=None, engines_health=health, npcap_gate=lambda: PASS,
                                  authorizations=None, ids_matrix=list)
    assert studio.engines()["zeek"]["state"] == "unknown"
    studio._engines = (None, -1e18)
    assert studio.engines()["suricata"]["state"] == "ready"
    for _ in range(5):
        studio.engines()
    assert len(calls) == 2                       # one read-only probe per TTL, not one per event


# ------------------------------------------------------------------ Phase 4K completion: opt-in, single session, guards
def test_physical_setting_is_off_by_default_needs_every_acknowledgement_and_survives_restart(tmp_path):
    key = b"s" * 32
    path = tmp_path / "physical-live-setting.json"
    setting = ln.PhysicalLiveSetting(path, key)
    assert setting.enabled() is False and setting.public()["integrity"] == "default" and not path.exists()
    for name in ln.SETTING_ACKNOWLEDGEMENTS:
        code, body = setting.change({"enabled": True, "acknowledgements": ALL_ACKNOWLEDGED | {name: False}}, USER)
        assert code == 422 and body["error"] == "acknowledgement_required", name
    for bad in ({"enabled": True}, {"enabled": "yes"}, {"enabled": False, "acknowledgements": ALL_ACKNOWLEDGED}, [], None):
        assert setting.change(bad, USER)[0] == 422, bad
    assert setting.enabled() is False and not path.exists()
    assert setting.change({"enabled": True, "acknowledgements": ALL_ACKNOWLEDGED}, USER) == (200, setting.public())
    assert setting.enabled() is True
    restarted = ln.PhysicalLiveSetting(path, key)                  # application restart: the decision is restored
    assert restarted.enabled() is True and restarted.public()["integrity"] == "verified"
    assert ln.PhysicalLiveSetting(path, b"x" * 32).enabled() is False   # another profile key: not trusted
    tampered = json.loads(path.read_text(encoding="utf-8"))
    tampered["changedBy"] = "someone-else"
    path.write_text(json.dumps(tampered), encoding="utf-8")
    assert ln.PhysicalLiveSetting(path, key).enabled() is False       # altered file: fail closed
    assert ln.PhysicalLiveSetting(path, key).public()["integrity"] == "invalid"
    path.write_text("{not json", encoding="utf-8")
    assert ln.PhysicalLiveSetting(path, key).enabled() is False
    assert restarted.change({"enabled": False}, USER)[1]["enabled"] is False
    assert ln.PhysicalLiveSetting(path, key).enabled() is False


def test_physical_setting_api_is_admin_csrf_bound_audited_and_starts_nothing(server):
    srv, req, login, _, _ = server
    admin, csrf = login("admin")
    analyst, analyst_csrf = login("analyst")
    path = "/api/v1/live/settings/physical"
    on = {"enabled": True, "acknowledgements": ALL_ACKNOWLEDGED}
    assert req("GET", path, cookie=admin)[1]["enabled"] is False
    assert req("GET", path, cookie=analyst)[0] == 403
    assert req("POST", path, on, analyst, analyst_csrf)[0] == 403
    assert req("POST", path, on, admin)[0] == 403                                        # CSRF missing
    assert req("POST", path, on, admin, csrf, origin="https://evil.example")[0] == 403
    assert req("POST", path, on)[0] == 401
    assert req("GET", "/api/v1/live/snapshot", cookie=admin)[1]["authorization"]["physicalLive"] == "BLOCKED"
    with patch("capture.subprocess.Popen") as spawn:
        enable_physical(req, admin, csrf)
        spawn.assert_not_called()                                    # enabling starts no capture
    snap = req("GET", "/api/v1/live/snapshot", cookie=admin)[1]
    assert snap["authorization"]["physicalLive"] == "ACCEPTED" and snap["session"]["state"] == "idle"
    physical = next(a for a in snap["adapters"] if a["kind"] == "physical")
    assert physical["decision"]["reasons"] == ["network_authorization_required"]    # the other gate stays
    assert "physical_live_not_accepted" not in req("GET", "/health/ready")[1]["restrictions"]
    actions = [(e["action"], e["outcome"]) for e in srv.soc.audit_entries if e["action"].startswith("live.physical")]
    assert ("live.physical_setting_enable", "success") in actions


def test_one_authorization_starts_one_session_and_a_failed_start_gives_it_back(server):
    srv, req, login, _, _ = server
    admin, csrf = login("admin")
    enable_physical(req, admin, csrf)
    assert req("POST", "/api/v1/live/authorizations", auth_body(), admin, csrf)[0] == 201
    body = {"interface": GUID, "purpose": "physical_live_monitoring", "durationMinutes": 5, "condition": None,
            "scope": "own home Wi-Fi", "noRawPcap": True}
    token = req("POST", "/api/v1/windows/live/consents", body, admin, csrf)[1]["token"]
    with patch("capture.discover", return_value=[PHYSICAL, LAB]), \
            patch("capture.subprocess.Popen", side_effect=OSError("dumpcap missing")):
        st, failed, _ = req("POST", "/api/v1/windows/live/start", {"interface": GUID, "consent": token}, admin, csrf)
    assert st == 409 and failed == {"error": "capture_start_failed"}
    assert srv.authorizations.startable(GUID) is not None                            # given back: nothing ran
    assert srv.capture.proc is None
    with patch("capture.discover", return_value=[PHYSICAL, LAB]), patch("capture.subprocess.Popen") as spawn:
        fake(spawn, eth_pcap(kit.web_sessions(src=HOST, start=1_800_000_000.0, hosts=2)))
        assert req("POST", "/api/v1/windows/live/start", {"interface": GUID, "consent": token}, admin, csrf)[0] == 200
        srv.capture.worker.join(5)
        assert srv.authorizations.startable(GUID) is None and srv.authorizations.active(GUID)["usedAt"]
        token2 = req("POST", "/api/v1/windows/live/consents", body, admin, csrf)
        assert token2[0] == 409 and token2[1]["reasons"] == ["network_authorization_required"]
        assert spawn.call_count == 1
    restarted = ln.NetworkAuthorizationStore(srv.authorizations.path)                # a restart revives nothing
    assert restarted.startable(GUID) is None


def test_another_adapter_or_a_non_elevated_session_cannot_use_the_authorization(server, monkeypatch):
    srv, req, login, _, _ = server
    admin, csrf = login("admin")
    enable_physical(req, admin, csrf)
    assert req("POST", "/api/v1/live/authorizations", auth_body(), admin, csrf)[0] == 201
    assert srv.authorizations.startable("00000000-0000-4000-8000-00000000BEEF") is None   # bound to one adapter GUID
    other = PHYSICAL | {"id": "00000000-0000-4000-8000-00000000BEEF"}
    assert "network_authorization_required" in ln.physical_decision(
        other | {"network": identity(key=srv.capture.network_key)}, authorization=None, npcap=PASS, accepted=True)["reasons"]
    body = {"interface": GUID, "purpose": "physical_live_monitoring", "durationMinutes": 5, "condition": None,
            "scope": "own home Wi-Fi", "noRawPcap": True}
    token = req("POST", "/api/v1/windows/live/consents", body, admin, csrf)[1]["token"]
    monkeypatch.setattr(capture_mod, "is_elevated", lambda: False)
    with patch("capture.discover", return_value=[PHYSICAL, LAB]), patch("capture.subprocess.Popen") as spawn:
        st, refused, _ = req("POST", "/api/v1/windows/live/start", {"interface": GUID, "consent": token}, admin, csrf)
        spawn.assert_not_called()
    assert st == 409 and refused == {"error": "administrator_required"}
    assert srv.authorizations.startable(GUID) is not None


@pytest.mark.parametrize(("change", "reason"), [
    ("setting_off", "physical_live_not_accepted"),
    ("npcap", "npcap_unavailable"),
    ("elevation", "administrator_required"),
    ("superseded", "authorization_revoked"),
    ("guard_error", "network_changed"),
])
def test_running_physical_capture_fails_closed_on_every_lost_condition(server, monkeypatch, change, reason):
    srv, req, login, npcap, _ = server
    try:
        _, process, admin, csrf = _run_physical(srv, req, login, monkeypatch)
        srv.network_checked = -1e18
        assert srv.live_guard() is None
        srv.network_checked = -1e18
        if change == "setting_off":
            st, body, _ = req("POST", "/api/v1/live/settings/physical", {"enabled": False}, admin, csrf)
            assert st == 200 and body["enabled"] is False                 # the API stops the session at once
            srv.capture.worker.join(5)
            assert srv.capture.status()["reason"] == reason
            return
        if change == "npcap":
            npcap["value"] = {"state": "FAIL", "reasons": ["npcap_not_installed"]}
        elif change == "elevation":
            monkeypatch.setattr(capture_mod, "is_elevated", lambda: False)
        elif change == "superseded":                                  # a newer authorization never extends a session
            assert req("POST", "/api/v1/live/authorizations", auth_body(), admin, csrf)[0] == 201
        else:
            monkeypatch.setattr(srv.capture, "current_network", lambda interface: 1 / 0)
        assert srv.live_guard() == reason
        srv.capture.worker.join(5)
        assert srv.capture.status()["state"] == "stopped" and srv.capture.status()["reason"] == reason
        process.kill.assert_called()
        assert srv.capture.proc is None and srv.capture.job is None    # pipe closed, job handle released
    finally:
        patch.stopall()
        srv.capture.stop("test_done")


def test_closing_the_stream_does_not_stop_a_physical_capture_but_logout_does(server, monkeypatch):
    srv, req, login, _, _ = server
    monkeypatch.setattr(ln, "STREAM_INTERVAL_S", 0.05)
    try:
        _, _, admin, csrf = _run_physical(srv, req, login, monkeypatch)
        resp, conn = req("GET", "/api/v1/live/stream", cookie=admin, raw=True)
        assert resp.status == 200 and _read_events(resp, 1)[0][1]["mode"] == "real_live"
        resp.close()
        conn.close()                                                 # the dashboard tab goes away
        deadline = time.time() + 3
        while srv.studio.streams.count() and time.time() < deadline:
            time.sleep(0.02)
        assert srv.studio.streams.count() == 0
        srv.network_checked = -1e18
        assert srv.live_guard() is None and srv.capture.status()["state"] in ("starting", "running")
        resp2, conn2 = req("GET", "/api/v1/live/stream", cookie=admin, raw=True)   # reconnect
        assert resp2.status == 200 and _read_events(resp2, 1)[0][0] == "snapshot"
        conn2.close()
        assert req("POST", "/api/v1/auth/logout", {}, admin, csrf)[0] == 204    # logout stops it directly
        srv.capture.worker.join(5)
        assert srv.capture.status()["reason"] == "session_ended"
    finally:
        patch.stopall()
        srv.capture.stop("test_done")


def test_physical_capture_keeps_no_payload_dns_name_or_address(server, monkeypatch):
    """Headers only: payload bytes, DNS names and real addresses appear neither in the views nor in the profile."""
    srv, req, login, _, profile = server
    admin, csrf = login("admin")
    enable_physical(req, admin, csrf)
    assert req("POST", "/api/v1/live/authorizations", auth_body(), admin, csrf)[0] == 201
    body = {"interface": GUID, "purpose": "physical_live_monitoring", "durationMinutes": 5, "condition": None,
            "scope": "own home Wi-Fi", "noRawPcap": True}
    token = req("POST", "/api/v1/windows/live/consents", body, admin, csrf)[1]["token"]
    rows = [(1_800_000_000.0 + i, kit.frame(HOST, "10.9.0.53", 51000 + i, 53, proto=17,
                                            payload=kit.dns_query(i, f"{hashlib.sha256(str(i).encode()).hexdigest()[:32]}"
                                                                     ".t.secret-home-domain.test", 16)))
            for i in range(20)]
    rows += [(1_800_000_030.0 + i, kit.frame(HOST, "10.9.0.99", 40000 + i, 80, flags=kit.PSH | kit.ACK,
                                             payload=b"POST /login HTTP/1.1\r\npassword=hunter2-SECRET"))
             for i in range(5)]
    with patch("capture.discover", return_value=[PHYSICAL, LAB]), patch("capture.subprocess.Popen") as spawn:
        fake(spawn, eth_pcap(rows))
        assert req("POST", "/api/v1/windows/live/start", {"interface": GUID, "consent": token}, admin, csrf)[0] == 200
        srv.capture.worker.join(5)
    # Every deterministic detector alerts live now (2026-12-14): the DNS anomaly is an alert, name still replaced.
    shadow = json.dumps(srv.ids.alerts, ensure_ascii=False)
    assert "dns-suffix · " in shadow                                   # the DNS anomaly was seen, name replaced
    snaps = [req("GET", "/api/v1/live/snapshot", cookie=c)[1] for c in (admin, login("analyst")[0])]
    views = json.dumps(snaps, ensure_ascii=False)
    for snap in snaps:
        assert any(e["detector"] == "dns_anomaly" for e in snap["events"]["items"])
    stored = "".join(p.read_text(encoding="utf-8", errors="replace") for p in profile.rglob("*") if p.is_file()
                     and p.suffix in (".json", ".jsonl", ".log", ".txt"))
    for secret in ("secret-home-domain", "hunter2", "password=", "POST /login", HOST, "10.9.0.53", "10.9.0.99"):
        assert secret not in views and secret not in stored and secret not in shadow, secret
    assert not [p for p in profile.rglob("*") if p.suffix in (".pcap", ".pcapng")]
    # The adapter GUID never persists: stores and the audit log keep a profile-keyed tag only.
    assert GUID.lower() not in stored.lower()
    tag = live_measurement.adapter_tag(srv.capture.network_key, GUID)
    assert tag.startswith("adapter-") and tag in stored


def test_physical_dumpcap_arguments_keep_every_limit():
    args = capture_mod.capture_args(PHYSICAL, seconds=30 * 60, packets=2_000_000)
    assert args[args.index("-s") + 1] == "128" and "-p" in args and "-I" not in args   # headers, no promiscuous/monitor
    assert args[args.index("-w") + 1] == "-" and args[args.index("-c") + 1] == "2000000"
    assert args[args.index("-a") + 1] == "duration:1800"
    with pytest.raises(CaptureError):
        capture_mod.capture_args(PHYSICAL, spool_snaplen=1600)                     # no raw spool on a physical adapter
    from live_measurement import PURPOSES
    rules = PURPOSES["physical_live_monitoring"]
    assert rules["maxMinutes"] == 30 and rules["maxSessions"] == 1 and rules["maxPackets"] == 2_000_000
    assert ln.AUTH_MAX_MINUTES == 30 and ln.AUTH_DEFAULT_MINUTES == 5
    assert "Get-NetAdapter -Physical" in capture_mod.ADAPTERS                        # virtual adapters never listed


def test_redact_dns_content_is_session_keyed_and_leaves_other_signals_alone():
    signal = {"detector": "dns_anomaly", "metrics": {"suffix": "tunnel-lab.test", "encodedQueries": 20}}
    one, two = ln.redact_dns_content(signal, b"a" * 32), ln.redact_dns_content(signal, b"b" * 32)
    assert one["metrics"]["suffix"].startswith("dns-suffix · ") and "tunnel" not in json.dumps(one)
    assert one["metrics"]["suffix"] != two["metrics"]["suffix"] and one["metrics"]["encodedQueries"] == 20
    assert signal["metrics"]["suffix"] == "tunnel-lab.test"                          # input not mutated
    other = {"detector": "portscan_behavior", "metrics": {"distinctProbedPorts": 40}}
    assert ln.redact_dns_content(other, b"a" * 32) is other


def test_stores_keep_an_adapter_tag_and_rewrite_older_files_without_the_guid(tmp_path):
    key = b"k" * 32
    old_auth = [{"id": "a1", "interface": GUID, "networkFingerprint": "f" * 64, "networkCategory": "Private",
                 "revoked": False, "expiresAtEpoch": 4e9, "expiresAt": "x", "usedAt": None}]
    (tmp_path / "auth.json").write_text(json.dumps(old_auth), encoding="utf-8")
    old_consent = [{"id": "c1", "tokenSha256": "0" * 64, "interface": GUID, "revoked": False}]
    (tmp_path / "consents.json").write_text(json.dumps(old_consent), encoding="utf-8")
    auths = ln.NetworkAuthorizationStore(tmp_path / "auth.json", key=key)
    live_measurement.ConsentStore(tmp_path / "consents.json", key=key)
    for name in ("auth.json", "consents.json"):
        text = (tmp_path / name).read_text(encoding="utf-8")
        assert GUID not in text and live_measurement.adapter_tag(key, GUID) in text
    found = auths.active(GUID)                                   # still bound to the same adapter after the rewrite
    assert found is not None and found["interface"] == GUID and "interfaceTag" not in auths.public(found)
    assert auths.active("00000000-0000-4000-8000-0000000000AA") is None
    assert auths.ended(GUID) == "authorization_expired" and auths.claim(GUID)["id"] == "a1"
    other = ln.NetworkAuthorizationStore(tmp_path / "auth.json", key=b"x" * 32)   # another profile key: no match
    assert other.active(GUID) is None



def test_older_audit_entries_lose_the_adapter_guid_on_startup(tmp_path, monkeypatch):
    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    profile = tmp_path / "profile"
    profile.mkdir()
    old = [{"id": "e1", "occurred_at": "2026-12-13T10:00:00Z", "actor_type": "admin", "actor_id": "u1",
            "action": "capture.start", "target_type": None, "target_id": None, "outcome": "success",
            "request_id": "r1", "details": {"interface": GUID, "purpose": "physical_live_monitoring"}},
           {"id": "e2", "occurred_at": "2026-12-13T09:59:00Z", "actor_type": "admin", "actor_id": "u1",
            "action": "auth.login", "target_type": None, "target_id": None, "outcome": "success",
            "request_id": "r2", "details": {}}]
    (profile / "audit-log.json").write_text(json.dumps(old), encoding="utf-8")
    srv = srv_mod.LabServer(profile)
    try:
        text = (profile / "audit-log.json").read_text(encoding="utf-8")
        assert GUID not in text
        rows = json.loads(text)
        tag = live_measurement.adapter_tag(srv.capture.network_key, GUID)
        assert rows[0]["details"] == {"interfaceTag": tag, "purpose": "physical_live_monitoring"}
        assert [r["id"] for r in rows] == ["e1", "e2"] and rows[1] == old[1]        # nothing else changes
        assert srv.soc.mask_audit_interfaces(lambda i: "x") == 0                     # idempotent
    finally:
        srv.server_close()


def test_a_slow_engine_check_does_not_hold_the_live_answer():
    gate, calls = threading.Event(), []

    def health():
        calls.append(len(calls))
        if len(calls) == 2:
            assert gate.wait(10)
        return {"engines": {"zeek": {"state": f"check-{len(calls)}"}}}

    studio = ln.LiveNetworkStudio(capture=Capture(), alerts=None, engines_health=health,
                                  npcap_gate=lambda: PASS, authorizations=None, ids_matrix=dict)
    studio.engines()
    first = studio._engines[0]
    studio._engines = (first, time.monotonic() - ln.ENGINE_HEALTH_TTL_S - 1)
    for _ in range(2):  # the check still runs, and only once
        assert studio.engines() is first
    gate.set()
    deadline = time.monotonic() + 10
    while studio._engines[0] is first and time.monotonic() < deadline:
        time.sleep(0.01)
    assert studio.engines()["zeek"]["state"] == "check-2"
    assert len(calls) == 2
    # Nobody asked for a long time: the old answer is not served.
    studio._engines = (first, time.monotonic() - 2 * ln.ENGINE_HEALTH_TTL_S - 1)
    assert studio.engines()["zeek"]["state"] == "check-3"
