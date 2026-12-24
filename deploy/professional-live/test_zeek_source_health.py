"""B18 in the Windows store: a lost Zeek connection log is reported beside the sensor's status, never as an alarm.

Recorded Zeek 9.0.2 output, temporary folders and a fake clock. No engine, WSL distribution or adapter is started.
"""
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import ids_engines as ie
import pytest
from soc_engine import SENSOR_SURICATA_ID, SENSOR_ZEEK_902_ID, LocalSocStore
from test_ids_engines import READY, _pcap, recorded_suricata, recorded_zeek
from test_soc_engine_and_api import _make_users

ADMIN, ANALYST = {"role": "admin", "id": "a1"}, {"role": "analyst", "id": "a2"}


class Rig:
    def __init__(self, tmp_path):
        self.profile, self.root = tmp_path / "profile", tmp_path / "root"
        self.now = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
        self.profile.mkdir()
        self.root.mkdir()

    def analyse(self, tmp_path):
        out = ie.analyze_offline(_pcap(tmp_path), self.profile / "engine_runs", origin="lab_simulation",
                                 classification="lab_fixture", suricata=recorded_suricata, zeek=recorded_zeek,
                                 zeek_state=READY, state_dir=tmp_path)
        self.log = Path(out["run_dir"]) / "zeek" / "conn.log"
        return self

    def start(self):
        self.store = LocalSocStore(self.profile, self.root, _make_users(), recorded=False)
        self.store.source_clock = lambda: self.now
        return self

    def health(self, user=ADMIN):
        items = self.store.sensors_list(user)["items"]
        return next(s for s in items if s["id"] == SENSOR_ZEEK_902_ID)

    def state(self):
        return self.health()["source_health"]["state"]

    def later(self, seconds):
        self.now += timedelta(seconds=seconds)

    def facts(self):
        """Everything a health notice must not touch."""
        s = self.store
        return ([e["id"] for e in s.events], [g["id"] for g in s.signals], sorted(s.incidents_by_id),
                len(s.audit_entries))


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path).analyse(tmp_path).start()


def test_no_zeek_or_no_run_or_disabled_is_not_a_fault(tmp_path):
    rig = Rig(tmp_path).start()
    rig.store.zeek_installed = lambda: False
    assert rig.state() == "not_installed"
    rig.store.zeek_installed = lambda: True
    assert rig.state() == "not_configured"
    rig.store.sensors_by_id[SENSOR_ZEEK_902_ID]["enabled"] = False
    health = rig.health()["source_health"]
    assert (health["state"], health["warning"]) == ("disabled", False)
    others = [s for s in rig.store.sensors_list(ADMIN)["items"] if s["id"] == SENSOR_SURICATA_ID]
    assert others
    assert "source_health" not in others[0]


def test_an_update_answers_with_the_same_sensor_as_a_read(rig):
    sensor = rig.health()
    code, updated = rig.store.sensor_patch(
        SENSOR_ZEEK_902_ID, {"expected_updated_at": sensor["updated_at"], "description": "x"}, ADMIN)
    assert code == 200
    assert updated == rig.store.sensor_get(SENSOR_ZEEK_902_ID, ADMIN)
    assert updated["source_health"]["state"] == "ok"


def test_a_lost_log_is_reported_once_and_changes_nothing_else(rig):
    before, sensor = rig.facts(), rig.health()
    assert sensor["source_health"]["state"] == "ok"
    kept = rig.log.read_bytes()
    rig.log.unlink()
    rig.later(5)
    assert rig.state() == "interrupted"
    for _ in range(20):
        rig.later(30)
        health = rig.health()
    source = health["source_health"]
    assert (source["state"], source["warning"], source["outages"], source["records"]) == ("missing", True, 1, 0)
    assert source["expected_records"] == len(kept.splitlines())
    assert source["last_ok_at"] == "2026-12-23T12:00:00Z"
    assert source["since"] == "2026-12-23T12:00:05Z"
    # the sensor's own status, records, signals, incidents and audit trail are as before
    assert (health["status"], health["status_reason"]) == (sensor["status"], sensor["status_reason"])
    assert rig.facts() == before
    rig.log.write_bytes(kept)
    source = rig.health()["source_health"]
    assert (source["state"], source["warning"]) == ("ok", False)
    assert rig.facts() == before  # nothing is loaded twice


def test_the_limit_a_clock_step_and_a_restart_inside_the_wait(rig):
    before, kept = rig.facts(), rig.log.read_bytes()
    assert rig.state() == "ok"
    rig.log.unlink()
    assert rig.state() == "interrupted"
    rig.later(29.999)
    assert rig.state() == "interrupted"
    rig.later(0.001)  # 30 s: an engineering assumption (CONFIRM_SECONDS), not a measured value
    assert rig.state() == "missing"
    rig.log.write_bytes(kept)
    assert rig.state() == "ok"
    rig.log.unlink()
    assert rig.state() == "interrupted"
    rig.later(-3600)  # the clock is set back: the loss is named, not hidden
    source = rig.health()["source_health"]
    assert (source["state"], source["outages"]) == ("missing", 2)
    rig.log.write_bytes(kept)
    assert rig.state() == "ok"
    assert rig.facts() == before
    rig.log.unlink()
    assert rig.state() == "interrupted"
    rig.start()  # a new process has not read this log itself, so it does not wait again
    source = rig.health()["source_health"]
    assert (source["state"], source["warning"], source["outages"]) == ("missing", True, 1)


def test_after_a_restart_the_loss_is_known_and_the_returning_log_is_loaded_once(rig):
    whole, kept = rig.facts(), rig.log.read_bytes()
    rig.log.unlink()
    rig.start()
    assert len(rig.store.events) == len(whole[0]) - len(kept.splitlines())
    source = rig.health()["source_health"]
    assert (source["state"], source["warning"]) == ("missing", True)
    assert source["last_ok_at"] == "2026-12-09T19:43:37Z"  # when the engine ended
    rig.log.write_bytes(kept)
    assert rig.state() == "ok"
    assert sorted(e["id"] for e in rig.store.events) == sorted(whole[0])
    for _ in range(3):
        rig.health()
    rig.start()
    assert rig.state() == "ok"
    assert sorted(e["id"] for e in rig.store.events) == sorted(whole[0])


def test_a_locked_log_does_not_stop_the_start(rig, monkeypatch):
    real_open, real_bytes = Path.open, Path.read_bytes

    def refuse(real):
        def call(self, *a, **k):
            if self.name == "conn.log":
                raise PermissionError(13, "denied", str(self))
            return real(self, *a, **k)
        return call

    monkeypatch.setattr(Path, "open", refuse(real_open))
    monkeypatch.setattr(Path, "read_bytes", refuse(real_bytes))
    rig.start()
    assert rig.store.events
    assert rig.state() == "unreadable"
    monkeypatch.undo()
    assert rig.state() == "ok"
    assert any(e["kind"] == "flow" and e["engine"] == "zeek" for e in rig.store.events)


def test_rotation_keeps_records_and_ids(rig):
    whole = sorted(e["id"] for e in rig.store.events)
    rows = rig.log.read_bytes().splitlines(keepends=True)
    rig.log.with_name("conn-26-12-23_15.00.00.log").write_bytes(b"".join(rows[:3]))
    rig.log.write_bytes(b"".join(rows[3:]))
    assert rig.state() == "ok"
    rig.start()
    assert sorted(e["id"] for e in rig.store.events) == whole
    assert rig.state() == "ok"
    # a record kept in both pieces is shown once
    rig.log.write_bytes(b"".join(rows[2:]))
    rig.start()
    assert len(rig.store.events) == len(whole)


def test_a_quiet_capture_is_waiting_not_missing(rig):
    manifest = rig.log.parent.parent / "manifest.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["engines"]["zeek"]["log_files"] = {"packet_filter.log": 1}
    manifest.write_text(json.dumps(data), encoding="utf-8")
    for log in rig.log.parent.glob("*.log"):
        log.unlink()
    rig.start()
    source = rig.health()["source_health"]
    assert (source["state"], source["warning"], source["last_ok_at"]) == ("waiting", False, None)


def test_roles_see_the_same_state_and_no_path(rig):
    rig.log.unlink()
    rig.start()
    admin, analyst = rig.health(ADMIN)["source_health"], rig.health(ANALYST)["source_health"]
    assert admin == analyst
    assert admin["state"] == "missing"
    text = json.dumps(rig.store.sensors_list(ANALYST))
    assert str(rig.profile) not in text
    assert "engine_runs" not in text
    rig.store.sensors_by_id[SENSOR_ZEEK_902_ID]["analyst_visible"] = False
    assert rig.store.sensor_get(SENSOR_ZEEK_902_ID, ANALYST) is None
    assert rig.store.sensor_get(SENSOR_ZEEK_902_ID, ADMIN)["source_health"]["state"] == "missing"
