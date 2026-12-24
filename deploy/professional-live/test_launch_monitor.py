"""The launcher must say why it stopped the app on its own (resource gate or a crashed web server)."""
import launch
import pytest
from windows_budget import BudgetError


class _Stop:
    def wait(self, _timeout):
        return False          # one monitor tick runs immediately; the loop ends by `break`


class _Capture:
    def __init__(self):
        self.reasons = []

    def stop(self, reason):
        self.reasons.append(reason)


class _Server:
    def __init__(self):
        self.stop_requested = _Stop()
        self.capture = _Capture()
        self.profile = None


class _Web:
    def __init__(self, code):
        self.returncode = code

    def poll(self):
        return self.returncode


def test_resource_gate_stop_is_reported(monkeypatch, capsys):
    server = _Server()
    monkeypatch.setattr(launch, "snapshot", lambda _profile: object())

    def gate(_snapshot):
        raise BudgetError("Windows bellek rezervi azaldı. Demo güvenli biçimde durduruldu.")

    monkeypatch.setattr(launch, "keep_running", gate)
    launch.monitor(server, _Web(None), object())
    err = capsys.readouterr().err
    assert "AgNobet durduruldu / stopped: resource safety gate: Windows bellek rezervi azaldı" in err
    assert server.capture.reasons == ["resource_pressure"]


def test_web_server_exit_is_reported(capsys):
    server = _Server()
    launch.monitor(server, _Web(3), object())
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
    assert shown == [f"{launch.WEB_ORIGIN}/login?next=%2Fcommand-center"]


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
