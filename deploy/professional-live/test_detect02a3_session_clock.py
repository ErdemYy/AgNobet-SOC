"""DETECT-02A.3 (Ü1, Ü2): process session id and the high-resolution latency clock.

Mock captures and stub generators only (fixtures from the DETECT-02A.2 tests): no capture starts, no
packet is sent.
"""
import json

import attack_lab as al
import lab_timing
from lab_reference import ReferenceLog
from test_detect02a2_lab_runtime import ADMIN, Capture, make_lab, quick, signal, wait_idle  # noqa: F401


def _lines(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


def test_stamps_use_perf_counter_and_name_their_clock(monkeypatch):
    monkeypatch.setattr(lab_timing.time, "perf_counter", lambda: 123.4567891)
    monkeypatch.setattr(lab_timing.time, "monotonic", lambda: 999.0)
    s = lab_timing.stamp("alert_served")
    assert s["monotonic"] == 123.4567891 and s["clockSource"] == "perf_counter"
    assert s["clockDomain"] == lab_timing.CLOCK_DOMAIN and s["utcDomain"] == lab_timing.UTC_DOMAIN


def test_process_session_identifies_this_process():
    info = lab_timing.process_session()
    assert info["id"] == lab_timing.PROCESS_SESSION and info["id"].startswith("proc/")
    assert info["clockDomain"] == lab_timing.CLOCK_DOMAIN and info["clockSource"] == "perf_counter"
    assert info["startedUtc"].endswith("Z") and isinstance(info["pid"], int)


def test_records_carry_the_process_session_and_the_real_clock_domain(tmp_path, quick):
    cap = Capture([signal("portscan_behavior")])
    lab, _, arc = make_lab(tmp_path, cap)
    for batch in (["portscan"], ["normal"]):
        lab.start(batch, ADMIN, "tok")
        wait_idle(lab)
    refs = _lines(tmp_path / "ref.jsonl")
    assert refs[0]["runGroup"] != refs[1]["runGroup"]                     # two batches ...
    assert {r["processSession"] for r in refs} == {lab_timing.PROCESS_SESSION}   # ... one operator session
    for r in refs:
        assert r["clock"]["domain"] == lab_timing.CLOCK_DOMAIN and r["clock"]["source"] == "perf_counter"
        assert r["clock"]["endedMonotonic"] >= r["clock"]["startedMonotonic"]
    runs = arc.load()
    assert [r["processSession"] for r in runs] == [lab_timing.PROCESS_SESSION] * 2
    assert runs[0]["reference"]["processSession"] == lab_timing.PROCESS_SESSION
    assert lab.results["portscan"]["processSession"] == lab_timing.PROCESS_SESSION


def test_a_restart_is_a_new_session_on_the_same_chain(tmp_path, quick, monkeypatch):
    cap = Capture()
    lab, _, _ = make_lab(tmp_path, cap)
    lab.start(["normal"], ADMIN, "tok")
    wait_idle(lab)
    # A new process: new session and clock domain, the log file reopened and its chain verified.
    monkeypatch.setattr(lab_timing, "PROCESS_SESSION", "proc/" + "b" * 16)
    monkeypatch.setattr(lab_timing, "CLOCK_DOMAIN", "sensor-proc/" + "b" * 12)
    lab2, ref2, _ = make_lab(tmp_path, cap)
    assert ref2.error is None and ref2.count == 1
    lab2.start(["normal"], ADMIN, "tok")
    wait_idle(lab2)
    refs = _lines(tmp_path / "ref.jsonl")
    assert refs[0]["processSession"] != refs[1]["processSession"] == "proc/" + "b" * 16
    assert refs[0]["clock"]["domain"] != refs[1]["clock"]["domain"]
    assert refs[1]["prev"] == refs[0]["hash"]


def test_older_callers_of_the_reference_writer_are_unchanged(tmp_path):
    rec = ReferenceLog(tmp_path / "r.jsonl").append(
        run_group="attack-lab/2026-12-22/abcd0123", scenario="normal", started_utc="2026-12-22T10:00:00.000000Z",
        ended_utc="2026-12-22T10:00:20.000000Z", started_mono=1.0, ended_mono=21.0, completion="completed",
        coverage="both_directions", snaplen=128, counters={})
    assert rec["clock"] == {"domain": "attack-lab/abcd0123", "startedMonotonic": 1.0, "endedMonotonic": 21.0}
    assert "processSession" not in rec


def test_generator_timing_loops_keep_their_own_clock():
    # Only the recorded stamps moved to perf_counter; pacing and deadlines still use time.monotonic.
    src = (al.__file__ and open(al.__file__, encoding="utf-8").read())
    # 3 run stamps + 3 in RunStop (stop time, operation start and end; PHASE1-FIX), none in a pacing loop.
    ledger = src[src.index("class RunStop"):src.index("def _pace(")]
    assert ledger.count("lab_timing.monotonic()") == 3 and "lab_timing.monotonic()" not in src[src.index("def _pace("):src.index("GENERATORS = {")]
    assert src.count("lab_timing.monotonic()") == 6
    assert "time.monotonic() + 15" in src
