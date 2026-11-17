"""Real-browser QA with nonprivileged API roles; manages only its own processes."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

from agnobet_ingest.sensor_lab_cli import config_file


def main() -> None:
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("node_executable_required")
    for port in (8000, 3000):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", port))
    profile = config_file("data/phase5b/laboratory-api.json")
    latest = json.loads(Path("data/phase5b/audit-latest.json").read_text())
    state_path = Path(latest["state"])
    if state_path.parent.resolve() != Path("data/phase5b").resolve():
        raise RuntimeError("private_audit_state_required")
    state = json.loads(state_path.read_text())
    tag = state["run_tag"]
    env = {
        **os.environ,
        "AGNOBET_ENV": "development",
        "AGNOBET_DATABASE_URL": profile.database_url.get_secret_value(),
        "AGNOBET_REDIS_URL": profile.redis_url.get_secret_value() if profile.redis_url else "",
        "AGNOBET_STREAM": f"agnobet:network-events:lab:audit-{tag}",
        "AGNOBET_DEAD_LETTER_STREAM": f"agnobet:network-events:lab:audit-{tag}:dlq",
        "AGNOBET_CONSUMER_GROUP": f"audit-{tag}",
        "AGNOBET_API_PORT": "8000",
    }
    processes = []
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    with Path("data/phase5b/browser-servers.log").open("w") as log:
        try:
            processes.append(
                subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "agnobet_api.main:create_app",
                        "--factory",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        "8000",
                        "--no-server-header",
                    ],
                    env=env,
                    stdout=log,
                    stderr=log,
                    creationflags=flags,
                )
            )
            processes.append(
                subprocess.Popen(  # noqa: S603 - resolved node executable, literal argv
                    [
                        node,
                        "node_modules/next/dist/bin/next",
                        "start",
                        "--hostname",
                        "127.0.0.1",
                        "--port",
                        "3000",
                    ],
                    cwd=Path("apps/web"),
                    env=env,
                    stdout=log,
                    stderr=log,
                    creationflags=flags,
                )
            )
            for url in ("http://127.0.0.1:8000/health/live", "http://127.0.0.1:3000"):
                deadline = time.monotonic() + 60
                while True:
                    try:
                        urlopen(url, timeout=2).close()  # noqa: S310 - fixed loopback URLs
                        break
                    except OSError:
                        if time.monotonic() > deadline:
                            raise RuntimeError("isolated_browser_servers_not_ready") from None
                        time.sleep(0.25)
            result = subprocess.run(  # noqa: S603 - resolved node executable, private state path
                [node, "scripts/phase5b_visual_audit.cjs", str(state_path)], env=env, check=False
            )
            if result.returncode:
                raise SystemExit(result.returncode)
        finally:
            for process in reversed(processes):
                process.terminate()
                process.wait(timeout=20)


if __name__ == "__main__":
    main()
