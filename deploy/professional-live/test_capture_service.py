"""Phase 4C final integration: admin spool API, single capture lifecycle and the lab_live SOC path.

dumpcap is a mock Popen fed an in-memory DLT_NULL stream; Suricata and Zeek are their recorded outputs. No packet is
captured or sent, no PCAP leaves tmp_path and no engine, WSL or manage-bde starts (the root conftest refuses them).
"""

import functools
import json
import time
import uuid
from unittest.mock import patch

import capture_pipeline as cp
import capture_service as cs
import ids_engines as ie
import pytest
import soc_engine
from capture import LAB_ADAPTER_ID, Capture
from live_measurement import ConsentStore
from soc_engine import LocalSocStore
from test_capture_pipeline import ADMIN, BODY, ENCRYPTED
from test_ids_engines import READY, recorded_suricata, recorded_zeek
from test_single_capture import scenario
from test_soc_engine_and_api import _make_users
from test_virtual_lab import APP, LAB, USER, WIFI, _fake, body, null_pcap

NPCAP_PASS = {"state": "PASS", "reasons": [], "checks": [], "readOnly": True}
BLOCKED = lambda root: {"state": "BLOCKED", "reasons": ["protection_not_on"], "volume": "C:"}  # noqa: E731


def attest(profile, name, facts):
    now = time.time()
    (profile / name).write_text(json.dumps({"accepted_at": now - 10, "expires_at": now + 3600} | facts),
                                encoding="utf-8")


def accepted_lab(profile):
    attest(profile, cs.ISOLATION_FILE, {"routes_loopback_only": True, "lab_addresses_on_adapters": 0,
                                        "forwarding_interfaces": 0})
    attest(profile, cs.SOURCE_TESTS_FILE, {"source_separation": "PASS", "permissions": "PASS"})


@pytest.fixture
def switches_on(monkeypatch):
    monkeypatch.setattr(ie, "LAB_LIVE_PUBLISH_ENABLED", True)
    monkeypatch.setattr(soc_engine, "LAB_LIVE_RUNS_ENABLED", True)


class Rig:
    def __init__(self, tmp_path, *, gate=ENCRYPTED, zeek=recorded_zeek, analyze=None, disk_free=100 * 1024**3,
                 soc=None, npcap=NPCAP_PASS):
        self.profile = tmp_path / "profile"
        self.profile.mkdir(parents=True, exist_ok=True)
        self.capture = Capture(flow_features=True)
        self.capture.adapters = [LAB, WIFI]
        self.lab_consents = ConsentStore(self.profile / "capture-consents.json")
        self.spool_consents = cp.SpoolConsentStore(self.profile / "pcap-spool-consents.json")
        self.soc = soc or LocalSocStore(self.profile, APP, _make_users())
        self.analyze_calls = []
        engine = analyze or functools.partial(ie.analyze_offline, suricata=recorded_suricata, zeek=zeek,
                                              zeek_state=READY)

        def counted(*a, **kw):
            self.analyze_calls.append(kw.get("origin"))
            return engine(*a, **kw)

        self.svc = cs.SpoolService(self.profile, self.capture, self.lab_consents, self.spool_consents, self.soc,
                                   reserve=lambda mib: None, analyze=counted, encryption_gate=gate,
                                   disk_free=lambda p: disk_free, engine_health=lambda: {"engines": "stub"},
                                   npcap_gate=lambda: npcap)

    def tokens(self):
        lab = self.lab_consents.create(body(), USER, [LAB])[1]["token"]
        status, spool = self.svc.grant(BODY, ADMIN)
        assert status == 201
        return lab, spool["token"], spool["id"]

    def start(self, lab, spool, data=None, request_id=None):
        with patch("capture.discover", return_value=[LAB, WIFI]), patch("capture.subprocess.Popen") as spawn:
            _fake(spawn, data if data is not None else null_pcap(scenario(), snaplen=512))
            code, payload = self.svc.start({"interface": LAB_ADAPTER_ID, "consent": lab, "spoolConsent": spool,
                                            "requestId": request_id or str(uuid.uuid4())}, ADMIN)
            if self.capture.worker is not None:
                self.capture.worker.join(5)
        return code, payload, spawn

    def audit(self, action=None):
        return [a for a in self.soc.audit_entries if action is None or a["action"] == action]


def pcaps(root):
    return sorted(p.name for p in root.rglob("*.pcap")) if root.exists() else []


# ------------------------------------------------------------------ nothing starts on its own


def test_construction_starts_nothing_and_default_switches_refuse_before_any_token_is_spent(tmp_path):
    rig = Rig(tmp_path)
    accepted_lab(rig.profile)
    lab, spool, _ = rig.tokens()
    h = rig.svc.health()
    assert h["armed"] is False and h["autoStart"] is False and h["pipeline"]["state"] == "idle"
    assert h["publish"]["engineSwitch"] is False and h["publish"]["socSwitch"] is False
    code, payload, spawn = rig.start(lab, spool)
    assert code == 409 and payload["error"] == "lab_live_publish_blocked"
    assert {"lab_live_publish_disabled", "lab_live_runs_disabled"} <= set(payload["reasons"])
    assert spawn.call_count == 0 and rig.analyze_calls == []
    assert not (rig.profile / "pcap-spool").exists()                      # no session directory, no byte written
    assert [c["state"] for c in rig.spool_consents.list()] == ["active"]  # the refused start spent no token
    assert rig.lab_consents.list()[0]["sessionsUsed"] == 0
    denied = rig.audit("capture.spool_start")
    assert denied and denied[-1]["outcome"] == "denied" and spool not in json.dumps(rig.soc.audit_entries)


def test_encryption_isolation_and_physical_adapter_gates(tmp_path, switches_on):
    rig = Rig(tmp_path, gate=BLOCKED)
    accepted_lab(rig.profile)
    lab, spool, _ = rig.tokens()
    code, payload, spawn = rig.start(lab, spool)
    assert code == 409 and "disk_encryption_not_verified" in payload["reasons"] and spawn.call_count == 0
    assert pcaps(rig.profile) == []

    rig2 = Rig(tmp_path / "b")                                            # no isolation / source-test attestations
    lab, spool, _ = rig2.tokens()
    code, payload, _ = rig2.start(lab, spool)
    assert code == 409 and {"lab_isolation_not_verified", "source_and_permission_tests_not_passed"} <= set(
        payload["reasons"])

    accepted_lab(rig2.profile)
    code, payload = rig2.svc.start({"interface": WIFI["id"], "consent": lab, "spoolConsent": spool,
                                    "requestId": str(uuid.uuid4())}, ADMIN)
    assert (code, payload["error"]) == (409, "physical_capture_not_accepted")
    with pytest.raises(cp.PipelineError, match="origin_not_lab_live"):
        rig2.svc._analyze(tmp_path / "x.pcap", tmp_path, origin="live", classification="x")


def test_expired_attestation_counts_as_missing(tmp_path):
    path = tmp_path / "a.json"
    path.write_text(json.dumps({"accepted_at": 1, "expires_at": 2, "routes_loopback_only": True}), encoding="utf-8")
    assert cs.read_attestation(path, ("routes_loopback_only",)) is None
    path.write_text(json.dumps({"accepted_at": time.time() - 5, "expires_at": time.time() + 10 * 86400}),
                    encoding="utf-8")
    assert cs.read_attestation(path, ("routes_loopback_only",)) is None   # longer than 24 h is refused


# ------------------------------------------------------------------ full lifecycle


def test_one_capture_feeds_portscan_and_spool_then_lab_live_reaches_the_soc_once(tmp_path, switches_on):
    rig = Rig(tmp_path)
    accepted_lab(rig.profile)
    lab, spool, _ = rig.tokens()
    code, payload, spawn = rig.start(lab, spool)
    assert code == 200, payload
    assert spawn.call_count == 1                                          # one dumpcap
    assert rig.svc.armed is True and payload["session"]["origin"] == "lab_live"
    rig.svc.tick()                                                        # producer gone: seal, analyse, publish
    rig.svc.tick()                                                        # drained: finalize, disarm
    assert rig.analyze_calls == ["lab_live"]
    assert rig.svc.armed is False and rig.svc.pipeline.state == "finalized"
    assert pcaps(rig.profile / "pcap-spool") == []                        # raw chunk securely deleted
    lab_runs = [r for r in rig.soc.runs.values() if r["origin"] == "lab_live"]
    assert len(lab_runs) == 1
    events = [e for e in rig.soc.events if e["origin"] == "lab_live"]
    assert events and not any(e["is_synthetic"] for e in events)
    assert {s["origin"] for s in rig.soc.signals if set(s["run_ids"]) & {lab_runs[0]["id"]}} == {"lab_live"}
    manifest = json.loads(next(rig.svc.runs_dir.glob("*/manifest.json")).read_text(encoding="utf-8"))
    assert manifest["lab_live_publish"]["decision"]["allowed"] is True
    assert manifest["lab_live_publish"]["chunk_sha256"] == manifest["pcap"]["sha256"]
    ledger = cp.ledger_summary(rig.profile / "pcap-spool-ledger.jsonl")
    assert ledger["analysed"] == 1 and ledger["deleted"] == 1
    actions = [a["action"] for a in rig.audit()]
    for needed in ("capture.spool_consent", "capture.spool_start", "capture.spool_published", "capture.spool_finalize"):
        assert needed in actions
    # The same run reloaded adds nothing (deduplication by deterministic ids).
    again = rig.soc.add_run(next(rig.svc.runs_dir.iterdir()), allow_lab_live=True)
    assert again["duplicate"] is True and again["added_events"] == 0


def test_replayed_request_and_spent_tokens_are_refused(tmp_path, switches_on):
    rig = Rig(tmp_path)
    accepted_lab(rig.profile)
    lab, spool, _ = rig.tokens()
    rid = str(uuid.uuid4())
    assert rig.start(lab, spool, request_id=rid)[0] == 200
    rig.svc.tick()
    rig.svc.tick()
    code, payload, spawn = rig.start(lab, spool, request_id=rid)
    assert (code, payload["error"], spawn.call_count) == (409, "request_replayed", 0)
    code, payload, spawn = rig.start(lab, spool)                          # fresh id, spent single-use tokens
    assert code in (409, 422) and spawn.call_count == 0
    for bad in ({}, {"interface": LAB_ADAPTER_ID}, {"interface": 1, "consent": lab, "spoolConsent": spool,
                                                   "requestId": rid}):
        assert rig.svc.start(bad, ADMIN)[0] == 422


def test_disk_reserve_refuses_and_returns_the_capture_slot(tmp_path, switches_on):
    rig = Rig(tmp_path, disk_free=1024**3)
    accepted_lab(rig.profile)
    lab, spool, _ = rig.tokens()
    code, payload, spawn = rig.start(lab, spool)
    assert (code, payload["error"], spawn.call_count) == (409, "disk_reserve", 0)
    assert rig.lab_consents.list()[0]["sessionsUsed"] == 0
    assert pcaps(rig.profile) == []


def test_engine_partial_failure_publishes_suricata_and_keeps_the_chunk_bounded(tmp_path, switches_on):
    def failing_zeek(pcap, dest, state):
        raise RuntimeError("zeek_failed_in_test")

    rig = Rig(tmp_path, zeek=failing_zeek)
    accepted_lab(rig.profile)
    lab, spool, _ = rig.tokens()
    assert rig.start(lab, spool)[0] == 200
    rig.svc.tick()
    rig.svc.tick()
    partial = rig.audit("capture.spool_engine_partial")
    assert partial and partial[0]["details"]["failed"]["zeek"]["status"] == "failed"
    assert [r["zeek_status"] for r in rig.soc.runs.values() if r["origin"] == "lab_live"] == ["failed"]
    assert rig.svc.pipeline.state == "finalized" and rig.svc.armed is False
    assert len(pcaps(rig.profile / "pcap-spool")) == 1                    # retained until its retention expires


def test_soc_switch_is_an_independent_second_gate(tmp_path, switches_on, monkeypatch):
    rig = Rig(tmp_path)
    accepted_lab(rig.profile)
    lab, spool, _ = rig.tokens()
    assert rig.start(lab, spool)[0] == 200
    monkeypatch.setattr(soc_engine, "LAB_LIVE_RUNS_ENABLED", False)       # turned off while the session drains
    rig.svc.tick()
    assert rig.analyze_calls == []                                        # decision re-checked before each pass
    monkeypatch.setattr(soc_engine, "LAB_LIVE_RUNS_ENABLED", True)
    run = tmp_path / "x"
    run.mkdir()
    manifest = {"run_id": str(uuid.uuid4()), "origin": "lab_live", "classification": soc_engine.LAB_LIVE_CLASSIFICATION,
                "pcap": {"sha256": "a" * 64}, "engines": {"suricata": {"status": "succeeded", "version": "8.0.7"}}}
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match=r"publish_decision_missing.*evidence_hash_mismatch.*suricata_version"):
        rig.soc.add_run(run, allow_lab_live=True)
    with pytest.raises(ValueError, match="not an offline origin"):
        rig.soc.add_run(run)                                              # without the explicit lab_live path
    manifest["origin"] = "live"
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="not an offline origin"):
        rig.soc.add_run(run, allow_lab_live=True)                         # physical live: always refused


# ------------------------------------------------------------------ restart, shutdown, closed incidents


def test_restart_recovers_unarmed_and_never_analyses_on_its_own(tmp_path, switches_on):
    rig = Rig(tmp_path)
    accepted_lab(rig.profile)
    lab, spool, _ = rig.tokens()
    assert rig.start(lab, spool)[0] == 200
    rig.svc.pipeline.stop("simulated_crash")                              # the process died before analysing
    after = Rig(tmp_path, soc=rig.soc)                                    # restart on the same profile
    assert after.svc.recovered and after.svc.armed is False
    assert after.audit("capture.spool_recovered_unarmed")
    after.svc.tick()
    after.svc.tick()
    assert after.analyze_calls == [] and pcaps(after.profile / "pcap-spool")
    assert after.svc.finalize({"discardUnanalysed": "yes"}, ADMIN)[0] == 422
    code, result = after.svc.finalize({"discardUnanalysed": True}, ADMIN)
    assert code == 200 and result["discarded"] and pcaps(after.profile / "pcap-spool") == []
    ledger = [json.loads(x) for x in (after.profile / "pcap-spool-ledger.jsonl").read_text().splitlines()]
    assert any(e.get("reason") == "admin_discard_unanalysed" for e in ledger)


def test_shutdown_stops_and_seals_without_engines(tmp_path, switches_on):
    rig = Rig(tmp_path)
    accepted_lab(rig.profile)
    lab, spool, _ = rig.tokens()
    assert rig.start(lab, spool)[0] == 200
    rig.svc.shutdown()
    assert rig.analyze_calls == [] and rig.svc.armed is False and rig.svc.pipeline.state == "finalized"
    assert rig.svc.stop(ADMIN)[0] == 409                                  # nothing left to stop


def test_closed_incident_keeps_its_state_when_a_lab_live_run_arrives(tmp_path, switches_on):
    rig = Rig(tmp_path)
    inc = sorted(rig.soc.incidents_by_id.values(), key=lambda i: i["id"])[0]
    version = inc["version"]
    inc["status"], inc["closure_reason"] = "closed", "verified lab fixture"
    accepted_lab(rig.profile)
    lab, spool, _ = rig.tokens()
    assert rig.start(lab, spool)[0] == 200
    rig.svc.tick()
    rig.svc.tick()
    kept = rig.soc.incidents_by_id[inc["id"]]
    assert kept["status"] == "closed" and kept["closure_reason"] == "verified lab fixture"
    assert kept["version"] == version
    assert len(rig.soc.incidents_by_id) >= 1 and all(i["id"] for i in rig.soc.incidents_by_id.values())


# ------------------------------------------------------------------ HTTP: RBAC, CSRF, audit


def test_http_spool_routes_enforce_rbac_csrf_and_never_log_tokens(tmp_path, monkeypatch):
    import http.client
    import threading

    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    srv = srv_mod.LabServer(tmp_path)
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    srv.capture.adapters = [LAB]
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def req(method, path, payload=None, cookie=None, csrf=None):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        headers = {"Host": f"127.0.0.1:{port}"}
        if cookie:
            headers["Cookie"] = f"{srv_mod.COOKIE}={cookie}"
        if method == "POST":
            headers["Origin"] = srv_mod.WEB_ORIGIN
            if csrf:
                headers["X-CSRF-Token"] = csrf
        data = json.dumps(payload).encode() if payload is not None else b""
        if payload is not None:
            headers |= {"Content-Type": "application/json", "Content-Length": str(len(data))}
        conn.request(method, "/api/v1" + path, body=data, headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        cookie_out = resp.getheader("Set-Cookie") or ""
        conn.close()
        return resp.status, (json.loads(raw) if raw else None), cookie_out

    def login(role):
        st, sess, sc = req("POST", "/auth/login", {"username": role, "password": srv.credentials[role]})
        assert st == 200
        return sc.split(";")[0].split("=", 1)[1], sess["csrf_token"]

    try:
        a_cookie, a_csrf = login("admin")
        n_cookie, n_csrf = login("analyst")
        assert req("GET", "/windows/ids/spool/health")[0] == 401
        st, health, _ = req("GET", "/windows/ids/spool/health", cookie=n_cookie)
        assert st == 200 and health["armed"] is False and health["autoStart"] is False
        assert health["publish"]["decision"]["allowed"] is False and health["publish"]["physicalLive"] == "refused"
        assert req("GET", "/windows/ids/spool/consents", cookie=n_cookie)[0] == 403
        assert req("POST", "/windows/ids/spool/consents", BODY, cookie=n_cookie, csrf=n_csrf)[0] == 403
        assert req("POST", "/windows/ids/spool/start", {}, cookie=n_cookie, csrf=n_csrf)[0] == 403
        assert req("POST", "/windows/ids/spool/consents", BODY, cookie=a_cookie)[0] == 403          # no CSRF token
        assert req("POST", "/windows/ids/spool/consents", BODY, cookie=a_cookie, csrf="x" * 43)[0] == 403
        st, created, _ = req("POST", "/windows/ids/spool/consents", BODY, cookie=a_cookie, csrf=a_csrf)
        assert st == 201 and created["token"]
        st, listed, _ = req("GET", "/windows/ids/spool/consents", cookie=a_cookie)
        assert st == 200 and listed["items"][0]["state"] == "active" and "token" not in listed["items"][0]
        st, refused, _ = req("POST", "/windows/ids/spool/start",
                             {"interface": LAB_ADAPTER_ID, "consent": "x" * 43, "spoolConsent": created["token"],
                              "requestId": str(uuid.uuid4())}, cookie=a_cookie, csrf=a_csrf)
        assert st == 409 and refused["error"] == "lab_live_publish_blocked"
        assert req("POST", "/windows/ids/spool/stop", {}, cookie=a_cookie, csrf=a_csrf)[0] == 409
        st, _, _ = req("POST", f"/windows/ids/spool/consents/{created['id']}/revoke", {}, cookie=a_cookie, csrf=a_csrf)
        assert st == 200
        audit = json.dumps(srv.soc.audit_entries)
        assert created["token"] not in audit
        denied = [a for a in srv.soc.audit_entries if a["action"] == "capture.spool" and a["outcome"] == "denied"]
        assert len(denied) == 2
        assert {a["action"] for a in srv.soc.audit_entries} >= {"capture.spool_consent", "capture.spool_start",
                                                                 "capture.spool_consent_revoke"}
    finally:
        srv.shutdown()
        srv.server_close()
