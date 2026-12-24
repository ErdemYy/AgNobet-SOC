"""Demo Studio: scenario status from evidence, PCAP validation, origin, encryption gate, fallback and the HTTP
contract. Engines are the recorded Suricata/Zeek outputs; no engine, WSL, Docker or dumpcap starts."""

import functools
import hashlib
import json
import struct
import sys
import uuid
from pathlib import Path

import demo_studio as ds
import ids_engines as ie
import live_ids as li
import pytest
from soc_engine import LocalSocStore
from test_ids_engines import READY, recorded_suricata, recorded_zeek
from test_soc_engine_and_api import _make_users
from test_virtual_lab import APP, null_pcap

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps" / "ingest" / "src"))
from agnobet_ingest.fixture import write_fixture  # noqa: E402  (deterministic, tracked generator)

PASS = {"state": "PASS"}
BLOCKED = {"state": "BLOCKED", "reasons": ["protection_not_on"]}
ENGINES_READY = {"engines": {"suricata": {"state": "ready"}, "zeek": {"state": "ready"}}}
ALL_REASONS = ["lab_live_publish_disabled", "disk_encryption_not_verified", "lab_isolation_not_verified",
               "source_and_permission_tests_not_passed", "lab_live_runs_disabled"]


class FakeSpool:
    def __init__(self, reasons=ALL_REASONS, enc="BLOCKED", switches=False):
        self.reasons, self.enc, self.switches = reasons, enc, switches

    def health(self):
        return {"armed": False, "pipeline": {"state": "idle"}, "encryption": {"state": self.enc, "reasons": []},
                "publish": {"decision": {"allowed": not self.reasons, "reasons": self.reasons},
                            "engineSwitch": self.switches, "socSwitch": self.switches}}

    def encryption(self, probe):
        raise AssertionError("tests pass an explicit encryption gate")


def fixture_bytes(tmp_path):
    return write_fixture(tmp_path / "fx" / "f.pcap").read_bytes()


def studio(tmp_path, *, soc=None, gate=BLOCKED, analyze=None, spool=None, reserve=lambda mib: None, roots=None,
           engines=ENGINES_READY):
    soc = soc or LocalSocStore(tmp_path / "profile", APP, _make_users())
    calls = []
    engine = analyze or functools.partial(ie.analyze_offline, suricata=recorded_suricata, zeek=recorded_zeek,
                                          zeek_state=READY)

    def counted(*a, **kw):
        calls.append(kw)
        return engine(*a, **kw)

    d = ds.DemoStudio(tmp_path / "profile", soc, spool or FakeSpool(), reserve=reserve,
                      engines_health=lambda: engines, encryption_gate=lambda: gate, analyze=counted,
                      roots=roots or {"app": tmp_path / "app", "repo": tmp_path / "repo"},
                      adapters=lambda: [])
    d.calls = calls
    return d


@pytest.fixture
def fixture_root(tmp_path):
    """A copy of the lab fixture where the catalogue looks for it."""
    root = tmp_path / "app"
    (root / "fixtures").mkdir(parents=True)
    (root / "fixtures" / "agnobet-lab-fixture.pcap").write_bytes(fixture_bytes(tmp_path))
    return {"app": root, "repo": tmp_path / "repo"}


# ------------------------------------------------------------------ PCAP validation


def pcapng(packets=2):
    shb_body = struct.pack("<IHHq", 0x1A2B3C4D, 1, 0, -1)
    shb = struct.pack("<II", 0x0A0D0D0A, 12 + len(shb_body)) + shb_body + struct.pack("<I", 12 + len(shb_body))
    idb_body = struct.pack("<HHI", 1, 0, 65535)
    idb = struct.pack("<II", 1, 12 + len(idb_body)) + idb_body + struct.pack("<I", 12 + len(idb_body))
    pkt = b"\x00" * 60
    epb_body = struct.pack("<IIIII", 0, 0, 0, len(pkt), len(pkt)) + pkt
    epb = struct.pack("<II", 6, 12 + len(epb_body)) + epb_body + struct.pack("<I", 12 + len(epb_body))
    return shb + idb + epb * packets


def test_pcap_and_pcapng_are_accepted_with_their_structure(tmp_path):
    info = ds.inspect_pcap(fixture_bytes(tmp_path))
    assert info == {"format": "pcap", "linktype": "ethernet", "packets": 36}
    assert ds.inspect_pcap(pcapng(3)) == {"format": "pcapng", "linktype": "pcapng", "packets": 3}
    assert ds.inspect_pcap(null_pcap([]))["linktype"] == "null"


@pytest.mark.parametrize(("data", "code"), [
    (b"MZ" + b"\x00" * 100, "pcap_magic"),                       # Windows executable
    (b"PK\x03\x04" + b"\x00" * 100, "pcap_magic"),               # ZIP
    (b"#!/bin/sh\n" + b"echo x\n" * 10, "pcap_magic"),           # script
    (b"\xd4\xc3\xb2\xa1", "pcap_size"),                          # too small
    (b"\xd4\xc3\xb2\xa1" + struct.pack("<HHiIII", 2, 4, 0, 0, 65535, 147) + b"\x00" * 8, "pcap_header_invalid"),
])
def test_non_pcap_content_is_refused(data, code):
    with pytest.raises(ds.DemoError) as err:
        ds.inspect_pcap(data)
    assert err.value.code == code


def test_truncated_or_inconsistent_records_are_refused(tmp_path):
    good = fixture_bytes(tmp_path)
    with pytest.raises(ds.DemoError, match="pcap_record_invalid|pcap_truncated"):
        ds.inspect_pcap(good[:-5])
    bad = bytearray(good)
    bad[24 + 8:24 + 12] = struct.pack("<I", 10**6)                # caplen larger than the snaplen
    with pytest.raises(ds.DemoError, match="pcap_record_invalid"):
        ds.inspect_pcap(bytes(bad))
    with pytest.raises(ds.DemoError, match="pcap_record_invalid"):
        ds.inspect_pcap(pcapng()[:-4] + b"\x00\x00\x00\x00")
    with pytest.raises(ds.DemoError, match="pcap_size"):
        ds.inspect_pcap(b"\xd4\xc3\xb2\xa1" + b"\x00" * ds.MAX_UPLOAD_BYTES)


@pytest.mark.parametrize("name", ["../x.pcap", "a/b.pcap", "c:\\x.pcap", "x.exe", "x.pcap.exe", ".pcap", "", None,
                                  "a" * 120 + ".pcap"])
def test_unsafe_file_names_are_refused(name):
    with pytest.raises(ds.DemoError, match="pcap_name"):
        ds.safe_name(name)


def test_safe_names_are_kept_for_display_only():
    assert ds.safe_name("Lab Kaydı_01 (USB).pcapng".replace("ı", "i")) == "Lab Kaydi_01 (USB).pcapng"


# ------------------------------------------------------------------ recordings, recorded results


def test_catalogue_recordings_are_hash_verified(tmp_path, fixture_root):
    found = {r["id"]: r for r in studio(tmp_path, roots=fixture_root).recordings()}
    assert found["lab-fixture"]["available"] is True and found["lab-fixture"]["integrity"] == "verified"
    assert found["lab-fixture"]["inSoc"] is True and found["lab-fixture"]["synthetic"] is True
    assert found["detection-scenarios"]["available"] is False
    assert found["cicids2017-portscan"]["license"].startswith("UNB CIC") and found["cicids2017-portscan"]["synthetic"] is False
    tampered = fixture_root["app"] / "fixtures" / "agnobet-lab-fixture.pcap"
    tampered.write_bytes(tampered.read_bytes()[:-1] + b"\x01")
    found = {r["id"]: r for r in studio(tmp_path, roots=fixture_root).recordings()}
    assert found["lab-fixture"]["available"] is False and found["lab-fixture"]["integrity"] == "recording_hash_mismatch"


def test_recorded_results_are_pinned_and_labelled(tmp_path):
    rec = ds.recorded_results()
    assert rec["label"] == "recorded" and rec["integrity"] == "verified"
    assert set(rec["runs"]) == {"lab-fixture", "detection-scenarios"}
    assert rec["runs"]["lab-fixture"]["engines"]["suricata"]["version"] == "8.0.8"
    copy = tmp_path / "r.json"
    copy.write_bytes(ds.RECORDED_FILE.read_bytes().replace(b"8.0.8", b"8.0.9", 1))
    assert ds.recorded_results(copy) is None                     # an edited file is not shown


def test_recorded_incidents_carry_soc_titles_and_detectors():
    """Every frozen incident names what happened (SOC title, TR/EN) instead of only the correlation rule."""
    incidents = ds.recorded_results()["incidents"]
    assert len(incidents) == 7
    for inc in incidents:
        assert inc["titleTr"] and inc["titleEn"] and inc["detectors"]
    assert {d for inc in incidents for d in inc["detectors"]} >= {"port_scan", "dns_tunneling", "dga", "ssh_bruteforce"}
    assert next(i for i in incidents if "port_scan" in i["detectors"])["mitre"] == ["T1046"]


# ------------------------------------------------------------------ scenario status


def test_scenario_status_comes_from_evidence_not_from_the_list(tmp_path):
    by = {s["id"]: s for s in studio(tmp_path).catalog()["scenarios"]}
    assert len(by) == 10
    for sid in ("01", "02", "03", "04"):                          # SOC evidence, recording not on this machine
        assert by[sid]["status"] == "limited" and "recording_missing" in by[sid]["reasons"]
        assert by[sid]["verified"]["signals"] >= 1 and by[sid]["verified"]["origin"] == ["lab_simulation"]
    assert by["01"]["mitre"] == ["T1046"] and by["04"]["mitre"] == []    # MITRE only where the signal has it
    # The live beacon and UDP/ICMP rules do raise alerts, so no scenario may call them shadow only.
    assert by["06"]["status"] == "limited" and by["06"]["reasons"] == by["01"]["reasons"]
    assert by["07"]["reasons"] == ["no_pcap_in_kit"]
    live = ("beacon_periodicity", "udp_icmp_flood", "distributed_flood")
    assert all(li.DETECTORS[name]["liveAlert"] for name in live)
    assert by["07"]["status"] == "limited" and by["07"]["verified"]["fp"] == 0
    assert by["09"]["status"] == "ready" and by["09"]["verified"]["incidents"] == 7
    assert by["10"]["status"] == "blocked" and "bitlocker_protection_on" in by["10"]["reasons"]


def test_ready_needs_the_verified_recording_and_normal_traffic_is_really_negative(tmp_path, fixture_root):
    by = {s["id"]: s for s in studio(tmp_path, roots=fixture_root).catalog()["scenarios"]}
    assert by["05"]["status"] == "ready" and by["05"]["engine"] == "suricata"
    normal = by["08"]
    assert normal["status"] == "ready" and normal["verified"]["behaviouralSignals"] == 0
    assert normal["verified"]["signatureCanary"] == 1 and normal["verified"]["events"] == 24
    assert normal["verified"]["kinds"]["flow"] == 12 and normal["verified"]["kinds"]["dns"] == 6


def test_normal_scenario_is_blocked_when_the_baseline_fires_a_behavioural_signal(tmp_path, fixture_root):
    d = studio(tmp_path, roots=fixture_root)
    run_id = next(r["id"] for r in d.soc.runs.values() if r["pcap_sha256"] == ie.FIXTURE_SHA256)
    d.soc.signals.append({"detector": "port_scan", "rule": "x", "run_ids": [run_id], "severity": "low",
                          "origin": "lab_simulation", "detected_at": "2026-01-01T00:00:00Z"})
    normal = next(s for s in d.catalog()["scenarios"] if s["id"] == "08")
    assert normal["status"] == "blocked" and normal["reasons"] == ["baseline_not_negative"]


# ------------------------------------------------------------------ live lab conditions


def test_live_lab_start_stays_disabled_until_every_condition_holds(tmp_path):
    live = studio(tmp_path).live_lab()
    assert live["startEnabled"] is False and live["requiresExplicitConsent"] is True
    failing = {c["id"] for c in live["conditions"] if not c["ok"]}
    assert failing >= {"bitlocker_protection_on", "isolation_attestation", "source_separation_attestation",
                       "switch_engine_publish", "switch_soc_runs", "npcap_lab_interface"}
    d = studio(tmp_path, spool=FakeSpool(reasons=[], enc="PASS", switches=True))
    d.adapters = lambda: [{"id": "AGNOBET-VIRTUAL-LAB-LOOPBACK", "lab": True, "ready": True}]
    assert d.live_lab()["startEnabled"] is True

    def pressure(mib):
        raise ValueError("resource_pressure")

    d.reserve = pressure
    assert d.live_lab()["startEnabled"] is False                   # memory gate is not lowered


# ------------------------------------------------------------------ analysis


def test_recording_already_in_the_soc_is_reanalysed_apart_and_compared(tmp_path, fixture_root):
    d = studio(tmp_path, roots=fixture_root)
    before = (len(d.soc.events), len(d.soc.signals))
    res = d.analyze_recording("lab-fixture")
    assert res["publishedToSoc"] is False and res["socReason"] == "bytes_already_in_soc"
    assert (len(d.soc.events), len(d.soc.signals)) == before      # no duplicate SOC records
    assert res["run"]["origin"] == "lab_simulation" and res["liveCounted"] is False
    assert res["label"] == "analysed_now" and res["comparison"]["recordedRunId"]
    assert d.calls[0]["origin"] == "lab_simulation" and Path(d.calls[0]["display_name"]).name == "agnobet-lab-fixture.pcap"
    assert (tmp_path / "profile" / "demo_runs").is_dir()


def test_unknown_upload_needs_disk_encryption_and_writes_nothing_without_it(tmp_path):
    d = studio(tmp_path, gate=BLOCKED)
    data = null_pcap([])
    with pytest.raises(ds.DemoError) as err:
        d.analyze_upload(data, "usb-capture.pcap")
    assert (err.value.code, err.value.status) == ("disk_encryption_not_verified", 409)
    assert d.calls == [] and not list((tmp_path / "profile").glob("demo-pcap-*"))


def test_unknown_upload_with_encryption_is_published_as_pcap_replay_never_live(tmp_path):
    d = studio(tmp_path, gate=PASS)
    data = fixture_bytes(tmp_path)
    res = d.analyze_upload(data[:-1] + bytes([data[-1] ^ 0xFF]), "usb.pcap")  # same structure, unknown bytes
    assert res["publishedToSoc"] is True and res["run"]["origin"] == "pcap_replay"
    assert res["run"]["classification"] == "user_pcap" and res["inspection"]["format"] == "pcap"
    added = [e for e in d.soc.events if e["run_id"] == res["run"]["runId"]]
    assert added and {e["origin"] for e in added} == {"pcap_replay"} and not any(e["is_synthetic"] for e in added)
    assert not list((tmp_path / "profile").glob("demo-pcap-*"))     # temporary copy removed


def test_catalogued_upload_needs_no_encryption_and_keeps_its_origin(tmp_path):
    d = studio(tmp_path, gate=BLOCKED)
    res = d.analyze_upload(fixture_bytes(tmp_path), "agnobet-lab-fixture.pcap")
    assert res["recording"] == "lab-fixture" and res["run"]["origin"] == "lab_simulation"
    assert res["sha256"] == ie.FIXTURE_SHA256


def test_engine_absence_busy_and_memory_are_clear_errors(tmp_path, fixture_root):
    def missing(*a, **kw):
        raise ie.ns.NativeSuricataError("suricata_not_installed")

    with pytest.raises(ds.DemoError) as err:
        studio(tmp_path, roots=fixture_root, analyze=missing).analyze_recording("lab-fixture")
    assert (err.value.code, err.value.status) == ("suricata_not_installed", 503)
    d = studio(tmp_path, roots=fixture_root)
    d.lock.acquire()
    with pytest.raises(ds.DemoError, match="engine_busy"):
        d.analyze_recording("lab-fixture")

    def pressure(mib):
        raise ValueError("resource_pressure")

    with pytest.raises(ds.DemoError, match="resource_pressure"):
        studio(tmp_path, roots=fixture_root, reserve=pressure).analyze_recording("lab-fixture")
    with pytest.raises(ds.DemoError, match="recording_not_for_offline_engines"):
        studio(tmp_path).analyze_recording("cicids2017-portscan")
    with pytest.raises(ds.DemoError, match="not_found"):
        studio(tmp_path).analyze_recording("../etc")


def test_health_reports_fallback_and_never_requires_internet(tmp_path):
    h = studio(tmp_path, engines={"engines": {"suricata": {"state": "unavailable", "reason": "suricata_not_installed"},
                                              "zeek": {"state": "unavailable"}}}).health()
    checks = {c["id"]: c for c in h["checks"]}
    assert checks["internet"]["detail"] == "not_required" and checks["suricata"]["ok"] is False
    assert h["analysisAvailable"] is False and h["fallbackAvailable"] is True


# ------------------------------------------------------------------ HTTP


def test_http_demo_routes_rbac_csrf_and_upload_contract(tmp_path, monkeypatch):
    import http.client
    import threading

    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    srv = srv_mod.LabServer(tmp_path)
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    srv.demo.engines_health = lambda: ENGINES_READY
    srv.demo.encryption_gate = lambda: BLOCKED
    srv.demo.analyze_fn = functools.partial(ie.analyze_offline, suricata=recorded_suricata, zeek=recorded_zeek,
                                            zeek_state=READY)
    srv.demo.reserve = lambda mib: None
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def req(method, path, payload=None, cookie=None, csrf=None, raw=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        h = {"Host": f"127.0.0.1:{port}"} | (headers or {})
        if cookie:
            h["Cookie"] = f"{srv_mod.COOKIE}={cookie}"
        if method == "POST":
            h["Origin"] = srv_mod.WEB_ORIGIN
            if csrf:
                h["X-CSRF-Token"] = csrf
        data = raw if raw is not None else (json.dumps(payload).encode() if payload is not None else b"")
        if payload is not None:
            h |= {"Content-Type": "application/json"}
        h.setdefault("Content-Length", str(len(data)))
        conn.request(method, "/api/v1" + path, body=data, headers=h)
        resp = conn.getresponse()
        body = resp.read()
        sc = resp.getheader("Set-Cookie") or ""
        conn.close()
        return resp.status, (json.loads(body) if body else None), sc

    def login(role):
        st, sess, sc = req("POST", "/auth/login", {"username": role, "password": srv.credentials[role]})
        assert st == 200
        return sc.split(";")[0].split("=", 1)[1], sess["csrf_token"]

    pcap = {"Content-Type": "application/vnd.tcpdump.pcap", "X-Upload-Name": "agnobet-lab-fixture.pcap"}
    fx = fixture_bytes(tmp_path)
    try:
        a, a_csrf = login("admin")
        n, n_csrf = login("analyst")
        assert req("GET", "/demo/catalog")[0] == 401
        st, cat, _ = req("GET", "/demo/catalog", cookie=n)
        assert st == 200 and len(cat["scenarios"]) == 10 and cat["internetRequired"] is False
        st, rec, _ = req("GET", "/demo/recorded", cookie=n)
        assert st == 200 and rec["label"] == "recorded"
        st, health, _ = req("GET", "/demo/health", cookie=n)
        assert st == 200 and health["liveLab"]["startEnabled"] is False
        assert req("POST", "/demo/pcap", cookie=n, csrf=n_csrf, raw=fx, headers=pcap)[0] == 403
        assert req("POST", "/demo/pcap", cookie=a, raw=fx, headers=pcap)[0] == 403          # no CSRF token
        assert req("POST", "/demo/pcap", cookie=a, csrf=a_csrf, raw=fx,
                   headers=pcap | {"Content-Type": "text/plain"})[0] == 422
        st, err, _ = req("POST", "/demo/pcap", cookie=a, csrf=a_csrf, raw=b"MZ" + b"\x00" * 64, headers=pcap)
        assert (st, err["error"]) == (422, "pcap_magic")
        st, err, _ = req("POST", "/demo/pcap", cookie=a, csrf=a_csrf, raw=b"",
                         headers=pcap | {"Content-Length": str(ds.MAX_UPLOAD_BYTES + 1)})
        assert (st, err["error"]) == (413, "pcap_size")
        st, res, _ = req("POST", "/demo/pcap", cookie=a, csrf=a_csrf, raw=fx, headers=pcap)
        assert st == 200 and res["recording"] == "lab-fixture" and res["run"]["origin"] == "lab_simulation"
        assert req("POST", "/demo/recordings/cicids2017-portscan/analyze", {}, cookie=n, csrf=n_csrf)[0] == 403
        audit = [x for x in srv.soc.audit_entries if x["action"] == "demo.analyze"]
        assert {x["outcome"] for x in audit} >= {"denied", "failure", "success"}
        assert len(fx) > 0 and hashlib.sha256(fx).hexdigest() == ie.FIXTURE_SHA256
    finally:
        srv.shutdown()
        srv.server_close()


def test_unknown_request_id_style_paths_do_not_reach_the_engines(tmp_path):
    d = studio(tmp_path)
    with pytest.raises(ds.DemoError):
        d.analyze_recording(str(uuid.uuid4()))
    assert d.calls == []


# ------------------------------------------------------------------ distribution (Phase 4J-R)
def test_cic_excerpts_are_catalogued_but_not_distributed():
    by_id = {r["id"]: r for r in ds.RECORDINGS}
    assert {i for i, r in by_id.items() if r["required"]} == {"lab-fixture", "detection-scenarios"}
    for rid in ("cicids2017-portscan", "cicids2017-dos", "cicids2017-ddos"):
        rec = by_id[rid]
        assert rec["distribution"] == "not_distributed" and rec["required"] is False
        assert rec["engines"] == ["live_ids_replay"] and len(rec["sha256"]) == 64 and "CIC-IDS2017" in rec["source"]
        assert "redistribution permitted" not in rec["license"] and "citation" in rec["license"]


def _located(present):
    return lambda rec, roots=None: (Path("x.pcap"), "verified") if rec["id"] in present else (None, "recording_missing")


def test_health_judges_only_required_recordings(tmp_path, monkeypatch):
    monkeypatch.setattr(ds, "locate", _located({"lab-fixture", "detection-scenarios"}))
    d = studio(tmp_path)
    checks = {c["id"]: c for c in d.health()["checks"]}
    assert checks["recordings"] == {"id": "recordings", "ok": True, "detail": []}
    assert checks["external_recordings"]["ok"] is True and checks["external_recordings"]["optional"] is True
    assert checks["external_recordings"]["detail"] == {
        "available": [], "notDistributed": ["cicids2017-portscan", "cicids2017-dos", "cicids2017-ddos"]}
    recs = {r["id"]: r for r in d.recordings()}
    assert recs["cicids2017-dos"]["available"] is False and recs["cicids2017-dos"]["distribution"] == "not_distributed"
    assert recs["lab-fixture"]["required"] is True


def test_missing_required_recording_still_fails_health(tmp_path, monkeypatch):
    monkeypatch.setattr(ds, "locate", _located({"lab-fixture"}))
    checks = {c["id"]: c for c in studio(tmp_path).health()["checks"]}
    assert checks["recordings"]["ok"] is False and checks["recordings"]["detail"] == ["detection-scenarios"]


def test_a_users_own_cic_copy_is_reported_available_but_still_not_for_offline_engines(tmp_path, monkeypatch):
    monkeypatch.setattr(ds, "locate", _located({"lab-fixture", "detection-scenarios", "cicids2017-portscan"}))
    d = studio(tmp_path)
    checks = {c["id"]: c for c in d.health()["checks"]}
    assert checks["external_recordings"]["detail"]["available"] == ["cicids2017-portscan"]
    with pytest.raises(ds.DemoError, match="recording_not_for_offline_engines"):
        d.analyze_recording("cicids2017-portscan")


def test_without_recorded_runs_a_present_recording_is_not_run_yet_rather_than_blocked(tmp_path, fixture_root):
    """No demo data on the screens (2026-12-14): an empty profile says "run it", not "blocked"."""
    soc = LocalSocStore(tmp_path / "profile", APP, _make_users(), recorded=False)
    by = {s["id"]: s for s in studio(tmp_path, soc=soc, roots=fixture_root).catalog()["scenarios"]}
    assert by["05"]["status"] == "not_run" and by["05"]["reasons"] == ["analysis_not_run"]
    assert by["08"]["status"] == "not_run"
    assert by["09"]["status"] == "not_run" and by["09"]["reasons"] == ["no_incidents"]
    assert not any(s["status"] == "ready" for s in by.values())          # nothing is ready from recorded data


def test_a_recording_analysed_without_zeek_memory_says_so_instead_of_blocked(tmp_path, fixture_root):
    """Zeek refused for lack of free memory: the scenario names that cause; the memory gate itself is not touched."""
    soc = LocalSocStore(tmp_path / "profile", APP, _make_users(), recorded=False)
    sha = next(r["sha256"] for r in ds.RECORDINGS if r["id"] == "detection-scenarios")
    run = {"id": "run-mem", "pcap_sha256": sha, "zeek_status": "failed", "zeek_error_code": "insufficient_memory"}
    soc.runs[run["id"]] = run
    by = {s["id"]: s for s in studio(tmp_path, soc=soc, roots=fixture_root).catalog()["scenarios"]}
    assert by["01"]["status"] == "needs_memory" and by["01"]["reasons"] == ["zeek_insufficient_memory"]
    run["zeek_error_code"] = "zeek_crashed"
    by = {s["id"]: s for s in studio(tmp_path, soc=soc, roots=fixture_root).catalog()["scenarios"]}
    assert by["01"]["status"] == "blocked"
