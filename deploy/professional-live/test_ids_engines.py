"""Faz 4A: one contract for the real offline engines (native Suricata 8.0.8, WSL Zeek 9.0.2) and the SOC.

* ``test_health_*`` / ``test_policy_*`` use fakes; no engine, WSL distribution or Docker is started.
* ``test_recorded_*`` publish the RECORDED real outputs (native Suricata EVE from Faz 2B, Zeek 9.0.2 logs from
  Faz 3C) through the unified workflow and the SOC store. Their manifests say ``recorded`` so they are never
  presented as a new engine run.
* ``test_real_engines_*`` run both installed engines; they need ``AGNOBET_REAL_ENGINES=1`` (they start WSL).
"""

import json
import os
import shutil
from pathlib import Path

import ids_engines as ie
import native_suricata as ns
import pytest
import soc_engine
from soc_engine import (
    LIVE_ORIGINS,
    SENSOR_SURICATA_ID,
    SENSOR_ZEEK_902_ID,
    SENSOR_ZEEK_ID,
    LocalSocStore,
)
from test_soc_engine_and_api import _make_users

EVIDENCE = soc_engine.REPO_ROOT / "docs" / "evidence"
SURICATA_EVE = EVIDENCE / "suricata-windows-phase2b" / "run" / "eve.json"
ZEEK_902_LOGS = EVIDENCE / "zeek-phase3c" / "zeek-9.0.2-logs"
READY = {"state": "ready", "reason": None}


def _pcap(tmp_path):
    from agnobet_ingest.fixture import write_fixture

    return write_fixture(tmp_path / "in" / ie.FIXTURE_NAME)


def recorded_suricata(pcap, runs_dir, *, origin, classification, display_name=None):
    """Recorded native Suricata 8.0.8 output (Faz 2B) in the layout native_suricata.analyze publishes."""
    import uuid

    run_dir = Path(runs_dir) / uuid.uuid4().hex
    (run_dir / "suricata").mkdir(parents=True)
    shutil.copyfile(SURICATA_EVE, run_dir / "suricata" / "eve.json")
    manifest = {"run_id": str(uuid.UUID(run_dir.name)), "status": "published", "classification": classification,
                "origin": origin, "pcap": {"display_name": display_name or Path(pcap).name,
                                           "sha256": ns._sha256(pcap), "format": "pcap"},
                "started_at": "2026-12-09T19:43:30Z", "analyzed_at": "2026-12-09T19:43:37Z",
                "engines": {"suricata": {"version": "8.0.8", "status": "succeeded", "platform": "windows-native",
                                         "recorded": "docs/evidence/suricata-windows-phase2b"},
                            "zeek": {"version": None, "status": "not_run"}}}
    (run_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return run_dir


def recorded_zeek(pcap, dest, state):
    """Recorded real Zeek 9.0.2 WSL output (Faz 3C)."""
    dest.mkdir(parents=True)
    files = {}
    for log in sorted(ZEEK_902_LOGS.glob("*.log")):
        shutil.copyfile(log, dest / log.name)
        files[log.name] = sum(1 for line in log.read_bytes().splitlines() if line.strip())
    return {"version": "9.0.2", "status": "succeeded", "exit_code": 0, "log_files": files, "error_code": None,
            "platform": "wsl2-linux", "recorded": "docs/evidence/zeek-phase3c"}


def _no_engine(*a, **k):
    raise AssertionError("no engine may start in this test")


# ------------------------------------------------------------------ health (read-only, never raises)


def test_health_suricata_missing_is_unavailable_not_a_crash(tmp_path):
    h = ie.suricata_health(exe=tmp_path / "missing.exe")
    assert (h["state"], h["reason"]) == ("unavailable", "suricata_not_installed")
    assert h["live"] == "blocked" and h["limits"]["memory_mib"] == 512


def test_health_suricata_unpinned_binary_is_blocked(tmp_path):
    fake = tmp_path / "suricata.exe"
    fake.write_bytes(b"MZ not the pinned engine")
    h = ie.suricata_health(exe=fake)
    assert (h["state"], h["reason"], h["binary_verified"]) == ("blocked", "suricata_binary_unverified", False)


def test_health_suricata_missing_profile_is_unavailable(tmp_path, monkeypatch):
    fake = tmp_path / "suricata.exe"
    fake.write_bytes(b"x")
    monkeypatch.setattr(ns, "EXPECTED_EXE_SHA256", ns._sha256(fake))
    ie._exe_cache.clear()
    h = ie.suricata_health(exe=fake, profile_dir=tmp_path / "no-profile")
    assert (h["state"], h["reason"]) == ("unavailable", "suricata_config_missing")


def test_health_zeek_states_without_starting_wsl(monkeypatch):
    monkeypatch.setattr(ie.wz, "_wsl", _no_engine)
    monkeypatch.setattr(ie.wz, "terminate", _no_engine)
    monkeypatch.setattr(ie.wz, "installed", lambda: None)
    assert ie.zeek_health()["reason"] == "zeek_wsl_not_installed"
    monkeypatch.setattr(ie.wz, "installed", lambda: {"guid": "x"})
    monkeypatch.setattr(ie.wz, "docker_desktop_running", lambda: True)
    h = ie.zeek_health()
    assert (h["state"], h["reason"]) == ("blocked", "docker_desktop_running")
    monkeypatch.setattr(ie.wz, "docker_desktop_running", lambda: False)
    h = ie.zeek_health()
    assert h["state"] == "ready" and h["image_manifest_digest"] == ie.wz.IMAGE_MANIFEST
    assert h["isolation"]["network"] == "empty_namespace" and h["limits"]["memory_mib"] == 512


def test_health_document_states_no_auto_install_or_start(monkeypatch):
    monkeypatch.setattr(ie, "zeek_health", lambda: {"state": "unavailable", "reason": "zeek_wsl_not_installed"})
    doc = ie.health()
    assert doc["auto_install"] is False and doc["auto_start"] is False
    assert doc["live_capture"] == "requires_separate_consent"
    assert set(doc["engines"]) == {"suricata", "zeek"}


# ------------------------------------------------------------------ unified workflow policy


@pytest.mark.parametrize("origin", sorted(set(LIVE_ORIGINS) | {"external_feed"}))
def test_policy_refuses_live_origins(tmp_path, origin):
    with pytest.raises(ValueError, match="not offline"):
        ie.analyze_offline(tmp_path / "x.pcap", tmp_path / "runs", origin=origin, classification="lab_fixture",
                           suricata=_no_engine, zeek=_no_engine, zeek_state=READY)


def test_policy_zeek_unavailable_publishes_suricata_with_the_real_zeek_reason(tmp_path):
    out = ie.analyze_offline(_pcap(tmp_path), tmp_path / "runs", origin="lab_simulation", classification="lab_fixture",
                             suricata=recorded_suricata, zeek=_no_engine,
                             zeek_state={"state": "unavailable", "reason": "zeek_wsl_not_installed"})
    m = json.loads((out["run_dir"] / "manifest.json").read_text(encoding="utf-8"))
    assert m["engines"]["zeek"] == {"version": None, "status": "not_run", "error_code": "zeek_wsl_not_installed",
                                    "platform": "wsl2-linux"}
    assert not (out["run_dir"] / "zeek").exists()


def test_policy_zeek_failure_is_recorded_and_suricata_still_publishes(tmp_path):
    def failing(pcap, dest, state):
        dest.mkdir(parents=True)
        (dest / "conn.log").write_text("{}\n")
        raise ie.wz.WslZeekError("insufficient_memory", "test")

    out = ie.analyze_offline(_pcap(tmp_path), tmp_path / "runs", origin="lab_simulation", classification="lab_fixture",
                             suricata=recorded_suricata, zeek=failing, zeek_state=READY)
    m = json.loads((out["run_dir"] / "manifest.json").read_text(encoding="utf-8"))
    assert (m["engines"]["zeek"]["status"], m["engines"]["zeek"]["error_code"]) == ("failed", "insufficient_memory")
    assert not (out["run_dir"] / "zeek").exists()          # partial Zeek output is never published


def test_policy_require_zeek_publishes_nothing_on_failure(tmp_path):
    with pytest.raises(ns.NativeSuricataError):
        ie.analyze_offline(_pcap(tmp_path), tmp_path / "runs", origin="lab_simulation", classification="lab_fixture",
                           require_zeek=True, suricata=_no_engine, zeek=_no_engine,
                           zeek_state={"state": "blocked", "reason": "docker_desktop_running"})
    assert list((tmp_path / "runs").iterdir()) == []


def test_policy_suricata_failure_publishes_nothing(tmp_path):
    def broken(*a, **k):
        raise ns.NativeSuricataError("suricata_not_installed")

    with pytest.raises(ns.NativeSuricataError):
        ie.analyze_offline(_pcap(tmp_path), tmp_path / "runs", origin="lab_simulation", classification="lab_fixture",
                           suricata=broken, zeek=recorded_zeek, zeek_state=READY)
    assert list((tmp_path / "runs").iterdir()) == []


def test_policy_same_pcap_is_not_analysed_twice(tmp_path):
    pcap = _pcap(tmp_path)
    args = dict(origin="lab_simulation", classification="lab_fixture", suricata=recorded_suricata,
                zeek=recorded_zeek, zeek_state=READY)
    first = ie.analyze_offline(pcap, tmp_path / "runs", **args)
    second = ie.analyze_offline(pcap, tmp_path / "runs", **args | {"suricata": _no_engine, "zeek": _no_engine})
    assert second["duplicate"] is True and second["run_id"] == first["run_id"]
    assert len(list((tmp_path / "runs").iterdir())) == 1


def test_policy_suricata_only_run_does_not_hide_a_later_zeek_run(tmp_path):
    pcap = _pcap(tmp_path)
    ie.analyze_offline(pcap, tmp_path / "runs", origin="lab_simulation", classification="lab_fixture",
                       suricata=recorded_suricata, zeek=_no_engine,
                       zeek_state={"state": "unavailable", "reason": "zeek_wsl_not_installed"})
    later = ie.analyze_offline(pcap, tmp_path / "runs", origin="lab_simulation", classification="lab_fixture",
                               suricata=recorded_suricata, zeek=recorded_zeek, zeek_state=READY)
    assert later["duplicate"] is False and later["engines"]["zeek"]["status"] == "succeeded"


def test_policy_one_analysis_at_a_time(tmp_path):
    assert ie._lock.acquire(blocking=False)
    try:
        with pytest.raises(ns.NativeSuricataError) as err:
            ie.analyze_offline(_pcap(tmp_path), tmp_path / "runs", origin="lab_simulation",
                               classification="lab_fixture", suricata=_no_engine, zeek=_no_engine, zeek_state=READY)
        assert err.value.code == "engine_busy"
    finally:
        ie._lock.release()


def test_policy_fixture_is_checked_against_its_pin(tmp_path):
    assert ns._sha256(ie.fixture_pcap(tmp_path)) == ie.FIXTURE_SHA256


# ------------------------------------------------------------------ recorded real outputs through the SOC


def _unified_store(tmp_path):
    profile = tmp_path / "profile"
    store = LocalSocStore(profile, tmp_path / "root", _make_users())
    out = ie.analyze_offline(_pcap(tmp_path), store.engine_runs_dir, origin="lab_simulation",
                             classification="lab_fixture", display_name=ie.FIXTURE_NAME,
                             suricata=recorded_suricata, zeek=recorded_zeek, zeek_state=READY)
    return store, out


def test_recorded_unified_run_counts_records_signals_and_incidents_separately(tmp_path):
    store, out = _unified_store(tmp_path)
    before_902 = store.sensor_get(SENSOR_ZEEK_902_ID, {"role": "admin"})
    assert before_902["engine_version"] is None and before_902["status"] == "registered"
    loaded = store.add_run(out["run_dir"])
    assert loaded["added_events"] == 24 and loaded["duplicate"] is False

    summary = next(r for r in store.unified_summary()["runs"] if r["run_id"] == out["run_id"])
    assert summary["records"] == {"total": 24, "suricata": 13, "zeek": 11}
    assert summary["shared_flows"] == 6 and summary["flows"] == {"suricata": 6, "zeek": 6}
    assert summary["duplicate_event_ids"] == 0 and summary["live_origin_records"] == 0
    assert summary["engines"]["zeek"] == {"version": "9.0.2", "status": "succeeded", "platform": "wsl2-linux",
                                          "error_code": None}
    # 24 records are telemetry, not 24 alerts or incidents.
    assert summary["suricata_ids_alert_records"] < summary["records"]["total"]
    assert 0 < summary["signals"]["total"] < 24 and 0 < summary["incidents"] < 24
    assert summary["evidence_chains_complete"] == summary["incidents"]


def test_recorded_unified_run_uses_the_versioned_zeek_sensor_and_keeps_9_0_1(tmp_path):
    store, out = _unified_store(tmp_path)
    store.add_run(out["run_dir"])
    run_events = [e for e in store.events if e["run_id"] == out["run_id"]]
    assert {e["provenance"]["sensor_id"] for e in run_events if e["engine"] == "zeek"} == {SENSOR_ZEEK_902_ID}
    assert {e["provenance"]["sensor_id"] for e in run_events if e["engine"] == "suricata"} == {SENSOR_SURICATA_ID}
    admin = {"role": "admin"}
    s902 = store.sensor_get(SENSOR_ZEEK_902_ID, admin)
    assert s902["engine_version"] == "9.0.2" and s902["observation_count"] == 11
    assert s902["last_run"]["run_id"] == out["run_id"] and s902["last_run"]["status"] == "succeeded"
    s901 = store.sensor_get(SENSOR_ZEEK_ID, admin)
    assert s901["engine_version"] == "9.0.1" and s901["status_reason"] == "recorded_reference_engine"
    assert all(e["provenance"]["sensor_id"] == SENSOR_ZEEK_ID for e in store.events
               if e["engine"] == "zeek" and e["run_id"] != out["run_id"])


def test_recorded_unified_run_is_not_loaded_twice(tmp_path):
    store, out = _unified_store(tmp_path)
    store.add_run(out["run_dir"])
    total = len(store.events)
    again = store.add_run(out["run_dir"])
    assert again == {"run_id": out["run_id"], "added_events": 0, "duplicate": True} and len(store.events) == total
    # A restart loads the published run from the profile once.
    reloaded = LocalSocStore(tmp_path / "profile", tmp_path / "root", _make_users())
    assert sum(1 for e in reloaded.events if e["run_id"] == out["run_id"]) == 24


def test_recorded_unified_evidence_links_both_engines(tmp_path):
    store, out = _unified_store(tmp_path)
    store.add_run(out["run_dir"])
    sig_ids = {s["id"] for s in store.signals if out["run_id"] in s.get("run_ids", [])}
    inc = next(i for i in store.incidents_by_id.values() if sig_ids & {m["id"] for m in i["signals"]})
    ev = store.incident_evidence(inc["id"])
    assert ev["chain"] == ["pcap", "sensor", "observation", "signal", "incident"]
    run = next(r for r in ev["runs"] if r["id"] == out["run_id"])
    assert (run["suricata_platform"], run["zeek_platform"], run["zeek_version"]) == ("windows-native", "wsl2-linux",
                                                                                     "9.0.2")
    assert run["pcap_sha256"] == ie.FIXTURE_SHA256
    observed = {(o.get("community_id"), o["engine"]) for s in ev["signals"] for o in s["observations"]}
    assert ev["cross_engine_flows"]                                       # the other engine's view of the flow
    for c in ev["cross_engine_flows"]:
        assert any(cid == c["community_id"] and eng != c["engine"] for cid, eng in observed)
    run_ids = {r["id"] for r in ev["runs"]}
    assert all(len(c["record_sha256"]) == 64 and c["run_id"] in run_ids for c in ev["cross_engine_flows"])
    assert any(c["run_id"] == out["run_id"] and c["sensor_id"] in (SENSOR_ZEEK_902_ID, SENSOR_SURICATA_ID)
               for c in ev["cross_engine_flows"])


def test_recorded_unified_orbital_links_shared_flows(tmp_path):
    store, out = _unified_store(tmp_path)
    store.add_run(out["run_dir"])
    # The fixture's packets carry 15 Jan 2026 timestamps; the larger e2e run would otherwise fill the page.
    orb = store.visualization_observations({"limit": "500", "since": "2026-01-15T00:00:00Z",
                                            "until": "2026-01-15T23:59:59Z"})
    links = [link for link in orb["flow_links"] if link["run_id"] == out["run_id"]]
    assert len(links) == 6 and all(link["engines"] == ["suricata", "zeek"] for link in links)


def test_recorded_zeek_failure_marks_the_902_sensor_without_inventing_a_version(tmp_path):
    store = LocalSocStore(tmp_path / "profile", tmp_path / "root", _make_users())

    def failing(pcap, dest, state):
        raise ie.wz.WslZeekError("zeek_oom_killed")

    out = ie.analyze_offline(_pcap(tmp_path), store.engine_runs_dir, origin="lab_simulation",
                             classification="lab_fixture", suricata=recorded_suricata, zeek=failing, zeek_state=READY)
    store.add_run(out["run_dir"])
    s902 = store.sensor_get(SENSOR_ZEEK_902_ID, {"role": "admin"})
    assert (s902["status"], s902["status_reason"], s902["engine_version"]) == \
        ("error", "last_analysis_engine_failed", None)
    assert s902["last_run"]["error_code"] == "zeek_oom_killed"


# ------------------------------------------------------------------ real engines (explicit opt-in)

real = pytest.mark.real_engine  # runs only via run_real_engine_tests.py (scoped consent + isolation gates)


@real
def test_real_engines_unified_fixture(tmp_path):
    health = ie.health()["engines"]
    if health["suricata"]["state"] != "ready" or health["zeek"]["state"] != "ready":
        pytest.skip(f"engines not ready: {health['suricata']['reason']}, {health['zeek']['reason']}")
    store = LocalSocStore(tmp_path / "profile", tmp_path / "root", _make_users())
    out = ie.analyze_offline(ie.fixture_pcap(tmp_path), store.engine_runs_dir, origin="lab_simulation",
                             classification="lab_fixture", display_name=ie.FIXTURE_NAME, require_zeek=True,
                             state_dir=tmp_path)
    store.add_run(out["run_dir"])
    summary = next(r for r in store.unified_summary()["runs"] if r["run_id"] == out["run_id"])
    assert summary["records"] == {"total": 24, "suricata": 13, "zeek": 11} and summary["shared_flows"] == 6


# ------------------------------------------------------------------ HTTP contract (recorded engines)


def test_http_engine_routes_rbac_audit_dedup_and_counters(tmp_path, monkeypatch):
    import functools
    import http.client
    import threading

    import server as srv_mod

    (tmp_path / "app").mkdir()
    monkeypatch.setattr(srv_mod, "ROOT", tmp_path / "app")
    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    monkeypatch.setattr(ie, "zeek_health", lambda: READY | {"engine": "zeek"})
    monkeypatch.setattr(ie, "analyze_offline", functools.partial(
        ie.analyze_offline, suricata=recorded_suricata, zeek=recorded_zeek, zeek_state=READY))
    profile = tmp_path / "profile"
    profile.mkdir()
    srv = srv_mod.LabServer(profile)
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()

    def req(method, path, body=None, cookie=None, csrf=None):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        headers = {"Host": f"127.0.0.1:{port}"}
        if cookie:
            headers["Cookie"] = f"{srv_mod.COOKIE}={cookie}"
        if method == "POST":
            headers["Origin"] = srv_mod.WEB_ORIGIN
            if csrf:
                headers["X-CSRF-Token"] = csrf
        payload = json.dumps(body).encode() if body is not None else b""
        if body is not None:
            headers |= {"Content-Type": "application/json", "Content-Length": str(len(payload))}
        conn.request(method, path, body=payload, headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        cookie_header = resp.getheader("Set-Cookie") or ""
        conn.close()
        return resp.status, (json.loads(raw) if raw else None), cookie_header

    def login(role):
        st, sess, set_cookie = req("POST", "/api/v1/auth/login", {"username": role, "password": srv.credentials[role]})
        assert st == 200
        cookie = next(p.split("=", 1)[1] for p in set_cookie.split(";") if p.strip().startswith(srv_mod.COOKIE + "="))
        return cookie, sess["csrf_token"]

    base = "/api/v1/windows/ids"
    try:
        assert req("GET", base + "/engines")[0] == 401
        admin, admin_csrf = login("admin")
        analyst, analyst_csrf = login("analyst")
        st, engines, _ = req("GET", base + "/engines", cookie=analyst)
        assert st == 200 and set(engines["engines"]) == {"suricata", "zeek"} and engines["auto_start"] is False
        assert {s["name"] for s in engines["sensors"]} >= {"offline-zeek-9.0.1", "offline-zeek-9.0.2"}
        assert req("POST", base + "/engines/analyze", {"case": "lab_fixture"}, analyst, analyst_csrf)[0] == 403
        assert req("POST", base + "/engines/analyze", {"case": "../x"}, admin, admin_csrf)[0] == 422
        assert req("POST", base + "/engines/analyze", {"case": "lab_fixture", "x": 1}, admin, admin_csrf)[0] == 422
        st, first, _ = req("POST", base + "/engines/analyze", {"case": "lab_fixture"}, admin, admin_csrf)
        assert st == 200 and first["duplicate"] is False and first["added_events"] == 24
        assert first["origin"] == "lab_simulation" and first["liveCounted"] is False
        st, second, _ = req("POST", base + "/engines/analyze", {"case": "lab_fixture"}, admin, admin_csrf)
        assert st == 200 and second["duplicate"] is True and second["run_id"] == first["run_id"]
        st, unified, _ = req("GET", base + "/unified", cookie=analyst)
        run = next(r for r in unified["runs"] if r["run_id"] == first["run_id"])
        assert run["records"] == {"total": 24, "suricata": 13, "zeek": 11} and run["shared_flows"] == 6
        assert unified["audit"]["engine_analyses"] == 2
        assert req("GET", base + "/spool")[0] == 401
        st, spool, _ = req("GET", base + "/spool", cookie=analyst)
        assert st == 200 and spool["producer"]["state"] == "idle"  # Phase 4C: the real pipeline, not started
        assert spool["raw_pcap_consent"] == {"granted": False, "active": 0}
        assert spool["privacy"]["raw_pcap_persistent"] is False and spool["live_capture"] == "requires_separate_consent"
        assert spool["ledger"]["sealed"] == 0 and spool["ledger"]["last_chunk"] is None
        # Phase 4C: the admin spool routes exist; a malformed body grants nothing and starts nothing.
        assert req("POST", base + "/spool", {"x": 1}, admin, admin_csrf)[0] in (404, 405)
        for path in ("/spool/start", "/spool/consents"):
            assert req("POST", base + path, {"x": 1}, admin, admin_csrf)[0] == 422
        st, spool, _ = req("GET", base + "/spool", cookie=analyst)
        assert spool["raw_pcap_consent"] == {"granted": False, "active": 0} and spool["producer"]["state"] == "idle"
        sensors = req("GET", "/api/v1/sensors", cookie=analyst)[1]["items"]
        s902 = next(s for s in sensors if s["name"] == "offline-zeek-9.0.2")
        assert s902["engine_version"] == "9.0.2" and s902["observation_count"] == 11
        events = req("GET", "/api/v1/telemetry/events?engine=zeek&limit=200", cookie=analyst)[1]
        assert all(e["engine"] == "zeek" for e in events["items"])
    finally:
        srv.shutdown()
        srv.server_close()


# ------------------------------------------------------------------ Phase 4C: Zeek completion in place


def test_analyze_offline_completes_a_suricata_only_run_instead_of_publishing_suricata_twice(tmp_path):
    pcap = _pcap(tmp_path)
    runs = tmp_path / "runs"
    calls = []

    def suri(*a, **k):
        calls.append(1)
        return recorded_suricata(*a, **k)

    blocked = {"state": "blocked", "reason": "docker_desktop_running"}
    first = ie.analyze_offline(pcap, runs, origin="lab_simulation", classification="lab_fixture",
                               suricata=suri, zeek=recorded_zeek, zeek_state=blocked, state_dir=tmp_path)
    assert first["engines"]["zeek"]["status"] == "not_run"
    second = ie.analyze_offline(pcap, runs, origin="lab_simulation", classification="lab_fixture",
                                suricata=suri, zeek=recorded_zeek, zeek_state=READY, state_dir=tmp_path)
    assert second["completed"] == "zeek" and second["run_id"] == first["run_id"] and not second["duplicate"]
    assert len(calls) == 1 and len(list(runs.iterdir())) == 1
    third = ie.analyze_offline(pcap, runs, origin="lab_simulation", classification="lab_fixture",
                               suricata=suri, zeek=recorded_zeek, zeek_state=READY, state_dir=tmp_path)
    assert third["duplicate"] and len(calls) == 1


def test_complete_zeek_refuses_other_bytes_live_origins_and_unready_zeek(tmp_path):
    pcap = _pcap(tmp_path)
    runs = tmp_path / "runs"
    blocked = {"state": "blocked", "reason": "docker_desktop_running"}
    res = ie.analyze_offline(pcap, runs, origin="lab_simulation", classification="lab_fixture",
                             suricata=recorded_suricata, zeek=recorded_zeek, zeek_state=blocked, state_dir=tmp_path)
    run_dir = Path(res["run_dir"])
    with pytest.raises(ie.ns.NativeSuricataError, match="docker_desktop_running"):
        ie.complete_zeek(pcap, run_dir, zeek=_no_engine, zeek_state=blocked)
    other = tmp_path / "other.pcap"
    other.write_bytes(pcap.read_bytes()[:-1] + b"\x01")
    with pytest.raises(ie.ns.NativeSuricataError, match="pcap_hash_mismatch"):
        ie.complete_zeek(other, run_dir, zeek=_no_engine, zeek_state=READY)
    m = json.loads((run_dir / "manifest.json").read_text())
    (run_dir / "manifest.json").write_text(json.dumps(m | {"origin": "lab_live"}))
    with pytest.raises(ValueError, match="not offline"):
        ie.complete_zeek(pcap, run_dir, zeek=_no_engine, zeek_state=READY)
