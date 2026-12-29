"""DETECT-03A: the faults found by AI-02A and by reading the engine, each reproduced offline.

Every test here failed on the engine of commit ab8a4ce before the engine was changed. Records are built in
memory; nothing is sent or captured.
"""

import ids_testkit as kit
import live_ids
from live_ids import LiveIdsPipeline

T0 = 1_700_000_000.0        # a multiple of 10 and 20, not of 60: 60 s windows start at T0 + 40
HOST = "10.9.0.66"


def pipe(**kw):
    return LiveIdsPipeline(source="offline_replay", mask=str, evidence={"inputSha256": "0" * 64}, **kw)


def detector(p, name):
    return next(d for d in p.detectors if d.name == name)


def push(p, rows):
    for record in kit.records(rows):
        p.observe(record)


def entries(value):
    """Everything stored under one object: nested dictionaries, sets, queues and lists."""
    if isinstance(value, dict):
        return len(value) + sum(entries(v) for v in value.values())
    if isinstance(value, (list, tuple, set, frozenset)) or hasattr(value, "maxlen"):
        return len(value) + sum(entries(v) for v in value if isinstance(v, (dict, list, tuple, set)))
    return 0


def peers(count, start, *, port=80, spacing=0.001, first=0):
    """One connection start to each of many peers."""
    return [(start + i * spacing, kit.frame(HOST, f"203.{(first + i) >> 16 & 255}.{(first + i) >> 8 & 255}.{(first + i) & 255}",
                                            20000 + i % 40000, port)) for i in range(count)]


def test_a_full_beacon_table_does_not_silence_the_port_scan_rule(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_BEACON_KEYS", 50)
    p = pipe()
    push(p, peers(200, T0, port=8080, spacing=0.01) + kit.vertical_scan(src="10.9.0.44", start=T0 + 3))
    p.finish()
    vertical = [s for s in p.signals if s["rule"] == "vertical_tcp_probe"]
    assert len(vertical) == 1
    assert vertical[0]["dataQuality"]["status"] == "ok"


def test_scan_tables_stop_growing_when_the_budget_is_spent(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_STATE_ITEMS", 300)
    p = pipe()
    push(p, peers(3000, T0))
    state = detector(p, "portscan_behavior").windows[int(T0 // 10)][0]
    # vertical and horizontal keys, their members, and two "last" references for each stored probe
    assert entries(state) <= 3 + 6 * 300 + 10


def test_the_beacon_window_does_not_remember_evicted_peers(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_BEACON_KEYS", 50)
    p = pipe()
    push(p, peers(2000, T0))
    beacon = detector(p, "beacon_periodicity")
    assert len(beacon.history) == 50
    assert all(len(state["touched"]) <= 50 for state, *_ in beacon.windows.values())


def test_dns_suffixes_and_clients_are_bounded(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_STATE_ITEMS", 300)
    p = pipe()
    label = "0123456789abcdef0123456789"
    push(p, [(T0 + i * 0.001, kit.frame(f"10.8.{i >> 8}.{i & 255}" if i % 2 else HOST, "10.9.0.53", 30000 + i, 53, proto=17,
                                        payload=kit.dns_query(i, f"{label}.s{i}.test"))) for i in range(3000)])
    state = next(iter(detector(p, "dns_anomaly").windows.values()))[0]
    assert entries(state) <= 1000


def test_a_refused_dns_item_is_not_given_back(monkeypatch):
    """The scan holds the whole budget; a DNS client that got nothing must not release anything."""
    monkeypatch.setattr(live_ids, "MAX_STATE_ITEMS", 20)
    p = pipe()
    push(p, peers(60, T0 + 38.0))             # fills the budget; the scan window T0+30 closes at T0+45
    push(p, [(T0 + 39.0 + i / 100, kit.frame(f"10.8.0.{i + 1}", "10.9.0.53", 30000 + i, 53, proto=17,
                                             payload=kit.dns_query(i, "0123456789abcdef0123456789.a.test"))) for i in range(5)])
    held = p.state_items
    detector(p, "dns_anomaly").advance(T0 + 41)
    assert p.state_items == held


def test_the_udp_rule_recovers_after_its_conversation_table_was_full(monkeypatch):
    monkeypatch.setattr(live_ids.UdpIcmpFlood, "MAX_CONVERSATIONS", 50)
    monkeypatch.setattr(live_ids.UdpIcmpFlood, "MIN_UDP_PPS", 50)
    p = pipe()
    push(p, [(T0 + i * 0.01, kit.frame(HOST, f"198.51.{i >> 8}.{i & 255}", 30000 + i, 9999, proto=17)) for i in range(300)])
    push(p, [(T0 + 600 + i * 0.005, kit.frame("203.0.113.9", "10.9.0.80", 5000, 7000, proto=17)) for i in range(2000)])
    p.finish()
    assert [s["rule"] for s in p.signals] == ["unanswered_udp_rate"]
    assert p.signals[0]["dataQuality"]["status"] == "ok"


def test_the_list_of_kept_signals_is_bounded(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_KEPT_SIGNALS", 5, raising=False)
    seen = []
    p = pipe(sink=seen.append)
    for n in range(12):
        push(p, kit.vertical_scan(src=f"10.9.1.{n + 1}", start=T0 + n * 20))
    p.finish()
    assert len(seen) == p.status()["signals"] == 12   # every signal still reached the alert engine
    assert len(p.signals) == 5


def test_one_detector_cannot_use_up_the_whole_shared_budget(monkeypatch):
    """A sweep that fills the shared budget must not leave the login rule without room for its own evidence."""
    monkeypatch.setattr(live_ids, "MAX_STATE_ITEMS", 640)
    p = pipe()
    push(p, peers(2000, T0))
    push(p, [(T0 + 3 + i * 0.1, kit.frame("10.9.0.44", "10.9.0.22", 43000 + i, 22)) for i in range(12)])
    p.finish()
    login = [s for s in p.signals if s["detector"] == "auth_abuse_rate"]
    assert [s["dataQuality"]["status"] for s in login] == ["ok"]
