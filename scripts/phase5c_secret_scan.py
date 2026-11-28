"""Tracked tree + delivery files scan. Never prints a matched secret or line."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from dotenv import dotenv_values


def known_values() -> set[bytes]:
    known: set[bytes] = set()

    def collect(value: Any, key: str = "") -> None:
        if isinstance(value, dict):
            for k, v in value.items():
                collect(v, str(k))
        elif isinstance(value, list):
            for v in value:
                collect(v, key)
        elif isinstance(value, str):
            if value.startswith(("postgresql", "redis://", "rediss://")):
                password = urlsplit(value).password
                if password and len(password) >= 8 and "CHANGE_ME" not in password:
                    known.add(password.encode())
                    known.add(unquote(password).encode())
            elif (
                any(k in key.lower() for k in ("password", "token", "secret")) and len(value) >= 16
            ):
                known.add(value.encode())

    for name in (".env", ".env.local"):
        collect(dict(dotenv_values(name)))
    for name in (
        "data/phase5c/latest.json",
        "data/phase5b/database-roles.json",
        "data/phase5b/redis-roles.json",
        "data/phase5b/test-redis.json",
    ):
        path = Path(name)
        if path.exists():
            collect(json.loads(path.read_text(encoding="utf-8")))
    private = Path("data/phase5c")
    for path in private.glob("*/accounts.json"):
        collect(json.loads(path.read_text()))
    for path in Path("data/phase5cr").glob("*/isolated-profile.json"):
        collect(json.loads(path.read_text(encoding="utf-8")))
    for path in Path("apps/web/test-results").glob("phase5c-*/**/accounts.json"):
        collect(json.loads(path.read_text(encoding="utf-8")))
    return known


def scan() -> dict[str, object]:
    known = known_values()
    encoded = known | {
        value.decode("utf-8").encode(encoding)
        for value in known
        for encoding in ("utf-16-le", "utf-16-be")
    }
    executable = shutil.which("git")
    if not executable:
        raise ValueError("git_required")
    raw = subprocess.check_output(  # noqa: S603 - resolved executable; fixed arguments
        [executable, "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    )
    paths = {name.decode("utf-8") for name in raw.split(b"\x00") if name}
    patterns = {
        "private_key": rb"-----BEGIN (?:RSA |EC |ENCRYPTED |OPENSSH )?PRIVATE KEY-----",
        "github_token": rb"\b(?:ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{70,})\b",
        "aws_access_key": rb"\bAKIA[0-9A-Z]{16}\b",
    }
    findings = []
    for name in sorted(paths):
        path = Path(name)
        if not path.is_file():
            continue
        content = path.read_bytes()
        text_content = (
            content.decode("utf-16", errors="replace").encode("utf-8")
            if content.startswith((b"\xff\xfe", b"\xfe\xff"))
            else content
        )
        for classification, pattern in patterns.items():
            if re.search(pattern, text_content):
                findings.append({"path": name, "classification": classification})
        if any(value in content for value in encoded):
            findings.append({"path": name, "classification": "known_runtime_secret"})
    return {
        "status": "FAIL" if findings else "PASS",
        "files_scanned": len(paths),
        "known_values_checked": len(known),
        "findings": findings,
        "scope": "tracked tree + nonignored new files; known runtime values and key/token patterns",
        "limitation": "unknown arbitrary passwords and Git history are not exhaustively detected",
    }


if __name__ == "__main__":
    report = scan()
    Path("docs/reports/phase-5c-secret-scan.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    if report["status"] != "PASS":
        raise SystemExit(1)
