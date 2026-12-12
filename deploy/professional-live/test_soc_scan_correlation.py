"""Phase 4D: one PortScan session, two evidence paths, two incidents — by design, never merged.

The Phase 4C acceptance opened `portscan_behavior` (high, live alert path, endpoints pseudonymised) and `port_scan`
(medium, offline engine run path, real lab IPs) incidents for the same scan. They are kept apart on purpose:
* the live path anchors on a keyed pseudonym and the run path on the recorded IP, so matching them would need the
  pseudonym key to be reversed or the real IP copied into a pseudonymised case;
* each incident is a different kind of evidence (RAM-only live detector vs. post-hoc Suricata/Zeek analysis) with
  its own severity, signal ids and analyst state.
These tests pin that separation even when the two paths report the very same IP and window, and pin that analyst
notes and closed incidents on either side survive later activity.
"""

from __future__ import annotations

import soc_engine
from soc_engine import LIVE_INCIDENT_RULE
from test_live_alert_merge_incident import lab_scan, wire
from test_live_ids import ADMIN


def _engine_portscan_signal(live_sig: dict, signal_id: str) -> dict:
    """A run-derived port_scan signal for the same actor, target and window (as _run_detectors emits it)."""
    sig = dict(live_sig)
    sig.update({"id": signal_id, "detector": "port_scan", "rule": "vertical_port_scan", "severity": "medium",
                "confidence": 0.7, "evidence_count": 99, "domain": None, "alert_id": None,
                "title_en": "Vertical port scan", "title_tr": "Dikey port taraması", "mitre_techniques": ["T1046"],
                "run_ids": ["run-4c"]})
    return sig


def _engine_incident(store, live_sig):
    sig = _engine_portscan_signal(live_sig, "00000000-0000-5000-8000-0000000000e1")
    store.signals.append(sig)
    store.signals_by_id[sig["id"]] = sig
    [inc] = soc_engine._correlate_incidents([sig])        # the add_run path for a published engine run
    store.incidents_by_id[inc["id"]] = inc
    return inc, sig


def test_live_and_engine_incidents_for_one_scan_stay_separate_with_their_own_identity(tmp_path):
    store, engine = wire(tmp_path)
    first = engine.ingest(lab_scan(1_700_000_000.0, ports=range(1000, 1120)))   # 120 ports -> high
    live_inc = store.incidents_by_id[first["incidentId"]]
    live_sig = store.signals_by_id[live_inc["signals"][0]["id"]]
    eng_inc, eng_sig = _engine_incident(store, live_sig)
    assert live_sig["src_ip"] == eng_sig["src_ip"]                     # same actor, same target, same window

    # A later live alert from the same actor extends the live case only.
    later = engine.ingest(lab_scan(1_700_000_600.0, ports=range(3000, 3040)))
    assert later["incidentId"] == live_inc["id"]

    assert live_inc["id"] != eng_inc["id"]
    assert live_inc["rule_id"] == LIVE_INCIDENT_RULE and eng_inc["rule_id"] != LIVE_INCIDENT_RULE
    assert live_inc["severity"] == "high" and live_inc["detectors"] == ["portscan_behavior"]
    assert eng_inc["severity"] == "medium" and eng_inc["detectors"] == ["port_scan"]
    assert {m["id"] for m in eng_inc["signals"]} == {eng_sig["id"]}
    assert eng_sig["id"] not in {m["id"] for m in live_inc["signals"]}
    assert {live_inc["origin"], eng_inc["origin"]} == {"lab_live"}


def test_notes_and_closed_engine_incident_survive_later_live_activity_and_rerun(tmp_path):
    store, engine = wire(tmp_path)
    first = engine.ingest(lab_scan(1_700_000_000.0, ports=range(1000, 1120)))
    live_inc = store.incidents_by_id[first["incidentId"]]
    live_sig = store.signals_by_id[live_inc["signals"][0]["id"]]
    eng_inc, eng_sig = _engine_incident(store, live_sig)

    status, _ = store.incident_add_note(live_inc["id"], {"body": "lab acceptance scan", "client_request_id": "n1"},
                                        ADMIN)
    assert status in (200, 201)
    eng_inc.update({"status": "closed", "closure_reason": "verified lab acceptance"})
    closed = dict(eng_inc)

    engine.ingest(lab_scan(1_700_000_600.0, ports=range(3000, 3040)))
    # Re-loading the same engine run re-derives the same deterministic incident id; add_run keeps the stored case.
    [again] = soc_engine._correlate_incidents([eng_sig])
    assert again["id"] == eng_inc["id"] and store.incidents_by_id[eng_inc["id"]] is eng_inc
    assert eng_inc == closed
    assert [n["body"] for n in live_inc["notes"].values()] == ["lab acceptance scan"]
    assert live_inc["signal_count"] == 2 and eng_sig["id"] not in {m["id"] for m in live_inc["signals"]}
