"""DETECT-02A.2: Attack Lab session lifecycle, reference log, run archive and latency stamps.

Mock captures and stub generators only: no capture starts, no packet is sent.
"""
import http.client
import json
import threading
import time
from collections import namedtuple

import pytest

import attack_lab as al
import ids_testkit as kit
import lab_timing
from lab_reference import SCENARIO_CLASS, SENSOR_KEYS, ReferenceLog, ReferenceLogError
from lab_run_archive import MIN_FREE_BYTES, ArchiveError, RunArchive
from live_alerts import AlertEngine
from live_ids import LiveIdsPipeline
from test_distributed_flood import flood

Usage = namedtuple("Usage", "total used free")
PLENTY = lambda _p: Usage(10**13, 0, 10**12)  # noqa: E731


def signal(detector, end="2026-12-14T10:00:20+00:00"):
    return {"detector": detector, "rule": "r", "severity": "medium", "window": {"end": end}, "metrics": {"n": 1},
            "evidence": {"windowSha256": "a" * 64}}


class Capture:
    """Mock capture whose live guard stops it when the owning admin session is gone (the server's behaviour)."""

    def __init__(self, signals=()):
        self.state, self.reason, self.calls, self.signals = "idle", None, [], list(signals)
        self.owner_ok = True
        self.order = []

    def start(self, scenario, user, token):
        self.calls.append(("start", scenario))
        self.state, self.reason = ("running", None) if self.owner_ok else ("stopped", "session_ended")

    def stop(self):
        self.calls.append(("stop",))
        if self.state in ("starting", "running"):
            self.state, self.reason = "stopped", "attack_lab_done"

    def session_signals(self):
        self.order.append("sensor_read")
        return self.signals, {}, 42


def make_lab(tmp_path, cap, *, archive=True, reference=True, disk=PLENTY, owner=None):
    ref = ReferenceLog(tmp_path / "ref.jsonl") if reference else None
    arc = RunArchive(tmp_path / "runs", disk_usage=disk) if archive else None
    if ref is not None:
        original = ref.append

        def append(**kw):
            cap.order.append("reference_sealed:" + kw["completion"])
            return original(**kw)

        ref.append = append
    return al.AttackLab(tmp_path / "attack-lab.json", start_capture=cap.start, stop_capture=cap.stop,
                        capture_state=lambda: cap.state, session_signals=cap.session_signals,
                        verify=lambda: {"passed": True}, owner_alive=owner or (lambda tok: cap.owner_ok),
                        capture_reason=lambda: cap.reason, reference_log=ref, archive=arc,
                        preregistration="e" * 64), ref, arc


def wait_idle(lab, timeout=20):
    deadline = time.monotonic() + timeout
    while lab.status()["running"] is not None or (lab.thread and lab.thread.is_alive()):
        assert time.monotonic() < deadline
        time.sleep(0.02)


@pytest.fixture
def quick(monkeypatch):
    ran = []
    monkeypatch.setattr(al.time, "sleep", lambda s: None)
    gens = {k: (lambda stop, k=k: ran.append(k) or {"stub": 1}) for k in al.SCENARIOS}
    monkeypatch.setattr(al, "GENERATORS", gens)
    return ran


ADMIN = {"id": "u", "role": "admin"}


# ------------------------------------------------------------------ P10: owner session lifecycle
def test_capture_stopped_by_the_guard_is_reported_with_its_reason_and_sends_nothing(tmp_path, quick):
    cap = Capture()
    cap.owner_ok = False                      # the session died between the check and the start
    lab, _, _ = make_lab(tmp_path, cap, owner=lambda tok: True)
    lab.start(["portscan"], ADMIN, "tok")
    wait_idle(lab)
    r = lab.results["portscan"]
    assert r["error"] == "lab_capture_not_running" and r["captureStopReason"] == "session_ended"
    assert quick == []                        # no generator ran without a running capture


def test_an_ended_owner_session_stops_the_queue_instead_of_failing_each_scenario(tmp_path, quick):
    """Reproduces the 2026-12-15 series: a re-login invalidated the run's session after the first scenario."""
    cap = Capture()
    alive = {"ok": True}
    lab, ref, arc = make_lab(tmp_path, cap, owner=lambda tok: alive["ok"])
    original = cap.session_signals

    def first_then_relogin():
        alive["ok"] = False
        return original()

    lab.session_signals = first_then_relogin
    lab.start(["normal", "portscan", "ssh_bruteforce", "ddos"], ADMIN, "tok")
    wait_idle(lab)
    assert quick == ["normal"]
    assert lab.results["portscan"]["error"] == "owner_session_ended"
    assert "ssh_bruteforce" not in lab.results and "ddos" not in lab.results
    assert [c for c in cap.calls if c[0] == "start"] == [("start", "normal")]
    runs = arc.load()
    assert [(r["scenario"], r["status"], r["error"]) for r in runs] == [
        ("normal", "completed", None), ("portscan", "failed", "owner_session_ended")]


def test_existing_callers_without_the_new_hooks_keep_working(tmp_path, quick):
    cap = Capture([signal("portscan_behavior")])
    lab = al.AttackLab(tmp_path / "a.json", start_capture=cap.start, stop_capture=cap.stop,
                       capture_state=lambda: cap.state, session_signals=cap.session_signals,
                       verify=lambda: {"passed": True})
    lab.start(["portscan"], ADMIN, "tok")
    wait_idle(lab)
    assert lab.results["portscan"]["verdict"] == "pass" and lab.results["portscan"]["archive"] is None


# ------------------------------------------------------------------ P6: reference log
def test_reference_is_sealed_before_sensor_output_and_holds_no_sensor_field(tmp_path, quick):
    cap = Capture([signal("portscan_behavior")])
    lab, ref, _ = make_lab(tmp_path, cap)
    lab.start(["portscan", "normal"], ADMIN, "tok")
    wait_idle(lab)
    assert cap.order == ["reference_sealed:completed", "sensor_read", "reference_sealed:completed", "sensor_read"]
    lines = [json.loads(x) for x in (tmp_path / "ref.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [x["expectedClass"] for x in lines] == ["portscan", None]
    assert all(x["referenceSource"] == "attacker_generator_log" and x["preregistrationSha256"] == "e" * 64
               for x in lines)
    assert not any(k in SENSOR_KEYS for x in lines for k in x)
    assert lines[1]["prev"] == lines[0]["hash"] and lines[0]["runGroup"] == lines[1]["runGroup"]
    assert lab.results["portscan"]["reference"]["hash"] == lines[0]["hash"]


def test_failed_and_aborted_runs_are_recorded_not_dropped(tmp_path, quick, monkeypatch):
    cap = Capture()

    def boom(stop):
        raise OSError("generator failed")

    monkeypatch.setattr(al, "GENERATORS", {**al.GENERATORS, "ddos": boom})
    lab, ref, arc = make_lab(tmp_path, cap)
    lab.verify = lambda: {"passed": False}
    lab.start(["syn_flood"], ADMIN, "tok")
    wait_idle(lab)
    lab.verify = lambda: {"passed": True}
    lab.start(["ddos"], ADMIN, "tok")
    wait_idle(lab)
    lines = [json.loads(x) for x in (tmp_path / "ref.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(x["scenarioId"], x["completion"]) for x in lines] == [
        ("attack_lab/syn_flood", "failed_precheck"), ("attack_lab/ddos", "aborted")]
    assert lines[0]["endedUtc"] is None and lines[1]["endedUtc"] is not None
    assert lines[0]["runGroup"] != lines[1]["runGroup"]          # one start() = one session group
    assert [r["status"] for r in arc.load()] == ["failed", "failed"]


def test_a_broken_reference_log_refuses_new_runs(tmp_path, quick):
    (tmp_path / "ref.jsonl").write_text('{"seq": 0, "prev": "x", "hash": "y"}\n', encoding="utf-8")
    lab, ref, _ = make_lab(tmp_path, Capture())
    assert ref.error == "reference_log_integrity"
    with pytest.raises(al.AttackLabError, match="reference_log_unavailable"):
        lab.start(["normal"], ADMIN, "tok")
    with pytest.raises(ReferenceLogError):
        ref.append(run_group="attack-lab/x/1", scenario="normal", started_utc="2026-12-21T10:00:00.000000Z",
                   ended_utc=None, started_mono=1.0, ended_mono=None, completion="failed_precheck",
                   coverage="unknown", snaplen=128, counters={})


def test_scenario_classes_cover_every_attack_lab_scenario():
    assert set(SCENARIO_CLASS) == set(al.SCENARIOS)
    assert [k for k, v in SCENARIO_CLASS.items() if v is None] == [
        k for k, s in al.SCENARIOS.items() if not s["expected"]]


# ------------------------------------------------------------------ P8: run archive
def test_each_run_gets_its_own_immutable_record(tmp_path, quick):
    cap = Capture([signal("single_source_flood")])
    lab, _, arc = make_lab(tmp_path, cap)
    for _ in range(2):
        lab.start(["syn_flood"], ADMIN, "tok")
        wait_idle(lab)
    runs = arc.load()
    assert len(runs) == 2 and runs[0]["runId"] != runs[1]["runId"] and runs[1]["prev"] == runs[0]["hash"]
    first = runs[0]
    assert first["observation"]["detected"][0]["detector"] == "single_source_flood"
    assert first["preregistrationSha256"] == "e" * 64 and first["reference"]["hash"]
    assert first["evidence"]["signals"] == 1 and len(first["evidence"]["signalsSha256"]) == 64
    text = (tmp_path / "runs" / f"{first['runId']}.json").read_text(encoding="utf-8")
    assert "127.77." not in text and "windowSha256" not in text and "metrics" not in text   # summary only
    with pytest.raises(FileExistsError):
        arc.write({"runId": first["runId"], "status": "completed"})
    edited = json.loads(text)
    edited["status"] = "failed"
    (tmp_path / "runs" / f"{first['runId']}.json").write_text(json.dumps(edited), encoding="utf-8")
    with pytest.raises(ArchiveError, match="archive_integrity"):
        arc.load()


def test_disk_budget_blocks_a_run_and_nothing_is_deleted(tmp_path, quick):
    low = lambda _p: Usage(10**12, 10**12, MIN_FREE_BYTES - 1)  # noqa: E731
    lab, _, arc = make_lab(tmp_path, Capture(), disk=low)
    budget = arc.budget()
    assert budget["ok"] is False and budget["reasons"] == ["disk_free_below_budget"]
    with pytest.raises(al.AttackLabError, match="lab_budget_exceeded"):
        lab.start(["normal"], ADMIN, "tok")
    assert lab.status()["archive"]["ok"] is False


def test_archive_limits_refuse_instead_of_deleting(tmp_path, monkeypatch):
    import lab_run_archive as lra

    arc = RunArchive(tmp_path / "runs", disk_usage=PLENTY)
    arc.write({"status": "completed"})
    monkeypatch.setattr(lra, "MAX_RUNS", 1)
    with pytest.raises(ArchiveError, match="archive_run_limit"):
        arc.write({"status": "completed"})
    assert len(arc.load()) == 1
    with pytest.raises(ArchiveError, match="run_record_too_large"):
        RunArchive(tmp_path / "big", disk_usage=PLENTY).write({"status": "completed", "pad": "x" * 70000})


# ------------------------------------------------------------------ P9: latency stamps
def _run(source, timing):
    p = LiveIdsPipeline(source=source, mask=str, evidence={"captureSession": "s"}, timing=timing)
    for record in kit.records(sorted(flood(40, 120), key=lambda r: r[0])):
        p.observe(record)
    p.finish()
    return p.signals


def test_decision_stamps_only_on_live_captures_and_outside_the_fingerprint():
    stamped = _run("lab_live", True)
    plain = _run("lab_live", False)
    assert stamped and all("timing" in s for s in stamped) and not any("timing" in s for s in plain)
    assert [s["evidence"]["windowSha256"] for s in stamped] == [s["evidence"]["windowSha256"] for s in plain]
    t = stamped[0]["timing"]
    assert t["schema"] == lab_timing.SCHEMA and t["packetWindowEndUtc"] == stamped[0]["window"]["end"]
    assert t["decision"]["stage"] == "detector_decision" and t["decision"]["clockDomain"] == lab_timing.CLOCK_DOMAIN
    assert t["decision"]["utc"].endswith("Z") and isinstance(t["decision"]["monotonic"], float)
    assert not any("timing" in s for s in _run("offline_replay", True))   # replays stay byte-identical


def test_alerts_record_decision_and_persist_stamps_and_legacy_alerts_load(tmp_path):
    path = tmp_path / "live-alerts.json"
    engine = AlertEngine(path)
    sig = next(s for s in _run("lab_live", True) if s["detector"] == "distributed_flood")
    assert engine.ingest(sig)["decision"] == "alerted"
    alert = json.loads(path.read_text(encoding="utf-8"))["alerts"][0]
    lat = alert["latency"]
    assert lat["decision"]["stage"] == "detector_decision" and lat["persisted"]["stage"] == "alert_persisted"
    assert lat["persisted"]["clockDomain"] == lat["decision"]["clockDomain"]
    assert lat["persisted"]["monotonic"] >= lat["decision"]["monotonic"]
    stored = json.loads(path.read_text(encoding="utf-8"))
    legacy = {k: v for k, v in stored["alerts"][0].items() if k != "latency"}
    stored["alerts"] = [legacy]
    path.write_text(json.dumps(stored), encoding="utf-8")
    items = AlertEngine(path).list(source="lab_live")["items"]
    assert len(items) == 1 and "latency" not in items[0]


def test_alert_page_and_stream_carry_transport_stamps(tmp_path, monkeypatch):
    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    srv = srv_mod.LabServer(tmp_path)
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def req(method, path, body=None, cookie=None):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        headers = {"Host": f"127.0.0.1:{port}", "Origin": srv_mod.WEB_ORIGIN, "Content-Type": "application/json"}
        if cookie:
            headers["Cookie"] = f"{srv_mod.COOKIE}={cookie}"
        conn.request(method, path, body=json.dumps(body).encode() if body is not None else b"", headers=headers)
        resp = conn.getresponse()
        raw, sc = resp.read(), resp.getheader("Set-Cookie") or ""
        conn.close()
        return resp.status, (json.loads(raw) if raw else None), sc

    try:
        st, _, sc = req("POST", "/api/v1/auth/login", {"username": "admin", "password": srv.credentials["admin"]})
        token = sc.split(";")[0].split("=", 1)[1]
        assert srv.attack_owner_alive(token) is True
        st, page, _ = req("GET", "/api/v1/windows/ids/alerts?source=lab_live", cookie=token)
        assert st == 200 and page["items"] == [] and page["timing"]["stage"] == "alert_served"
        assert page["timing"]["clockDomain"] == lab_timing.CLOCK_DOMAIN
        st, lab_status, _ = req("GET", "/api/v1/windows/live/attack-lab", cookie=token)
        assert st == 200 and "archive" in lab_status
        # A second login of the same account ends the first session: a run bound to it may not continue.
        req("POST", "/api/v1/auth/login", {"username": "admin", "password": srv.credentials["admin"]})
        assert srv.attack_owner_alive(token) is False
    finally:
        srv.shutdown()
        srv.server_close()
        srv.model_runtime.close()
