"""A resolved/closed incident is the analyst's record: later merges of its alert must not change what the SOC
API serves for it (detail, evidence, timeline), also after a restart. Documents - without changing - the
current reopen behaviour: once an analyst reopens the incident, later merges extend it again.
"""

import json

import ids_testkit as kit
from live_alerts import AlertEngine
from live_ids import LiveIdsPipeline
from soc_engine import LocalSocStore
from test_live_ids import ADMIN, APP, feed
from test_soc_engine_and_api import _make_users


def scan(start, ports=range(1000, 1040)):
    p = LiveIdsPipeline(source="lab_live", mask=str, evidence={"captureSession": "s", "inputSha256": "0" * 64})
    return feed(p, kit.vertical_scan(start=start, ports=ports))[0]


def served(store, inc_id):
    return json.dumps({"detail": store.incident_detail(inc_id, ADMIN), "evidence": store.incident_evidence(inc_id),
                       "timeline": store.incident_timeline(inc_id)}, sort_keys=True, default=str)


def close(store, inc_id):
    inc = store.incidents_by_id[inc_id]
    for path, body in ((store.incident_disposition, {"disposition": "true_positive", "reason": "lab scan"}),
                       (store.incident_transition, {"to_status": "investigating", "reason": "review"}),
                       (store.incident_transition, {"to_status": "resolved", "reason": "done"}),
                       (store.incident_transition, {"to_status": "closed", "reason": "archived"})):
        assert path(inc_id, body | {"expected_version": inc["version"]}, ADMIN)[0] == 200


def test_closed_incident_evidence_and_history_survive_merges_and_restart(tmp_path):
    store = LocalSocStore(tmp_path, APP, _make_users())
    engine = AlertEngine(tmp_path / "live-alerts.json", on_alert=store.ingest_live_alert,
                         on_merge=store.refresh_live_alert)
    first = engine.ingest(scan(1_700_000_000.0))
    inc_id = first["incidentId"]
    close(store, inc_id)
    assert store.incidents_by_id[inc_id]["status"] == "closed"
    frozen = served(store, inc_id)

    assert engine.ingest(scan(1_700_000_060.0))["decision"] == "merged"
    assert engine.ingest(scan(1_700_000_120.0, ports=range(2000, 2120)))["decision"] == "merged"   # high window
    alert = engine.get(first["alertId"])
    assert alert["occurrences"] == 3 and alert["severity"] == "high" and "incidentError" not in alert
    assert served(store, inc_id) == frozen
    assert len([i for i in store.incidents_by_id.values() if i["origin"] == "lab_live"]) == 1   # no new incident
    restarted = LocalSocStore(tmp_path, APP, _make_users())
    assert served(restarted, inc_id) == frozen


def test_current_reopen_behaviour_extends_the_reopened_incident(tmp_path):
    store = LocalSocStore(tmp_path, APP, _make_users())
    engine = AlertEngine(tmp_path / "live-alerts.json", on_alert=store.ingest_live_alert,
                         on_merge=store.refresh_live_alert)
    first = engine.ingest(scan(1_700_000_000.0))
    inc_id = first["incidentId"]
    close(store, inc_id)
    engine.ingest(scan(1_700_000_060.0))                      # while closed: not applied
    closed_last = store.incidents_by_id[inc_id]["last_observed_at"]
    inc = store.incidents_by_id[inc_id]
    assert store.incident_transition(inc_id, {"expected_version": inc["version"], "to_status": "investigating",
                                              "reason": "new activity"}, ADMIN)[0] == 200
    engine.ingest(scan(1_700_000_120.0))                      # after the analyst reopened it: applied
    alert = engine.get(first["alertId"])
    assert store.incidents_by_id[inc_id]["last_observed_at"] == alert["lastSeen"] > closed_last
