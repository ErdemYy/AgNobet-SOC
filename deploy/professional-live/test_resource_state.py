"""MASTER-18: the crash of 29 December and what keeps it from coming back. Low memory is invented
here through readings and faults that a test hands in; no test fills the memory of the computer."""

import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import ids_engines
import launch
import live_network as ln
import native_suricata as ns
import pytest
import resource_state as rs
import server as srv
from test_ai_shadow import server  # noqa: F401 - a fixture
from windows_budget import COMMIT_RESERVE, GIB, HOST_RESERVE, MIB

HERE = Path(__file__).resolve().parent
PLENTY = rs.Reading(ram=6 * GIB, commit=8 * GIB, disk=50 * GIB, own=0.1, cpu=5.0)


def but(**change):
    return rs.Reading(**(PLENTY.__dict__ | change))


def feed(governor, reading, times):
    return [governor.feed(reading)[0] for _ in range(times)]


@pytest.mark.parametrize(
    ("change", "step", "why"),
    [
        ({"ram": HOST_RESERVE + 400 * MIB}, "saving", "memory"),
        ({"ram": HOST_RESERVE - MIB}, "critical", "memory"),
        ({"commit": 2 * GIB}, "saving", "commit"),
        ({"commit": COMMIT_RESERVE + 100 * MIB}, "critical", "commit"),
        ({"own": 0.7}, "saving", "own_limit"),
        ({"own": 0.9}, "critical", "own_limit"),
    ],
)
def test_each_of_the_three_readings_can_ask_for_a_step(change, step, why):
    governor = rs.Governor()
    assert feed(governor, but(**change), 2) == ["normal", step]  # one reading alone changes nothing
    assert governor.public() == {"state": step, "reason": why}


def test_a_full_processor_ends_experiments_and_not_the_application():
    governor, full = rs.Governor(), but(cpu=99.0)
    assert feed(governor, full, 3) == ["normal"] * 3
    assert feed(governor, full, 1) == ["critical"]
    assert governor.reason == "cpu"
    assert governor.over(full) is None


def test_a_value_at_the_edge_does_not_make_the_step_swing():
    governor = rs.Governor()
    low, edge = but(ram=HOST_RESERVE - MIB), but(ram=HOST_RESERVE + MIB)
    feed(governor, low, 2)
    seen = {governor.feed(r)[0] for _ in range(60) for r in (edge, low)}
    assert seen == {"critical"}
    # Better only after half a minute with a margin, and one bad reading starts that time again.
    feed(governor, PLENTY, rs.BETTER_AFTER - 1)
    governor.feed(edge)
    assert feed(governor, PLENTY, rs.BETTER_AFTER - 1)[-1] == "critical"
    assert governor.feed(PLENTY) == ("normal", True)


def test_critical_refuses_a_heavy_analysis_and_still_lets_monitoring_start():
    governor = rs.Governor()
    assert not governor.refuses(512)
    governor.alarm()
    assert governor.refuses(160)
    assert governor.refuses(384)
    assert not governor.refuses(96)


def test_the_application_closes_only_when_little_is_left_for_a_while():
    governor = rs.Governor()
    under = but(ram=HOST_RESERVE - 200 * MIB)
    feed(governor, under, 200)
    assert governor.over(under) is None  # below the old limit: models off, monitoring goes on
    very = but(ram=rs.RAM_FLOOR - MIB)
    feed(governor, very, rs.RAM_OVER_AFTER - 1)
    assert governor.over(very) is None
    governor.feed(very)
    assert "RAM" in governor.over(very)
    other, none = rs.Governor(), but(commit=COMMIT_RESERVE - MIB)
    other.feed(none)
    assert other.over(none) is None
    other.feed(none)
    assert "commit" in other.over(none)
    assert "disk" in rs.Governor().over(but(disk=100 * MIB))


# ------------------------------------------------------------------ the sensor's file


@pytest.fixture
def exe(tmp_path, monkeypatch):
    path = tmp_path / "suricata.exe"
    path.write_bytes(b"x" * 300_000)
    monkeypatch.setattr(ids_engines, "_exe_cache", {})
    return path


def test_without_memory_the_sensor_is_not_verified_and_nothing_falls(exe, monkeypatch):
    def none_left(_path):
        raise MemoryError

    monkeypatch.setattr(ids_engines, "_sha256", none_left)
    health = ids_engines.suricata_health(exe=exe)
    assert (health["state"], health["reason"]) == ("unknown", "suricata_not_verified_low_memory")
    assert not health.get("binary_verified")
    assert health["live"] == "blocked"
    monkeypatch.setattr(ns, "_sha256", none_left)
    with pytest.raises(MemoryError):  # a real run is stopped, never waved through
        ns.verify(exe)


def test_a_changed_file_is_never_answered_from_memory(exe, monkeypatch):
    first = ids_engines._cached_exe_sha(exe)
    before = exe.stat()
    exe.write_bytes(b"y" * 300_000)
    os.utime(exe, ns=(before.st_atime_ns, before.st_mtime_ns + 1000))
    assert ids_engines._cached_exe_sha(exe) != first
    # The same size and date but another file in its place.
    exe.rename(exe.with_name("old.exe"))
    exe.write_bytes(b"z" * 300_000)
    os.utime(exe, ns=(before.st_atime_ns, before.st_mtime_ns + 1000))
    third = ids_engines._cached_exe_sha(exe)
    assert third == ns._sha256(exe) != first
    # Nor for ever: after a while the whole file is read again.
    reads = []
    monkeypatch.setattr(ids_engines, "_sha256", lambda p: reads.append(p) or "again")
    assert ids_engines._cached_exe_sha(exe) == third
    assert not reads
    ids_engines._exe_cache["at"] -= ids_engines.EXE_CACHE_S
    assert ids_engines._cached_exe_sha(exe) == "again"
    assert len(reads) == 1


def test_a_file_that_changes_while_it_is_read_is_not_kept(exe, monkeypatch):
    def reading(path):
        path.write_bytes(b"other" * 10)
        return "half"

    monkeypatch.setattr(ids_engines, "_sha256", reading)
    ids_engines._cached_exe_sha(exe)
    assert ids_engines._exe_cache == {}


def together(work, count=8):
    out, gate = [], threading.Barrier(count)

    def one():
        gate.wait()
        out.append(work())

    threads = [threading.Thread(target=one) for _ in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(20)
    return out


def test_askers_at_the_same_time_share_one_reading(exe, monkeypatch):
    reads = []

    def slow(path):
        reads.append(path)
        time.sleep(0.2)
        return "sha"

    monkeypatch.setattr(ids_engines, "_sha256", slow)
    assert together(lambda: ids_engines._cached_exe_sha(exe)) == ["sha"] * 8
    assert len(reads) == 1


def test_the_status_of_the_engines_is_read_once_and_survives_a_fault():
    looks = []

    def health():
        looks.append(1)
        time.sleep(0.2)
        raise MemoryError

    studio = ln.LiveNetworkStudio(
        capture=None,
        alerts=None,
        engines_health=health,
        npcap_gate=None,
        authorizations=None,
        ids_matrix=None,
    )
    answers = together(studio.engines)
    assert len(looks) == 1
    assert all(a["suricata"] == {"state": "unknown", "live": "blocked"} for a in answers)


def test_the_hash_is_the_same_and_its_buffer_does_not_grow_with_the_file(tmp_path):
    import hashlib
    import tracemalloc

    path = tmp_path / "big"
    body = os.urandom(5_000_003)
    path.write_bytes(body)
    tracemalloc.start()
    told = ns._sha256(path)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert told == hashlib.sha256(body).hexdigest()
    assert peak < 300_000


# ------------------------------------------------------------------ the server


def test_a_request_without_memory_is_refused_and_the_next_one_answered(server, monkeypatch):  # noqa: F811
    lab, req, *_ = server
    whole, calls = lab.readiness, []

    def once():
        calls.append(1)
        if len(calls) == 1:
            raise MemoryError
        return whole()

    monkeypatch.setattr(lab, "readiness", once)
    assert req("GET", "/health/ready")[:2] == (503, {"error": "resource_pressure"})
    code, body = req("GET", "/health/ready")[:2]
    assert code == 200
    assert body["resources"] == {"state": "critical", "reason": "allocation"}


def test_critical_ends_what_is_experimental_and_leaves_the_capture(server, monkeypatch):  # noqa: F811
    lab, *_ = server
    ended = []
    with monkeypatch.context() as patch:
        patch.setattr(lab.capture, "stop", lambda why: ended.append(("capture", why)))
        patch.setattr(
            lab,
            "lesson",
            SimpleNamespace(
                session=object(),
                stop=lambda why: ended.append(("lesson", why)),
                signed_out=lambda alive: None,
                ended=list,
            ),
        )
        patch.setattr(
            lab,
            "shadow",
            SimpleNamespace(  # one that fails
                grant=object(),
                enabled=lambda: True,
                close_research=lambda why: 1 / 0,
                signed_out=lambda alive: None,
            ),
        )
        patch.setattr(
            lab,
            "trials",
            SimpleNamespace(
                trials={"t": SimpleNamespace(state="running")},
                shed=lambda: ended.append("trial"),
                signed_out=lambda alive: None,
            ),
        )
        patch.setattr(
            lab,
            "replays",
            SimpleNamespace(
                running=lambda: None, shed=lambda: 1 / 0, signed_out=lambda alive: None
            ),
        )
        lab.resources.alarm()
        assert lab.shed() == ["lesson", "research:ZeroDivisionError", "trial"]
        assert ended == [("lesson", "resource_pressure"), "trial"]
        with pytest.raises(ValueError, match="resource_pressure"):
            srv.LabServer.reserve(lab, 384)  # the fixture has one that always allows


# ------------------------------------------------------------------ the launcher


@pytest.mark.skipif(sys.platform != "win32", reason="Windows jobs")
def test_the_browser_is_outside_the_limit_and_every_other_child_inside():
    """The cause of the crash: a browser inside the job used up the limit of the application."""
    code = """
import ctypes, sys
from ctypes import wintypes as w
import least_privilege as lp, windows_job as wj, resource_state as rs
job = wj.bind_launcher()
def inside(child):
    told = w.BOOL()
    wj.API.IsProcessInJob.argtypes = [w.HANDLE, w.HANDLE, ctypes.POINTER(w.BOOL)]
    assert wj.API.IsProcessInJob(int(child._handle), job, ctypes.byref(told))
    return bool(told.value)
wait = [sys.executable, "-c", "import time; time.sleep(20)"]
start = lambda _args, **k: lp.Popen(wait, **k)
browser = lp.open_url("http://127.0.0.1:1/", outside=True, popen=start)
other = lp.Popen(wait)
try:
    print(inside(browser), inside(other), 0 < rs.own_use(job, wj.LAUNCHER_MIB) < 0.5)
finally:
    browser.kill(), other.kill()
"""
    path = os.pathsep.join([str(HERE), str(HERE.parent / "professor-demo")])
    told = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=HERE,
        env=os.environ | {"PYTHONPATH": path},
    )
    assert told.stdout.split() == ["False", "True", "True"], told.stderr


def test_a_refused_way_out_opens_no_browser_inside():
    import least_privilege as lp

    asked = []

    def refuse(args, **options):
        asked.append(options.get("creationflags"))
        if options.get("creationflags"):
            raise PermissionError(5, "Access is denied")

    with pytest.raises(PermissionError):
        lp.open_url("http://127.0.0.1:1/", popen=refuse, outside=True)
    assert asked == [0x01000000]
    lp.open_url("http://127.0.0.1:1/", popen=refuse)  # a second start is in no job of ours
    assert asked == [0x01000000, 0x01000000, None]


def test_the_web_server_comes_back_twice_and_then_no_more(monkeypatch):
    now = [0.0]
    web = launch.WebServer(["node"], None, {}, clock=lambda: now[0])
    started = []
    monkeypatch.setattr(web, "start", lambda: started.append(now[0]))
    assert [web.restart(), web.restart(), web.restart()] == [True, True, False]
    now[0] = web.WITHIN + 1
    assert web.restart()
    assert len(started) == 3


def test_a_start_without_room_names_what_is_missing():
    from windows_budget import BudgetError, Snapshot

    small = Snapshot(ram=2500 * MIB, commit=9 * GIB, disk=9 * GIB, idle=0, total=0)
    with pytest.raises(BudgetError) as refused:
        launch.check_start(small, small, 896)
    text = launch.failure_text(refused.value)
    assert "2500 MB" in text
    assert "2944 MB" in text
    assert text.isascii()
