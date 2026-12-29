"""UI-02B.2: why a capture ended, and how full a detector's own table is. Offline data only; nothing is captured."""

import json
import time

import live_ids
import pytest
from lab_reference import ReferenceLog
from test_detect03a_capacity import status_of
from test_detect03a_reproduction import T0, peers, pipe, push
from test_live_network import server  # noqa: F401 - fixture


# ------------------------------------------------------------------ own table of the beacon detector
def test_only_the_beacon_detector_reports_an_own_table_and_it_starts_empty():
    rows = status_of(pipe())
    assert rows["beacon_periodicity"]["ownTable"] == {"kind": "connection_history", "items": 0,
                                                      "limit": live_ids.MAX_BEACON_KEYS}
    assert all(row["ownTable"] is None for name, row in rows.items() if name != "beacon_periodicity")


def test_own_table_counts_records_and_never_passes_its_limit(monkeypatch):
    p = pipe()
    push(p, peers(30, T0, port=8080, spacing=0.05))
    assert status_of(p)["beacon_periodicity"]["ownTable"]["items"] == 30
    monkeypatch.setattr(live_ids, "MAX_BEACON_KEYS", 50)
    push(p, peers(200, T0 + 40, port=8081, spacing=0.05))
    row = status_of(p)["beacon_periodicity"]
    assert row["ownTable"] == {"kind": "connection_history", "items": 50, "limit": 50}
    assert row["losses"]["connection_history"] == row["capacityEvents"] > 0
    assert row["stateItems"] is None          # still not part of the shared pool


# ------------------------------------------------------------------ end reasons
def lab(srv, phase, *, cancel=None, batch="attack-lab/x/1", owner="alive"):
    srv.attack_lab.current = {"scenario": "normal", "phase": phase}
    srv.attack_lab.cancel_info = {"reason": cancel} if cancel else None
    srv.attack_lab.batch = batch
    with srv.lock:
        srv.live_owner = owner
        srv.sessions["alive"] = (time.monotonic() + 60, {"user": {"role": "admin"}})


def seal(srv, tmp_path, completion, batch="attack-lab/x/1", scenario="normal"):
    log = srv.attack_lab.reference_log = ReferenceLog(tmp_path / "ref.jsonl")
    log.append(run_group=batch, scenario=scenario, started_utc="2026-12-22T10:00:00Z", ended_utc="2026-12-22T10:00:05Z",
               started_mono=1.0, ended_mono=6.0, completion=completion, coverage="both_directions", snaplen=128,
               counters={}, preregistration="e" * 64)


def test_the_lab_names_the_real_reason(server, tmp_path):  # noqa: F811
    srv = server[0]
    lab(srv, "evaluating")
    assert srv.attack_end_reason() == "attack_lab_completed"
    lab(srv, "attacking")                                    # an error ended the run
    assert srv.attack_end_reason() == "attack_lab_failed"
    lab(srv, "starting_capture", cancel="user_stopped")
    assert srv.attack_end_reason() == "user_stopped"
    lab(srv, "attacking", cancel="application_shutdown")
    assert srv.attack_end_reason() == "server_shutdown"
    lab(srv, "attacking", owner="signed-out")
    assert srv.attack_end_reason() == "session_ended"


@pytest.mark.parametrize("completion, expected", [
    ("cancelled", "user_stopped"),
    ("completed", "attack_lab_completed"),                   # the stop arrived after the traffic had ended
    ("aborted", "attack_lab_done"),                          # neither: not claimed
])
def test_a_stop_is_judged_by_the_sealed_record(server, tmp_path, completion, expected):  # noqa: F811
    srv = server[0]
    lab(srv, "evaluating", cancel="user_stopped")
    seal(srv, tmp_path, completion)
    assert srv.attack_end_reason() == expected


def test_a_record_of_another_run_or_no_record_proves_nothing(server, tmp_path):  # noqa: F811
    srv = server[0]
    lab(srv, "evaluating", cancel="user_stopped")
    srv.attack_lab.reference_log = None
    assert srv.attack_end_reason() == "attack_lab_done"
    seal(srv, tmp_path, "cancelled", batch="attack-lab/x/0")
    assert srv.attack_end_reason() == "attack_lab_done"
    (tmp_path / "ref.jsonl").write_text("not json\n", encoding="utf-8")
    assert srv.attack_end_reason() == "attack_lab_done"


def test_the_timeline_repeats_the_reason_the_capture_recorded_first(server, monkeypatch):  # noqa: F811
    srv = server[0]
    lab(srv, "evaluating")
    status = {"state": "running", "reason": None}
    monkeypatch.setattr(srv.capture, "status", lambda: dict(status))
    # The packet limit had stopped the capture just before the lab asked for it.
    monkeypatch.setattr(srv.capture, "stop", lambda reason: status.update(state="stopped", reason="packet_rate_limit"))
    srv.stop_attack_capture()
    assert srv.studio.timeline[0]["reason"] == "packet_rate_limit"
    status.update(state="running", reason=None)
    monkeypatch.setattr(srv.capture, "stop", lambda reason: status.update(state="stopped", reason=reason))
    srv.stop_attack_capture()
    assert srv.studio.timeline[0]["reason"] == "attack_lab_completed"
    assert "attack_lab_done" not in json.dumps(list(srv.studio.timeline))
