"""Read/rollback-only checks of the installed development runtime identity."""

# Bounded local manifest IO in an operator-only validation command.
# ruff: noqa: ASYNC240

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from agnobet_api.config import Settings
from scripts.phase5b_database import snapshot


async def main() -> None:
    settings = Settings()
    engine = create_async_engine(settings.database_url.get_secret_value(), hide_parameters=True)
    checks: dict[str, bool] = {}
    try:
        async with engine.connect() as connection:
            flags = (
                await connection.execute(
                    text(
                        "SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication FROM "
                        "pg_roles WHERE rolname=current_user"
                    )
                )
            ).one()
            checks["runtime_unprivileged"] = not any(flags)
            if not checks["runtime_unprivileged"]:
                raise RuntimeError("privileged_runtime_refused_before_probes")
            checks["observations_readable"] = (
                await connection.scalar(text("SELECT count(*) FROM network_observations")) == 24
            )
            await connection.rollback()
            for name, statement in {
                "ddl_denied": "CREATE TABLE public.phase5b_forbidden_probe(id integer)",
                "audit_update_denied": "UPDATE audit_events SET action=action WHERE false",
                "audit_delete_denied": "DELETE FROM audit_events WHERE false",
                "audit_truncate_denied": "TRUNCATE audit_events",
                "owner_escalation_denied": "SET ROLE agnobet_owner_v1",
                "role_creation_denied": "CREATE ROLE phase5b_forbidden_probe NOLOGIN",
                "migration_write_denied": """UPDATE alembic_version
                    SET version_num=version_num WHERE false""",
                "evidence_update_denied": "UPDATE network_observations SET kind=kind WHERE false",
                "heartbeat_forgery_denied": """UPDATE sensor_heartbeats
                    SET sequence=sequence WHERE false""",
                "credential_authentication_forgery_denied": """UPDATE sensor_credentials
                    SET authenticated_at=authenticated_at WHERE false""",
            }.items():
                try:
                    await connection.execute(text(statement))
                    checks[name] = False
                except DBAPIError as exc:
                    checks[name] = getattr(exc.orig, "sqlstate", None) == "42501"
                finally:
                    await connection.rollback()
        path = Path("data/phase5b/development-final-migration.json")
        before = json.loads(path.read_text())["after"]
        checks["all_development_rows_unchanged"] = before == await snapshot(
            settings.database_url.get_secret_value()
        )
        Path("data/phase5b/runtime-role-checks.json").write_text(json.dumps(checks, indent=2))
        print(json.dumps({"passed": sum(checks.values()), "total": len(checks), "checks": checks}))
        if not all(checks.values()):
            raise RuntimeError("runtime_privilege_gate_failed")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
