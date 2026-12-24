"""Offline PCAP analysis run: validate → Suricata + Zeek → normalise → publish.

Run directory layout (``<data_dir>/runs/<run_id hex>/``)::

    input/capture.pcap     verified copy of the selected PCAP (mounted read-only)
    suricata/eve.json      genuine Suricata output (+ suricata.log, engine-console.txt)
    zeek/*.log             genuine Zeek JSON logs (+ engine-console.txt)
    manifest.json          versions, hashes, timings, counts, rejection codes
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import shutil
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.telemetry_models import AnalysisRun
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.engines import (
    Engine,
    EngineError,
    EngineResult,
    EngineStatus,
    engine_version,
    run_engine,
)
from agnobet_ingest.normalize import (
    NormalizationResult,
    NormalizeContext,
    normalize_suricata,
    normalize_zeek,
)
from agnobet_ingest.pcap import PcapInfo, validate_pcap
from agnobet_ingest.streams import BackpressureTimeout, publish_events
from agnobet_schema import Origin

RULESET_NAME = "agnobet-local-fixture-v1"
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


class Classification(StrEnum):
    LAB_FIXTURE = "lab_fixture"
    """Synthetic traffic generated in the lab (provenance origin lab_simulation)."""
    AUTHORIZED_CAPTURE = "authorized_capture"
    """A real capture the operator is authorised to analyse (origin pcap_replay)."""

    @property
    def origin(self) -> Origin:
        return Origin.LAB_SIMULATION if self is Classification.LAB_FIXTURE else Origin.PCAP_REPLAY


@dataclass(slots=True)
class RunOutcome:
    run_id: UUID
    status: str
    run_dir: Path
    pcap: PcapInfo
    engines: dict[str, EngineResult]
    normalization: dict[str, NormalizationResult]
    published: int
    error_code: str | None
    timings: dict[str, float]


def safe_display_name(path: Path) -> str:
    name = _SAFE_NAME.sub("_", path.name).strip("._") or "capture.pcap"
    return name[:128]


def ruleset_id(settings: IngestSettings) -> str:
    rules = settings.sensors_dir / "suricata" / "rules" / "agnobet-fixture.rules"
    digest = hashlib.sha256(rules.read_bytes()).hexdigest()[:12]
    return f"{RULESET_NAME}@sha256:{digest}"


async def _update_run(engine: AsyncEngine, run_id: UUID, **values: Any) -> None:
    async with AsyncSession(engine) as session, session.begin():
        await session.execute(update(AnalysisRun).where(AnalysisRun.id == run_id).values(**values))


def _norm_summary(result: NormalizationResult) -> dict[str, Any]:
    codes: dict[str, int] = {}
    for r in result.rejections:
        codes[r.code] = codes.get(r.code, 0) + 1
    return {
        "records": result.records,
        "normalized": len(result.events),
        "duplicates": result.duplicates,
        "skipped": dict(result.skipped),
        "rejected": codes,
        "source_gaps": dict(result.source_gaps),
    }


async def analyze_pcap(
    pcap_path: Path,
    classification: Classification,
    *,
    settings: IngestSettings,
    db: AsyncEngine,
    redis: Redis,
) -> RunOutcome:
    """Analyse one explicitly selected PCAP. Raises ``PcapRejected`` before
    creating a run if the input is unacceptable."""
    timings: dict[str, float] = {}
    t0 = asyncio.get_running_loop().time()
    info = validate_pcap(pcap_path, max_bytes=settings.max_pcap_bytes)

    run_id = uuid4()
    run_dir = settings.runs_dir / run_id.hex
    (run_dir / "input").mkdir(parents=True)
    target = run_dir / "input" / "capture.pcap"
    shutil.copyfile(info.path, target)
    if hashlib.sha256(target.read_bytes()).hexdigest() != info.sha256:
        raise RuntimeError("input changed while being copied")

    started = datetime.now(UTC)
    ruleset = ruleset_id(settings)
    async with AsyncSession(db) as session, session.begin():
        session.add(
            AnalysisRun(
                id=run_id,
                status="running",
                classification=classification.value,
                origin=classification.origin.value,
                pcap_name=safe_display_name(pcap_path),
                pcap_sha256=info.sha256,
                pcap_size_bytes=info.size_bytes,
                pcap_format=info.format.value,
                packet_count=info.packet_count,
                started_at=started,
                ruleset=ruleset,
                engine_records={},
                normalization={},
            )
        )

    engines: dict[str, EngineResult] = {}
    normalization: dict[str, NormalizationResult] = {}
    published = 0
    error: str | None = None

    try:
        versions = await asyncio.gather(
            asyncio.to_thread(engine_version, settings, Engine.SURICATA),
            asyncio.to_thread(engine_version, settings, Engine.ZEEK),
        )
    except EngineError as exc:
        await _update_run(db, run_id, status="failed", error_code=exc.code)
        raise

    t1 = asyncio.get_running_loop().time()
    results = await asyncio.gather(
        asyncio.to_thread(run_engine, settings, Engine.SURICATA, run_dir, run_id.hex, versions[0]),
        asyncio.to_thread(run_engine, settings, Engine.ZEEK, run_dir, run_id.hex, versions[1]),
    )
    timings["engines_s"] = round(asyncio.get_running_loop().time() - t1, 3)
    for r in results:
        engines[r.engine.value] = r
    failed = [r for r in results if r.status is not EngineStatus.SUCCEEDED]
    if failed:
        error = failed[0].error_code or "engine_failed"

    analyzed = datetime.now(UTC)
    if error is None:
        t2 = asyncio.get_running_loop().time()
        sur, zk = engines["suricata"], engines["zeek"]
        normalization["suricata"] = normalize_suricata(
            sur.output_dir / "eve.json",
            NormalizeContext(
                run_id,
                info.sha256,
                classification.origin,
                analyzed,
                sur.version or "unknown",
                ruleset,
            ),
        )
        normalization["zeek"] = normalize_zeek(
            zk.output_dir,
            NormalizeContext(
                run_id, info.sha256, classification.origin, analyzed, zk.version or "unknown"
            ),
            zk.log_files,
        )
        timings["normalize_s"] = round(asyncio.get_running_loop().time() - t2, 3)

    events = [e for n in normalization.values() for e in n.events]
    await _update_run(
        db,
        run_id,
        status="failed" if error else "running",
        error_code=error,
        analyzed_at=analyzed,
        suricata_version=engines["suricata"].version,
        zeek_version=engines["zeek"].version,
        suricata_status=engines["suricata"].status.value,
        zeek_status=engines["zeek"].status.value,
        suricata_exit_code=engines["suricata"].exit_code,
        zeek_exit_code=engines["zeek"].exit_code,
        engine_records={k: v.log_files for k, v in engines.items()},
        normalization={k: _norm_summary(v) for k, v in normalization.items()},
        expected_events=len(events),
    )

    if error is None:
        t3 = asyncio.get_running_loop().time()
        try:
            published = await publish_events(redis, settings, events)
            await _update_run(
                db, run_id, status="published", published_events=published,
                published_at=datetime.now(UTC),
            )  # fmt: skip
        except (RedisError, OSError, BackpressureTimeout) as exc:
            error = (
                "backpressure_timeout"
                if isinstance(exc, BackpressureTimeout)
                else "redis_unavailable"
            )
            await _update_run(db, run_id, status="failed", error_code=error)
        timings["publish_s"] = round(asyncio.get_running_loop().time() - t3, 3)

    timings["total_s"] = round(asyncio.get_running_loop().time() - t0, 3)
    status = "failed" if error else "published"
    manifest = {
        "run_id": str(run_id),
        "status": status,
        "error_code": error,
        "classification": classification.value,
        "origin": classification.origin.value,
        "pcap": {
            "display_name": safe_display_name(pcap_path),
            "sha256": info.sha256,
            "size_bytes": info.size_bytes,
            "format": info.format.value,
            "packet_count": info.packet_count,
        },
        "started_at": started.isoformat(),
        "analyzed_at": analyzed.isoformat(),
        "ruleset": ruleset,
        "engines": {
            k: {
                "version": v.version,
                "status": v.status.value,
                "exit_code": v.exit_code,
                "duration_s": v.duration_seconds,
                "log_files": v.log_files,
                "error_code": v.error_code,
            }
            for k, v in engines.items()
        },
        "normalization": {k: _norm_summary(v) for k, v in normalization.items()},
        "published_events": published,
        "timings": timings,
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return RunOutcome(
        run_id, status, run_dir, info, engines, normalization, published, error, timings
    )
