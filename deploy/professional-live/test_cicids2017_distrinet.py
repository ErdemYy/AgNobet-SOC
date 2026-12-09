"""Offline label and target-window regression checks."""

from datetime import UTC, datetime
from ipaddress import ip_address
import unittest

from cicids2017_distrinet import label_time
from cicids2017_distrinet_evaluate import compare_rows
from cicids2017_fanin import summarize
from test_pcap_features import frame


class DistrinetTests(unittest.TestCase):
    def test_timestamp_offset_and_noon(self):
        expected = int(datetime(2017, 7, 7, 11, 59, 50, tzinfo=UTC).timestamp()) * 1_000_000
        self.assertEqual(label_time("07/07/2017 01:59:50 PM", 7), expected)
        noon = int(datetime(2017, 7, 7, 10, 0, tzinfo=UTC).timestamp()) * 1_000_000
        self.assertEqual(label_time("07/07/2017 12:00:00 PM", 7), noon)
        with self.assertRaises(ValueError):
            label_time("05/07/2017 01:59:50 PM", 7)

    def test_exact_relabel_conflict_and_attempted_are_kept_out_of_training(self):
        original = [{"segment": "old", "row": 2, "label": "BENIGN", "start_us": 0, "end_us": 10, "values": [1]}]
        repaired = [{"segment": "new", "row": i, "label": label, "start_us": start,
                     "end_us": start + 10, "values": [1]}
                    for i, start, label in ((2, 0, "Bot"), (3, 1, "Bot - Attempted"), (4, 2, "Bot"))]
        old_key = {("old", 2): ("6", ("one", 1), ("two", 2))}
        new_keys = {("new", i): old_key["old", 2] for i in (2, 3, 4)}
        usable, changes, exclusions = compare_rows(original, repaired, old_key, new_keys)
        self.assertEqual([row["row"] for row in usable], [4])
        self.assertEqual(changes["BENIGN"]["Bot"], 1)
        self.assertEqual(exclusions["Bot"]["conflicting_exact_original_label"], 1)
        self.assertEqual(exclusions["Bot - Attempted"]["excluded_from_effective_attack_experiment"], 1)

    def test_fanin_aggregates_visible_addresses_and_inbound_tuples_separately(self):
        first, second, target = list(map(ip_address, ("192.0.2.3", "192.0.2.4", "192.0.2.5")))
        rows = summarize((frame(1, first, target), frame(2, first, target, 53002),
                          frame(3, second, target), frame(6, first, target)), target, 0, 10)
        self.assertEqual([(row["visible_sources"], row["distinct_inbound_tuples"])
                          for row in rows], [(2, 3), (1, 1)])
