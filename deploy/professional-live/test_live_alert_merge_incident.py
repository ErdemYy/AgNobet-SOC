"""A merged live alert (dedup/cooldown) must carry its later window into the SOC signal and incident.

Found in the 2026-12-09 PortScan lab acceptance: the alert's lastSeen moved to the second window while the
incident kept the first window's observation range.
"""

import pytest

import ids_testkit as kit
from live_alerts import AlertEngine
from live_ids import LiveIdsPipeline
from soc_engine import LocalSocStore
from test_live_ids import ADMIN, APP, feed
from test_soc_engine_and_api import _make_users


def lab_scan(start, ports=range(1000, 1040)):
    p = LiveIdsPipeline(source="lab_live", mask=str,
                        evidence={"captureSession": "lab-session", "inputSha256": "0" * 64})
    return feed(p, kit.vertical_scan(start=start, ports=ports))[0]


def wire(tmp_path):
    store = LocalSocStore(tmp_path, APP, _make_users())
    engine = AlertEngine(tmp_path / "live-alerts.json", on_alert=store.ingest_live_alert,
                         on_merge=store.refresh_live_alert)
    return store, engine


def test_merged_window_extends_incident_signal_and_timeline(tmp_path):
    store, engine = wire(tmp_path)
    first = engine.ingest(lab_scan(1_700_000_000.0))
    incident_id = first["incidentId"]
    before = store.incident_detail(incident_id, ADMIN)
    signal_id = before["signals"][0]["id"]
    store.signals_by_id[signal_id]["review_status"] = "reviewed"      # analyst state must survive the merge

    merged = engine.ingest(lab_scan(1_700_000_060.0, ports=range(2000, 2120)))   # later window, 120 ports -> high
    assert merged["decision"] == "merged" and merged["alertId"] == first["alertId"]
    alert = engine.get(first["alertId"])
    assert alert["occurrences"] == 2 and alert["severity"] == "high" and "incidentError" not in alert

    inc = store.incident_detail(incident_id, ADMIN)
    assert inc["origin"] == "lab_live" and inc["signal_count"] == 1           # one alert, one signal
    assert inc["first_observed_at"] == before["first_observed_at"]
    assert inc["last_observed_at"] == alert["lastSeen"] > before["last_observed_at"]
    assert inc["computed_severity"] == "high" and inc["severity"] == "high"
    member = inc["signals"][0]
    assert member["id"] == signal_id and member["severity"] == "high"
    assert member["last_observed_at"] == alert["lastSeen"]
    sig = store.signals_by_id[signal_id]
    assert sig["review_status"] == "reviewed" and sig["window_end"] == alert["lastSeen"]
    assert sig["context"]["metrics"]["distinctProbedPorts"] == 120
    # Evidence rows describe the alert's current window only.
    rows = sig["evidence_rows"]
    assert rows and all(r["observed_at"] >= alert["window"]["start"] for r in rows)
    merged_events = [t for t in store.incidents_by_id[incident_id]["timeline"] if (t.get("details") or {}).get("merged")]
    assert len(merged_events) == 1 and merged_events[0]["details"]["occurrences"] == 2

    # Restart: the extended range is persisted.
    again = LocalSocStore(tmp_path, APP, _make_users())
    assert again.incident_detail(incident_id, ADMIN)["last_observed_at"] == alert["lastSeen"]


def test_weaker_merged_window_only_extends_last_seen(tmp_path):
    store, engine = wire(tmp_path)
    first = engine.ingest(lab_scan(1_700_000_000.0, ports=range(2000, 2120)))   # high first
    incident_id = first["incidentId"]
    engine.ingest(lab_scan(1_700_000_060.0))                                    # medium later
    alert = engine.get(first["alertId"])
    inc = store.incident_detail(incident_id, ADMIN)
    assert alert["severity"] == "high" and inc["severity"] == "high"
    assert inc["last_observed_at"] == alert["lastSeen"]


def test_merge_write_failure_rolls_back_and_is_recorded(tmp_path, monkeypatch):
    import soc_engine

    store, engine = wire(tmp_path)
    first = engine.ingest(lab_scan(1_700_000_000.0))
    incident_id = first["incidentId"]
    before = store.incident_detail(incident_id, ADMIN)
    signal_before = dict(store.signals_by_id[before["signals"][0]["id"]])
    timeline_before = list(store.incidents_by_id[incident_id]["timeline"])

    def fail(*_a, **_k):
        raise OSError("disk full")

    monkeypatch.setattr(soc_engine, "_atomic_write_json", fail)
    merged = engine.ingest(lab_scan(1_700_000_060.0))
    assert merged["decision"] == "merged"
    monkeypatch.undo()
    assert engine.get(first["alertId"])["incidentError"] == "OSError"
    after = store.incident_detail(incident_id, ADMIN)
    assert after["last_observed_at"] == before["last_observed_at"] and store.incidents_by_id[incident_id]["timeline"] == timeline_before
    assert store.signals_by_id[signal_before["id"]] == signal_before


def test_refresh_rejects_unsupported_source_and_unknown_alert(tmp_path):
    store, _ = wire(tmp_path)
    with pytest.raises(ValueError):
        store.refresh_live_alert({"source": "lab_simulation"})
    engine = AlertEngine(None)
    alert = engine.get(engine.ingest(lab_scan(1_700_000_000.0))["alertId"])
    assert store.refresh_live_alert(alert) is None                     # never ingested: nothing to extend
