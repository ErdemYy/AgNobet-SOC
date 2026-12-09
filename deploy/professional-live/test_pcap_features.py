"""Local header-only tests. The fixture frames never reach a network interface."""

from collections import Counter
from dataclasses import replace
from io import BytesIO
from ipaddress import ip_address
import struct
import unittest
from unittest.mock import patch

from capture import Capture, TCP_ACK, TCP_FIN, TCP_RST, TCP_SYN
from cicids2017 import label_time, match_flow, tuple_key
from pcap_features import FEATURES, FeatureStreamError, FlowExtractor
from pcap_label_match import LabelRow, align_label
from pcap_split_audit import PHASES, audit_splits

A = ip_address("192.0.2.1")
B = ip_address("192.0.2.2")
A6 = ip_address("2001:db8::1")
B6 = ip_address("2001:db8::2")


def frame(stamp, a=A, b=B, sport=53000, dport=53, *, proto=17, flags=0, fragment=0, truncate=None):
    if proto == 17:
        transport = struct.pack("!HHHH", sport, dport, 8, 0)
    elif proto == 6:
        transport = struct.pack("!HHIIBBHHH", sport, dport, 0, 0, 0x50, flags, 0, 0, 0)
    else:
        transport = bytes(8)
    if a.version == 4:
        network = struct.pack("!BBHHHBBH", 0x45, 0, 20 + len(transport), 0, fragment, 64, proto, 0)
        ethertype = b"\x08\x00"
    else:
        network = struct.pack("!IHBB", 6 << 28, len(transport), proto, 64)
        ethertype = b"\x86\xdd"
    data = bytes(12) + ethertype + network + a.packed + b.packed + transport
    return stamp, len(data), data[:truncate]


def drain(extractor, *records):
    return [flow for record in records for flow in extractor.feed(record)]


class SharedFeatureTests(unittest.TestCase):
    def test_live_consumer_uses_the_same_completed_and_abstained_flows(self):
        records = (frame(1, proto=6, flags=TCP_SYN),
                   frame(1.01, B, A, 53, 53000, proto=6, flags=TCP_RST),
                   frame(2, sport=53001))
        expected_extractor = FlowExtractor("fixture", {A})
        expected = drain(expected_extractor, *records) + list(expected_extractor.finish())
        payload = BytesIO(struct.pack("<IHHIIII", 0xa1b2c3d4, 2, 4, 0, 0, 128, 1))
        payload.seek(0, 2)
        for stamp, wire, data in records:
            seconds, fraction = divmod(round(stamp * 1e6), 1_000_000)
            payload.write(struct.pack("<IIII", seconds, fraction, len(data), wire) + data)
        payload.seek(0)
        capture = Capture(flow_features=True)
        capture.state = "starting"
        with patch("capture.subprocess.Popen") as spawn:
            process = spawn.return_value
            process.stdout = payload
            process.wait.return_value = 0
            process.poll.return_value = 0
            capture.consume(process, {A})
        status = capture.status()
        self.assertEqual(status["flowFeatures"], {
            "complete": sum(flow.values is not None for flow in expected),
            "abstained": sum(flow.values is None for flow in expected), "error": None})
        self.assertEqual(status["detections"], 0)

    def test_publisher_minute_requires_unique_direction_and_exact_shape(self):
        start, span = label_time("5/7/2017 9:56", 5)
        self.assertEqual(start, 1499259360_000000)
        self.assertEqual(span, 60_000_000)
        expected_extractor = FlowExtractor("fixture", {A})
        stamp = start / 1e6 + 2
        flow, = drain(expected_extractor, frame(stamp, proto=6, flags=TCP_SYN),
                      frame(stamp + 0.01, B, A, 53, 53000, proto=6, flags=TCP_RST))
        origin, responder = (int(A), 53000), (int(B), 53)
        key = tuple_key("TCP", origin, responder)
        row = (origin, start, start + span, 10_000, 1, 1, "DoS slowloris", "Wednesday", 2)
        self.assertEqual(match_flow(flow, {key: [row]}, {})["label"], "DoS slowloris")
        stats = Counter()
        same_label = (responder, *row[1:-1], 3)
        self.assertEqual(match_flow(flow, {key: [row, same_label]}, stats)["row"], 2)
        self.assertEqual(stats["resolved_same_label_overlap"], 1)
        conflicting = (*same_label[:-3], "BENIGN", *same_label[-2:])
        self.assertIsNone(match_flow(flow, {key: [row, conflicting]}, stats))
        self.assertEqual(stats["conflicting_overlap"], 1)
        duplicate_shape = (*row[:-1], 3)
        self.assertIsNone(match_flow(flow, {key: [row, duplicate_shape]}, stats))
        self.assertEqual(stats["ambiguous_overlap"], 1)
        self.assertIsNone(match_flow(flow, {key: [(*row[:3], 9_999, *row[4:])]}, stats))
        self.assertEqual(stats["duration_or_packet_count_mismatch"], 1)

    def test_fin_ack_terminates_and_counts_both_directions(self):
        flow, = drain(
            FlowExtractor("fixture", {A}),
            frame(1, proto=6, flags=TCP_SYN),
            frame(1.01, B, A, 53, 53000, proto=6, flags=TCP_SYN | TCP_ACK),
            frame(1.02, proto=6, flags=TCP_FIN | TCP_ACK),
            frame(1.03, B, A, 53, 53000, proto=6, flags=TCP_FIN | TCP_ACK),
            frame(1.04, proto=6, flags=TCP_ACK),
        )
        self.assertEqual(flow.end_reason, "tcp_fin_ack_observed")
        self.assertEqual(flow.direction, ("TCP", (A, 53000), (B, 53)))
        features = dict(zip(FEATURES, flow.values, strict=True))
        self.assertEqual((features["forward_packets"], features["reverse_packets"]), (3, 2))
        self.assertEqual((features["forward_ip_bytes"], features["reverse_ip_bytes"]), (120, 80))
        self.assertEqual(features["duration_us"], 40_000)
        self.assertEqual(features["packets_per_second"], 125)
        self.assertEqual(features["ack_packets"], 4)
        self.assertNotIn("service", features)

    def test_udp_exact_idle_boundary_and_ipv6_direction(self):
        extractor = FlowExtractor("fixture", {A6})
        self.assertEqual(drain(extractor, frame(1, A6, B6), frame(1.125, B6, A6, 53, 53000)), [])
        self.assertEqual(drain(extractor, frame(31.124999, A6, B6, dport=55000)), [])
        flow, = drain(extractor, frame(31.125, A6, B6, sport=53001))
        self.assertEqual(flow.end_reason, "idle_timeout")
        self.assertEqual(flow.values[:10], (17, 0, 125_000, 1, 1, 48, 48, 48, 48, 48.0))
        self.assertEqual(flow.values[-4:], (None,) * 4)
        remainder = list(extractor.finish())
        self.assertTrue(all(row.values is None and row.end_reason == "capture_boundary" for row in remainder))

    def test_short_flows_keep_undefined_rates_missing(self):
        flow, = drain(FlowExtractor("fixture", {A}), frame(1), frame(31, sport=53001))
        self.assertEqual(flow.values[2:7], (0, 1, 0, 28, 0))
        self.assertEqual(flow.values[10:12], (None, None))
        rst, = drain(FlowExtractor("fixture", {A}), frame(1, proto=6, flags=TCP_RST))
        self.assertEqual(rst.abstention, "tcp_open_not_observed")
        self.assertIsNone(rst.values)

    def test_missing_transport_header_and_fragments(self):
        for partial in (frame(1, truncate=38), frame(1, fragment=0x2000)):
            flow, = drain(FlowExtractor("fixture", {A}), partial, frame(31, sport=53001))
            self.assertEqual(flow.abstention, "missing_transport_or_ip_length")
            self.assertIsNone(flow.values)
        with self.assertRaisesRegex(FeatureStreamError, "unkeyed_transport_packet"):
            drain(FlowExtractor("fixture", {A}), frame(1, fragment=1))
        with self.assertRaisesRegex(FeatureStreamError, "unsupported_ipv6_fragment"):
            drain(FlowExtractor("fixture", {A6}), frame(1, A6, B6, proto=44))

    def test_capacity_and_clock_errors_close_only_feature_stream(self):
        for expected, packets in (("feature_flow_capacity", [frame(1), frame(2, sport=53001)]),
                                  ("nonmonotonic_packet_time", [frame(2), frame(1)])):
            extractor = FlowExtractor("fixture", {A})
            with patch("pcap_features.MAX_FLOWS", 1), self.assertRaisesRegex(FeatureStreamError, expected):
                drain(extractor, *packets)
            self.assertFalse(extractor.active)
            with self.assertRaisesRegex(FeatureStreamError, "feature_stream_closed"):
                drain(extractor, frame(3))

    def test_stream_state_stays_bounded_for_long_single_tuple(self):
        extractor = FlowExtractor("fixture", {A})
        packet = frame(1)
        for _ in range(100_000):
            self.assertEqual(list(extractor.feed(packet)), [])
        self.assertEqual(len(extractor.active), 1)
        flow, = drain(extractor, frame(31, sport=53001))
        self.assertEqual(flow.values[3], 100_000)
        self.assertEqual(extractor.stats["records"], 100_001)


class LabelAlignmentTests(unittest.TestCase):
    def setUp(self):
        self.flow, = drain(FlowExtractor("fixture", {A}), frame(1), frame(31, sport=53001))
        self.label = LabelRow("fixture", "row-A", self.flow.direction, 1_000_000, 1_000_000, "DoS")

    def test_exact_direction_times_and_capture_identity(self):
        shifted = replace(self.label, start_us=1_000_001, end_us=1_000_001)
        self.assertEqual(align_label(self.flow, [shifted], tolerance_us=1), (shifted, "matched"))
        foreign = replace(self.label, capture_id="different_fixture")
        wrong_tuple = replace(self.label, direction=("UDP", (A, 53002), (B, 53)))
        self.assertEqual(align_label(self.flow, [foreign, wrong_tuple], tolerance_us=1),
                         (None, "unmatched_tuple_or_interval"))
        wide = replace(self.label, end_us=1_000_002)
        self.assertEqual(align_label(self.flow, [wide], tolerance_us=1), (None, "interval_boundary_mismatch"))
        reverse = replace(self.label, direction=("UDP", (B, 53), (A, 53000)))
        self.assertEqual(align_label(self.flow, [reverse], tolerance_us=1), (None, "direction_mismatch"))

    def test_overlaps_and_conflicts_abstain_without_relabelling(self):
        duplicate = replace(self.label, row_id="row-B")
        self.assertEqual(align_label(self.flow, [self.label, duplicate], tolerance_us=0),
                         (None, "ambiguous_overlap"))
        conflict = replace(duplicate, label="DDoS")
        self.assertEqual(align_label(self.flow, [self.label, conflict], tolerance_us=0), (None, "label_conflict"))
        self.assertEqual(align_label(replace(self.flow, values=None), [self.label], tolerance_us=0),
                         (None, "feature_abstention"))


class SplitAuditTests(unittest.TestCase):
    def controls(self):
        rows = []
        for i, phase in enumerate(PHASES):
            first = 100 * i + 1
            group = f"fixture-{phase}"
            extractor = FlowExtractor(group, {A})
            local = []
            for j in range(2):
                # Different integer packet counts make the synthetic vectors distinct.
                local += drain(extractor, *[frame(first + j, sport=53000 + j)] * (i * 2 + j + 1))
            local += drain(extractor, frame(first + 32, sport=54000))
            self.assertEqual(len(local), 2)
            for j, flow in enumerate(local):
                label = LabelRow(group, f"row-{j}", flow.direction, flow.start_us, flow.end_us,
                                 ("Benign", "DoS")[j])
                matched, status = align_label(flow, [label], tolerance_us=0)
                self.assertEqual(status, "matched")
                rows.append((phase, group, flow, matched))
        return rows

    def test_time_groups_and_classes_must_be_independent(self):
        rows = self.controls()
        report = audit_splits(rows, max_rows=8)
        self.assertEqual((report["rows"], report["groups"], report["unique_model_vectors"]), (8, 4, 8))
        phase, group, flow, label = rows[-1]
        with self.assertRaisesRegex(ValueError, "row budget exceeded"):
            audit_splits(rows, max_rows=7)
        with self.assertRaisesRegex(ValueError, "capture group crosses splits"):
            audit_splits([*rows[:-1], (phase, rows[0][1], flow, label)], max_rows=8)
        with self.assertRaisesRegex(ValueError, "lack independent support"):
            audit_splits(rows[:-1], max_rows=8)
        with self.assertRaisesRegex(ValueError, "capture time overlaps"):
            earlier = rows[0][2].start_us
            audit_splits([*rows[:-1], (phase, group, replace(flow, start_us=earlier, end_us=earlier),
                                     replace(label, start_us=earlier, end_us=earlier))], max_rows=8)

    def test_duplicate_checks_use_float32_model_input(self):
        rows = self.controls()
        phase, group, flow, label = rows[-1]
        earlier_values = rows[0][2].values
        equivalent = (*earlier_values[:9], earlier_values[9] + 1e-12, *earlier_values[10:])
        with self.assertRaisesRegex(ValueError, "feature vector crosses splits"):
            audit_splits([*rows[:-1], (phase, group, replace(flow, values=equivalent), label)], max_rows=8)


if __name__ == "__main__":
    unittest.main()
