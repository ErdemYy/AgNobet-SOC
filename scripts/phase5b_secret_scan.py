"""Scan the actual delivery diff/public artifacts without printing secret values."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from dotenv import dotenv_values


def main() -> None:
    secrets: set[str] = set()

    def collect(value: Any, key: str = "") -> None:
        if isinstance(value, dict):
            for name, item in value.items():
                collect(item, str(name))
        elif isinstance(value, list):
            for item in value:
                collect(item, key)
        elif isinstance(value, str):
            if value.startswith(("postgresql", "redis://", "rediss://")):
                password = urlsplit(value).password
                if password:
                    secrets.add(unquote(password))
            elif (
                any(part in key.lower() for part in ("password", "token", "secret"))
                and len(value) >= 8
            ):
                secrets.add(value)

    for name in (".env", ".env.local"):
        collect(dict(dotenv_values(name)))
    private = Path("data/phase5b")
    credential_files = [
        *private.glob("*-roles.json"),
        *private.glob("laboratory-*.json"),
        *private.glob("audit-state-*.json"),
        *private.glob("audit-pki-*/ticket.json"),
        private / "test-redis.json",
    ]
    # Credential sources are explicit: an in-progress test reporter may be
    # empty/non-UTF8 and is not a secret profile. Delivery files remain fail-closed.
    for path in credential_files:
        if not path.exists():
            continue
        collect(json.loads(path.read_text(encoding="utf-8")))

    def git(*args: str) -> list[str]:
        executable = shutil.which("git")
        if executable is None:
            raise RuntimeError("git_executable_required")
        return subprocess.check_output([executable, *args], text=True).splitlines()  # noqa: S603 - resolved executable, no shell

    paths = set(git("diff", "--name-only", "HEAD")) | set(
        git("ls-files", "--others", "--exclude-standard")
    )
    leaks = []
    for name in sorted(paths):
        path = Path(name)
        if not path.is_file():
            continue
        raw = path.read_bytes()
        if re.search(rb"-----BEGIN (?:RSA |EC |ENCRYPTED )?PRIVATE KEY-----", raw):
            leaks.append({"path": name, "classification": "private_key"})
        if any(secret.encode() in raw for secret in secrets if "CHANGE_ME" not in secret):
            leaks.append({"path": name, "classification": "known_secret"})
    report = {
        "status": "FAIL" if leaks else "PASS",
        "files_scanned": len(paths),
        "known_secret_values_checked": len(secrets),
        "findings": leaks,
        "scope": "HEAD diff + nonignored new files, including public QA artifacts; "
        "no secret values emitted",
    }
    Path("docs/reports/phase-5b-secret-scan.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "findings"}))
    if leaks:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
