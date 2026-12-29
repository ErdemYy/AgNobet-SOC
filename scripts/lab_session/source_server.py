r"""The API of this checkout on constructed records, for building and testing the web application.

    python scripts/lab_session/source_server.py <new profile> <new control file>

No capture, no lab run, no adapter: ``state_server`` replaces those before the server exists, and
the records come from memory. The address is the product's own (127.0.0.1:47632), so the installed
application must be closed. The first line printed is a JSON object with the passwords of the
temporary profile. Commands are appended to the control file, one per line: those of
``state_server`` and

    clock <s>     moves the start of the running session back by <s> seconds
    quit          ends the server
"""

import json
import sys
import threading
import time
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / "deploy" / "professional-live"
sys.path[:0] = [
    str(SOURCE),
    str(SOURCE.parent / "professor-demo"),  # windows_budget
    str(SOURCE.parents[1]),
    str(Path(__file__).resolve().parent),
]

import state_server  # noqa: E402


class SourceServer(state_server.StateServer):
    control: Path

    def listen(self):
        done = 0
        while True:
            lines = self.control.read_text("utf-8").splitlines()
            for line in lines[done:]:
                self.obey(line.strip())
            done = len(lines)
            time.sleep(0.1)

    def obey(self, line):
        cap = self.capture
        if line == "quit":
            threading.Thread(target=self.shutdown, daemon=True).start()
        elif line.startswith("clock "):
            with cap.lock:
                cap.started -= float(line.split()[1])
        else:
            super().obey(line)


def main(profile, control):
    if profile.exists() or control.exists():
        raise SystemExit("profile and control file must be new")
    control.touch()
    SourceServer.control = control
    with SourceServer(profile.absolute()) as server:
        print(json.dumps(server.credentials), flush=True)
        try:
            server.serve_forever()
        finally:
            server.capture.stop("server_shutdown")
            server.model_runtime.close()


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
