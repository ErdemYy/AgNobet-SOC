"""Development preservation and quarantined restore verification; no data repair/delete."""

from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from dotenv import dotenv_values
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from agnobet_api.config import Settings
from scripts.phase5b_database import snapshot


async def main() -> None:
    settings = Settings()
    current = await snapshot(settings.database_url.get_secret_value())
    before = json.loads(
        await asyncio.to_thread(Path("data/phase5b/development-before.manifest.json").read_text)
    )["tables"]
    checks = {
        "original_tables_unchanged": all(
            current.get(name) == value
            for name, value in before.items()
            if name != "alembic_version"
        )
    }
    operator = dotenv_values(".env")
    url = operator.get("AGNOBET_OPERATOR_DATABASE_URL") or operator.get("AGNOBET_DATABASE_URL")
    if not url:
        raise RuntimeError("operator_configuration_required")
    restored = urlunsplit(urlsplit(url)._replace(path="/agnobet_phase5b_restore_b51a0011_test"))
    final = json.loads(
        await asyncio.to_thread(Path("data/phase5b/development-final.manifest.json").read_text)
    )["tables"]
    checks["final_restore_all_tables_equal"] = await snapshot(restored) == final
    engine = create_async_engine(restored, hide_parameters=True)
    try:
        async with engine.connect() as connection:
            try:
                await connection.execute(text("UPDATE audit_events SET action=action"))
                checks["restored_audit_trigger_refuses_update"] = False
            except DBAPIError as exc:
                checks["restored_audit_trigger_refuses_update"] = (
                    getattr(exc.orig, "sqlstate", None) == "P0001"
                )
            finally:
                await connection.rollback()
            checks["all_foreign_keys_validated"] = (
                await connection.scalar(
                    text(
                        "SELECT count(*) FROM pg_constraint WHERE contype='f' AND NOT convalidated"
                    )
                )
                == 0
            )
        checks["restore_rows_unchanged_after_denied_update"] = await snapshot(restored) == final
    finally:
        await engine.dispose()
    engine = create_async_engine(settings.database_url.get_secret_value(), hide_parameters=True)
    try:
        async with engine.connect() as connection:
            rows = (
                await connection.execute(text("SELECT id,pcap_sha256 FROM analysis_runs"))
            ).all()
            checks["original_pcaps_match_recorded_hashes"] = all(
                (Path("data/runs") / uid.hex / "input/capture.pcap").is_file()
                and hashlib.sha256(
                    (Path("data/runs") / uid.hex / "input/capture.pcap").read_bytes()
                ).hexdigest()
                == digest
                for uid, digest in rows
            )
    finally:
        await engine.dispose()
    report = {
        "checks": checks,
        "passed": sum(checks.values()),
        "total": len(checks),
        "original_data_tables": len(before) - 1,
        "original_observations": before["network_observations"]["count"],
        "original_audit_rows": before["audit_events"]["count"],
        "current_table_count": len(current),
        "current": current,
    }
    await asyncio.to_thread(
        Path("docs/reports/phase-5b-data-integrity.json").write_text,
        json.dumps(report, indent=2) + "\n",
    )
    print(json.dumps({k: v for k, v in report.items() if k != "current"}))
    if not all(checks.values()):
        raise RuntimeError("data_integrity_gate_failed")


if __name__ == "__main__":
    asyncio.run(main())
