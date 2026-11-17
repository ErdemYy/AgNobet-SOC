"""``agnobet-correlate`` command line.

    agnobet-correlate run [--until-idle]
    agnobet-correlate replay --run RUN_ID [--run RUN_ID ...] [--dry-run]
    agnobet-correlate status
    agnobet-correlate scenario [--out PATH]

Exit codes: 0 ok, 2 invalid input/configuration, 3 another worker active,
4 dependency unavailable.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import hashlib
import json
import signal
import sys
from collections import Counter
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from agnobet_api.config import get_worker_settings as get_api_settings
from agnobet_api.db import create_engine
from agnobet_api.detection_models import DetectionSignalRecord
from agnobet_api.incident_models import CorrelationProcessed, CorrelationState, IncidentRecord
from agnobet_api.log import configure_logging
from agnobet_correlator.config import CorrelatorSettings, get_settings, load_config
from agnobet_correlator.scenario import write_scenario
from agnobet_correlator.worker import AnotherWorkerActive, CorrelationWorker


def _print(data: dict[str, Any]) -> None:
    print(json.dumps(data, indent=2, default=str))


async def cmd_run(args: argparse.Namespace, settings: CorrelatorSettings) -> int:
    loaded = load_config(settings.config_path)
    db = create_engine(get_api_settings())
    stop = asyncio.Event()
    worker = CorrelationWorker(db, settings, loaded)
    try:
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            with contextlib.suppress(NotImplementedError):  # not available on Windows
                loop.add_signal_handler(sig, stop.set)
        stats = await worker.run(until_idle=args.until_idle, stop=stop)
        _print(
            {
                "consumer": settings.consumer_name,
                "config_version": loaded.config.config_version,
                **stats.dump(),
            }
        )
        return 0
    except AnotherWorkerActive as exc:
        _print({"status": "AnotherWorkerActive", "detail": str(exc)})
        return 3
    finally:
        await worker.close()
        await db.dispose()


async def cmd_replay(args: argparse.Namespace, settings: CorrelatorSettings) -> int:
    loaded = load_config(settings.config_path)
    db = create_engine(get_api_settings())
    worker = CorrelationWorker(db, settings, loaded)
    try:
        runs = [UUID(r) for r in args.run]
        S = DetectionSignalRecord  # noqa: N806
        async with db.connect() as conn:
            rows = list(
                (
                    await conn.execute(
                        select(S.__table__)
                        .where(S.run_ids.overlap(runs))
                        .order_by(S.window_end, S.id)
                    )
                ).all()
            )
        results = await worker.replay(rows, dry_run=args.dry_run)
        _print(
            {
                "config_version": loaded.config.config_version,
                "dry_run": args.dry_run,
                "signals": len(rows),
                "outcomes": dict(Counter(r.outcome for r in results)),
                "new_memberships": sum(r.new_signals for r in results),
                "incidents": sorted({str(r.incident_id) for r in results if r.incident_id}),
            }
        )
        return 0
    except AnotherWorkerActive as exc:
        _print({"status": "AnotherWorkerActive", "detail": str(exc)})
        return 3
    finally:
        await worker.close()
        await db.dispose()


async def cmd_status(settings: CorrelatorSettings) -> int:
    loaded = load_config(settings.config_path)
    db = create_engine(get_api_settings())
    try:
        async with db.connect() as conn:
            P = CorrelationProcessed  # noqa: N806
            outcomes = {
                str(k): int(v)
                for k, v in (
                    await conn.execute(select(P.outcome, func.count()).group_by(P.outcome))
                ).all()
            }
            pending = int(
                await conn.scalar(
                    select(func.count())
                    .select_from(DetectionSignalRecord)
                    .outerjoin(P, P.signal_id == DetectionSignalRecord.id)
                    .where(P.signal_id.is_(None))
                )
                or 0
            )
            by_status = {
                str(k): int(v)
                for k, v in (
                    await conn.execute(
                        select(IncidentRecord.status, func.count()).group_by(IncidentRecord.status)
                    )
                ).all()
            }
            state = (
                await conn.execute(
                    select(CorrelationState).where(
                        CorrelationState.consumer == settings.consumer_name
                    )
                )
            ).first()
        _print(
            {
                "config_version": loaded.config.config_version,
                "config_sha256": loaded.sha256,
                "pending_signals": pending,
                "processed": outcomes,
                "incidents_by_status": by_status,
                "worker": None
                if state is None
                else {"updated_at": state.updated_at, "stats": state.stats},
            }
        )
        return 0
    except (SQLAlchemyError, OSError) as exc:
        _print({"status": "dependency_unavailable", "error_type": type(exc).__name__})
        return 4
    finally:
        await db.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agnobet-correlate", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("run", help="correlate persisted detection signals into incidents")
    p_run.add_argument("--until-idle", action="store_true")
    p_rep = sub.add_parser("replay", help="re-evaluate the signals of analysis runs (idempotent)")
    p_rep.add_argument("--run", action="append", required=True, metavar="RUN_ID")
    p_rep.add_argument("--dry-run", action="store_true", help="evaluate and roll back")
    sub.add_parser("status", help="pending signals, outcomes, incidents, worker heartbeat")
    p_sc = sub.add_parser("scenario", help="write the deterministic correlation lab PCAP")
    p_sc.add_argument("--out")
    args = parser.parse_args(argv)

    configure_logging(get_api_settings().log_level)
    try:
        settings = get_settings()
        if args.cmd == "scenario":
            out = (
                Path(args.out)
                if args.out
                else Path("data/fixtures/agnobet-correlation-scenarios.pcap")
            )
            write_scenario(out)
            _print(
                {
                    "path": str(out),
                    "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
                    "classification": "lab_fixture",
                }
            )
            return 0
        if args.cmd == "run":
            return asyncio.run(cmd_run(args, settings))
        if args.cmd == "replay":
            return asyncio.run(cmd_replay(args, settings))
        return asyncio.run(cmd_status(settings))
    except ValueError as exc:
        _print({"status": "invalid", "detail": str(exc)[:500]})
        return 2
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
