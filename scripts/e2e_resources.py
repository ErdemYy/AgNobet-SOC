"""Fail-closed resource selection for browser tooling; never print secrets to logs."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


def environment() -> dict[str, str]:
    baseline = {**dotenv_values(ROOT / ".env"), **dotenv_values(ROOT / ".env.local")}
    db = os.environ.get("AGNOBET_E2E_DATABASE_URL", "")
    redis = os.environ.get("AGNOBET_E2E_REDIS_URL", "")
    dp, rp = urlsplit(db), urlsplit(redis)
    if dp.scheme != "postgresql+asyncpg" or not dp.path.endswith("_test"):
        raise ValueError("Set AGNOBET_E2E_DATABASE_URL to an explicitly isolated *_test database.")
    # Database names must differ even if a hostname alias or credentials differ.
    if dp.path == urlsplit(baseline.get("AGNOBET_DATABASE_URL") or "").path:
        raise ValueError("Browser tooling cannot target the configured development database.")
    if rp.scheme not in ("redis", "rediss") or not rp.path[1:].isdigit():
        raise ValueError("Set AGNOBET_E2E_REDIS_URL to an isolated Redis index.")
    if not 1 <= int(rp.path[1:]) <= 15:
        raise ValueError("Browser tooling requires a nonzero Redis index (1..15).")
    if rp.path == urlsplit(baseline.get("AGNOBET_REDIS_URL") or "redis://localhost/0").path:
        raise ValueError("Browser tooling cannot target the configured development Redis index.")
    return {"AGNOBET_DATABASE_URL": db, "AGNOBET_REDIS_URL": redis, "AGNOBET_ENV": "test"}


if __name__ == "__main__":
    try:
        environment()
        print("Validated isolated browser resources.")
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
