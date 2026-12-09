"""Unit coverage for isolated replay experiments and bounded observations."""

from ipaddress import ip_address
import unittest
from unittest.mock import patch

from capture import TCP_ACK, TCP_FIN, TCP_SYN
from cicids2017_dos_profiles import mutual_fin
from cicids2017_target_windows import TargetWindowStream, windows
from pcap_features import ActiveFlow, FlowExtractor
from test_pcap_features import frame


class SpecialistReplayTests(unittest.TestCase):
    def setUp(self):
        self.source, self.first, self.second = map(ip_address, ("192.0.2.1", "192.0.2.2", "192.0.2.3"))

    def test_window_flow_count_is_independent_of_live_active_flow_limit(self):
        records = [frame(1, self.source, self.first, port) for port in range(40_000, 40_300)]
        records.append(frame(1, self.source, self.second, proto=6, flags=TCP_SYN))
        first, second = windows(records, {self.first, self.second})
        self.assertEqual(first["distinct_inbound_tuples"], 300)
        self.assertEqual(first["visibly_distinct_sources"], 1)
        self.assertEqual(first["protocol_packets"], {"UDP": 300})
        self.assertAlmostEqual(first["monitored_destination_fraction"], 300 / 301)
        self.assertEqual(second["protocol_packets"], {"TCP": 1})

    def test_window_marks_truncated_header_counts_and_never_invents_unique_count(self):
        records = [frame(1, self.source, self.first), frame(2, self.source, self.first, 53001),
                   frame(3, self.source, self.first, 53002, truncate=39)]
        stream = TargetWindowStream({self.first}, limit=1)
        for record in records:
            self.assertEqual(stream.push(record), [])
        result, = stream.push(frame(5, self.source, self.first))
        self.assertEqual(result["start_utc"], 0)
        self.assertTrue(result["flow_limit_hit"])
        self.assertEqual(result["incomplete_transport_headers"], 1)
        self.assertIsNone(result["distinct_inbound_tuples"])
        self.assertEqual(stream.flush()[0]["distinct_inbound_tuples"], 1)

    def test_research_fin_policy_closes_at_second_fin_only(self):
        events = [
            frame(1, self.source, self.first, proto=6, flags=TCP_SYN),
            frame(2, self.first, self.source, 53, 53000, proto=6, flags=TCP_SYN | TCP_ACK),
            frame(3, self.source, self.first, proto=6, flags=TCP_FIN | TCP_ACK),
            frame(4, self.first, self.source, 53, 53000, proto=6, flags=TCP_FIN | TCP_ACK),
        ]
        ordinary = FlowExtractor("fixture", {self.first})
        self.assertEqual([f for event in events for f in ordinary.feed(event)], [])
        research = FlowExtractor("fixture", {self.first})
        with patch.object(ActiveFlow, "add", mutual_fin(ActiveFlow.add)):
            completed, = [f for event in events for f in research.feed(event)]
        self.assertEqual(completed.end_reason, "tcp_mutual_fin_research")
        self.assertEqual(completed.end_us, 4_000_000)
