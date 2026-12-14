"""Attack Test Lab: address safety, evaluation, the run sequence and the API (no packet is sent by these tests)."""
import http.client
import json
import socket
import threading
import time

import pytest

import attack_lab as al
import live_ids
from virtual_lab import LabSafetyError


def test_every_scenario_has_a_generator_and_known_expected_detectors():
    assert set(al.GENERATORS) == set(al.SCENARIOS)
    for sid, spec in al.SCENARIOS.items():
        assert all(d in live_ids.DETECTORS and live_ids.DETECTORS[d]["liveAlert"] for d in spec["expected"]), sid
        assert spec["tr"][0] and spec["en"][0] and 0 < spec["seconds"] <= al.MAX_RUN_SECONDS
    assert al.SCENARIOS["normal"]["expected"] == []
    assert all(ip.startswith("127.77.0.") for ip in al.BOTNET) and len(set(al.BOTNET)) == 40


@pytest.mark.parametrize("address", ["127.0.0.1", "192.168.1.10", "8.8.8.8", "127.78.0.20", "10.0.0.1"])
def test_nothing_binds_or_sends_outside_the_lab(address):
    with pytest.raises(LabSafetyError):
        al._sock(socket.SOCK_DGRAM, address)
    with pytest.raises(LabSafetyError):
        al._dest(address, 53)
    with pytest.raises(LabSafetyError):
        al.Listener(address, 22)


def test_lab_dns_answers_long_labels_with_nxdomain_only_to_lab_peers():
    with al.DnsResponder() as dns:
        if dns.sock is None:
            pytest.skip("lab DNS port busy on this machine")
        q = al._sock(socket.SOCK_DGRAM, al.SCANNER)
        q.settimeout(2)
        try:
            q.sendto(al.dns_query(f"{al._random_label()}.exfil.{al.LAB_DOMAIN}"), al._dest(al.TARGET, 53))
            nx = q.recvfrom(512)[0]
            q.sendto(al.dns_query(f"www.{al.LAB_DOMAIN}"), al._dest(al.TARGET, 53))
            ok = q.recvfrom(512)[0]
        finally:
            q.close()
    assert nx[3] & 0x0F == 3 and ok[3] & 0x0F == 0 and ok[7] == 1


def signal(detector, rule="r", end="2026-12-14T10:00:20+00:00"):
    return {"detector": detector, "rule": rule, "severity": "medium", "window": {"end": end}, "metrics": {"n": 1}}


def test_evaluation_marks_detected_missed_and_unexpected():
    start = time.mktime(time.strptime("2026-12-14 10:00:05", "%Y-%m-%d %H:%M:%S")) - time.timezone
    r = al.evaluate("ddos", [signal("distributed_flood")], {"distributed_flood": 1}, start, 1234)
    assert r["verdict"] == "pass" and r["missed"] == [] and r["detected"][0]["detectedAfterSeconds"] == 15.0
    assert r["capturedPackets"] == 1234
    r = al.evaluate("ddos", [], {}, start, 0)
    assert r["verdict"] == "fail" and r["missed"] == ["distributed_flood"]
    r = al.evaluate("ddos", [signal("distributed_flood"), signal("udp_icmp_flood")], {}, start, 0)
    assert r["verdict"] == "pass_with_extra" and [u["detector"] for u in r["unexpected"]] == ["udp_icmp_flood"]
    r = al.evaluate("normal", [signal("beacon_periodicity")], {}, start, 0)
    assert r["verdict"] == "fail" and len(r["unexpected"]) == 1
    assert al.evaluate("normal", [], {}, start, 10)["verdict"] == "pass"


class FakeCapture:
    def __init__(self, signals=(), isolated=True, start_error=None):
        self.state, self.calls, self.signals = "idle", [], list(signals)
        self.isolated, self.start_error = isolated, start_error

    def start(self, scenario, user, token):
        self.calls.append(("start", scenario))
        if self.start_error:
            raise al.AttackLabError(self.start_error)
        self.state = "running"

    def stop(self):
        self.calls.append(("stop",))
        self.state = "stopped"

    def lab(self, tmp_path, generators):
        lab = al.AttackLab(tmp_path / "attack-lab.json", start_capture=self.start, stop_capture=self.stop,
                           capture_state=lambda: self.state,
                           session_signals=lambda: (self.signals, {}, 42),
                           verify=lambda: {"passed": self.isolated})
        return lab


def wait_idle(lab, timeout=20):
    deadline = time.monotonic() + timeout
    while lab.status()["running"] is not None:
        assert time.monotonic() < deadline
        time.sleep(0.05)


def test_a_run_starts_the_lab_capture_runs_the_scenario_stops_and_persists(tmp_path, monkeypatch):
    ran = []
    monkeypatch.setattr(al, "GENERATORS", {**al.GENERATORS, "portscan": lambda stop: ran.append(1) or {"portsProbed": 150}})
    fake = FakeCapture([signal("portscan_behavior")])
    lab = fake.lab(tmp_path, None)
    lab.start(["portscan"], {"id": "u", "role": "admin"}, "tok")
    wait_idle(lab)
    assert ran == [1] and fake.calls == [("start", "portscan"), ("stop",)]
    last = lab.status()["scenarios"][1]["last"]
    assert last["verdict"] == "pass" and last["generator"] == {"portsProbed": 150} and last["isolation"] is True
    again = al.AttackLab(tmp_path / "attack-lab.json", start_capture=None, stop_capture=None,
                         capture_state=lambda: "idle", session_signals=None, verify=None)
    assert again.status()["summary"]["attacksDetected"] == 1


def test_no_packet_is_sent_when_isolation_is_not_proven(tmp_path, monkeypatch):
    monkeypatch.setattr(al, "GENERATORS", {**al.GENERATORS, "ddos": lambda stop: pytest.fail("generator ran")})
    fake = FakeCapture(isolated=False)
    lab = fake.lab(tmp_path, None)
    lab.start(["ddos"], {"id": "u", "role": "admin"}, "tok")
    wait_idle(lab)
    last = lab.results["ddos"]
    assert last["verdict"] == "error" and last["error"] == "lab_not_isolated" and fake.calls == []


def test_a_capture_that_cannot_start_is_reported_and_the_lab_is_free_again(tmp_path):
    fake = FakeCapture(start_error="lab_capture_blocked")
    lab = fake.lab(tmp_path, None)
    lab.start(["syn_flood"], {"id": "u", "role": "admin"}, "tok")
    wait_idle(lab)
    assert lab.results["syn_flood"]["error"] == "lab_capture_blocked"
    fake.state = "running"
    with pytest.raises(al.AttackLabError, match="capture_busy"):
        lab.start(["portscan"], {"id": "u", "role": "admin"}, "tok")
    with pytest.raises(al.AttackLabError, match="invalid_scenario"):
        al.AttackLab(tmp_path / "x.json", start_capture=None, stop_capture=None, capture_state=lambda: "idle",
                     session_signals=None).start(["nmap_the_internet"], {}, "t")


def test_stop_cancels_the_running_scenario_and_the_queue(tmp_path, monkeypatch):
    def slow(stop):
        stop.wait(30)
        return {"stopped": stop.is_set()}
    monkeypatch.setattr(al, "GENERATORS", {**al.GENERATORS, "beacon": slow, "portscan": slow})
    fake = FakeCapture()
    lab = fake.lab(tmp_path, None)
    lab.start(["beacon", "portscan"], {"id": "u", "role": "admin"}, "tok")
    deadline = time.monotonic() + 5
    while (lab.status()["running"] or {}).get("phase") != "attacking":
        assert time.monotonic() < deadline
        time.sleep(0.05)
    lab.stop()
    wait_idle(lab)
    assert lab.results["beacon"]["verdict"] == "cancelled" and lab.results["beacon"]["generator"] == {"stopped": True}
    assert "portscan" not in lab.results


def test_api_status_for_analysts_and_runs_for_admins_only(tmp_path, monkeypatch):
    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    srv = srv_mod.LabServer(tmp_path)
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    started = []
    monkeypatch.setattr(srv.attack_lab, "start", lambda scenarios, user, token: started.append(scenarios))

    def req(method, path, body=None, cookie=None, csrf=None):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        headers = {"Host": f"127.0.0.1:{port}", "Origin": srv_mod.WEB_ORIGIN, "Content-Type": "application/json"}
        if cookie:
            headers["Cookie"] = f"{srv_mod.COOKIE}={cookie}"
        if csrf:
            headers["X-CSRF-Token"] = csrf
        conn.request(method, path, body=json.dumps(body).encode() if body is not None else b"", headers=headers)
        resp = conn.getresponse()
        raw, cookie_header = resp.read(), resp.getheader("Set-Cookie") or ""
        conn.close()
        return resp.status, (json.loads(raw) if raw else None), cookie_header

    def login(role):
        st, sess, sc = req("POST", "/api/v1/auth/login", {"username": role, "password": srv.credentials[role]})
        assert st == 200
        return sc.split(";")[0].split("=", 1)[1], sess["csrf_token"]

    try:
        an, an_csrf = login("analyst")
        ad, ad_csrf = login("admin")
        st, body, _ = req("GET", "/api/v1/windows/live/attack-lab", cookie=an)
        assert st == 200 and len(body["scenarios"]) == len(al.SCENARIOS) and body["running"] is None
        st, _, _ = req("POST", "/api/v1/windows/live/attack-lab/run", {"scenarios": ["ddos"]}, an, an_csrf)
        assert st == 403
        st, _, _ = req("POST", "/api/v1/windows/live/attack-lab/run", {"scenarios": "ddos"}, ad, ad_csrf)
        assert st == 422
        st, _, _ = req("POST", "/api/v1/windows/live/attack-lab/run", {"scenarios": ["ddos", "normal"]}, ad, ad_csrf)
        assert st == 202 and started == [["ddos", "normal"]]
        st, _, _ = req("POST", "/api/v1/windows/live/attack-lab/stop", {}, ad, ad_csrf)
        assert st == 200
    finally:
        srv.shutdown()
        srv.server_close()
        srv.model_runtime.close()


def test_every_address_literal_in_the_packaged_traffic_code_is_a_lab_address():
    import ipaddress
    import re
    from pathlib import Path

    from capture import LAB_NETWORK

    here = Path(al.__file__).resolve().parent
    for name in ("attack_lab.py", "virtual_lab.py"):
        text = (here / name).read_text(encoding="utf-8")
        for literal in re.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}(?:/\d+)?\b", text):
            net = ipaddress.ip_network(literal, strict=False)
            assert net == LAB_NETWORK or net.subnet_of(LAB_NETWORK) or str(net) in ("0.0.0.0/32", "0.0.0.0/0"), (name, literal)
    assert all(ipaddress.ip_address(ip) in LAB_NETWORK for ip in (al.SCANNER, al.TARGET, *al.BOTNET))
