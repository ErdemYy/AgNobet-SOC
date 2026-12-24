"""DETECT-01A. Offline shadow review of DoS/DDoS evidence against the unchanged V1 engine."""

import json
import sys
from dataclasses import replace
from typing import Any

import pytest

from research.detection import flood_benchmark as fb
from research.detection.flood_shadow import Thresholds, review_floods

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows standalone runtime")
T0 = fb.T0


@pytest.fixture(scope="module")
def mods() -> dict[str, Any]:
    return fb.load_live()


@pytest.fixture(scope="module")
def report() -> dict[str, Any]:
    return fb.run()


def by_name(report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {s["name"]: s for s in report["synthetic"]["scenarios"]}


def test_thresholds_are_copied_from_v1_not_tuned(mods: dict[str, Any]) -> None:
    t = Thresholds.from_v1(mods["live_ids"])
    assert (t.seconds, t.single_packets, t.single_attempts) == (10, 2000, 100)
    assert (t.dist_sources, t.dist_packets, t.dist_top_share, t.dist_unsolicited_share) == (
        20,
        3000,
        0.5,
        0.6,
    )
    assert (t.udp_pps, t.icmp_pps, t.protocol_share, t.reply_ratio) == (5000, 1000, 0.8, 0.02)


# name: (V1 disposition, V1 class, shadow disposition, shadow class, evidence level, reasons)
EXPECTED = {
    "dos_syn_distinct": ("candidate", "dos", "candidate", "dos", "rate_and_distinct_attempts", []),
    "dos_syn_repeated": ("candidate", "dos", "candidate", "dos", "rate_with_repeated_syn", []),
    "ddos_syn_32": (
        "candidate",
        "ddos",
        "candidate",
        "ddos",
        "four_distributed_conditions",
        ["visible_sources_may_be_spoofed"],
    ),
    "ddos_udp_unsolicited": (
        "candidate",
        "ddos",
        "candidate",
        "ddos",
        "four_distributed_conditions",
        ["visible_sources_may_be_spoofed"],
    ),
    "udp_replies_missing_requests": (
        "candidate",
        "ddos",
        "abstain",
        "none",
        "none",
        ["udp_direction_unverified"],
    ),
    "udp_download_requested": ("no_candidate", "none", "no_candidate", "none", "none", []),
    "udp_unrelated_reverse_port": (
        "no_candidate",
        "none",
        "candidate",
        "ddos",
        "four_distributed_conditions",
        ["visible_sources_may_be_spoofed"],
    ),
    "ddos_behind_nat": (
        "candidate",
        "dos",
        "candidate",
        "flood_unattributed",
        "rate_and_distinct_attempts",
        ["nat_may_hide_senders"],
    ),
    "tcp_bulk_transfer": ("no_candidate", "none", "no_candidate", "none", "none", []),
    "flash_crowd_answered": ("no_candidate", "none", "no_candidate", "none", "none", []),
    "icmp_single_source": ("abstain", "none", "candidate", "dos", "icmp_rate", []),
    "icmp_single_source_warm": (
        "candidate",
        "flood_unattributed",
        "candidate",
        "dos",
        "icmp_rate",
        [],
    ),
    "dos_truncated_record": ("no_candidate", "none", "abstain", "none", "none", ["partial_window"]),
}


def test_synthetic_outcomes_are_frozen(report: dict[str, Any]) -> None:
    rows = by_name(report)
    assert rows.keys() == EXPECTED.keys()
    for name, (v1d, v1c, shd, shc, level, reasons) in EXPECTED.items():
        row = rows[name]
        assert (row["v1"]["disposition"], row["v1"]["flood_class"]) == (v1d, v1c), name
        shadow = row["shadow"]
        assert (shadow["disposition"], shadow["flood_class"]) == (shd, shc), name
        assert shadow["evidence_level"] == level, name
        assert shadow["reasons"] == reasons, name
        assert shadow["verified_alarm"] is False
        assert shadow["verification"] == "requires_independent_confirmation"
    assert rows["icmp_single_source"]["v1"]["reasons"] == ["conversation_history_warmup"]


def test_repeats_answered_attempts_and_sources_are_separate(report: dict[str, Any]) -> None:
    rows = by_name(report)
    repeated = rows["dos_syn_repeated"]["shadow"]
    distinct = rows["dos_syn_distinct"]["shadow"]
    assert (repeated["syn_raw"], repeated["syn_unique_tuples"], repeated["syn_repeats"]) == (
        2400,
        1,
        2399,
    )
    assert (distinct["syn_raw"], distinct["syn_unique_tuples"], distinct["syn_repeats"]) == (
        2400,
        2400,
        0,
    )
    crowd = rows["flash_crowd_answered"]["shadow"]
    assert (crowd["syn_raw"], crowd["syn_answered_tuples"], crowd["visible_sources"]) == (
        3600,
        3600,
        300,
    )
    assert crowd["distributed"]["unsolicited_packets"]["met"] is True
    assert crowd["distributed"]["unsolicited_share"]["met"] is False
    nat = rows["ddos_behind_nat"]["shadow"]
    assert (nat["visible_sources"], nat["independent_sources"]) == (1, None)
    assert rows["dos_syn_distinct"]["shadow"]["independent_sources"] == 1
    udp = rows["udp_download_requested"]["shadow"]
    assert (udp["udp_prior_reverse"], udp["udp_unmatched"]) == (3200, 0)
    other_port = rows["udp_unrelated_reverse_port"]["shadow"]
    assert (other_port["udp_prior_reverse"], other_port["udp_unmatched"]) == (0, 3200)


def test_constructed_labels_never_yield_rates(report: dict[str, Any]) -> None:
    for mechanism, tp, fn, abstained, wrong, undetermined in (
        ("v1", 6, 3, 1, 1, 1),
        ("shadow", 8, 1, 1, 0, 1),
    ):
        s = report["synthetic"][mechanism]
        assert (s["units"], s["positiveUnits"], s["negativeUnits"]) == (13, 9, 3)
        assert (s["tp"], s["fn"], s["fp"], s["tn"]) == (tp, fn, 0, 3)
        assert s["abstainedPositive"] == abstained
        assert (s["classWrong"], s["classUndetermined"]) == (wrong, undetermined)
        assert s["metricGate"] == "NOT_MET"
        assert "label_source_constructed" in s["metricBlockers"]
        assert s["precision"] is s["recall"] is s["f1"] is s["prAuc"] is None
    assert report["synthetic"]["v1"]["confidentAmbiguous"] == 1
    assert report["synthetic"]["shadow"]["abstainedAmbiguous"] == 1


def test_metric_gate_and_zero_denominators() -> None:
    def row(i: int, label: str, disposition: str, cls: str = "none") -> dict[str, Any]:
        return {
            "label": label,
            "inputSha256": str(i % 3),
            "x": {"disposition": disposition, "flood_class": cls},
        }

    rows = [row(i, "dos", "candidate", "dos") for i in range(27)]
    rows += [row(i, "dos", "abstain") for i in range(3)]
    rows += [row(i, "benign", "candidate", "dos") for i in range(3)]
    rows += [row(i, "benign", "no_candidate") for i in range(27)]
    s = fb.score(rows, "x", "independent")
    assert s["metricGate"] == "PASS"
    assert (s["tp"], s["fp"], s["tn"], s["fn"], s["abstainedPositive"]) == (27, 3, 27, 3, 3)
    assert (s["precision"], s["recall"], s["f1"]) == (0.9, 0.9, 0.9)
    assert s["abstentionRate"] == 0.05
    silent = [row(i, "benign", "no_candidate") for i in range(30)] + [
        row(i, "dos", "no_candidate") for i in range(30)
    ]
    s = fb.score(silent, "x", "independent")
    assert (s["precision"], s["recall"], s["f1"]) == (None, 0.0, 0.0)
    assert fb.score(rows[:10], "x", "independent")["metricBlockers"] == [
        "insufficient_positive_units",
        "insufficient_negative_units",
    ]


def test_bad_inputs_fail_closed(mods: dict[str, Any]) -> None:
    kw: dict[str, Any] = {
        "target": fb.TARGET,
        "endpoints": mods["capture"].endpoints,
        "thresholds": Thresholds.from_v1(mods["live_ids"]),
        "interval": (T0, T0 + 10),
    }
    with pytest.raises(ValueError, match="invalid packet time"):
        review_floods([(float("nan"), 0, b"")], **kw)
    with pytest.raises(ValueError, match="invalid interval"):
        review_floods([], **(kw | {"interval": (T0, T0)}))
    bad: Any = "healthy"
    with pytest.raises(ValueError, match="unknown coverage"):
        review_floods([], **kw, coverage=bad)
    with pytest.raises(ValueError, match="unknown attribution"):
        review_floods([], **kw, attribution=bad)
    with pytest.raises(ValueError, match="unknown sensor health"):
        review_floods([], **kw, health="ok")  # type: ignore[arg-type]


def test_sensor_health_is_not_direction_or_traffic_evidence(mods: dict[str, Any]) -> None:
    suite = {s.name: s for s in fb.scenarios(mods["ids_testkit"])}

    def shadow(name: str, **changes: Any) -> Any:
        s = replace(suite[name], **changes)
        return next(r for r in fb._review(mods, s.rows, s) if r.start == T0)

    for health in ("healthy", "unknown"):
        s = suite["udp_replies_missing_requests"]
        review = review_floods(
            mods["ids_testkit"].records(s.rows),
            target=fb.TARGET,
            endpoints=mods["capture"].endpoints,
            thresholds=Thresholds.from_v1(mods["live_ids"]),
            interval=s.interval,
            coverage=s.coverage,
            health=health,
        )
        assert review[-1].disposition == "abstain"
    assert shadow("udp_replies_missing_requests", coverage="both_directions").disposition == (
        "candidate"
    )
    benign = suite["tcp_bulk_transfer"]
    reviews = review_floods(
        mods["ids_testkit"].records(benign.rows),
        target=fb.TARGET,
        endpoints=mods["capture"].endpoints,
        thresholds=Thresholds.from_v1(mods["live_ids"]),
        interval=benign.interval,
        health="degraded",
    )
    assert [r.reasons for r in reviews if r.start == T0] == [("sensor_degraded",)]


def test_incomplete_header_and_order_regression_abstain(mods: dict[str, Any]) -> None:
    s = {x.name: x for x in fb.scenarios(mods["ids_testkit"])}["ddos_syn_32"]
    rows = list(s.rows)
    stamp, frame = rows[5]
    rows[5] = (stamp, frame[:36])
    swapped = list(s.rows)
    swapped[10], swapped[11] = swapped[11], swapped[10]
    for changed, reason in (
        (rows, "incomplete_transport_headers"),
        (swapped, "time_order_regression"),
    ):
        review = next(r for r in fb._review(mods, changed, s) if r.start == T0)
        assert review.disposition == "abstain"
        assert review.reasons == (reason,)


def test_report_carries_no_addresses(report: dict[str, Any]) -> None:
    text = json.dumps(report)
    for fragment in ("198.51.", "10.20.0.5", "203.0.113", "192.168."):
        assert fragment not in text


def test_recorded_excerpts_when_present() -> None:
    directory = fb.replay_inputs()
    if not all((directory / f"{case}.pcap").is_file() for case in fb.RECORDED):
        pytest.skip("private CICIDS2017 excerpts unavailable")
    out = fb.run(recorded=True)["recorded"]
    rows = [(w["case"], w["shadow"]["start"]) for w in out["windows"]]
    assert rows == [
        ("dos", 1499259180),
        ("dos", 1499259190),
        ("ddos", 1499453820),
        ("ddos", 1499453830),
    ]
    facts = [
        (
            w["v1"]["disposition"],
            w["v1"]["flood_class"],
            w["shadow"]["disposition"],
            w["shadow"]["flood_class"],
            w["shadow"]["observed_seconds"],
            w["shadow"]["syn_raw"],
            w["shadow"]["syn_unique_tuples"],
            w["shadow"]["syn_answered_tuples"],
            w["shadow"]["top_source_packets"],
            w["shadow"]["visible_sources"],
            tuple(w["shadow"]["reasons"]),
        )
        for w in out["windows"]
    ]
    assert facts == [
        ("no_candidate", "none", "no_candidate", "none", 10, 17, 13, 9, 162, 1, ()),
        ("no_candidate", "none", "abstain", "none", 5.0, 14, 8, 6, 82, 1, ("partial_window",)),
        (
            "candidate",
            "dos",
            "candidate",
            "flood_unattributed",
            10,
            834,
            832,
            832,
            6716,
            2,
            ("nat_may_hide_senders", "handshakes_answered"),
        ),
        (
            "candidate",
            "dos",
            "candidate",
            "flood_unattributed",
            5.0,
            441,
            441,
            441,
            3394,
            2,
            ("nat_may_hide_senders", "handshakes_answered"),
        ),
    ]
    for mechanism in ("v1", "shadow"):
        assert out[mechanism]["metricGate"] == "NOT_MET"
        assert out[mechanism]["precision"] is None
    assert (out["v1"]["classWrong"], out["shadow"]["classUndetermined"]) == (2, 2)
    extended = out["fridayExtended"]
    if extended["status"] != "unavailable":
        assert extended["evaluationWindows"] == 69
        assert extended["maxVisiblyDistinctSources"] == 4
        assert extended["windowsWithAtLeast20VisibleSources"] == 0
