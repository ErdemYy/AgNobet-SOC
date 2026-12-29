"""The launcher must say why it stopped the app on its own (resource gate or a crashed web server)."""
import threading

import launch
import pytest
import resource_state
from windows_budget import GIB, HOST_RESERVE, MIB, BudgetError, Snapshot


class _Stop:
    def __init__(self, ticks):
        self.ticks = ticks

    def wait(self, _timeout):
        self.ticks -= 1
        return self.ticks < 0


class _Capture:
    def __init__(self):
        self.reasons = []

    def stop(self, reason):
        self.reasons.append(reason)


class _Server:
    def __init__(self, ticks=20):
        self.stop_requested = _Stop(ticks)
        self.capture = _Capture()
        self.profile, self.sessions, self.lock = None, {}, threading.RLock()
        self.resources, self.resource_step = resource_state.Governor(), "normal"
        self.model_runtime = type("M", (), {"expire_idle": lambda self: None})()
        self.sheds = 0

    def shed(self):
        self.sheds += 1


class _Web:
    def __init__(self, code=None, back=False):
        self.returncode, self.back, self.restarts = code, back, 0

    def poll(self):
        return self.returncode

    def restart(self):
        self.restarts += 1
        if self.back:
            self.returncode = None
        return self.back


def room(ram=6 * GIB, commit=8 * GIB):
    return Snapshot(ram, commit, 50 * GIB, 0, 0)


def test_low_commit_stops_everything_safely_and_says_why(monkeypatch, capsys):
    server = _Server()
    monkeypatch.setattr(launch, "snapshot", lambda _profile: room(commit=GIB // 2))
    launch.monitor(server, _Web(), room())
    told = capsys.readouterr().err
    assert "AgNobet durduruldu / stopped: resource safety gate: commit 512 MiB" in told
    assert server.capture.reasons == ["resource_pressure"]


def test_memory_under_the_old_limit_ends_the_models_once_and_monitoring_goes_on(monkeypatch, capsys):
    server = _Server()
    monkeypatch.setattr(launch, "snapshot", lambda _profile: room(ram=HOST_RESERVE - 100 * MIB))
    launch.monitor(server, _Web(), room())
    told = capsys.readouterr()
    assert server.sheds == 1
    assert server.capture.reasons == []
    assert "stopped" not in told.err
    assert told.out.count("critical") == 1
    assert told.out.isascii()


def test_one_reading_that_fails_ends_nothing_and_five_do(monkeypatch, capsys):
    def gate(_profile):
        raise BudgetError("not measured")

    monkeypatch.setattr(launch, "snapshot", gate)
    server = _Server(ticks=4)
    launch.monitor(server, _Web(), room())
    assert server.capture.reasons == []
    server = _Server()
    launch.monitor(server, _Web(), room())
    assert server.capture.reasons == ["resource_pressure"]
    assert "not measured" in capsys.readouterr().err


def test_a_web_server_that_ends_is_started_again(monkeypatch, capsys):
    monkeypatch.setattr(launch, "snapshot", lambda _profile: room())
    server, web = _Server(ticks=3), _Web(2147483651, back=True)
    launch.monitor(server, web, room())
    told = capsys.readouterr()
    assert web.restarts == 1
    assert "2147483651" in told.out
    assert "stopped" not in told.err


def test_web_server_exit_is_reported(monkeypatch, capsys):
    monkeypatch.setattr(launch, "snapshot", lambda _profile: room())
    server = _Server()
    launch.monitor(server, _Web(3), room())
    assert "web server exited with code 3" in capsys.readouterr().err
    assert server.capture.reasons == []


def test_a_failed_start_says_what_to_do_in_both_languages(tmp_path):
    busy = OSError(10048, "in use")
    busy.winerror = 10048
    texts = [launch.failure_text(e) for e in (
        BudgetError("low"), busy, PermissionError(13, "Permission denied"),
        launch.secure_profile.ProfileSecurityError("user_sid_mismatch"),
        RuntimeError("web interface did not answer"))]
    assert len({t.split("\n")[1] for t in texts}) == 5
    assert all(t.isascii() and t.startswith("AgNobet:") and "Detail:" in t for t in texts)
    # A file that cannot be opened is not mistaken for a second window.
    locked = PermissionError(13, "Permission denied", "accounts.json")
    assert "could not be started" in launch.failure_text(locked)


def test_a_locked_profile_is_reported_as_open_elsewhere(tmp_path):
    profile = tmp_path / "profile"
    with launch.profile_lock(profile):
        with pytest.raises(PermissionError) as refused, launch.profile_lock(profile):
            pass
        assert "another AgNobet window" in launch.failure_text(refused.value)


class _Answer:
    def __init__(self, body):
        self.body = body

    def read(self, _limit):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class _Opener:
    """Answers like the two local servers; `ready` is what the API says."""

    def __init__(self, ready, page=b'<h1 id="login-title">'):
        self.ready, self.page = ready, page

    def open(self, url, timeout):
        body = self.ready if url.endswith("/health/ready") else self.page
        if isinstance(body, Exception):
            raise body
        return _Answer(body)


READY = b'{"version": "2.0.0-rc.5", "checks": {"database": {"kind": "local_json_store"}}}'


def test_a_second_start_shows_the_open_copy_and_starts_nothing(monkeypatch):
    monkeypatch.setattr(launch.release_version, "runtime_version", lambda *_: "2.0.0-rc.5")
    shown = []
    assert launch.show_running(1, _Opener(READY), shown.append) is True
    assert shown == [f"{launch.WEB_ORIGIN}/login?next=%2Flive"]


def test_a_foreign_program_or_another_version_is_never_opened(monkeypatch):
    monkeypatch.setattr(launch.release_version, "runtime_version", lambda *_: "2.0.0-rc.5")
    shown = []
    answers = (READY.replace(b"rc.5", b"rc.4"), b"hello", b'{"version": "2.0.0-rc.5"}', OSError())
    for opener in (*map(_Opener, answers), _Opener(READY, b"<h1>other</h1>")):
        assert launch.show_running(2, opener, shown.append, pause=lambda _s: None) is False
    assert shown == []


def test_the_window_stays_open_after_a_failed_shortcut_start():
    text = (launch.ROOT / "Agnobet-Professional-SOC.cmd").read_text(encoding="ascii")
    for first in ("", "--desktop"):
        assert f'if "%~1"=="{first}" pause' in text
