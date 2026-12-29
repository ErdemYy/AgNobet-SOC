"""Server side of the latency contract: observed, decision, persisted and stored stamps (offline replay of fixtures)."""
import json

import lab_timing
import live_alerts
from live_alerts import AlertEngine
from test_detect02a2_lab_runtime import _run


def _signal():
    return next(s for s in _run("lab_live", True) if s["detector"] == "distributed_flood")


def test_stages_are_stamped_in_order_on_one_clock(tmp_path):
    path = tmp_path / "alerts.json"
    engine = AlertEngine(path)
    engine.ingest(_signal())
    lat = engine.list(source="lab_live")["items"][0]["latency"]
    order = [lat[k] for k in ("observed", "decision", "persisted", "stored")]
    assert [s["stage"] for s in order] == ["packet_observed", "detector_decision", "alert_persisted", "alert_stored"]
    assert {s["clockDomain"] for s in order} == {lab_timing.CLOCK_DOMAIN}
    assert [s["monotonic"] for s in order] == sorted(s["monotonic"] for s in order)
    assert lat["observed"]["packetUtc"].endswith("Z")   # pcap time; a closing capture may end the window after it
    assert "stored" not in json.loads(path.read_text(encoding="utf-8"))["alerts"][0]["latency"]   # known only after the write


def test_a_failed_write_leaves_no_store_time(tmp_path, monkeypatch):
    def full(*_a):
        raise OSError("disk full")

    engine = AlertEngine(tmp_path / "alerts.json")
    monkeypatch.setattr(live_alerts, "_atomic_write_json", full)
    assert engine.ingest(_signal())["decision"] == "alerted"
    assert "stored" not in engine.list()["items"][0]["latency"] and engine.persist_errors == 1


def test_untimed_sources_read_no_clock_and_keep_their_output(monkeypatch):
    def refuse():
        raise AssertionError("clock read on an untimed source")

    monkeypatch.setattr(lab_timing, "reading", refuse)
    assert not any("timing" in s for s in _run("offline_replay", True))
