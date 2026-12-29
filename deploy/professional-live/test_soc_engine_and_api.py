"""End-to-end backend tests for LocalSocStore, SOC API, DDoS extended replay, and security controls."""

import hashlib
import json
from pathlib import Path
from uuid import UUID

import pytest

from ddos_relative_window import DdosShadowDetector, MIN_WARMUP_WINDOWS
from model_lab import ModelError
import showcase
from soc_contract import CAPABILITY_STATES, build_soc_event, infer_capability_status
from soc_engine import LocalSocStore, SENSOR_SURICATA_ID


def _make_users():
    return {
        "admin": {
            "id": "00000000-0000-4000-8000-000000000001",
            "username": "admin",
            "display_name": "Windows SOC / admin",
            "role": "admin",
            "is_active": True,
            "created_at": "2026-12-07T00:00:00Z",
            "password_changed_at": "2026-12-07T00:00:00Z",
            "last_login_at": None,
        },
        "analyst": {
            "id": "00000000-0000-4000-8000-000000000002",
            "username": "analyst",
            "display_name": "Windows SOC / analyst",
            "role": "analyst",
            "is_active": True,
            "created_at": "2026-12-07T00:00:00Z",
            "password_changed_at": "2026-12-07T00:00:00Z",
            "last_login_at": None,
        },
    }


def test_capability_status_taxonomy():
    assert len(CAPABILITY_STATES) == 8
    # The isolated virtual lab is never a physical live (let alone verified) capability.
    assert infer_capability_status(detection_source="lab_live", shadow_mode=True) == "lab_research_shadow"
    assert infer_capability_status(detection_source="lab_live", model_reliability="verified_live") == "lab_research_shadow"
    assert infer_capability_status(detection_source="live", shadow_mode=True) == "live_research_shadow"
    assert infer_capability_status(detection_source="live", model_reliability="verified_live") == "verified_live"
    assert infer_capability_status(detection_source="offline_replay", model_reliability="offline_verified") == "offline_verified"
    assert infer_capability_status(detection_source="offline_replay", model_reliability="research_only") == "offline_research"
    assert infer_capability_status(detection_source="offline_replay", is_ids_signature=True) == "ids_signature"
    assert infer_capability_status(detection_source="demo") == "demo"
    assert infer_capability_status(detection_source="live", abstention_reason="INSUFFICIENT_BASELINE") == "unknown"

    evt = build_soc_event(
        event_id="ev-1",
        timestamp="2026-12-07T00:00:00Z",
        detection_source="live",
        detector_name="ddos-relative-window-v1",
        model_version="1.0",
        attack_type="unknown",
        score=None,
        threshold=3.1596,
        calibration_status="benign_q99_calibrated",
        traffic_summary={},
        evidence_ref={"id": "ev-1"},
        data_quality={},
        shadow_mode=True,
        abstention_reason="INSUFFICIENT_BASELINE",
    )
    assert evt["capabilityStatus"] == "unknown"


def test_ddos_shadow_evaluation_state_and_transitions():
    det = DdosShadowDetector(source="offline_replay", freeze_after_warmup=True)
    for i in range(MIN_WARMUP_WINDOWS):
        w = {"start_utc": 1700000000 + i * 5, "packets": 5, "packets_per_second": 1.0,
             "distinct_inbound_tuples": 2, "protocol_packets": {"TCP": 5}}
        evt = det.observe(w, evidence_input_sha256="a" * 64, force_benign_warmup=True)
        assert evt["score"] is None
        assert evt["abstentionReason"] == "INSUFFICIENT_BASELINE"

    mid = det.summary()
    assert mid["minWarmupWindows"] == 12
    assert mid["status"] == "NO_ATTACK_OBSERVED"
    assert mid["evaluationState"] == "ready_awaiting_evaluation"
    assert mid["evaluatedWindows"] == 0
    assert mid["alertsGenerated"] == 0
    assert mid["incidentsGenerated"] == 0
    assert [t["milestone"] for t in mid["transitions"]] == ["first_warmup", "baseline_ready"]

    # Feed 30 attack windows (exceeds 24-item recentObservations ring buffer)
    for i in range(30):
        w = {"start_utc": 1700000100 + i * 5, "packets": 5000 + i * 100, "packets_per_second": 1000.0 + i * 20,
             "distinct_inbound_tuples": 400, "protocol_packets": {"TCP": 5000 + i * 100}}
        det.observe(w, evidence_input_sha256="a" * 64)

    final = det.summary()
    assert final["status"] == "SHADOW_CANDIDATE_OBSERVED"
    assert final["evaluationState"] == "evaluated"
    assert final["evaluatedWindows"] == 30
    assert final["aboveThresholdCandidates"] == 30
    assert final["alertsGenerated"] == 0
    assert final["incidentsGenerated"] == 0
    assert len(final["recentObservations"]) == 24
    milestones = [t["milestone"] for t in final["transitions"]]
    assert milestones == ["first_warmup", "baseline_ready", "first_evaluated", "first_candidate", "peak_score"]
    assert final["transitions"][-1]["score"] == final["maxScore"]


def test_soc_engine_end_to_end_ids_to_incident_and_orbital(tmp_path):
    users = _make_users()
    admin, analyst = users["admin"], users["analyst"]
    store = LocalSocStore(tmp_path, Path(__file__).resolve().parent, users)

    # 1. Telemetry from real verified offline Suricata 8.0.8 + Zeek 9.0.1 runs
    health = store.telemetry_health()
    assert health["total_events"] >= 800
    assert health["mode"] == "local_windows_offline_ids"

    summary = store.telemetry_summary()
    assert summary["by_engine"]["suricata"] > 0
    assert summary["by_engine"]["zeek"] > 0
    assert summary["by_kind"]["ids_alert"] >= 1
    assert summary["runs_total"] >= 2

    page = store.telemetry_events({"engine": "suricata", "kind": "ids_alert", "limit": "10"})
    assert len(page["items"]) >= 1
    ev_detail = store.telemetry_event_detail(page["items"][0]["id"])
    assert ev_detail is not None
    assert ev_detail["source"]["engine"] == "suricata"
    assert len(ev_detail["source"]["record_sha256"]) == 64

    # 2. Detections across behavioral detectors + Suricata signature
    det_summary = store.detections_summary()
    assert det_summary["total"] >= 6
    assert det_summary["by_detector"]["port_scan"] >= 1
    assert det_summary["by_detector"]["ssh_bruteforce"] >= 1
    assert det_summary["by_detector"]["dns_tunneling"] >= 1
    sig_page = store.detections_signals({"limit": "25", "offset": "0"})
    assert sig_page["total"] == det_summary["total"]
    sig_detail = store.detection_signal_detail(sig_page["items"][0]["id"])
    assert sig_detail is not None and len(sig_detail["evidence"]) > 0

    # 3. Correlated incidents + full analyst lifecycle + optimistic locking + persistence
    inc_page = store.incidents_list({}, [], admin)
    assert inc_page["total"] >= 6
    inc_id = inc_page["items"][0]["id"]
    UUID(inc_id)
    detail = store.incident_detail(inc_id, analyst)
    assert detail["status"] == "new"
    assert detail["version"] == 1
    assert detail["allowed"]["assign"] == "claim"

    # Optimistic lock failure on stale version
    code, err = store.incident_assign(inc_id, {"expected_version": 99, "assignee_id": analyst["id"]}, analyst)
    assert code == 409 and err["error"] == "incident_conflict"

    # Analyst claims incident
    code, d2 = store.incident_assign(inc_id, {"expected_version": 1, "assignee_id": analyst["id"]}, analyst)
    assert code == 200 and d2["version"] == 2 and d2["assignee"]["id"] == analyst["id"]

    # Transition new -> investigating
    code, d3 = store.incident_transition(inc_id, {"expected_version": 2, "to_status": "investigating"}, analyst)
    assert code == 200 and d3["status"] == "investigating" and d3["version"] == 3

    # Cannot resolve without disposition
    code, err = store.incident_transition(inc_id, {"expected_version": 3, "to_status": "resolved", "reason": "done"}, analyst)
    assert code == 422 and err["error"] == "disposition_required"

    # Set disposition, then resolve
    code, d4 = store.incident_disposition(inc_id, {"expected_version": 3, "disposition": "true_positive", "reason": "verified lab fixture"}, analyst)
    assert code == 200 and d4["disposition"] == "true_positive" and d4["version"] == 4
    code, d5 = store.incident_transition(inc_id, {"expected_version": 4, "to_status": "resolved", "reason": "contained in lab"}, analyst)
    assert code == 200 and d5["status"] == "resolved" and d5["version"] == 5

    # Idempotent notes
    code, n1 = store.incident_add_note(inc_id, {"client_request_id": "req-1", "body": "Verified evidence chain."}, analyst)
    assert code == 200 and n1["created"] is True
    code, n2 = store.incident_add_note(inc_id, {"client_request_id": "req-1", "body": "Verified evidence chain."}, analyst)
    assert code == 200 and n2["created"] is False and n2["id"] == n1["id"]

    # Evidence chain & timeline
    ev_chain = store.incident_evidence(inc_id)
    assert ev_chain["chain"] == ["pcap", "sensor", "observation", "signal", "incident"]
    assert len(ev_chain["runs"]) >= 1 and len(ev_chain["sensors"]) >= 1 and len(ev_chain["signals"]) >= 1
    tl = store.incident_timeline(inc_id)
    assert any(e["kind"] == "note_added" for e in tl["entries"])

    # Persistence across restart
    reloaded = LocalSocStore(tmp_path, Path(__file__).resolve().parent, users)
    assert reloaded.incident_detail(inc_id, admin)["status"] == "resolved"
    assert reloaded.incident_detail(inc_id, admin)["version"] == 5

    # 4. Orbital visualization observations + referential integrity
    orb = store.visualization_observations({"limit": "500"})
    assert orb["geography"] == "unavailable"
    assert len(orb["observations"]) == 500
    assert len(orb["signals"]) > 0
    assert len(orb["incidents"]) > 0
    obs_ids = {o["id"] for o in orb["observations"]}
    sig_ids = {s["id"] for s in orb["signals"]}
    for o in orb["observations"]:
        UUID(o["id"])
        UUID(o["run_id"])
        UUID(o["sensor_id"])
        assert len(o["record_sha256"]) == 64
        if o["is_synthetic"]:
            assert o["src_class"] == "laboratory" and o["dst_class"] == "laboratory"
    for s in orb["signals"]:
        assert set(s["event_ids"]).issubset(obs_ids)
    for i in orb["incidents"]:
        assert set(i["signal_ids"]).issubset(sig_ids)

    # Filter Orbital by incident_id
    orb_inc = store.visualization_observations({"incident_id": inc_id, "limit": "500"})
    assert len(orb_inc["observations"]) > 0
    assert any(i["id"] == inc_id for i in orb_inc["incidents"])

    # 5. Sensors inventory + admin register/patch
    sensors = store.sensors_list(analyst)
    # Suricata 8.0.8, the recorded Zeek 9.0.1 reference and the separate, versioned Zeek 9.0.2 WSL sensor.
    assert [x["name"] for x in sensors["items"]] == ["offline-suricata-8.0.8", "offline-zeek-9.0.1",
                                                     "offline-zeek-9.0.2"]
    suri = store.sensor_get(SENSOR_SURICATA_ID, analyst)
    assert suri["mode"] == "offline_pcap" and suri["status"] == "inactive" and suri["observation_count"] > 0

    code, created = store.sensor_create({"name": "lab-sensor-01", "kind": "zeek", "mode": "remote"}, admin)
    assert code == 201 and created["status"] == "registered" and created["connection_state"] == "not_measured"
    code, patched = store.sensor_patch(created["id"], {"enabled": False, "expected_updated_at": created["updated_at"]}, admin)
    assert code == 200 and patched["status"] == "disabled"
    code, conflict = store.sensor_patch(created["id"], {"enabled": True, "expected_updated_at": "stale"}, admin)
    assert code == 409 and conflict["error"] == "sensor_changed"

    # 6. Audit trail
    audit = store.audit_list({"action": "incident", "limit": "50", "offset": "0"})
    assert audit["total"] >= 5


def test_extended_ddos_friday_replay_artifact_and_tamper_rejection(tmp_path):
    showcase_dir = tmp_path / "showcase"
    showcase_dir.mkdir()
    # Minimal valid portscan manifest for catalog()
    portscan_report = {
        "schema": showcase.SCHEMA,
        "live_eligible": False,
        "evaluation": {
            "research_artifact": {"sha256": showcase.PIN, "feature_order": list(showcase.FEATURES)},
            "test": {"confusion_matrix": [[365, 0], [16, 55]]},
        },
    }
    (showcase_dir / "portscan.json").write_text(json.dumps(portscan_report), encoding="utf-8")

    # Build a synthetic-timestamp extended window payload (12 warmup + 20 attack)
    def window(start, packets, tuples):
        return {"start_utc": start, "target": "target-1", "packets": packets, "packets_per_second": packets / 5,
                "monitored_destination_fraction": 1.0, "protocol_packets": {"TCP": packets},
                "incomplete_transport_headers": 0, "distinct_inbound_tuples": tuples,
                "visibly_distinct_sources": 1, "source_limit_hit": False, "flow_limit_hit": False}
    warmup = [window(1499452565 + i * 5, 4, 2) for i in range(12)]
    eval_wins = [window(1499453000 + i * 5, 6000, 450) for i in range(20)]
    payload_bytes = json.dumps({"warmupWindows": warmup, "evaluationWindows": eval_wins}).encode("utf-8")
    payload_sha = hashlib.sha256(payload_bytes).hexdigest()
    (showcase_dir / "ddos_friday_extended.json").write_bytes(payload_bytes)

    index = {
        "portscan": {"sha256": "0" * 64, "packets": 10, "captureMd5": "x"},
        "dos": {"sha256": "0" * 64, "packets": 10, "captureMd5": "x"},
        "ddos": {"sha256": "0" * 64, "packets": 10, "captureMd5": "x"},
        "ddos_friday_extended": {
            "sha256": payload_sha,
            "sourceArtifactSha256": "1" * 64,
            "warmupWindows": 12,
            "evaluationWindows": 20,
            "windowSeconds": 5,
            "name_tr": "CICIDS2017 Cuma DDoS Uzun Gölge Replay",
            "name_en": "CICIDS2017 Friday DDoS Extended Shadow Replay",
        },
    }
    (showcase_dir / "index.json").write_text(json.dumps(index), encoding="utf-8")

    res = showcase.replay("ddos_friday_extended", lambda _: None, root=tmp_path)
    assert res["source"] == "offline_replay"
    assert res["alerts"] == 0
    assert res["ddosShadow"]["warmupWindows"] == 12
    assert res["ddosShadow"]["minWarmupWindows"] == 12
    assert res["ddosShadow"]["evaluatedWindows"] == 20
    assert res["ddosShadow"]["aboveThresholdCandidates"] == 20
    assert res["ddosShadow"]["alertsGenerated"] == 0
    assert res["ddosShadow"]["incidentsGenerated"] == 0
    assert len(res["transitions"]) == 5

    # A lossy window (no protocol counts, legacy field names) is rejected, not silently scored.
    lossy = json.loads(payload_bytes)
    lossy["evaluationWindows"][0] = {"start_utc": 1499453000, "packets": 6000, "packets_per_second": 1200.0,
                                     "distinct_inbound_tuples": 450, "incomplete_headers": 0}
    lossy_bytes = json.dumps(lossy).encode("utf-8")
    (showcase_dir / "ddos_friday_extended.json").write_bytes(lossy_bytes)
    index["ddos_friday_extended"]["sha256"] = hashlib.sha256(lossy_bytes).hexdigest()
    (showcase_dir / "index.json").write_text(json.dumps(index), encoding="utf-8")
    with pytest.raises(ModelError, match="replay_manifest"):
        showcase.replay("ddos_friday_extended", lambda _: None, root=tmp_path)
    index["ddos_friday_extended"]["sha256"] = payload_sha
    (showcase_dir / "index.json").write_text(json.dumps(index), encoding="utf-8")

    # Tampered payload must fail integrity check
    (showcase_dir / "ddos_friday_extended.json").write_bytes(payload_bytes + b" ")
    with pytest.raises(ModelError, match="replay_capture_integrity"):
        showcase.replay("ddos_friday_extended", lambda _: None, root=tmp_path)


def test_http_server_soc_endpoints_rbac_csrf_and_workflows(tmp_path, monkeypatch):
    import http.client
    import threading
    import server as srv_mod

    # Bind to an ephemeral free port to avoid colliding with any running instance
    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    monkeypatch.setattr(srv_mod, "SHOW_RECORDED_RUNS", True)    # these workflows act on the recorded runs
    srv = srv_mod.LabServer(tmp_path)
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()

    def req(method, path, body=None, cookie=None, csrf=None, origin=srv_mod.WEB_ORIGIN):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        headers = {"Host": f"127.0.0.1:{port}"}
        if cookie:
            headers["Cookie"] = f"{srv_mod.COOKIE}={cookie}"
        if method in ("POST", "PATCH"):
            if origin is not None:
                headers["Origin"] = origin
            if csrf is not None:
                headers["X-CSRF-Token"] = csrf
        payload = b""
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"
            headers["Content-Length"] = str(len(payload))
        conn.request(method, path, body=payload, headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        set_cookie = resp.getheader("Set-Cookie") or ""
        conn.close()
        return resp.status, (json.loads(raw) if raw else None), set_cookie

    def extract_cookie(header):
        for part in header.split(";"):
            part = part.strip()
            if part.startswith(srv_mod.COOKIE + "="):
                return part.split("=", 1)[1]
        return None

    try:
        # Unauthenticated rejected
        st, _, _ = req("GET", "/api/v1/telemetry/summary")
        assert st == 401

        # Login admin & analyst
        st, admin_sess, sc = req("POST", "/api/v1/auth/login", {"username": "admin", "password": srv.credentials["admin"]})
        assert st == 200
        admin_cookie, admin_csrf = extract_cookie(sc), admin_sess["csrf_token"]

        st, an_sess, sc2 = req("POST", "/api/v1/auth/login", {"username": "analyst", "password": srv.credentials["analyst"]})
        assert st == 200
        an_cookie, an_csrf = extract_cookie(sc2), an_sess["csrf_token"]

        # Telemetry, Detections, Incidents, Orbital, Sensors, ML
        st, tel_sum, _ = req("GET", "/api/v1/telemetry/summary", cookie=an_cookie)
        assert st == 200 and tel_sum["total_events"] >= 800

        st, sigs, _ = req("GET", "/api/v1/detections/signals?limit=10&offset=0", cookie=an_cookie)
        assert st == 200 and sigs["total"] >= 6

        st, incs, _ = req("GET", "/api/v1/incidents?limit=10&offset=0", cookie=an_cookie)
        assert st == 200 and incs["total"] >= 6
        inc_id = incs["items"][0]["id"]

        # /ml page panels: drift must be an honest empty report, not a 404 load error
        st, drift, _ = req("GET", "/api/v1/ml/drift", cookie=an_cookie)
        assert st == 200 and drift == {"items": [], "overall": "insufficient_data"}
        # No indicator database in this edition: the answer says so and is not "0 indicators"
        st, intel, _ = req("GET", "/api/v1/intelligence/summary", cookie=an_cookie)
        assert (st, intel["error"]) == (404, "not_in_this_edition")
        st, ml_health, _ = req("GET", "/api/v1/ml/health", cookie=an_cookie)
        assert st == 200 and ml_health["operational_inference"] == "disabled"
        # The registry lists the verified research models with their held-out test accuracy, never as active
        st, models, _ = req("GET", "/api/v1/ml/models", cookie=an_cookie)
        assert st == 200 and isinstance(models["items"], list)
        for model in models["items"]:
            assert model["status"] == "experimental"
            assert not model["dataset_gates_passed"]
            assert model["research_only"] is True
            assert model["activated_at"] is None
            assert 0 < model["summary"]["roc_auc"] <= 1
            st, detail, _ = req("GET", f"/api/v1/ml/models/{model['id']}", cookie=an_cookie)
            assert st == 200 and "research_only" in detail["activation_blockers"]
            st, evals, _ = req("GET", f"/api/v1/ml/evaluations?model_id={model['id']}", cookie=an_cookie)
            assert st == 200 and [e["split"] for e in evals["items"]] == ["valid", "calib", "test", "test_novel"]
            assert all(e["model_id"] == model["id"] for e in evals["items"])
        st, _, _ = req("GET", "/api/v1/ml/models/not-a-model", cookie=an_cookie)
        assert st == 404
        assert ml_health["signals_from_ml"] == "not_implemented"
        # CTU-13 is blocked in the detector catalog: the limitations must not describe it as running
        for lang in ("en", "tr"):
            ctu = [line for line in ml_health["limitations"][lang] if "CTU-13" in line]
            assert len(ctu) == 1 and ("blocked" in ctu[0] or "engelli" in ctu[0])

        # CSRF & Origin checks on incident mutation
        st, _, _ = req("POST", f"/api/v1/incidents/{inc_id}/assign", {"expected_version": 1, "assignee_id": an_sess["user"]["id"]},
                       cookie=an_cookie, csrf="wrong-csrf")
        assert st == 403
        st, _, _ = req("POST", f"/api/v1/incidents/{inc_id}/assign", {"expected_version": 1, "assignee_id": an_sess["user"]["id"]},
                       cookie=an_cookie, csrf=an_csrf, origin="http://evil.example")
        assert st == 403

        # Analyst claims incident & adds note
        st, inc_d, _ = req("POST", f"/api/v1/incidents/{inc_id}/assign", {"expected_version": 1, "assignee_id": an_sess["user"]["id"]},
                           cookie=an_cookie, csrf=an_csrf)
        assert st == 200 and inc_d["version"] == 2
        st, note_r, _ = req("POST", f"/api/v1/incidents/{inc_id}/notes", {"client_request_id": "http-note-1", "body": "Checked via HTTP"},
                            cookie=an_cookie, csrf=an_csrf)
        assert st == 200 and note_r["created"] is True

        # Orbital observations
        st, orb, _ = req("GET", "/api/v1/visualization/observations?limit=500", cookie=an_cookie)
        assert st == 200 and orb["geography"] == "unavailable" and len(orb["observations"]) == 500

        # Analyst cannot access admin routes (RBAC)
        st, _, _ = req("GET", "/api/v1/admin/audit", cookie=an_cookie)
        assert st == 403
        st, _, _ = req("POST", "/api/v1/admin/sensors", {"name": "x-sensor", "kind": "zeek", "mode": "remote"},
                       cookie=an_cookie, csrf=an_csrf)
        assert st == 403

        # Admin registers and patches sensor, creates user, checks audit trail
        st, sen, _ = req("POST", "/api/v1/admin/sensors", {"name": "http-sensor-1", "kind": "zeek", "mode": "remote"},
                         cookie=admin_cookie, csrf=admin_csrf)
        assert st == 201
        st, sen2, _ = req("PATCH", f"/api/v1/admin/sensors/{sen['id']}", {"enabled": False, "expected_updated_at": sen["updated_at"]},
                          cookie=admin_cookie, csrf=admin_csrf)
        assert st == 200 and sen2["status"] == "disabled"

        st, new_u, _ = req("POST", "/api/v1/admin/users", {
            "username": "soc.tester", "display_name": "SOC Tester", "role": "analyst", "password": "StrongPassword!2026"
        }, cookie=admin_cookie, csrf=admin_csrf)
        assert st == 201 and new_u["username"] == "soc.tester"

        st, audit, _ = req("GET", "/api/v1/admin/audit?limit=50&offset=0", cookie=admin_cookie)
        assert st == 200 and audit["total"] >= 5
    finally:
        srv.shutdown()
        srv.server_close()
        srv.model_runtime.close()
        srv.capture.stop("test_done")



def test_the_screens_carry_no_recorded_demo_data_by_default(tmp_path, monkeypatch):
    """Owner decision (2026-12-14): a fresh profile shows no recorded reference runs, only its own data."""
    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    assert srv_mod.SHOW_RECORDED_RUNS is False
    srv = srv_mod.LabServer(tmp_path)
    try:
        assert srv.soc.runs == {} and srv.soc.events == [] and srv.soc.signals == []
        assert list(srv.soc.incidents_by_id) == []
    finally:
        srv.server_close()
        srv.model_runtime.close()
