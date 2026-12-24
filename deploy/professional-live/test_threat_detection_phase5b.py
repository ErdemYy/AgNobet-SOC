"""Faz 5B: offline tests for the UDP/ICMP flood candidate detector.

Deterministic byte fixtures only. No packet is sent, no capture is started and no raw PCAP is written.
"""

import ids_testkit as kit
import live_ids
from live_ids import DETECTORS, LiveIdsPipeline, UdpIcmpFlood

W0 = 1_800_000_000.0           # aligned to a 10 s window
TARGET = "10.9.0.10"
FLOOD_AT = W0 + 40             # after the 30 s conversation history
N = UdpIcmpFlood.MIN_UDP_PPS * UdpIcmpFlood.seconds + 500


def run(rows, local=None):
    p = LiveIdsPipeline(source="offline_replay", mask=str, evidence={"inputSha256": "0" * 64}, keep_raw=True, local=local)
    for record in kit.records(sorted(rows, key=lambda r: r[0])):
        p.observe(record)
    p.finish()
    flood = next(d for d in p.detectors if isinstance(d, UdpIcmpFlood))
    return [s for s in p.signals if s["detector"] == "udp_icmp_flood"], flood


def history():
    """Light background so the detector has seen the network for longer than its history window."""
    return [(W0 + i, kit.frame("10.9.0.20", "10.9.0.30", 40000, 53, proto=17, payload=b"q" * 20)) for i in range(0, 45, 3)]


def spread(n, start=FLOOD_AT, seconds=9.0):
    return [start + seconds * i / n for i in range(n)]


def udp_flood(n=N, sources=10, start=FLOOD_AT):
    return [(t, kit.frame(f"10.9.1.{i % sources + 1}", TARGET, 1024 + i % 100, 80, proto=17, payload=b"A" * 18))
            for i, t in enumerate(spread(n, start))]


def test_unanswered_udp_flood_is_an_unverified_candidate_without_tcp_syn() -> None:
    signals, _ = run(history() + udp_flood())
    assert [(s["rule"], s["gate"]) for s in signals] == [("unanswered_udp_rate", "live_candidate")]
    s = signals[0]
    assert s["_raw"]["dst"] == TARGET and s["metrics"]["visibleSources"] == 10 and s["metrics"]["udpReplies"] == 0
    assert s["metrics"]["shadowOnly"] is False
    assert s["mitre"] == ["T1498.001"]
    assert {c["metric"]: c["met"] for c in s["conditions"]} == {
        "packets_per_second": True, "protocol_share": True, "reply_ratio": True, "distinct_source_tuples": True}


def test_quic_style_download_the_target_opened_is_not_a_flood():
    client, server = TARGET, "198.51.100.7"
    rows = history() + [(FLOOD_AT - 1, kit.frame(client, server, 50000, 443, proto=17, payload=b"I" * 40))]
    for i, t in enumerate(spread(N)):
        rows.append((t, kit.frame(server, client, 443, 50000, proto=17, payload=b"D" * 40)))
        if i % 25 == 0:   # sparse ACKs: the reply ratio alone would be well under 2 %
            rows.append((t, kit.frame(client, server, 50000, 443, proto=17, payload=b"a" * 20)))
    signals, _ = run(rows)
    assert signals == []


def test_answered_dns_load_is_not_a_flood():
    rows = history()
    for i, t in enumerate(spread(N)):
        peer = f"10.9.2.{i % 200 + 1}"
        rows.append((t, kit.frame(peer, TARGET, 30000 + i % 1000, 53, proto=17, payload=b"q" * 20)))
        rows.append((t, kit.frame(TARGET, peer, 53, 30000 + i % 1000, proto=17, payload=b"r" * 40)))
    signals, _ = run(rows)
    assert signals == []


def test_rtp_like_stream_below_the_rate_floor_is_not_a_flood():
    rows = history() + [(t, kit.frame("10.9.3.5", TARGET, 5004, 5004, proto=17, payload=b"R" * 160))
                        for t in spread(2_200 * 10)]
    signals, _ = run(rows)
    assert signals == []


def test_multicast_and_broadcast_destinations_are_ignored():
    rows = history()
    for t in spread(N):
        rows.append((t, kit.frame("10.9.4.1", "239.1.1.1", 5000, 5000, proto=17, payload=b"M" * 100)))
    rows += [(t, kit.frame("10.9.4.2", "255.255.255.255", 68, 67, proto=17, payload=b"B" * 30)) for t in spread(N // 5)]
    signals, _ = run(rows)
    assert signals == []


def test_icmp_flood_is_a_separate_rule():
    rows = history() + [(t, kit.frame(f"10.9.5.{i % 3 + 1}", TARGET, 0, 0, proto=1, payload=b"p" * 24))
                        for i, t in enumerate(spread(UdpIcmpFlood.MIN_ICMP_PPS * 10 + 100))]
    signals, _ = run(rows)
    assert [s["rule"] for s in signals] == ["icmp_rate"]


def test_abstains_before_conversation_history_exists():
    signals, flood = run(udp_flood(start=W0))
    assert signals == []
    assert flood.abstentions and flood.abstentions[0][1] == "unanswered_udp_rate"
    assert "conversation_history_warmup" in flood.abstentions[0][2]


def test_abstains_on_incomplete_udp_headers():
    def truncated(frame):   # IPv4 total length larger than the frame: the UDP length cannot be verified
        return frame[:16] + (len(frame) - 14 + 400).to_bytes(2, "big") + frame[18:]
    rows = history() + [(t, truncated(f)) for t, f in udp_flood()]
    signals, flood = run(rows)
    assert signals == []
    assert any("incomplete" in "".join(reasons) for _, _, reasons in flood.abstentions)


def test_single_source_flood_still_needs_tcp_syn_and_matrix_stays_candidate() -> None:
    p = LiveIdsPipeline(source="offline_replay", mask=str, evidence={}, keep_raw=True)
    for record in kit.records(sorted(history() + udp_flood(sources=1), key=lambda r: r[0])):
        p.observe(record)
    p.finish()
    assert not [s for s in p.signals if s["detector"] == "single_source_flood"]
    assert [s["rule"] for s in p.signals if s["detector"] == "udp_icmp_flood"] == ["unanswered_udp_rate"]
    spec = DETECTORS["udp_icmp_flood"]
    assert spec["gate"] == "live_candidate" and spec["liveAlert"] is True
    assert {n for n, s in DETECTORS.items() if s["liveAlert"]} == {"portscan_behavior", "auth_abuse_rate", "beacon_periodicity", "dns_anomaly", "outbound_volume", "single_source_flood", "udp_icmp_flood", "distributed_flood"}
    assert live_ids.UdpIcmpFlood.seconds == 10


# ------------------------------------------------------------------ offline SOC: horizontal port scan (Zeek conn.log)
import soc_engine  # noqa: E402
from soc_engine import _correlate_incidents, _det_uuid, _run_detectors  # noqa: E402

LAB_RUN = soc_engine.REPO_ROOT / "data" / "e2e-test" / "runs" / "ed147e2d03dc43b58c31e93847e42f47"


def _flow(src, dst, port, at, state):
    return {"id": f"flow-{src}-{dst}-{port}-{at}", "engine": "zeek", "kind": "flow", "origin": "lab_simulation",
            "observed_at": f"2026-02-01T09:{int(at) // 60:02d}:{at % 60:06.3f}Z", "src_ip": src, "dst_ip": dst,
            "dst_port": port, "transport": "tcp", "attributes": {"conn_state": state},
            "provenance": {"sensor_id": "s"}, "run_id": "r"}


def _hscans(signals):
    return [s for s in signals if s["rule"] == "horizontal_port_scan"]


def test_labelled_fixture_horizontal_scan_is_found_and_browsing_is_not():
    events = soc_engine._parse_run_events(LAB_RUN)[1]
    signals = _run_detectors(events)[0]
    found = _hscans(signals)
    assert [(s["src_ip"], s["dst_port"]) for s in found] == [("10.30.0.66", 445)]   # scenario 2
    s = found[0]
    assert s["context"]["metrics"]["distinct_dst_hosts"] == 30 and s["context"]["metrics"]["unanswered_or_rejected"] == 30
    assert s["dst_ip"] is None and s["entity_kind"] == "ip_port" and s["mitre_techniques"] == ["T1046"]
    assert s["id"] == _det_uuid("signal:port_scan:hscan:10.30.0.66:tcp/445")
    assert s["evidence_count"] == 30 and len(set(s["evidence_ids"])) == 30
    # The vertical rule is unchanged and still separate.
    assert sorted(x["rule"] for x in signals if x["src_ip"] == "10.30.0.66" and x["detector"] == "port_scan") == [
        "horizontal_port_scan", "vertical_port_scan"]
    # Scenario 15: 30 completed TLS sessions from 10.30.0.20 are browsing, not a scan.
    assert not [x for x in signals if x["src_ip"] == "10.30.0.20"]
    # Same actor: the horizontal scan joins the existing incident instead of creating a new one.
    incidents = _correlate_incidents(signals)
    actor, = [i for i in incidents if i["anchor_ip"] == "10.30.0.66"]
    members = {m if isinstance(m, str) else m["id"] for m in actor["signals"]}
    assert s["id"] in members and len(members) == 2
    assert len({i["id"] for i in incidents}) == len(incidents)


def test_answered_admin_service_discovery_is_not_a_horizontal_scan():
    # An inventory job reaching SMB on 40 hosts that all answer.
    ok = [_flow("10.2.0.5", f"10.2.1.{i}", 445, i * 2, "SF") for i in range(1, 41)]
    # A monitoring sweep where a few hosts are down (25 %), still mostly answered.
    mixed = [_flow("10.2.0.6", f"10.2.2.{i}", 22, i, "S0" if i % 4 == 0 else "SF") for i in range(1, 41)]
    assert _hscans(_run_detectors(ok + mixed)[0]) == []


def test_horizontal_scan_needs_hosts_within_the_window_and_counts_repeats_once():
    slow = [_flow("10.3.0.9", f"10.3.1.{i}", 3389, i * 20, "S0") for i in range(1, 31)]          # 30 hosts over 580 s
    assert _hscans(_run_detectors(slow)[0]) == []                                                 # best 300 s holds 15-16
    repeats = [_flow("10.3.0.8", f"10.3.2.{i % 10}", 3389, i, "S0") for i in range(60)]           # 60 tries, 10 hosts
    assert _hscans(_run_detectors(repeats)[0]) == []
    fast = [_flow("10.3.0.7", f"10.3.3.{i}", 3389, i * 2, "REJ") for i in range(1, 26)]
    sig, = _hscans(_run_detectors(fast)[0])
    assert sig["context"]["metrics"]["distinct_dst_hosts"] == 25


def test_broadcast_and_multicast_targets_are_not_hosts():
    group = [_flow("10.4.0.2", "10.4.0.255", 137, i, "S0") for i in range(30)]
    group += [_flow("10.4.0.3", f"239.0.0.{i}", 5353, i, "S0") for i in range(1, 31)]
    assert _hscans(_run_detectors(group)[0]) == []
