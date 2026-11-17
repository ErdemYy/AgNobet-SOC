"""Create a NEW lab-only snapshot for visual QA. Never alter the source database.

Requires explicit isolated AGNOBET_E2E_* resources; the destination must not exist.
Copies synthetic engine evidence and research/public-feed data, without source
accounts, sessions, analyst notes, UI-created sensors or security audit records.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
from pathlib import Path

# asyncpg does not ship typing metadata.
import asyncpg  # type: ignore[import-untyped]
from e2e_resources import ROOT, environment
from sqlalchemy import Integer, MetaData, func, select, text
from sqlalchemy.ext.asyncio import create_async_engine

TABLES = (
    "analysis_runs",
    "sensors",
    "network_observations",
    "detectors",
    "detection_signals",
    "detection_checkpoints",
    "incidents",
    "incident_entities",
    "incident_signals",
    "incident_history",
    "correlation_state",
    "intel_providers",
    "intel_refreshes",
    "intel_indicators",
    "intel_indicator_sources",
    "intel_matches",
    "intel_vulnerabilities",
    "ml_models",
    "ml_evaluations",
    "ml_inferences",
    "ml_drift",
    "ml_host_windows",
    "ml_host_anomalies",
)


async def main(
    *,
    name_pattern: str = r"agnobet_demo4b_[a-z0-9]+_test",
    manifest_path: Path = Path("docs/reports/phase-4b-lab-manifest.json"),
) -> None:
    env = environment()
    target = env["AGNOBET_DATABASE_URL"]
    source = os.environ.get("AGNOBET_LAB_SOURCE_DATABASE_URL", "")
    if not source or source == target:
        raise ValueError("An explicit separate lab source is required.")
    name = target.rsplit("/", 1)[1]
    if not re.fullmatch(name_pattern, name):
        raise ValueError("Destination must match the dedicated new laboratory database pattern.")
    origin = create_async_engine(source)
    metadata = MetaData()
    async with origin.connect() as conn:
        await conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        await conn.run_sync(metadata.reflect)
        # Fail closed instead of accidentally publishing real capture data.
        for table_name in (
            "analysis_runs",
            "network_observations",
            "detection_signals",
            "incidents",
            "ml_inferences",
            "ml_host_anomalies",
            "ml_host_windows",
            "ml_drift",
        ):
            if await conn.scalar(
                select(metadata.tables[table_name])
                .where(metadata.tables[table_name].c.origin != "lab_simulation")
                .limit(1)
            ):
                raise ValueError("Source contains non-laboratory evidence; refusing snapshot.")
        if await conn.scalar(text("SELECT count(*) FROM ml_models WHERE status='active'")):
            raise ValueError("Source has an active ML model; refusing research snapshot.")
        records = {}
        for table in metadata.sorted_tables:
            if table.name not in TABLES:
                continue
            query = select(table)
            if table.name == "sensors":
                query = query.where(table.c.mode == "offline_pcap")
            if table.name == "incident_history":
                query = query.where(table.c.actor_type != "user")
            rows = [dict(row) for row in (await conn.execute(query)).mappings()]
            for row in rows:
                for column in (
                    "registered_by",
                    "requested_by",
                    "assignee_id",
                    "disposition_by",
                    "activated_by",
                ):
                    if column in row:
                        row[column] = None
            records[table.name] = rows
    await origin.dispose()
    admin = await asyncpg.connect(target.rsplit("/", 1)[0].replace("+asyncpg", "") + "/postgres")
    try:
        # CREATE (no IF NOT EXISTS): existing databases are never reused or cleared.
        await admin.execute(f'CREATE DATABASE "{name}"')
    finally:
        await admin.close()
    uv = shutil.which("uv")
    if uv is None:
        raise RuntimeError("uv is required for lab migrations.")
    migration = await asyncio.create_subprocess_exec(
        uv,
        "run",
        "alembic",
        "-c",
        "apps/api/alembic.ini",
        "upgrade",
        "head",
        cwd=ROOT,
        env={**os.environ, **env},
    )
    if await migration.wait() != 0:
        raise RuntimeError("Lab migration failed; existing databases remain untouched.")
    destination = create_async_engine(target)
    async with destination.begin() as conn:
        for table in metadata.sorted_tables:
            rows = records.get(table.name, [])
            if rows:
                await conn.execute(table.insert(), rows)
                # Explicit copied IDs do not advance PostgreSQL serial sequences.
                # Synchronize only copied integer primary keys in the NEW DB.
                for primary_column in table.primary_key.columns:
                    if not isinstance(primary_column.type, Integer):
                        continue
                    sequence = await conn.scalar(
                        text("SELECT pg_get_serial_sequence(:table_name, :column_name)"),
                        {"table_name": table.name, "column_name": primary_column.name},
                    )
                    if sequence:
                        maximum = await conn.scalar(select(func.max(primary_column)))
                        await conn.execute(
                            text(
                                "SELECT setval(CAST(:sequence AS regclass), "
                                "CAST(:value AS bigint), true)"
                            ),
                            {"sequence": sequence, "value": maximum},
                        )
    await destination.dispose()
    manifest = {
        "database": name,
        "source_database": source.rsplit("/", 1)[1],
        "source_read_only": True,
        "tables": {k: len(v) for k, v in records.items()},
        "excluded": [
            "users",
            "user_sessions",
            "audit_events",
            "incident_notes",
            "remote sensors",
            "analyst history",
            "ml_model_events",
        ],
        "account": "Laboratuvar Analisti (ANALYST role; visual QA only)",
    }
    await asyncio.to_thread(
        manifest_path.write_text,
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    print("Created isolated laboratory snapshot:", name)


if __name__ == "__main__":
    asyncio.run(main())
