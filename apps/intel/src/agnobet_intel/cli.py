"""``agnobet-intel`` command line.

    agnobet-intel providers                     registry, status, licensing (no keys)
    agnobet-intel refresh --provider ID | --all one-shot refresh (also runs queued ones)
    agnobet-intel match [--full]                match indicators against telemetry
    agnobet-intel run [--once]                  scheduler: queued + due refreshes, matching
    agnobet-intel status                        counts, watermarks, last refreshes
    agnobet-intel prune                         apply the retention policy

Exit codes: 0 ok, 1 a refresh failed, 2 invalid input, 3 another worker
active, 4 dependency unavailable.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from agnobet_api.config import get_worker_settings as get_api_settings
from agnobet_api.db import create_engine
from agnobet_api.intel_models import (
    IntelIndicator,
    IntelIndicatorSource,
    IntelMatch,
    IntelProvider,
    IntelRefresh,
    IntelState,
    IntelVulnerability,
)
from agnobet_api.log import configure_logging
from agnobet_intel import store
from agnobet_intel.config import IntelSettings, get_settings, load_config
from agnobet_intel.worker import AnotherWorkerActive, IntelWorker

SOFT_ERRORS = {"provider_disabled", "provider_unconfigured"}
PROVIDER_FIELDS = (
    "id",
    "kind",
    "enabled",
    "configured",
    "requires_key",
    "status",
    "status_detail",
    "last_success_at",
    "indicator_count",
    "license",
)


def _print(data: Any) -> None:
    print(json.dumps(data, indent=2, default=str))


async def _status(worker: IntelWorker) -> dict[str, Any]:
    db = worker.db
    S = IntelIndicatorSource  # noqa: N806
    async with db.connect() as conn:

        async def count(stmt: Any) -> int:
            return int(await conn.scalar(stmt) or 0)

        counts = {
            "indicators": await count(select(func.count()).select_from(IntelIndicator)),
            "active_sources": await count(
                select(func.count()).select_from(S).where(S.status == "active")
            ),
            "matches": await count(select(func.count()).select_from(IntelMatch)),
            "vulnerabilities": await count(select(func.count()).select_from(IntelVulnerability)),
        }
        state = (await conn.execute(select(IntelState.__table__))).all()
        R = IntelRefresh  # noqa: N806
        recent = (
            await conn.execute(
                select(R.provider_id, R.status, R.error_code, R.finished_at)
                .order_by(R.requested_at.desc())
                .limit(10)
            )
        ).all()
    return {
        "counts": counts,
        "state": [dict(r._mapping) for r in state],
        "recent_refreshes": [dict(r._mapping) for r in recent],
    }


async def _main(args: argparse.Namespace, settings: IntelSettings) -> int:
    loaded = load_config(settings.config_path)
    db = create_engine(get_api_settings())
    worker = IntelWorker(db, settings, loaded)
    try:
        if args.cmd == "providers":
            async with db.begin() as conn:
                await store.sync_providers(conn, loaded, settings)
            async with db.connect() as conn:
                rows = (
                    await conn.execute(select(IntelProvider.__table__).order_by(IntelProvider.id))
                ).all()
            _print([{k: getattr(r, k) for k in PROVIDER_FIELDS} for r in rows])
            return 0
        if args.cmd == "status":
            _print(await _status(worker))
            return 0
        await worker.acquire()
        if args.cmd == "refresh":
            ids = [p.id for p in loaded.config.providers] if args.all else [args.provider]
            outs = []
            for pid in ids:
                if loaded.config.provider(pid) is None:
                    _print({"status": "invalid", "detail": f"unknown provider {pid}"})
                    return 2
                outs.append(await worker.refresh(pid))
            outs += await worker.run_queued(scheduled=False)
            _print(
                [
                    {
                        "provider": o.provider_id,
                        "status": o.status,
                        "error": o.error_code,
                        **o.counts,
                    }
                    for o in outs
                ]
            )
            failed = [o for o in outs if o.status == "failed" and o.error_code not in SOFT_ERRORS]
            return 1 if failed else 0
        if args.cmd == "match":
            _print((await worker.match(full=args.full)).dump())
            return 0
        if args.cmd == "prune":
            days = loaded.config.retention.inactive_source_days
            async with db.begin() as conn:
                _print(await store.prune(conn, days, datetime.now(UTC)))
            return 0
        _print((await worker.run(once=args.once)).dump())
        return 0
    except AnotherWorkerActive as exc:
        _print({"status": "AnotherWorkerActive", "detail": str(exc)})
        return 3
    except (SQLAlchemyError, OSError) as exc:
        _print({"status": "dependency_unavailable", "error_type": type(exc).__name__})
        return 4
    finally:
        await worker.close()
        await db.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agnobet-intel", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("providers")
    p_ref = sub.add_parser("refresh")
    group = p_ref.add_mutually_exclusive_group(required=True)
    group.add_argument("--provider")
    group.add_argument("--all", action="store_true")
    p_m = sub.add_parser("match")
    p_m.add_argument("--full", action="store_true")
    p_r = sub.add_parser("run")
    p_r.add_argument("--once", action="store_true")
    sub.add_parser("status")
    sub.add_parser("prune")
    args = parser.parse_args(argv)
    configure_logging(get_api_settings().log_level)
    try:
        return asyncio.run(_main(args, get_settings()))
    except ValueError as exc:
        _print({"status": "invalid", "detail": str(exc)[:500]})
        return 2
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
