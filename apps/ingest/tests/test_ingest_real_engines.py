"""End-to-end with the REAL Suricata and Zeek containers (marker ``engines``).

fixture PCAP -> validation -> Suricata + Zeek (docker, --network none) ->
normalisation -> Redis Streams -> consumer -> PostgreSQL. Counts asserted here
were observed from the pinned engine images; if an image changes they must be
re-verified, never edited to make the test pass.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter

import pytest
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.telemetry_models import AnalysisRun, NetworkObservation
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.engines import Engine, engine_version
from agnobet_ingest.fixture import write_fixture
from agnobet_ingest.pipeline import Classification, analyze_pcap
from agnobet_ingest.streams import StreamConsumer

from .conftest import RunFactory

pytestmark = [pytest.mark.integration, pytest.mark.engines]


def test_pinned_engine_versions(ingest_settings: IngestSettings) -> None:
    assert engine_version(ingest_settings, Engine.SURICATA) == "8.0.8"
    assert engine_version(ingest_settings, Engine.ZEEK) == "9.0.1"


async def test_fixture_through_real_engines(
    db: AsyncEngine, redis: Redis, ingest_settings: IngestSettings, runs: RunFactory
) -> None:
    pcap = write_fixture(ingest_settings.data_dir / "fixtures" / "lab.pcap")
    outcome = await analyze_pcap(
        pcap, Classification.LAB_FIXTURE, settings=ingest_settings, db=db, redis=redis
    )
    runs.ids.append(outcome.run_id)
    assert outcome.status == "published", outcome.error_code

    sur, zeek = outcome.engines["suricata"], outcome.engines["zeek"]
    assert (sur.version, sur.exit_code, zeek.version, zeek.exit_code) == ("8.0.8", 0, "9.0.1", 0)
    assert sur.log_files == {"eve.json": 13}
    assert zeek.log_files == {
        "conn.log": 6, "dns.log": 2, "files.log": 1, "http.log": 1,
        "packet_filter.log": 1, "ssh.log": 1, "ssl.log": 1,
    }  # fmt: skip

    eve = [json.loads(line) for line in (sur.output_dir / "eve.json").read_text().splitlines()]
    assert Counter(r["event_type"] for r in eve) == {
        "flow": 6, "dns": 4, "alert": 1, "http": 1, "ssh": 1,
    }  # fmt: skip
    [alert] = [r for r in eve if r["event_type"] == "alert"]
    assert alert["alert"]["signature_id"] == 9000001  # genuinely triggered by the canary URI
    assert alert["http"]["url"] == "/agnobet-fixture-canary"

    assert len(outcome.normalization["suricata"].events) == 13
    assert len(outcome.normalization["zeek"].events) == 11
    assert outcome.published == 24

    stats = await StreamConsumer(redis, db, ingest_settings).run(until_idle=True)
    assert stats.persisted == 24
    assert stats.dead_lettered == 0

    async with AsyncSession(db) as s:
        run = await s.get(AnalysisRun, outcome.run_id)
        rows = (
            await s.scalars(
                select(NetworkObservation).where(NetworkObservation.run_id == outcome.run_id)
            )
        ).all()
    assert run is not None
    assert run.status == "persisted"
    assert run.pcap_sha256 == hashlib.sha256(pcap.read_bytes()).hexdigest()
    assert len(rows) == 24
    # Real engines processed SYNTHETIC traffic: it must stay labelled synthetic.
    assert {(r.origin, r.is_synthetic) for r in rows} == {("lab_simulation", True)}
    for r in rows:
        raw = (outcome.run_dir / r.engine / r.log_file).read_bytes().splitlines()[r.line_number - 1]
        assert hashlib.sha256(raw).hexdigest() == r.record_sha256

    manifest = json.loads((outcome.run_dir / "manifest.json").read_text())
    assert manifest["origin"] == "lab_simulation"
    assert manifest["published_events"] == 24


async def test_rejected_input_creates_no_run(
    db: AsyncEngine, redis: Redis, ingest_settings: IngestSettings
) -> None:
    from agnobet_ingest.pcap import PcapRejected

    bad = ingest_settings.data_dir / "bad.pcap"
    bad.parent.mkdir(parents=True)
    bad.write_bytes(b"not a capture at all")
    with pytest.raises(PcapRejected):
        await analyze_pcap(
            bad, Classification.LAB_FIXTURE, settings=ingest_settings, db=db, redis=redis
        )
    assert not (ingest_settings.data_dir / "runs").exists()
