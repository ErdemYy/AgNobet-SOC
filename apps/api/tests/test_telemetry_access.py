"""Telemetry API access policy and input validation (no dependencies needed).

Host allow-list (DNS-rebinding protection), loopback-only telemetry, fail-closed
``disabled`` mode, and the fact that forwarded headers grant nothing.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from agnobet_api.config import Settings
from agnobet_api.main import create_app

T = "/api/v1/telemetry"
TEST_BASE_URL = "http://127.0.0.1"  # on the default Host allow-list


async def _client(
    settings: Settings, client: tuple[str, int] = ("127.0.0.1", 5555), base: str = TEST_BASE_URL
) -> AsyncIterator[AsyncClient]:
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app, client=client)
        async with AsyncClient(transport=transport, base_url=base) as c:
            yield c


@pytest.fixture
async def local(unreachable_settings: Settings) -> AsyncIterator[AsyncClient]:
    async for c in _client(unreachable_settings):
        yield c


@pytest.fixture
async def remote(unreachable_settings: Settings) -> AsyncIterator[AsyncClient]:
    async for c in _client(unreachable_settings, client=("203.0.113.7", 40000)):
        yield c


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "127.0.0.1:8000", "localhost:8000"])
async def test_allowed_hosts(local: AsyncClient, host: str) -> None:
    r = await local.get("/health/live", headers={"Host": host})
    assert r.status_code == 200


@pytest.mark.parametrize(
    "host", ["testserver", "evil.example", "127.0.0.1.evil.example", "192.168.1.5", "[::1]"]
)
async def test_unexpected_host_rejected(local: AsyncClient, host: str) -> None:
    r = await local.get(f"{T}/summary", headers={"Host": host})
    assert r.status_code == 400


async def test_forwarded_host_does_not_bypass(local: AsyncClient) -> None:
    r = await local.get(
        f"{T}/summary",
        headers={
            "Host": "evil.example",
            "X-Forwarded-Host": "localhost",
            "Forwarded": "host=localhost",
        },
    )
    assert r.status_code == 400


@pytest.mark.parametrize(
    "path",
    ["/events", "/events/00000000-0000-0000-0000-000000000000", "/runs", "/summary", "/health"],
)
async def test_non_loopback_client_refused(remote: AsyncClient, path: str) -> None:
    r = await remote.get(T + path)
    assert r.status_code == 403
    assert r.json() == {"error": "local_access_only"}


async def test_forwarded_for_does_not_grant_local_access(remote: AsyncClient) -> None:
    r = await remote.get(
        f"{T}/summary", headers={"X-Forwarded-For": "127.0.0.1", "X-Real-IP": "127.0.0.1"}
    )
    assert r.status_code == 403


async def test_health_routes_stay_public_for_remote(remote: AsyncClient) -> None:
    assert (await remote.get("/health/live")).status_code == 200


async def test_disabled_mode_fails_closed(unreachable_settings: Settings) -> None:
    settings = unreachable_settings.model_copy(update={"telemetry_access": "disabled"})
    async for c in _client(settings):
        for path in ("/events", "/runs", "/summary", "/health"):
            r = await c.get(T + path)
            assert r.status_code == 503
            assert r.json() == {"error": "telemetry_disabled"}


async def test_write_methods_not_allowed(local: AsyncClient) -> None:
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        r = await local.request(method, f"{T}/events")
        assert r.status_code == 405


async def test_health_reports_disconnected_when_dependencies_down(local: AsyncClient) -> None:
    r = await local.get(f"{T}/health")
    assert r.status_code == 200
    body = r.json()
    assert body["state"] == "disconnected"
    assert body["database"] == "down"
    assert body["stream"]["reachable"] is False
    assert body["mode"] == "offline_pcap"
    assert "127.0.0.1:1" not in r.text
    assert "asyncpg" not in r.text


@pytest.mark.parametrize(
    ("query", "error"),
    [
        ("cursor=@@@", "invalid_cursor"),
        ("cursor=" + "bm90LWEtY3Vyc29y", "invalid_cursor"),
        ("since=2026-02-01T00:00:00Z&until=2026-01-01T00:00:00Z", "invalid_time_range"),
        ("engine=snort", "validation_error"),
        ("kind=attack", "validation_error"),
        ("limit=1000", "validation_error"),
        ("ip=not-an-ip", "validation_error"),
        ("app_protocol=DROP%20TABLE", "validation_error"),
        ("since=2026-01-01T00:00:00", "validation_error"),  # naive datetime refused
    ],
)
async def test_query_validation(local: AsyncClient, query: str, error: str) -> None:
    r = await local.get(f"{T}/events?{query}")
    assert r.status_code == 422
    assert r.json()["error"] == error
    assert "DROP" not in r.text  # submitted values are never echoed


async def test_invalid_uuid_path(local: AsyncClient) -> None:
    r = await local.get(f"{T}/events/not-a-uuid")
    assert r.status_code == 422
