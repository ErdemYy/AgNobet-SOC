"""HTTP behaviour with dependencies genuinely unreachable (no mocks)."""

from __future__ import annotations

from httpx import AsyncClient

from agnobet_api.capabilities import REGISTRY, Probe, resolve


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


async def test_system_info_reports_unreachable_dependencies(offline_client: AsyncClient) -> None:
    """Dependencies genuinely down: built capabilities that need them are
    ``unavailable`` (never "implemented"), dependency-free ones stay implemented."""
    r = await offline_client.get("/api/v1/system/info")
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "AgNobet"
    assert body["api_version"] == "v1"
    # Schema 1.1 since Phase 1 (NetworkEvent.source, ssh kind); 1.0 payloads stay valid.
    assert body["schema_version"] == "1.1"
    caps = {c["id"]: c for c in body["capabilities"]}
    assert {c["id"] for c in body["capabilities"]} == {s.id for s in REGISTRY}
    assert caps["health_checks"]["status"] == "implemented"
    assert caps["data_contracts_v1"]["status"] == "implemented"
    for needs_db in (
        "authentication",
        "behavioral_detection",
        "incident_correlation",
        "telemetry_read_api",
        "threat_intel_enrichment",
        "audit_log_persistence",
    ):
        assert caps[needs_db]["status"] == "unavailable", needs_db
        assert caps[needs_db]["detail"] == "database_unavailable"
    for planned in (
        "traffic_ingestion",
        "ml_anomaly_signals",
        "response_actions",
        "sensor_enrollment",
    ):
        assert caps[planned]["status"] == "planned", planned
    # Worker/Docker dependencies cannot be seen by the API and say so.
    assert caps["behavioral_detection"]["runtime_check"] == "not_observable"
    assert "detection_worker" in caps["behavioral_detection"]["depends_on"]
    text = r.text
    for needle in ("127.0.0.1", "asyncpg", "redis://", "Errno"):
        assert needle not in text


def _probe(**over: object) -> Probe:
    base: dict[str, object] = {
        "deps": {"database": True, "redis": True},
        "telemetry_access": "local_only",
        "intel_providers_enabled": 1,
    }
    base.update(over)
    return Probe(**base)  # type: ignore[arg-type]


def test_capability_resolution_follows_configuration_and_dependencies() -> None:
    def status(p: Probe) -> dict[str, tuple[str, str | None]]:
        return {c.id: (c.status, c.detail) for c in resolve(p)}

    up = status(_probe())
    for built in (
        "authentication",
        "rbac",
        "behavioral_detection",
        "incident_correlation",
        "telemetry_read_api",
        "threat_intel_enrichment",
        "offline_pcap_analysis",
    ):
        assert up[built] == ("implemented", None), built
    assert up["response_actions"] == ("planned", None)

    off = status(_probe(telemetry_access="disabled"))
    assert off["telemetry_read_api"] == ("disabled", "telemetry_access_disabled")
    assert off["incident_management_api"] == ("disabled", "telemetry_access_disabled")
    assert off["behavioral_detection"][0] == "implemented"

    no_intel = status(_probe(intel_providers_enabled=0))
    assert no_intel["threat_intel_enrichment"] == ("disabled", "no_provider_enabled")

    no_redis = status(_probe(deps={"database": True, "redis": False}))
    assert no_redis["authentication"] == ("unavailable", "redis_unavailable")
    assert no_redis["behavioral_detection"] == ("unavailable", "redis_unavailable")
    assert no_redis["incident_correlation"] == ("implemented", None)  # PostgreSQL only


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
    telemetry = "/api/v1/telemetry"
    assert set(spec["paths"]) == {
        "/health/live",
        "/health/ready",
        "/api/v1/system/info",
        # Phase 1: read-only telemetry routes (all GET, local-only).
        f"{telemetry}/events",
        f"{telemetry}/events/{{event_id}}",
        f"{telemetry}/runs",
        f"{telemetry}/runs/{{run_id}}",
        f"{telemetry}/summary",
        f"{telemetry}/health",
        # Phase 2A: authentication, administration and the sensor registry.
        "/api/v1/auth/login",
        "/api/v1/auth/logout",
        "/api/v1/auth/session",
        "/api/v1/admin/users",
        "/api/v1/admin/users/{user_id}",
        "/api/v1/admin/users/{user_id}/password",
        "/api/v1/admin/users/{user_id}/sessions",
        "/api/v1/admin/users/{user_id}/sessions/revoke",
        "/api/v1/admin/audit",
        "/api/v1/admin/sensors",
        "/api/v1/admin/sensors/{sensor_id}",
        "/api/v1/sensors",
        "/api/v1/sensors/{sensor_id}",
        # Phase 4C and 5A: protected evidence reads and local-only sensor preparation.
        "/api/v1/visualization/observations",
        "/api/v1/sensors/{sensor_id}/operations",
        "/api/v1/admin/sensors/{sensor_id}/enrollments",
        "/api/v1/admin/sensors/{sensor_id}/enrollments/approve",
        "/api/v1/admin/sensors/{sensor_id}/credentials/revoke",
        "/api/v1/admin/operations",
        "/api/v1/admin/operations/audit/checkpoint",
        "/api/v1/admin/operations/recovery/receipts",
        "/api/v1/admin/operations/retention/preview",
        # Phase 2B: read-only detection signals (all GET, same gates as telemetry).
        "/api/v1/detections/signals",
        "/api/v1/detections/signals/{signal_id}",
        "/api/v1/detections/summary",
        "/api/v1/detections/detectors",
        # Phase 2C: incident case management (same gates; writes are analyst actions).
        "/api/v1/incidents",
        "/api/v1/incidents/summary",
        "/api/v1/incidents/assignees",
        "/api/v1/incidents/{incident_id}",
        "/api/v1/incidents/{incident_id}/timeline",
        "/api/v1/incidents/{incident_id}/evidence",
        "/api/v1/incidents/{incident_id}/assign",
        "/api/v1/incidents/{incident_id}/transition",
        "/api/v1/incidents/{incident_id}/notes",
        "/api/v1/incidents/{incident_id}/disposition",
        "/api/v1/incidents/{incident_id}/severity",
        # Phase 3A: threat intelligence (reads for every user; refresh queueing is admin-only).
        "/api/v1/intelligence/summary",
        "/api/v1/intelligence/providers",
        "/api/v1/intelligence/providers/{provider_id}",
        "/api/v1/intelligence/providers/{provider_id}/refresh",
        "/api/v1/intelligence/indicators",
        "/api/v1/intelligence/indicators/{indicator_id}",
        "/api/v1/intelligence/matches",
        "/api/v1/intelligence/vulnerabilities",
        # Phase 3B: machine learning (reads; activate/retire are admin-only, no upload).
        "/api/v1/ml/health",
        "/api/v1/ml/shadow",
        "/api/v1/ml/models",
        "/api/v1/ml/models/{model_id}",
        "/api/v1/ml/models/{model_id}/activate",
        "/api/v1/ml/models/{model_id}/retire",
        "/api/v1/ml/evaluations",
        "/api/v1/ml/inferences",
        "/api/v1/ml/inferences/{inference_id}",
        "/api/v1/ml/drift",
        "/api/v1/ml/anomalies",
    }
    # Telemetry stays read-only; writes exist only for auth and administration.
    for path, ops in spec["paths"].items():
        if path.startswith((telemetry, "/api/v1/sensors", "/api/v1/detections")):
            assert set(ops) == {"get"}, path
    # Incidents: reads are GET; the five analyst actions are POST; nothing deletes.
    writes = {"assign", "transition", "notes", "disposition", "severity"}
    for path, ops in spec["paths"].items():
        if path.startswith("/api/v1/incidents"):
            expected = {"post"} if path.rsplit("/", 1)[-1] in writes else {"get"}
            assert set(ops) == expected, path
    # Intelligence: the only write queues a refresh; nothing modifies feed data via HTTP.
    for path, ops in spec["paths"].items():
        if path.startswith("/api/v1/intelligence"):
            expected = {"post"} if path.endswith("/refresh") else {"get"}
            assert set(ops) == expected, path
    # ML: the only writes are the two gated status changes; models are never uploaded.
    for path, ops in spec["paths"].items():
        if path.startswith("/api/v1/ml"):
            expected = {"post"} if path.endswith(("/activate", "/retire")) else {"get"}
            assert set(ops) == expected, path
