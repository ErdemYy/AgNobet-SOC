"""Pipeline -> FastAPI: events persisted by the consumer are served by the
read-only telemetry API (REAL PostgreSQL + Redis, in-process ASGI app)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_api.auth import Principal, require_user
from agnobet_api.config import Settings
from agnobet_api.main import create_app
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.normalize import sensor_id
from agnobet_ingest.streams import StreamConsumer, publish_events
from agnobet_schema import NetworkEvent
from agnobet_schema.models import SensorKind

from .conftest import RunFactory, golden_events

pytestmark = pytest.mark.integration
T = "/api/v1/telemetry"
ZEEK_SENSOR = sensor_id(SensorKind.ZEEK)


@pytest.fixture
async def stored_run(
    db: AsyncEngine, redis: Redis, ingest_settings: IngestSettings, runs: RunFactory
) -> UUID:
    run_id = await runs.create(expected=24)
    await publish_events(redis, ingest_settings, golden_events(run_id))
    stats = await StreamConsumer(redis, db, ingest_settings).run(until_idle=True)
    assert stats.persisted == 24
    return run_id


@pytest.fixture
async def api(live_settings: Settings) -> AsyncIterator[AsyncClient]:
    """In-process API acting as an authenticated ADMIN (full telemetry scope).

    These tests verify pipeline -> API *data* correctness; authentication and
    authorization are covered by ``apps/api/tests/test_auth.py`` / ``test_rbac.py``.
    The override replaces only the session lookup; loopback and Host checks
    still apply.
    """
    app = create_app(live_settings)
    now = datetime.now(UTC)
    admin = Principal(
        user_id=uuid4(), username="pipeline-test", display_name="Pipeline test", role="admin",
        session_id="0" * 64, csrf_token="0" * 64, idle_expires_at=now, absolute_expires_at=now,
    )  # fmt: skip
    app.dependency_overrides[require_user] = lambda: admin
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app, client=("127.0.0.1", 5555))
        async with AsyncClient(transport=transport, base_url="http://127.0.0.1") as c:
            yield c


async def _all(api: AsyncClient, query: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    cursor = None
    for _ in range(50):
        url = f"{T}/events?{query}&limit=5" + (f"&cursor={cursor}" if cursor else "")
        r = await api.get(url)
        assert r.status_code == 200, r.text
        body = r.json()
        items += body["items"]
        cursor = body["next_cursor"]
        if not cursor:
            return items
    raise AssertionError("pagination did not terminate")


async def test_events_paginate_completely_and_in_order(api: AsyncClient, stored_run: UUID) -> None:
    items = await _all(api, f"run_id={stored_run}")
    assert len(items) == 24
    assert len({i["id"] for i in items}) == 24
    keys = [(i["observed_at"], i["id"]) for i in items]
    assert keys == sorted(keys, reverse=True)
    assert {(i["origin"], i["is_synthetic"]) for i in items} == {("lab_simulation", True)}


def _expected(run_id: UUID, pred: Callable[[NetworkEvent], bool]) -> set[str]:
    """Independent in-memory answer computed from the same golden events."""
    return {str(e.id) for e in golden_events(run_id) if pred(e)}


SINCE = datetime(2026, 1, 15, 10, 0, 0, 200000, tzinfo=UTC)
UNTIL = datetime(2026, 1, 15, 10, 0, 0, 300000, tzinfo=UTC)
FILTERS: list[tuple[str, Callable[[NetworkEvent], bool]]] = [
    ("engine=suricata", lambda e: e.source is not None and e.source.engine.value == "suricata"),
    ("engine=zeek", lambda e: e.source is not None and e.source.engine.value == "zeek"),
    ("kind=ids_alert", lambda e: e.kind.value == "ids_alert"),
    ("kind=dns", lambda e: e.kind.value == "dns"),
    ("kind=tls", lambda e: e.kind.value == "tls"),
    ("app_protocol=ssh", lambda e: e.app_protocol == "ssh"),
    ("transport=icmp", lambda e: e.transport.value == "icmp"),
    ("ip=fd00:20::53", lambda e: "fd00:20::53" in (str(e.src_ip), str(e.dst_ip))),
    ("since=2026-01-15T10:00:00.2Z", lambda e: e.observed_at >= SINCE),
    (
        "since=2026-01-15T10:00:00.2Z&until=2026-01-15T10:00:00.3Z",
        lambda e: SINCE <= e.observed_at <= UNTIL,
    ),
    ("kind=flow&engine=zeek", lambda e: e.kind.value == "flow" and e.sensor_id == ZEEK_SENSOR),
]


@pytest.mark.parametrize(("query", "pred"), FILTERS, ids=[q for q, _ in FILTERS])
async def test_filters_match_independent_computation(
    api: AsyncClient, stored_run: UUID, query: str, pred: Callable[[NetworkEvent], bool]
) -> None:
    expected = _expected(stored_run, pred)
    assert expected, f"filter {query} selects nothing in the golden data"
    items = await _all(api, f"run_id={stored_run}&{query}")
    assert {i["id"] for i in items} == expected


async def test_alert_detail_has_source_and_provenance(api: AsyncClient, stored_run: UUID) -> None:
    [alert] = await _all(api, f"run_id={stored_run}&kind=ids_alert")
    assert alert["alert_signature"] == "AGNOBET FIXTURE canary URI (harmless local test rule)"
    r = await api.get(f"{T}/events/{alert['id']}")
    assert r.status_code == 200
    d = r.json()
    assert d["schema_version"] == "1.1"
    assert d["source"]["log_file"] == "eve.json"
    assert d["source"]["engine_version"] == "8.0.8"
    assert d["source"]["evidence_path"] == f"runs/{stored_run.hex}/suricata/eve.json"
    assert d["provenance"]["origin"] == "lab_simulation"
    assert d["provenance"]["is_synthetic"] is True
    assert d["attributes"]["alert.signature_id"] == 9000001
    assert not any("payload" in k for k in d["attributes"])


async def test_unknown_event_404(api: AsyncClient) -> None:
    r = await api.get(f"{T}/events/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
    assert r.json() == {"error": "not_found"}


async def test_runs_and_summary(api: AsyncClient, stored_run: UUID) -> None:
    r = await api.get(f"{T}/runs/{stored_run}")
    assert r.status_code == 200
    run = r.json()
    assert run["status"] == "persisted"
    assert run["persisted_events"] == 24
    assert run["classification"] == "lab_fixture"

    listing = (await api.get(f"{T}/runs?limit=100")).json()
    assert stored_run in {UUID(i["id"]) for i in listing["items"]}

    s = (await api.get(f"{T}/summary")).json()
    assert s["total_events"] >= 24
    assert s["synthetic_events"] <= s["total_events"]
    assert s["runs_total"] >= 1


async def test_health_connected(api: AsyncClient, stored_run: UUID) -> None:
    h = (await api.get(f"{T}/health")).json()
    assert h["state"] == "connected"
    assert h["database"] == "up"
    assert h["stream"]["reachable"] is True
    assert h["total_events"] >= 24
