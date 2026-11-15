"""Ephemeral accounts for the Playwright end-to-end tests (test tooling only).

    uv run python scripts/e2e_accounts.py setup    --state <file.json>
    uv run python scripts/e2e_accounts.py teardown --state <file.json>

``setup`` creates one ADMIN and one ANALYST with random names and random
passwords in the configured database, and registers the two local
offline-PCAP sensors (analyst-visible) if they are not registered yet. The
state file (credentials + what was created) must live in a git-ignored
directory; ``teardown`` deletes exactly what ``setup`` created and the file.

Audit rows written by e2e logins stay (the audit table is append-only); they
are attributable through the ``e2e-`` user-name prefix. Accounts that authored
incident notes (append-only, the author must stay resolvable) are deactivated
and their sessions revoked instead of deleted.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import secrets
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.auth import hash_password
from agnobet_api.auth_models import SensorRecord, User, UserSession
from agnobet_api.config import get_settings
from agnobet_api.db import create_engine
from agnobet_api.incident_models import IncidentNote
from agnobet_api.sensor_ids import offline_sensor_id


async def setup() -> dict[str, object]:
    engine = create_engine(get_settings())
    now = datetime.now(UTC)
    tag = secrets.token_hex(4)
    accounts: dict[str, dict[str, str]] = {}
    created_sensors: list[str] = []
    try:
        async with AsyncSession(engine) as s, s.begin():
            for role in ("admin", "analyst"):
                uid, name, pw = uuid4(), f"e2e-{role}-{tag}", "E2e-" + secrets.token_urlsafe(18)
                s.add(
                    User(
                        id=uid,
                        username=name,
                        display_name=f"E2E {role.title()}",
                        role=role,
                        password_hash=hash_password(pw),
                        is_active=True,
                        created_at=now,
                        updated_at=now,
                        password_changed_at=now,
                    )
                )
                accounts[role] = {"id": str(uid), "username": name, "password": pw}
            for kind, label in (("suricata", "Suricata"), ("zeek", "Zeek")):
                sid = offline_sensor_id(kind)
                if await s.get(SensorRecord, sid) is None:
                    s.add(
                        SensorRecord(
                            id=sid,
                            name=f"Local {label} offline",
                            kind=kind,
                            mode="offline_pcap",
                            enabled=True,
                            analyst_visible=True,
                            registered_at=now,
                            updated_at=now,
                        )
                    )
                    created_sensors.append(str(sid))
    finally:
        await engine.dispose()
    return {"accounts": accounts, "created_sensors": created_sensors}


async def teardown(data: dict[str, Any]) -> None:
    engine = create_engine(get_settings())
    try:
        async with AsyncSession(engine) as s, s.begin():
            ids = [UUID(a["id"]) for a in data["accounts"].values()]
            authors = set(
                (
                    await s.scalars(
                        select(IncidentNote.author_id).where(IncidentNote.author_id.in_(ids))
                    )
                ).all()
            )
            keep = [i for i in ids if i in authors]
            if keep:
                await s.execute(update(User).where(User.id.in_(keep)).values(is_active=False))
                await s.execute(delete(UserSession).where(UserSession.user_id.in_(keep)))
            gone = [i for i in ids if i not in authors]
            if gone:
                await s.execute(delete(User).where(User.id.in_(gone)))  # sessions cascade
            sensors = [UUID(x) for x in data["created_sensors"]]
            if sensors:
                await s.execute(delete(SensorRecord).where(SensorRecord.id.in_(sensors)))
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["setup", "teardown"])
    parser.add_argument("--state", required=True, type=Path)
    args = parser.parse_args()
    state: Path = args.state
    if args.action == "setup":
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps(asyncio.run(setup())), encoding="utf-8")
    elif state.is_file():
        asyncio.run(teardown(json.loads(state.read_text(encoding="utf-8"))))
        state.unlink()
    return 0


if __name__ == "__main__":
    sys.exit(main())
