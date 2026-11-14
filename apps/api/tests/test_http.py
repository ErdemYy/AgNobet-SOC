"""HTTP behaviour with dependencies genuinely unreachable (no mocks)."""

from __future__ import annotations

from httpx import AsyncClient

from agnobet_api.routes import CAPABILITIES


async def test_live_ok_without_dependencies(offline_client: AsyncClient) -> None:
    r = await offline_client.get("/health/live")
    assert r.status_code == 200
    assert r.json()["status"] == "alive"


async def test_ready_reports_unreachable_dependencies(offline_client: AsyncClient) -> None:
    r = await offline_client.get("/health/ready")
    assert r.status_code == 503
    body = r.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["database"]["status"] == "down"
    assert body["checks"]["redis"]["status"] == "down"
    assert r.headers["cache-control"] == "no-store"


async def test_ready_leaks_no_connection_details(offline_client: AsyncClient) -> None:
    text = (await offline_client.get("/health/ready")).text
    for needle in ("127.0.0.1", "asyncpg", "postgresql", "redis://", "u:p", "Errno", "refused"):
        assert needle not in text


async def test_system_info(offline_client: AsyncClient) -> None:
    r = await offline_client.get("/api/v1/system/info")
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "AgNobet"
    assert body["api_version"] == "v1"
    assert body["schema_version"] == "1.0"
    ids = {c["id"]: c["status"] for c in body["capabilities"]}
    assert ids["health_checks"] == "implemented"
    # No detection capability may be advertised before it exists.
    for planned in (
        "traffic_ingestion",
        "behavioral_detection",
        "ml_anomaly_signals",
        "authentication",
    ):
        assert ids[planned] == "planned"
    assert len(ids) == len(CAPABILITIES)


async def test_security_headers_and_request_id(offline_client: AsyncClient) -> None:
    r = await offline_client.get("/health/live", headers={"X-Request-ID": "abc12345-test"})
    assert r.headers["x-request-id"] == "abc12345-test"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    bad = await offline_client.get("/health/live", headers={"X-Request-ID": "<script>"})
    assert bad.headers["x-request-id"] != "<script>"


async def test_cors_allow_list(offline_client: AsyncClient) -> None:
    ok = await offline_client.get("/health/live", headers={"Origin": "http://localhost:3000"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    evil = await offline_client.get("/health/live", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in evil.headers


async def test_unknown_route_generic_error(offline_client: AsyncClient) -> None:
    r = await offline_client.get("/admin")
    assert r.status_code == 404
    assert r.json() == {"error": "not_found"}


async def test_docs_hidden_outside_development(offline_client: AsyncClient) -> None:
    assert (await offline_client.get("/docs")).status_code == 404
    assert (await offline_client.get("/openapi.json")).status_code == 404


async def test_docs_available_in_development(dev_client: AsyncClient) -> None:
    assert (await dev_client.get("/docs")).status_code == 200
    spec = (await dev_client.get("/openapi.json")).json()
    assert set(spec["paths"]) == {"/health/live", "/health/ready", "/api/v1/system/info"}
