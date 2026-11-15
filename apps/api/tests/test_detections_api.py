"""Detection API: authentication, RBAC scope, filters, detail evidence, catalog.

Signals are produced by the real detection engine from synthetic lab events
and persisted with the real store; the matching observations are persisted
with the Phase 1 persistence code, so evidence links resolve exactly as in
production.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from agnobet_api.auth_models import SensorRecord
from agnobet_api.detection_models import DetectionSignalRecord
from agnobet_api.sensor_ids import offline_sensor_id
from agnobet_api.telemetry_models import AnalysisRun
from agnobet_detector import store
from agnobet_detector.config import DetectorSettings, load_config
from agnobet_detector.engine import Engine
from agnobet_ingest.persistence import insert_observations
from agnobet_schema import NetworkEvent

from .conftest import AuthKit

pytestmark = pytest.mark.integration
D = "/api/v1/detections"
BASE = datetime(2026, 2, 1, 9, 0, 0, tzinfo=UTC)


def _event(
    run: UUID,
    engine: str,
    i: int,
    *,
    dst: str,
    dport: int,
    ts: float,
    origin: str,
    attrs: dict[str, Any],
    src: str,
) -> NetworkEvent:
    observed = BASE + timedelta(seconds=ts)
    return NetworkEvent.model_validate(
        {
            "id": uuid4(),
            "kind": "flow",
            "sensor_id": offline_sensor_id(engine),
            "observed_at": observed,
            "ingested_at": observed + timedelta(seconds=1),
            "provenance": {
                "origin": origin,
                "producer": f"{engine}-offline",
                "produced_at": observed,
            },
            "src_ip": src,
            "dst_ip": dst,
            "src_port": 40000 + i,
            "dst_port": dport,
            "transport": "tcp",
            "community_id": f"1:t{run.hex[:6]}{i}=",
            "attributes": attrs,
            "source": {
                "engine": engine,
                "engine_version": "test",
                "engine_event_type": "conn",
                "run_id": run,
                "log_file": "conn.log" if engine == "zeek" else "eve.json",
                "line_number": i + 1,
                "record_sha256": f"{i:064x}",
                "pcap_sha256": "e" * 64,
            },
        }
    )


async def _seed(kit: AuthKit) -> dict[str, Any]:
    """A lab vertical scan (zeek + suricata) and a replayed-capture upload (zeek)."""
    lab, real = uuid4(), uuid4()
    events: list[NetworkEvent] = []
    for i, port in enumerate(range(20, 50)):
        for eng in ("zeek", "suricata"):
            attrs = (
                {"conn.conn_state": "REJ"}
                if eng == "zeek"
                else {
                    "flow.pkts_toclient": 1,
                    "flow.start": (BASE + timedelta(seconds=1 + i * 0.1)).strftime(
                        "%Y-%m-%dT%H:%M:%S.%f+0000"
                    ),
                }
            )
            events.append(
                _event(
                    lab,
                    eng,
                    i,
                    dst="10.30.0.80",
                    dport=port,
                    ts=1 + i * 0.1,
                    origin="lab_simulation",
                    attrs=attrs,
                    src="10.30.0.66",
                )
            )
    events.append(
        _event(
            real,
            "zeek",
            99,
            dst="198.51.100.25",
            dport=9443,
            ts=1500,
            origin="pcap_replay",
            src="10.30.0.99",
            attrs={
                "conn.conn_state": "SF",
                "conn.orig_bytes": 12 * 1024 * 1024,
                "conn.resp_bytes": 3,
            },
        )
    )
    db = kit.app.state.engine
    now = datetime.now(UTC)
    async with AsyncSession(db) as s, s.begin():
        for run, origin, cls in (
            (lab, "lab_simulation", "lab_fixture"),
            (real, "pcap_replay", "authorized_capture"),
        ):
            s.add(
                AnalysisRun(
                    id=run,
                    status="persisted",
                    classification=cls,
                    origin=origin,
                    pcap_name="x.pcap",
                    pcap_sha256="e" * 64,
                    pcap_size_bytes=1,
                    pcap_format="pcap",
                    packet_count=1,
                    started_at=now,
                    engine_records={},
                    normalization={},
                )
            )
        await s.flush()
        await insert_observations(s, events)
    engine = Engine(load_config(), DetectorSettings(_env_file=None))
    for e in events:
        engine.process(e)
    engine.finish()
    signals, late = engine.take()
    await store.commit(
        db,
        engine,
        consumer="api-test",
        signals=signals,
        late=late,
        messages_committed=0,
        checkpoint=False,
    )
    by_rule = {s.signal.rule_id: s for s in signals}
    return {
        "scan": by_rule["port_scan.vertical"],
        "upload": by_rule["outbound_transfer.unusual_upload"],
        "runs": [lab, real],
        "engine": engine,
    }


@pytest.fixture
async def seeded(kit: AuthKit) -> AsyncIterator[dict[str, Any]]:
    """Seed data, removed afterwards: the scratch DB is shared by the whole test
    session, and Phase 2A tests expect the offline sensors to have no evidence."""
    data = await _seed(kit)
    yield data
    async with AsyncSession(kit.app.state.engine) as s, s.begin():
        await s.execute(
            delete(DetectionSignalRecord).where(
                DetectionSignalRecord.partition.in_([f"run:{r}" for r in data["runs"]])
            )
        )
        await s.execute(delete(AnalysisRun).where(AnalysisRun.id.in_(data["runs"])))


async def test_detection_routes_require_a_session(kit: AuthKit) -> None:
    anon = kit.client()
    for path in ("/signals", f"/signals/{uuid4()}", "/summary", "/detectors"):
        r = await anon.get(D + path)
        assert r.status_code == 401, path
        assert r.json() == {"error": "not_authenticated"}


async def test_detection_routes_are_loopback_only(kit: AuthKit) -> None:
    remote = await kit.login("admin", peer="192.0.2.10")
    r = await remote.get(D + "/signals")
    assert r.status_code == 403
    assert r.json() == {"error": "local_access_only"}


async def test_admin_lists_filters_and_sorts_real_signals(
    kit: AuthKit, seeded: dict[str, Any]
) -> None:
    admin = await kit.login("admin")
    page = (await admin.get(D + "/signals")).json()
    ids = {i["id"] for i in page["items"]}
    assert {str(seeded["scan"].signal.id), str(seeded["upload"].signal.id)} <= ids

    lab = (
        await admin.get(
            D + "/signals", params={"origin": "lab_simulation", "detector": "port_scan"}
        )
    ).json()
    assert lab["total"] >= 1
    assert all(i["is_synthetic"] and i["detector"] == "port_scan" for i in lab["items"])
    by_src = (await admin.get(D + "/signals", params={"src_ip": "10.30.0.99"})).json()
    assert [i["rule"] for i in by_src["items"]] == ["unusual_upload"]
    assert by_src["items"][0]["origin"] == "derived"
    assert by_src["items"][0]["confidence_basis"] == "heuristic"
    sev = (
        await admin.get(D + "/signals", params=[("severity", "medium"), ("sort", "severity")])
    ).json()
    assert all(i["severity"] == "medium" for i in sev["items"])
    window = (
        await admin.get(
            D + "/signals",
            params={"since": "2026-02-01T09:20:00Z", "until": "2026-02-01T10:00:00Z"},
        )
    ).json()
    assert str(seeded["upload"].signal.id) in {i["id"] for i in window["items"]}
    assert str(seeded["scan"].signal.id) not in {i["id"] for i in window["items"]}

    bad = await admin.get(
        D + "/signals", params={"since": "2026-02-02T00:00:00Z", "until": "2026-02-01T00:00:00Z"}
    )
    assert bad.json() == {"error": "invalid_time_range"}
    for params in (
        {"limit": 0},
        {"limit": 201},
        {"offset": -1},
        {"sort": "src_ip; drop"},
        {"detector": "nope"},
        {"severity": "urgent"},
    ):
        assert (await admin.get(D + "/signals", params=params)).status_code == 422, params


async def test_signal_detail_preserves_evidence_and_explanation(
    kit: AuthKit, seeded: dict[str, Any]
) -> None:
    admin = await kit.login("admin")
    sid = seeded["scan"].signal.id
    d = (await admin.get(f"{D}/signals/{sid}")).json()
    assert d["evidence_count"] == 60  # 30 flows x 2 engines
    assert d["evidence_listed"] == 60
    assert d["evidence_unavailable"] == 0
    assert len(d["evidence"]) == 60
    assert {e["engine"] for e in d["evidence"]} == {"zeek", "suricata"}
    ctx = d["context"]
    assert ctx["rule"] == "vertical"
    assert ctx["config_version"] == "2026.11.1"
    assert "30" in ctx["explanation"]["en"]
    assert "30" in ctx["explanation"]["tr"]
    assert [m["technique"] for m in ctx["mitre"]] == ["T1046"]
    assert all(c["met"] for c in ctx["conditions"] if c["required"])
    assert "payload" not in str(d).lower()
    assert (await admin.get(f"{D}/signals/{uuid4()}")).json() == {"error": "not_found"}


async def test_analyst_scope_follows_sensor_visibility(
    kit: AuthKit, seeded: dict[str, Any]
) -> None:
    try:
        admin = await kit.login("admin")
        analyst = await kit.login("analyst")
        sid = seeded["scan"].signal.id
        # Deny by default: no registered sensors -> nothing visible.
        assert (await analyst.get(D + "/signals")).json()["total"] == 0
        assert (await analyst.get(f"{D}/signals/{sid}")).status_code == 404
        assert (await analyst.get(D + "/summary")).json()["total"] == 0

        # Register only Zeek as visible: the scan also has Suricata evidence -> still hidden.
        zeek = await admin.post(
            "/api/v1/admin/sensors",
            json={"name": "Zeek offline", "kind": "zeek", "mode": "offline_pcap"},
        )
        assert zeek.status_code == 201, zeek.text
        visible = {i["id"] for i in (await analyst.get(D + "/signals")).json()["items"]}
        assert str(sid) not in visible
        assert str(seeded["upload"].signal.id) in visible  # zeek-only evidence

        sur = await admin.post(
            "/api/v1/admin/sensors",
            json={"name": "Suricata offline", "kind": "suricata", "mode": "offline_pcap"},
        )
        assert sur.status_code == 201, sur.text
        detail = await analyst.get(f"{D}/signals/{sid}")
        assert detail.status_code == 200
        assert len(detail.json()["evidence"]) == 60

        # Hiding a contributing sensor hides the signal again.
        hide = await admin.patch(
            f"/api/v1/admin/sensors/{sur.json()['id']}", json={"analyst_visible": False}
        )
        assert hide.status_code == 200, hide.text
        assert (await analyst.get(f"{D}/signals/{sid}")).status_code == 404
    finally:
        # The scratch database is shared by the whole session: leave no sensors behind
        # (the Phase 2A registry tests register the same offline sensors).
        async with AsyncSession(kit.app.state.engine) as s, s.begin():
            await s.execute(
                delete(SensorRecord).where(
                    SensorRecord.id.in_([offline_sensor_id("zeek"), offline_sensor_id("suricata")])
                )
            )


async def test_summary_counts_by_severity_detector_and_origin(
    kit: AuthKit, seeded: dict[str, Any]
) -> None:
    admin = await kit.login("admin")
    s = (await admin.get(D + "/summary")).json()
    assert s["total"] == sum(s["by_severity"].values())
    assert set(s["by_detector"]) == {
        "port_scan",
        "ssh_bruteforce",
        "beaconing",
        "dns_tunneling",
        "dga",
        "outbound_transfer",
    }
    assert s["synthetic"] == s["by_origin"]["lab_simulation"] >= 1
    assert s["by_origin"]["derived"] >= 1
    assert s["range"]["first_window_start"] is not None


async def test_detector_catalog_and_status(kit: AuthKit, seeded: dict[str, Any]) -> None:
    admin = await kit.login("admin")
    analyst = await kit.login("analyst")
    cat = (await admin.get(D + "/detectors")).json()
    assert [d["id"] for d in cat["detectors"]] == [
        "port_scan",
        "ssh_bruteforce",
        "beaconing",
        "dns_tunneling",
        "dga",
        "outbound_transfer",
    ]
    await store.register_detectors(kit.app.state.engine, seeded["engine"])
    cat = (await admin.get(D + "/detectors")).json()
    scan = next(d for d in cat["detectors"] if d["id"] == "port_scan")
    assert scan["status"] == "enabled"
    assert scan["config_version"] == "2026.11.1"
    assert scan["config"]["vertical_min_ports"] == 25
    assert scan["signals_visible"] >= 1
    assert cat["worker"]["state"] in {"never_run", "active", "idle"}
    hidden = (await analyst.get(D + "/detectors")).json()
    assert all(
        d["config"] is None for d in hidden["detectors"]
    )  # thresholds/allow-lists: admin only


async def test_detections_are_read_only(kit: AuthKit) -> None:
    admin = await kit.login("admin")
    for method in ("POST", "PATCH", "DELETE"):
        r = await admin.request(method, D + "/signals")
        assert r.status_code == 405, method
