"""Schema 1.1: NetworkEvent.source + ssh kind (additive change)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agnobet_schema import SCHEMA_VERSION, NetworkEvent, Origin, Provenance

NOW = datetime(2026, 1, 15, 10, 0, tzinfo=UTC)


def source(**over: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "engine": "zeek",
        "engine_version": "9.0.1",
        "engine_event_type": "conn",
        "engine_record_id": "CAbc123",
        "run_id": str(uuid4()),
        "log_file": "conn.log",
        "line_number": 3,
        "record_sha256": "a" * 64,
        "pcap_sha256": "b" * 64,
    }
    data.update(over)
    return data


def event(**over: Any) -> NetworkEvent:
    data: dict[str, Any] = {
        "id": uuid4(),
        "kind": "flow",
        "sensor_id": uuid4(),
        "observed_at": NOW,
        "ingested_at": NOW + timedelta(days=300),
        "provenance": Provenance(
            origin=Origin.PCAP_REPLAY, producer="zeek-offline", produced_at=NOW
        ),
        "src_ip": "2001:db8::1",
        "dst_ip": "2001:db8::2",
        "src_port": 5353,
        "dst_port": 53,
        "transport": "udp",
        "source": source(),
    }
    data.update(over)
    return NetworkEvent.model_validate(data)


def test_default_version_is_1_1() -> None:
    assert SCHEMA_VERSION == "1.1"
    assert event().schema_version == "1.1"


def test_1_1_requires_source() -> None:
    with pytest.raises(ValidationError, match="source record"):
        event(source=None)


def test_1_0_cannot_carry_source_or_ssh() -> None:
    with pytest.raises(ValidationError, match=r"1.1"):
        event(schema_version="1.0")
    with pytest.raises(ValidationError, match=r"1.1"):
        event(schema_version="1.0", source=None, kind="ssh")


def test_ssh_kind_and_ipv6() -> None:
    e = event(kind="ssh", transport="tcp", dst_port=22)
    assert e.kind == "ssh"
    assert e.src_ip.version == 6


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("record_sha256", "xyz"),
        ("line_number", 0),
        ("log_file", "../etc/passwd"),
        ("log_file", "C:\\x.log"),
        ("engine", "snort"),
    ],
)
def test_source_record_validation(field: str, value: Any) -> None:
    with pytest.raises(ValidationError):
        event(source=source(**{field: value}))


def test_pcap_replay_is_not_synthetic_lab_is() -> None:
    assert event().provenance.is_synthetic is False
    lab = Provenance(origin=Origin.LAB_SIMULATION, producer="zeek-offline", produced_at=NOW)
    assert event(provenance=lab).provenance.is_synthetic is True


def test_json_roundtrip() -> None:
    e = event()
    assert NetworkEvent.model_validate_json(e.model_dump_json()) == e
