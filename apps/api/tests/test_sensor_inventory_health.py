"""Registry projections backed by real loopback laboratory heartbeat evidence."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.auth_models import SensorRecord
from agnobet_api.lab_pki import LaboratoryPKI
from agnobet_api.sensor_connection import connection_state
from agnobet_api.sensor_connection_models import SensorHeartbeat
from agnobet_api.sensor_trust import trust_state
from agnobet_api.sensor_trust_models import SensorCredential

from .conftest import AuthKit
from .test_sensor_connection import endpoint as endpoint
from .test_sensor_connection import enrolled
from .test_sensor_connection import pki as pki


@pytest.mark.integration
async def test_registry_heartbeat_identity_and_role_scope(
    kit: AuthKit, pki: LaboratoryPKI, endpoint: str
) -> None:
    sensor, _, client = await enrolled(kit, pki, endpoint)
    async with client:
        response = await client.post(
            endpoint + "/sensor/v1/heartbeat",
            json={
                "sensor_id": str(sensor),
                "sequence": 1,
                "sent_at": datetime.now(UTC).isoformat(),
            },
        )
        assert response.status == 200
        await response.read()
        async with AsyncSession(kit.app.state.engine) as session:
            evidence = await session.get(SensorHeartbeat, sensor)
            credential = await session.scalar(
                select(SensorCredential).where(SensorCredential.sensor_id == sensor)
            )
            assert credential is not None
            assert evidence is not None
            credential.certificate_expires_at = datetime.now(UTC) - timedelta(seconds=1)
            assert (
                connection_state(evidence, credential, datetime.now(UTC))
                == "credential_unavailable"
            )
            record = await session.get(SensorRecord, sensor)
            assert record is not None
            assert trust_state(record, None, credential, datetime.now(UTC)) == "expired"
        admin = await kit.login("admin")
        analyst = await kit.login("analyst")
        detail = (await analyst.get(f"/api/v1/sensors/{sensor}")).json()
        assert detail["connection_state"] == "verified_recent"
        assert detail["last_authenticated_heartbeat_at"] is not None
        assert detail["observation_count"] == 0
        assert detail["last_traffic_at"] is None
        assert detail["trust_state"] == "enrolled"
        listing = (await analyst.get("/api/v1/sensors")).json()
        assert next(row for row in listing["items"] if row["id"] == str(sensor)) == detail
        route = f"/api/v1/sensors/{sensor}/operations"
        private = (await admin.get(route)).json()
        visible = (await analyst.get(route)).json()
        assert len(private["credential"]["certificate_sha256"]) == 64
        assert visible["credential"]["certificate_sha256"] is None
        assert visible["audit"] == []
        assert any(event["action"] == "sensor.heartbeat.accept" for event in private["audit"])

        control = f"/api/v1/admin/sensors/{sensor}"
        assert (await analyst.patch(control, json={"enabled": False})).status_code == 403
        disabled = await admin.patch(
            control, json={"enabled": False, "expected_updated_at": detail["updated_at"]}
        )
        assert disabled.status_code == 200
        assert disabled.json()["connection_state"] == "credential_unavailable"
        assert (
            disabled.json()["last_authenticated_heartbeat_at"]
            == detail["last_authenticated_heartbeat_at"]
        )
        async with client.post(
            endpoint + "/sensor/v1/heartbeat",
            json={
                "sensor_id": str(sensor),
                "sequence": 2,
                "sent_at": datetime.now(UTC).isoformat(),
            },
        ) as response:
            assert response.status == 403
            assert await response.json() == {"error": "sensor_authorization_refused"}
        after = (await admin.get(route)).json()
        assert after["last_authenticated_heartbeat_at"] == detail["last_authenticated_heartbeat_at"]
        assert any(event["action"] == "sensor.heartbeat.accept" for event in after["audit"])
        assert any(event["action"] == "sensor.update" for event in after["audit"])
