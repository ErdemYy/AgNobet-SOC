"""Evidence and alert integrity across every packet detector, and PortScan severity transitions.

Each scenario keeps the same traffic going into the next window, so a window closes only after newer matching
packets are already in the ring buffer: the situation in which an unbounded sampler leaks them. All data is
synthetic and fed straight into the pipeline; nothing is captured or sent.
"""

import hashlib

import pytest

import ids_testkit as kit
from live_alerts import COOLDOWN_SECONDS, AlertEngine, parse_iso
from live_ids import EVIDENCE_SAMPLES, PortScan, run_replay
from test_live_ids import SCENARIOS, feed, pipe

T0 = 1_700_000_000.0          # a multiple of 10 and 60: windows start exactly here


def seconds(iso):
    return parse_iso(iso).timestamp()


def assert_samples_inside_window(signal):
    first, last = signal["evidence"]["packetIndexRange"]
    start, end = seconds(signal["window"]["start"]), seconds(signal["window"]["end"])
    samples = signal["evidence"]["samples"]
    assert samples, (signal["detector"], signal["rule"])
    for s in samples:
        assert first is None or s["index"] >= first, (signal["detector"], s, first)
        assert last is None or s["index"] <= last, (signal["detector"], s, last)
        assert start <= seconds(s["time"]) <= end, (signal["detector"], s["time"], signal["window"])


# ------------------------------------------------------------------ continuing traffic, every detector
def vertical(start=T0):
    return kit.vertical_scan(start=start, ports=range(1000, 1098), spacing=0.2)       # 20 s, two windows


def horizontal(start=T0):
    return [(start + i * 0.2, kit.frame("10.9.0.66", f"10.9.2.{i + 1}", 42000 + i, 445, flags=kit.SYN))
            for i in range(98)]


def ssh(start=T0):
    return [(start + i * 4, kit.frame("10.9.0.44", "10.9.0.22", 43000 + i, 22, flags=kit.SYN)) for i in range(30)]


def dns(start=T0):
    rows = []
    for i in range(120):
        label = hashlib.sha256(f"chunk-{i}".encode()).hexdigest()[:32]
        rows.append((start + i, kit.frame("10.9.0.77", "10.9.0.53", 51000 + i, 53, proto=17,
                                          payload=kit.dns_query(i, f"{label}.t.tunnel-lab.test", 16))))
    return rows


def beacon(start=T0):
    return [(start + i * 60 + (0.5 if i % 2 else -0.5), kit.frame("10.9.0.55", "203.0.113.10", 44000 + i, 8080))
            for i in range(14)]


def flood(start=T0):
    return [(start + i * 0.004, kit.frame("10.9.0.90", "10.9.0.80", 30000 + i % 30000, 80, flags=kit.SYN))
            for i in range(5000)]                                                         # 20 s, two windows


@pytest.mark.parametrize("scenario, detector", [
    (vertical, "portscan_behavior"), (horizontal, "portscan_behavior"), (ssh, "auth_abuse_rate"),
    (dns, "dns_anomaly"), (beacon, "beacon_periodicity"), (flood, "single_source_flood"),
])
def test_samples_of_every_detector_stay_inside_their_own_window(scenario, detector):
    signals = [s for s in feed(pipe(), scenario()) if s["detector"] == detector]
    assert signals, detector
    for signal in signals:
        assert_samples_inside_window(signal)


@pytest.mark.skipif(not SCENARIOS.is_file(), reason="lab scenario PCAP not present")
def test_samples_stay_inside_their_window_on_the_labelled_scenario_capture():
    with SCENARIOS.open("rb") as stream:
        p = run_replay(stream, mask=str, evidence={"inputSha256": "lab"}, source="lab_simulation")
    assert {s["detector"] for s in p.signals} >= {"portscan_behavior", "auth_abuse_rate", "dns_anomaly",
                                                  "beacon_periodicity", "outbound_volume"}
    for signal in p.signals:
        if signal["evidence"]["samples"]:
            assert_samples_inside_window(signal)


# ------------------------------------------------------------------ PortScan severity transitions (deterministic)
def scan(ports, start=T0, answered=0):
    rows = kit.vertical_scan(start=start, ports=range(1000, 1000 + ports), spacing=0.01)
    for i in range(answered):
        rows.append((start + 0.5 + i * 0.001, kit.frame("10.9.0.66", "10.9.0.80", 40000 + i, 1000 + i,
                                                       flags=kit.ACK | kit.PSH, payload=b"x" * 10)))
    return [s for s in feed(pipe(), sorted(rows, key=lambda r: r[0])) if s["detector"] == "portscan_behavior"]


@pytest.mark.parametrize("ports, severity", [(19, None), (20, "medium"), (99, "medium"), (100, "high"), (400, "high")])
def test_portscan_severity_boundaries(ports, severity):
    signals = scan(ports)
    if severity is None:
        assert signals == []
        return
    assert len(signals) == 1 and signals[0]["severity"] == severity
    assert signals[0]["metrics"]["distinctProbedPorts"] == ports
    assert PortScan.MIN_PORTS == 20 and PortScan.HIGH == 100        # thresholds are not tuned by these tests


def test_portscan_confidence_rises_with_breadth_and_answered_share_suppresses():
    confidences = [scan(n)[0]["confidence"] for n in (20, 60, 100, 180)]
    assert confidences == sorted(confidences) and confidences[0] < confidences[-1] <= 0.95
    assert scan(40, answered=8)[0]["severity"] == "medium"       # 20 % answered: still a probe
    assert scan(40, answered=9) == []                            # > 20 % carried payload: not a scan


def test_horizontal_sweep_severity_boundaries():
    def sweep(hosts):
        rows = [(T0 + i * 0.01, kit.frame("10.9.0.66", f"10.9.{2 + i // 250}.{i % 250 + 1}", 42000 + i, 445))
                for i in range(hosts)]
        return [s for s in feed(pipe(), rows) if s["rule"] == "horizontal_tcp_sweep"]
    assert sweep(19) == []
    assert sweep(20)[0]["severity"] == "medium" and sweep(99)[0]["severity"] == "medium"
    assert sweep(100)[0]["severity"] == "high"


# ------------------------------------------------------------------ merge, dedup and cooldown
def engine_signal(ports, start):
    return scan(ports, start=start)[0]


def test_medium_then_high_upgrades_the_alert_to_one_coherent_high_window(tmp_path):
    engine = AlertEngine(tmp_path / "alerts.json")
    medium, high = engine_signal(40, T0), engine_signal(150, T0 + 60)
    alert_id = engine.ingest(medium)["alertId"]
    assert engine.ingest(high)["decision"] == "merged"
    alert = engine.get(alert_id)
    assert alert["severity"] == "high" and alert["metrics"]["distinctProbedPorts"] == 150
    assert alert["window"] == high["window"] and alert["reason"] == high["reason"]
    assert alert["conditions"] == high["conditions"] and alert["evidence"] == high["evidence"]
    assert alert["confidence"] == high["confidence"]
    assert alert["firstSeen"] == medium["firstSeen"] and alert["lastSeen"] == high["lastSeen"]
    assert alert["occurrences"] == 2
    assert alert["evidenceRefs"] == [medium["evidence"]["windowSha256"], high["evidence"]["windowSha256"]]
    assert_samples_inside_window(alert)


def test_out_of_order_window_never_moves_last_seen_back(tmp_path):
    engine = AlertEngine(tmp_path / "alerts.json")
    later, earlier = engine_signal(40, T0 + 60), engine_signal(40, T0)
    alert_id = engine.ingest(later)["alertId"]
    assert engine.ingest(earlier)["decision"] == "merged"
    alert = engine.get(alert_id)
    assert alert["lastSeen"] == later["lastSeen"] and alert["occurrences"] == 2


def test_duplicate_evidence_and_cooldown_are_preserved(tmp_path):
    engine = AlertEngine(tmp_path / "alerts.json")
    first = engine_signal(40, T0)
    alert_id = engine.ingest(first)["alertId"]
    assert engine.ingest(dict(first))["decision"] == "duplicate_evidence"
    assert engine.get(alert_id)["occurrences"] == 1
    inside = engine_signal(40, T0 + COOLDOWN_SECONDS - 20)
    assert engine.ingest(inside) == {"decision": "merged", "alertId": alert_id}
    outside = engine_signal(40, T0 + 2 * COOLDOWN_SECONDS + 60)
    result = engine.ingest(outside)
    assert result["decision"] == "alerted" and result["alertId"] != alert_id
    assert engine.summary()["alerts"]["offline_replay"]["total"] == 2


def test_samples_never_exceed_the_evidence_budget():
    for signal in scan(400):
        assert len(signal["evidence"]["samples"]) <= EVIDENCE_SAMPLES
