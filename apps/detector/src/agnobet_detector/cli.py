"""``agnobet-detect`` command line.

    agnobet-detect run [--until-idle] [--discard-state]
    agnobet-detect replay --run RUN_ID [--run RUN_ID ...] [--dry-run]
    agnobet-detect status
    agnobet-detect scenario [--out PATH]
    agnobet-detect detach --confirm

Exit codes: 0 ok, 2 invalid input/configuration, 3 another worker active or
state mismatch, 4 dependency unavailable.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import hashlib
import json
import signal
import sys
from pathlib import Path
from typing import Any
from uuid import UUID

from redis.asyncio import Redis
from redis.exceptions import RedisError, ResponseError
from sqlalchemy.exc import SQLAlchemyError

from agnobet_api.config import get_worker_settings as get_api_settings
from agnobet_api.db import create_engine
from agnobet_api.log import configure_logging
from agnobet_detector.config import DetectorSettings, get_settings, load_config
from agnobet_detector.replay import replay_runs
from agnobet_detector.scenario import write_scenarios
from agnobet_detector.store import load_checkpoint
from agnobet_detector.worker import AnotherWorkerActive, DetectionWorker, StateMismatch


def _print(data: dict[str, Any]) -> None:
    print(json.dumps(data, indent=2, default=str))


def _plain(value: Any) -> Any:
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    if isinstance(value, dict):
        return {_plain(k): _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


def _redis() -> Redis:
    s = get_api_settings()
    return Redis.from_url(
        s.redis_url.get_secret_value(),
        socket_connect_timeout=s.dependency_timeout_seconds,
        socket_timeout=max(s.dependency_timeout_seconds, 10.0),
    )


async def cmd_run(args: argparse.Namespace, settings: DetectorSettings) -> int:
    loaded = load_config(settings.config_path)
    db, redis = create_engine(get_api_settings()), _redis()
    stop = asyncio.Event()
    worker = DetectionWorker(redis, db, settings, loaded, discard_state=args.discard_state)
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
                "engine": worker.engine.stats.dump(),
            }
        )
        return 0
    except (AnotherWorkerActive, StateMismatch) as exc:
        _print({"status": type(exc).__name__, "detail": str(exc)})
        return 3
    finally:
        await worker.close()
        await redis.aclose()
        await db.dispose()


async def cmd_replay(args: argparse.Namespace, settings: DetectorSettings) -> int:
    loaded = load_config(settings.config_path)
    db = create_engine(get_api_settings())
    try:
        result = await replay_runs(
            db, loaded, settings, [UUID(r) for r in args.run], persist=not args.dry_run
        )
    except LookupError as exc:
        _print({"status": "not_found", "detail": str(exc)})
        return 2
    finally:
        await db.dispose()
    _print(
        {
            "config_version": loaded.config.config_version,
            "dry_run": args.dry_run,
            **{k: getattr(result, k) for k in result.__slots__},
        }
    )
    return 0


async def cmd_status(settings: DetectorSettings) -> int:
    loaded = load_config(settings.config_path)
    db, redis = create_engine(get_api_settings()), _redis()
    try:
        out: dict[str, Any] = {
            "config_version": loaded.config.config_version,
            "config_sha256": loaded.sha256,
            "stream": settings.stream,
            "group": settings.consumer_group,
        }
        try:
            groups = await redis.xinfo_groups(settings.stream)
            out["groups"] = _plain(groups)
            out["dead_letter_length"] = await redis.xlen(settings.dead_letter_stream)
        except ResponseError:
            out["groups"] = []
        saved = await load_checkpoint(db, settings.consumer_name)
        out["checkpoint"] = (
            {
                "messages_committed": saved["messages_committed"],
                "stats": saved["state"].get("stats"),
                "open_partitions": len(saved["state"].get("partitions", {})),
            }
            if saved
            else None
        )
        _print(out)
        return 0
    except (RedisError, SQLAlchemyError, OSError) as exc:
        _print({"status": "dependency_unavailable", "error_type": type(exc).__name__})
        return 4
    finally:
        await redis.aclose()
        await db.dispose()


async def cmd_detach(args: argparse.Namespace, settings: DetectorSettings) -> int:
    if not args.confirm:
        _print({"status": "refused", "detail": "pass --confirm to delete the detection group"})
        return 2
    redis = _redis()
    try:
        removed = await redis.xgroup_destroy(settings.stream, settings.consumer_group)
        _print({"status": "detached", "group": settings.consumer_group, "removed": bool(removed)})
        return 0
    finally:
        await redis.aclose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agnobet-detect", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("run", help="run the detection worker (consumer group 'detectors')")
    p_run.add_argument("--until-idle", action="store_true")
    p_run.add_argument(
        "--discard-state",
        action="store_true",
        help="start empty when the checkpoint does not match the config",
    )
    p_rep = sub.add_parser("replay", help="re-evaluate persisted observations of analysis runs")
    p_rep.add_argument("--run", action="append", required=True, metavar="RUN_ID")
    p_rep.add_argument("--dry-run", action="store_true", help="evaluate without persisting")
    sub.add_parser("status", help="show group, checkpoint and dead-letter state")
    p_sc = sub.add_parser("scenario", help="write the deterministic lab scenario PCAP")
    p_sc.add_argument("--out")
    p_de = sub.add_parser("detach", help="delete the detection consumer group")
    p_de.add_argument("--confirm", action="store_true")
    args = parser.parse_args(argv)

    configure_logging(get_api_settings().log_level)
    try:
        settings = get_settings()
        if args.cmd == "scenario":
            out = (
                Path(args.out)
                if args.out
                else Path("data/fixtures/agnobet-detection-scenarios.pcap")
            )
            write_scenarios(out)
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
        if args.cmd == "status":
            return asyncio.run(cmd_status(settings))
        return asyncio.run(cmd_detach(args, settings))
    except ValueError as exc:
        _print({"status": "invalid", "detail": str(exc)[:500]})
        return 2
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
