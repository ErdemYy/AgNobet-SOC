"""DETECT-02A: versioned flood classification is additive, never verified and never changes evidence identity."""

import json

import ids_testkit as kit
import live_ids
from live_alerts import AlertEngine
from live_ids import DETECTORS, FLOOD_CLASSIFICATION_SCHEMA, LiveIdsPipeline
from test_distributed_flood import T0, TARGET, flood

KEYS = {
    "schema",
    "candidate",
    "legacyAttackType",
    "evidenceQuality",
    "evidenceFlags",
    "visibleSources",
    "independentSources",
    "sourceAttribution",
    "verifiedClass",
    "displayClass",
}


def run(rows):
    p = LiveIdsPipeline(
        source="offline_replay", mask=str, evidence={"inputSha256": "0" * 64}, keep_raw=True
    )
    for record in kit.records(sorted(rows, key=lambda r: r[0])):
        p.observe(record)
    p.finish()
    return p.signals


def syn_flood():
    return [
        (
            T0 + i * 0.004,
            kit.frame("198.51.100.7", TARGET, 1024 + i % 60000, 80, flags=kit.SYN, proto=6),
        )
        for i in range(2400)
    ]


def test_every_flood_signal_carries_an_unverified_classification():
    seen = {}
    for rows in (flood(40, 120), syn_flood()):
        for s in run(rows):
            if s["detector"] in live_ids.FLOOD_DETECTORS:
                seen[s["detector"]] = s
    assert set(seen) >= {"distributed_flood", "single_source_flood"}
    for detector, s in seen.items():
        c = s["classification"]
        assert set(c) == KEYS and c["schema"] == FLOOD_CLASSIFICATION_SCHEMA
        assert c["verifiedClass"] is None and c["independentSources"] is None
        assert c["sourceAttribution"] == "unverified" and c["displayClass"] == "flood_unattributed"
        # The legacy key is kept verbatim, never silently renamed.
        assert s["attackType"] == c["legacyAttackType"] == DETECTORS[detector]["attackType"]
    assert seen["distributed_flood"]["classification"]["visibleSources"] == 40
    assert seen["single_source_flood"]["classification"]["visibleSources"] == 1


def test_quality_maps_to_evidence_sufficiency_and_other_detectors_get_none():
    ok = live_ids.flood_classification(
        "udp_icmp_flood", {"visibleSources": 3}, {"status": "ok", "flags": []}
    )
    bad = live_ids.flood_classification(
        "udp_icmp_flood", {}, {"status": "degraded", "flags": ["capacity_exceeded"]}
    )
    missing = live_ids.flood_classification("distributed_flood", {"visibleSources": "x"}, None)
    assert ok["evidenceQuality"] == "sufficient" and ok["visibleSources"] == 3
    assert bad["evidenceQuality"] == "insufficient" and bad["evidenceFlags"] == [
        "capacity_exceeded"
    ]
    assert missing["evidenceQuality"] == "insufficient" and missing["visibleSources"] is None
    assert live_ids.flood_classification("portscan_behavior", {}, {"status": "ok"}) is None


def test_classification_never_enters_the_evidence_fingerprint(monkeypatch):
    with_field = [s["evidence"]["windowSha256"] for s in run(flood(40, 120))]
    monkeypatch.setattr(live_ids, "flood_classification", lambda *a: None)
    without = run(flood(40, 120))
    assert all("classification" not in s for s in without)
    assert [s["evidence"]["windowSha256"] for s in without] == with_field


def test_alerts_carry_it_and_stored_alerts_without_it_still_load(tmp_path):
    path = tmp_path / "live-alerts.json"
    engine = AlertEngine(path)
    signal = next(s for s in run(flood(40, 120)) if s["detector"] == "distributed_flood")
    assert engine.ingest(signal)["decision"] == "alerted"
    stored = json.loads(path.read_text(encoding="utf-8"))
    alert = stored["alerts"][0]
    assert (
        alert["classification"]["verifiedClass"] is None
        and alert["attackType"] == "distributed_dos_candidate"
    )
    # An alert written before DETECT-02A has no classification: it loads unchanged and is not rewritten.
    legacy = dict(alert)
    del legacy["classification"]
    stored["alerts"] = [legacy]
    path.write_text(json.dumps(stored), encoding="utf-8")
    reloaded = AlertEngine(path)
    items = reloaded.list(source="offline_replay")["items"]
    assert len(items) == 1 and "classification" not in items[0]
    assert items[0]["attackType"] == "distributed_dos_candidate"
