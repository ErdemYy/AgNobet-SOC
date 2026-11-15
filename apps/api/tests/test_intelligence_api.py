"""Threat-intelligence API: auth, RBAC, CSRF, refresh queueing, sensor scope,
secret non-disclosure, capability reporting. Dedicated scratch database;
indicators come from the real lab-fixture providers through the real worker."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID, uuid4

import pytest
from pydantic import SecretStr
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from agnobet_api.auth_models import SensorRecord
from agnobet_api.config import Settings
from agnobet_api.db import AuditEventRecord
from agnobet_api.sensor_ids import offline_sensor_id
from agnobet_correlator.labdata import LabRun, persist
from agnobet_intel.config import IntelSettings, load_config
from agnobet_intel.worker import IntelWorker

from .conftest import ORIGIN, AuthKit, _alembic

pytestmark = pytest.mark.integration
B = "/api/v1/intelligence"
HIDDEN = UUID("00000000-0000-4000-8000-00000000c0df")
SECRET = "otx-" + uuid4().hex  # random per run; must never appear in any response


@pytest.fixture(scope="module")
async def intel_settings() -> AsyncIterator[Settings]:
    if os.environ.get("AGNOBET_SKIP_INTEGRATION") == "1":
        pytest.skip("integration tests disabled via AGNOBET_SKIP_INTEGRATION=1")
    live = Settings()
    url = live.database_url.get_secret_value()
    name = f"agnobet_intapi_{uuid4().hex[:8]}"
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


@pytest.fixture(scope="module")
async def seeded(intel_settings: Settings) -> dict[str, UUID]:
    """Lab providers refreshed and matched against a visible and a hidden run."""
    engine = create_async_engine(intel_settings.database_url.get_secret_value())
    now = datetime.now(UTC)
    async with AsyncSession(engine) as s, s.begin():
        s.add(
            SensorRecord(
                id=offline_sensor_id("zeek"),
                name="zeek-offline",
                kind="zeek",
                mode="offline_pcap",
                enabled=True,
                analyst_visible=True,
                registered_at=now,
            )
        )
        s.add(
            SensorRecord(
                id=HIDDEN,
                name="hidden-remote",
                kind="zeek",
                mode="remote",
                enabled=True,
                analyst_visible=False,
                registered_at=now,
            )
        )
    visible = LabRun(f"api-visible-{uuid4().hex[:6]}")
    visible.observation("10.70.0.5", "203.0.113.20", at=10, dport=8080)
    hidden = LabRun(f"api-hidden-{uuid4().hex[:6]}")
    hidden.observation("10.71.0.5", "203.0.113.20", at=10, dport=8080)
    for o in hidden.observations:
        o["sensor_id"] = HIDDEN
    await persist(engine, visible)
    await persist(engine, hidden)
    settings = IntelSettings(_env_file=None, lab_fixture=True, otx_api_key=SecretStr(SECRET))
    w = IntelWorker(engine, settings, load_config())
    try:
        await w.acquire()
        for pid in ("lab-fixture", "lab-fixture-b"):
            assert (await w.refresh(pid)).status == "success"
        await w.match()
    finally:
        await w.close()
    async with engine.begin() as c:
        await c.execute(
            text(
                "INSERT INTO intel_vulnerabilities (cve_id, provider_id, vendor, product, name, "
                "date_added, short_description, required_action, known_ransomware_use, cwes, "
                "catalog_version, last_fetched_at) VALUES ('CVE-2026-114713', 'cisa-kev', "
                "'UnrealIRCd', 'UnrealIRCd', 'test', '2026-11-13', 'd', 'a', 'Unknown', "
                "ARRAY['CWE-140'], '2026.11.13', now()) ON CONFLICT DO NOTHING"
            )
        )
        ind = await c.scalar(text("SELECT id FROM intel_indicators WHERE value = '203.0.113.20'"))
    await engine.dispose()
    return {"visible_run": visible.id, "hidden_run": hidden.id, "indicator": UUID(str(ind))}


@pytest.fixture
async def ikit(intel_settings: Settings, seeded: dict[str, UUID]) -> AsyncIterator[AuthKit]:
    k = AuthKit(intel_settings)
    async with k.app.router.lifespan_context(k.app):
        yield k
        await k.close()


async def test_every_route_requires_a_session(ikit: AuthKit) -> None:
    anon = ikit.client()
    for path in (
        "/summary",
        "/indicators",
        f"/indicators/{uuid4()}",
        "/matches",
        "/providers",
        "/providers/lab-fixture",
        "/vulnerabilities",
    ):
        assert (await anon.get(B + path)).status_code == 401
    assert (await anon.post(f"{B}/providers/abusech-feodo/refresh")).status_code == 401


async def test_refresh_is_admin_only_csrf_protected_queued_and_audited(ikit: AuthKit) -> None:
    analyst = await ikit.login("analyst")
    r = await analyst.post(f"{B}/providers/abusech-feodo/refresh")
    assert (r.status_code, r.json()["error"]) == (403, "forbidden")
    admin = await ikit.login("admin")
    token = admin.headers.pop("X-CSRF-Token")
    r = await admin.post(f"{B}/providers/abusech-feodo/refresh")
    assert (r.status_code, r.json()["error"]) == (403, "csrf_failed")
    admin.headers["X-CSRF-Token"] = token
    r = await admin.post(f"{B}/providers/abusech-feodo/refresh")
    assert r.status_code == 202
    assert r.json()["status"] == "queued"
    again = await admin.post(f"{B}/providers/abusech-feodo/refresh")
    assert (again.status_code, again.json()["error"]) == (409, "refresh_in_progress")
    r = await admin.post(f"{B}/providers/abusech-threatfox/refresh")
    assert (r.status_code, r.json()["error"]) == (409, "provider_unconfigured")
    r = await admin.post(f"{B}/providers/no-such-provider/refresh")
    assert r.status_code == 404
    r = await admin.post(f"{B}/providers/..%2f..%2fadmin/refresh")
    assert r.status_code == 404
    async with AsyncSession(ikit.app.state.engine) as s:
        rows = (
            await s.scalars(
                select(AuditEventRecord).where(
                    AuditEventRecord.action.in_(["intel.provider.refresh", "access.denied"])
                )
            )
        ).all()
    seen = {(a.action, a.outcome) for a in rows}
    assert ("intel.provider.refresh", "success") in seen
    assert ("intel.provider.refresh", "failure") in seen
    assert ("access.denied", "denied") in seen  # the analyst attempt


async def test_providers_hide_configuration_from_analysts_and_never_expose_keys(
    ikit: AuthKit,
) -> None:
    analyst, admin = await ikit.login("analyst"), await ikit.login("admin")
    a = (await analyst.get(f"{B}/providers")).json()["items"]
    d = (await admin.get(f"{B}/providers")).json()["items"]
    by = {p["id"]: p for p in a}
    assert by["abusech-threatfox"]["status"] == "unconfigured"
    assert by["lab-fixture"]["status"] == "healthy"
    assert by["lab-fixture"]["is_synthetic"] is True
    assert by["abusech-feodo"]["license"] == "CC0-1.0"
    assert all(p["url"] is None and p["config_version"] is None for p in a)
    assert all(p["url"] for p in d)
    detail_a = (await analyst.get(f"{B}/providers/lab-fixture")).json()
    detail_d = (await admin.get(f"{B}/providers/lab-fixture")).json()
    assert detail_a["refreshes"] == []
    assert detail_d["refreshes"]
    assert detail_d["refreshes"][0]["rejections"]  # counted rejection reasons (admin only)
    for client in (analyst, admin):
        for path in (
            "/providers",
            "/providers/alienvault-otx",
            "/summary",
            "/indicators?limit=100",
        ):
            assert SECRET not in (await client.get(B + path)).text


async def test_indicators_detail_and_validation(ikit: AuthKit, seeded: dict[str, UUID]) -> None:
    c = await ikit.login("analyst")
    page = (await c.get(f"{B}/indicators", params={"limit": 100})).json()
    values = {i["value"] for i in page["items"]}
    assert {"203.0.113.20", "beacon-lab.test", "tunnel2c-lab.test"} <= values
    assert "203.0.113.30" not in values  # expired-only reputation is not "active"
    inactive = (await c.get(f"{B}/indicators", params={"status": "inactive", "limit": 100})).json()
    assert {"203.0.113.30", "198.51.100.40"} <= {i["value"] for i in inactive["items"]}
    d = (await c.get(f"{B}/indicators/{seeded['indicator']}")).json()
    assert d["providers"] == ["lab-fixture", "lab-fixture-b"]
    assert len(d["sources_detail"]) == 2
    assert "shared" in d["limitations"]["en"]
    assert d["matches_visible"] == 1  # the hidden-sensor match is not counted for analysts
    assert {e["kind"] for e in d["timeline"]} >= {"last_fetched", "first_matched_observation"}
    hostile = (await c.get(f"{B}/indicators", params={"q": "203.0.113.21"})).json()["items"]
    assert hostile[0]["classifications"] == [
        "<img src=x onerror=alert(1)>"
    ]  # data, rendered as text
    for bad in (
        {"q": "<script>"},
        {"q": "a' OR 1=1"},
        {"type": "email"},
        {"limit": "1000"},
        {"sort": "value; drop"},
    ):
        assert (await c.get(f"{B}/indicators", params=bad)).status_code == 422, bad
    assert (await c.get(f"{B}/indicators/{uuid4()}")).status_code == 404


async def test_matches_and_counts_follow_sensor_visibility(
    ikit: AuthKit, seeded: dict[str, UUID]
) -> None:
    analyst, admin = await ikit.login("analyst"), await ikit.login("admin")
    a = (await analyst.get(f"{B}/matches", params={"limit": 100})).json()
    d = (await admin.get(f"{B}/matches", params={"limit": 100})).json()
    a_runs = {m["run_id"] for m in a["items"]}
    d_runs = {m["run_id"] for m in d["items"]}
    assert str(seeded["hidden_run"]) not in a_runs
    assert str(seeded["hidden_run"]) in d_runs
    assert a["total"] < d["total"]
    m = next(m for m in a["items"] if m["run_id"] == str(seeded["visible_run"]))
    assert (m["field"], m["method"], m["indicator_value"]) == ("dst_ip", "exact", "203.0.113.20")
    assert {"log_file", "line_number", "record_sha256", "sensor_name", "engine"} <= set(m)
    assert m["signal_id"] is not None
    sa = (await analyst.get(f"{B}/summary")).json()
    sd = (await admin.get(f"{B}/summary")).json()
    assert sa["matches_total"] < sd["matches_total"]
    assert sa["intel_signals"] < sd["intel_signals"]
    assert all(r["run_id"] != str(seeded["hidden_run"]) for r in sa["recent_matches"])
    assert sa["indicators_active"] == sd["indicators_active"]  # feed data is not sensor-scoped
    assert sa["vulnerabilities"] == 1
    assert sa["stale_providers"] == [] or all(
        p["id"] != "lab-fixture" for p in sa["stale_providers"]
    )
    bad = await analyst.get(
        f"{B}/matches", params={"since": "2026-03-02T00:00:00Z", "until": "2026-03-01T00:00:00Z"}
    )
    assert bad.status_code == 422


async def test_vulnerability_catalog_and_capability(ikit: AuthKit) -> None:
    c = await ikit.login("analyst")
    v = (await c.get(f"{B}/vulnerabilities", params={"q": "cve-2026-114713"})).json()
    assert [x["cve_id"] for x in v["items"]] == ["CVE-2026-114713"]
    info = (await c.get("/api/v1/system/info")).json()
    caps = {x["id"]: x for x in info["capabilities"]}
    # Live dependencies are up in this test: built capabilities are implemented.
    for built in (
        "authentication",
        "behavioral_detection",
        "incident_correlation",
        "threat_intel_enrichment",
        "telemetry_read_api",
    ):
        assert caps[built]["status"] == "implemented", built
    assert caps["response_actions"]["status"] == "planned"
