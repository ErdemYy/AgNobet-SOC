"""Threat-intel pipeline against real PostgreSQL (scratch database).

Provider documents are served by an in-process mock transport through the
real SafeFetcher and the real adapters. Every test registers its own
provider ids and its own observation addresses, so tests never interfere.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import text, update
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_api.intel_models import IntelIndicatorSource, IntelProvider
from agnobet_correlator.labdata import LabRun, persist
from agnobet_intel.config import IntelSettings, LoadedConfig, parse_config
from agnobet_intel.fetch import SafeFetcher
from agnobet_intel.worker import IntelWorker

pytestmark = pytest.mark.integration
FEODO = "https://feodotracker.abuse.ch/downloads/ipblocklist.json"


def config(*providers: tuple[str, str], lab: bool = False) -> LoadedConfig:
    blocks = "".join(
        f'[[providers]]\nid = "{pid}"\nkind = "{kind}"\nname = "{pid}"\n'
        f'url = "{FEODO if kind == "feodo" else "https://threatfox-api.abuse.ch/api/v1/"}"\n'
        "refresh_interval_seconds = 900\nstale_after_seconds = 86400\n\n"
        for pid, kind in providers
    )
    if lab:
        blocks += (
            '[[providers]]\nid = "lab-fixture"\nkind = "lab_fixture"\nname = "A"\n'
            'url = "fixture:lab-indicators-v1.json"\nenabled = false\n\n'
            '[[providers]]\nid = "lab-fixture-b"\nkind = "lab_fixture"\nname = "B"\n'
            'url = "fixture:lab-indicators-b-v1.json"\nenabled = false\n'
        )
    return parse_config(f'config_version = "test-1"\n\n{blocks}'.encode())


class Feed:
    """Mutable provider response served by the mock transport."""

    def __init__(self) -> None:
        self.status = 200
        self.body = b"[]"
        self.calls = 0

    def set(self, ips: list[str]) -> None:
        self.status = 200
        self.body = json.dumps(
            [
                {
                    "ip_address": ip,
                    "port": 443,
                    "status": "online",
                    "first_seen": "2026-01-01 00:00:00",
                    "last_online": "2026-03-01",
                    "malware": "TestBot",
                }
                for ip in ips
            ]
        ).encode()

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls += 1
        return httpx.Response(self.status, content=self.body)


async def public(_: str) -> list[str]:
    return ["151.101.1.1"]


async def no_sleep(_: float) -> None:
    return None


def worker(db: AsyncEngine, loaded: LoadedConfig, feed: Feed, **over: Any) -> IntelWorker:
    settings = IntelSettings(_env_file=None, max_attempts=1, **over)
    fetcher = SafeFetcher(
        settings, transport=httpx.MockTransport(feed.handler), resolver=public, sleep=no_sleep
    )
    return IntelWorker(db, settings, loaded, fetcher=fetcher, sleep=no_sleep)


async def run(w: IntelWorker, fn: Callable[[IntelWorker], Any]) -> Any:
    try:
        await w.acquire()
        return await fn(w)
    finally:
        await w.close()


async def q(db: AsyncEngine, sql: str, **params: Any) -> list[Any]:
    async with db.connect() as c:
        return list((await c.execute(text(sql), params)).all())


async def matches_for(db: AsyncEngine, run_id: UUID) -> list[Any]:
    return await q(
        db,
        "SELECT m.field, m.method, m.status, m.observed_value, i.value, m.signal_id, m.providers "
        "FROM intel_matches m JOIN intel_indicators i ON i.id = m.indicator_id "
        "WHERE m.run_id = :r ORDER BY m.field, i.value",
        r=run_id,
    )


async def intel_signals(db: AsyncEngine, run_id: UUID) -> list[Any]:
    return await q(
        db,
        "SELECT rule, severity, host(src_ip) AS src, host(dst_ip) AS dst, evidence_count, context "
        "FROM detection_signals WHERE detector_id = 'threat_intel' AND :r = ANY(run_ids) "
        "ORDER BY rule, src",
        r=run_id,
    )


def refresher(pid: str) -> Callable[[IntelWorker], Any]:
    return lambda w: w.refresh(pid)


def tag() -> str:
    return uuid4().hex[:8]


async def test_refresh_match_signal_and_idempotent_replay(db: AsyncEngine) -> None:
    t = tag()
    loaded = config((f"t-{t}", "feodo"))
    feed = Feed()
    feed.set(["9.9.1.1", "9.9.1.2", "10.0.0.9"])  # the private one is feed poisoning
    run_ = LabRun(f"intel-{t}")
    run_.observation("10.1.0.5", "9.9.1.1", at=10, dport=443)  # outbound to a listed C2
    run_.observation("10.1.0.6", "8.8.8.8", at=20, dport=443)  # unlisted public address
    run_.observation("10.1.0.6", "10.0.0.9", at=25, dport=443)  # private, poisoned listing
    run_.observation("9.9.1.2", "10.1.0.7", at=30, dport=22)  # listed address connects in
    await persist(db, run_)
    w = worker(db, loaded, feed)

    out = await run(w, lambda w: w.refresh(f"t-{t}"))
    assert out.status == "success"
    assert (out.counts["accepted"], out.counts["rejected"], out.counts["created"]) == (2, 1, 2)
    stats = await run(w, lambda w: w.match())
    rows = await matches_for(db, run_.id)
    assert [(r.field, r.method, r.value) for r in rows] == [
        ("dst_ip", "exact", "9.9.1.1"),
        ("src_ip", "exact", "9.9.1.2"),
    ]
    assert all(r.signal_id is not None for r in rows)
    sigs = await intel_signals(db, run_.id)
    assert [(s.rule, s.severity, s.src, s.dst) for s in sigs] == [
        ("listed_destination", "low", "10.1.0.5", "9.9.1.1"),
        ("listed_source", "low", "9.9.1.2", "10.1.0.7"),
    ]
    ctx = sigs[0].context
    assert ctx["mitre"] == []
    assert "not proof" in ctx["explanation"]["en"]
    assert stats.signals_inserted >= 2

    again = await run(w, lambda w: w.match())
    full = await run(w, lambda w: w.match(full=True))
    assert len(await matches_for(db, run_.id)) == 2
    assert len(await intel_signals(db, run_.id)) == 2
    assert again.signals_inserted == 0 and full.signals_inserted == 0  # noqa: PT018
    out2 = await run(w, lambda w: w.refresh(f"t-{t}"))
    assert (out2.counts["created"], out2.counts["updated"]) == (0, 2)


async def test_independent_providers_raise_severity_once(db: AsyncEngine) -> None:
    t = tag()
    loaded = config((f"a-{t}", "feodo"), (f"b-{t}", "feodo"))
    feed = Feed()
    feed.set(["9.9.2.1"])
    run_ = LabRun(f"intel2-{t}")
    run_.observation("10.2.0.5", "9.9.2.1", at=10, dport=443)
    await persist(db, run_)
    w = worker(db, loaded, feed)
    await run(w, lambda w: w.refresh(f"a-{t}"))
    await run(w, lambda w: w.refresh(f"b-{t}"))
    await run(w, lambda w: w.match())
    [sig] = await intel_signals(db, run_.id)
    assert sig.severity == "medium"
    assert sig.context["metrics"]["providers"] == 2
    sources = await q(
        db,
        "SELECT s.provider_id FROM intel_indicator_sources s JOIN intel_indicators i "
        "ON i.id = s.indicator_id WHERE i.value = '9.9.2.1' ORDER BY 1",
    )
    assert [s.provider_id for s in sources] == [f"a-{t}", f"b-{t}"]  # provenance kept per source


async def test_outage_and_corrupt_feeds_keep_previous_intelligence(db: AsyncEngine) -> None:
    t = tag()
    pid = f"o-{t}"
    loaded = config((pid, "feodo"))
    feed = Feed()
    feed.set(["9.9.3.1"])
    w = worker(db, loaded, feed)
    assert (await run(w, lambda w: w.refresh(pid))).status == "success"

    async def active() -> int:
        rows = await q(
            db,
            "SELECT count(*) FROM intel_indicator_sources WHERE provider_id = :p "
            "AND status = 'active'",
            p=pid,
        )
        return int(rows[0][0])

    for status, body, code in (
        (503, b"", "server_error"),
        (200, b"{not json", "invalid_json"),
        (200, b"[" * 100 + b"]" * 100, "json_too_deep"),
        (
            200,
            json.dumps([{"ip_address": "10.0.0.1"}, {"ip_address": "192.168.0.1"}]).encode(),
            "all_records_rejected",
        ),
        (302, b"", "redirect_refused"),
    ):
        feed.status, feed.body = status, body
        out = await run(w, lambda w: w.refresh(pid))
        assert (out.status, out.error_code) == ("failed", code)
        assert await active() == 1  # nothing deleted or expired
    [prov] = await q(db, "SELECT status, status_detail FROM intel_providers WHERE id = :p", p=pid)
    assert (prov.status, prov.status_detail) == ("degraded", "redirect_refused")
    history = await q(
        db,
        "SELECT status, error_code FROM intel_refreshes WHERE provider_id = :p "
        "ORDER BY requested_at",
        p=pid,
    )
    assert [h.status for h in history] == ["success"] + ["failed"] * 5


async def test_snapshot_expiry_and_match_withdrawal(db: AsyncEngine) -> None:
    t = tag()
    pid = f"s-{t}"
    loaded = config((pid, "feodo"))
    feed = Feed()
    feed.set(["9.9.4.1", "9.9.4.2"])
    run_ = LabRun(f"intel4-{t}")
    run_.observation("10.4.0.5", "9.9.4.1", at=10, dport=443)
    await persist(db, run_)
    w = worker(db, loaded, feed)
    await run(w, lambda w: w.refresh(pid))
    await run(w, lambda w: w.match())
    assert [r.status for r in await matches_for(db, run_.id)] == ["active"]
    feed.set(["9.9.4.2"])  # the next snapshot no longer lists 9.9.4.1
    out = await run(w, lambda w: w.refresh(pid))
    assert out.counts["expired"] == 1
    await run(w, lambda w: w.match())
    [m] = await matches_for(db, run_.id)
    assert m.status == "withdrawn"  # kept as history, never deleted
    assert len(await intel_signals(db, run_.id)) == 1  # no new signal


async def test_expired_revoked_and_stale_sources_never_match(db: AsyncEngine) -> None:
    t = tag()
    pid = f"e-{t}"
    loaded = config((pid, "feodo"))
    feed = Feed()
    feed.set(["9.9.5.1", "9.9.5.2", "9.9.5.3"])
    w = worker(db, loaded, feed)
    await run(w, lambda w: w.refresh(pid))
    S = IntelIndicatorSource  # noqa: N806
    async with db.begin() as c:
        ids = {
            r[1]: r[0]
            for r in (
                await c.execute(
                    text(
                        "SELECT s.id, i.value FROM intel_indicator_sources s "
                        "JOIN intel_indicators i ON i.id = s.indicator_id "
                        "WHERE s.provider_id = :p"
                    ),
                    {"p": pid},
                )
            ).all()
        }
        await c.execute(
            update(S)
            .where(S.id == ids["9.9.5.1"])
            .values(expires_at=text("now() - interval '1 day'"))
        )
        await c.execute(
            update(S)
            .where(S.id == ids["9.9.5.2"])
            .values(status="revoked", revoked_at=text("now()"), revocation_reason="test")
        )
    run_ = LabRun(f"intel5-{t}")
    for i, ip in enumerate(("9.9.5.1", "9.9.5.2")):
        run_.observation(f"10.5.0.{i + 1}", ip, at=10 + i, dport=443)
    await persist(db, run_)
    stats = await run(w, lambda w: w.match())
    assert stats.expired >= 1
    assert await matches_for(db, run_.id) == []

    # Stale provider: its last success is older than stale_after -> not current.
    run2 = LabRun(f"intel5b-{t}")
    run2.observation("10.5.1.1", "9.9.5.3", at=10, dport=443)
    await persist(db, run2)
    async with db.begin() as c:
        await c.execute(
            update(IntelProvider)
            .where(IntelProvider.id == pid)
            .values(last_success_at=text("now() - interval '3 days'"))
        )
    await run(w, lambda w: w.match())
    assert await matches_for(db, run2.id) == []


async def test_lab_fixture_domains_dns_side_and_origin_isolation(db: AsyncEngine) -> None:
    t = tag()
    loaded = config(lab=True)
    w = worker(db, loaded, Feed(), lab_fixture=True)
    for pid in ("lab-fixture", "lab-fixture-b"):
        assert (await run(w, refresher(pid))).status == "success"
    lab = LabRun(f"intel6-{t}")
    q1 = lab.observation(
        "10.6.0.5",
        "10.6.0.53",
        at=10,
        dport=53,
        kind="dns",
        attrs={"dns.query": "BEACON-LAB.TEST."},
    )
    lab.observation(
        "10.6.0.5",
        "10.6.0.53",
        at=11,
        dport=53,
        kind="dns",
        attrs={"dns.query": "abc.001.t.tunnel2c-lab.test"},
    )
    lab.observation(
        "10.6.0.5",
        "10.6.0.53",
        at=12,
        dport=53,
        kind="dns",
        attrs={"dns.query": "beacon-labs.test"},
    )  # similar but unlisted name
    lab.observation(
        "10.6.0.53",
        "10.6.0.5",
        at=13,
        dport=53,
        kind="dns",
        engine="suricata",
        attrs={"dns.type": "response", "dns.queries.0.rrname": "beacon-lab.test"},
    )
    lab.observation("10.6.0.5", "203.0.113.30", at=14, dport=8080)  # expired-only reputation
    lab.observation("10.6.0.5", "198.51.100.40", at=15, dport=9443)  # revoked
    lab.observation("10.6.0.5", "192.0.2.77", at=16, dport=443)  # inside a listed lab range
    lab.observation("10.6.0.9", "10.6.0.10", at=17, dport=445)  # private, never listed
    await persist(db, lab)
    real = LabRun(f"intel6r-{t}", origin="derived")
    real.observation("10.6.1.5", "203.0.113.20", at=10, dport=8080)  # lab value, real traffic
    await persist(db, real)
    await run(w, lambda w: w.match())
    got = {(r.field, r.method, r.value) for r in await matches_for(db, lab.id)}
    assert got == {
        ("dns_query", "exact", "beacon-lab.test"),
        ("dns_query", "subdomain", "tunnel2c-lab.test"),  # only provider B declares subdomains
        ("dst_ip", "network", "192.0.2.0/24"),
    }
    assert await matches_for(db, real.id) == []  # synthetic intel never touches real data
    dns = [
        s for s in await intel_signals(db, lab.id) if s.context["metrics"]["field"] == "dns_query"
    ]
    assert {s.src for s in dns} == {"10.6.0.5"}  # the client, never the resolver
    assert q1


async def test_crash_before_commit_rolls_back_matching(db: AsyncEngine) -> None:
    t = tag()
    pid = f"c-{t}"
    loaded = config((pid, "feodo"))
    feed = Feed()
    feed.set(["9.9.7.1"])
    run_ = LabRun(f"intel7-{t}")
    run_.observation("10.7.0.5", "9.9.7.1", at=10, dport=443)
    await persist(db, run_)
    w = worker(db, loaded, feed)
    await run(w, lambda w: w.refresh(pid))

    async def boom() -> None:
        raise RuntimeError("simulated crash")

    crashing = worker(db, loaded, feed)
    crashing.before_commit = boom
    with pytest.raises(RuntimeError):
        await run(crashing, lambda w: w.match(full=True))
    assert await matches_for(db, run_.id) == []
    assert await intel_signals(db, run_.id) == []
    await run(w, lambda w: w.match(full=True))
    assert len(await matches_for(db, run_.id)) == 1


async def test_unconfigured_provider_is_never_contacted(db: AsyncEngine) -> None:
    t = tag()
    pid = f"k-{t}"
    loaded = config((pid, "threatfox"))
    feed = Feed()
    w = worker(db, loaded, feed)
    out = await run(w, lambda w: w.refresh(pid))
    assert (out.status, out.error_code) == ("failed", "provider_unconfigured")
    assert feed.calls == 0
    [prov] = await q(db, "SELECT configured, status FROM intel_providers WHERE id = :p", p=pid)
    assert (prov.configured, prov.status) == (False, "unconfigured")
    keyed = worker(db, loaded, feed, abusech_auth_key=SecretStr("k-" + t))
    feed.body = json.dumps(
        {
            "query_status": "ok",
            "data": [
                {
                    "id": "1",
                    "ioc": "9.9.8.1:443",
                    "ioc_type": "ip:port",
                    "confidence_level": 80,
                    "first_seen": "2026-11-01 00:00:00 UTC",
                }
            ],
        }
    ).encode()
    out = await run(keyed, lambda w: w.refresh(pid))
    assert out.status == "success"
    rows = await q(db, "SELECT configured FROM intel_providers WHERE id = :p", p=pid)
    assert rows[0][0] is True
    stored = await q(
        db, "SELECT attributes::text FROM intel_indicator_sources WHERE provider_id = :p", p=pid
    )
    assert all("k-" + t not in r[0] for r in stored)  # the key is never persisted


async def test_provider_removed_from_configuration_is_disabled(db: AsyncEngine) -> None:
    t = tag()
    pid = f"r-{t}"
    feed = Feed()
    feed.set(["9.9.9.9"])
    w = worker(db, config((pid, "feodo")), feed)
    assert (await run(w, refresher(pid))).status == "success"
    other = worker(db, config((f"x-{t}", "feodo")), feed)  # configuration without pid
    await run(other, lambda w: w.match())
    async with db.begin() as c:
        from agnobet_intel import store

        await store.sync_providers(c, other.loaded, other.settings)
    [row] = await q(
        db, "SELECT enabled, status, status_detail FROM intel_providers WHERE id = :p", p=pid
    )
    assert (row.enabled, row.status, row.status_detail) == (
        False,
        "disabled",
        "not_in_configuration",
    )
