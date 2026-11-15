"""Deterministic synthetic NetworkEvents for detector tests.

Every event built here is ``lab_simulation`` (synthetic) unless a test asks
for another origin explicitly. These are unit-test fixtures, not
engine-derived evidence; engine-derived validation uses the scenario PCAP
(``test_scenario_engines.py``).
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid5

import pytest

from agnobet_api.sensor_ids import NAMESPACE, offline_sensor_id
from agnobet_detector.config import DetectorSettings, LoadedConfig, load_config
from agnobet_detector.engine import Engine, SignalOut
from agnobet_schema import NetworkEvent

BASE = datetime(2026, 2, 1, 9, 0, 0, tzinfo=UTC)
RUN = UUID("7d1d6c3e-0000-4000-8000-000000000001")
PCAP_SHA = "1" * 64
_TEST_NS = uuid5(NAMESPACE, "detector-tests")


def at(seconds: float) -> datetime:
    return BASE + timedelta(seconds=seconds)


def _event(
    *,
    kind: str,
    engine: str,
    ts: float,
    src: str,
    dst: str,
    sport: int | None,
    dport: int | None,
    transport: str = "tcp",
    attributes: dict[str, Any] | None = None,
    community: str | None = None,
    app: str | None = None,
    run_id: UUID = RUN,
    origin: str = "lab_simulation",
    sensor: UUID | None = None,
    salt: str = "",
) -> NetworkEvent:
    observed = at(ts)
    seed = f"{run_id}|{engine}|{kind}|{ts}|{src}|{sport}|{dst}|{dport}|{salt}"
    digest = hashlib.sha256(seed.encode()).hexdigest()
    return NetworkEvent.model_validate(
        {
            "id": uuid5(_TEST_NS, seed),
            "kind": kind,
            "sensor_id": sensor or offline_sensor_id(engine),
            "observed_at": observed,
            "ingested_at": observed + timedelta(seconds=1),
            "provenance": {"origin": origin, "producer": f"{engine}-test", "produced_at": observed},
            "src_ip": src,
            "dst_ip": dst,
            "src_port": sport,
            "dst_port": dport,
            "transport": transport,
            "app_protocol": app,
            "community_id": community,
            "attributes": attributes or {},
            "source": {
                "engine": engine,
                "engine_version": "test",
                "engine_event_type": {"flow": "conn" if engine == "zeek" else "flow"}.get(
                    kind, kind
                ),
                "run_id": run_id,
                "log_file": "conn.log" if engine == "zeek" else "eve.json",
                "line_number": 1,
                "record_sha256": digest,
                "pcap_sha256": PCAP_SHA,
            },
        }
    )


def flow(
    src: str,
    dst: str,
    dport: int,
    ts: float,
    *,
    sport: int = 40000,
    state: str = "SF",
    orig: int | None = 120,
    resp: int | None = 340,
    engine: str = "zeek",
    app: str | None = None,
    community: str | None = None,
    transport: str = "tcp",
    **kw: Any,
) -> NetworkEvent:
    if engine == "zeek":
        attrs: dict[str, Any] = {"conn.conn_state": state}
        if orig is not None:
            attrs["conn.orig_bytes"] = orig
        if resp is not None:
            attrs["conn.resp_bytes"] = resp
        if app:
            attrs["conn.service"] = app
    else:
        attrs = {
            "flow.start": at(ts).strftime("%Y-%m-%dT%H:%M:%S.%f+0000"),
            "flow.pkts_toclient": 0 if state in {"S0"} else 3,
        }
        if orig is not None:
            attrs["flow.bytes_toserver"] = orig
        if resp is not None:
            attrs["flow.bytes_toclient"] = resp
        if app:
            attrs["app_proto"] = app
    return _event(
        kind="flow",
        engine=engine,
        ts=ts if engine == "zeek" else ts + 2,
        src=src,
        dst=dst,
        sport=sport,
        dport=dport,
        transport=transport,
        attributes=attrs,
        community=community,
        **kw,
    )


def dns(
    client: str,
    query: str,
    ts: float,
    *,
    qtype: str = "A",
    rcode: str | None = "NOERROR",
    txid: int = 1,
    sport: int = 53000,
    server: str = "10.30.0.53",
    engine: str = "zeek",
    **kw: Any,
) -> NetworkEvent:
    attrs: dict[str, Any] = {"dns.query": query, "dns.qtype_name": qtype, "dns.trans_id": txid}
    if rcode is not None:
        attrs["dns.rcode_name"] = rcode
    return _event(
        kind="dns",
        engine=engine,
        ts=ts,
        src=client,
        dst=server,
        sport=sport,
        dport=53,
        transport="udp",
        attributes=attrs,
        salt=query,
        **kw,
    )


def ssh(
    src: str,
    dst: str,
    ts: float,
    *,
    sport: int,
    success: bool | None,
    attempts: int | None = 1,
    **kw: Any,
) -> NetworkEvent:
    attrs: dict[str, Any] = {}
    if success is not None:
        attrs["ssh.auth_success"] = success
    if attempts is not None:
        attrs["ssh.auth_attempts"] = attempts
    return _event(
        kind="ssh",
        engine="zeek",
        ts=ts,
        src=src,
        dst=dst,
        sport=sport,
        dport=22,
        attributes=attrs,
        **kw,
    )


@pytest.fixture
def loaded() -> LoadedConfig:
    return load_config()


@pytest.fixture
def settings() -> DetectorSettings:
    return DetectorSettings(_env_file=None)


@pytest.fixture
def engine(loaded: LoadedConfig, settings: DetectorSettings) -> Engine:
    return Engine(loaded, settings)


def run_events(engine: Engine, events: list[NetworkEvent]) -> list[SignalOut]:
    for e in events:
        engine.process(e)
    engine.finish()
    signals, _ = engine.take()
    return signals


def by_rule(signals: list[SignalOut], rule_id: str) -> list[SignalOut]:
    return [s for s in signals if s.signal.rule_id == rule_id]
