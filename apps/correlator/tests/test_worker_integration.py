"""Correlation worker against real PostgreSQL (scratch database).

Each test builds its own synthetic lab capture (distinct PCAP hash = distinct
observation domain), so tests can never correlate with each other.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_api.incident_models import (
    CorrelationProcessed,
    IncidentEntity,
    IncidentHistory,
    IncidentRecord,
    IncidentSignal,
)
from agnobet_correlator.config import CorrelatorSettings, LoadedConfig, load_config, parse_config
from agnobet_correlator.labdata import LabRun, persist
from agnobet_correlator.worker import AnotherWorkerActive, CorrelationWorker, WorkerStats

pytestmark = pytest.mark.integration
SETTINGS = CorrelatorSettings(_env_file=None, poll_seconds=0.01, retry_base_seconds=0.01)


async def no_sleep(_: float) -> None:
    return None


async def correlate(
    db: AsyncEngine, loaded: LoadedConfig | None = None, **kw: Any
) -> tuple[WorkerStats, CorrelationWorker]:
    w = CorrelationWorker(db, SETTINGS, loaded or load_config(), sleep=no_sleep, **kw)
    try:
        stats = await w.run(until_idle=True)
    finally:
        await w.close()
    return stats, w


def scope(run: LabRun) -> str:
    tag = "lab" if run.origin == "lab_simulation" else "real"
    return f"{tag}:pcap:{run.pcap_sha256}"


async def incidents(db: AsyncEngine, run: LabRun) -> list[Any]:
    async with db.connect() as c:
        return list(
            (
                await c.execute(
                    select(IncidentRecord.__table__)
                    .where(IncidentRecord.scope_domain == scope(run))
                    .order_by(IncidentRecord.created_at, IncidentRecord.id)
                )
            ).all()
        )


async def members(db: AsyncEngine, incident_id: UUID) -> dict[UUID, Any]:
    async with db.connect() as c:
        rows = (
            await c.execute(
                select(IncidentSignal.__table__).where(IncidentSignal.incident_id == incident_id)
            )
        ).all()
    return {r.signal_id: r for r in rows}


async def history(db: AsyncEngine, incident_id: UUID) -> list[Any]:
    async with db.connect() as c:
        return list(
            (
                await c.execute(
                    select(IncidentHistory.__table__)
                    .where(IncidentHistory.incident_id == incident_id)
                    .order_by(IncidentHistory.id)
                )
            ).all()
        )


async def outcome(db: AsyncEngine, signal_id: UUID) -> str | None:
    async with db.connect() as c:
        value = await c.scalar(
            select(CorrelationProcessed.outcome).where(CorrelationProcessed.signal_id == signal_id)
        )
    return str(value) if value is not None else None


def chain(tag: str) -> tuple[LabRun, dict[str, UUID]]:
    """P1 of the lab scenario: scan → SSH → target beacons → repeated SSH."""
    run = LabRun(tag)
    ids = {
        "scan": run.signal("port_scan", "vertical", "10.40.0.66", start=1, end=1.2,
                           dst="10.40.0.80", window=60, mitre=["T1046"]),
        "ssh1": run.signal("ssh_bruteforce", "connection_burst", "10.40.0.66", start=120,
                           end=240, dst="10.40.0.80", severity="low", confidence=0.27),
        "beacon": run.signal("beaconing", "periodic", "10.40.0.80", start=600, end=1260,
                             dst="203.0.113.20", dport=8080, window=3600, severity="low",
                             confidence=0.87, mitre=["T1071"]),
        "ssh2": run.signal("ssh_bruteforce", "connection_burst", "10.40.0.66", start=1800,
                           end=1920, dst="10.40.0.80", severity="low", confidence=0.27),
    }  # fmt: skip
    return run, ids


async def test_chain_creates_one_incident_that_grows_with_evidence(db: AsyncEngine) -> None:
    run, ids = chain(f"chain-{uuid4().hex[:8]}")
    await persist(db, run, signals=[ids["scan"], ids["ssh1"]])
    await correlate(db)
    [inc] = await incidents(db, run)
    assert inc.rule_id == "recon_to_ssh"
    assert inc.status == "new"
    assert inc.version == 1
    assert inc.signal_count == 2
    assert inc.is_synthetic
    assert inc.origin == "lab_simulation"
    assert inc.title_en == "Reconnaissance followed by SSH activity (10.40.0.66 → 10.40.0.80)"
    assert "not a confirmed compromise" in inc.summary_en
    first_score = inc.risk_score
    roles = {k: v.role for k, v in (await members(db, inc.id)).items()}
    assert roles == {ids["scan"]: "seed", ids["ssh1"]: "member"}

    await persist(db, run)  # the beacon and the repeated SSH burst arrive later
    await correlate(db)
    [inc] = await incidents(db, run)
    assert inc.signal_count == 4
    assert inc.version == 3  # one increment per attached signal
    assert inc.risk_score > first_score
    assert set(inc.rules) == {"recon_to_ssh", "ssh_to_beacon", "repeated_activity"}
    assert set(inc.detectors) == {"port_scan", "ssh_bruteforce", "beaconing"}
    assert inc.mitre_techniques == ["T1046", "T1071"]
    m = await members(db, inc.id)
    assert m[ids["beacon"]].rule_id == "ssh_to_beacon"
    assert m[ids["ssh2"]].role == "repeat"
    actions = [h.action for h in await history(db, inc.id)]
    assert actions[0] == "incident_created"
    assert actions.count("signal_attached") == 2
    assert "score_changed" in actions
    changes = [h for h in await history(db, inc.id) if h.action == "score_changed"]
    assert all(h.details["from_score"] < h.details["to_score"] for h in changes)
    assert all(h.actor_type == "system" for h in await history(db, inc.id))
    async with db.connect() as c:
        ents = {
            (r.value, r.role)
            for r in (
                await c.execute(
                    select(IncidentEntity.__table__).where(IncidentEntity.incident_id == inc.id)
                )
            ).all()
        }
    assert ("10.40.0.66", "actor") in ents
    assert ("10.40.0.80", "target") in ents
    assert ("203.0.113.20", "destination") in ents


async def test_replay_and_redelivery_change_nothing(db: AsyncEngine) -> None:
    run, ids = chain(f"replay-{uuid4().hex[:8]}")
    await persist(db, run)
    await correlate(db)
    [before] = await incidents(db, run)
    h_before = len(await history(db, before.id))

    # Redelivery: processed signals are never selected again.
    stats, _ = await correlate(db)
    assert stats.processed == 0

    # Controlled replay of every signal of the run (as `agnobet-correlate replay`).
    w = CorrelationWorker(db, SETTINGS, load_config(), sleep=no_sleep)
    from agnobet_api.detection_models import DetectionSignalRecord as S

    async with db.connect() as c:
        rows = list(
            (
                await c.execute(
                    select(S.__table__).where(S.id.in_(list(ids.values()))).order_by(S.window_end)
                )
            ).all()
        )
    try:
        dry = await w.replay(rows, dry_run=True)
        real = await w.replay(rows, dry_run=False)
    finally:
        await w.close()
    assert sum(r.new_signals for r in dry) == 0
    assert sum(r.new_signals for r in real) == 0
    [after] = await incidents(db, run)
    assert (after.id, after.version, after.risk_score, after.signal_count) == (
        before.id, before.version, before.risk_score, before.signal_count)  # fmt: skip
    assert len(await history(db, after.id)) == h_before


async def test_same_pcap_analyzed_again_yields_duplicates_only(db: AsyncEngine) -> None:
    run, _ = chain(f"pcap-{uuid4().hex[:8]}")
    await persist(db, run)
    await correlate(db)
    [inc] = await incidents(db, run)

    again = run.replayed(f"pcap-again-{uuid4().hex[:8]}")  # same PCAP hash, new run and ids
    await persist(db, again)
    stats, _ = await correlate(db)
    assert stats.outcomes == {"duplicate": 4}
    [same] = await incidents(db, run)
    assert (same.id, same.risk_score, same.signal_count, same.version) == (
        inc.id, inc.risk_score, inc.signal_count, inc.version)  # fmt: skip
    dups = [m for m in (await members(db, inc.id)).values() if m.role == "duplicate"]
    assert len(dups) == 4
    assert all(m.independence == 0 for m in dups)
    recorded = [h for h in await history(db, inc.id) if h.action == "duplicate_recorded"]
    assert len(recorded) == 4
    assert all(h.details["score_effect"] == "none" for h in recorded)


async def test_late_arriving_antecedent_creates_the_same_incident(db: AsyncEngine) -> None:
    run, ids = chain(f"late-{uuid4().hex[:8]}")
    await persist(db, run, signals=[ids["ssh1"]])
    await correlate(db)
    assert await outcome(db, ids["ssh1"]) == "no_correlation"
    await persist(db, run, signals=[ids["scan"]])  # the scan signal is committed late
    await correlate(db)
    [inc] = await incidents(db, run)
    roles = {k: v.role for k, v in (await members(db, inc.id)).items()}
    assert roles == {ids["scan"]: "seed", ids["ssh1"]: "member"}

    # Same signals processed in order in another capture produce the same structure.
    run2, ids2 = chain(f"inorder-{uuid4().hex[:8]}")
    await persist(db, run2, signals=[ids2["scan"], ids2["ssh1"]])
    await correlate(db)
    [inc2] = await incidents(db, run2)
    assert inc2.risk_score == inc.risk_score


async def test_closed_incident_is_never_modified_by_new_activity(db: AsyncEngine) -> None:
    run, ids = chain(f"closed-{uuid4().hex[:8]}")
    await persist(db, run, signals=[ids["scan"], ids["ssh1"]])
    await correlate(db)
    [inc] = await incidents(db, run)
    async with db.begin() as c:
        await c.execute(
            update(IncidentRecord)
            .where(IncidentRecord.id == inc.id)
            .values(status="closed", disposition="benign_authorized", disposition_by=uuid4(),
                    closure_reason="authorized test", version=IncidentRecord.version + 1)
        )  # fmt: skip
    await persist(db, run, signals=[ids["ssh2"]])
    await correlate(db)
    assert await outcome(db, ids["ssh2"]) == "closed_related"
    closed, new = await incidents(db, run)
    assert closed.id == inc.id
    assert (closed.status, closed.version, closed.risk_score, closed.signal_count) == (
        "closed", 2, inc.risk_score, 2)  # fmt: skip
    assert new.status == "new"
    assert new.related_incident_id == inc.id
    assert ids["ssh2"] in await members(db, new.id)
    assert ids["ssh2"] not in await members(db, closed.id)
    notes = [
        h for h in await history(db, closed.id) if h.action == "related_activity_after_closure"
    ]
    assert len(notes) == 1
    assert notes[0].details["new_incident_id"] == str(new.id)


NAT_CONFIG = parse_config(
    Path(load_config().path)
    .read_text(encoding="utf-8")
    .replace("shared_addresses = []", 'shared_addresses = ["10.40.0.66/32"]')
    .encode()
)


async def test_shared_nat_address_is_not_correlated(db: AsyncEngine) -> None:
    nat = NAT_CONFIG
    run, _ids = chain(f"nat-{uuid4().hex[:8]}")
    await persist(db, run)
    _stats, _ = await correlate(db, nat)
    found = await incidents(db, run)
    # Only the SSH target -> beacon relation remains (the target is not shared);
    # nothing is anchored on the NAT address.
    assert all(str(i.anchor_ip) != "10.40.0.66" for i in found)
    for i in found:
        assert set(i.rules) == {"ssh_to_beacon"}


async def test_lab_and_real_data_never_mix(db: AsyncEngine) -> None:
    tag = uuid4().hex[:8]
    lab = LabRun(f"mixlab-{tag}", pcap_sha256="d" * 63 + "1")
    real = LabRun(f"mixreal-{tag}", origin="derived", pcap_sha256="d" * 63 + "1")
    lab.signal("port_scan", "vertical", "10.41.0.66", start=1, dst="10.41.0.80", window=60)
    real.signal(
        "ssh_bruteforce", "connection_burst", "10.41.0.66", start=120, end=240, dst="10.41.0.80"
    )
    await persist(db, lab)
    await persist(db, real)
    await correlate(db)
    assert await incidents(db, lab) == []
    assert await incidents(db, real) == []


async def test_crash_before_commit_leaves_nothing_behind(db: AsyncEngine) -> None:
    run, ids = chain(f"crash-{uuid4().hex[:8]}")
    await persist(db, run, signals=[ids["scan"], ids["ssh1"]])

    async def boom(row: Any) -> None:
        if row.id == ids["ssh1"]:
            raise RuntimeError("simulated crash")

    with pytest.raises(RuntimeError):
        await correlate(db, before_commit=boom)
    assert await incidents(db, run) == []
    assert await outcome(db, ids["ssh1"]) is None  # not acknowledged
    await correlate(db)  # restart
    [inc] = await incidents(db, run)
    assert inc.signal_count == 2


async def test_database_interruption_backs_off_and_retries(db: AsyncEngine) -> None:
    run, ids = chain(f"dbdown-{uuid4().hex[:8]}")
    await persist(db, run, signals=[ids["scan"], ids["ssh1"]])
    failures = {"left": 2}

    async def flaky(row: Any) -> None:
        if row.id == ids["ssh1"] and failures["left"]:
            failures["left"] -= 1
            raise ConnectionError("simulated PostgreSQL outage")

    stats, _ = await correlate(db, before_commit=flaky)
    assert stats.transient_errors == 2
    [inc] = await incidents(db, run)
    assert inc.signal_count == 2


async def test_only_one_worker_at_a_time(db: AsyncEngine) -> None:
    a = CorrelationWorker(db, SETTINGS, load_config(), sleep=no_sleep)
    b = CorrelationWorker(db, SETTINGS, load_config(), sleep=no_sleep)
    try:
        await a.acquire()
        with pytest.raises(AnotherWorkerActive):
            await b.acquire()
    finally:
        await a.close()
        await b.close()
    await b.acquire()  # released
    await b.close()


async def test_stale_signal_is_not_correlated(db: AsyncEngine) -> None:
    run = LabRun(f"stale-{uuid4().hex[:8]}")
    newest = run.signal(
        "port_scan", "vertical", "10.42.0.66", start=8 * 86_400, dst="10.42.0.80", window=60
    )
    old_scan = run.signal(
        "port_scan", "vertical", "10.42.0.66", start=1, dst="10.42.0.80", window=60
    )
    old_ssh = run.signal(
        "ssh_bruteforce", "connection_burst", "10.42.0.66", start=120, end=240, dst="10.42.0.80"
    )
    await persist(db, run, signals=[newest])
    await correlate(db)
    # Signals 8 days (event time) older than what was already processed arrive now.
    await persist(db, run, signals=[old_scan, old_ssh])
    await correlate(db)
    assert await outcome(db, old_scan) == "stale"
    assert await outcome(db, old_ssh) == "stale"
    assert await incidents(db, run) == []


async def test_dns_answer_and_scan_target_come_from_evidence(db: AsyncEngine) -> None:
    run = LabRun(f"facts-{uuid4().hex[:8]}")
    q = [
        run.observation("10.43.0.88", "10.43.0.53", at=2000 + i, dport=53, kind="dns",
                        attrs={"dns.query": f"x{i}.test",
                               "dns.answers": "203.0.113.30" if i == 3 else ""})
        for i in range(6)
    ]  # fmt: skip
    run.signal("dga", "dga_like_burst", "10.43.0.88", start=2000, end=2005, window=600, events=q)
    run.signal("beaconing", "periodic", "10.43.0.88", start=2100, end=2760, dst="203.0.113.30",
               dport=8080, window=3600)  # fmt: skip
    run.signal("beaconing", "periodic", "10.43.0.88", start=2100, end=2760, dst="203.0.113.31",
               dport=8081, window=3600)  # fmt: skip
    targets = [run.observation("10.43.0.45", f"10.43.1.{i}", at=1, dport=445) for i in range(1, 25)]
    run.signal(
        "port_scan", "horizontal", "10.43.0.45", start=1, dport=445, window=60, events=targets
    )
    run.signal(
        "ssh_bruteforce", "connection_burst", "10.43.0.45", start=120, end=240, dst="10.43.1.7"
    )
    run.signal(
        "ssh_bruteforce", "connection_burst", "10.43.0.45", start=130, end=250, dst="10.43.9.9"
    )
    await persist(db, run)
    await correlate(db)
    found = {(i.rule_id, str(i.anchor_ip)): i for i in await incidents(db, run)}
    assert set(found) == {("dga_to_beacon", "10.43.0.88"), ("recon_to_ssh", "10.43.0.45")}
    assert found[("dga_to_beacon", "10.43.0.88")].signal_count == 2  # not the unresolved .31 beacon
    assert found[("recon_to_ssh", "10.43.0.45")].signal_count == 2  # not the unscanned 10.43.9.9


async def test_history_is_append_only(db: AsyncEngine) -> None:
    run, ids = chain(f"append-{uuid4().hex[:8]}")
    await persist(db, run, signals=[ids["scan"], ids["ssh1"]])
    await correlate(db)
    [inc] = await incidents(db, run)
    from sqlalchemy.exc import DBAPIError

    with pytest.raises(DBAPIError, match="append-only"):
        async with db.begin() as c:
            await c.execute(
                update(IncidentHistory)
                .where(IncidentHistory.incident_id == inc.id)
                .values(action="x")
            )
    async with db.connect() as c:
        n = await c.scalar(
            select(func.count())
            .select_from(IncidentHistory)
            .where(IncidentHistory.incident_id == inc.id)
        )
    assert n
    assert n >= 3
