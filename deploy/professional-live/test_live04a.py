"""LIVE-04A: faults seen in the LIVE-03 observation, reproduced offline. Packets exist in memory
only."""

import ipaddress
import threading
import time
from datetime import UTC, datetime, timedelta

import capture
import capture_quality
import ids_testkit as kit
import pytest
from capture_quality import CLOCK_TOLERANCE, QualityMonitor, ReadingError, RuntimeQuality, Sample
from test_detect03a_reproduction import T0, pipe, push
from test_live_network import server  # noqa: F401 - fixture

NOW = datetime(2026, 12, 22, 11, 20, tzinfo=UTC)
OWN, PEER = "10.9.0.20", "10.9.0.53"


def status(last):
    """What the engine reports, with the newest packet stamped `last` seconds after NOW."""
    return {
        "capacityTelemetry": None,
        "parseErrors": 0,
        "liveIds": {
            "latencyMs": {},
            "capacityEvents": 0,
            "errors": 0,
            "lastPacketAt": (NOW + timedelta(seconds=last)).isoformat(),
        },
    }


# -------------------------------------------------------- B13: the reading, not the sensor, failed
def reader(last):
    q = RuntimeQuality(lambda: status(last[0]), clock=lambda: NOW + timedelta(seconds=last[1]))
    q.start("live")
    return q


def test_a_packet_stamped_just_after_the_reading_is_age_zero_and_counted():
    state = [0.0055, 0.0]  # 5.5 ms ahead: the largest offset measured on this computer
    q = reader(state)
    q.tick("running")
    view = q.snapshot()
    assert view["health"] != "unavailable"
    assert view["providerFailures"] == 0
    assert not view["coverageUncertain"]
    assert view["sample"]["dataAgeSeconds"] == 0.0
    assert q.diagnostics()["clockAhead"] == {"readings": 1, "maxMs": 5.5}
    state[:] = [0.5, 1.0]
    q.tick("running")
    assert q.snapshot()["sample"]["dataAgeSeconds"] == 0.5
    assert q.diagnostics()["clockAhead"]["readings"] == 1


def test_a_data_time_beyond_the_tolerance_is_still_refused_and_named():
    state = [CLOCK_TOLERANCE.total_seconds() + 0.001, 0.0]
    q = reader(state)
    q.tick("running")
    view, why = q.snapshot(), q.diagnostics()
    assert view["health"] == "unavailable"
    assert view["sample"] is None
    assert view["coverageUncertain"]
    assert why["failures"] == 1
    assert why["failureReasons"] == {"data_time_ahead": 1}
    assert why["lastFailureAt"]
    state[:] = [1.0, 1.2]  # the next good reading ends the outage, the session keeps the mark
    q.tick("running")
    assert q.snapshot()["health"] != "unavailable"
    assert q.snapshot()["coverageUncertain"]


def test_the_exact_limits_still_count_as_good():
    """One second ahead is accepted and five seconds old is not stale; one millisecond more is."""
    for last, health in ((1.0, None), (1.001, "unavailable"), (-5.0, None), (-5.001, "stale")):
        q = reader([last, 0.0])
        q.tick("running")
        got = q.snapshot()["health"]
        assert got == health if health else got not in ("unavailable", "stale")


def test_the_stale_limit_is_not_moved():
    for age, health in ((4.9, False), (5.1, True)):
        q = reader([-age, 0.0])
        q.tick("running")
        assert (q.snapshot()["health"] == "stale") is health


def test_diagnostics_hold_no_text_from_the_failure():
    q = RuntimeQuality(
        lambda: (_ for _ in ()).throw(OSError("secret 192.0.2.7")), clock=lambda: NOW
    )
    q.start("live")
    q.tick("running")
    assert q.diagnostics()["failureReasons"] == {"OSError": 1}
    assert "192.0.2.7" not in str(q.diagnostics())


def test_every_refused_reading_has_its_own_word():
    with pytest.raises(ReadingError) as e:
        QualityMonitor(lambda: Sample.from_status("", NOW, status(0)), stale_seconds=5).poll()
    assert e.value.code == "invalid_session"


@pytest.mark.skipif(capture_quality.sys.platform != "win32", reason="Windows clock")
def test_the_session_clock_is_not_behind_the_packet_clock():
    import ctypes
    from ctypes import wintypes

    def precise():
        ft = wintypes.FILETIME()
        ctypes.windll.kernel32.GetSystemTimePreciseAsFileTime(ctypes.byref(ft))
        ticks = (ft.dwHighDateTime << 32) | ft.dwLowDateTime
        return datetime(1601, 1, 1, tzinfo=UTC) + timedelta(microseconds=ticks // 10)

    for _ in range(200):
        before = precise()
        assert capture_quality._utc_now() >= before - timedelta(microseconds=1)


def test_a_slow_network_check_does_not_delay_the_sensor_reading(server, monkeypatch):  # noqa: F811
    """The guard asks Windows for the network every 10 s; that took 1.8 to 2.6 s here."""
    srv = server[0]
    release, entered, ticks = threading.Event(), threading.Event(), []
    monkeypatch.setattr(srv, "live_guard", lambda: (entered.set(), release.wait(10)))
    monkeypatch.setattr(srv.capture, "quality_tick", lambda: ticks.append(time.monotonic()))
    try:
        assert entered.wait(5)
        ticks.clear()
        time.sleep(2.5)
        assert len(ticks) >= 2
    finally:
        release.set()


def test_a_broken_reading_loop_stops_the_capture(server, monkeypatch):  # noqa: F811
    srv, stopped = server[0], threading.Event()
    monkeypatch.setattr(
        srv.capture,
        "stop",
        lambda reason=None, *_: stopped.set() if reason == "guard_unavailable" else None,
    )

    def broken():
        raise AssertionError

    monkeypatch.setattr(srv.capture, "quality_tick", broken)
    assert stopped.wait(5)
    assert srv.quality_error == "AssertionError"


# ---------------------------------------------------------------- B11, B12 and the direction split
@pytest.fixture
def cap():
    c = capture.Capture()
    c.state, c.started = "running", time.monotonic() - 30
    return c


def see(c, src, dst, *, now=None, sport=40000, dport=443, wire=100):
    frame = kit.frame(src, dst, sport, dport)
    c.observe((time.time(), wire, frame), {ipaddress.ip_address(OWN)}, now or time.monotonic())


def test_a_full_endpoint_table_is_not_a_total(cap, monkeypatch):
    monkeypatch.setattr(capture, "MAX_DEVICES", 8)
    for n in range(7):
        see(cap, OWN, f"9.9.9.{n + 1}")
    d = cap.telemetry(True)["devices"]
    assert (d["count"], d["unique"], d["evicted"], d["capacity"]) == (8, 8, 0, 8)
    assert d["peerByClass"] == {"public": 7}
    assert d["local"] == 1
    see(cap, OWN, PEER)
    d = cap.telemetry(False)["devices"]
    assert d["count"] == 8
    assert d["evicted"] == 1
    assert d["unique"] is None
    assert "items" not in d
    assert d["peerByClass"]["private"] == 1


def test_the_series_names_its_last_completed_second(cap):
    now = time.monotonic()
    see(cap, OWN, PEER, now=now - 5)
    through = cap.telemetry(True)["seriesThrough"]
    assert int(now) - 1 <= through <= int(time.monotonic()) - 1
    cap.state = "stopped"
    assert cap.telemetry(True)["seriesThrough"] is None


def test_direction_parts_add_up_to_the_session_total(cap):
    for _ in range(3):
        see(cap, OWN, PEER, wire=100)
    see(cap, PEER, OWN, wire=1500)
    see(cap, OWN, OWN, wire=60)
    way = cap.telemetry(True)["direction"]
    assert way == {
        "outbound": {"packets": 3, "bytes": 300},
        "inbound": {"packets": 1, "bytes": 1500},
        "internal": {"packets": 1, "bytes": 60},
    }
    assert sum(v["packets"] for v in way.values()) == cap.packets
    assert sum(v["bytes"] for v in way.values()) == cap.bytes
    assert capture.Capture().telemetry(True)["direction"] is None


def test_each_measured_second_says_how_much_came_in_and_went_out(cap):
    at = time.monotonic() - 3
    see(cap, OWN, PEER, now=at)
    see(cap, PEER, OWN, now=at)
    see(cap, PEER, OWN, now=at)
    view = cap.telemetry(True)
    second = view["series"][0]
    way = view["bucketWays"][second["t"]]
    assert way["inboundBytes"] == 2 * way["outboundBytes"] > 0
    assert way["inboundBytes"] + way["outboundBytes"] == second["bytes"]
    assert set(second) == {"t", "packets", "bytes", "offset"}  # version 1 stays as it was


def test_exactly_256_addresses_are_a_total_and_the_257th_makes_it_a_lower_bound(cap):
    """The real limit. Full is not the same as refused: only an entry that had to leave makes the
    total unknown."""
    assert capture.MAX_DEVICES == 256
    for n in range(255):
        see(cap, OWN, f"9.9.{n // 250}.{n % 250 + 1}")
    d = cap.telemetry(True)["devices"]
    assert (d["count"], d["unique"], d["evicted"]) == (256, 256, 0)
    see(cap, OWN, "9.9.9.9")
    d = cap.telemetry(True)["devices"]
    assert (d["count"], d["unique"], d["evicted"], d["capacity"]) == (256, None, 1, 256)
    assert d["local"] + d["peer"] == d["count"]  # what is shown, not how many devices exist


def test_a_packet_of_neither_direction_is_not_forced_into_one(cap):
    see(cap, "10.9.0.77", PEER)  # not this computer's traffic: not counted at all
    assert cap.packets == 0
    assert cap.telemetry(True)["direction"]["internal"]["packets"] == 0


def test_a_new_session_keeps_nothing_of_the_previous_one(cap):
    see(cap, OWN, PEER, now=time.monotonic() - 3)
    assert cap.telemetry(True)["series"]
    cap.state = "stopped"
    ended = cap.telemetry(True)
    assert ended["series"]
    assert ended["seriesThrough"] is None
    cap.reset()
    view = cap.telemetry(True)
    assert view["series"] == []
    assert view["direction"] is None
    assert view["devices"]["count"] == 0


def test_the_unfinished_second_is_not_reported(cap):
    now = time.monotonic()
    see(cap, OWN, PEER, now=now + 5)  # a second that is not over yet
    view = cap.telemetry(True)
    assert view["series"] == []
    assert view["seriesThrough"] < int(now + 5)


# ------------------------------------------------------------------ B13: other causes stay apart
def test_a_real_clock_step_is_refused_and_a_step_back_reads_as_stale():
    for step, health in ((3600.0, "unavailable"), (-3600.0, "stale")):
        state = [0.0, 0.1]
        q = reader(state)
        q.tick("running")
        assert q.snapshot()["health"] not in ("unavailable", "stale")
        state[:] = [1.0 + step, 1.1]  # packets carry the new wall clock, the reading does not
        q.tick("running")
        assert q.snapshot()["health"] == health
        assert q.diagnostics()["failureReasons"] == ({"data_time_ahead": 1} if step > 0 else {})


def test_a_silent_provider_is_a_failed_reading_not_a_loss_of_packets():
    q = RuntimeQuality(lambda: None, clock=lambda: NOW)
    q.start("live")
    q.tick("running")
    view = q.snapshot()
    assert view["health"] == "unavailable"
    assert view["sample"] is None
    assert view["captureLoss"] is None


def test_losses_that_cannot_be_measured_stay_null():
    q = reader([0.0, 0.0])
    q.tick("running")
    counters = q.snapshot()["sample"]["counters"]
    assert counters["kernelDropped"] is None
    assert counters["interfaceDropped"] is None
    assert {"kernelDropped", "interfaceDropped"} <= set(q.snapshot()["sample"]["unavailable"])


# -------------------------------------------- B14: what the single-source rule can and cannot tell
SYN, SYNACK, ACK, FINACK = 0x02, 0x12, 0x10, 0x11


def exchanges(count, *, port, kind):
    """`count` connection starts in under 10 s: answered and closed, or never answered."""
    rows = []
    for i in range(count):
        at, sport = T0 + i * 0.012, 20000 + i
        out = lambda flags, d, s=sport, a=at: (a + d, kit.frame(OWN, PEER, s, port, flags=flags))  # noqa: E731
        back = lambda flags, d, s=sport, a=at: (a + d, kit.frame(PEER, OWN, port, s, flags=flags))  # noqa: E731
        if kind == "completed":
            rows += [
                out(SYN, 0),
                back(SYNACK, 0.001),
                out(ACK, 0.002),
                out(ACK, 0.003),
                back(ACK, 0.004),
                out(FINACK, 0.005),
                back(FINACK, 0.006),
                out(ACK, 0.007),
            ]
        else:
            rows += [out(SYN, d / 1000) for d in range(5)]
    return sorted(rows, key=lambda r: r[0])


def flood(rows):
    p = pipe()
    push(p, rows)
    push(p, [(T0 + 25, kit.frame(OWN, "10.9.0.99", 1, 2))])
    return [s for s in p.signals if s["detector"] == "single_source_flood"]


@pytest.mark.parametrize("port", [53, 443])
def test_answered_short_connections_and_unanswered_starts_look_the_same_to_the_rule(port):
    """The present rule counts one direction. It does not see replies, so its alert cannot tell the
    two apart."""
    completed, repeated = (
        flood(exchanges(700, port=port, kind="completed")),
        flood(exchanges(700, port=port, kind="silent")),
    )
    assert completed
    assert repeated
    assert {s["severity"] for s in completed} == {s["severity"] for s in repeated}


def test_the_port_plays_no_part_in_the_rule():
    a, b = (flood(exchanges(700, port=p, kind="completed"))[0] for p in (53, 8443))
    assert a["severity"] == b["severity"]
    assert a["attackType"] == b["attackType"]


def test_few_short_connections_stay_below_the_rule():
    assert flood(exchanges(90, port=53, kind="completed")) == []


# ---------------------------------------- MASTER-04 B13: one session through every kind of trouble
def test_a_session_through_drift_delay_a_clock_step_and_an_outage():
    """Drift and delay are not faults, a clock step and an outage are; no step invents or loses a
    count."""
    packets, clock, down = [0.0], [0.0], [False]
    counts = {"parseErrors": 0, "capacity": 0}

    def provider():
        if down[0]:
            raise OSError("sensor is gone")
        view = status(packets[0])
        view["parseErrors"] = counts["parseErrors"]
        view["liveIds"]["capacityEvents"] = counts["capacity"]
        return view

    q = RuntimeQuality(provider, clock=lambda: NOW + timedelta(seconds=clock[0]))
    q.start("live")
    seen = []

    def read(at, packet, *, parse=0, capacity=0):
        clock[0], packets[0] = at, packet
        counts["parseErrors"] += parse
        counts["capacity"] += capacity
        q.tick("running")
        view = q.snapshot()
        sample = view["sample"]
        seen.append((view["health"], view["providerFailures"], view["coverageUncertain"]))
        return sample and (
            sample["counters"]["parseErrors"],
            sample["counters"]["idsCapacityEvents"],
            sample["deltas"]["parseErrors"],
            sample["counters"]["kernelDropped"],
            view["captureLoss"],
        )

    # Ten readings; the packet clock runs 0.1 ms per second faster than the reading's.
    for i in range(1, 11):
        got = read(i, i + i * 1e-4, parse=1)
        assert got == (i, 0, None if i == 1 else 1, None, None)
    assert {row[1:] for row in seen} == {(0, False)}  # drift alone: no failure, no doubt
    assert q.diagnostics()["clockAhead"] == {"readings": 10, "maxMs": 1.0}
    assert read(13.0, 10.5, parse=2) == (12, 0, 2, None, None)  # delayed, not stale yet
    assert read(16.0, 10.6)[0] == 12
    assert seen[-1] == ("stale", 0, False)
    assert read(17.0, 17.0, capacity=3)[1] == 3
    assert seen[-1][0] == "degraded"
    assert read(18.0, 3618.0) is None
    assert seen[-1] == ("unavailable", 1, True)
    assert q.diagnostics()["failureReasons"] == {"data_time_ahead": 1}
    down[0] = True
    assert read(19.0, 19.0) is None
    assert seen[-1] == ("unavailable", 2, True)
    down[0] = False
    back = read(20.0, 20.0, parse=1)
    assert back == (
        13,
        3,
        None,
        None,
        None,
    )  # totals go on; no difference is claimed over the outage; loss stays unknown
    assert seen[-1][1:] == (2, True)
    assert seen[-1][0] != "unavailable"
    assert q.diagnostics()["failureReasons"] == {"data_time_ahead": 1, "OSError": 1}
