"""Incident API: auth, CSRF, object scope, lifecycle, concurrency, notes, audit.

Incidents are created by the real correlator from synthetic lab signals in a
dedicated throw-away database (separate from the shared auth scratch DB, so
correlating cannot interfere with other API tests' cleanup).
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from agnobet_api.auth_models import SensorRecord
from agnobet_api.config import Settings
from agnobet_api.db import AuditEventRecord
from agnobet_api.sensor_ids import offline_sensor_id
from agnobet_correlator.config import CorrelatorSettings, load_config
from agnobet_correlator.labdata import LabRun, persist
from agnobet_correlator.worker import CorrelationWorker

from .conftest import ORIGIN, AuthKit, _alembic

pytestmark = pytest.mark.integration
B = "/api/v1/incidents"
HIDDEN_SENSOR = UUID("00000000-0000-4000-8000-00000000c0de")


@pytest.fixture(scope="module")
async def incident_settings() -> AsyncIterator[Settings]:
    if os.environ.get("AGNOBET_SKIP_INTEGRATION") == "1":
        pytest.skip("integration tests disabled via AGNOBET_SKIP_INTEGRATION=1")
    live = Settings()
    url = live.database_url.get_secret_value()
    name = f"agnobet_inctest_{uuid4().hex[:8]}"
    scratch = urlunsplit(urlsplit(url)._replace(path=f"/{name}"))
    admin = create_async_engine(url, isolation_level="AUTOCOMMIT")
    async with admin.connect() as c:
        await c.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        _alembic(scratch, "upgrade", "head")
        yield live.model_copy(
            update={
                "env": "test",
                "database_url": SecretStr(scratch),
                "cors_origins": (ORIGIN,),
                "session_cookie_secure": True,
            }
        )
    finally:
        async with admin.connect() as c:
            await c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        await admin.dispose()


@pytest.fixture
async def ikit(incident_settings: Settings) -> AsyncIterator[AuthKit]:
    k = AuthKit(incident_settings)
    async with k.app.router.lifespan_context(k.app):
        yield k
        await k.close()


async def _sensor(kit: AuthKit, sid: UUID, name: str, visible: bool) -> None:
    now = datetime.now(UTC)
    async with AsyncSession(kit.app.state.engine) as s, s.begin():
        if await s.get(SensorRecord, sid) is None:
            s.add(
                SensorRecord(
                    id=sid,
                    name=name,
                    kind="zeek",
                    mode="remote" if not visible else "offline_pcap",
                    enabled=True,
                    analyst_visible=visible,
                    registered_at=now,
                )
            )


async def make_incident(kit: AuthKit, *, hidden: bool = False, src: str = "10.50.0.66") -> UUID:
    """A scan + SSH pair correlated by the real worker; returns the incident id."""
    await _sensor(kit, offline_sensor_id("zeek"), "zeek-offline", True)
    await _sensor(kit, HIDDEN_SENSOR, "hidden-remote", False)
    run = LabRun(f"api-{uuid4().hex[:10]}")
    run.signal("port_scan", "vertical", src, start=1, dst="10.50.0.80", window=60, mitre=["T1046"])
    run.signal(
        "ssh_bruteforce",
        "connection_burst",
        src,
        start=120,
        end=240,
        dst="10.50.0.80",
        severity="low",
        confidence=0.27,
    )
    if hidden:
        for s in run.signals:
            s["sensor_ids"] = [HIDDEN_SENSOR]
    await persist(kit.app.state.engine, run)
    w = CorrelationWorker(kit.app.state.engine, CorrelatorSettings(_env_file=None), load_config())
    try:
        await w.run(until_idle=True)
    finally:
        await w.close()
    async with kit.app.state.engine.connect() as c:
        iid = await c.scalar(
            text("SELECT id FROM incidents WHERE scope_domain = :s"),
            {"s": f"lab:pcap:{run.pcap_sha256}"},
        )
    assert iid is not None
    return UUID(str(iid))


async def me(c: AsyncClient) -> str:
    r = await c.get("/api/v1/auth/session")
    return str(r.json()["user"]["id"])


async def detail(c: AsyncClient, iid: UUID) -> dict[str, Any]:
    r = await c.get(f"{B}/{iid}")
    assert r.status_code == 200, r.text
    return dict(r.json())


async def audits(kit: AuthKit, iid: UUID) -> list[AuditEventRecord]:
    async with AsyncSession(kit.app.state.engine) as s:
        return list(
            (
                await s.scalars(
                    select(AuditEventRecord)
                    .where(AuditEventRecord.target_id == str(iid))
                    .order_by(AuditEventRecord.occurred_at)
                )
            ).all()
        )


# --------------------------------------------------------------------------- auth & csrf


async def test_every_incident_route_requires_a_session(ikit: AuthKit) -> None:
    anon = ikit.client()
    iid = uuid4()
    for path in (
        B,
        f"{B}/summary",
        f"{B}/assignees",
        f"{B}/{iid}",
        f"{B}/{iid}/timeline",
        f"{B}/{iid}/evidence",
    ):
        assert (await anon.get(path)).status_code == 401
    for action in ("assign", "transition", "notes", "disposition", "severity"):
        assert (await anon.post(f"{B}/{iid}/{action}", json={})).status_code == 401


async def test_mutations_require_csrf_token_and_trusted_origin(ikit: AuthKit) -> None:
    iid = await make_incident(ikit)
    c = await ikit.login("admin")
    v = (await detail(c, iid))["version"]
    token = c.headers.pop("X-CSRF-Token")
    r = await c.post(f"{B}/{iid}/transition", json={"expected_version": v, "to_status": "triaged"})
    assert (r.status_code, r.json()["error"]) == (403, "csrf_failed")
    c.headers["X-CSRF-Token"] = "0" * 64
    r = await c.post(f"{B}/{iid}/transition", json={"expected_version": v, "to_status": "triaged"})
    assert (r.status_code, r.json()["error"]) == (403, "csrf_failed")
    c.headers["X-CSRF-Token"] = token
    c.headers["Origin"] = "https://evil.example"
    r = await c.post(f"{B}/{iid}/transition", json={"expected_version": v, "to_status": "triaged"})
    assert (r.status_code, r.json()["error"]) == (403, "csrf_origin")
    assert (await detail(await ikit.login("admin"), iid))["status"] == "new"


async def test_non_loopback_peer_is_refused(ikit: AuthKit) -> None:
    c = await ikit.login("admin")
    remote = ikit.client(peer="192.0.2.10")
    remote.cookies = c.cookies
    assert (await remote.get(B)).status_code == 403


# --------------------------------------------------------------------------- reads


async def test_list_detail_timeline_evidence(ikit: AuthKit) -> None:
    iid = await make_incident(ikit)
    c = await ikit.login("analyst")
    page = (await c.get(B, params={"limit": 100})).json()
    item = next(i for i in page["items"] if i["id"] == str(iid))
    assert item["status"] == "new"
    assert item["signal_count"] == 2
    assert item["score_basis"] == "heuristic"
    assert item["is_synthetic"] is True
    assert item["rule_id"] == "recon_to_ssh"
    assert item["assignee"] is None
    d = await detail(c, iid)
    assert "not a confirmed compromise" in d["summary_en"]
    assert {s["role"] for s in d["signals"]} == {"seed", "member"}
    assert next(x["id"] for x in d["score_breakdown"]["components"]) == "impact"
    assert {(e["value"], e["role"]) for e in d["entities"]} >= {
        ("10.50.0.66", "actor"),
        ("10.50.0.80", "target"),
    }
    assert d["allowed"]["assign"] == "claim"
    assert d["allowed"]["transitions"] == []
    tl = (await c.get(f"{B}/{iid}/timeline")).json()
    bases = {(e["kind"], e["time_basis"]) for e in tl["entries"]}
    assert ("observations", "event") in bases
    assert ("signal_detected", "processing") in bases
    assert ("incident_created", "processing") in bases
    ev = (await c.get(f"{B}/{iid}/evidence")).json()
    assert ev["chain"] == ["pcap", "engine_record", "network_event", "detection_signal", "incident"]
    assert len(ev["runs"]) == 1
    assert ev["runs"][0]["classification"] == "lab_fixture"
    assert all(s["observations"] for s in ev["signals"])
    obs = ev["signals"][0]["observations"][0]
    assert {"log_file", "line_number", "record_sha256", "run_id", "sensor_id"} <= set(obs)


async def test_filters_ordering_and_validation(ikit: AuthKit) -> None:
    iid = await make_incident(ikit, src="10.50.1.66")
    c = await ikit.login("admin")
    for params, present in [
        ({"status": "new"}, True),
        ({"status": "closed"}, False),
        ({"rule": "recon_to_ssh"}, True),
        ({"rule": "dga_to_beacon"}, False),
        ({"detector": "port_scan"}, True),
        ({"detector": "dga"}, False),
        ({"assignee": "unassigned"}, True),
        ({"assignee": "me"}, False),
        ({"origin": "lab_simulation"}, True),
        ({"origin": "derived"}, False),
        ({"since": "2026-03-01T08:00:00Z", "until": "2026-03-01T10:00:00Z"}, True),
        ({"since": "2027-01-01T00:00:00Z"}, False),
    ]:
        r = await c.get(B, params={**params, "limit": 100})
        assert r.status_code == 200, (params, r.text)
        assert (str(iid) in {i["id"] for i in r.json()["items"]}) is present, params
    bad = [
        {"since": "2026-03-02T00:00:00Z", "until": "2026-03-01T00:00:00Z"},
        {"status": "contained"},
        {"sort": "title; drop table incidents"},
        {"limit": "1000"},
        {"assignee": "someone"},
    ]
    for params in bad:
        assert (await c.get(B, params=params)).status_code == 422, params
    a = (await c.get(B, params={"sort": "risk_score", "limit": 100})).json()["items"]
    scores = [(x["risk_score"], x["id"]) for x in a]
    assert scores == sorted(scores, reverse=True)
    p1 = (await c.get(B, params={"limit": 1, "offset": 0})).json()
    p2 = (await c.get(B, params={"limit": 1, "offset": 1})).json()
    if p1["total"] > 1:
        assert p1["items"][0]["id"] != p2["items"][0]["id"]


# --------------------------------------------------------------------------- scope


async def test_analyst_cannot_see_incidents_from_hidden_sensors(ikit: AuthKit) -> None:
    hidden = await make_incident(ikit, hidden=True, src="10.50.2.66")
    analyst = await ikit.login("analyst")
    admin = await ikit.login("admin")
    assert (await admin.get(f"{B}/{hidden}")).status_code == 200
    ids = {i["id"] for i in (await analyst.get(B, params={"limit": 100})).json()["items"]}
    assert str(hidden) not in ids
    a_sum = (await analyst.get(f"{B}/summary")).json()
    adm_sum = (await admin.get(f"{B}/summary")).json()
    assert a_sum["total"] < adm_sum["total"]
    assert all(r["incident_id"] != str(hidden) for r in a_sum["recent_changes"])
    unknown = uuid4()
    for iid in (hidden, unknown):  # hidden and nonexistent are indistinguishable
        for path in ("", "/timeline", "/evidence"):
            r = await analyst.get(f"{B}/{iid}{path}")
            assert (r.status_code, r.json()) == (404, {"error": "not_found"})
        r = await analyst.post(
            f"{B}/{iid}/notes", json={"client_request_id": str(uuid4()), "body": "x"}
        )
        assert (r.status_code, r.json()) == (404, {"error": "not_found"})
        r = await analyst.post(
            f"{B}/{iid}/assign", json={"expected_version": 1, "assignee_id": await me(analyst)}
        )
        assert r.status_code == 404
    # The assignee directory is not disclosed to analysts.
    assert [u["id"] for u in (await analyst.get(f"{B}/assignees")).json()["items"]] == [
        await me(analyst)
    ]
    assert len((await admin.get(f"{B}/assignees")).json()["items"]) >= 2


# --------------------------------------------------------------------------- lifecycle


async def test_assignment_rules(ikit: AuthKit) -> None:
    iid = await make_incident(ikit, src="10.50.3.66")
    a1, a2, admin = (
        await ikit.login("analyst"),
        await ikit.login("analyst"),
        await ikit.login("admin"),
    )
    a1_id, a2_id = await me(a1), await me(a2)
    v = (await detail(a1, iid))["version"]
    r = await a2.post(f"{B}/{iid}/assign", json={"expected_version": v, "assignee_id": a1_id})
    assert (r.status_code, r.json()["error"]) == (403, "not_assignee")  # cannot assign others
    r = await a1.post(f"{B}/{iid}/assign", json={"expected_version": v, "assignee_id": a1_id})
    assert r.status_code == 200
    assert r.json()["assignee"]["id"] == a1_id
    v = r.json()["version"]
    assert r.json()["allowed"]["assign"] == "release"
    r = await a2.post(f"{B}/{iid}/assign", json={"expected_version": v, "assignee_id": a2_id})
    assert r.status_code == 403  # cannot take over a claimed incident
    r = await admin.post(f"{B}/{iid}/assign", json={"expected_version": v, "assignee_id": a1_id})
    assert (r.status_code, r.json()["error"]) == (409, "no_changes")
    name, _ = await ikit.user("analyst", active=False)
    async with AsyncSession(ikit.app.state.engine) as s:
        from agnobet_api.auth_models import User

        inactive = await s.scalar(select(User.id).where(User.username == name))
    r = await admin.post(
        f"{B}/{iid}/assign", json={"expected_version": v, "assignee_id": str(inactive)}
    )
    assert (r.status_code, r.json()["error"]) == (422, "assignee_invalid")
    r = await admin.post(f"{B}/{iid}/assign", json={"expected_version": v, "assignee_id": a2_id})
    assert r.status_code == 200
    assert r.json()["assignee"]["id"] == a2_id
    v = r.json()["version"]
    r = await a2.post(f"{B}/{iid}/assign", json={"expected_version": v, "assignee_id": None})
    assert r.status_code == 200
    assert r.json()["assignee"] is None


async def test_state_machine_and_dispositions(ikit: AuthKit) -> None:
    iid = await make_incident(ikit, src="10.50.4.66")
    a = await ikit.login("analyst")
    admin = await ikit.login("admin")
    v = (await detail(a, iid))["version"]

    async def go(c: AsyncClient, to: str, reason: str | None = None) -> Any:
        nonlocal v
        body: dict[str, Any] = {"expected_version": v, "to_status": to}
        if reason is not None:
            body["reason"] = reason
        r = await c.post(f"{B}/{iid}/transition", json=body)
        if r.status_code == 200:
            v = r.json()["version"]
        return r

    r = await go(a, "triaged")
    assert (r.status_code, r.json()["error"]) == (403, "not_assignee")  # must claim first
    r = await a.post(f"{B}/{iid}/assign", json={"expected_version": v, "assignee_id": await me(a)})
    v = r.json()["version"]
    assert (await go(a, "closed", "x")).json()["error"] == "invalid_transition"
    assert (await go(a, "contained")).status_code == 422  # no containment state exists
    assert (await go(a, "triaged")).status_code == 200
    assert (await go(a, "investigating")).status_code == 200
    r = await go(a, "resolved", "done")
    assert (r.status_code, r.json()["error"]) == (409, "disposition_required")
    r = await a.post(
        f"{B}/{iid}/disposition",
        json={"expected_version": v, "disposition": "benign_authorized", "reason": "approved scan"},
    )
    assert r.status_code == 200
    assert r.json()["disposition"] == "benign_authorized"
    v = r.json()["version"]
    assert r.json()["disposition_by"]["id"] == await me(a)
    assert (await go(a, "resolved")).json()["error"] == "reason_required"
    assert (await go(a, "resolved", "authorized vulnerability scan")).status_code == 200
    r = await a.post(
        f"{B}/{iid}/disposition",
        json={"expected_version": v, "disposition": "true_positive", "reason": "x"},
    )
    assert (r.status_code, r.json()["error"]) == (409, "incident_closed")
    r = await go(a, "closed", "ticket SEC-1 closed")
    assert r.status_code == 200
    assert r.json()["closure_reason"] == "ticket SEC-1 closed"
    assert r.json()["allowed"]["transitions"] == []  # analysts cannot reopen closed cases
    r = await go(a, "investigating", "new evidence")
    assert (r.status_code, r.json()["error"]) == (403, "forbidden")
    r = await go(admin, "investigating", "new evidence")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "investigating"
    assert body["disposition"] is None
    assert body["closure_reason"] is None
    tl = (await a.get(f"{B}/{iid}/timeline")).json()
    assert await me(a) in {u["id"] for u in tl["users"]}  # assignee name resolvable
    actions = [e["kind"] for e in tl["entries"]]
    for expected in ("assigned", "status_changed", "disposition_set", "reopened"):
        assert expected in actions


async def test_severity_override(ikit: AuthKit) -> None:
    iid = await make_incident(ikit, src="10.50.5.66")
    a, other = await ikit.login("analyst"), await ikit.login("analyst")
    d = await detail(a, iid)
    computed, v = d["computed_severity"], d["version"]
    r = await a.post(
        f"{B}/{iid}/severity", json={"expected_version": v, "severity": "critical", "reason": "x"}
    )
    assert r.status_code == 403  # not assigned
    v = (
        await a.post(f"{B}/{iid}/assign", json={"expected_version": v, "assignee_id": await me(a)})
    ).json()["version"]
    r = await a.post(
        f"{B}/{iid}/severity",
        json={"expected_version": v, "severity": "critical", "reason": "crown jewel"},
    )
    assert r.status_code == 200
    assert (
        r.json()["severity"],
        r.json()["computed_severity"],
        r.json()["severity_overridden"],
    ) == ("critical", computed, True)
    v = r.json()["version"]
    r = await other.post(
        f"{B}/{iid}/severity", json={"expected_version": v, "severity": "low", "reason": "x"}
    )
    assert r.status_code == 403
    r = await a.post(
        f"{B}/{iid}/severity", json={"expected_version": v, "severity": None, "reason": "revert"}
    )
    assert r.status_code == 200
    assert r.json()["severity"] == computed
    assert r.json()["severity_overridden"] is False


# --------------------------------------------------------------------------- concurrency


async def test_concurrent_updates_never_overwrite_silently(ikit: AuthKit) -> None:
    iid = await make_incident(ikit, src="10.50.6.66")
    a1, a2 = await ikit.login("admin"), await ikit.login("admin")
    v = (await detail(a1, iid))["version"]
    r1, r2 = await asyncio.gather(
        a1.post(f"{B}/{iid}/assign", json={"expected_version": v, "assignee_id": await me(a1)}),
        a2.post(f"{B}/{iid}/assign", json={"expected_version": v, "assignee_id": await me(a2)}),
    )
    codes = sorted([r1.status_code, r2.status_code])
    assert codes == [200, 409]
    loser = r1 if r1.status_code == 409 else r2
    assert loser.json()["error"] == "incident_conflict"
    # A replayed (stale) request is refused as well.
    again = await a1.post(f"{B}/{iid}/assign", json={"expected_version": v, "assignee_id": None})
    assert again.status_code == 409
    assert (await detail(a1, iid))["version"] == v + 1


# --------------------------------------------------------------------------- notes


async def test_notes_are_text_idempotent_and_bounded(ikit: AuthKit) -> None:
    iid = await make_incident(ikit, src="10.50.7.66")
    a = await ikit.login("analyst")  # notes need visibility only, not assignment
    xss = '<script>alert(1)</script><img src=x onerror=alert(2)> "quoted" & ok\nsecond line'
    rid = str(uuid4())
    r = await a.post(f"{B}/{iid}/notes", json={"client_request_id": rid, "body": xss})
    assert r.status_code == 201
    assert r.json()["body"] == xss
    assert r.json()["created"] is True
    again = await a.post(f"{B}/{iid}/notes", json={"client_request_id": rid, "body": xss})
    assert again.status_code == 200
    assert again.json()["id"] == r.json()["id"]
    assert again.json()["created"] is False
    clash = await a.post(f"{B}/{iid}/notes", json={"client_request_id": rid, "body": "other"})
    assert (clash.status_code, clash.json()["error"]) == (409, "note_conflict")
    notes = [
        e for e in (await a.get(f"{B}/{iid}/timeline")).json()["entries"] if e["kind"] == "note"
    ]
    assert [n["body"] for n in notes] == [xss]
    assert r.headers["content-type"].startswith("application/json")
    for body in ("", "   ", "a" * 4001, "bad\x00byte", "rtl\u202eoverride", "bell\x07"):
        r = await a.post(f"{B}/{iid}/notes", json={"client_request_id": str(uuid4()), "body": body})
        assert r.status_code == 422, repr(body[:10])
    r = await a.post(
        f"{B}/{iid}/notes", json={"client_request_id": str(uuid4()), "body": "x", "extra": 1}
    )
    assert r.status_code == 422
    big = await a.post(
        f"{B}/{iid}/notes",
        content=b'{"client_request_id": "'
        + str(uuid4()).encode()
        + b'", "body": "'
        + b"a" * 70_000
        + b'"}',
        headers={"Content-Type": "application/json"},
    )
    assert (big.status_code, big.json()["error"]) == (413, "payload_too_large")


async def test_chunked_oversized_body_is_refused(ikit: AuthKit) -> None:
    iid = await make_incident(ikit, src="10.50.8.66")
    a = await ikit.login("analyst")

    async def chunks() -> AsyncIterator[bytes]:
        yield b'{"client_request_id": "' + str(uuid4()).encode() + b'", "body": "'
        for _ in range(20):
            yield b"a" * 8192
        yield b'"}'

    r = await a.post(
        f"{B}/{iid}/notes", content=chunks(), headers={"Content-Type": "application/json"}
    )
    assert r.status_code == 413


# --------------------------------------------------------------------------- audit


async def test_every_mutation_is_audited_without_note_content(ikit: AuthKit) -> None:
    iid = await make_incident(ikit, src="10.50.9.66")
    a, other = await ikit.login("analyst"), await ikit.login("analyst")
    v = (await detail(a, iid))["version"]
    await other.post(
        f"{B}/{iid}/transition", json={"expected_version": v, "to_status": "triaged"}
    )  # denied
    await a.post(
        f"{B}/{iid}/assign", json={"expected_version": 999, "assignee_id": await me(a)}
    )  # conflict
    v = (
        await a.post(f"{B}/{iid}/assign", json={"expected_version": v, "assignee_id": await me(a)})
    ).json()["version"]
    await a.post(f"{B}/{iid}/transition", json={"expected_version": v, "to_status": "triaged"})
    marker = "note-content-must-not-be-audited"
    await a.post(f"{B}/{iid}/notes", json={"client_request_id": str(uuid4()), "body": marker})
    rows = await audits(ikit, iid)
    seen = {(r.action, r.outcome) for r in rows}
    assert ("incident.transition", "denied") in seen
    assert ("incident.assign", "failure") in seen
    assert ("incident.assign", "success") in seen
    assert ("incident.transition", "success") in seen
    assert ("incident.note.add", "success") in seen
    conflict = next(r for r in rows if r.action == "incident.assign" and r.outcome == "failure")
    assert conflict.details["reason"] == "incident_conflict"
    assert all(marker not in str(r.details) for r in rows)
    assert all(r.target_type == "incident" for r in rows)
