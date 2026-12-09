"""Deterministic tests of the measured packet-rate guard and the lab memory gate. No socket reaches the lab:
the clock, sockets, select() and the capture packet counter are fakes. The HTTP test uses the in-process
LabServer on 127.0.0.1 with a mocked dumpcap, like the existing consent route tests.
"""

import http.client
import json
import threading
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from capture import LAB_ADAPTER_ID, LAB_DEVICE, LAB_TARGET
import virtual_lab
from virtual_lab import (MAX_LATENCY, MAX_SILENCE, PPS_STOP, RATE_WINDOW, LabSafetyError, PacketRateGuard,
                         paced_connect_probe)
from windows_budget import COMMIT_RESERVE, HOST_RESERVE, MIB

TARGET = "127.77.0.20"
PORTS = list(range(22001, 22101))


class Clock:
    def __init__(self):
        self.t = 5000.0

    def __call__(self):
        return self.t

    def sleep(self, seconds):
        assert seconds > 0
        self.t += seconds


class Lab:
    """Fake lab: sockets, select() and a capture counter driven by `packets_per_attempt` and extra traffic."""

    def __init__(self, packets_per_attempt=2):
        self.clock, self.attempts, self.sockets = Clock(), [], []
        self.per_attempt, self.extra, self.frozen, self.fail_at, self.regress = packets_per_attempt, 0, None, None, False

    def make(self):
        lab = self

        class S:
            closed = False

            def connect_ex(self, peer):
                lab.attempts.append((lab.clock(), peer))
                return 10035

            def getsockopt(self, *_):
                return 0

            def close(self):
                self.closed = True

        s = S()
        self.sockets.append(s)
        return s

    def poll(self, _r, _w, _x, _t):
        return [], [], []          # Windows loopback closed port: no answer within the 0.2 s wait

    def counter(self):
        if self.fail_at is not None and len(self.attempts) >= self.fail_at:
            raise OSError("capture gone")
        if self.regress and len(self.attempts) >= 10:
            return 3
        value = 12 + self.extra + self.per_attempt * len(self.attempts)
        return value if self.frozen is None or len(self.attempts) < self.frozen else \
            12 + self.extra + self.per_attempt * self.frozen

    def guard(self, **kw):
        g = PacketRateGuard(self.counter, clock=self.clock, sleep=self.clock.sleep, **kw)
        self.extra -= 12                     # counter starts before the calibration connection ...
        assert g.calibrate(lambda: setattr(self, "extra", self.extra + 12))   # ... which adds 12 packets
        self.clock.sleep(3.0)                # calibration happens before waiting for the window boundary
        return g

    def probe(self, guard, **kw):
        return paced_connect_probe(TARGET, PORTS, guard=guard, clock=self.clock, sleep=self.clock.sleep,
                                   make_socket=self.make, poll=self.poll, **kw)


def attempts_after(lab, t):
    return [a for a in lab.attempts if a[0] > t]


# ------------------------------------------------------------------ the guard itself
def test_guard_limits_can_only_be_tightened():
    for kw in (dict(limit=PPS_STOP + 1), dict(limit=0), dict(window=RATE_WINDOW / 2), dict(window=5),
               dict(max_silence=MAX_SILENCE + 0.5), dict(max_latency=MAX_LATENCY + 0.5)):
        with pytest.raises(LabSafetyError, match="rate_guard_limit"):
            PacketRateGuard(lambda: 0, **kw)
    assert PPS_STOP == 95 and PPS_STOP < 100
    assert virtual_lab.PACED_MAX_CONNECTS_PER_SECOND == 20 and virtual_lab.MAX_PORTS == 100
    assert virtual_lab.MAX_SECONDS == 60


def test_probe_never_starts_without_a_calibrated_healthy_guard():
    lab = Lab()
    for guard in (None, object(), SimpleNamespace(calibrated=True, reason=None, check=lambda: True)):
        with pytest.raises(LabSafetyError, match="rate_guard_required"):
            lab.probe(guard)
    uncalibrated = PacketRateGuard(lab.counter, clock=lab.clock, sleep=lab.clock.sleep)
    with pytest.raises(LabSafetyError, match="measurement_unverified"):
        lab.probe(uncalibrated)
    assert lab.attempts == [] and lab.sockets == []


@pytest.mark.parametrize("read, reason", [
    (lambda: 7, "measurement_unverified"),                 # counter never sees the calibration connection
    (lambda: (_ for _ in ()).throw(OSError("x")), "measurement_error"),
    (lambda: "12", "measurement_invalid"),
    (lambda: -1, "measurement_invalid"),
])
def test_unreliable_measurement_blocks_the_start(read, reason):
    clock = Clock()
    guard = PacketRateGuard(read, clock=clock, sleep=clock.sleep)
    assert guard.calibrate(lambda: None) is False and guard.reason == reason
    lab = Lab()
    with pytest.raises(LabSafetyError, match="measurement_unverified"):
        paced_connect_probe(TARGET, PORTS, guard=guard, clock=clock, sleep=clock.sleep, make_socket=lab.make,
                            poll=lab.poll)
    assert lab.sockets == []


# ------------------------------------------------------------------ stopping on the measured rate
def test_measured_rate_above_limit_stops_new_attempts_immediately():
    lab = Lab(packets_per_attempt=6)           # e.g. unexpected retransmissions: 20/s x 6 = 120 packets/s
    result = lab.probe(lab.guard())
    assert result["stopped"] == "pps_limit" and result["rateGuard"]["stopReason"] == "pps_limit"
    assert 0 < result["attempted"] < 20 and result["notAttempted"] == 100 - result["attempted"]
    # The attempt that pushed the window over the limit is the last one: nothing started after the trip.
    assert result["rateGuard"]["peakPacketsPerWindow"] <= PPS_STOP + 6
    assert all(s.closed for s in lab.sockets)


def test_foreign_lab_traffic_burst_stops_the_probe():
    lab = Lab()
    guard = lab.guard()
    original = lab.counter

    def burst():
        value = original()
        return value + (200 if len(lab.attempts) >= 30 else 0)       # someone else floods the lab capture

    guard.read = burst
    result = lab.probe(guard)
    assert result["stopped"] == "pps_limit" and result["attempted"] == 30
    assert all(s.closed for s in lab.sockets)


@pytest.mark.parametrize("setup, reason", [
    (lambda lab: setattr(lab, "fail_at", 15), "measurement_error"),
    (lambda lab: setattr(lab, "regress", True), "counter_regressed"),
    (lambda lab: setattr(lab, "frozen", 25), "measurement_silent"),    # capture stopped seeing the probe
])
def test_unreliable_measurement_during_the_run_stops_it(setup, reason):
    lab = Lab()
    guard = lab.guard()
    setup(lab)
    result = lab.probe(guard)
    assert result["stopped"] == reason and result["attempted"] < 100
    if reason == "measurement_silent":
        silent_from = lab.attempts[25][0]
        assert lab.attempts[-1][0] - silent_from <= MAX_SILENCE + 0.06    # <= one more attempt after the limit
    assert all(s.closed for s in lab.sockets)


# ------------------------------------------------------------------ the guard does not block High
@pytest.mark.parametrize("packets, peak", [(2, 42), (4, 84)])      # expected and worst-case packet models
def test_guard_lets_the_high_schedule_complete(packets, peak):
    lab = Lab(packets_per_attempt=packets)
    result = lab.probe(lab.guard())
    assert result["stopped"] is None and result["attempted"] == 100 and result["notAttempted"] == 0
    assert result["rateGuard"]["peakPacketsPerWindow"] <= peak < PPS_STOP
    assert result["rateGuard"]["calibrated"] and result["rateGuard"]["checks"] >= 100
    assert result["attemptOffsets"][-1] < 5.0


def test_lab_socket_factory_refuses_a_non_scanner_bind():
    class Wrong:
        closed = False

        def bind(self, _addr):
            pass

        def getsockname(self):
            return ("192.168.1.5", 50000)

        def setblocking(self, _flag):
            raise AssertionError("must not get this far")

        def close(self):
            self.closed = True

    wrong = Wrong()
    with patch("virtual_lab.socket.socket", return_value=wrong), pytest.raises(LabSafetyError, match="scanner_bind"):
        virtual_lab._lab_socket()
    assert wrong.closed


# ------------------------------------------------------------------ memory gate right before the capture starts
def test_lab_capture_never_starts_when_memory_is_below_the_gate(tmp_path, monkeypatch):
    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    profile = tmp_path / "profile"
    profile.mkdir()
    srv = srv_mod.LabServer(profile)
    lab = {"id": LAB_ADAPTER_ID, "name": "lab", "description": "lab", "device": LAB_DEVICE, "lab": True,
           "ready": True, "addresses": frozenset({LAB_TARGET})}
    srv.capture.adapters = [lab]
    port = srv.server_address[1]
    monkeypatch.setattr(srv_mod, "API_HOST", f"127.0.0.1:{port}")
    thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    snapshots = []

    def low(_profile):
        snapshots.append(1)
        return SimpleNamespace(ram=HOST_RESERVE + 50 * MIB, commit=COMMIT_RESERVE + 4096 * MIB)

    monkeypatch.setattr(srv_mod, "snapshot", low)
    monkeypatch.setattr(srv_mod, "keep_running", lambda _s: None)

    def req(method, path, payload=None, cookie=None, csrf=None):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        headers = {"Host": f"127.0.0.1:{port}", "Origin": srv_mod.WEB_ORIGIN}
        if cookie:
            headers["Cookie"] = f"{srv_mod.COOKIE}={cookie}"
        if csrf:
            headers["X-CSRF-Token"] = csrf
        raw = json.dumps(payload).encode() if payload is not None else b""
        if payload is not None:
            headers |= {"Content-Type": "application/json", "Content-Length": str(len(raw))}
        conn.request(method, path, body=raw, headers=headers)
        resp = conn.getresponse()
        data = resp.read()
        set_cookie = resp.getheader("Set-Cookie") or ""
        conn.close()
        return resp.status, (json.loads(data) if data else None), set_cookie

    try:
        st, sess, set_cookie = req("POST", "/api/v1/auth/login", {"username": "admin", "password": srv.credentials["admin"]})
        assert st == 200
        cookie = next(p.split("=", 1)[1] for p in set_cookie.split(";") if p.strip().startswith(srv_mod.COOKIE + "="))
        csrf = sess["csrf_token"]
        st, consent, _ = req("POST", "/api/v1/windows/live/consents", {
            "interface": LAB_ADAPTER_ID, "purpose": "virtual_lab_portscan", "durationMinutes": 10, "condition": None,
            "scope": "deterministic memory gate test", "noRawPcap": True}, cookie, csrf)
        assert st == 201
        with patch("capture.discover", return_value=[lab]), patch("capture.subprocess.Popen") as spawn, \
                patch.object(srv.capture, "start", wraps=srv.capture.start) as start:
            st, body, _ = req("POST", "/api/v1/windows/live/start",
                              {"interface": LAB_ADAPTER_ID, "consent": consent["token"]}, cookie, csrf)
            assert st >= 400 and "resource_pressure" in json.dumps(body)
            assert start.call_count == 0 and spawn.call_count == 0         # dumpcap never launched
        assert snapshots, "memory must be measured at start time, not from an earlier reading"
        assert srv.capture.status()["state"] in ("idle", "stopped")
        stored = json.loads((profile / "capture-consents.json").read_text(encoding="utf-8"))
        assert stored[0]["sessionsUsed"] == 0                              # the refused start used no session
    finally:
        srv.shutdown()
        srv.server_close()
        srv.model_runtime.close()
        srv.capture.stop("test_done")
