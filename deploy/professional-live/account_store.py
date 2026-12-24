"""Persistent local accounts for the Windows SOC (profile/accounts.json).

Passwords are never stored: only a salted scrypt hash (n=2**14, r=8, p=1). The profile folder already has an
owner-only DACL (secure_profile.py). A password is shown once, when it is generated: on the first start, or when the
owner resets it from the local console (``--reset-password <user>``). Later starts print no password.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = "agnobet.accounts.v1"
N, R, P = 2**14, 8, 1
USER_FIELDS = ("id", "username", "display_name", "role", "is_active", "created_at", "password_changed_at",
               "last_login_at")


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=N, r=R, p=P, maxmem=64 * 1024 * 1024, dklen=32)
    enc = base64.b64encode
    return f"scrypt${N}${R}${P}${enc(salt).decode()}${enc(digest).decode()}"


def check_password(password: str, stored: str) -> bool:
    try:
        kind, n, r, p, salt, digest = stored.split("$")
        if kind != "scrypt":
            return False
        got = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p),
                             maxmem=64 * 1024 * 1024, dklen=32)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(got, base64.b64decode(digest))


# Hash checked when the user is unknown, so a wrong name costs the same time as a wrong password.
_DUMMY = hash_password(secrets.token_urlsafe(16))


class AccountStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.lock = threading.RLock()
        self.hashes: dict[str, str] = {}
        self.users: dict[str, dict] = {}
        if self.path.is_file():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data.get("schema") != SCHEMA:
                raise ValueError("accounts file has an unknown schema")
            for row in data.get("users", []):
                name = row["username"]
                self.users[name] = {k: row.get(k) for k in USER_FIELDS}
                self.hashes[name] = row["hash"]

    def bootstrap(self, defaults: dict[str, dict]) -> dict[str, str]:
        """Create any missing default account with a random password; return only those new passwords."""
        fresh = {}
        with self.lock:
            for name, record in defaults.items():
                if name not in self.users:
                    fresh[name] = secrets.token_urlsafe(18)
                    self.users[name] = dict(record)
                    self.hashes[name] = hash_password(fresh[name])
            if fresh:
                self.save()
        return fresh

    def verify(self, username: str, password: str) -> bool:
        stored = self.hashes.get(username)
        ok = check_password(password, stored or _DUMMY)
        return ok and stored is not None

    def set_password(self, username: str, password: str) -> None:
        with self.lock:
            self.hashes[username] = hash_password(password)
            self.save()

    def reset(self, username: str) -> str:
        """Local-console reset: a new random password, shown once by the caller."""
        if username not in self.users:
            raise KeyError(username)
        password = secrets.token_urlsafe(18)
        with self.lock:
            self.users[username]["password_changed_at"] = datetime.now(UTC).isoformat().replace("+00:00", "Z")
            self.users[username]["is_active"] = True
            self.set_password(username, password)
        return password

    def add(self, record: dict, password: str) -> None:
        with self.lock:
            self.users[record["username"]] = record
            self.set_password(record["username"], password)

    def save(self) -> None:
        with self.lock:
            rows = [{**{k: self.users[n].get(k) for k in USER_FIELDS}, "hash": self.hashes[n]} for n in self.users]
            # On disk before the old file is replaced: after a power cut the accounts are the old or the new ones,
            # never an empty file that would lock everybody out.
            tmp = self.path.with_suffix(".tmp")
            try:
                with tmp.open("w", encoding="utf-8") as f:
                    json.dump({"schema": SCHEMA, "users": rows}, f, indent=1)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, self.path)
            finally:
                tmp.unlink(missing_ok=True)
