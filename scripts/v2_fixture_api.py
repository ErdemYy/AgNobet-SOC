"""Throwaway Windows-profile API for the DEMO (fixture) build and browser checks. Design review only, never deployed.

    <repo>/.venv/Scripts/python.exe scripts/v2_fixture_api.py [--minutes 120]

It creates its own new profile in the system temp folder, runs the real loopback API on it and deletes the profile when
it stops. It takes no profile path, so it cannot be pointed at an installed or production profile. No capture is
started and nothing is seeded: the API behind the fixtures is a real, empty one.

The profile carries a random token (DISPOSABLE_FIXTURE_PROFILE) that this API also answers on /__fixture/disposable.
scripts/v2_fixture_proxy.mjs compares the two and refuses any API that cannot prove it is this throwaway one.
"""

import argparse
import json
import os
import secrets
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MARKER = "DISPOSABLE_FIXTURE_PROFILE"
PROOF_PATH = "/__fixture/disposable"
PREFIX = "agnobet-fixture-"


def new_profile() -> Path:
    """A path that does not exist yet, inside a folder made for this run (the API creates the profile itself)."""
    root = Path(tempfile.mkdtemp(prefix=PREFIX)).resolve()
    installed = Path(os.environ.get("LOCALAPPDATA", root)).resolve() / "AgNobet"
    if root.is_relative_to(installed):
        root.rmdir()
        raise SystemExit("refused: the temp folder is inside the installed AgNobet data folder")
    return root / "profile"


def main(minutes: float) -> None:
    sys.path[:0] = [str(REPO / "deploy" / "professional-live"), str(REPO / "deploy" / "professor-demo")]
    import server as soc

    token = secrets.token_hex(16)

    class FixtureHandler(soc.Handler):
        def do_GET(self):
            if self.path == PROOF_PATH:
                return self.reply(200, {"disposable": True, "token": token})
            return super().do_GET()

    soc.Handler = FixtureHandler
    profile = new_profile()
    try:
        with soc.LabServer(profile) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            passwords = {role: secrets.token_urlsafe(18) for role in ("admin", "analyst")}
            for role, password in passwords.items():
                server.accounts.set_password(role, password)
            (profile / "ui-credentials.json").write_text(json.dumps(passwords), encoding="utf-8")
            (profile / MARKER).write_text(token, encoding="utf-8")
            print(f"READY {profile}", flush=True)
            end = time.monotonic() + minutes * 60
            try:
                while time.monotonic() < end and not server.stop_requested.wait(1):
                    if not (profile.parent / "stop").exists():
                        continue
                    break
            except KeyboardInterrupt:
                pass
            server.model_runtime.close()
            server.shutdown()
    finally:
        shutil.rmtree(profile.parent, ignore_errors=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Throwaway API for the DEMO build")
    parser.add_argument("--minutes", type=float, default=120)
    main(parser.parse_args().minutes)
