"""Threat-intel benchmark on synthetic data (Phase 3A).

    uv run python scripts/bench_intel.py [--indicators 200000] [--observations 200000]

Throw-away PostgreSQL database (dropped afterwards). Measures, on THIS
machine with SYNTHETIC data only (not a production claim):

* adapter parse throughput and peak traced memory for a large feed;
* atomic refresh (upsert) duration, and an idempotent re-ingestion;
* matching throughput over persisted observations (first pass, replay);
* single exact-match lookup latency (indexed).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from agnobet_api.config import Settings
from agnobet_correlator.labdata import LabRun, persist
from agnobet_intel import store
from agnobet_intel.adapters import parse_threatfox
from agnobet_intel.config import IntelSettings, parse_config
from agnobet_intel.worker import IntelWorker

REPO = Path(__file__).resolve().parents[1]
CONFIG = b"""config_version = "bench-1"
[[providers]]
id = "bench-tf"
kind = "threatfox"
name = "bench"
url = "https://threatfox-api.abuse.ch/api/v1/"
"""


def ip(i: int) -> str:
    return f"11.{(i >> 16) & 255}.{(i >> 8) & 255}.{i & 255}"


def feed(n: int) -> bytes:
    data = []
    for i in range(n):
        if i % 4 == 0:
            ioc, kind = f"bench{i}.example-intel.net", "domain"
        else:
            ioc, kind = f"{ip(i)}:443", "ip:port"
        data.append(
            {
                "id": str(i),
                "ioc": ioc,
                "ioc_type": kind,
                "threat_type": "botnet_cc",
                "confidence_level": 50,
                "first_seen": "2026-11-01 00:00:00 UTC",
            }
        )
    return json.dumps({"query_status": "ok", "data": data}).encode()


async def main(args: argparse.Namespace) -> dict[str, Any]:
    live = Settings().database_url.get_secret_value()
    name = f"agnobet_benchintel_{uuid4().hex[:8]}"
    url = urlunsplit(urlsplit(live)._replace(path=f"/{name}"))
    admin = create_async_engine(live, isolation_level="AUTOCOMMIT")
    async with admin.connect() as c:
        await c.execute(text(f'CREATE DATABASE "{name}"'))
    report: dict[str, Any] = {"indicators": args.indicators, "observations": args.observations}
    try:
        await asyncio.to_thread(
            subprocess.run,
            [
                sys.executable,
                "-m",
                "alembic",
                "-c",
                str(REPO / "apps/api/alembic.ini"),
                "upgrade",
                "head",
            ],
            env={**os.environ, "AGNOBET_DATABASE_URL": url},
            check=True,
            capture_output=True,
        )
        db = create_async_engine(url, pool_size=5)
        loaded = parse_config(CONFIG)
        settings = IntelSettings(
            _env_file=None, abusech_auth_key=SecretStr("bench"), max_records=10_000_000
        )
        raw = feed(args.indicators)
        tracemalloc.start()
        t0 = time.perf_counter()
        parsed = parse_threatfox(raw, max_records=settings.max_records)
        t_parse = time.perf_counter() - t0
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        report["parse"] = {
            "bytes": len(raw),
            "seconds": round(t_parse, 2),
            "records_per_s": round(args.indicators / t_parse),
            "peak_traced_mib": round(peak / 2**20, 1),
            "accepted": len(parsed.candidates),
        }

        async def refresh() -> tuple[float, dict[str, int]]:
            async with db.begin() as conn:
                await store.sync_providers(conn, loaded, settings)
                rid = await store.queue_refresh(conn, "bench-tf", "cli", None)
            t = time.perf_counter()
            async with db.begin() as conn:
                counts = await store.apply_refresh(
                    conn,
                    rid,
                    "bench-tf",
                    parsed,
                    http_status=200,
                    response_bytes=len(raw),
                    content_sha256="0" * 64,
                    etag=None,
                    last_modified=None,
                )
            return time.perf_counter() - t, counts

        t1, c1 = await refresh()
        t2, c2 = await refresh()
        report["refresh"] = {
            "first_seconds": round(t1, 2),
            "first_created": c1["created"],
            "indicators_per_s": round(args.indicators / t1),
            "reingest_seconds": round(t2, 2),
            "reingest_created": c2["created"],
        }

        run = LabRun(f"bench-intel-{uuid4().hex[:6]}")
        for i in range(args.observations):
            listed = i % 100 == 0  # 1 % of observations contact a listed address
            run.observation(
                f"10.{(i >> 16) & 255}.{(i >> 8) & 255}.{i & 255}",
                ip(i * 4 + 1) if listed else f"12.{(i >> 8) & 255}.{i & 255}.1",
                at=i * 0.01,
                dport=443,
            )
        t = time.perf_counter()
        await persist(db, run)
        report["seed_observations_seconds"] = round(time.perf_counter() - t, 1)

        w = IntelWorker(db, settings, loaded)
        await w.acquire()
        try:
            t = time.perf_counter()
            first = await w.match()
            t_first = time.perf_counter() - t
            t = time.perf_counter()
            again = await w.match(full=True)
            t_again = time.perf_counter() - t
        finally:
            await w.close()
        report["match"] = {
            "first_seconds": round(t_first, 2),
            "observations_per_s": round(args.observations / t_first),
            "matches": first.match["inserted"],
            "signals": first.signals_inserted,
            "full_replay_seconds": round(t_again, 2),
            "replay_inserted": again.match["inserted"],
            "replay_signals": again.signals_inserted,
        }
        lat = []
        async with db.connect() as c:
            for i in range(200):
                t = time.perf_counter()
                await c.execute(
                    text("SELECT id FROM intel_indicators WHERE type = 'ipv4' AND value_inet = :v"),
                    {"v": ip(i * 4 + 1)},
                )
                lat.append((time.perf_counter() - t) * 1000)
        lat.sort()
        report["exact_lookup_ms"] = {"p50": round(lat[100], 3), "p95": round(lat[190], 3)}
        await db.dispose()
    finally:
        async with admin.connect() as c:
            await c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        await admin.dispose()
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--indicators", type=int, default=200_000)
    ap.add_argument("--observations", type=int, default=200_000)
    print(json.dumps(asyncio.run(main(ap.parse_args())), indent=2))
