"""Tests for canonical SOC event contract, conflict checks, and live capture telemetry."""

import ipaddress
import struct
import unittest

from capture import Capture, MAX_FLOWS, TCP_ACK, TCP_FIN, TCP_RST, TCP_SYN
from cicids2017_target_windows import TargetWindowStream
from pcap_features import FlowExtractor
from soc_contract import build_soc_event, resolve_detection_conflicts


def ipv4_tcp_frame(src, dst, sport, dport, flags, payload=b""):
    ip_src = ipaddress.IPv4Address(src).packed
    ip_dst = ipaddress.IPv4Address(dst).packed
    tcp = struct.pack("!HHIIBBHHH", sport, dport, 1, 1, 5 << 4, flags, 65535, 0, 0) + payload
    total = 20 + len(tcp)
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, total, 1, 0, 64, 6, 0, ip_src, ip_dst)
    return b"\x00" * 12 + b"\x08\x00" + ip + tcp


class SocContractTests(unittest.TestCase):
    def test_contract_fields_and_source_validation(self):
        event = build_soc_event(
            event_id="evt-1",
            timestamp="2026-12-07T12:00:00+00:00",
            detection_source="offline_replay",
            detector_name="cicids2017-portscan-research",
            model_version="research-v1",
            attack_type="PortScan",
            score=0.99,
            threshold=0.31697,
            calibration_status="platt_calibrated",
            traffic_summary={"packets": 100},
            evidence_ref={"id": "evt-1", "inputSha256": "abc"},
            data_quality={"snaplenBytes": 128},
            masked_endpoints=["target-1"],
        )
        self.assertEqual(event["detectionSource"], "offline_replay")
        self.assertEqual(event["attackType"], "PortScan")
        self.assertEqual(event["conflictStatus"], "none")
        with self.assertRaises(ValueError):
            build_soc_event(
                event_id="evt-2", timestamp="2026-12-07T12:00:00+00:00",
                detection_source="invalid_source", detector_name="x", model_version="1",
                attack_type="unknown", score=None, threshold=None,
                calibration_status="observation_only", traffic_summary={},
                evidence_ref={}, data_quality={},
            )

    def test_duplicate_and_conflicting_class_detection(self):
        base = dict(
            timestamp="2026-12-07T12:00:00+00:00",
            detection_source="offline_replay",
            model_version="1.0",
            score=0.9,
            threshold=0.5,
            calibration_status="platt_calibrated",
            traffic_summary={},
            evidence_ref={"inputSha256": "same-flow"},
            data_quality={},
        )
        e1 = build_soc_event(event_id="1", detector_name="d1", attack_type="PortScan", **base)
        e2 = build_soc_event(event_id="2", detector_name="d1", attack_type="PortScan", **base)
        resolved_dup = resolve_detection_conflicts([e1, e2])
        self.assertEqual([r["conflictStatus"] for r in resolved_dup], ["none", "duplicate"])

        e3 = build_soc_event(event_id="3", detector_name="d2", attack_type="DoS", **base)
        resolved_conflict = resolve_detection_conflicts([e1, e3])
        self.assertEqual([r["conflictStatus"] for r in resolved_conflict], ["conflicting_classes", "conflicting_classes"])

    def test_live_capture_tracks_reasons_evictions_and_target_windows(self):
        local = ipaddress.IPv4Address("192.168.1.10")
        peer = ipaddress.IPv4Address("93.184.216.34")
        cap = Capture(flow_features=True)
        cap.started = 100.0
        cap.state = "running"
        extractor = FlowExtractor("live-test", {local})
        win_stream = TargetWindowStream({local})

        # Clean TCP SYN -> FIN -> FIN -> ACK flow
        seq = [
            (1000.0, ipv4_tcp_frame(str(local), str(peer), 50000, 443, TCP_SYN)),
            (1000.1, ipv4_tcp_frame(str(peer), str(local), 443, 50000, TCP_SYN | TCP_ACK)),
            (1000.2, ipv4_tcp_frame(str(local), str(peer), 50000, 443, TCP_FIN | TCP_ACK)),
            (1000.3, ipv4_tcp_frame(str(peer), str(local), 443, 50000, TCP_FIN | TCP_ACK)),
            (1000.4, ipv4_tcp_frame(str(local), str(peer), 50000, 443, TCP_ACK)),
            # Advance to next 5s bucket so window flushes
            (1006.0, ipv4_tcp_frame(str(peer), str(local), 443, 50001, TCP_RST)),
        ]
        for ts, frame in seq:
            cap.observe((ts, len(frame), frame), {local}, ts, extractor, win_stream)

        st = cap.status()
        self.assertEqual(st["flowFeatures"], {"complete": 1, "abstained": 1, "error": None})
        self.assertEqual(st["featureBreakdown"]["completeReasons"], {"tcp_fin_ack_observed": 1})
        self.assertEqual(st["featureBreakdown"]["abstentionReasons"], {"tcp_open_not_observed": 1})
        self.assertEqual(st["capacityTelemetry"]["maxFlows"], MAX_FLOWS)
        self.assertTrue(st["capacityTelemetry"]["natSourceCountUncertain"])
        self.assertEqual(len(st["targetWindows"]), 1)
        self.assertEqual(st["targetWindows"][0]["target"], "target-1")
        self.assertNotIn("192.168.1.10", str(st["targetWindows"]))
        self.assertNotIn("93.184.216.34", str(st["targetWindows"]))


if __name__ == "__main__":
    unittest.main()
