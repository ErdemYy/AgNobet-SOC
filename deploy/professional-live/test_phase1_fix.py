"""PHASE1-FIX: preregistration binding and stop propagation of the Attack Lab.

Mock captures, stub generators and fake sockets only: no capture starts, no packet is sent.
"""
import json
import threading
import time

import pytest

import attack_lab as al
import lab_preregistration as lp
import lab_timing
from lab_reference import ReferenceLog
from lab_run_archive import RunArchive
from test_detect02a2_lab_runtime import ADMIN, PLENTY, Capture, quick, wait_idle  # noqa: F401


def lab_with(tmp_path, cap, prereg="current", owner=None):
    prereg = lp.current() if prereg == "current" else prereg
    arc = RunArchive(tmp_path / "runs", disk_usage=PLENTY)
    return al.AttackLab(tmp_path / "attack-lab.json", start_capture=cap.start, stop_capture=cap.stop,
                        capture_state=lambda: cap.state, session_signals=cap.session_signals,
                        verify=lambda: {"passed": True}, owner_alive=owner or (lambda tok: True),
                        capture_reason=lambda: cap.reason, reference_log=ReferenceLog(tmp_path / "ref.jsonl"),
                        archive=arc, preregistration=prereg), arc


def refs(tmp_path):
    path = tmp_path / "ref.jsonl"
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def until(check, timeout=10):
    deadline = time.monotonic() + timeout
    while not check():
        assert time.monotonic() < deadline
        threading.Event().wait(0.005)


# ------------------------------------------------------------------ preregistration
def test_reference_and_archive_name_the_same_sealed_preregistration(tmp_path, quick):
    lab, arc = lab_with(tmp_path, Capture())
    lab.start(["normal", "normal"], ADMIN, "tok")
    wait_idle(lab)
    info = {"id": lp.ID, "status": "final", "sealed": True}
    for ref, run in zip(refs(tmp_path), arc.load(), strict=True):
        assert ref["preregistrationSha256"] == run["preregistrationSha256"] == lp.SHA256
        assert ref["preregistration"] == run["preregistration"] == info
        assert run["reference"]["hash"] == ref["hash"] and "cancellation" not in run
    assert lab.status()["preregistration"] == {"sha256": lp.SHA256} | info


@pytest.mark.parametrize("bad", [None, "", "0" * 64, "E" * 64, "abc", {"sha256": None}, {"sha256": "0" * 64}])
def test_a_recording_lab_refuses_to_start_without_a_valid_digest(tmp_path, quick, bad):
    cap = Capture()
    lab, arc = lab_with(tmp_path, cap, prereg=bad)
    with pytest.raises(al.AttackLabError, match="preregistration_unavailable"):
        lab.start(["normal"], ADMIN, "tok")
    assert cap.calls == [] and quick == [] and refs(tmp_path) == [] and arc.load() == []


def test_changed_preregistration_content_is_not_served(monkeypatch):
    assert lp.current()["sealed"] is True
    monkeypatch.setitem(lp.PAYLOAD, "version", 3)
    assert lp.current() is None


def test_only_the_final_status_counts_as_sealed(monkeypatch):
    for status, sealed in (("draft_x_unsealed", False), ("sealed", False), ("final", True)):
        monkeypatch.setattr(lp, "STATUS", status)
        assert lp.current()["sealed"] is sealed


@pytest.mark.parametrize("key", ["sealedAtUtc", "sourceCommit", "recordSha256"])
def test_a_final_status_without_a_complete_seal_is_not_served(monkeypatch, key):
    monkeypatch.setitem(lp.SEAL, key, "")
    assert lp.current() is None


def test_the_server_binds_its_lab_to_the_shipped_preregistration(tmp_path, monkeypatch):
    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    srv = srv_mod.LabServer(tmp_path)
    try:
        assert srv.attack_lab.preregistration == lp.SHA256
        assert srv.attack_lab.status()["preregistration"]["sealed"] is True
    finally:
        srv.server_close()


# ------------------------------------------------------------------ stop propagation: the normal generator
class Net:
    """Fake lab network for run_normal: records every operation and can stop the run in the middle of one."""

    def __init__(self, monkeypatch, stop, stop_during=None):
        self.stop, self.stop_during, self.log = stop, stop_during, []
        net = self

        class Peer:
            received = 0

            def __init__(self, *a, **k):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return None

        class Sock:
            def settimeout(self, _):
                pass

            def connect(self, _):
                net.hit("connect")

            def sendall(self, data):
                net.hit("chunk", len(data))

            def sendto(self, *_):
                net.hit("dns")

            def close(self):
                pass

        monkeypatch.setattr(al, "Listener", Peer)
        monkeypatch.setattr(al, "DnsResponder", Peer)
        monkeypatch.setattr(al, "_sock", lambda *a: Sock())
        monkeypatch.setattr(al, "_connect_once", lambda *a, **k: net.hit("web") or True)
        monkeypatch.setattr(al, "_pace", lambda stop, *a: not stop.is_set())

    def hit(self, kind, size=None):
        assert not self.stop.is_set() or kind == "chunk", f"{kind} started after the stop"
        self.log.append((kind, size))
        if self.stop_during == (kind, sum(k == kind for k, _ in self.log)):
            self.stop.set()

    def count(self, kind):
        return sum(k == kind for k, _ in self.log)


def test_an_unstopped_normal_run_still_does_everything(monkeypatch):
    stop = al.RunStop()
    net = Net(monkeypatch, stop)
    stats = al.run_normal(stop)
    assert (stats["webRequests"], stats["dnsQueries"], stats["uploadBytes"]) == (20, 10, 200_000)
    assert sum(n for k, n in net.log if k == "chunk") == 200_000
    assert stop.report() == {"completedBeforeStop": {"dnsQuery": 10, "fileTransfer": 1, "webRequest": 20},
                             "inFlightAtStop": {}, "startedAfterStop": {}}


def test_a_stop_during_a_web_request_starts_no_dns_query_and_no_file_transfer(monkeypatch):
    """The Phase 1 finding: the loop ended, then the 200 KB transfer ran anyway."""
    stop = al.RunStop()
    net = Net(monkeypatch, stop, stop_during=("web", 7))
    stats = al.run_normal(stop)
    assert net.count("web") == 7 and net.count("dns") == 3 and net.count("connect") == net.count("chunk") == 0
    assert "uploadBytes" not in stats
    assert stop.report() == {"completedBeforeStop": {"dnsQuery": 3, "webRequest": 6},
                             "inFlightAtStop": {"webRequest": 1}, "startedAfterStop": {}}


def test_a_stop_during_the_file_transfer_ends_it_at_the_next_chunk(monkeypatch):
    stop = al.RunStop()
    net = Net(monkeypatch, stop, stop_during=("chunk", 1))
    stats = al.run_normal(stop)
    assert net.count("chunk") == 1 and stats["uploadBytes"] == 1 << 16
    assert stop.report()["inFlightAtStop"] == {"fileTransfer": 1}


def test_an_operation_that_ignores_the_gate_is_reported_as_started_after_the_stop():
    stop = al.RunStop()
    stop.set()
    with stop.operation("webRequest") as go:
        assert go is False
    assert stop.ops == []
    stop.ops.append(["rogue", lab_timing.monotonic() + 1, None])
    assert stop.report()["startedAfterStop"] == {"rogue": 1}


# ------------------------------------------------------------------ stop propagation: the run lifecycle
def test_stop_reaches_the_generator_and_the_rest_of_the_queue_never_ran(tmp_path, quick, monkeypatch):
    entered = threading.Event()

    def gen(stop):
        with stop.operation("webRequest"):
            pass
        entered.set()
        assert stop.wait(10)
        with stop.operation("fileTransfer") as go:
            assert go is False
        return {"webRequests": 1}

    monkeypatch.setattr(al, "GENERATORS", {**al.GENERATORS, "normal": gen})
    cap = Capture()
    lab, arc = lab_with(tmp_path, cap)
    lab.start(["normal", "normal", "normal"], ADMIN, "tok")
    assert entered.wait(10)
    lab.stop()
    assert lab.status()["queue"] == []
    wait_idle(lab)
    run, = arc.load()
    ref, = refs(tmp_path)
    assert run["status"] == "cancelled" and ref["completion"] == "cancelled" and ref["endedUtc"]
    assert ref["counters"]["generatorStarted"] == 1
    c = run["cancellation"]
    assert c["reason"] == "user_stopped" and c["phase"] == "attacking" and c["requestedUtc"].endswith("Z")
    assert c["generatorStarted"] is True
    assert c["operations"] == {"completedBeforeStop": {"webRequest": 1}, "inFlightAtStop": {}, "startedAfterStop": {}}
    assert len(lab.history) == 1 and [x for x in cap.calls if x[0] == "start"] == [("start", "normal")]
    # A later batch is not affected by the earlier stop.
    monkeypatch.setattr(al, "GENERATORS", {**al.GENERATORS, "normal": lambda stop: {"stub": 1}})
    lab.start(["normal"], ADMIN, "tok")
    wait_idle(lab)
    assert arc.load()[1]["status"] == "completed" and "cancellation" not in arc.load()[1]


@pytest.mark.parametrize("phase", ["isolation", "starting_capture"])
def test_a_stop_before_the_generator_sends_nothing_and_says_so(tmp_path, quick, phase):
    cap = Capture()
    lab, arc = lab_with(tmp_path, cap)
    if phase == "isolation":
        lab.verify = lambda: lab.stop() or {"passed": True}
    else:
        original = lab.start_capture
        lab.start_capture = lambda *a: (original(*a), lab.stop())
    lab.start(["normal", "normal"], ADMIN, "tok")
    wait_idle(lab)
    assert quick == []                                              # no generator ran
    assert [x for x in cap.calls if x[0] == "start"] == ([] if phase == "isolation" else [("start", "normal")])
    assert cap.state != "running"
    run, = arc.load()
    ref, = refs(tmp_path)
    assert run["status"] == "cancelled" and run["observation"]["verdict"] == "cancelled"
    assert run["cancellation"]["generatorStarted"] is False and run["cancellation"]["phase"] == phase
    assert run["evidence"]["generator"] == {} and run["evidence"]["capturedPackets"] == 0
    assert ref["completion"] == "cancelled" and ref["endedUtc"] is None and ref["counters"]["generatorStarted"] == 0


def test_a_stop_after_the_traffic_ended_keeps_the_run_completed_and_drops_the_queue(tmp_path, quick):
    cap = Capture()
    lab, arc = lab_with(tmp_path, cap)
    read = cap.session_signals
    lab.session_signals = lambda: lab.stop() or read()
    lab.start(["normal", "normal"], ADMIN, "tok")
    wait_idle(lab)
    run, = arc.load()
    assert run["status"] == "completed" and refs(tmp_path)[0]["completion"] == "completed" and quick == ["normal"]


def test_an_ended_admin_session_ends_the_traffic_too(tmp_path, quick, monkeypatch):
    alive, entered = {"ok": True}, threading.Event()

    def gen(stop):
        entered.set()
        assert stop.wait(10)
        return {}

    monkeypatch.setattr(al, "GENERATORS", {**al.GENERATORS, "normal": gen})
    lab, arc = lab_with(tmp_path, Capture(), owner=lambda tok: alive["ok"])
    lab.start(["normal", "normal"], ADMIN, "tok")
    assert entered.wait(10)
    alive["ok"] = False
    wait_idle(lab)
    run, = arc.load()
    assert run["status"] == "failed" and run["error"] == "owner_session_ended"
    assert refs(tmp_path)[0]["completion"] == "aborted"


def test_closing_the_application_stops_the_lab_and_seals_its_record(tmp_path, quick, monkeypatch):
    import server as srv_mod

    monkeypatch.setattr(srv_mod, "API_PORT", 0)
    entered = threading.Event()

    def gen(stop):
        entered.set()
        stop.wait(10)
        return {}

    monkeypatch.setattr(al, "GENERATORS", {**al.GENERATORS, "normal": gen})
    (tmp_path / "lab").mkdir()
    srv = srv_mod.LabServer(tmp_path)
    lab, arc = lab_with(tmp_path / "lab", Capture())
    srv.attack_lab = lab
    try:
        lab.start(["normal", "normal"], ADMIN, "tok")
        assert entered.wait(10)
    finally:
        srv.server_close()
    assert not lab.thread.is_alive()
    run, = arc.load()
    assert run["status"] == "cancelled" and run["cancellation"]["reason"] == "application_shutdown"


def test_attack_generators_and_scenarios_are_unchanged():
    """Only the normal generator changed. Pins the attack generators' source and every scenario definition."""
    import hashlib
    import inspect

    src = "".join(inspect.getsource(al.GENERATORS[k]) for k in sorted(al.GENERATORS) if k != "normal")
    src += al.FLOOD_CHILD + json.dumps(al.SCENARIOS, sort_keys=True)
    assert hashlib.sha256(src.replace("\r\n", "\n").encode()).hexdigest() == "07159ae14450a41b7d3fc408e6ce1114022d4bd9379956b9b57558870e2a777b"
