"""Unit tests for leakage-safe baseline-relative 5s target-window DDoS observer."""

import math
import unittest

from ddos_relative_window import DdosShadowDetector, FIXED_DDOS_THRESHOLD, MIN_WARMUP_WINDOWS, TargetBaseline, statistical_rule_score
from soc_contract import build_soc_event


def make_window(pps=2.0, tuples=3, tcp=8, udp=2, icmp=0, inc_hdr=0, flow_hit=False):
    pkts = tcp + udp + icmp
    return {
        "packets": pkts,
        "packets_per_second": pps,
        "monitored_destination_fraction": 1.0,
        "protocol_packets": {"TCP": tcp, "UDP": udp, "ICMP": icmp},
        "incomplete_transport_headers": inc_hdr,
        "distinct_inbound_tuples": None if (flow_hit or inc_hdr) else tuples,
        "visibly_distinct_sources": 2,
        "source_limit_hit": False,
        "flow_limit_hit": flow_hit,
    }


class RelativeDdosWindowTests(unittest.TestCase):
    def test_insufficient_baseline_abstains_before_warmup(self):
        tb = TargetBaseline(min_warmup=MIN_WARMUP_WINDOWS)
        for _ in range(MIN_WARMUP_WINDOWS - 1):
            tb.update(make_window())
        res = tb.extract_relative(make_window(pps=500.0, tuples=200))
        self.assertEqual(res["abstentionReason"], "INSUFFICIENT_BASELINE")
        self.assertIsNone(res["values"])
        self.assertFalse(res["dataQuality"]["baselineReady"])
        self.assertTrue(res["dataQuality"]["natSourceCountUncertain"])

    def test_zero_baseline_is_numerically_stable_and_attack_cannot_contaminate(self):
        tb = TargetBaseline(min_warmup=MIN_WARMUP_WINDOWS)
        for _ in range(MIN_WARMUP_WINDOWS):
            self.assertTrue(tb.update(make_window(pps=0.0, tuples=0, tcp=0, udp=0, icmp=0)))
        before = tb.summary()["ppsMedian"]
        # Sudden flood must be rejected from baseline updates
        attack_win = make_window(pps=50_000.0, tuples=2000, tcp=0, udp=250_000, icmp=0)
        self.assertFalse(tb.update(attack_win))
        self.assertEqual(tb.summary()["ppsMedian"], before)
        self.assertEqual(tb.rejected_updates, 1)

        out = tb.extract_relative(attack_win)
        self.assertIsNone(out["abstentionReason"])
        self.assertTrue(all(v is None or math.isfinite(v) for v in out["values"]))
        self.assertGreater(statistical_rule_score(out["values"]), 5.0)

    def test_incomplete_observation_never_invents_missing_tuples(self):
        tb = TargetBaseline(min_warmup=MIN_WARMUP_WINDOWS)
        for _ in range(MIN_WARMUP_WINDOWS):
            tb.update(make_window())
        tb.frozen = True
        self.assertFalse(tb.update(make_window()))
        out = tb.extract_relative(make_window(pps=100.0, inc_hdr=3))
        self.assertTrue(out["dataQuality"]["incompleteObservation"])
        self.assertIsNone(out["values"][3])  # log_tuples_ratio
        self.assertIsNone(out["values"][4])  # tuples_over_baseline
        self.assertIsNone(out["values"][10])  # packets_per_flow

    def test_soc_contract_includes_reliability_and_abstention(self):
        evt = build_soc_event(
            event_id="e1", timestamp="2026-12-07T18:00:00+00:00",
            detection_source="research", detector_name="ddos-relative-window-v1",
            model_version="1.0", attack_type="unknown", score=None, threshold=3.1596,
            calibration_status="observation_only", traffic_summary={"packets": 10},
            evidence_ref={"id": "e1"}, data_quality={"baselineReady": False},
            model_reliability="research_only", abstention_reason="INSUFFICIENT_BASELINE",
        )
        self.assertEqual(evt["modelReliability"], "research_only")
        self.assertEqual(evt["abstentionReason"], "INSUFFICIENT_BASELINE")

    def test_shadow_detector_deduplicates_windows_and_never_emits_live_alarms(self):
        det = DdosShadowDetector(source="live", min_warmup=MIN_WARMUP_WINDOWS)
        for i in range(MIN_WARMUP_WINDOWS):
            w = make_window(pps=2.0, tuples=3) | {"target": "target-1", "start_utc": 1700000000 + i * 5}
            evt = det.observe(w)
            self.assertEqual(evt["abstentionReason"], "INSUFFICIENT_BASELINE")
            self.assertTrue(evt["shadowMode"])
            self.assertEqual(evt["detectionSource"], "live")
        # Duplicate of an already processed window must be skipped
        dup = make_window(pps=2.0, tuples=3) | {"target": "target-1", "start_utc": 1700000000}
        self.assertIsNone(det.observe(dup))
        self.assertEqual(det.duplicate_windows_skipped, 1)

        # Benign post-warmup window -> NO_ATTACK_OBSERVED
        ben = make_window(pps=2.5, tuples=4) | {"target": "target-1", "start_utc": 1700000000 + MIN_WARMUP_WINDOWS * 5}
        evt_b = det.observe(ben)
        self.assertIsNone(evt_b["abstentionReason"])
        self.assertEqual(evt_b["attackType"], "none")
        self.assertEqual(det.summary()["status"], "NO_ATTACK_OBSERVED")

        # Synthetic flood window -> SHADOW_CANDIDATE_OBSERVED, still 0 live alarms & 0 incidents!
        flood = make_window(pps=5000.0, tuples=1200, tcp=0, udp=25000) | {"target": "target-1", "start_utc": 1700000000 + (MIN_WARMUP_WINDOWS + 1) * 5}
        evt_f = det.observe(flood)
        self.assertEqual(evt_f["attackType"], "DoS_DDoS_shadow_candidate")
        self.assertGreaterEqual(evt_f["score"], FIXED_DDOS_THRESHOLD)
        self.assertTrue(evt_f["shadowMode"])
        s = det.summary()
        self.assertEqual(s["status"], "SHADOW_CANDIDATE_OBSERVED")
        self.assertEqual(s["alertsGenerated"], 0)
        self.assertEqual(s["incidentsGenerated"], 0)
        self.assertEqual(s["aboveThresholdCandidates"], 1)


if __name__ == "__main__":
    unittest.main()
