"""The launcher must say why it stopped the app on its own (resource gate or a crashed web server)."""
import launch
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
