"""Synthetic PostgreSQL process crash probe in a newly owned container only."""

# Operator driver, not a server request path.
# ruff: noqa: ASYNC240
from __future__ import annotations

import asyncio
import json
import secrets
import socket
import time
from pathlib import Path
from uuid import uuid4

import asyncpg  # type: ignore[import-untyped]
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine

from scripts.phase5c_validate import state


async def docker(*args: str) -> bytes:
    process = await asyncio.create_subprocess_exec(
        "docker",
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    output, _ = await process.communicate()
    if process.returncode:
        raise RuntimeError("isolated_postgres_docker_action_failed")
    return output


async def main() -> None:
    profile = state()
    run_tag = uuid4().hex[:8]
    name = f"agnobet-phase5c-{profile['tag']}-postgres-fault-{run_tag}"
    folder = Path(profile["folder"]) / f"postgres-fault-{run_tag}"
    folder.mkdir()
    credential = folder / "fault-postgres-password"
    if credential.exists():
        raise RuntimeError("existing_fault_resources_preserved")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 15432))
    password = secrets.token_urlsafe(32)
    credential.write_text(password)
    credential.chmod(0o600)
    await docker(
        "run",
        "-d",
        "--name",
        name,
        "--label",
        f"agnobet.phase5c={profile['tag']}",
        "--user",
        "70:70",
        "--security-opt",
        "no-new-privileges:true",
        "--cap-drop",
        "ALL",
        "--memory",
        "256m",
        "--cpus",
        "1",
        "-p",
        "127.0.0.1:15432:5432",
        "--mount",
        f"type=volume,src={name}-data,dst=/var/lib/postgresql/data",
        "--mount",
        f"type=bind,src={credential.resolve()},dst=/run/secrets/password,readonly",
        "-e",
        "POSTGRES_USER=agnobet_fault",
        "-e",
        "POSTGRES_DB=agnobet_phase5c_fault_test",
        "-e",
        "POSTGRES_PASSWORD_FILE=/run/secrets/password",
        "postgres:17.6-alpine",
    )
    url = (
        f"postgresql+asyncpg://agnobet_fault:{password}@127.0.0.1:15432/agnobet_phase5c_fault_test"
    )
    engine = create_async_engine(url, hide_parameters=True, connect_args={"timeout": 1})
    try:
        for _ in range(80):
            try:
                async with engine.connect() as connection:
                    await connection.execute(text("SELECT 1"))
                break
            except (SQLAlchemyError, OSError, asyncpg.PostgresError):
                await asyncio.sleep(0.25)
        else:
            raise RuntimeError("isolated_postgres_not_ready")
        async with engine.begin() as connection:
            await connection.execute(text("CREATE TABLE phase5c_probe (id int PRIMARY KEY)"))
            await connection.execute(text("INSERT INTO phase5c_probe VALUES (1)"))
            settings: dict[str, str] = {
                str(row[0]): str(row[1])
                for row in (
                    await connection.execute(
                        text(
                            "SELECT name,setting FROM pg_settings WHERE name IN "
                            "('fsync','full_page_writes','synchronous_commit')"
                        )
                    )
                ).all()
            }
        if set(settings.values()) != {"on"}:
            raise RuntimeError("postgres_durability_settings_required")
        connection = await engine.connect()
        await connection.begin()
        await connection.execute(text("INSERT INTO phase5c_probe VALUES (2)"))
        info = json.loads(await docker("inspect", name))[0]
        if info["Config"]["Labels"]["agnobet.phase5c"] != profile["tag"]:
            raise RuntimeError("owned_postgres_required")
        tick = time.perf_counter()
        # SIGKILL is a server process crash. This is NOT a host power-loss test.
        await docker("kill", "--signal=KILL", name)
        try:
            await connection.commit()
        except (SQLAlchemyError, OSError):
            pass
        else:
            raise RuntimeError("uncommitted_connection_unexpectedly_succeeded")
        await connection.close()
        await engine.dispose()
        await docker("start", name)
        for _ in range(80):
            try:
                async with engine.connect() as recovered:
                    ids = list(
                        (
                            await recovered.scalars(
                                text("SELECT id FROM phase5c_probe ORDER BY id")
                            )
                        ).all()
                    )
                break
            except (SQLAlchemyError, OSError, asyncpg.PostgresError):
                await asyncio.sleep(0.25)
        else:
            raise RuntimeError("postgres_crash_recovery_not_ready")
        if ids != [1]:
            raise RuntimeError("postgres_crash_recovery_integrity_mismatch")
        report = {
            "status": "PASS",
            "owned_container": name,
            "committed_rows": 1,
            "uncommitted_rows_after_recovery": 0,
            "durability_settings": settings,
            "recovery_ms": round((time.perf_counter() - tick) * 1000, 3),
            "scope": "Yeni sentetik probe tablosu; receipt testi ayri raporlanir",
            "host_power_loss": "NOT TESTED",
        }
        Path("docs/reports/phase-5c-postgres-crash.json").write_text(json.dumps(report, indent=2))
        print(json.dumps(report))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception:
        raise SystemExit("isolated_postgres_probe_failed_secret_details_suppressed") from None
