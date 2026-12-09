"""Regression checks for the open-domain experiment's partition rules."""

import unittest
from collections import Counter

from cicids2017 import order_capture_records
from cicids2017_generalization import BOUNDARIES, EMBARGO, assign_phase, evaluate, split
from pcap_features import FEATURES, SCHEMA


class GeneralizationSplitTests(unittest.TestCase):
    def test_offline_timestamp_sort_preserves_records_and_rejects_late_packets(self):
        a, b, c, d = (1.5, 1, b"a"), (1.0, 1, b"b"), (1.0, 1, b"c"), (3.0, 1, b"d")
        stats = Counter()
        self.assertEqual(list(order_capture_records([None, a, b, c, d], stats)), [None, b, c, a, d])
        self.assertEqual(stats["offline_maximum_disorder_us"], 500_000)
        with self.assertRaisesRegex(ValueError, "one-second bound"):
            list(order_capture_records([d, b], Counter()))

    def test_boundary_embargo_is_applied_before_assigning_wednesday_rows(self):
        boundary = BOUNDARIES[0]
        self.assertIsNone(assign_phase(5, boundary - EMBARGO - 1, boundary - EMBARGO))
        self.assertIsNone(assign_phase(5, boundary + EMBARGO - 1, boundary + EMBARGO))
        self.assertEqual(assign_phase(5, boundary + EMBARGO, boundary + EMBARGO), "validation")

    def test_prior_phase_tuple_and_vector_reuse_are_excluded_independently(self):
        assignments = (
            ("train", "BENIGN", 1, "a"),
            ("train", "BENIGN", 1, "b"),
            ("validation", "BENIGN", 2, "a"),
            ("calibration", "BENIGN", 1, "c"),
            ("test", "PortScan", 3, "d"),
        )
        rows, keys = [], {}
        for line, (phase, label, value, key) in enumerate(assignments, 2):
            rows.append({"segment": "fixture", "row": line, "phase": phase, "label": label,
                         "schema": SCHEMA, "values": [value] * len(FEATURES), "start_us": line})
            keys["fixture", line] = key
        partitions, audit = split(rows, keys)
        self.assertEqual(audit["exclusions"]["train"]["repeated_vector_within_phase"], 1)
        self.assertEqual(audit["exclusions"]["validation"]["five_tuple_overlap"], 1)
        self.assertEqual(audit["exclusions"]["calibration"]["float32_vector_overlap"], 1)
        self.assertEqual(audit["support"]["test"], {"PortScan": 1})
        self.assertEqual(evaluate(partitions)["status"], "insufficient_independent_support")

    def test_test_excludes_prior_publisher_rows_and_prior_feature_vectors(self):
        rows = [{"segment": "Friday", "row": i, "phase": "test", "label": "PortScan",
                 "schema": SCHEMA, "values": [value] * len(FEATURES), "start_us": i}
                for i, value in ((2, 7), (3, 5), (4, 9))]
        keys = {("Friday", row["row"]): row["row"] for row in rows}
        previously_scored = [{"segment": "Friday", "row": 2, "values": [5] * len(FEATURES)}]
        _, audit = split(rows, keys, previously_scored=previously_scored)
        self.assertEqual(audit["exclusions"]["test"]["previously_scored_friday_row_or_vector"], 2)
        self.assertEqual(audit["support"]["test"], {"PortScan": 1})
