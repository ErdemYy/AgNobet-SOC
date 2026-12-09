"""PortScan final-readiness contract: alert -> signal -> incident -> evidence after on_merge/refresh_live_alert.

Complements test_live_alert_merge_incident.py (merge extends range/severity, weaker window, rollback, bad input)
with the analyst, duplicate, closed-incident and source-separation guarantees.
"""

import json

import ids_testkit as kit
from live_alerts import AlertEngine
from live_ids import EVIDENCE_SAMPLES, LiveIdsPipeline
from soc_engine import LocalSocStore
from test_live_ids import ADMIN, APP, feed
from test_soc_engine_and_api import _make_users

WIDE = range(2000, 2120)          # 120 ports -> high
LAB_CHAIN = ["virtual_lab_capture", "packet_header", "lab_live_signal", "lab_live_alert", "incident"]


def scan(source, start, ports=range(1000, 1040)):
    p = LiveIdsPipeline(source=source, mask=str, evidence={"captureSession": f"{source}-session", "inputSha256": "0" * 64})
    return feed(p, kit.vertical_scan(start=start, ports=ports))[0]


def wire(tmp_path):
    store = LocalSocStore(tmp_path, APP, _make_users())
    engine = AlertEngine(tmp_path / "live-alerts.json", on_alert=store.ingest_live_alert,
                         on_merge=store.refresh_live_alert)
    return store, engine


def origin_incidents(store, origin):
    return [i for i in store.incidents_by_id.values() if i["origin"] == origin]


def test_alert_signal_incident_evidence_are_linked(tmp_path):
    store, engine = wire(tmp_path)
    result = engine.ingest(scan("lab_live", 1_700_000_000.0))
    alert = engine.get(result["alertId"])
    inc = store.incident_detail(result["incidentId"], ADMIN)
    sig = store.signals_by_id[inc["signals"][0]["id"]]
    assert alert["incidentId"] == inc["id"] and sig["alert_id"] == alert["id"]
    assert sig["origin"] == inc["origin"] == alert["source"] == "lab_live"
    assert (sig["window_start"], sig["window_end"]) == (alert["firstSeen"], alert["lastSeen"])
    assert len(sig["evidence_rows"]) == len(alert["evidence"]["samples"]) == EVIDENCE_SAMPLES
    evidence = store.incident_evidence(inc["id"])
    assert evidence["chain"] == LAB_CHAIN
    assert evidence["signals"][0]["observations_listed"] == EVIDENCE_SAMPLES


def test_merge_preserves_analyst_decisions(tmp_path):
    store, engine = wire(tmp_path)
    first = engine.ingest(scan("lab_live", 1_700_000_000.0))
    inc_id = first["incidentId"]
    inc = store.incidents_by_id[inc_id]
    assert store.incident_assign(inc_id, {"expected_version": inc["version"], "assignee_id": ADMIN["id"]}, ADMIN)[0] == 200
    assert store.incident_transition(inc_id, {"expected_version": inc["version"], "to_status": "investigating",
                                              "reason": "lab acceptance"}, ADMIN)[0] == 200
    assert store.incident_severity(inc_id, {"expected_version": inc["version"], "severity": "low",
                                            "reason": "known lab scanner"}, ADMIN)[0] == 200
    assert store.incident_add_note(inc_id, {"body": "watching", "client_request_id": "n1"}, ADMIN)[0] in (200, 201)
    version = inc["version"]
    analyst_timeline = list(inc["timeline"])

    engine.ingest(scan("lab_live", 1_700_000_060.0, ports=WIDE))
    inc = store.incidents_by_id[inc_id]
    assert inc["status"] == "investigating" and inc["assignee"]["id"] == ADMIN["id"]
    assert inc["severity_overridden"] and inc["severity"] == "low" and inc["computed_severity"] == "high"
    assert inc["notes"]["n1"]["body"] == "watching"
    assert inc["timeline"][:len(analyst_timeline)] == analyst_timeline      # history is only appended to
    # The merge is not an analyst edit: the analyst's next action with the version they hold still applies.
    assert inc["version"] == version
    assert store.incident_add_note(inc_id, {"body": "after merge", "client_request_id": "n2"}, ADMIN)[0] in (200, 201)


def test_repeats_never_open_new_incidents(tmp_path):
    store, engine = wire(tmp_path)
    signal = scan("lab_live", 1_700_000_000.0)
    first = engine.ingest(signal)
    assert engine.ingest(dict(signal))["decision"] == "duplicate_evidence"
    assert engine.ingest(scan("lab_live", 1_700_000_060.0))["decision"] == "merged"
    assert engine.ingest(scan("lab_live", 1_700_000_120.0, ports=WIDE))["decision"] == "merged"
    assert [i["id"] for i in origin_incidents(store, "lab_live")] == [first["incidentId"]]
    assert engine.get(first["alertId"])["occurrences"] == 3
    # A new alert after the cooldown from the same actor joins the open incident instead of opening another.
    later = engine.ingest(scan("lab_live", 1_700_001_000.0))
    assert later["decision"] == "alerted" and later["incidentId"] == first["incidentId"]
    assert len(origin_incidents(store, "lab_live")) == 1
    assert store.incident_detail(first["incidentId"], ADMIN)["signal_count"] == 2


def test_closed_incident_is_not_rewritten_by_later_merges(tmp_path):
    store, engine = wire(tmp_path)
    first = engine.ingest(scan("lab_live", 1_700_000_000.0))
    inc_id = first["incidentId"]
    inc = store.incidents_by_id[inc_id]
    assert store.incident_disposition(inc_id, {"expected_version": inc["version"], "disposition": "true_positive",
                                               "reason": "lab scan confirmed"}, ADMIN)[0] == 200
    assert store.incident_transition(inc_id, {"expected_version": inc["version"], "to_status": "investigating",
                                              "reason": "review"}, ADMIN)[0] == 200
    assert store.incident_transition(inc_id, {"expected_version": inc["version"], "to_status": "resolved",
                                              "reason": "done"}, ADMIN)[0] == 200
    frozen_inc = json.dumps(store.incidents_by_id[inc_id], sort_keys=True)
    frozen_sig = json.dumps(store.signals_by_id[inc["signals"][0]["id"]], sort_keys=True)
    merged = engine.ingest(scan("lab_live", 1_700_000_060.0, ports=WIDE))
    assert merged["decision"] == "merged"
    alert = engine.get(first["alertId"])
    assert alert["occurrences"] == 2 and "incidentError" not in alert      # visible on the alert only
    assert json.dumps(store.incidents_by_id[inc_id], sort_keys=True) == frozen_inc
    assert json.dumps(store.signals_by_id[inc["signals"][0]["id"]], sort_keys=True) == frozen_sig
    assert len(origin_incidents(store, "lab_live")) == 1


def test_lab_and_physical_live_stay_separate_through_merges(tmp_path):
    store, engine = wire(tmp_path)
    lab = engine.ingest(scan("lab_live", 1_700_000_000.0))
    live = engine.ingest(scan("live", 1_700_000_000.0))                       # same masked endpoints
    assert lab["incidentId"] != live["incidentId"]
    live_before = json.dumps(store.incidents_by_id[live["incidentId"]], sort_keys=True)
    assert engine.ingest(scan("lab_live", 1_700_000_060.0, ports=WIDE))["alertId"] == lab["alertId"]
    assert json.dumps(store.incidents_by_id[live["incidentId"]], sort_keys=True) == live_before
    assert store.incidents_by_id[lab["incidentId"]]["origin"] == "lab_live"
    summary = engine.summary()["alerts"]
    assert summary["lab_live"]["total"] == 1 and summary["live"]["total"] == 1
    by_origin = store.incidents_summary(ADMIN)["by_origin"]
    assert by_origin["lab_live"] == 1 and by_origin["live"] == 1


def test_planned_live_merge_schedule_escalates_the_same_incident(tmp_path):
    """Schedule of docs/evidence/portscan-merge-live/run_merge_lab.py in ONE pipeline (one capture session):
    30 ports in window N, the 100 ports in window N+1, at the slower rate measured in the live run (17/s)."""
    store, engine = wire(tmp_path)
    p = LiveIdsPipeline(source="lab_live", mask=str, evidence={"captureSession": "s", "inputSha256": "0" * 64})
    boundary = 1_700_000_000.0
    rows = kit.vertical_scan(src="127.77.0.10", dst="127.77.0.20", start=boundary + 0.3,
                             ports=range(22001, 22031), spacing=1 / 17)
    rows += kit.vertical_scan(src="127.77.0.10", dst="127.77.0.20", start=boundary + 10.3,
                              ports=range(22001, 22101), spacing=1 / 17)
    signals = feed(p, rows)
    assert [(s["severity"], s["metrics"]["distinctProbedPorts"]) for s in signals] == [("medium", 30), ("high", 100)]
    first = engine.ingest(signals[0])
    inc_id = first["incidentId"]
    assert store.incidents_by_id[inc_id]["severity"] == "medium"
    second = engine.ingest(signals[1])
    assert second["decision"] == "merged" and second["alertId"] == first["alertId"]
    inc = store.incidents_by_id[inc_id]
    assert inc["severity"] == "high" and inc["last_observed_at"] == engine.get(first["alertId"])["lastSeen"]
    assert inc["timeline"][-1]["details"]["merged"] is True
    assert sum(1 for i in store.incidents_by_id.values() if i["origin"] == "lab_live") == 1
