"""Deterministic evaluation of the paced lab probe for the High PortScan path. No socket is ever opened:
the clock, sockets and select() are fakes, and packets are modelled from the probe's own attempt schedule.

High needs >= 100 distinct ports from one source to one target inside one 10 s tumbling window. The serial
probe waits CONNECT_WAIT (0.2 s) on every closed port, so 100 ports span ~20 s; the paced probe starts one
attempt every 1/rate s without waiting and keeps every lab limit.
"""

import math

import pytest

import ids_testkit as kit
from live_ids import LiveIdsPipeline, PortScan
import virtual_lab
from virtual_lab import (CONNECT_WAIT, MAX_IN_FLIGHT, MAX_PORTS, PACED_MAX_CONNECTS_PER_SECOND, LabSafetyError,
                         PacketRateGuard, paced_connect_probe)

TARGET, SCANNER = "127.77.0.20", "127.77.0.10"
HIGH_PORTS = list(range(22001, 22101))
PPS_LIMIT = 100
WORST_PACKETS_PER_ATTEMPT = 4      # SYN, RST and one SYN retransmission with its RST inside the 0.2 s life
EXPECTED_PACKETS_PER_ATTEMPT = 2   # SYN, RST (measured: ~2.0-2.2 packets per closed port in both lab runs)


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def sleep(self, seconds):
        assert seconds > 0          # the loop never spins without letting time pass
        self.t += seconds


class FakeSocket:
    def __init__(self, log):
        self.log, self.closed, self.peer = log, False, None

    def connect_ex(self, peer):
        self.peer = peer
        self.log.append(peer)
        return 10035                # WSAEWOULDBLOCK

    def getsockopt(self, *_):
        return 0

    def close(self):
        self.closed = True


def run(ports=HIGH_PORTS, *, answer=None, **kw):
    """answer(port) -> 'open' | 'refused' | None (no answer within the wait: Windows loopback closed port)."""
    clock, log, sockets = Clock(), [], []

    def make():
        s = FakeSocket(log)
        sockets.append(s)
        return s

    def poll(_r, w, x, _t):
        writable = [s for s in w if answer and answer(s.peer[1]) == "open"]
        failed = [s for s in x if answer and answer(s.peer[1]) == "refused"]
        return [], writable, failed

    calibration = []
    # Modelled lab capture counter: one calibration connection (12 packets), then SYN + RST per attempt.
    guard = PacketRateGuard(lambda: 12 * len(calibration) + 2 * len(log), clock=clock, sleep=clock.sleep)
    assert guard.calibrate(lambda: calibration.append(1))
    result = paced_connect_probe(TARGET, ports, guard=guard, clock=clock, sleep=clock.sleep, make_socket=make,
                                 poll=poll, **kw)
    return result, log, sockets


def max_in_any_second(times):
    times = sorted(times)
    return max(sum(1 for u in times if t <= u < t + 1.0) for t in times)


def test_paced_probe_refuses_anything_outside_the_lab_limits():
    made = []
    bad = [
        dict(target="127.77.0.10"), dict(target="10.0.0.1"), dict(target="8.8.8.8"),
        dict(ports=range(1, MAX_PORTS + 2)), dict(ports=[0]), dict(ports=[70000]),
        dict(per_second=PACED_MAX_CONNECTS_PER_SECOND + 1), dict(per_second=0), dict(max_seconds=61),
        dict(max_in_flight=0), dict(max_in_flight=MAX_IN_FLIGHT + 1), dict(wait=CONNECT_WAIT + 0.1),
    ]
    for case in bad:
        args = {"target": TARGET, "ports": HIGH_PORTS} | case
        with pytest.raises(LabSafetyError):
            paced_connect_probe(args.pop("target"), args.pop("ports"), guard=None,
                                make_socket=lambda: made.append(1), **args)
    assert made == []               # refusals happen before any socket exists


def test_paced_probe_meets_high_within_rate_and_concurrency_limits():
    result, log, sockets = run(per_second=20)
    assert result["attempted"] == 100 and log == [(TARGET, p) for p in HIGH_PORTS]
    offsets = result["attemptOffsets"]
    assert min(b - a for a, b in zip(offsets, offsets[1:])) >= 1 / 20 - 1e-9          # never faster than 20/s
    assert max_in_any_second(offsets) <= 20
    assert offsets[-1] < 5.0 and result["elapsedSeconds"] < 5.3                       # fits one 10 s window
    assert result["maxInFlightObserved"] <= math.ceil(20 * CONNECT_WAIT) + 1 <= MAX_IN_FLIGHT
    assert all(s.closed for s in sockets) and result["open"] == []
    # Worst-case packet model stays inside 100 packets/s; the expected model leaves a wide margin.
    assert max_in_any_second(offsets) * WORST_PACKETS_PER_ATTEMPT <= 80 <= PPS_LIMIT
    assert max_in_any_second(offsets) * EXPECTED_PACKETS_PER_ATTEMPT <= 40
    assert result["packetBudgetPerSecond"] == 80


def test_paced_probe_never_bursts_to_catch_up_when_the_in_flight_cap_binds():
    result, _, _ = run(per_second=20, max_in_flight=2)
    offsets = result["attemptOffsets"]
    assert result["maxInFlightObserved"] <= 2
    assert min(b - a for a, b in zip(offsets, offsets[1:])) >= 1 / 20 - 1e-9
    assert max_in_any_second(offsets) * WORST_PACKETS_PER_ATTEMPT <= PPS_LIMIT


def test_paced_probe_stops_at_max_seconds_and_closes_everything():
    result, _, sockets = run(per_second=20, max_seconds=1)
    assert result["attempted"] <= 21 and result["elapsedSeconds"] <= 1.1
    assert all(s.closed for s in sockets)


def test_paced_probe_classifies_answers_without_waiting():
    open_ports = {22010, 22050}
    result, _, sockets = run(answer=lambda p: "open" if p in open_ports else "refused", per_second=20)
    assert result["open"] == sorted(open_ports) and result["attempted"] == 100
    assert result["maxInFlightObserved"] == 1 and all(s.closed for s in sockets)


def frames_from(offsets, base, *, packets_per_attempt=EXPECTED_PACKETS_PER_ATTEMPT):
    rows = []
    for i, (off, port) in enumerate(zip(offsets, HIGH_PORTS)):
        t = base + off
        rows.append((t, kit.frame(SCANNER, TARGET, 50000 + i, port, flags=kit.SYN)))
        rows.append((t + 0.0005, kit.frame(TARGET, SCANNER, port, 50000 + i, flags=kit.RST | kit.ACK)))
        if packets_per_attempt == 4:
            rows.append((t + 0.15, kit.frame(SCANNER, TARGET, 50000 + i, port, flags=kit.SYN)))
            rows.append((t + 0.1505, kit.frame(TARGET, SCANNER, port, 50000 + i, flags=kit.RST | kit.ACK)))
    return rows


def lab_signals(rows, close_at):
    pipe = LiveIdsPipeline(source="lab_live", mask=str, evidence={"captureSession": "model"})
    rows = sorted(rows) + [(close_at, kit.frame(SCANNER, TARGET, 59999, 18080, flags=kit.SYN))]
    for record in kit.records(rows):
        pipe.observe(record)
    return [s for s in pipe.signals if s["detector"] == "portscan_behavior"]   # closed live, before finish()


@pytest.mark.parametrize("packets", [EXPECTED_PACKETS_PER_ATTEMPT, WORST_PACKETS_PER_ATTEMPT])
def test_paced_schedule_raises_one_live_high_signal_in_its_own_window(packets):
    result, _, _ = run(per_second=20)
    boundary = 1_800_000_000.0                               # multiple of the 10 s window
    rows = frames_from(result["attemptOffsets"], boundary + 0.3, packets_per_attempt=packets)
    per_second = max_in_any_second([t for t, _ in rows])
    assert per_second <= 20 * packets <= PPS_LIMIT
    signals = lab_signals(rows, boundary + PortScan.seconds + PortScan.grace + 0.5)
    assert len(signals) == 1
    sig = signals[0]
    assert sig["severity"] == "high" and sig["metrics"]["distinctProbedPorts"] == 100
    assert sig["source"] == "lab_live" and sig["window"]["seconds"] == 10
    start = sig["window"]["start"]
    assert all(start <= s["time"] < sig["window"]["end"] for s in sig["evidence"]["samples"])


def test_serial_schedule_cannot_reach_high_inside_one_window():
    # The serial probe blocks CONNECT_WAIT on each closed port: one attempt every 0.2 s.
    offsets = [i * CONNECT_WAIT for i in range(100)]
    boundary = 1_800_000_000.0
    signals = lab_signals(frames_from(offsets, boundary + 0.3), boundary + 35.5)
    assert signals and all(s["severity"] == "medium" for s in signals)
    assert max(s["metrics"]["distinctProbedPorts"] for s in signals) == 50


def test_default_lab_socket_factory_is_bound_to_the_lab_scanner():
    assert virtual_lab.paced_connect_probe.__kwdefaults__["make_socket"] is virtual_lab._lab_socket
    assert str(virtual_lab.LAB_SCANNER) == SCANNER
