"""Phase 3A lab chain through the REAL pipeline (markers ``integration`` + ``engines``).

Lab PCAP → real Suricata 8.0.8 / Zeek 9.0.1 → NetworkEvents → detection
worker → correlation worker → lab intel providers (synthetic, committed
fixtures) → matching → intelligence signals → correlation → incidents.
Expected values derive from the scenario and fixture design; if an engine
image changes they must be re-verified, never edited to pass.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_api.config import Settings
from agnobet_correlator.config import CorrelatorSettings
from agnobet_correlator.config import load_config as load_corr
from agnobet_correlator.scenario import write_scenario
from agnobet_correlator.worker import CorrelationWorker
from agnobet_detector.config import DetectorSettings
from agnobet_detector.config import load_config as load_det
from agnobet_detector.worker import DetectionWorker
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.pipeline import Classification, analyze_pcap
from agnobet_ingest.streams import StreamConsumer
from agnobet_intel.config import IntelSettings, load_config
from agnobet_intel.worker import IntelWorker

pytestmark = [pytest.mark.integration, pytest.mark.engines]

EXPECTED_SIGNALS = {
    ("listed_destination", "10.40.0.80", "203.0.113.20", "medium"),  # IP + Host + URL, 2 providers
    ("listed_destination", "10.40.0.77", "tunnel2c-lab.test", "medium"),  # subdomain, 2 providers
    ("listed_destination", "10.40.0.88", "figm0ybdny8cmvoy.test", "low"),  # resolved DGA name
    ("listed_destination", "10.40.0.88", "203.0.113.30", "low"),  # Host header, not the expired IP
    ("listed_destination", "10.40.0.89", "203.0.113.31", "low"),
    ("listed_destination", "10.40.0.45", "203.0.113.45", "low"),
    ("listed_source", "198.51.100.77", "10.40.0.95", "low"),
}
NEVER_MATCHED = {
    "203.0.113.30",
    "198.51.100.40",
    "beacon-lab-cdn.test",
    "192.0.2.0/24",
    "e7d705a3286e19ea42f587b344ee6865",
}


async def q(db: AsyncEngine, sql: str, **params: Any) -> list[Any]:
    async with db.connect() as c:
        return list((await c.execute(text(sql), params)).all())


async def correlate(db: AsyncEngine) -> dict[str, int]:
    w = CorrelationWorker(db, CorrelatorSettings(_env_file=None), load_corr())
    try:
        return dict((await w.run(until_idle=True)).outcomes)
    finally:
        await w.close()


async def test_lab_intel_chain_through_real_engines(db: AsyncEngine, tmp_path: Path) -> None:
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
        dead_letter_stream=f"agnobet:test:{tag}:ddlq",
        block_ms=20,
        run_status_poll_seconds=0.01,
    )
    try:
        out = await analyze_pcap(
            write_scenario(tmp_path / "c.pcap"),
            Classification.LAB_FIXTURE,
            settings=ingest,
            db=db,
            redis=redis,
        )
        assert out.status == "published"
        await StreamConsumer(redis, db, ingest).run(until_idle=True)
        dw = DetectionWorker(redis, db, det, load_det())
        try:
            await dw.run(until_idle=True)
        finally:
            await dw.close()
    finally:
        await redis.delete(ingest.stream, ingest.dead_letter_stream, det.dead_letter_stream)
        await redis.aclose()
    # Every assertion is scoped to this capture: the session's scratch database is
    # shared with other intel tests that deliberately create their own matches.
    run_id = out.run_id
    scope = f"lab:pcap:{hashlib.sha256((tmp_path / 'c.pcap').read_bytes()).hexdigest()}"
    await correlate(db)
    inc_sql = "SELECT id, risk_score FROM incidents WHERE scope_domain = :s"
    before = {r.id: r.risk_score for r in await q(db, inc_sql, s=scope)}
    assert len(before) == 3

    iw = IntelWorker(db, IntelSettings(_env_file=None, lab_fixture=True), load_config())
    try:
        await iw.acquire()
        for pid in ("lab-fixture", "lab-fixture-b"):
            assert (await iw.refresh(pid)).status == "success"
        first = await iw.match()
        replay = await iw.match(full=True)
    finally:
        await iw.close()
    assert first.match["inserted"] > 0
    assert replay.match["inserted"] == 0  # idempotent
    assert replay.signals_inserted == 0

    sigs = await q(
        db,
        "SELECT rule, host(src_ip) AS src, coalesce(domain_or_dst, '') AS cp, severity FROM ("
        "SELECT rule, src_ip, severity, CASE WHEN entity_kind = 'host_domain' THEN domain "
        "ELSE host(dst_ip) END AS domain_or_dst FROM detection_signals "
        "WHERE detector_id = 'threat_intel' AND :r = ANY(run_ids)) s",
        r=run_id,
    )
    got = {(s.rule, s.src, s.cp, s.severity) for s in sigs}
    assert got >= EXPECTED_SIGNALS, got - EXPECTED_SIGNALS
    assert not {s for s in got if s[1] in {"10.40.0.53"}}  # the resolver is never the actor
    matched = {
        r.value
        for r in await q(
            db,
            "SELECT DISTINCT i.value FROM intel_matches m "
            "JOIN intel_indicators i ON i.id = m.indicator_id WHERE m.run_id = :r",
            r=run_id,
        )
    }
    assert not matched & NEVER_MATCHED, matched & NEVER_MATCHED

    await correlate(db)
    after = {r.id: r.risk_score for r in await q(db, inc_sql, s=scope)}
    assert len(after) == 4  # the listed actor links its scan and SSH burst
    for iid, score in before.items():
        assert after[iid] == score  # reputation on the same flows adds nothing
    members = await q(
        db,
        "SELECT i.rule_id, host(i.anchor_ip) AS anchor, s.detector_id, x.independence "
        "FROM incidents i JOIN incident_signals x ON x.incident_id = i.id "
        "JOIN detection_signals s ON s.id = x.signal_id WHERE i.scope_domain = :s",
        s=scope,
    )
    with_intel = {m.anchor for m in members if m.detector_id == "threat_intel"}
    assert len(with_intel) == 4  # intel joined each behavioral incident + the new one
    intel_members = [m for m in members if m.detector_id == "threat_intel"]
    assert all(
        m.independence == 0 for m in intel_members if m.rule_id != "intel_source_corroboration"
    )
    listed = [m for m in members if m.rule_id == "intel_source_corroboration"]
    assert {m.anchor for m in listed} == {"198.51.100.77"}
    assert {m.detector_id for m in listed} == {"port_scan", "ssh_bruteforce", "threat_intel"}
    anchors = {
        r.anchor
        for r in await q(
            db, "SELECT host(anchor_ip) AS anchor FROM incidents WHERE scope_domain = :s", s=scope
        )
    }
    assert not anchors & {"10.40.0.89", "10.40.0.45"}  # one behavioral signal + reputation: no case
