"""Check that a packaged launcher reports why it stops itself.

Run with the package's own embedded Python:  <install>/app/python/python.exe -B verify_stop_reason.py <install>/app
Drives launch.monitor() with stub objects only: nothing is started, no port is opened, no RAM gate is changed.
"""
import contextlib
import io
import json
import os
import sys

app = sys.argv[1]
os.chdir(app)
sys.path.insert(0, app)
import launch  # noqa: E402  (the packaged module under test)
from windows_budget import BudgetError  # noqa: E402


class Stop:
    def wait(self, _timeout):
        return False


class Capture:
    def __init__(self):
        self.reasons = []

    def stop(self, reason):
        self.reasons.append(reason)


class Server:
    def __init__(self):
        self.stop_requested, self.capture, self.profile = Stop(), Capture(), None


class Web:
    def __init__(self, code):
        self.returncode = code

    def poll(self):
        return self.returncode


def run(web, gate=None):
    server = Server()
    if gate:
        launch.snapshot = lambda _profile: object()
        launch.keep_running = gate
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        launch.monitor(server, web, object())
    return err.getvalue().strip(), server.capture.reasons


def low_memory(_snapshot):
    raise BudgetError("Windows bellek rezervi azaldı. Demo güvenli biçimde durduruldu.")


web_exit = run(Web(3))
resource = run(Web(None), low_memory)
result = {
    "launcher": launch.__file__,
    "webExit": {"stderr": web_exit[0], "captureStop": web_exit[1]},
    "resourceGate": {"stderr": resource[0], "captureStop": resource[1]},
}
result["pass"] = (web_exit[0] == "AgNobet durduruldu / stopped: web server exited with code 3"
                  and resource[0].startswith("AgNobet durduruldu / stopped: resource safety gate: Windows bellek rezervi")
                  and resource[1] == ["resource_pressure"])
print(json.dumps(result, ensure_ascii=False, indent=2))
sys.exit(0 if result["pass"] else 1)
