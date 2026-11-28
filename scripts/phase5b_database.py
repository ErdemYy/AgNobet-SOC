"""Non-destructive Phase 5B backup/restore rehearsal. Never drops a database.

Run from the repository root with the operator DATABASE_URL in the environment.
Backups contain sensitive data: the destination directory must have restricted ACLs.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit, urlunsplit

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from agnobet_api.config import Settings


async def snapshot(url: str) -> dict[str, object]:
    engine = create_async_engine(url)
    try:
        async with engine.connect() as connection, connection.begin():
            await connection.execute(
                text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            )
            tables = (
                await connection.scalars(
                    text(
                        "SELECT tablename FROM pg_tables WHERE schemaname='public' "
                        "ORDER BY tablename"
                    )
                )
            ).all()
            result: dict[str, object] = {}
            for table in tables:
                if not re.fullmatch(r"[a-z_]+", table):
                    raise RuntimeError("unexpected_table_identifier")
                digest = hashlib.sha256()
                count = 0
                # Identifiers originate in pg_catalog and are allow-listed above.
                rows = await connection.stream_scalars(
                    text(f'SELECT to_jsonb(t)::text FROM "{table}" t ORDER BY to_jsonb(t)::text')  # noqa: S608
                )
                async for row in rows:
                    digest.update(row.encode())
                    digest.update(b"\n")
                    count += 1
                result[table] = {"count": count, "sha256": digest.hexdigest()}
            return result
    finally:
        await engine.dispose()


def postgres(tool: str, url: str, *, payload: bytes | None = None) -> bytes:
    parts = urlsplit(url)
    if tool not in {"pg_dump", "pg_restore"} or parts.hostname not in {"localhost", "127.0.0.1"}:
        raise RuntimeError("local_postgres_backup_tool_required")
    docker = shutil.which("docker")
    if docker is None:
        raise RuntimeError("docker_required")
    container = os.environ.get("AGNOBET_PG_TOOLS_CONTAINER", "agnobet-postgres-1")
    if container == "agnobet-postgres-1":
        if parts.port not in {None, 5432}:
            raise RuntimeError("explicit_owned_postgres_tools_container_required")
    else:
        owned = re.fullmatch(r"agnobet-phase5cr-([a-f0-9]{8,12})-postgres", container)
        if not owned or not re.fullmatch(
            r"/(?:agnobet_authtest_[a-f0-9]+|agnobet_phase5c_restore_[a-f0-9]+_test|"
            r"agnobet_phase5cr_[a-z_]+_test)",
            parts.path,
        ):
            raise RuntimeError("owned_postgres_test_container_required")
        inspection = subprocess.run(  # noqa: S603 - validated local container, no shell
            [docker, "inspect", container], capture_output=True, check=False, timeout=30
        )
        if inspection.returncode:
            raise RuntimeError("owned_postgres_test_container_required")
        info = json.loads(inspection.stdout)[0]
        if (
            info.get("Config", {}).get("Labels", {}).get("agnobet.phase5cr") != owned[1]
            or not info.get("State", {}).get("Running")
            or not any(
                port.get("HostIp") == "127.0.0.1" and port.get("HostPort") == str(parts.port)
                for port in info.get("NetworkSettings", {}).get("Ports", {}).get("5432/tcp", [])
            )
        ):
            raise RuntimeError("owned_postgres_test_container_required")
    env = {**os.environ, "PGPASSWORD": unquote(parts.password or "")}
    args = [
        docker,
        "exec",
        "-i",
        "-e",
        "PGPASSWORD",
        container,
        tool,
        "-h",
        "127.0.0.1",
        "-U",
        unquote(parts.username or ""),
        "-d",
        parts.path[1:],
    ]
    if tool == "pg_dump":
        args += ["--format=custom", "--no-owner", "--no-acl"]
    else:
        args += ["--no-owner", "--no-acl", "--exit-on-error", "--single-transaction"]
    process = subprocess.run(  # noqa: S603 - fixed tool/container, argv not a shell
        args,
        env=env,
        input=payload,
        capture_output=True,
        check=False,
        timeout=180,
    )
    if process.returncode:
        # Do not echo database errors, URLs or packet contents into reports.
        raise RuntimeError(f"{tool}_failed_exit_{process.returncode}")
    return process.stdout


async def main() -> None:
    settings = Settings()
    url = settings.database_url.get_secret_value()
    action, destination = sys.argv[1:3]
    path = Path(destination).resolve()  # noqa: ASYNC240 - operator CLI, not a server
    root = (Path.cwd() / "data" / "phase5b").resolve()
    if root not in path.parents:
        raise RuntimeError("destination_must_be_private_phase5b_directory")
    if action == "snapshot":
        with path.open("x", encoding="utf-8") as output:
            json.dump(await snapshot(url), output, indent=2)
        print("snapshot_created")
    elif action == "backup":
        before = await snapshot(url)
        dump = postgres("pg_dump", url)
        with path.open("xb") as output:
            output.write(dump)
        after = await snapshot(url)
        if before != after:
            raise RuntimeError("database_changed_during_backup_repeat_with_quiescent_writers")
        with path.with_suffix(".manifest.json").open("x", encoding="utf-8") as output:
            json.dump(
                {"dump_sha256": hashlib.sha256(dump).hexdigest(), "tables": before},
                output,
                indent=2,
            )
        print("backup_created_and_source_stable")
    elif action == "restore":
        name = sys.argv[3]
        if not re.fullmatch(r"agnobet_phase5b_restore_[a-f0-9]{8}_test", name):
            raise RuntimeError("fresh_isolated_restore_name_required")
        manifest = json.loads(path.with_suffix(".manifest.json").read_text())
        dump = path.read_bytes()
        if hashlib.sha256(dump).hexdigest() != manifest["dump_sha256"]:
            raise RuntimeError("backup_hash_mismatch")
        admin = create_async_engine(url, isolation_level="AUTOCOMMIT")
        try:
            async with admin.connect() as connection:
                await connection.execute(text(f'CREATE DATABASE "{name}"'))
        finally:
            await admin.dispose()
        target = urlunsplit(urlsplit(url)._replace(path=f"/{name}"))
        postgres("pg_restore", target, payload=dump)
        restored = await snapshot(target)
        if restored != manifest["tables"]:
            raise RuntimeError("restore_integrity_mismatch")
        print(json.dumps({"restore": name, "tables": len(restored), "integrity": "PASS"}))
    else:
        raise RuntimeError("unsupported_action")


if __name__ == "__main__":
    asyncio.run(main())
