"""Correlation and incident-API benchmark on synthetic lab data (Phase 2C).

    uv run python scripts/bench_correlation.py [--hosts 2000] [--noise 8000] [--repeat 300]

Creates a throw-away PostgreSQL database (dropped afterwards), so the
developer's data is never touched. Measures on THIS machine with SYNTHETIC
data only — not a production capacity claim:

* correlation throughput (signals/s) and per-signal processing time (p50/p95);
* signal-commit → incident delay with an idle, polling worker;
* incident API latency (list, summary, detail, timeline, evidence) for a large
  incident (``--repeat`` signals) and a populated table;
* replay of an already-correlated capture (duplicates only) and its cost;
* peak traced Python memory of the worker during the bulk run.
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
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from agnobet_api.auth import hash_password
from agnobet_api.auth_models import User
from agnobet_api.config import Settings
from agnobet_api.incident_models import IncidentRecord
from agnobet_api.main import create_app
from agnobet_correlator.config import CorrelatorSettings, load_config
from agnobet_correlator.labdata import LabRun, persist
from agnobet_correlator.worker import CorrelationWorker

REPO = Path(__file__).resolve().parents[1]


def pct(values: list[float], q: float) -> float:
    s = sorted(values)
    return round(s[min(len(s) - 1, int(q * len(s)))], 2)


def build(hosts: int, noise: int, repeat: int, tag: str) -> LabRun:
    run = LabRun(f"bench-{tag}")
    for h in range(hosts):  # one correlatable scan → SSH pair per host
        a, b = divmod(h, 250)
        src, dst = f"10.{60 + a // 250}.{a % 250}.{b + 1}", f"10.99.{a % 250}.{b + 1}"
        t = (h % 50) * 4000.0
        run.signal("port_scan", "vertical", src, start=t, dst=dst, window=60)
        run.signal(
            "ssh_bruteforce",
            "connection_burst",
            src,
            start=t + 120,
            end=t + 240,
            dst=dst,
            severity="low",
            confidence=0.27,
        )
    for n in range(noise):  # unrelated signals on other hosts
        a, b = divmod(n, 250)
        run.signal(
            "beaconing",
            "periodic",
            f"10.{120 + a // 250}.{a % 250}.{b + 1}",
            start=(n % 97) * 3600.0,
            end=(n % 97) * 3600.0 + 600,
            dst="203.0.113.9",
            dport=8080,
            window=3600,
            severity="low",
        )
    run.signal("port_scan", "vertical", "10.250.0.66", start=0, dst="10.250.0.80", window=60)
    for i in range(repeat):  # one large incident: repeated SSH windows to one target
        run.signal(
            "ssh_bruteforce",
            "connection_burst",
            "10.250.0.66",
            start=120 + i * 300,
            end=200 + i * 300,
            dst="10.250.0.80",
            severity="low",
            confidence=0.27,
        )
    return run


async def correlate(db: AsyncEngine, timings: list[float] | None = None) -> dict[str, Any]:
    w = CorrelationWorker(db, CorrelatorSettings(_env_file=None, batch_size=500), load_config())
    if timings is not None:
        inner = w._one

        async def timed(row: Any, *, replay: bool = False) -> Any:
            t0 = time.perf_counter()
            out = await inner(row, replay=replay)
            timings.append((time.perf_counter() - t0) * 1000)
            return out

        w._one = timed  # type: ignore[method-assign]
    try:
        return (await w.run(until_idle=True)).dump()
    finally:
        await w.close()


async def delay(db: AsyncEngine, samples: int) -> list[float]:
    """Insert a correlatable pair while a live worker polls; time until the incident exists."""
    settings = CorrelatorSettings(_env_file=None, poll_seconds=0.5)
    w = CorrelationWorker(db, settings, load_config())
    stop = asyncio.Event()
    task = asyncio.create_task(w.run(stop=stop))
    out: list[float] = []
    try:
        for i in range(samples):
            run = LabRun(f"delay-{uuid4().hex[:8]}")
            run.signal(
                "port_scan", "vertical", f"10.251.0.{i + 1}", start=0, dst="10.251.1.1", window=60
            )
            run.signal(
                "ssh_bruteforce",
                "connection_burst",
                f"10.251.0.{i + 1}",
                start=120,
                end=200,
                dst="10.251.1.1",
            )
            t0 = time.perf_counter()
            await persist(db, run)
            scope = f"lab:pcap:{run.pcap_sha256}"
            while True:
                async with db.connect() as c:
                    n = await c.scalar(
                        select(func.count())
                        .select_from(IncidentRecord)
                        .where(IncidentRecord.scope_domain == scope)
                    )
                if n:
                    break
                await asyncio.sleep(0.01)
            out.append((time.perf_counter() - t0) * 1000)
    finally:
        stop.set()
        await task
        await w.close()
    return out


async def api(url: str, big: str) -> dict[str, Any]:
    s = Settings().model_copy(
        update={
            "env": "test",
            "database_url": SecretStr(url),
            "cors_origins": ("http://127.0.0.1:3000",),
        }
    )
    app = create_app(s)
    out: dict[str, Any] = {}
    async with app.router.lifespan_context(app):
        name, pw, now = f"bench-{uuid4().hex[:6]}", "Pw-" + uuid4().hex, datetime.now(UTC)
        async with AsyncSession(app.state.engine) as ses, ses.begin():
            ses.add(
                User(
                    id=uuid4(),
                    username=name,
                    display_name=name,
                    role="admin",
                    password_hash=hash_password(pw),
                    is_active=True,
                    created_at=now,
                    updated_at=now,
                    password_changed_at=now,
                )
            )
        async with AsyncClient(
            transport=ASGITransport(app=app, client=("127.0.0.1", 5)),
            base_url="https://127.0.0.1",
            headers={"Origin": "http://127.0.0.1:3000"},
        ) as c:
            login = await c.post("/api/v1/auth/login", json={"username": name, "password": pw})
            if login.status_code != 200:
                raise RuntimeError("benchmark login failed")
            paths = {
                "list_25": "/api/v1/incidents?limit=25",
                "list_100_by_score": "/api/v1/incidents?limit=100&sort=risk_score",
                "list_filtered": "/api/v1/incidents?status=new&rule=recon_to_ssh&limit=25",
                "summary": "/api/v1/incidents/summary",
                "detail_big": f"/api/v1/incidents/{big}",
                "timeline_big": f"/api/v1/incidents/{big}/timeline",
                "evidence_big": f"/api/v1/incidents/{big}/evidence",
            }
            for key, path in paths.items():
                times = []
                for _ in range(15):
                    t0 = time.perf_counter()
                    r = await c.get(path)
                    times.append((time.perf_counter() - t0) * 1000)
                    if r.status_code != 200:
                        raise RuntimeError(f"{path} answered {r.status_code}")
                out[key] = {
                    "p50_ms": pct(times, 0.5),
                    "p95_ms": pct(times, 0.95),
                    "bytes": len(r.content),
                }
    return out


async def main(args: argparse.Namespace) -> dict[str, Any]:
    live = Settings().database_url.get_secret_value()
    name = f"agnobet_bench_{uuid4().hex[:8]}"
    url = urlunsplit(urlsplit(live)._replace(path=f"/{name}"))
    admin = create_async_engine(live, isolation_level="AUTOCOMMIT")
    async with admin.connect() as c:
        await c.execute(text(f'CREATE DATABASE "{name}"'))
    report: dict[str, Any] = {"hosts": args.hosts, "noise": args.noise, "repeat": args.repeat}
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
        )  # fixed argv (S603 not applicable: no user input)
        db = create_async_engine(url, pool_size=10)
        run = build(args.hosts, args.noise, args.repeat, uuid4().hex[:8])
        t0 = time.perf_counter()
        await persist(db, run)
        report["seed"] = {
            "signals": len(run.signals),
            "seconds": round(time.perf_counter() - t0, 2),
        }

        timings: list[float] = []
        tracemalloc.start()
        t0 = time.perf_counter()
        stats = await correlate(db, timings)
        elapsed = time.perf_counter() - t0
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        async with db.connect() as c:
            incidents = await c.scalar(select(func.count()).select_from(IncidentRecord))
            big = await c.scalar(
                select(IncidentRecord.id).order_by(IncidentRecord.signal_count.desc()).limit(1)
            )
            big_n = await c.scalar(select(func.max(IncidentRecord.signal_count)))
        report["correlation"] = {
            "signals": stats["processed"],
            "seconds": round(elapsed, 2),
            "signals_per_s": round(stats["processed"] / elapsed, 1),
            "per_signal_ms_p50": pct(timings, 0.5),
            "per_signal_ms_p95": pct(timings, 0.95),
            "per_signal_ms_max": round(max(timings), 2),
            "per_signal_ms_p50_first_decile": pct(timings[: len(timings) // 10], 0.5),
            "per_signal_ms_p50_last_decile": pct(timings[-(len(timings) // 10) :], 0.5),
            "outcomes": stats["outcomes"],
            "incidents": incidents,
            "largest_incident_signals": big_n,
            "peak_traced_mib": round(peak / 2**20, 1),
        }

        replayed = run.replayed(f"bench-replay-{uuid4().hex[:6]}")
        replayed.signals = replayed.signals[: 2 * min(args.hosts, 1000)]
        await persist(db, replayed)
        t0 = time.perf_counter()
        rstats = await correlate(db)
        async with db.connect() as c:
            after = await c.scalar(select(func.count()).select_from(IncidentRecord))
        report["replay_same_pcap"] = {
            "signals": rstats["processed"],
            "seconds": round(time.perf_counter() - t0, 2),
            "outcomes": rstats["outcomes"],
            "new_incidents": int(after or 0) - int(incidents or 0),
        }
        d = await delay(db, args.delay_samples)
        report["commit_to_incident_ms"] = {
            "p50": pct(d, 0.5),
            "p95": pct(d, 0.95),
            "max": round(max(d), 1),
            "poll_seconds": 0.5,
        }
        report["api"] = await api(url, str(big))
        await db.dispose()
    finally:
        async with admin.connect() as c:
            await c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        await admin.dispose()
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hosts", type=int, default=2000)
    p.add_argument("--noise", type=int, default=8000)
    p.add_argument("--repeat", type=int, default=300)
    p.add_argument("--delay-samples", type=int, default=10)
    print(json.dumps(asyncio.run(main(p.parse_args())), indent=2, default=str))
