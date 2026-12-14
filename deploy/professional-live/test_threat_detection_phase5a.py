"""Faz 5A: targeted offline tests for the threat-detection fixes.

Only deterministic byte fixtures and the recorded laboratory run are used. No packet is sent, no capture is
started and no raw PCAP is written.
"""

import json
import struct

import ids_testkit as kit
import live_ids
from live_ids import DETECTORS, LiveIdsPipeline
import soc_engine
from soc_engine import LocalSocStore, _correlate_incidents, _det_uuid, _run_detectors
from test_soc_engine_and_api import _make_users

T0 = 1_700_000_000.0
LAB_RUN = soc_engine.REPO_ROOT / "data" / "e2e-test" / "runs" / "ed147e2d03dc43b58c31e93847e42f47"
SIGNATURE_RUN = soc_engine.REPO_ROOT / "data" / "runs" / "596049a42fd34173b3c3377437254190"
W0 = 1_699_999_980.0   # aligned to a 60 s window boundary


def pipe():
    return LiveIdsPipeline(source="offline_replay", mask=str, evidence={"inputSha256": "0" * 64}, keep_raw=True)


def feed(rows):
    p = pipe()
    for record in kit.records(sorted(rows, key=lambda r: r[0])):
        p.observe(record)
    p.finish()
    return p.signals


def with_seq(frame, seq):
    """Set the TCP sequence number of a kit frame (Ethernet 14 + IPv4 20, sequence at TCP offset 4)."""
    return frame[:38] + struct.pack("!I", seq) + frame[42:]


def ftp_reply(t, client_port, text, seq):
    return (t, with_seq(kit.frame("10.9.0.21", "10.9.0.45", 21, client_port, flags=kit.ACK | kit.PSH, payload=text), seq))


# ------------------------------------------------------------------ live header IDS: SSH/FTP
def test_ssh_syn_retransmissions_are_not_counted_as_login_attempts():
    # Two connection attempts to an unreachable SSH server, each retransmitted 6 times: 14 SYNs, 2 attempts.
    rows = [(T0 + a * 20 + r * 2 ** r * 0.5, kit.frame("10.9.0.44", "10.9.0.22", 43000 + a, 22))
            for a in range(2) for r in range(7)]
    assert feed(rows) == []


def test_ssh_attempt_count_ignores_retransmissions_but_keeps_real_attempts():
    rows = []
    for i in range(12):
        rows.append((W0 + i * 4, kit.frame("10.9.0.44", "10.9.0.22", 43000 + i, 22)))
        rows.append((W0 + i * 4 + 1, kit.frame("10.9.0.44", "10.9.0.22", 43000 + i, 22)))   # retransmission
    signals = feed(rows)
    assert [(s["detector"], s["rule"]) for s in signals] == [("auth_abuse_rate", "connection_rate_only")]
    assert signals[0]["metrics"]["connectionAttempts"] == 12
    assert signals[0]["metrics"]["retransmissionsIgnored"] == 12
    assert signals[0]["metrics"]["loginOutcomeObservable"] is False


def test_ftp_multiline_530_reply_counts_once():
    # Three rejections, each a multi-line reply whose closing line arrives in its own segment.
    rows = []
    for i in range(3):
        rows.append(ftp_reply(T0 + i * 2, 44000, b"530-Login incorrect.\r\n530-Try again.\r\n", 1000 + i * 100))
        rows.append(ftp_reply(T0 + i * 2 + 0.01, 44000, b"530 Goodbye.\r\n", 1050 + i * 100))
    assert feed(rows) == []   # 3 rejections < 5; the previous counter saw 6 and raised a signal


def test_ftp_retransmitted_530_counts_once_and_distinct_rejections_still_alert():
    retransmitted = []
    for i in range(3):
        retransmitted.append(ftp_reply(T0 + i * 2, 44000, b"530 Login incorrect.\r\n", 2000 + i * 30))
        retransmitted.append(ftp_reply(T0 + i * 2 + 0.3, 44000, b"530 Login incorrect.\r\n", 2000 + i * 30))
    assert feed(retransmitted) == []
    distinct = [ftp_reply(T0 + i * 2, 44000, b"530 Login incorrect.\r\n", 3000 + i * 30) for i in range(6)]
    signals = feed(distinct)
    assert [(s["detector"], s["rule"]) for s in signals] == [("auth_abuse_rate", "ftp_login_failures_visible")]
    assert signals[0]["metrics"]["ftp530Replies"] == 6
    # A complete multi-line reply inside one segment is one rejection and leaves nothing pending.
    one_segment = [ftp_reply(T0 + i * 2, 44000, b"530-Login incorrect.\r\n530 Bye.\r\n", 4000 + i * 40) for i in range(5)]
    assert feed(one_segment)[0]["metrics"]["ftp530Replies"] == 5


def test_beacon_survives_syn_retransmissions():
    rows = []
    for i in range(10):
        t = T0 + i * 60 + (0.5 if i % 2 else -0.5)
        rows.append((t, kit.frame("10.9.0.55", "203.0.113.10", 44000 + i, 8080)))
        rows.append((t + 1.0, kit.frame("10.9.0.55", "203.0.113.10", 44000 + i, 8080)))   # retransmitted SYN
    signals = feed(rows)
    assert [(s["detector"], s["rule"]) for s in signals] == [("beacon_periodicity", "periodic_tcp_connection_starts")]
    assert signals[0]["metrics"]["intervalCv"] <= 0.1


def test_acceptance_matrix_is_unchanged():
    assert {n for n, spec in DETECTORS.items() if spec["liveAlert"]} == {"portscan_behavior", "auth_abuse_rate", "beacon_periodicity", "dns_anomaly", "outbound_volume", "single_source_flood", "udp_icmp_flood", "distributed_flood"}
    for name in ("auth_abuse_rate", "beacon_periodicity", "dns_anomaly", "single_source_flood"):
        assert DETECTORS[name]["gate"] == "live_candidate" and DETECTORS[name]["acceptance"]["liveVerified"] is False
    assert DETECTORS["ctu13_botnet_model"]["gate"] == "blocked"
    assert live_ids.l4_payload(kit.frame("10.9.0.1", "10.9.0.2", 1, 2, payload=b"x"))[3] == 1


# ------------------------------------------------------------------ offline SOC detectors (Zeek/Suricata)
def lab_signals():
    events = soc_engine._parse_run_events(LAB_RUN)[1] + soc_engine._parse_run_events(SIGNATURE_RUN)[1]
    return events, _run_detectors(events)[0]


def test_lab_fixture_ground_truth_positives_kept_and_irregular_http_negative_dropped():
    _, signals = lab_signals()
    found = {(s["detector"], s["rule"], s["src_ip"]) for s in signals}
    assert ("port_scan", "vertical_port_scan", "10.30.0.66") in found
    assert ("ssh_bruteforce", "ssh_connection_burst", "10.30.0.44") in found
    assert ("dns_tunneling", "dns_long_label_tunneling", "10.30.0.77") in found
    assert ("dga", "dns_high_entropy_nxdomain", "10.30.0.88") in found
    assert ("beaconing", "periodic_http_beacon", "10.30.0.55") in found
    assert ("outbound_transfer", "high_volume_outbound_transfer", "10.30.0.99") in found
    # Scenario 410 (irregular gaps to 203.0.113.11) is a labelled negative; the old request-count rule flagged it.
    assert not any(s["src_ip"] == "10.30.0.56" for s in signals)
    # Labelled negatives: browsing (10.30.0.20) and the large download (10.30.0.21).
    assert not any(s["src_ip"] in ("10.30.0.20", "10.30.0.21") for s in signals)


def test_ssh_burst_without_observable_outcome_is_low_and_asserts_no_technique():
    _, signals = lab_signals()
    ssh = next(s for s in signals if s["detector"] == "ssh_bruteforce")
    assert ssh["severity"] == "low" and ssh["confidence"] <= 0.45 and ssh["mitre_techniques"] == []
    assert ssh["context"]["metrics"]["failed_auth"] == 0
    assert "not a confirmed brute force" in ssh["context"]["explanation"]["en"]


def test_suricata_alert_is_its_own_stage_with_stable_id():
    _, signals = lab_signals()
    alert = next(s for s in signals if s["rule"].startswith("suricata_sid_"))
    assert alert["detector"] == "ids_signature" and alert["mitre_techniques"] == []
    key = alert["id"]
    assert key == _det_uuid(f"signal:beaconing:suricata-sid-9000001-{alert['evidence_ids'][0]}")


def _ev(kind, src, dst, at, *, engine="zeek", dst_port=None, **attributes):
    return {"id": f"{kind}-{src}-{dst}-{at}", "engine": engine, "kind": kind, "origin": "lab_simulation",
            "observed_at": f"2026-02-01T09:{int(at) // 60:02d}:{at % 60:06.3f}Z", "src_ip": src, "dst_ip": dst,
            "dst_port": dst_port, "attributes": attributes, "provenance": {"sensor_id": "s"}, "run_id": "r"}


def test_ssh_failures_need_zeek_inference_and_successful_automation_is_quiet():
    ok = [_ev("ssh", "10.1.0.5", "10.1.0.6", i * 10, auth_success=True, auth_attempts=1) for i in range(25)]
    assert _run_detectors(ok)[0] == []
    failed = [_ev("ssh", "10.1.0.7", "10.1.0.6", i * 10, auth_success=False, auth_attempts=1) for i in range(12)]
    sig, = _run_detectors(failed)[0]
    assert sig["rule"] == "ssh_failed_authentication" and sig["severity"] == "medium"
    assert sig["mitre_techniques"] == ["T1110"]
    worked = failed + [_ev("ssh", "10.1.0.7", "10.1.0.6", 200, auth_success=True, auth_attempts=1)]
    assert _run_detectors(worked)[0][0]["severity"] == "high"


def test_http_page_load_burst_is_not_a_beacon():
    burst = [_ev("http", "10.1.0.5", "198.51.100.7", 1 + i * 0.2, host="cdn.example.test") for i in range(30)]
    assert _run_detectors(burst)[0] == []


def test_dns_long_names_across_parents_and_readable_nxdomain_are_quiet():
    cdn = [_ev("dns", "10.1.0.5", "10.1.0.53", i, query=f"edge-cache-node-{i:02d}-frankfurt-region.provider{i}.example",
               rcode_name="NOERROR") for i in range(20)]
    assert _run_detectors(cdn)[0] == []
    suffix = [_ev("dns", "10.1.0.5", "10.1.0.53", i, query=f"{name}.corp.example", rcode_name="NXDOMAIN")
              for i, name in enumerate(["printer", "wpad", "intranet", "mail", "files", "wiki", "backup", "vpn",
                                        "share", "nas", "camera", "router"])]
    assert _run_detectors(suffix)[0] == []


def test_outbound_requires_external_peer_and_asymmetry():
    big = 20 * 1024 * 1024
    internal = [_ev("flow", "10.1.0.5", "10.1.0.9", 1, dst_port=445, orig_bytes=big, resp_bytes=100)]
    symmetric = [_ev("flow", "10.1.0.5", "198.51.100.9", 1, dst_port=443, orig_bytes=big, resp_bytes=big)]
    assert _run_detectors(internal)[0] == [] and _run_detectors(symmetric)[0] == []
    upload = [_ev("flow", "10.1.0.5", "198.51.100.9", 1, dst_port=443, orig_bytes=big, resp_bytes=100)]
    assert _run_detectors(upload)[0][0]["severity"] == "medium"


def test_signature_alert_no_longer_completes_a_beacon_chain():
    _, signals = lab_signals()
    alert = next(s for s in signals if s["detector"] == "ids_signature")
    scan = {**next(s for s in signals if s["detector"] == "port_scan"), "src_ip": alert["src_ip"]}
    inc, = _correlate_incidents([alert, scan])
    # Before Faz 5A the alert was filed as "beaconing", so any scanner with any signature match became
    # "recon_to_suspicious_comm".
    assert inc["rule_id"] == "signature_with_behavior"
    assert "recon_to_suspicious_comm" not in json.dumps(inc)


def test_retired_incident_case_state_survives_a_save(tmp_path):
    profile = tmp_path / "profile"
    profile.mkdir()
    retired = {"status": "investigating", "notes": [{"id": "n1", "body": "analyst note"}], "version": 3}
    (profile / "soc-state.json").write_text(json.dumps({"incidents": {"retired-incident-id": retired}}), encoding="utf-8")
    store = LocalSocStore(profile, tmp_path / "root", _make_users())
    store._persist_state()
    saved = json.loads((profile / "soc-state.json").read_text(encoding="utf-8"))
    assert saved["incidents"]["retired-incident-id"] == retired
