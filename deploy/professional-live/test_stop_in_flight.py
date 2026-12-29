"""A2: a stop that lands inside an operation. Fake or plain 127.0.0.1 sockets; no lab address, no capture."""
import socket
import threading
import time

import pytest

import attack_lab as al
from test_detect02a2_lab_runtime import ADMIN, Capture, quick, wait_idle  # noqa: F401
from test_phase1_fix import Net, lab_with, refs


@pytest.mark.parametrize("web", range(1, 21))
def test_a_stop_inside_any_web_request_starts_nothing_afterwards(monkeypatch, web):
    stop = al.RunStop()
    net = Net(monkeypatch, stop, stop_during=("web", web))
    stats = al.run_normal(stop)
    assert net.count("web") == web and net.count("dns") == web // 2 and net.count("chunk") == 0
    assert "uploadBytes" not in stats
    assert stop.report()["inFlightAtStop"] == {"webRequest": 1} and stop.report()["startedAfterStop"] == {}


@pytest.mark.parametrize("query", range(1, 11))
def test_a_stop_inside_any_dns_query_starts_nothing_afterwards(monkeypatch, query):
    stop = al.RunStop()
    net = Net(monkeypatch, stop, stop_during=("dns", query))
    al.run_normal(stop)
    assert net.count("dns") == query and net.count("web") == 2 * query - 1 and net.count("chunk") == 0
    assert stop.report()["inFlightAtStop"] == {"dnsQuery": 1} and stop.report()["startedAfterStop"] == {}


@pytest.mark.parametrize(("chunk", "sent"), [(1, 65536), (2, 131072), (3, 196608), (4, 200_000)])
def test_a_stop_inside_any_chunk_sends_no_further_chunk(monkeypatch, chunk, sent):
    stop = al.RunStop()
    net = Net(monkeypatch, stop, stop_during=("chunk", chunk))
    assert al.run_normal(stop)["uploadBytes"] == sent and net.count("chunk") == chunk
    assert stop.report()["inFlightAtStop"] == {"fileTransfer": 1} and stop.report()["startedAfterStop"] == {}


class Stalled:
    """A 127.0.0.1 peer that accepts and never reads, so a real send blocks in the middle of the transfer."""

    def __init__(self, monkeypatch):
        self.server = socket.create_server(("127.0.0.1", 0))
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1024)
        self.sending = threading.Event()

        def sock(_kind, _src):
            real, outer = socket.socket(), self
            real.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 1024)

            class Client:
                settimeout, close = real.settimeout, real.close

                def connect(self, _):
                    real.connect(outer.server.getsockname())

                def sendall(self, data):
                    outer.sending.set()
                    real.sendall(data * 64)        # larger than every socket buffer: blocks until the 2 s limit

            return Client()

        monkeypatch.setattr(al, "_sock", sock)
        monkeypatch.setattr(al, "_dest", lambda *a: a)


def test_a_stop_during_a_blocked_real_transfer_ends_the_run_within_the_socket_limit(tmp_path, quick, monkeypatch):
    peer = Stalled(monkeypatch)

    def generator(stop):
        stats = al.Counter()
        with stop.operation("fileTransfer") as go:
            assert go
            al._upload(stop, stats, al.NORMAL_UPLOAD_BYTES)
        with stop.operation("webRequest") as go:
            assert go is False
        return dict(stats)

    monkeypatch.setattr(al, "GENERATORS", {**al.GENERATORS, "normal": generator})
    lab, arc = lab_with(tmp_path, Capture())
    try:
        lab.start(["normal", "normal"], ADMIN, "tok")
        assert peer.sending.wait(10)
        time.sleep(0.1)
        began = time.monotonic()
        lab.stop()
        wait_idle(lab)
        assert time.monotonic() - began < 5
    finally:
        peer.server.close()
    run, = arc.load()
    assert run["status"] == refs(tmp_path)[0]["completion"] == "cancelled"
    assert run["cancellation"]["operations"] == {"completedBeforeStop": {}, "inFlightAtStop": {"fileTransfer": 1},
                                                 "startedAfterStop": {}}


def test_closing_the_application_during_a_blocked_transfer_seals_one_cancelled_record(tmp_path, quick, monkeypatch):
    peer = Stalled(monkeypatch)

    def generator(stop):
        with stop.operation("fileTransfer"):
            al._upload(stop, al.Counter(), al.NORMAL_UPLOAD_BYTES)
        return {}

    monkeypatch.setattr(al, "GENERATORS", {**al.GENERATORS, "normal": generator})
    lab, arc = lab_with(tmp_path, Capture())
    try:
        lab.start(["normal", "normal"], ADMIN, "tok")
        assert peer.sending.wait(10)
        lab.stop("application_shutdown")
        lab.join(8)                                # the limit server_close() uses
        assert not lab.thread.is_alive()
    finally:
        peer.server.close()
    run, = arc.load()
    assert run["cancellation"]["reason"] == "application_shutdown"
    assert run["cancellation"]["operations"]["inFlightAtStop"] == {"fileTransfer": 1}
