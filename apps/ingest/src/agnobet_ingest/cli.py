"""``agnobet-ingest`` command line.

    agnobet-ingest fixture [--out PATH]
    agnobet-ingest analyze PCAP --classification {lab_fixture,authorized_capture}
                           [--engine-mode {parallel,sequential}]
    agnobet-ingest consume [--until-idle] [--name NAME]
    agnobet-ingest pending

Exit codes: 0 ok, 2 input rejected, 3 analysis/engine failure, 4 dependency unavailable.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import hashlib
import json
import os
import signal
import sys
from pathlib import Path
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select, text

from agnobet_api.config import REPO_ROOT
from agnobet_api.config import get_worker_settings as get_settings
from agnobet_api.db import create_engine
from agnobet_api.log import configure_logging
from agnobet_api.telemetry_models import AnalysisRun
from agnobet_ingest.config import IngestSettings, get_ingest_settings
from agnobet_ingest.engines import EngineError
from agnobet_ingest.fixture import write_fixture
from agnobet_ingest.pcap import PcapRejected, validate_pcap
from agnobet_ingest.pipeline import RULESET_NAME, Classification, analyze_pcap
from agnobet_ingest.sequential import analyze_sequential
from agnobet_ingest.streams import StreamConsumer, ensure_group


def _plain(value: Any) -> Any:
    """Decode redis bytes recursively for JSON output."""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    if isinstance(value, dict):
        return {_plain(k): _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    return value


def _redis() -> Redis:
    s = get_settings()
    return Redis.from_url(
        s.redis_url.get_secret_value(),
        socket_connect_timeout=s.dependency_timeout_seconds,
        socket_timeout=max(s.dependency_timeout_seconds, 10.0),
    )


def _print(data: dict[str, Any]) -> None:
    print(json.dumps(data, indent=2, default=str))


def cmd_fixture(args: argparse.Namespace, settings: IngestSettings) -> int:
    out = (
        Path(args.out) if args.out else settings.data_dir / "fixtures" / "agnobet-lab-fixture.pcap"
    )
    write_fixture(out)
    _print({"path": str(out), "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
            "classification": "lab_fixture"})  # fmt: skip
    return 0


async def cmd_analyze(args: argparse.Namespace, settings: IngestSettings) -> int:
    db, redis = create_engine(get_settings()), _redis()
    try:
        path, classification = Path(args.pcap), Classification(args.classification)
        if args.reuse_existing:
            info = validate_pcap(path, max_bytes=settings.max_pcap_bytes)
            key = hashlib.sha256(f"pcap-reuse:{classification.value}:{info.sha256}".encode())
            lock_id = int.from_bytes(key.digest()[:8], "big", signed=True)
            async with db.begin() as connection:
                await connection.execute(
                    text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock_id}
                )
                prior = (
                    await connection.execute(
                        select(AnalysisRun.id, AnalysisRun.status)
                        .where(
                            AnalysisRun.pcap_sha256 == info.sha256,
                            AnalysisRun.classification == classification.value,
                            AnalysisRun.status.in_(("published", "persisted")),
                        )
                        .order_by(AnalysisRun.started_at.desc(), AnalysisRun.id.desc())
                        .limit(1)
                    )
                ).first()
                if validate_pcap(path, max_bytes=settings.max_pcap_bytes).sha256 != info.sha256:
                    _print({"status": "rejected", "code": "input_changed"})
                    return 2
                if prior is not None:
                    _print(
                        {
                            "status": "reused",
                            "run_id": str(prior.id),
                            "run_status": prior.status,
                            "pcap_sha256": info.sha256,
                            "classification": classification.value,
                        }
                    )
                    return 0
                outcome = await analyze_pcap(
                    path, classification, settings=settings, db=db, redis=redis
                )
        else:
            outcome = await analyze_pcap(
                path, classification, settings=settings, db=db, redis=redis
            )
    except PcapRejected as exc:
        _print({"status": "rejected", "code": exc.code, "reason": str(exc)})
        return 2
    except EngineError as exc:
        _print({"status": "failed", "code": exc.code})
        return 3
    finally:
        await redis.aclose()
        await db.dispose()
    manifest = json.loads((outcome.run_dir / "manifest.json").read_text(encoding="utf-8"))
    _print(manifest)
    if outcome.error_code == "redis_unavailable":
        return 4
    return 0 if outcome.status == "published" else 3


def cmd_analyze_sequential(args: argparse.Namespace) -> int:
    if any(key.upper().startswith(("AGNOBET_", "DOCKER_", "COMPOSE_")) for key in os.environ):
        _print({"status": "rejected", "code": "sequential_environment_override"})
        return 2
    try:
        outcome = analyze_sequential(
            Path(args.pcap),
            Classification(args.classification).origin,
            runs_dir=REPO_ROOT / "data" / "runs",
            ruleset=RULESET_NAME,
        )
    except PcapRejected as exc:
        _print({"status": "rejected", "code": exc.code})
        return 2
    except EngineError as exc:
        _print({"status": "failed", "code": exc.code})
        return 3
    _print({"status": "accepted", "run_id": outcome.scope.run_id, "manifest": outcome.manifest})
    return 0


async def cmd_consume(args: argparse.Namespace, settings: IngestSettings) -> int:
    db, redis = create_engine(get_settings()), _redis()
    stop = asyncio.Event()
    try:
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            # Windows has no loop signal handlers; Ctrl+C raises KeyboardInterrupt instead.
            with contextlib.suppress(NotImplementedError):
                loop.add_signal_handler(sig, stop.set)
        consumer = StreamConsumer(redis, db, settings, **({"name": args.name} if args.name else {}))
        stats = await consumer.run(until_idle=args.until_idle, stop=stop)
        _print({"consumer": consumer.name, **{k: getattr(stats, k) for k in stats.__slots__}})
        return 0
    finally:
        await redis.aclose()
        await db.dispose()


async def cmd_pending(settings: IngestSettings) -> int:
    redis = _redis()
    try:
        await ensure_group(redis, settings)
        groups = await redis.xinfo_groups(settings.stream)
        summary = await redis.xpending(settings.stream, settings.consumer_group)
        _print({
            "stream": settings.stream,
            "length": await redis.xlen(settings.stream),
            "groups": _plain(groups),
            "pending": _plain(summary),
            "dead_letter_stream": settings.dead_letter_stream,
            "dead_letter_length": await redis.xlen(settings.dead_letter_stream),
        })  # fmt: skip
        return 0
    except RedisError as exc:
        _print({"status": "redis_unavailable", "error_type": type(exc).__name__})
        return 4
    finally:
        await redis.aclose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agnobet-ingest",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_fix = sub.add_parser("fixture", help="write the deterministic synthetic lab PCAP")
    p_fix.add_argument("--out")
    p_an = sub.add_parser("analyze", help="analyse one explicitly selected PCAP/PCAPNG file")
    p_an.add_argument("pcap")
    p_an.add_argument("--classification", required=True, choices=[c.value for c in Classification])
    p_an.add_argument(
        "--engine-mode",
        choices=("parallel", "sequential"),
        default="parallel",
        help="Sequential is offline-only and requires a resource-governed adapter.",
    )
    p_an.add_argument(
        "--reuse-existing",
        action="store_true",
        help="Reuse a published or persisted run of the same PCAP and classification.",
    )
    p_con = sub.add_parser("consume", help="run the Redis Streams → PostgreSQL consumer")
    p_con.add_argument("--until-idle", action="store_true", help="exit when no work remains")
    p_con.add_argument("--name", help="stable consumer name (for restart recovery)")
    sub.add_parser("pending", help="inspect stream, consumer group and dead-letter state")
    args = parser.parse_args(argv)

    if args.cmd == "analyze" and args.engine_mode == "sequential":
        if args.reuse_existing:
            p_an.error("--reuse-existing requires --engine-mode parallel")
        return cmd_analyze_sequential(args)

    configure_logging(get_settings().log_level)
    settings = get_ingest_settings()
    if args.cmd == "fixture":
        return cmd_fixture(args, settings)
    if args.cmd == "analyze":
        return asyncio.run(cmd_analyze(args, settings))
    if args.cmd == "consume":
        return asyncio.run(cmd_consume(args, settings))
    return asyncio.run(cmd_pending(settings))


if __name__ == "__main__":
    sys.exit(main())
