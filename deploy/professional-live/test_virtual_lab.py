"""Isolated virtual lab path: lab-only consent, NULL loopback framing, lab_live source end to end, guards.

dumpcap is replaced by an in-memory DLT_NULL pcap stream; no packet is captured or sent by these tests.
"""

import ipaddress
from io import BytesIO
import json
import struct
from unittest.mock import patch

import pytest

import ids_testkit as kit
import live_ids
import virtual_lab
from capture import (LAB_ADAPTER_ID, LAB_DEVICE, LAB_SCANNER, LAB_TARGET, Capture, CaptureError, capture_args,
                     endpoints, packet_records)
from live_alerts import AlertEngine
from live_measurement import ConsentStore
from soc_engine import LocalSocStore
from test_live_ids import APP, ADMIN
from test_soc_engine_and_api import _make_users

WIFI = {"id": "00000000-0000-4000-8000-00000000F1A7", "name": "Wi-Fi", "description": "fixture",
        "device": r"\Device\NPF_{00000000-0000-4000-8000-00000000F1A7}", "ready": True,
        "addresses": frozenset({ipaddress.ip_address("10.9.0.20")})}
LAB = {"id": LAB_ADAPTER_ID, "name": "AğNöbet virtual lab", "description": "lab", "device": LAB_DEVICE, "lab": True,
       "ready": True, "addresses": frozenset({LAB_TARGET})}
USER = {"id": "u-admin", "role": "admin", "display_name": "Admin"}
SCANNER, TARGET = str(LAB_SCANNER), str(LAB_TARGET)


def body(**over):
    return {"interface": LAB_ADAPTER_ID, "purpose": "virtual_lab_portscan", "durationMinutes": 10, "condition": None,
            "scope": "own laptop, loopback lab 127.77.0.0/24 only", "noRawPcap": True} | over


def null_pcap(rows, snaplen=118):
    """DLT_NULL pcap exactly as dumpcap writes it on the Npcap loopback adapter (-s 118)."""
    out = [struct.pack("<IHHiIII", 0xa1b2c3d4, 2, 4, 0, 0, snaplen, 0)]
    for stamp, eth in rows:
        data = struct.pack("<I", 2) + eth[14:]          # AF_INET in host order, then the IP packet
        cut = data[:snaplen]
        sec = int(stamp)
        out.append(struct.pack("<IIII", sec, int(round((stamp - sec) * 1e6)), len(cut), len(data)) + cut)
    return b"".join(out)


def lab_scan(start=1_800_000_000.0, ports=range(20001, 20101)):
    return kit.vertical_scan(src=SCANNER, dst=TARGET, start=start, ports=ports, spacing=0.03)


def _fake(spawn, data):
    process = spawn.return_value
    process.stdout = BytesIO(data)
    process.wait.return_value = 0
    process.poll.return_value = 0
    return process


# ------------------------------------------------------------------ framing and capture arguments
def test_null_loopback_records_are_reframed_as_ethernet_only_when_allowed():
    rows = lab_scan(ports=range(20001, 20003))
    data = null_pcap(rows)
    with pytest.raises(CaptureError, match="pcap_link_type"):
        list(packet_records(BytesIO(data)))
    records = [r for r in packet_records(BytesIO(data), allow_null=True) if r is not None]
    assert len(records) == len(rows)
    for (stamp, wire, frame), (orig_stamp, eth) in zip(records, rows):
        assert stamp == pytest.approx(orig_stamp) and wire == len(eth) and frame == bytes(12) + eth[12:]
        header = endpoints(frame, wire)
        assert {str(header.src), str(header.dst)} == {SCANNER, TARGET} and header.transport_complete
    oversize = null_pcap(rows, snaplen=200)
    with pytest.raises(CaptureError, match="pcap_link_type"):
        list(packet_records(BytesIO(oversize), allow_null=True))


def test_lab_capture_arguments_are_bound_to_the_lab_subnet_and_the_physical_ones_unchanged():
    lab = capture_args(LAB, 90, 20_000)
    assert lab[lab.index("-i") + 1] == LAB_DEVICE and lab[lab.index("-y") + 1] == "NULL"
    assert lab[lab.index("-s") + 1] == "118" and "-p" in lab and lab[-2:] == ["-w", "-"]
    assert lab[lab.index("-f") + 1] == f"ip and host {TARGET} and src net 127.77.0.0/24 and dst net 127.77.0.0/24"
    assert "duration:90" in lab and lab[lab.index("-c") + 1] == "20000"
    wifi = capture_args(WIFI, 60, 100_000)
    assert wifi[wifi.index("-y") + 1] == "EN10MB" and wifi[wifi.index("-s") + 1] == "128"
    assert wifi[wifi.index("-f") + 1] == "(ip or ip6) and (host 10.9.0.20)"
    with pytest.raises(CaptureError):
        capture_args(LAB | {"addresses": frozenset({ipaddress.ip_address("10.9.0.20")})})
    with pytest.raises(CaptureError):
        capture_args(LAB | {"device": WIFI["device"]})


# ------------------------------------------------------------------ consent and start gating
def test_lab_consent_binds_only_the_lab_adapter_and_physical_purposes_never_bind_it(tmp_path):
    store = ConsentStore(tmp_path / "c.json")
    assert store.create(body(), USER, [WIFI, LAB])[0] == 201
    assert store.create(body(interface=WIFI["id"]), USER, [WIFI, LAB]) == (409, {"error": "interface_not_allowed"})
    assert store.create(body(purpose="portscan_lab"), USER, [WIFI, LAB]) == (409, {"error": "interface_not_allowed"})
    assert store.create(body(purpose="benign_measurement", condition="web"), USER, [WIFI, LAB]) == \
        (409, {"error": "interface_not_allowed"})
    assert store.create(body(durationMinutes=31), USER, [LAB])[0] == 422
    assert store.create(body(condition="web"), USER, [LAB])[0] == 422
    token = store.create(body(), USER, [LAB])[1]["token"]
    consent = store.redeem(token, LAB_ADAPTER_ID)
    assert consent["grantedSeconds"] == 90 and consent["maxPackets"] == 20_000


def test_lab_adapter_never_starts_without_a_lab_consent_and_a_lab_consent_never_starts_wifi(tmp_path):
    store = ConsentStore(tmp_path / "c.json")
    lab_consent = store.redeem(store.create(body(), USER, [LAB])[1]["token"], LAB_ADAPTER_ID)
    capture = Capture()
    capture.adapters = [WIFI, LAB]
    with patch("capture.discover", return_value=[WIFI, LAB]), patch("capture.subprocess.Popen") as spawn:
        with pytest.raises(CaptureError, match="lab_consent_required"):
            capture.start(LAB_ADAPTER_ID)                               # plain "authorized" start
        with pytest.raises(CaptureError, match="interface_not_allowed"):
            capture.start(WIFI["id"], consent=lab_consent | {"interface": WIFI["id"]})
        assert spawn.call_count == 0


# ------------------------------------------------------------------ end to end: lab_live alert -> incident
def test_lab_session_raises_a_lab_live_alert_and_incident_that_never_count_as_live(tmp_path):
    store = LocalSocStore(tmp_path, APP, _make_users())
    engine = AlertEngine(tmp_path / "live-alerts.json", on_alert=store.ingest_live_alert)
    consents = ConsentStore(tmp_path / "c.json")
    consent = consents.redeem(consents.create(body(), USER, [LAB])[1]["token"], LAB_ADAPTER_ID)
    start = 1_800_000_000.0
    normal = [(start + 20 + i, kit.frame(SCANNER, TARGET, 41000 + i, 18080, flags=kit.SYN)) for i in range(3)]
    rows = sorted(lab_scan(start=start) + normal, key=lambda r: r[0])
    capture = Capture(flow_features=True)
    capture.adapters = [LAB]
    capture.ids_sink = engine.ingest
    with patch("capture.discover", return_value=[LAB]), patch("capture.subprocess.Popen") as spawn:
        _fake(spawn, null_pcap(rows))
        capture.start(LAB_ADAPTER_ID, consent=consent)
        assert spawn.call_args[0][0][spawn.call_args[0][0].index("-i") + 1] == LAB_DEVICE
        capture.worker.join(5)
    status = capture.status()
    assert status["captureScope"] == "isolated_virtual_lab" and status["packets"] == len(rows)
    summary = engine.summary()["alerts"]
    assert summary["lab_live"]["total"] == 1 and summary["live"]["total"] == 0 and summary["offline_replay"]["total"] == 0
    alert = engine.list(source="lab_live")["items"][0]
    assert alert["detector"] == "portscan_behavior" and alert["rule"] == "vertical_tcp_probe" and alert["severity"] == "high"
    assert alert["metrics"]["distinctProbedPorts"] == 100 and alert["dataQuality"]["status"] == "ok"
    assert alert["evidence"]["captureScope"] == "isolated_virtual_lab" and alert["evidence"]["physicalNetwork"] is False
    assert alert["evidence"]["acceptanceKind"] == "virtual_lab_validation" and alert["isSynthetic"] is False
    assert alert["sourceEndpoint"].startswith("IPv4 peer") and alert["destinationEndpoint"].startswith("IPv4 local")
    assert SCANNER not in json.dumps(alert) and TARGET not in json.dumps(alert)
    inc = store.incident_detail(alert["incidentId"], ADMIN)
    assert inc["origin"] == "lab_live" and inc["is_synthetic"] is False and inc["title_tr"].startswith("İzole sanal laboratuvar")
    evidence = store.incident_evidence(alert["incidentId"])
    assert evidence["chain"] == ["virtual_lab_capture", "packet_header", "lab_live_signal", "lab_live_alert", "incident"]
    by_origin = store.incidents_summary(ADMIN)["by_origin"]
    assert by_origin["lab_live"] == 1 and by_origin["live"] == 0
    assert store.detections_summary()["by_origin"]["live"] == 0
    # Analyst workflow on the lab alert.
    code, updated = engine.transition(alert["id"], {"status": "acknowledged", "expected_version": 1}, ADMIN)
    assert code == 200 and updated["status"] == "acknowledged"
    # Restart keeps the lab incident apart from live ones.
    again = LocalSocStore(tmp_path, APP, _make_users())
    assert again.incident_detail(alert["incidentId"], ADMIN)["origin"] == "lab_live"


def test_lab_signals_are_still_gated_shadow_detectors_never_alert():
    signal_sources = []
    pipe = live_ids.LiveIdsPipeline(source="lab_live", mask=lambda ip: f"IPv4 · {ip.version}", evidence={},
                                    local={TARGET}, sink=lambda s: signal_sources.append((s["source"], s["detector"])))
    for stamp, wire, frame in kit.records(lab_scan()):
        pipe.observe((stamp, wire, frame))
    pipe.finish()
    assert ("lab_live", "portscan_behavior") in signal_sources
    # The lab source changes no gate; the relative DDoS baseline stays Shadow.
    assert {n for n, d in live_ids.DETECTORS.items() if d["liveAlert"]} == {"portscan_behavior", "auth_abuse_rate", "beacon_periodicity", "dns_anomaly", "outbound_volume", "single_source_flood", "udp_icmp_flood", "distributed_flood"}
    assert live_ids.DETECTORS["ddos_relative_window"]["gate"] == "shadow_ready"


# ------------------------------------------------------------------ lab traffic guards
def test_lab_probe_refuses_anything_outside_the_lab_limits():
    with pytest.raises(virtual_lab.LabSafetyError, match="address_outside_lab"):
        virtual_lab.tcp_connect_probe("192.168.1.1", [80])
    with pytest.raises(virtual_lab.LabSafetyError, match="address_outside_lab"):
        virtual_lab.tcp_connect_probe("127.0.0.1", [80])
    with pytest.raises(virtual_lab.LabSafetyError, match="target_not_lab_target"):
        virtual_lab.tcp_connect_probe("127.77.0.30", [80])
    with pytest.raises(virtual_lab.LabSafetyError, match="port_limit"):
        virtual_lab.tcp_connect_probe(TARGET, range(1, 102))
    with pytest.raises(virtual_lab.LabSafetyError, match="rate_limit"):
        virtual_lab.tcp_connect_probe(TARGET, [80], per_second=26)
    with pytest.raises(virtual_lab.LabSafetyError, match="rate_limit"):
        virtual_lab.tcp_connect_probe(TARGET, [80], max_seconds=61)
    with pytest.raises(virtual_lab.LabSafetyError):
        virtual_lab.service_connections("8.8.8.8", 53, 1, spacing=1)
    with pytest.raises(virtual_lab.LabSafetyError):
        virtual_lab.slow_ports(TARGET, list(range(11)), spacing=1)


def test_isolation_check_fails_closed_on_any_non_loopback_route():
    good = {"alias": "Loopback Pseudo-Interface 1", "index": 1, "prefix": "127.0.0.0/8", "nextHop": "0.0.0.0",
            "forwarding": "Disabled", "labAddressesOnAdapters": 0}
    fake = lambda route: (lambda *a, **k: json.dumps(route).encode())
    assert virtual_lab.verify_isolation(fake(good))["passed"] is True
    for bad in ({"alias": "Wi-Fi", "index": 7}, {"nextHop": "192.168.1.1"}, {"forwarding": "Enabled"},
                {"labAddressesOnAdapters": 1}, {"prefix": "127.77.0.0/25"}):
        assert virtual_lab.verify_isolation(fake(good | bad))["passed"] is False
