"""DETECT-03A: capacity isolation, bounded state, recovery and explainable abstentions. Offline data only."""

from collections import Counter
import json
from pathlib import Path
import subprocess
from types import ModuleType

import pytest

import ids_testkit as kit
import live_alerts
import live_ids
from live_alerts import AlertEngine
from live_ids import LiveIdsPipeline
from test_detect03a_reproduction import HOST, T0, entries, peers, pipe, push

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ("10.9.", "203.0", "198.51", "00:", "02:02")


def by(p, name):
    return [s for s in p.signals if s["detector"] == name]


def ssh(start, count=12, client="10.9.0.44", spacing=0.5):
    return [(start + i * spacing, kit.frame(client, "10.9.0.22", 43000 + i, 22)) for i in range(count)]


def status_of(p):
    return p.status()["detectors"]["items"]


# ------------------------------------------------------------------ 1-3: isolation
def test_only_the_detector_that_lost_data_is_degraded(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_BEACON_KEYS", 50)
    windows = {}
    p = pipe(window_sink=lambda name, start, ok: windows.setdefault(name, []).append(ok))
    push(p, sorted(peers(200, T0 + 40, port=8080, spacing=0.05) + ssh(T0 + 41)))
    p.finish()
    assert not any(windows["beacon_periodicity"])
    # The UDP rule still waits for its 30 s of history; that is its own condition, not a capacity loss.
    assert all(all(ok) for name, ok in windows.items() if name not in ("beacon_periodicity", "udp_icmp_flood"))
    assert by(p, "auth_abuse_rate")[0]["dataQuality"]["status"] == "ok"
    counts = status_of(p)
    assert counts["beacon_periodicity"]["losses"] == {"connection_history": 151}      # 200 peers and the login server
    assert counts["auth_abuse_rate"]["capacityEvents"] == counts["portscan_behavior"]["capacityEvents"] == 0
    assert p.status()["capacityEvents"] == 151      # the total stays visible


def test_a_detector_over_its_own_limit_abstains_with_a_reason(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_STATE_ITEMS", 640)
    p = pipe()
    push(p, sorted(peers(2000, T0) + ssh(T0 + 0.5, spacing=0.1)))
    p.finish()
    sweep = by(p, "portscan_behavior")[0]
    assert sweep["dataQuality"]["flags"] == ["capacity_exceeded"]
    assert sweep["abstention"] == {"schema": live_ids.ABSTENTION_SCHEMA, "scope": "detector_capacity",
                                   "reasons": ["capacity_exceeded"]}
    login = by(p, "auth_abuse_rate")[0]
    assert login["dataQuality"]["status"] == "ok" and "abstention" not in login


def test_several_full_detectors_are_counted_separately(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_STATE_ITEMS", 640)
    monkeypatch.setattr(live_ids, "MAX_BEACON_KEYS", 50)
    p = pipe()
    push(p, peers(2000, T0))
    p.finish()
    counts = status_of(p)
    full = {n for n, c in counts.items() if c["capacityEvents"]}
    assert {"portscan_behavior", "beacon_periodicity", "single_source_flood"} <= full
    assert {"auth_abuse_rate", "dns_anomaly"}.isdisjoint(full)
    assert sum(c["capacityEvents"] for c in counts.values()) == p.capacity_events


# ------------------------------------------------------------------ 4, 8: shared faults still stop everyone
def test_a_shared_fault_still_degrades_every_detector():
    p = pipe()
    rows = sorted(kit.vertical_scan(start=T0 + 41) + ssh(T0 + 41, spacing=0.05))
    rows.insert(30, (T0 - 10, kit.frame("10.9.0.1", "10.9.0.2", 1, 2)))
    push(p, rows)
    p.finish()
    assert {s["detector"] for s in p.signals} == {"portscan_behavior", "auth_abuse_rate"}
    for s in p.signals:
        assert s["dataQuality"]["status"] == "degraded"
        assert s["abstention"]["scope"] == "general_data_quality"
    engine = AlertEngine(None)
    assert {engine.ingest(s)["decision"] for s in p.signals} == {"abstained"}


def test_cut_headers_still_degrade_every_detector_and_stay_the_main_reason(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_STATE_ITEMS", 25)
    p = pipe()
    cut = kit.frame("10.9.0.1", "10.9.0.2", 1, 2)[:40]
    push(p, sorted(kit.vertical_scan(ports=range(1000, 1100)) + [(T0 + i * 0.01, cut) for i in range(200)], key=lambda r: r[0]))
    p.finish()
    for s in p.signals:
        assert set(s["abstention"]["reasons"]) == {"capacity_exceeded", "incomplete_transport_headers"}
        assert s["abstention"]["scope"] == "general_data_quality"
    assert all(c["degradedWindows"] == c["windows"] for c in status_of(p).values() if c["windows"])


# ------------------------------------------------------------------ 5-7: limits, long runs, recovery
def test_the_budget_is_never_exceeded_and_is_given_back(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_STATE_ITEMS", 500)
    p = pipe()
    query = [(T0 + i * 0.002 + 0.0005, kit.frame(f"10.8.{i >> 8}.{i & 255}", "10.9.0.53", 30000 + i, 53, proto=17, payload=kit.dns_query(
        i, f"0123456789abcdef0123456789.s{i}.test"))) for i in range(2000)]
    for record in kit.records(sorted(peers(2000, T0, spacing=0.002) + query)):
        p.observe(record)
        assert 0 <= p.state_items <= 500 and p.state_items == sum(p.held.values())
        assert p.spare == sum(max(0, p.guarantee - h) for h in p.held.values())
    p.finish()
    assert p.state_items == 0 and not any(p.held.values())
    assert p.spare == p.guarantee * len(live_ids.BUDGETED)


def test_state_stays_flat_over_many_windows_of_pressure(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_STATE_ITEMS", 300)
    monkeypatch.setattr(live_ids, "MAX_BEACON_KEYS", 50)
    p, sizes = pipe(), []
    for minute in range(30):
        push(p, peers(700, T0 + minute * 60, first=minute * 700))
        sizes.append(sum(entries(state) for d in p.detectors for state, *_ in d.windows.values()))
    assert max(sizes[5:]) <= max(sizes[:5]) * 1.05
    assert all(len(d.windows) <= 2 for d in p.detectors)


def test_detectors_recover_when_the_pressure_ends(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_STATE_ITEMS", 640)
    p = pipe()
    push(p, peers(2000, T0) + kit.vertical_scan(start=T0 + 60))
    p.finish()
    assert [s["dataQuality"]["status"] for s in by(p, "portscan_behavior")] == ["degraded", "ok"]


@pytest.mark.parametrize(("idle", "lost"), [(7100, 1), (7300, 0)])
def test_only_a_peer_that_could_still_be_periodic_counts_as_lost(monkeypatch, idle, lost):
    """With at most 15 gaps, mean <= 3600 s and CV <= 0.1, no accepted run can hold a gap above 4,950 s."""
    monkeypatch.setattr(live_ids, "MAX_BEACON_KEYS", 2)
    p = pipe()
    push(p, [(T0, kit.frame(HOST, "203.0.113.1", 1, 80)), (T0 + idle, kit.frame(HOST, "203.0.113.2", 2, 80)),
             (T0 + idle, kit.frame(HOST, "203.0.113.3", 3, 80))])
    assert p.lost["beacon_periodicity"] == lost


def test_no_accepted_run_contains_a_gap_as_long_as_the_expiry():
    worst = max((g for g in range(3600, 7201, 10) for n in range(7, 16)
                 for gaps in [[(3600 * n - g) / (n - 1)] * (n - 1) + [g]]
                 if (sum((x - 3600) ** 2 for x in gaps) / n) ** 0.5 / 3600 <= live_ids.Beacon.MAX_CV), default=0)
    assert worst < 5000 < 2 * live_ids.Beacon.MAX_PERIOD


def test_the_udp_rule_still_abstains_right_after_a_loss(monkeypatch):
    monkeypatch.setattr(live_ids.UdpIcmpFlood, "MAX_CONVERSATIONS", 50)
    monkeypatch.setattr(live_ids.UdpIcmpFlood, "MIN_UDP_PPS", 50)
    p = pipe()
    push(p, [(T0 + 60 + i * 0.01, kit.frame(HOST, f"198.51.{i >> 8}.{i & 255}", 30000 + i, 9999, proto=17)) for i in range(300)])
    push(p, [(T0 + 70 + i * 0.005, kit.frame("203.0.113.9", "10.9.0.80", 5000, 7000, proto=17)) for i in range(2000)])
    p.finish()
    assert by(p, "udp_icmp_flood") == []
    assert status_of(p)["udp_icmp_flood"]["withheld"] == {"detector_capacity": 1}


# ------------------------------------------------------------------ evidence of one decision
def test_replies_to_peers_that_did_not_fit_withhold_the_udp_claim(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_DETAIL_ITEMS", 20)
    monkeypatch.setattr(live_ids.UdpIcmpFlood, "MIN_UDP_PPS", 50)
    rows = [(T0 + i, kit.frame(HOST, "10.9.0.2", 1, 2)) for i in (0, 40)]
    for i in range(600):
        t, peer = T0 + 50 + i * 0.01, f"203.0.{i >> 8}.{i & 255}"
        rows.append((t, kit.frame(peer, "10.9.0.80", 5000, 7000, proto=17)))
        if i % 2:
            rows.append((t + 0.001, kit.frame("10.9.0.80", peer, 7000, 5000, proto=17)))
    p = pipe()
    push(p, rows)
    p.finish()
    assert by(p, "udp_icmp_flood") == []
    assert p.status()["detectors"]["items"]["udp_icmp_flood"]["withheld"] == {"insufficient_evidence": 1}


@pytest.mark.parametrize(("own", "status"), [(True, "degraded"), (False, "ok")])
def test_a_forgotten_conversation_matters_only_to_its_own_host(monkeypatch, own, status):
    monkeypatch.setattr(live_ids.DistributedFlood, "MAX_CONTACTED", 100)
    monkeypatch.setattr(live_ids.DistributedFlood, "MIN_PACKETS", 300)
    target = "10.9.0.80"
    rows = [(T0, kit.frame("203.0.113.7", target, 1, 2, proto=17))]
    if own:      # the target asked this peer; many spoofed senders then push the memory out
        rows.append((T0 + 0.1, kit.frame(target, "203.0.113.8", 5, 6, proto=17)))
    rows += [(T0 + 1 + i * 0.01, kit.frame(f"198.51.{i >> 8}.{i & 255}", target, 5, 6, proto=17)) for i in range(400)]
    p = pipe()
    push(p, rows)
    p.finish()
    signal = by(p, "distributed_flood")[0]
    assert signal["dataQuality"]["status"] == status
    if own:
        assert signal["abstention"]["scope"] == "insufficient_evidence"


def test_a_forgotten_payload_matters_only_to_a_scan_that_probed_it(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_ESTABLISHED", 4)
    def run(answered):
        rows = kit.vertical_scan()
        if answered:
            rows.append((T0 + 1, kit.frame("10.9.0.66", "10.9.0.80", 40000, 1000, flags=kit.ACK | kit.PSH, payload=b"x")))
        rows += [(T0 + 2 + i * 0.01, kit.frame("10.9.0.20", f"10.9.2.{i + 1}", 42000 + i, 443, flags=kit.ACK | kit.PSH, payload=b"x"))
                 for i in range(20)]
        p = pipe()
        push(p, rows)
        p.finish()
        return by(p, "portscan_behavior")[0]["dataQuality"]["status"]
    assert (run(True), run(False)) == ("degraded", "ok")


def test_a_failed_login_burst_keeps_its_signal_and_a_small_client_is_not_guessed(monkeypatch):
    monkeypatch.setattr(live_ids.AuthAbuse, "MAX_TRACKED", 10)
    def reply(t, client, port, seq):
        data = bytearray(kit.frame("10.9.0.21", client, 21, port, flags=kit.ACK | kit.PSH, payload=b"530 Login incorrect.\r\n"))
        data[38:42] = seq.to_bytes(4, "big")
        return t, bytes(data)
    burst = [reply(T0 + i * 0.1, "10.9.0.45", 44000, i) for i in range(30)]
    p = pipe()
    push(p, burst)
    p.finish()
    assert p.signals[0]["dataQuality"]["status"] == "ok" and p.signals[0]["metrics"]["ftp530Replies"] == 30
    p = pipe()
    push(p, burst + [reply(T0 + 4 + i * 0.1, "10.9.0.46", 45000, 7) for i in range(8)])     # one reply, repeated
    p.finish()
    assert {s["_raw"]["src"] for s in p.signals if "_raw" in s} <= {"10.9.0.45"}
    assert len(p.signals) == 1 and p.signals[0]["dataQuality"]["status"] == "degraded"


# ------------------------------------------------------------------ 9-11: repeats, restart, old files
def test_repeats_and_restart_keep_the_counts_and_the_reasons(tmp_path, monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_STATE_ITEMS", 120)
    p = pipe()
    push(p, kit.vertical_scan(ports=range(1000, 1100)))
    p.finish()
    path = tmp_path / "alerts.json"
    engine = AlertEngine(path)
    assert [engine.ingest(s)["decision"] for s in (*p.signals, *p.signals)] == ["abstained", "duplicate_evidence"]
    again = AlertEngine(path)
    summary = again.summary()["alerts"]["offline_replay"]
    assert summary["abstentionReasons"] == {"general_data_quality": 0, "detector_capacity": 1,
                                            "insufficient_evidence": 0, "unattributed": 0}
    assert again.ingest(p.signals[0])["decision"] == "duplicate_evidence"
    assert again.shadow[0]["abstention"]["scope"] == "detector_capacity"
    fresh = pipe()               # a new session starts with empty tables and counters
    assert fresh.status()["capacityEvents"] == 0 and fresh.state_items == 0


def test_a_file_written_before_the_repair_still_loads_and_its_reasons_are_unknown_not_zero(tmp_path):
    p = pipe()
    push(p, kit.vertical_scan())
    p.finish()
    path = tmp_path / "alerts.json"
    engine = AlertEngine(path)
    engine.ingest(p.signals[0])
    saved = json.loads(path.read_text(encoding="utf-8"))
    del saved["abstentionReasons"]
    saved["decisions"]["offline_replay"]["abstained"] = 7
    path.write_text(json.dumps(saved), encoding="utf-8")
    old = AlertEngine(path)
    assert old.persist_errors == 0 and len(old.alerts) == 1
    assert old.summary()["alerts"]["offline_replay"]["abstentionReasons"]["unattributed"] == 7


# ------------------------------------------------------------------ 12, 13: privacy and absent values
def test_the_new_counters_carry_no_address_and_name_what_is_not_measured(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_STATE_ITEMS", 640)
    p = LiveIdsPipeline(source="offline_replay", mask=live_ids.hmac_mask(b"k" * 16), evidence={})
    push(p, peers(2000, T0) + kit.vertical_scan(start=T0 + 60))
    p.finish()
    text = json.dumps([p.status(), p.signals])
    assert not any(mark in text for mark in PRIVATE)
    counts = status_of(p)
    assert counts["beacon_periodicity"]["stateItems"] is None       # it does not use the shared budget
    good = next(s for s in p.signals if s["dataQuality"]["status"] == "ok")
    assert "abstention" not in good


# ------------------------------------------------------------------ 14: policies
def test_alert_policies_and_thresholds_are_unchanged():
    assert (live_alerts.COOLDOWN_SECONDS, live_alerts.RATE_WINDOW, live_alerts.RATE_PER_DETECTOR,
            live_alerts.RATE_GLOBAL) == (300.0, 60.0, 10, 30)
    assert (live_ids.MAX_STATE_ITEMS, live_ids.MAX_ESTABLISHED, live_ids.MAX_BEACON_KEYS) == (120_000, 65_536, 4_096)


def before():
    """The engine of the last commit before the repair."""
    try:
        source = subprocess.run(["git", "show", "ab8a4ce:deploy/professional-live/live_ids.py"], cwd=ROOT,
                                check=True, capture_output=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("needs the Git history")
    module = ModuleType("live_ids_before")
    exec(compile(source, "live_ids_before.py", "exec"), module.__dict__)
    return module


NEW_FIELDS = {"abstention"}


def test_thresholds_match_the_engine_before_the_repair():
    old = before()
    for cls in ("PortScan", "AuthAbuse", "Beacon", "DnsAnomaly", "OutboundVolume", "SingleSourceFlood",
                "UdpIcmpFlood", "DistributedFlood"):
        a, b = vars(getattr(old, cls)), vars(getattr(live_ids, cls))
        for name, value in a.items():
            if isinstance(value, (int, float)) and not name.startswith("__"):
                assert b[name] == value, (cls, name)
    assert old.DETECTORS == live_ids.DETECTORS


@pytest.mark.parametrize("cut", [False, True])
def test_without_capacity_pressure_the_signals_are_identical(cut):
    rows = kit.vertical_scan(start=T0) + kit.web_sessions(start=T0 + 20) + ssh(T0 + 45)
    rows += [(T0 + 60 + i * 60, kit.frame("10.9.0.55", "203.0.113.10", 44000 + i, 8080)) for i in range(20)]
    rows += [(T0 + 100 + i * 0.5, kit.frame("10.9.0.77", "10.9.0.53", 51000 + i, 53, proto=17, payload=kit.dns_query(
        i, f"{i:02d}23456789abcdefghijklmnop.t.tunnel-lab.test"))) for i in range(40)]
    rows += [(T0 + 200 + i * 0.002, kit.frame(f"198.51.100.{i % 60 + 1}", "10.9.0.80", 1000 + i, 80)) for i in range(4000)]
    rows += [(T0 + 300 + i * 0.0001, kit.frame("203.0.113.9", "10.9.0.80", 5000, 7000, proto=17)) for i in range(60_000)]
    rows.sort(key=lambda r: r[0])
    if cut:
        rows = [(t, d[:40] if i % 3 == 0 else d) for i, (t, d) in enumerate(rows)]
    out = []
    for module in (before(), live_ids):
        p = module.LiveIdsPipeline(source="offline_replay", mask=str, evidence={"inputSha256": "0" * 64})
        for record in kit.records(rows):
            p.observe(record)
        p.finish()
        out.append(sorted(json.dumps({k: v for k, v in s.items() if k not in NEW_FIELDS}, sort_keys=True) for s in p.signals))
        assert p.capacity_events == 0
    assert out[0] == out[1]
    if not cut:
        assert len(Counter(json.loads(s)["detector"] for s in out[1])) >= 6
