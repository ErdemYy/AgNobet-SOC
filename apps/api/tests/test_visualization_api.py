"""Read-only visualization contract on the existing isolated incident fixture."""

from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.detection_models import DetectionSignalRecord
from agnobet_api.intel_models import IntelIndicator, IntelMatch
from agnobet_api.telemetry_models import NetworkObservation
from agnobet_api.visualization import address_class

from .conftest import AuthKit
from .test_incidents_api import (
    ikit as ikit,
)
from .test_incidents_api import (
    incident_settings as incident_settings,
)
from .test_incidents_api import (
    make_incident,
)

B = "/api/v1/visualization/observations"


@pytest.mark.parametrize(
    ("ip", "synthetic", "expected"),
    [
        ("8.8.8.8", False, "public_unknown"),
        ("8.8.8.8", True, "laboratory"),
        ("10.0.0.1", False, "private"),
        ("203.0.113.1", True, "laboratory"),
        ("::1", False, "reserved"),
    ],
)
def test_no_address_class_invents_a_location(ip: str, synthetic: bool, expected: str) -> None:
    assert address_class(ip, synthetic) == expected


@pytest.mark.integration
async def test_auth_local_policy_and_read_only(ikit: AuthKit) -> None:
    assert (await ikit.client().get(B)).status_code == 401
    signed = await ikit.login("admin")
    remote = ikit.client(peer="192.0.2.1")
    remote.cookies = signed.cookies
    assert (await remote.get(B)).status_code == 403
    assert (await signed.post(B)).status_code == 405


@pytest.mark.integration
async def test_evidence_membership_pagination_and_replay(ikit: AuthKit) -> None:
    iid = await make_incident(ikit)
    client = await ikit.login("analyst")
    async with AsyncSession(ikit.app.state.engine) as s:
        before = await s.scalar(select(func.count()).select_from(DetectionSignalRecord))
    params: dict[str, str | int] = {"incident_id": str(iid), "limit": 2}
    first = await client.get(B, params=params)
    assert first.status_code == 200, first.text
    data = first.json()
    assert data == (await client.get(B, params=params)).json()
    assert data["geography"] == "unavailable"
    assert data["limit"] == 2
    assert len(data["observations"]) == 2
    assert data["next_cursor"] is not None
    ids = {r["id"] for r in data["observations"]}
    assert all(set(s["event_ids"]) <= ids for s in data["signals"])
    assert str(iid) in {i["id"] for i in data["incidents"]}
    assert all(r["src_class"] == "laboratory" for r in data["observations"])
    assert all("latitude" not in r and "longitude" not in r for r in data["observations"])
    second = (await client.get(B, params={**params, "cursor": data["next_cursor"]})).json()
    assert not ids.intersection(r["id"] for r in second["observations"])
    async with AsyncSession(ikit.app.state.engine) as s:
        rows = (
            await s.scalars(select(NetworkObservation).where(NetworkObservation.id.in_(ids)))
        ).all()
        assert {str(r.id) for r in rows} == ids
        assert {r.record_sha256 for r in rows} == {r["record_sha256"] for r in data["observations"]}
        assert await s.scalar(select(func.count()).select_from(DetectionSignalRecord)) == before


@pytest.mark.integration
async def test_investigation_joins_respect_both_endpoint_scopes(ikit: AuthKit) -> None:
    incident_id = await make_incident(ikit)
    analyst = await ikit.login("analyst")
    admin = await ikit.login("admin")
    cases, signals = "/api/v1/incidents", "/api/v1/detections/signals"
    chain = (await analyst.get(f"{cases}/{incident_id}/evidence")).json()
    member = next(item for item in chain["signals"] if item["observations"])
    signal_id = member["id"]
    event_id = member["observations"][0]["id"]

    assert (await ikit.client().get(signals, params={"event_id": event_id})).status_code == 401
    related = await analyst.get(signals, params={"event_id": event_id})
    assert related.status_code == 200
    assert signal_id in {item["id"] for item in related.json()["items"]}
    joined = await analyst.get(cases, params={"signal_id": signal_id})
    assert joined.status_code == 200
    assert str(incident_id) in {item["id"] for item in joined.json()["items"]}
    for route, key in [(cases, "signal_id"), (signals, "event_id")]:
        assert (await analyst.get(route, params={key: str(uuid4())})).json()["total"] == 0

    hidden_id = await make_incident(ikit, hidden=True, src="10.59.0.67")
    hidden = (await admin.get(f"{cases}/{hidden_id}/evidence")).json()["signals"][0]
    hidden_event = hidden["observations"][0]["id"]
    assert hidden["id"] not in {
        item["id"]
        for item in (await analyst.get(signals, params={"event_id": hidden_event})).json()["items"]
    }
    assert (await analyst.get(cases, params={"signal_id": hidden["id"]})).json()["total"] == 0
    assert (await admin.get(cases, params={"signal_id": hidden["id"]})).json()["total"] > 0


@pytest.mark.integration
async def test_hidden_sensors_and_cases_do_not_leak(ikit: AuthKit) -> None:
    iid = await make_incident(ikit, hidden=True, src="10.59.0.66")
    analyst = await ikit.login("analyst")
    assert (await analyst.get(B, params={"incident_id": str(iid)})).status_code == 404
    assert (await analyst.get(B, params={"incident_id": str(uuid4())})).status_code == 404
    data = (await analyst.get(B)).json()
    # The fixture hides signal membership, not the independently visible observations.
    assert str(iid) not in str(data)
    async with AsyncSession(ikit.app.state.engine) as s, s.begin():
        await s.execute(
            update(NetworkObservation)
            .where(NetworkObservation.src_ip == "10.59.0.66")
            .values(sensor_id="00000000-0000-4000-8000-00000000c0de")
        )
    assert "10.59.0.66" not in str((await analyst.get(B)).json())
    hidden = (
        await analyst.get(B, params={"sensor_id": "00000000-0000-4000-8000-00000000c0de"})
    ).json()
    assert (
        hidden["observations"]
        == hidden["signals"]
        == hidden["incidents"]
        == hidden["matches"]
        == []
    )
    assert hidden["next_cursor"] is None
    admin = await ikit.login("admin")
    visible = await admin.get(B, params={"incident_id": str(iid)})
    assert visible.status_code == 200
    assert visible.json()["observations"]


@pytest.mark.integration
async def test_filters_and_validation(ikit: AuthKit) -> None:
    iid = await make_incident(ikit)
    client = await ikit.login("admin")
    for params in (
        {"limit": 501},
        {"cursor": "broken"},
        {"sensor_id": "bad"},
        {"protocol": "tcp; DROP TABLE"},
        {"since": "2026-02-02T00:00:00Z", "until": "2026-02-01T00:00:00Z"},
        {"since": "2020-01-01T00:00:00Z", "until": "2026-01-01T00:00:00Z"},
    ):
        assert (await client.get(B, params=params)).status_code == 422
    empty = (await client.get(B, params={"incident_id": str(iid), "protocol": "icmp"})).json()
    assert empty["observations"] == []
    page = (await client.get(B, params={"incident_id": str(iid), "protocol": "tcp"})).json()
    assert page["observations"]
    assert all(r["transport"] == "tcp" for r in page["observations"])
    severity = page["signals"][0]["severity"]
    filtered = (await client.get(B, params={"incident_id": str(iid), "severity": severity})).json()
    assert filtered["observations"]
    covered = {e for s in filtered["signals"] if s["severity"] == severity for e in s["event_ids"]}
    assert {r["id"] for r in filtered["observations"]} <= covered

    event = page["observations"][0]
    stamp = datetime.fromisoformat(event["observed_at"])
    eastern = stamp.astimezone(timezone(timedelta(hours=-5))).isoformat()
    for route, id_key in [(B, "observations"), ("/api/v1/telemetry/events", "items")]:
        bounds = {"since": stamp.isoformat(), "until": eastern}
        exact = await client.get(route, params=bounds)
        assert exact.status_code == 200
        assert event["id"] in {r["id"] for r in exact.json()[id_key]}
        reverse = await client.get(
            route, params={**bounds, "since": (stamp + timedelta(microseconds=1)).isoformat()}
        )
        assert reverse.status_code == 422


@pytest.mark.integration
async def test_intelligence_is_exact_observation_context_and_sensor_scoped(ikit: AuthKit) -> None:
    iid = await make_incident(ikit)
    client = await ikit.login("analyst")
    params = {"incident_id": str(iid)}
    first = (await client.get(B, params=params)).json()["observations"][0]
    now = datetime.now(UTC)
    indicator_id, match_id = uuid4(), uuid4()
    async with AsyncSession(ikit.app.state.engine) as s, s.begin():
        s.add(
            IntelIndicator(
                id=indicator_id,
                type="domain",
                value=f"{indicator_id.hex}.test",
                value_inet=None,
                matchable=True,
                created_at=now,
                updated_at=now,
            )
        )
        await s.flush()
        s.add(
            IntelMatch(
                id=match_id,
                indicator_id=indicator_id,
                observation_id=first["id"],
                field="dns_query",
                observed_value="fixture.test",
                method="exact",
                status="active",
                matched_at=now,
                observed_at=now,
                sensor_id=first["sensor_id"],
                run_id=first["run_id"],
                origin="lab_simulation",
                is_synthetic=True,
                providers=["lab-fixture"],
                active_sources=1,
            )
        )
    page = (await client.get(B, params=params)).json()
    match = next(m for m in page["matches"] if m["id"] == str(match_id))
    assert match["observation_id"] == first["id"]
    async with AsyncSession(ikit.app.state.engine) as s, s.begin():
        await s.execute(
            update(IntelMatch)
            .where(IntelMatch.id == match_id)
            .values(sensor_id="00000000-0000-4000-8000-00000000c0de")
        )
    assert str(match_id) not in str((await client.get(B, params=params)).json())
