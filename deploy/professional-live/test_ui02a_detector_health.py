"""UI-02A: per-detector health fields. Observation only: no decision may depend on them. Offline data only."""

import json
import subprocess
from types import ModuleType

import pytest

import ids_testkit as kit
import live_ids
from test_detect03a_capacity import ROOT, ssh, status_of
from test_detect03a_reproduction import T0, peers, pipe, push

FIELDS = {"degradedReasons", "warmup", "lastWindowAt", "lastReliableWindowAt"}


def udp(start, seconds, *, per_second=20):
    return [(start + i / per_second, kit.frame("10.9.0.20", "10.9.0.53", 30000 + i % 500, 9999, proto=17))
            for i in range(int(seconds * per_second))]


def test_a_fresh_pipeline_reports_nothing_measured():
    for name, row in status_of(pipe()).items():
        assert row["lastWindowAt"] is row["lastReliableWindowAt"] is None
        assert row["degradedReasons"] == {}
        assert row["warmup"] == ({"requiredSeconds": 30, "observedSeconds": 0.0} if name == "udp_icmp_flood" else None)


def test_warm_up_is_reported_as_its_own_reason_and_ends():
    p = pipe()
    push(p, udp(T0, 20))
    row = status_of(p)["udp_icmp_flood"]
    assert 19 < row["warmup"]["observedSeconds"] <= 20
    push(p, udp(T0 + 20, 60))
    p.finish()
    row = status_of(p)["udp_icmp_flood"]
    assert row["warmup"] == {"requiredSeconds": 30, "observedSeconds": 30.0}
    assert set(row["degradedReasons"]) == {"conversation_history_warmup"}
    assert row["degradedReasons"]["conversation_history_warmup"] == row["degradedWindows"] < row["windows"]
    assert row["lastReliableWindowAt"] == row["lastWindowAt"]


def test_a_capacity_loss_names_its_reason_only_for_its_own_detector(monkeypatch):
    monkeypatch.setattr(live_ids, "MAX_BEACON_KEYS", 50)
    p = pipe()
    push(p, sorted(peers(200, T0 + 40, port=8080, spacing=0.05) + ssh(T0 + 41)))
    p.finish()
    rows = status_of(p)
    assert set(rows["beacon_periodicity"]["degradedReasons"]) == {"capacity_exceeded"}
    assert rows["beacon_periodicity"]["lastReliableWindowAt"] is None
    assert rows["beacon_periodicity"]["lastWindowAt"] is not None
    assert rows["auth_abuse_rate"]["degradedReasons"] == {}


def test_reasons_account_for_every_degraded_window_and_times_never_pass_the_last_packet():
    rows = [(t, d[:40] if i % 3 == 0 else d) for i, (t, d) in enumerate(udp(T0, 70) + ssh(T0 + 71))]
    p = pipe()
    push(p, rows)
    p.finish()
    last = live_ids.iso(rows[-1][0])
    for row in status_of(p).values():
        assert (row["degradedWindows"] > 0) == bool(row["degradedReasons"])
        assert all(0 < n <= row["degradedWindows"] for n in row["degradedReasons"].values())
        assert row["lastWindowAt"] is None or row["lastWindowAt"] <= last
    json.dumps(p.status(), allow_nan=False)


# Accepted engines and the observation fields each of them did not have yet.
ACCEPTED = {"40f0229": FIELDS | {"ownTable"}, "3ee89d5": {"ownTable"}}   # DETECT-03A.1, UI-02B.1


def accepted(commit):
    try:
        source = subprocess.run(["git", "show", f"{commit}:deploy/professional-live/live_ids.py"], cwd=ROOT,
                                check=True, capture_output=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("needs the Git history")
    module = ModuleType("live_ids_accepted")
    exec(compile(source, "live_ids_accepted.py", "exec"), module.__dict__)
    return module


@pytest.mark.parametrize("commit", ACCEPTED)
@pytest.mark.parametrize("pressure", [False, True])
@pytest.mark.parametrize("cut", [False, True])
def test_signals_and_every_older_counter_equal_the_accepted_engine(cut, pressure, commit):
    rows = kit.vertical_scan(start=T0) + kit.web_sessions(start=T0 + 20) + ssh(T0 + 45)
    rows += [(T0 + 60 + i * 60, kit.frame("10.9.0.55", "203.0.113.10", 44000 + i, 8080)) for i in range(20)]
    rows += [(T0 + 200 + i * 0.002, kit.frame(f"198.51.100.{i % 60 + 1}", "10.9.0.80", 1000 + i, 80)) for i in range(4000)]
    rows += [(T0 + 300 + i * 0.0002, kit.frame("203.0.113.9", "10.9.0.80", 5000, 7000, proto=17)) for i in range(30_000)]
    rows.sort(key=lambda r: r[0])
    if cut:
        rows = [(t, d[:40] if i % 3 == 0 else d) for i, (t, d) in enumerate(rows)]
    out = []
    for module in (accepted(commit), live_ids):
        saved = module.MAX_STATE_ITEMS, module.MAX_BEACON_KEYS
        if pressure:
            module.MAX_STATE_ITEMS, module.MAX_BEACON_KEYS = 100, 20
        try:
            windows = []
            p = module.LiveIdsPipeline(source="offline_replay", mask=str, evidence={"inputSha256": "0" * 64},
                                       window_sink=lambda *row, seen=windows: seen.append(row))
            for record in kit.records(rows):
                p.observe(record)
            p.finish()
        finally:
            module.MAX_STATE_ITEMS, module.MAX_BEACON_KEYS = saved
        status = p.status()
        for row in status["detectors"]["items"].values():
            for field in ACCEPTED[commit]:
                row.pop(field, None)
        out.append((p.signals, windows, status))
        assert (p.capacity_events > 0) == pressure
    assert out[0] == out[1]
    assert out[1][0]
