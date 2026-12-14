"""Live IDS pipeline, alert engine and SOC correlation (isolated temp profiles, offline data only)."""

import hashlib
import http.client
from io import BytesIO
import json
import os
from pathlib import Path
import threading

import pytest

import ids_testkit as kit
import live_alerts
import live_ids
from live_alerts import AlertEngine
from live_ids import DETECTORS, LiveIdsPipeline, run_replay
from soc_engine import LocalSocStore
from test_soc_engine_and_api import _make_users

APP = Path(__file__).resolve().parent
REPO = APP.parents[1]
SCENARIOS = REPO / "data" / "e2e-test" / "fixtures" / "agnobet-detection-scenarios.pcap"
REPLAY_INPUTS = Path(os.environ.get("LOCALAPPDATA", "")) / "AgNobet" / "professional-soc-live" / \
    "windows-claude-full-soc-20261208" / "replay-inputs"
ADMIN = _make_users()["admin"]


def pipe(source="offline_replay", **kw):
    return LiveIdsPipeline(source=source, mask=str, evidence={"inputSha256": "0" * 64}, keep_raw=True, **kw)


def feed(p, rows):
    for record in kit.records(rows):
        p.observe(record)
    p.finish()
    return p.signals


def rules(signals, detector=None):
    return sorted((s["detector"], s["rule"]) for s in signals if detector in (None, s["detector"]))


# ------------------------------------------------------------------ acceptance matrix
def test_only_the_narrow_portscan_rule_may_alert():
    alerting = {name for name, spec in DETECTORS.items() if spec["liveAlert"]}
    # Owner decision (2026-12-14): every deterministic detector alerts live; models stay out.
    assert alerting == {"portscan_behavior", "auth_abuse_rate", "beacon_periodicity", "dns_anomaly", "outbound_volume", "single_source_flood", "udp_icmp_flood", "distributed_flood"}
    assert all(DETECTORS[n]["acceptance"]["liveVerified"] is False for n in alerting - {"portscan_behavior"})
    assert DETECTORS["portscan_behavior"]["gate"] == "live_candidate"
    assert not any(spec["acceptance"]["liveVerified"] for spec in DETECTORS.values())
    assert DETECTORS["ddos_relative_window"]["gate"] == "shadow_ready"
    assert DETECTORS["ctu13_botnet_model"]["gate"] == "blocked"
    assert DETECTORS["suricata_live_engine"]["gate"] == DETECTORS["zeek_live_engine"]["gate"] == "blocked"


# ------------------------------------------------------------------ detectors
def test_vertical_scan_is_detected_and_benign_sessions_are_not():
    signals = feed(pipe(), kit.vertical_scan() + kit.web_sessions())
    assert rules(signals) == [("portscan_behavior", "vertical_tcp_probe")]
    scan = signals[0]
    assert scan["_raw"] == {"src": "10.9.0.66", "dst": "10.9.0.80"}
    assert scan["metrics"]["distinctProbedPorts"] == 40 and scan["severity"] == "medium"
    assert all(c["met"] for c in scan["conditions"])
    assert scan["dataQuality"]["status"] == "ok"
    assert len(scan["evidence"]["samples"]) == live_ids.EVIDENCE_SAMPLES
    assert scan["evidence"]["packetIndexRange"][0] == 1


def test_scan_below_threshold_or_answered_with_payload_is_not_reported():
    few = kit.vertical_scan(ports=range(1000, 1019))
    assert feed(pipe(), few) == []
    answered = []
    for t, data in kit.vertical_scan():
        answered.append((t, data))
    for i, port in enumerate(range(1000, 1040)):
        answered.append((1_700_000_000.5 + i * 0.001, kit.frame("10.9.0.66", "10.9.0.80", 40000 + i, port,
                                                                 flags=kit.ACK | kit.PSH, payload=b"x" * 10)))
    assert feed(pipe(), answered) == []


def test_ssh_rate_is_suspected_only_and_ftp_530_is_visible_evidence():
    rows = []
    for i in range(12):
        rows.append((1_700_000_000.0 + i * 4, kit.frame("10.9.0.44", "10.9.0.22", 43000 + i, 22, flags=kit.SYN)))
    signals = feed(pipe(), rows)
    assert rules(signals) == [("auth_abuse_rate", "connection_rate_only")]
    assert signals[0]["metrics"]["loginOutcomeObservable"] is False
    assert "not a confirmed brute force" in signals[0]["reason"]["en"]
    ftp = []
    for i in range(6):
        t = 1_700_000_000.0 + i
        ftp.append((t, kit.frame("10.9.0.21", "10.9.0.45", 21, 44000 + i, flags=kit.ACK | kit.PSH,
                                 payload=b"530 Login incorrect.\r\n")))
    signals = feed(pipe(), ftp)
    assert rules(signals) == [("auth_abuse_rate", "ftp_login_failures_visible")]
    assert signals[0]["_raw"]["src"] == "10.9.0.45"


def test_dns_anomalies_are_general_and_truncated_names_degrade_quality():
    rows = []
    for i in range(20):
        label = hashlib.sha256(f"chunk-{i}".encode()).hexdigest()[:32]
        rows.append((1_700_000_000.0 + i, kit.frame("10.9.0.77", "10.9.0.53", 51000 + i, 53, proto=17,
                                                    payload=kit.dns_query(i, f"{label}.t.tunnel-lab.test", 16))))
    signals = feed(pipe(), rows)
    assert rules(signals) == [("dns_anomaly", "encoded_label_query_burst")]
    assert "not a confirmed tunnel" in signals[0]["reason"]["en"]
    nx = [(1_700_000_000.0 + i, kit.frame("10.9.0.53", "10.9.0.88", 53, 52000 + i, proto=17,
                                         payload=kit.dns_query(i, f"{hashlib.md5(str(i).encode()).hexdigest()[:16]}.test",
                                                               response=True, rcode=3)))
          for i in range(12)]
    assert rules(feed(pipe(), nx)) == [("dns_anomaly", "nxdomain_burst")]
    # A name longer than the 128-byte snaplen cannot be read: abstain on that client.
    long = [(1_700_000_000.0 + i, kit.frame("10.9.0.78", "10.9.0.53", 53000 + i, 53, proto=17,
                                           payload=kit.dns_query(i, ".".join(["a" * 60] * 3) + f".{i}.test")))
            for i in range(20)]
    assert feed(pipe(), long) == []


def test_beacon_needs_regular_intervals():
    periodic = [(1_700_000_000.0 + i * 60 + (0.5 if i % 2 else -0.5), kit.frame("10.9.0.55", "203.0.113.10", 44000 + i, 8080))
                for i in range(10)]
    signals = feed(pipe(), periodic)
    assert rules(signals) == [("beacon_periodicity", "periodic_tcp_connection_starts")]
    assert "does not identify a botnet" in signals[0]["reason"]["en"]
    gaps = [0, 5, 145, 165, 255, 555, 570, 630, 830, 865]
    irregular = [(1_700_000_000.0 + g, kit.frame("10.9.0.56", "203.0.113.11", 45000 + i, 8080)) for i, g in enumerate(gaps)]
    assert feed(pipe(), irregular) == []


def test_capacity_exhaustion_and_time_regression_mark_quality(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_STATE_ITEMS", 25)
    p = pipe()
    signals = feed(p, kit.vertical_scan(ports=range(1000, 1100)))
    assert p.capacity_events > 0
    assert all(s["dataQuality"]["status"] == "degraded" and "capacity_exceeded" in s["dataQuality"]["flags"] for s in signals)
    monkeypatch.setattr(live_ids, "MAX_STATE_ITEMS", 120_000)
    rows = kit.vertical_scan()
    rows.insert(30, (1_699_999_990.0, kit.frame("10.9.0.66", "10.9.0.80", 1, 2000)))
    p = pipe()
    signals = feed(p, rows)
    assert p.regressions == 1
    assert "timestamp_regression" in signals[0]["dataQuality"]["flags"]


def test_incomplete_headers_are_counted_and_cancellation_stops_the_pipeline():
    p = pipe()
    truncated = kit.frame("10.9.0.1", "10.9.0.2", 1, 2)[:40]
    for i in range(5):
        p.observe((1_700_000_000.0 + i, 74, truncated))
    assert p.status()["incompleteTransportHeaders"] == 5
    p.cancelled.set()
    with pytest.raises(InterruptedError):
        p.observe((1_700_000_010.0, 74, truncated))


def test_replay_is_truncated_to_the_live_snaplen():
    data = kit.pcap_bytes(kit.vertical_scan())
    p = run_replay(BytesIO(data), mask=str, evidence={"inputSha256": "1" * 64})
    assert rules(p.signals) == [("portscan_behavior", "vertical_tcp_probe")]
    with pytest.raises(OverflowError):
        run_replay(BytesIO(data), mask=str, evidence={}, budget_packets=10)


# ------------------------------------------------------------------ alert engine
def scan_signal(source="offline_replay", start=1_700_000_000.0, **evidence):
    p = LiveIdsPipeline(source=source, mask=str, evidence={"inputSha256": "0" * 64, **evidence})
    return feed(p, kit.vertical_scan(start=start))[0]


def test_engine_gates_sources_and_shadow_detectors(tmp_path):
    engine = AlertEngine(tmp_path / "alerts.json")
    assert engine.ingest(scan_signal(source="lab_simulation"))["decision"] == "rejected_source"
    ssh = feed(pipe(), [(1_700_000_000.0 + i * 4, kit.frame("10.9.0.44", "10.9.0.22", 43000 + i, 22)) for i in range(12)])[0]
    assert engine.ingest(ssh)["decision"] == "alerted"                  # SSH guessing alerts live (unverified)
    assert engine.list()["total"] == 1
    first = engine.ingest(scan_signal())
    assert first["decision"] == "alerted"
    alert = engine.get(first["alertId"])
    for field in ("source", "detector", "detectorVersion", "attackType", "severity", "confidence", "firstSeen",
                  "lastSeen", "sourceEndpoint", "destinationEndpoint", "evidence", "dataQuality", "reason",
                  "conditions", "dedupKey"):
        assert alert[field] not in (None, "", [], {}), field
    assert alert["source"] == "offline_replay" and alert["liveVerified"] is False and alert["isSynthetic"] is False
    summary = engine.summary()["alerts"]
    assert summary["live"]["total"] == 0 and summary["offline_replay"]["total"] == 2   # SSH guessing + the scan


def test_dedup_cooldown_duplicate_evidence_and_false_positive_suppression(tmp_path):
    engine = AlertEngine(tmp_path / "alerts.json")
    signal = scan_signal()
    alert_id = engine.ingest(signal)["alertId"]
    assert engine.ingest(dict(signal))["decision"] == "duplicate_evidence"
    later = scan_signal(start=1_700_000_060.0)
    assert engine.ingest(later) == {"decision": "merged", "alertId": alert_id}
    assert engine.get(alert_id)["occurrences"] == 2
    code, body = engine.transition(alert_id, {"status": "false_positive", "expected_version": 1, "reason": "lab scanner"}, ADMIN)
    assert code == 200 and body["history"][-1]["reason"] == "lab scanner"
    assert engine.ingest(scan_signal(start=1_700_000_120.0))["decision"] == "suppressed_false_positive"
    assert engine.ingest(scan_signal(start=1_700_001_000.0))["decision"] == "alerted"


def test_rate_limit_caps_alert_storms(tmp_path, monkeypatch):
    clock = [0.0]
    engine = AlertEngine(tmp_path / "alerts.json", clock=lambda: clock[0])
    decisions = [engine.ingest(feed(pipe(), kit.vertical_scan(src=f"10.9.1.{i}"))[0])["decision"] for i in range(15)]
    assert decisions.count("alerted") == live_alerts.RATE_PER_DETECTOR
    assert decisions.count("rate_limited") == 15 - live_alerts.RATE_PER_DETECTOR
    clock[0] = live_alerts.RATE_WINDOW + 1
    assert engine.ingest(feed(pipe(), kit.vertical_scan(src="10.9.1.200"))[0])["decision"] == "alerted"


def test_lifecycle_validation_persistence_and_rollback(tmp_path, monkeypatch):
    path = tmp_path / "alerts.json"
    engine = AlertEngine(path)
    alert_id = engine.ingest(scan_signal())["alertId"]
    assert engine.transition(alert_id, {"status": "acknowledged"}, ADMIN)[0] == 422
    assert engine.transition(alert_id, {"status": "bogus", "expected_version": 1}, ADMIN)[0] == 422
    assert engine.transition(alert_id, {"status": "acknowledged", "expected_version": 1, "x": 1}, ADMIN)[0] == 422
    assert engine.transition("missing", {"status": "closed", "expected_version": 1}, ADMIN)[0] == 404
    assert engine.transition(alert_id, {"status": "acknowledged", "expected_version": 1}, ADMIN)[0] == 200
    assert engine.transition(alert_id, {"status": "closed", "expected_version": 1}, ADMIN) == (409, {"error": "alert_changed"})

    def fail(*_a, **_k):
        raise OSError("disk full")

    monkeypatch.setattr(live_alerts, "_atomic_write_json", fail)
    assert engine.transition(alert_id, {"status": "closed", "expected_version": 2}, ADMIN)[0] == 503
    assert engine.get(alert_id)["status"] == "acknowledged" and engine.get(alert_id)["version"] == 2
    monkeypatch.undo()
    assert engine.transition(alert_id, {"status": "closed", "expected_version": 2}, ADMIN)[0] == 200
    assert engine.transition(alert_id, {"status": "new", "expected_version": 3}, ADMIN) == (409, {"error": "invalid_transition"})
    reloaded = AlertEngine(path)
    assert reloaded.get(alert_id)["status"] == "closed"
    assert reloaded.ingest(scan_signal())["decision"] == "duplicate_evidence"


# ------------------------------------------------------------------ SOC correlation
def test_alert_opens_incident_with_evidence_and_keeps_lab_counters(tmp_path):
    store = LocalSocStore(tmp_path, APP, _make_users())
    lab_incidents = {i for i, inc in store.incidents_by_id.items() if inc["origin"] == "lab_simulation"}
    events = len(store.events)
    engine = AlertEngine(tmp_path / "live-alerts.json", on_alert=store.ingest_live_alert)
    store.register_replay_run("replay-1", name="scan.pcap", sha256="a" * 64, analyzed_at="2026-12-08T00:00:00Z")
    result = engine.ingest(scan_signal(replayId="replay-1"))
    incident_id = result["incidentId"]
    assert incident_id
    inc = store.incident_detail(incident_id, ADMIN)
    assert inc["origin"] == "offline_replay" and inc["is_synthetic"] is False and inc["rule_id"] == "live_alert_escalation"
    evidence = store.incident_evidence(incident_id)
    assert evidence["chain"] == ["pcap", "packet_header", "live_signal", "live_alert", "incident"]
    assert evidence["runs"][0]["pcap_sha256"] == "a" * 64
    assert evidence["signals"][0]["observations_listed"] == live_ids.EVIDENCE_SAMPLES
    signal_id = inc["signals"][0]["id"]
    assert store.detection_signal_detail(signal_id)["evidence_listed"] == live_ids.EVIDENCE_SAMPLES
    # An analyst action on the alert's incident works through the normal incident workflow.
    code, _ = store.incident_add_note(incident_id, {"body": "reviewed replay scan", "client_request_id": "n1"}, ADMIN)
    assert code in (200, 201)
    # A second alert from the same actor joins the open incident.
    later = engine.ingest(scan_signal(start=1_700_001_000.0, replayId="replay-1"))
    assert later["incidentId"] == incident_id and store.incident_detail(incident_id, ADMIN)["signal_count"] == 2
    # Lab simulation data and counters are untouched; live counters stay at zero.
    assert len(store.events) == events
    assert {i for i, inc in store.incidents_by_id.items() if inc["origin"] == "lab_simulation"} == lab_incidents
    summary = store.incidents_summary(ADMIN)["by_origin"]
    assert summary["live"] == 0 and summary["offline_replay"] == 1
    # Restart: dynamic signals and incidents are restored.
    again = LocalSocStore(tmp_path, APP, _make_users())
    assert again.incident_detail(incident_id, ADMIN)["signal_count"] == 2
    assert again.detections_summary()["by_origin"]["offline_replay"] == 2


def test_soc_rejects_lab_and_rolls_back_on_write_failure(tmp_path, monkeypatch):
    import soc_engine

    store = LocalSocStore(tmp_path, APP, _make_users())
    with pytest.raises(ValueError):
        store.ingest_live_alert({"source": "lab_simulation"})
    engine = AlertEngine(None, on_alert=store.ingest_live_alert)
    before = (len(store.signals), len(store.incidents_by_id))

    def fail(*_a, **_k):
        raise OSError("disk full")

    monkeypatch.setattr(soc_engine, "_atomic_write_json", fail)
    result = engine.ingest(scan_signal())
    assert result["decision"] == "alerted" and result["incidentId"] is None
    assert engine.get(result["alertId"])["incidentError"] == "OSError"
    assert (len(store.signals), len(store.incidents_by_id)) == before


# ------------------------------------------------------------------ labelled captures
@pytest.mark.skipif(not SCENARIOS.is_file(), reason="lab scenario PCAP not present")
def test_lab_scenarios_hit_positives_and_spare_negatives():
    with SCENARIOS.open("rb") as stream:
        p = run_replay(stream, mask=str, evidence={"inputSha256": "lab"}, source="lab_simulation", keep_raw=True)
    found = {(s["detector"], s["rule"], s["_raw"]["src"]) for s in p.signals}
    assert ("portscan_behavior", "vertical_tcp_probe", "10.30.0.66") in found
    assert ("portscan_behavior", "horizontal_tcp_sweep", "10.30.0.66") in found
    assert ("auth_abuse_rate", "connection_rate_only", "10.30.0.44") in found
    assert ("dns_anomaly", "encoded_label_query_burst", "10.30.0.77") in found
    assert ("dns_anomaly", "nxdomain_burst", "10.30.0.88") in found
    assert ("beacon_periodicity", "periodic_tcp_connection_starts", "10.30.0.55") in found
    assert ("outbound_volume", "large_asymmetric_upload", "10.30.0.99") in found
    negatives = {"10.30.0.20", "10.30.0.56", "10.30.0.21"}
    assert not [s for s in p.signals if s["_raw"]["src"] in negatives]
    assert not [s for s in p.signals if s["detector"] == "single_source_flood"]
    # Lab simulation never becomes an alert.
    engine = AlertEngine(None)
    assert {engine.ingest(s)["decision"] for s in p.signals} == {"rejected_source"}


@pytest.mark.skipif(not (REPLAY_INPUTS / "portscan.pcap").is_file(), reason="packaged CICIDS2017 replay inputs not present")
def test_cicids2017_portscan_alerts_and_dos_ddos_do_not():
    found = {}
    for case in ("portscan", "dos", "ddos"):
        with (REPLAY_INPUTS / f"{case}.pcap").open("rb") as stream:
            found[case] = run_replay(stream, mask=str, evidence={"case": case}, keep_raw=True).signals
    scans = [s for s in found["portscan"] if s["detector"] == "portscan_behavior"]
    assert len(scans) == 1 and scans[0]["_raw"] == {"src": "172.16.0.1", "dst": "192.168.10.50"}
    assert scans[0]["severity"] == "high" and scans[0]["metrics"]["distinctProbedPorts"] == 999
    for case in ("dos", "ddos"):
        assert not [s for s in found[case] if s["detector"] == "portscan_behavior"]
    floods = [s for s in found["ddos"] if s["detector"] == "single_source_flood"]
    assert floods and all(DETECTORS[s["detector"]]["acceptance"]["liveVerified"] is False for s in floods)


# ------------------------------------------------------------------ HTTP contract
def test_http_ids_routes_rbac_csrf_replay_and_dedup(tmp_path, monkeypatch):
    import server as srv_mod

    showcase = tmp_path / "app" / "showcase"
    showcase.mkdir(parents=True)
    scan = kit.pcap_bytes(kit.vertical_scan())
    benign = kit.pcap_bytes(kit.web_sessions())
    (showcase / "portscan.pcap").write_bytes(scan)
    (showcase / "dos.pcap").write_bytes(benign)
    cases = {name: {"sha256": hashlib.sha256(data).hexdigest(), "packets": 1, "captureMd5": "-"}
             for name, data in (("portscan", scan), ("dos", benign))}
    # Phase 4J-R: a catalogued case whose excerpt is not distributed stays listed but cannot run.
    cases["ddos"] = {"sha256": "c9890ffa24ffe7e19416d174db556947e86eb69ad957011de0ae589534e7d974", "packets": 17033}
    monkeypatch.setattr(srv_mod, "ROOT", tmp_path / "app")
    monkeypatch.setattr(srv_mod, "showcase_catalog", lambda: {"cases": cases})
    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    profile = tmp_path / "profile"
    profile.mkdir()
    srv = srv_mod.LabServer(profile)
    monkeypatch.setattr(srv, "reserve", lambda memory: None)
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()

    def req(method, path, body=None, cookie=None, csrf=None, origin=srv_mod.WEB_ORIGIN, host=None):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        headers = {"Host": host or f"127.0.0.1:{port}"}
        if cookie:
            headers["Cookie"] = f"{srv_mod.COOKIE}={cookie}"
        if method == "POST":
            if origin:
                headers["Origin"] = origin
            if csrf:
                headers["X-CSRF-Token"] = csrf
        payload = json.dumps(body).encode() if body is not None else b""
        if body is not None:
            headers["Content-Type"] = "application/json"
            headers["Content-Length"] = str(len(payload))
        conn.request(method, path, body=payload, headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        set_cookie = resp.getheader("Set-Cookie") or ""
        conn.close()
        return resp.status, (json.loads(raw) if raw else None), set_cookie

    def login(role):
        st, sess, set_cookie = req("POST", "/api/v1/auth/login", {"username": role, "password": srv.credentials[role]})
        assert st == 200
        cookie = next(p.split("=", 1)[1] for p in set_cookie.split(";") if p.strip().startswith(srv_mod.COOKIE + "="))
        return cookie, sess["csrf_token"]

    try:
        assert req("GET", "/api/v1/windows/ids")[0] == 401
        admin, admin_csrf = login("admin")
        analyst, analyst_csrf = login("analyst")
        assert req("GET", "/api/v1/windows/ids", cookie=admin, host="evil.example")[0] in (400, 403, 421)
        status = req("GET", "/api/v1/windows/ids", cookie=analyst)[1]
        assert status["engines"] == {"suricata": "blocked", "zeek": "blocked"}
        assert status["replayAvailable"] == {"portscan": True, "dos": True, "ddos": False}
        assert req("POST", "/api/v1/windows/ids/replay", {"case": "ddos"}, admin, admin_csrf)[:2] == \
            (409, {"error": "replay_not_distributed"})
        assert status["engine"]["alerts"]["live"]["total"] == 0
        assert req("POST", "/api/v1/windows/ids/replay", {"case": "portscan"}, analyst, analyst_csrf)[0] == 403
        assert req("POST", "/api/v1/windows/ids/replay", {"case": "portscan"}, admin, None)[0] == 403
        assert req("POST", "/api/v1/windows/ids/replay", {"case": "portscan"}, admin, admin_csrf, origin="http://evil")[0] == 403
        assert req("POST", "/api/v1/windows/ids/replay", {"case": "../x"}, admin, admin_csrf)[0] == 422
        st, first, _ = req("POST", "/api/v1/windows/ids/replay", {"case": "portscan"}, admin, admin_csrf)
        assert st == 200 and first["decisions"] == {"alerted": 1} and len(first["incidentIds"]) == 1
        assert first["source"] == "offline_replay" and first["liveCounted"] is False
        st, second, _ = req("POST", "/api/v1/windows/ids/replay", {"case": "portscan"}, admin, admin_csrf)
        assert st == 200 and second["decisions"] == {"duplicate_evidence": 1} and second["alertIds"] == []
        st, benign_run, _ = req("POST", "/api/v1/windows/ids/replay", {"case": "dos"}, admin, admin_csrf)
        assert st == 200 and benign_run["signals"] == 0
        alerts = req("GET", "/api/v1/windows/ids/alerts?source=offline_replay", cookie=analyst)[1]
        assert alerts["total"] == 1
        alert = alerts["items"][0]
        # Source and detector gate are separate facts: the replay alert keeps its detector's gate
        # (live_candidate) but is never live, never lab_live and never live-verified.
        assert alert["source"] == "offline_replay" and alert["gate"] == "live_candidate"
        assert alert["liveVerified"] is False and alert["isSynthetic"] is False
        for other in ("live", "lab_live"):
            assert req("GET", f"/api/v1/windows/ids/alerts?source={other}", cookie=analyst)[1]["total"] == 0
        counts = req("GET", "/api/v1/windows/ids", cookie=analyst)[1]["engine"]["alerts"]
        assert counts["live"]["total"] == 0 and counts["offline_replay"]["total"] == 1
        assert req("GET", "/api/v1/windows/ids/alerts?source=lab_simulation", cookie=analyst)[0] == 422
        assert req("GET", f"/api/v1/windows/ids/alerts/{alert['id']}", cookie=analyst)[1]["id"] == alert["id"]
        path = f"/api/v1/windows/ids/alerts/{alert['id']}/status"
        assert req("POST", path, {"status": "acknowledged", "expected_version": 1}, analyst, None)[0] == 403
        st, acked, _ = req("POST", path, {"status": "acknowledged", "expected_version": 1}, analyst, analyst_csrf)
        assert st == 200 and acked["status"] == "acknowledged"
        assert req("POST", path, {"status": "closed", "expected_version": 1}, analyst, analyst_csrf)[:2] == (409, {"error": "alert_changed"})
        incident = req("GET", f"/api/v1/incidents/{alert['incidentId']}", cookie=analyst)[1]
        assert incident["origin"] == "offline_replay"
        assert req("GET", "/api/v1/incidents/summary", cookie=analyst)[1]["by_origin"]["live"] == 0
        audit = req("GET", "/api/v1/admin/audit?limit=50&offset=0", cookie=admin)[1]
        assert {"ids.replay", "alert.status"} <= {e["action"] for e in audit["items"]}
    finally:
        srv.shutdown()
        srv.server_close()
        srv.model_runtime.close()
        srv.capture.stop("test_done")
    restarted = AlertEngine(profile / "live-alerts.json")
    assert restarted.get(alert["id"])["status"] == "acknowledged"


# ------------------------------------------------------------------ live acceptance rehearsal (synthetic bytes, no network)
def test_live_portscan_rehearsal_against_a_firewalled_windows_host(tmp_path):
    """Rehearses the planned lab test: an owned lab device probes the Windows host, whose firewall drops probes.

    The capture filter only sees the Windows host's own traffic, so SYNs arrive with no RST replies.
    Negative controls (a short probe run and normal sessions) must stay silent.
    """
    host, scanner, start = "192.168.50.10", "192.168.50.20", 1_700_100_000.0
    syn_only = [(start + i * 0.05, kit.frame(scanner, host, 50000 + i, port, flags=kit.SYN))
                for i, port in enumerate(range(1, 101))]
    short_run = [(start + 300 + i * 0.05, kit.frame(scanner, host, 51000 + i, port, flags=kit.SYN))
                 for i, port in enumerate(range(1, 16))]
    sessions = kit.web_sessions(src=host, start=start + 400, hosts=30)
    store = LocalSocStore(tmp_path, APP, _make_users())
    engine = AlertEngine(tmp_path / "live-alerts.json", on_alert=store.ingest_live_alert)
    p = LiveIdsPipeline(source="live", mask=lambda ip: "IPv4 · " + hashlib.sha256(str(ip).encode()).hexdigest()[:8],
                        evidence={"captureSession": "lab-rehearsal"}, local={host}, sink=engine.ingest)
    feed(p, syn_only + short_run + sessions)
    alerts = engine.list(source="live", status="", limit=10)["items"]
    assert [(a["detector"], a["rule"], a["severity"]) for a in alerts] == [("portscan_behavior", "vertical_tcp_probe", "high")]
    alert = alerts[0]
    assert alert["source"] == "live" and alert["dataQuality"]["status"] == "ok"
    assert host not in json.dumps(alert) and scanner not in json.dumps(alert)
    # Detected within two 10 s windows of the first probe.
    first_probe = start
    from datetime import datetime
    seen = datetime.fromisoformat(alert["window"]["end"].replace("Z", "+00:00")).timestamp()
    assert seen - first_probe <= 20
    inc = store.incident_detail(alert["incidentId"], ADMIN)
    assert inc["origin"] == "live" and inc["is_synthetic"] is False
    assert store.incident_evidence(alert["incidentId"])["chain"] == \
        ["live_capture", "packet_header", "live_signal", "live_alert", "incident"]
    assert store.detections_summary()["by_origin"]["live"] == 1
    assert engine.summary()["alerts"]["offline_replay"]["total"] == 0


# ------------------------------------------------------------------ window-bound evidence and coherent merges
def lab_like_scan(start=1_700_000_000.0):
    """A paced scan split over two 10 s windows (as in the virtual lab: ~5 attempts per second)."""
    return kit.vertical_scan(start=start, ports=range(20001, 20099), spacing=0.2)


def test_evidence_samples_come_only_from_their_own_window():
    signals = feed(pipe(), lab_like_scan())
    assert [s["metrics"]["distinctProbedPorts"] for s in signals] == [50, 48]
    for signal in signals:
        first, last = signal["evidence"]["packetIndexRange"]
        start, end = (live_alerts.parse_iso(signal["window"][k]).timestamp() for k in ("start", "end"))
        samples = signal["evidence"]["samples"]
        assert len(samples) == live_ids.EVIDENCE_SAMPLES
        assert all(first <= s["index"] <= last for s in samples), signal["window"]
        assert all(start <= live_alerts.parse_iso(s["time"]).timestamp() < end for s in samples), signal["window"]
    # The first window closes only after packets of the second window arrived; none of them leak into it.
    assert max(s["destinationPort"] for s in signals[0]["evidence"]["samples"]) < 20051


def engine_signals(rows):
    p = LiveIdsPipeline(source="offline_replay", mask=str, evidence={"inputSha256": "0" * 64})
    return feed(p, rows)


def test_merged_alert_describes_one_coherent_window(tmp_path):
    engine = AlertEngine(tmp_path / "alerts.json")
    first, second = engine_signals(lab_like_scan())
    alert_id = engine.ingest(first)["alertId"]
    assert engine.ingest(second)["decision"] == "merged"
    alert = engine.get(alert_id)
    assert alert["occurrences"] == 2 and len(alert["evidenceRefs"]) == 2
    assert alert["firstSeen"] == first["firstSeen"] and alert["lastSeen"] == second["lastSeen"]
    assert alert["window"] == second["window"] and alert["evidence"] == second["evidence"]
    observed = next(c["observed"] for c in alert["conditions"] if c["metric"] == "distinct_probed_ports")
    assert observed == alert["metrics"]["distinctProbedPorts"] == 48 and "48" in alert["reason"]["en"]


def test_weaker_later_window_does_not_overwrite_the_strongest_one(tmp_path):
    engine = AlertEngine(tmp_path / "alerts.json")
    high = engine_signals(kit.vertical_scan(ports=range(1000, 1100)))[0]
    medium = engine_signals(kit.vertical_scan(start=1_700_000_060.0))[0]
    assert (high["severity"], medium["severity"]) == ("high", "medium")
    alert_id = engine.ingest(high)["alertId"]
    assert engine.ingest(medium)["decision"] == "merged"
    alert = engine.get(alert_id)
    assert alert["severity"] == "high" and alert["metrics"]["distinctProbedPorts"] == 100
    assert alert["window"] == high["window"] and alert["reason"] == high["reason"]
    assert alert["occurrences"] == 2 and alert["lastSeen"] == medium["lastSeen"] and len(alert["evidenceRefs"]) == 2
