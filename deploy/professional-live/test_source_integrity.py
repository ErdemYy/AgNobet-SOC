"""Source integrity: capture -> detector -> signal -> alert -> incident -> evidence -> API keeps its source.

`live` is an authorized physical capture, `lab_live` the isolated virtual lab, `offline_replay` a recorded
replay, `lab_simulation` synthetic lab records and `research` offline evaluation. A lab window must never be
labelled `live`; an unknown source must never produce a live alert. No packet is captured or sent here.
"""

import json
from unittest.mock import patch

import pytest

import ids_testkit as kit
from capture import LAB_ADAPTER_ID, Capture
from ddos_relative_window import MIN_WARMUP_WINDOWS, DdosShadowDetector
from live_alerts import AlertEngine
from live_ids import LiveIdsPipeline
from live_measurement import ConsentStore
from soc_contract import SOURCES, build_soc_event
from soc_engine import LocalSocStore
from test_ddos_relative_window import make_window
from test_live_ids import APP, ADMIN, feed
from test_soc_engine_and_api import _make_users
from test_virtual_lab import LAB, SCANNER, TARGET, USER, WIFI, _fake, body, lab_scan, null_pcap


def run_capture(adapter, rows, consent=None, *, pcap=None, sink=None):
    capture = Capture(flow_features=True)
    capture.adapters = [adapter]
    capture.ids_sink = sink
    with patch("capture.discover", return_value=[adapter]), patch("capture.subprocess.Popen") as spawn:
        _fake(spawn, pcap if pcap is not None else kit.pcap_bytes(rows))
        capture.start(adapter["id"], consent=consent)
        capture.worker.join(5)
    return capture


def lab_consent(tmp_path):
    store = ConsentStore(tmp_path / "consents.json")
    return store.redeem(store.create(body(), USER, [LAB])[1]["token"], LAB_ADAPTER_ID)


def assert_shadow_never_alerts(summary):
    assert summary["shadowMode"] is True
    assert summary["alertsGenerated"] == 0 and summary["incidentsGenerated"] == 0


# ------------------------------------------------------------------ DDoS Shadow Mode
def test_lab_capture_ddos_shadow_windows_are_lab_live_never_physical_live(tmp_path):
    rows = sorted(lab_scan(start=1_800_000_000.0), key=lambda r: r[0])
    capture = run_capture(LAB, rows, lab_consent(tmp_path), pcap=null_pcap(rows))
    status = capture.status()
    assert status["captureScope"] == "isolated_virtual_lab" and status["captureSource"] == "lab_live"
    shadow = status["ddosShadow"]
    assert shadow["source"] == "lab_live" and shadow["capabilityStatus"] == "lab_research_shadow"
    assert shadow["physicalNetwork"] is False
    assert_shadow_never_alerts(shadow)
    observations = shadow["recentObservations"]
    assert observations, "the lab session must reach the shadow detector for this test to mean anything"
    assert {o["detectionSource"] for o in observations} == {"lab_live"}
    assert {o["capabilityStatus"] for o in observations} <= {"lab_research_shadow", "unknown"}
    assert '"detectionSource": "live"' not in json.dumps(shadow)


def test_physical_capture_shadow_is_live_and_a_later_lab_session_does_not_inherit_it(tmp_path):
    local, peer = "10.9.0.20", "10.9.0.66"
    rows = [(1_800_000_000.0 + i * 0.05, kit.frame(peer, local, 40000 + i, 443, flags=kit.SYN)) for i in range(60)]
    physical = run_capture(WIFI, rows)          # plain authorized physical start, no consent
    shadow = physical.status()["ddosShadow"]
    assert physical.status()["captureSource"] == "live"
    assert shadow["source"] == "live" and shadow["capabilityStatus"] == "live_research_shadow"
    assert shadow["physicalNetwork"] is True
    assert_shadow_never_alerts(shadow)

    lab_rows = sorted(lab_scan(start=1_800_000_100.0), key=lambda r: r[0])
    physical.adapters = [LAB]
    with patch("capture.discover", return_value=[LAB]), patch("capture.subprocess.Popen") as spawn:
        _fake(spawn, null_pcap(lab_rows))
        physical.start(LAB_ADAPTER_ID, consent=lab_consent(tmp_path))
        physical.worker.join(5)
    assert physical.status()["ddosShadow"]["source"] == "lab_live"


def test_idle_capture_claims_no_source():
    status = Capture(flow_features=True).status()
    assert status["captureSource"] is None and status["ddosShadow"] is None


def test_shadow_detector_lab_source_and_unknown_sources():
    detector = DdosShadowDetector(source="lab_live", min_warmup=MIN_WARMUP_WINDOWS)
    for i in range(MIN_WARMUP_WINDOWS + 2):
        event = detector.observe(make_window() | {"target": "lab-target", "start_utc": 1_800_000_000 + i * 5})
        assert event["detectionSource"] == "lab_live" and event["shadowMode"] is True
    flood = make_window(pps=5000.0, tuples=1200, tcp=0, udp=25000) | {"target": "lab-target", "start_utc": 1_800_001_000}
    assert detector.observe(flood)["detectionSource"] == "lab_live"
    summary = detector.summary()
    assert summary["capabilityStatus"] == "lab_research_shadow" and summary["physicalNetwork"] is False
    assert_shadow_never_alerts(summary)
    for bad in ("lab_simulation", "research", "demo", "", None, "LIVE"):
        with pytest.raises(ValueError):
            DdosShadowDetector(source=bad)


def test_soc_contract_sources_and_unknown_source_rejection():
    assert {"live", "lab_live", "offline_replay", "research"} <= SOURCES
    kwargs = dict(event_id="e", timestamp="2026-12-08T00:00:00Z", detector_name="d", model_version="1",
                  attack_type="unknown", score=None, threshold=1.0, calibration_status="observation_only",
                  traffic_summary={}, evidence_ref={"id": "e"}, data_quality={})
    lab = build_soc_event(detection_source="lab_live", model_reliability="verified_live", **kwargs)
    assert lab["capabilityStatus"] == "lab_research_shadow"
    for bad in ("lab", "physical", "", None):
        with pytest.raises(ValueError):
            build_soc_event(detection_source=bad, **kwargs)


# ------------------------------------------------------------------ alerts, incidents and counters
def signal_from(source):
    pipe = LiveIdsPipeline(source=source, mask=str, evidence={"inputSha256": "0" * 64})
    return feed(pipe, kit.vertical_scan())[0]


def test_lab_replay_and_unknown_sources_never_touch_physical_live_counters(tmp_path):
    store = LocalSocStore(tmp_path, APP, _make_users())
    engine = AlertEngine(tmp_path / "alerts.json", on_alert=store.ingest_live_alert)
    assert engine.ingest(signal_from("lab_live"))["decision"] == "alerted"
    assert engine.ingest(signal_from("offline_replay") | {"dedupKey": "replay"})["decision"] == "alerted"
    assert engine.ingest(signal_from("lab_simulation") | {"dedupKey": "sim"})["decision"] == "rejected_source"
    for bad in ("research", "", None, "LIVE", "physical"):
        assert engine.ingest(signal_from("lab_live") | {"source": bad, "dedupKey": f"bad-{bad}"})["decision"] == "rejected_source"
    summary = engine.summary()["alerts"]
    assert summary["live"]["total"] == 0 and summary["live"]["decisions"]["alerted"] == 0
    assert summary["lab_live"]["total"] == 1 and summary["offline_replay"]["total"] == 1
    assert engine.list(source="live")["total"] == 0
    origins = {s["origin"] for s in store.signals if s.get("alert_id")}
    assert origins == {"lab_live", "offline_replay"}
    assert store.detections_summary()["by_origin"]["live"] == 0
    assert store.incidents_summary(ADMIN)["by_origin"]["live"] == 0
    with pytest.raises(ValueError):
        store.ingest_live_alert(engine.list(source="lab_live")["items"][0] | {"source": "research"})


def test_pipeline_rejects_unknown_sources():
    for bad in ("research", "", None, "physical"):
        with pytest.raises(ValueError):
            LiveIdsPipeline(source=bad, mask=str, evidence={})


def test_lab_alert_api_view_keeps_the_lab_source_end_to_end(tmp_path):
    store = LocalSocStore(tmp_path, APP, _make_users())
    engine = AlertEngine(tmp_path / "alerts.json", on_alert=store.ingest_live_alert)
    rows = sorted(lab_scan(start=1_800_000_000.0), key=lambda r: r[0])
    run_capture(LAB, rows, lab_consent(tmp_path), pcap=null_pcap(rows), sink=engine.ingest)
    alert = engine.list(source="lab_live")["items"][0]
    assert alert["source"] == "lab_live" and alert["evidence"]["physicalNetwork"] is False
    signal = next(s for s in store.signals if s.get("alert_id") == alert["id"])
    assert signal["origin"] == "lab_live" and {r["log_file"] for r in signal["evidence_rows"]} == {"virtual-lab-ring-buffer"}
    incident = store.incident_detail(alert["incidentId"], ADMIN)
    assert incident["origin"] == "lab_live"
    assert store.incident_evidence(alert["incidentId"])["chain"][0] == "virtual_lab_capture"
    assert SCANNER not in json.dumps(alert) and TARGET not in json.dumps(alert)


# ------------------------------------------------------------------ orbital topology
def test_orbital_shows_lab_incident_evidence_masked_and_source_labelled(tmp_path):
    store = LocalSocStore(tmp_path, APP, _make_users())
    engine = AlertEngine(tmp_path / "alerts.json", on_alert=store.ingest_live_alert)
    rows = sorted(lab_scan(start=1_800_000_000.0), key=lambda r: r[0])
    run_capture(LAB, rows, lab_consent(tmp_path), pcap=null_pcap(rows), sink=engine.ingest)
    alert = engine.list(source="lab_live")["items"][0]
    page = store.visualization_observations({"incident_id": alert["incidentId"]})
    observations = page["observations"]
    assert observations and len(observations) == len(alert["evidence"]["samples"])
    assert {o["origin"] for o in observations} == {"lab_live"}
    assert {o["src_class"] for o in observations} == {"masked"} and {o["dst_class"] for o in observations} == {"masked"}
    assert all(o["is_synthetic"] is False and o["log_file"] == "virtual-lab-ring-buffer" for o in observations)
    assert all(not k.startswith("_") for o in observations for k in o)
    assert page["geography"] == "unavailable"
    assert SCANNER not in json.dumps(page) and TARGET not in json.dumps(page)
    assert {o["src_ip"] for o in observations} == {alert["sourceEndpoint"]}
    assert [i["id"] for i in page["incidents"]] == [alert["incidentId"]]
    assert page["signals"] and set(page["signals"][0]["event_ids"]) == {o["id"] for o in observations}
    # Filters still apply; the general (offline) topology never mixes in live or lab rows.
    assert store.visualization_observations({"incident_id": alert["incidentId"], "protocol": "udp"})["observations"] == []
    assert store.visualization_observations({"incident_id": alert["incidentId"], "severity": "low"})["observations"] == []
    assert not [o for o in store.visualization_observations({})["observations"] if o["origin"] == "lab_live"]
