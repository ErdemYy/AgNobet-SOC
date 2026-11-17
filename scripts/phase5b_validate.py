"""Phase 5B operator harness: explicit isolated URLs, no destructive dev tests."""

# Local manifest IO is bounded operator setup, never an HTTP request path.
# ruff: noqa: ASYNC240

from __future__ import annotations

import asyncio
import json
import os
import re
import secrets
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from dotenv import dotenv_values
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from scripts.phase5b_database import postgres, snapshot

LAB_NAME = "agnobet_phase5b_restore_b51a0001_test"


async def main() -> int:
    # Tests need an operator account to create their own scratch DB, never the
    # new runtime role. .env.local deliberately contains only the runtime URL.
    baseline = dotenv_values(".env")
    raw_config = {**baseline, **dotenv_values(".env.local"), **os.environ}
    operator_url = baseline.get("AGNOBET_OPERATOR_DATABASE_URL") or baseline.get(
        "AGNOBET_DATABASE_URL"
    )
    if not operator_url:
        raise RuntimeError("explicit_local_operator_configuration_required")
    development = operator_url
    lab = urlunsplit(urlsplit(development)._replace(path=f"/{LAB_NAME}"))
    if sys.argv[1] == "e2e-seed":
        lab = urlunsplit(
            urlsplit(development)._replace(path=f"/agnobet_phase5b_soc_{uuid4().hex[:8]}_test")
        )
    elif sys.argv[1] == "e2e":
        manifest = json.loads(Path("docs/reports/phase-5b-lab-manifest.json").read_text())
        name = str(manifest["database"])
        if not re.fullmatch(r"agnobet_phase5b_soc_[a-f0-9]{8}_test", name):
            raise RuntimeError("isolated_soc_snapshot_required")
        lab = urlunsplit(urlsplit(development)._replace(path=f"/{name}"))
    redis_operator = raw_config.get("AGNOBET_OPERATOR_REDIS_URL") or raw_config.get(
        "AGNOBET_REDIS_URL"
    )
    if not redis_operator:
        raise RuntimeError("explicit_operator_redis_configuration_required")
    if Path("data/phase5b/redis-roles.json").exists():
        redis_operator = json.loads(Path("data/phase5b/redis-roles.json").read_text())[
            "operator_url"
        ]
    if Path("data/phase5b/test-redis.json").exists():
        redis_operator = json.loads(Path("data/phase5b/test-redis.json").read_text())["default"]
    redis_url = urlunsplit(urlsplit(redis_operator)._replace(path="/6"))
    if (
        lab == development
        or urlsplit(redis_url).path
        == urlsplit(raw_config.get("AGNOBET_REDIS_URL") or "redis://127.0.0.1/0").path
    ):
        raise RuntimeError("test_isolation_required")
    env = {
        **os.environ,
        "AGNOBET_DATABASE_URL": lab,
        "AGNOBET_REDIS_URL": redis_url,
        "AGNOBET_E2E_DATABASE_URL": lab,
        "AGNOBET_E2E_REDIS_URL": redis_url,
        "AGNOBET_ENV": "test",
        "PW_CHANNEL": "chrome",
        "PW_WORKERS": "2",
    }
    env["AGNOBET_WORKER_REDIS_URL"] = redis_url
    if sys.argv[1] == "e2e-seed":
        env["AGNOBET_LAB_SOURCE_DATABASE_URL"] = urlunsplit(
            urlsplit(development)._replace(path="/agnobet_phase5a_lab_test")
        )
        process = await asyncio.create_subprocess_exec(
            sys.executable, "scripts/phase5b_seed_lab.py", env=env
        )
        return await process.wait()
    if sys.argv[1] == "lab-api-role":
        destination = Path("data/phase5b/laboratory-api.json")
        if await asyncio.to_thread(destination.exists):
            raise RuntimeError("existing_laboratory_api_configuration_preserved")
        role, password = "agnobet_lab_api_b51a0001", secrets.token_urlsafe(32)
        engine = create_async_engine(lab, hide_parameters=True)
        try:
            async with engine.begin() as connection:
                if await connection.scalar(
                    text("SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=:role)"),
                    {"role": role},
                ):
                    raise RuntimeError("laboratory_api_role_already_exists")
                statement = await connection.scalar(
                    text(
                        "SELECT format('CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                        "NOREPLICATION PASSWORD %L', CAST(:role AS text), CAST(:password AS text))"
                    ),
                    {"role": role, "password": password},
                )
                await connection.execute(text(statement))
                await connection.execute(text(f"GRANT USAGE ON SCHEMA public TO {role}"))
                await connection.execute(
                    text(f"GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO {role}")
                )
                await connection.execute(
                    text(
                        f"""REVOKE UPDATE ON audit_events, network_observations,
                        alembic_version FROM {role}"""
                    )
                )
                await connection.execute(
                    text(f"REVOKE INSERT ON alembic_version, sensor_credentials FROM {role}")
                )
                await connection.execute(text(f"REVOKE UPDATE ON sensor_credentials FROM {role}"))
                await connection.execute(
                    text(f"GRANT UPDATE(revoked_at) ON sensor_credentials TO {role}")
                )
                await connection.execute(text(f"REVOKE UPDATE ON sensor_enrollments FROM {role}"))
                await connection.execute(
                    text(
                        f"""GRANT UPDATE(approved_at, approved_by, revoked_at)
                        ON sensor_enrollments TO {role}"""
                    )
                )
                await connection.execute(
                    text(f"""REVOKE INSERT, UPDATE ON sensor_heartbeats,
                    sensor_run_grants, sensor_batch_receipts, sensor_event_keys,
                    sensor_ingestion_counters FROM {role}""")
                )
            identities = json.loads(
                await asyncio.to_thread(Path("data/phase5b/test-redis.json").read_text)
            )
            await asyncio.to_thread(
                destination.write_text,
                json.dumps(
                    {
                        "database_url": make_url(lab)
                        .set(username=role, password=password)
                        .render_as_string(hide_password=False),
                        "redis_url": identities["lab_api"],
                    }
                ),
            )
            print(json.dumps({"laboratory_api_role": role, "superuser": False}))
        finally:
            await engine.dispose()
        return 0
    if sys.argv[1] == "lab-role":
        destination = Path("data/phase5b/laboratory-runtime.json")
        if await asyncio.to_thread(destination.exists):
            raise RuntimeError("existing_laboratory_role_configuration_preserved")
        role, password = "agnobet_lab_runtime_b51a0001", secrets.token_urlsafe(32)
        engine = create_async_engine(lab, hide_parameters=True)
        try:
            async with engine.begin() as connection:
                if await connection.scalar(
                    text("SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=:role)"),
                    {"role": role},
                ):
                    raise RuntimeError("laboratory_role_already_exists")
                statement = await connection.scalar(
                    text(
                        "SELECT format('CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB "
                        "NOCREATEROLE NOREPLICATION PASSWORD %L', CAST(:role AS text), "
                        "CAST(:password AS text))"
                    ),
                    {"role": role, "password": password},
                )
                await connection.execute(text(statement))
                await connection.execute(text("REVOKE CREATE ON SCHEMA public FROM PUBLIC"))
                await connection.execute(text(f"GRANT USAGE ON SCHEMA public TO {role}"))
                await connection.execute(
                    text(
                        f"""GRANT SELECT ON sensors, sensor_credentials, sensor_enrollments,
                        sensor_heartbeats, analysis_runs, network_observations, sensor_run_grants,
                        sensor_batch_receipts, sensor_event_keys,
                        sensor_ingestion_counters TO {role}"""
                    )
                )
                await connection.execute(
                    text(
                        f"""GRANT INSERT ON sensor_credentials, sensor_heartbeats,
                        sensor_batch_receipts, sensor_event_keys, sensor_ingestion_counters,
                        network_observations, ingestion_failures, audit_events TO {role}"""
                    )
                )
                await connection.execute(
                    text(
                        f"""GRANT UPDATE ON sensor_credentials, sensor_enrollments,
                        sensor_heartbeats, sensor_batch_receipts, sensor_ingestion_counters,
                        sensor_run_grants, analysis_runs TO {role}"""
                    )
                )
                await connection.execute(text(f"GRANT UPDATE(id) ON sensors TO {role}"))
            worker = json.loads(
                await asyncio.to_thread(Path("data/phase5b/redis-roles.json").read_text)
            )["agnobet_worker_v1"]
            await asyncio.to_thread(
                destination.write_text,
                json.dumps(
                    {
                        "database_url": make_url(lab)
                        .set(username=role, password=password)
                        .render_as_string(hide_password=False),
                        "redis_url": urlunsplit(urlsplit(worker)._replace(path="/6")),
                    }
                ),
            )
            await asyncio.to_thread(
                Path("data/phase5b/laboratory-operator.json").write_text,
                json.dumps({"database_url": lab, "redis_url": redis_url}),
            )
            print(json.dumps({"laboratory_role": role, "superuser": False, "scope": LAB_NAME}))
        finally:
            await engine.dispose()
        return 0
    if sys.argv[1] in {"backup", "restore"}:
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "scripts/phase5b_database.py",
            *sys.argv[1:],
            env={**env, "AGNOBET_DATABASE_URL": development},
        )
        return await process.wait()
    if sys.argv[1] == "development-final-migrate":
        backup = json.loads(Path(sys.argv[2]).read_text())
        before = await snapshot(development)
        if before != backup["tables"]:
            raise RuntimeError("development_changed_after_second_backup")
        roles = json.loads(Path("data/phase5b/database-roles.json").read_text())
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "alembic",
            "-c",
            "apps/api/alembic.ini",
            "-x",
            "role=agnobet_owner_v1",
            "upgrade",
            "head",
            env={**env, "AGNOBET_DATABASE_URL": roles["migration_url"]},
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await process.communicate()
        if process.returncode:
            raise RuntimeError("least_privilege_migration_failed")
        after = await snapshot(development)
        if any(
            after.get(name) != digest
            for name, digest in before.items()
            if name != "alembic_version"
        ):
            raise RuntimeError("final_migration_integrity_mismatch")
        Path("data/phase5b/development-final-migration.json").write_text(
            json.dumps({"before": before, "after": after, "integrity": "PASS"}, indent=2)
        )
        print(
            json.dumps(
                {
                    "migration": "upgrade_to_head",
                    "migration_role_superuser": False,
                    "preserved_tables": len(before) - 1,
                    "integrity": "PASS",
                }
            )
        )
        return 0
    if sys.argv[1] == "development-migrate":
        manifest = json.loads(Path("data/phase5b/development-before.manifest.json").read_text())
        rehearsal = json.loads(Path("data/phase5b/migration-rehearsal.json").read_text())
        before = await snapshot(development)
        if before != manifest["tables"] or rehearsal["upgrade_downgrade_upgrade"] != "PASS":
            raise RuntimeError("development_changed_or_rehearsal_not_passed")
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "alembic",
            "-c",
            "apps/api/alembic.ini",
            "upgrade",
            "head",
            env={**env, "AGNOBET_DATABASE_URL": development},
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await process.communicate()
        if process.returncode:
            raise RuntimeError("development_migration_failed_no_further_mutation")
        after = await snapshot(development)
        for name, digest in before.items():
            if name != "alembic_version" and after.get(name) != digest:
                raise RuntimeError(f"development_integrity_mismatch_{name}")
        report = {
            "migration": "0007 -> 0009",
            "integrity": "PASS",
            "preserved_tables": len(before) - 1,
            "after": after,
        }
        Path("data/phase5b/development-migration.json").write_text(json.dumps(report, indent=2))
        print(json.dumps({k: v for k, v in report.items() if k != "after"}))
        return 0
    if sys.argv[1] == "migrations":
        # Never downgrade the persistent QA lab after it has machine evidence.
        name = f"agnobet_phase5b_migration_{uuid4().hex[:8]}_test"
        scratch = urlunsplit(urlsplit(development)._replace(path=f"/{name}"))
        administrator = create_async_engine(development, isolation_level="AUTOCOMMIT")
        try:
            async with administrator.connect() as connection:
                await connection.execute(text(f'CREATE DATABASE "{name}"'))
        finally:
            await administrator.dispose()
        dump = await asyncio.to_thread(Path("data/phase5b/development-before.dump").read_bytes)
        await asyncio.to_thread(postgres, "pg_restore", scratch, payload=dump)
        before = await snapshot(scratch)
        for migration_args in [("upgrade", "head"), ("downgrade", "0007"), ("upgrade", "head")]:
            process = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m",
                "alembic",
                "-c",
                "apps/api/alembic.ini",
                *migration_args,
                env={**env, "AGNOBET_DATABASE_URL": scratch},
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await process.communicate()
            if process.returncode:
                raise RuntimeError(f"migration_failed_{migration_args[0]}_{process.returncode}")
        after = await snapshot(scratch)
        for name, digest in before.items():
            if name != "alembic_version" and after.get(name) != digest:
                raise RuntimeError(f"migration_integrity_mismatch_{name}")
        report = {
            "upgrade_downgrade_upgrade": "PASS",
            "preserved_tables": len(before) - 1,
            "new_tables": sorted(set(after) - set(before)),
            "isolated_database": urlsplit(scratch).path[1:],
            "before": before,
            "after": after,
        }
        Path("data/phase5b/migration-rehearsal.json").write_text(json.dumps(report, indent=2))
        print(json.dumps({k: v for k, v in report.items() if k not in {"before", "after"}}))
        return 0
    if sys.argv[1] == "redis-check":
        redis = Redis.from_url(redis_url)
        try:
            print(json.dumps({"isolated_redis_index": 6, "keys": await redis.dbsize()}))
        finally:
            await redis.aclose()
        return 0
    if sys.argv[1] == "pytest":
        args = [sys.executable, "-m", "pytest", *sys.argv[2:]]
    elif sys.argv[1] == "e2e":
        artifacts = (Path("data/phase5b") / f"playwright-artifacts-{uuid4().hex[:12]}").resolve()
        args = [
            "pnpm.cmd",
            "--filter",
            "@agnobet/web",
            "exec",
            "playwright",
            "test",
            *sys.argv[2:],
            f"--output={artifacts}",
        ]
    else:
        raise RuntimeError("unknown_action")
    process = await asyncio.create_subprocess_exec(*args, env=env)
    return await process.wait()


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except Exception:
        raise SystemExit("isolated_validation_action_failed_secret_details_suppressed") from None
