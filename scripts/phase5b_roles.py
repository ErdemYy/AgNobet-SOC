"""Explicit local PostgreSQL privilege rollout, after backup and migration proof.

No container, existing row, Redis ACL or unrelated database is changed. Generated
credentials go only to the pre-protected data/phase5b directory and .env.local.
Existing managed-role names are refused rather than overwritten.
"""

# SQL identifiers below are fixed role constants, never request input.
# Blocking filesystem calls occur in an operator-only CLI, not an async server.
# ruff: noqa: S608, ASYNC240, ASYNC230

from __future__ import annotations

import asyncio
import json
import secrets
import sys
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from agnobet_api.config import Settings

OWNER = "agnobet_owner_v1"
MIGRATOR = "agnobet_migrator_v1"
RUNTIME = "agnobet_runtime_v1"


async def runtime_policy(engine: AsyncEngine) -> None:
    """Separate browser control-plane writes from machine acceptance writes."""
    # A fixed owner credential from the private rollout file is used by this CLI only.
    if engine.url.database != "agnobet" or engine.url.host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("runtime_policy_database_scope_refused")
    async with engine.begin() as connection:
        await connection.execute(text(f"REVOKE UPDATE ON network_observations FROM {RUNTIME}"))
        await connection.execute(
            text(f"REVOKE INSERT, UPDATE ON sensor_credentials FROM {RUNTIME}")
        )
        await connection.execute(
            text(f"GRANT UPDATE(revoked_at) ON sensor_credentials TO {RUNTIME}")
        )
        await connection.execute(text(f"REVOKE UPDATE ON sensor_enrollments FROM {RUNTIME}"))
        await connection.execute(
            text(
                f"""GRANT UPDATE(approved_at, approved_by, revoked_at)
                ON sensor_enrollments TO {RUNTIME}"""
            )
        )
        await connection.execute(
            text(f"""REVOKE INSERT, UPDATE ON sensor_heartbeats,
            sensor_run_grants, sensor_batch_receipts, sensor_event_keys,
            sensor_ingestion_counters FROM {RUNTIME}""")
        )
        await connection.execute(
            text(f"GRANT DELETE ON intel_indicator_sources, intel_indicators TO {RUNTIME}")
        )


async def main() -> None:
    if sys.argv[1:] == ["--tighten-existing-runtime"]:
        roles = json.loads(Path("data/phase5b/database-roles.json").read_text())
        engine = create_async_engine(roles["migration_url"], hide_parameters=True)
        try:
            await runtime_policy(engine)
        finally:
            await engine.dispose()
        print("runtime_machine_write_separation_applied")
        return
    if sys.argv[1:] != ["--apply-after-verified-backup"]:
        raise RuntimeError("explicit_backup_acknowledgement_required")
    root = Path("data/phase5b")
    if (
        not (root / "development-before.dump").is_file()
        or not (root / "migration-rehearsal.json").is_file()
    ):
        raise RuntimeError("backup_and_rehearsal_required")
    rehearsal = json.loads((root / "migration-rehearsal.json").read_text())
    if rehearsal["upgrade_downgrade_upgrade"] != "PASS":
        raise RuntimeError("migration_rehearsal_not_passed")
    baseline = dotenv_values(".env")
    operator = baseline.get("AGNOBET_OPERATOR_DATABASE_URL")
    url = make_url(operator or Settings().database_url.get_secret_value())
    if url.host not in {"127.0.0.1", "localhost"} or url.database != "agnobet":
        raise RuntimeError("local_agnobet_database_required")
    output = root / "database-roles.json"
    if output.exists():
        raise RuntimeError("credential_destination_already_exists")
    passwords = {role: secrets.token_urlsafe(32) for role in (MIGRATOR, RUNTIME)}
    engine = create_async_engine(url, hide_parameters=True)
    try:
        async with engine.begin() as connection:
            if await connection.scalar(text("SELECT version_num FROM alembic_version")) != "0011":
                raise RuntimeError("development_migration_0011_required")
            if await connection.scalar(
                text("SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname = ANY(:names))"),
                {"names": [OWNER, MIGRATOR, RUNTIME]},
            ):
                raise RuntimeError("managed_role_name_already_exists_manual_review_required")
            await connection.execute(
                text(
                    f"CREATE ROLE {OWNER} NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION"
                )
            )
            for role in (MIGRATOR, RUNTIME):
                # Server-side %I/%L quoting; password never appears in shell argv or logs.
                statement = await connection.scalar(
                    text(
                        "SELECT format('CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB "
                        "NOCREATEROLE NOREPLICATION PASSWORD %L', CAST(:role AS text), "
                        "CAST(:password AS text))"
                    ),
                    {"role": role, "password": passwords[role]},
                )
                await connection.execute(text(statement))
            await connection.execute(text(f"GRANT {OWNER} TO {MIGRATOR}"))
            await connection.execute(text("REVOKE CREATE ON SCHEMA public FROM PUBLIC"))
            await connection.execute(text(f"ALTER SCHEMA public OWNER TO {OWNER}"))
            await connection.execute(text(f"GRANT USAGE ON SCHEMA public TO {RUNTIME}"))
            # Transfer ONLY objects inside this database's public schema.
            await connection.execute(
                text(f"""
                DO $$ DECLARE r record; BEGIN
                  FOR r IN SELECT tablename FROM pg_tables WHERE schemaname='public' LOOP
                    EXECUTE format('ALTER TABLE public.%I OWNER TO {OWNER}', r.tablename);
                  END LOOP;
                  FOR r IN SELECT p.oid::regprocedure AS signature FROM pg_proc p
                    JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public' LOOP
                    EXECUTE format('ALTER FUNCTION %s OWNER TO {OWNER}', r.signature);
                  END LOOP;
                END $$
            """)
            )
            await connection.execute(
                text(f"GRANT CONNECT ON DATABASE agnobet TO {MIGRATOR}, {RUNTIME}")
            )
            await connection.execute(
                text(f"GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO {RUNTIME}")
            )
            await connection.execute(text(f"REVOKE UPDATE ON audit_events FROM {RUNTIME}"))
            await connection.execute(
                text(f"REVOKE INSERT, UPDATE ON alembic_version FROM {RUNTIME}")
            )
            await connection.execute(text(f"GRANT DELETE ON detection_checkpoints TO {RUNTIME}"))
            await connection.execute(
                text(
                    f"""ALTER DEFAULT PRIVILEGES FOR ROLE {OWNER} IN SCHEMA public
                    GRANT SELECT ON TABLES TO {RUNTIME}"""
                )
            )
        runtime = url.set(username=RUNTIME, password=passwords[RUNTIME]).render_as_string(
            hide_password=False
        )
        migration = url.set(username=MIGRATOR, password=passwords[MIGRATOR]).render_as_string(
            hide_password=False
        )
        with output.open("x", encoding="utf-8") as handle:
            json.dump({"runtime_url": runtime, "migration_url": migration}, handle)
        local = Path(".env.local")
        with (root / "env.local.before-roles").open("xb") as backup:
            backup.write(local.read_bytes() if local.exists() else b"")
        with local.open("a", encoding="utf-8") as handle:
            handle.write("\n# Phase 5B: runtime cannot migrate or alter audit integrity.\n")
            handle.write(f"AGNOBET_DATABASE_URL={runtime}\n")
        print(
            json.dumps(
                {
                    "runtime_role": RUNTIME,
                    "migration_role": MIGRATOR,
                    "owner_role": OWNER,
                    "runtime_superuser": False,
                }
            )
        )
        await runtime_policy(engine)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception:
        raise SystemExit("database_role_action_failed_secret_details_suppressed") from None
