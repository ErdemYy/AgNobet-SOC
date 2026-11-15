"""Scenario PCAP through the REAL Suricata 8.0.8 and Zeek 9.0.1 engines
(markers ``integration`` + ``engines``).

scenario PCAP -> analyze (real engines) -> Redis Streams -> persister group
(PostgreSQL) and detection group (worker) -> signals. The expected set below
was observed from the pinned engine images. If an image changes it must be
re-verified, never edited to make the test pass. The traffic is synthetic
(``lab_fixture``), so this validates the pipeline on engine-derived data, not
real-world detection efficacy.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from uuid import uuid4

import pytest
from redis.asyncio import Redis
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.config import Settings
from agnobet_api.db import create_engine
from agnobet_api.detection_models import DetectionCheckpoint, DetectionSignalRecord
from agnobet_api.telemetry_models import AnalysisRun
from agnobet_detector.config import DetectorSettings, load_config
from agnobet_detector.replay import replay_runs
from agnobet_detector.scenario import write_scenarios
from agnobet_detector.worker import DetectionWorker
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.pipeline import Classification, analyze_pcap
from agnobet_ingest.streams import StreamConsumer

pytestmark = [pytest.mark.integration, pytest.mark.engines]

EXPECTED = {
    ("port_scan.vertical", "10.30.0.66", "10.30.0.80", None, None, "T1046"),
    ("port_scan.horizontal", "10.30.0.66", None, 445, None, "T1046"),
    ("ssh_bruteforce.connection_burst", "10.30.0.44", "10.30.0.22", None, None, ""),
    ("beaconing.periodic", "10.30.0.55", "203.0.113.10", 8080, None, "T1071"),
    ("dns_tunneling.encoded_queries", "10.30.0.77", None, None, "tunnel-lab.test", "T1071.004"),
    ("dga.dga_like_burst", "10.30.0.88", None, None, None, "T1568.002"),
    ("outbound_transfer.unusual_upload", "10.30.0.99", "198.51.100.25", 9443, None, "T1048"),
}
NEGATIVE_HOSTS = {"10.30.0.20", "10.30.0.21", "10.30.0.56"}


@pytest.fixture
async def db() -> AsyncIterator[AsyncEngine]:
    engine = create_engine(Settings())
    yield engine
    await engine.dispose()


async def test_scenarios_through_real_engines(db: AsyncEngine, tmp_path: Path) -> None:
    tag = uuid4().hex[:10]
    redis = Redis.from_url(Settings().redis_url.get_secret_value())
    ingest = IngestSettings(
        _env_file=None,
        data_dir=tmp_path / "data",
        stream=f"agnobet:test:{tag}:events",
        consumer_group=f"persist-{tag}",
        dead_letter_stream=f"agnobet:test:{tag}:dlq",
    )
    det = DetectorSettings(
        _env_file=None,
        stream=ingest.stream,
        consumer_group=f"det-{tag}",
        consumer_name=f"detector-{tag}",
        dead_letter_stream=f"agnobet:test:{tag}:det-dlq",
        block_ms=20,
        run_status_poll_seconds=0.01,
    )
    run_id = None
    try:
        pcap = write_scenarios(tmp_path / "scenarios.pcap")
        outcome = await analyze_pcap(
            pcap, Classification.LAB_FIXTURE, settings=ingest, db=db, redis=redis
        )
        run_id = outcome.run_id
        assert outcome.status == "published", outcome.error_code
        assert outcome.engines["suricata"].exit_code == 0
        assert outcome.engines["zeek"].exit_code == 0
        persisted = await StreamConsumer(redis, db, ingest).run(until_idle=True)
        assert persisted.persisted == outcome.published
        assert persisted.dead_lettered == 0

        worker = DetectionWorker(redis, db, det, load_config())
        try:
            stats = await worker.run(until_idle=True)
        finally:
            await worker.close()
        assert stats.processed == outcome.published
        assert stats.dead_lettered == 0
        assert stats.runs_evaluated == 1
        assert worker.run_outcomes == {"run_persisted": 1}
        assert stats.late_recorded == 0

        async with AsyncSession(db) as s:
            rows = (
                await s.scalars(
                    select(DetectionSignalRecord).where(
                        DetectionSignalRecord.partition == f"run:{run_id}"
                    )
                )
            ).all()
        got = {
            (
                f"{r.detector_id}.{r.rule}",
                str(r.src_ip),
                str(r.dst_ip) if r.dst_ip is not None else None,
                r.dst_port,
                r.domain,
                ",".join(r.mitre_techniques),
            )
            for r in rows
        }
        assert got == EXPECTED
        assert not {str(r.src_ip) for r in rows} & NEGATIVE_HOSTS
        assert all(r.is_synthetic and r.origin == "lab_simulation" for r in rows)
        vertical = next(r for r in rows if r.rule == "vertical")
        assert vertical.evidence_count == 80  # 40 flows reported by both engines, merged

        replay = await replay_runs(db, load_config(), det, [run_id])
        assert (replay.signals, replay.inserted, replay.existing) == (7, 0, 7)
    finally:
        if run_id is not None:
            async with AsyncSession(db) as s, s.begin():
                await s.execute(
                    delete(DetectionSignalRecord).where(
                        DetectionSignalRecord.partition == f"run:{run_id}"
                    )
                )
                await s.execute(
                    delete(DetectionCheckpoint).where(
                        DetectionCheckpoint.consumer == det.consumer_name
                    )
                )
                await s.execute(delete(AnalysisRun).where(AnalysisRun.id == run_id))
        await redis.delete(ingest.stream, ingest.dead_letter_stream, det.dead_letter_stream)
        await redis.aclose()
