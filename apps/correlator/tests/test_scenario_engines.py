"""Phase 2C lab scenario through the REAL pipeline (markers ``integration`` +
``engines``):

PCAP → real Suricata 8.0.8 / Zeek 9.0.1 → normalized NetworkEvents → Redis
Streams → persister (PostgreSQL) and detection worker → DetectionSignals →
correlation worker → incidents → authenticated incident API.

Runs in the session's scratch database (never the developer's). The expected
incidents were derived from the scenario design (``scenario.py``) and observed
with the pinned engine images; if an image changes they must be re-verified,
never edited to make the test pass. Traffic is synthetic (``lab_fixture``):
this validates correlation on engine-derived data, not real-world efficacy.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.auth import hash_password
from agnobet_api.auth_models import User
from agnobet_api.config import Settings
from agnobet_api.detection_models import DetectionSignalRecord as Sig
from agnobet_api.incident_models import CorrelationProcessed, IncidentRecord, IncidentSignal
from agnobet_api.main import create_app
from agnobet_correlator.config import CorrelatorSettings, load_config
from agnobet_correlator.scenario import write_scenario
from agnobet_correlator.worker import CorrelationWorker
from agnobet_detector.config import DetectorSettings
from agnobet_detector.config import load_config as load_detector_config
from agnobet_detector.worker import DetectionWorker
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.pipeline import Classification, analyze_pcap
from agnobet_ingest.streams import StreamConsumer

pytestmark = [pytest.mark.integration, pytest.mark.engines]

EXPECTED = {
    (
        "recon_to_ssh",
        "10.40.0.66",
        frozenset({"port_scan.vertical", "ssh_bruteforce.connection_burst", "beaconing.periodic"}),
        frozenset({"recon_to_ssh", "ssh_to_beacon", "repeated_activity"}),
        4,
    ),
    (
        "dns_tunnel_to_outbound",
        "10.40.0.77",
        frozenset({"dns_tunneling.encoded_queries", "outbound_transfer.unusual_upload"}),
        frozenset({"dns_tunnel_to_outbound"}),
        2,
    ),
    (
        "dga_to_beacon",
        "10.40.0.88",
        frozenset({"dga.dga_like_burst", "beaconing.periodic"}),
        frozenset({"dga_to_beacon"}),
        2,
    ),
}
# Hosts of the negative sequences: they produce signals, never an incident.
NEGATIVE = {"10.40.0.89", "10.40.0.31", "10.40.0.32", "198.51.100.77", "10.40.0.45", "10.40.0.20"}


async def _pipeline(db: AsyncEngine, redis: Redis, pcap: Path, tmp: Path, tag: str) -> Any:
    ingest = IngestSettings(
        _env_file=None,
        data_dir=tmp / f"data-{tag}",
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
    try:
        outcome = await analyze_pcap(
            pcap, Classification.LAB_FIXTURE, settings=ingest, db=db, redis=redis
        )
        assert outcome.status == "published", outcome.error_code
        persisted = await StreamConsumer(redis, db, ingest).run(until_idle=True)
        assert persisted.dead_lettered == 0
        worker = DetectionWorker(redis, db, det, load_detector_config())
        try:
            await worker.run(until_idle=True)
        finally:
            await worker.close()
    finally:
        await redis.delete(ingest.stream, ingest.dead_letter_stream, det.dead_letter_stream)
    return outcome


async def _correlate(db: AsyncEngine) -> dict[str, int]:
    w = CorrelationWorker(db, CorrelatorSettings(_env_file=None), load_config())
    try:
        stats = await w.run(until_idle=True)
    finally:
        await w.close()
    return dict(stats.outcomes)


async def _incidents(db: AsyncEngine) -> list[tuple[IncidentRecord, list[str]]]:
    async with AsyncSession(db) as s:
        rows = (
            await s.scalars(
                select(IncidentRecord).where(IncidentRecord.scope_domain.like("lab:pcap:%"))
            )
        ).all()
        out = []
        for r in rows:
            sigs = (
                await s.execute(
                    select(IncidentSignal.role).where(IncidentSignal.incident_id == r.id)
                )
            ).all()
            out.append((r, [x[0] for x in sigs]))
    return out


async def test_scenario_correlates_through_real_engines(
    db: AsyncEngine, scratch_url: str, tmp_path: Path
) -> None:
    redis = Redis.from_url(Settings().redis_url.get_secret_value())
    try:
        pcap = write_scenario(tmp_path / "correlation.pcap")
        await _pipeline(db, redis, pcap, tmp_path, uuid4().hex[:10])
        outcomes = await _correlate(db)
        assert outcomes.get("created") == 3

        found = await _incidents(db)
        scope = {r.scope_domain for r, _ in found}
        assert len(scope) == 1  # one capture, one observation domain
        got = set()
        for r, _ in found:
            async with AsyncSession(db) as s:
                rules = {
                    f"{d}.{ru}"
                    for d, ru in (
                        await s.execute(
                            select(Sig.detector_id, Sig.rule)
                            .join(IncidentSignal, IncidentSignal.signal_id == Sig.id)
                            .where(IncidentSignal.incident_id == r.id)
                        )
                    ).all()
                }
            got.add(
                (r.rule_id, str(r.anchor_ip), frozenset(rules), frozenset(r.rules), r.signal_count)
            )
            assert r.is_synthetic
            assert r.origin == "lab_simulation"
            assert r.status == "new"
            assert "not a confirmed compromise" in r.summary_en
        assert got == EXPECTED
        anchors = {str(r.anchor_ip) for r, _ in found}
        assert not anchors & NEGATIVE

        # Shared evidence: the first SSH burst contains the scan's port-22 handshake,
        # so it is not counted as fully independent.
        p1 = next(r for r, _ in found if r.rule_id == "recon_to_ssh")
        partial = [s for s in p1.score_breakdown["signals"] if 0 < s["independence"] < 1]
        assert partial, p1.score_breakdown["signals"]

        # The incident API serves exactly what was persisted (admin session).
        settings = Settings().model_copy(
            update={
                "env": "test",
                "database_url": SecretStr(scratch_url),
                "cors_origins": ("http://127.0.0.1:3000",),
                "session_cookie_secure": True,
            }
        )
        app = create_app(settings)
        name, pw = f"admin-{uuid4().hex[:8]}", "Pw-" + uuid4().hex
        async with app.router.lifespan_context(app):
            now = datetime.now(UTC)
            async with AsyncSession(app.state.engine) as s, s.begin():
                s.add(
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
                transport=ASGITransport(app=app, client=("127.0.0.1", 50000)),
                base_url="https://127.0.0.1",
                headers={"Origin": "http://127.0.0.1:3000"},
            ) as c:
                login = await c.post("/api/v1/auth/login", json={"username": name, "password": pw})
                assert login.status_code == 200
                page = (
                    await c.get(
                        "/api/v1/incidents", params={"origin": "lab_simulation", "limit": 100}
                    )
                ).json()
                api_ids = {i["id"] for i in page["items"]}
                assert {str(r.id) for r, _ in found} <= api_ids
                d = (await c.get(f"/api/v1/incidents/{p1.id}")).json()
                assert d["signal_count"] == 4
                ev = (await c.get(f"/api/v1/incidents/{p1.id}/evidence")).json()
                assert ev["runs"][0]["pcap_sha256"] == hashlib.sha256(pcap.read_bytes()).hexdigest()
                assert all(s["observations"] for s in ev["signals"])
                engines = {o["engine"] for s in ev["signals"] for o in s["observations"]}
                assert engines == {"suricata", "zeek"}

        # Same PCAP analyzed again: new run, same behavior → duplicates only.
        before = {r.id: (r.risk_score, r.signal_count, r.version) for r, _ in found}
        await _pipeline(db, redis, pcap, tmp_path, uuid4().hex[:10])
        again = await _correlate(db)
        assert set(again) == {"duplicate"}, again
        after = await _incidents(db)
        assert {r.id: (r.risk_score, r.signal_count, r.version) for r, _ in after} == before
        async with AsyncSession(db) as s:
            dups = (
                await s.scalars(
                    select(CorrelationProcessed).where(CorrelationProcessed.outcome == "duplicate")
                )
            ).all()
        assert dups
    finally:
        await redis.aclose()
