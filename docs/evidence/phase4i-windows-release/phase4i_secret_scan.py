"""Independent secret / personal-data scan of a clean extraction (second opinion next to package_policy.audit).

Usage: python -I phase4i_secret_scan.py <install-dir> <repo-root>
Reports counts and relative file names only; never a matched value.
"""
import json
import os
import re
import sys
from pathlib import Path

root, repo = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
secrets = {}
for env in (repo / ".env", repo / ".env.local"):
    if env.is_file():
        for line in env.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"^([A-Z0-9_]+)=(.*)$", line.strip())
            if m and re.search(r"PASSWORD|SECRET|TOKEN|KEY|DATABASE_URL|REDIS_URL", m.group(1)):
                value = m.group(2).strip("\"'")
                if len(value) >= 8:
                    secrets[m.group(1)] = value.encode()
home = os.environ["USERPROFILE"]
user = Path(home).name
needles = {
    "home_path": [home, home.replace("\\", "/"), home.replace("\\", "\\\\")],
    "repo_path": [str(repo), repo.as_posix(), str(repo).replace("\\", "\\\\")],
    "user_name_in_path": ["\\" + user + "\\", "/" + user + "/"],
}
patterns = {
    "private_key": re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----"),
    "aws_key": re.compile(rb"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "github_token": re.compile(rb"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{60,}"),
    "slack_token": re.compile(rb"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "anthropic_key": re.compile(rb"\bsk-ant-[A-Za-z0-9_-]{20,}"),
    "openai_key": re.compile(rb"\bsk-(?:proj-)?[A-Za-z0-9]{32,}"),
    "google_api_key": re.compile(rb"\bAIza[0-9A-Za-z_-]{35}\b"),
    "jwt": re.compile(rb"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    "bitlocker_recovery": re.compile(rb"\b\d{6}(?:-\d{6}){7}\b"),
    "password_assignment": re.compile(rb"(?i)\b(?:password|passwd|pwd)\s*[:=]\s*[\"'][^\"'\s]{8,}[\"']"),
}
email = re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
email_ok = (b"example.com", b"example.org", b"example.net", b"agnobet.local", b"localhost", b"noreply",
            b"users.noreply.github.com")
own_prefixes = ("app/web/apps/web/", "app/demo/", "app/ids_runs/", "app/showcase/", "app/models/", "app/sensors/")
hits, files, scanned = {}, 0, 0
for path in root.rglob("*"):
    if not path.is_file():
        continue
    files += 1
    rel = path.relative_to(root).as_posix()
    data = path.read_bytes()
    if b"\x00" in data[:8192] and not rel.endswith((".js", ".json", ".py", ".md", ".txt", ".html", ".css")):
        continue
    scanned += 1
    low = data.lower()
    for kind, forms in needles.items():
        if any(f.lower().encode() in low for f in forms):
            hits.setdefault(kind, []).append(rel)
    for key, value in secrets.items():
        if value in data:
            hits.setdefault("env_value:" + key, []).append(rel)
    for kind, pat in patterns.items():
        if pat.search(data):
            hits.setdefault(kind, []).append(rel)
    own = "/" not in rel or rel.startswith(own_prefixes) or (rel.startswith("app/") and rel.count("/") == 1)
    if own:
        for m in email.finditer(data):
            if not any(m.group(0).lower().endswith(ok) or ok in m.group(0).lower() for ok in email_ok) \
                    and not m.group(0).lower().endswith((b".png", b".svg", b".js", b".css", b".woff2")):
                hits.setdefault("email_in_own_file", []).append(rel)
                break
print(json.dumps({"files": files, "textScanned": scanned, "envKeysChecked": sorted(secrets),
                  "hits": {k: {"count": len(v), "files": sorted(set(v))[:15]} for k, v in sorted(hits.items())}},
                 indent=1))
