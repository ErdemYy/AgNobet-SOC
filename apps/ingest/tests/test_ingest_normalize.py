"""Normalisation of genuine Suricata EVE / Zeek JSON (golden files) and edge cases."""

from __future__ import annotations

import hashlib
import json
import shutil
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from agnobet_ingest.normalize import (
    MAX_ATTRIBUTES,
    NormalizeContext,
    flatten_attributes,
    normalize_suricata,
    normalize_zeek,
    sensor_id,
)
from agnobet_schema import NetworkEvent, Origin
from agnobet_schema.models import NetworkEventKind, SensorKind, TransportProtocol

GOLDEN = Path(__file__).parent / "data" / "golden"
RUN_ID = UUID("596049a4-2fd3-4173-b3c3-377437254190")
PCAP_SHA = "4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c"
NOW = datetime(2026, 11, 14, 15, 5, 35, tzinfo=UTC)


def ctx(origin: Origin = Origin.LAB_SIMULATION, version: str = "8.0.8") -> NormalizeContext:
    return NormalizeContext(RUN_ID, PCAP_SHA, origin, NOW, version, "agnobet-local-fixture-v1")


def _eve(tmp_path: Path, *records: dict[str, Any] | str) -> Path:
    p = tmp_path / "eve.json"
    p.write_text(
        "\n".join(r if isinstance(r, str) else json.dumps(r) for r in records) + "\n",
        encoding="utf-8",
    )
    return p


BASE_FLOW: dict[str, Any] = {
    "timestamp": "2026-01-15T10:00:00.002000+0000",
    "flow_id": 1,
    "event_type": "flow",
    "src_ip": "10.0.0.1",
    "src_port": 1000,
    "dest_ip": "10.0.0.2",
    "dest_port": 53,
    "proto": "UDP",
    "app_proto": "dns",
    "flow": {"pkts_toserver": 1, "pkts_toclient": 1},
}


# ------------------------------------------------------------------ golden Suricata


def test_golden_suricata_counts_and_kinds() -> None:
    res = normalize_suricata(GOLDEN / "suricata" / "eve.json", ctx())
    assert res.records == 13
    assert len(res.events) == 13
    assert not res.rejections
    assert res.duplicates == 0
    kinds = Counter(e.kind for e in res.events)
    assert kinds == {
        NetworkEventKind.FLOW: 6,
        NetworkEventKind.DNS: 4,
        NetworkEventKind.HTTP: 1,
        NetworkEventKind.SSH: 1,
        NetworkEventKind.IDS_ALERT: 1,
    }


def test_golden_suricata_alert_is_the_fixture_rule() -> None:
    res = normalize_suricata(GOLDEN / "suricata" / "eve.json", ctx())
    (alert,) = [e for e in res.events if e.kind is NetworkEventKind.IDS_ALERT]
    assert alert.attributes["alert.signature_id"] == 9000001
    assert "harmless local test rule" in str(alert.attributes["alert.signature"])
    assert alert.app_protocol == "http"
    assert alert.source is not None
    assert alert.source.ruleset == "agnobet-local-fixture-v1"
    # Payload bytes are never copied.
    assert not any("payload" in k for k in alert.attributes)


def test_golden_source_pointer_matches_raw_line() -> None:
    path = GOLDEN / "suricata" / "eve.json"
    lines = path.read_bytes().splitlines()
    for ev in normalize_suricata(path, ctx()).events:
        src = ev.source
        assert src is not None
        raw = lines[src.line_number - 1]
        assert hashlib.sha256(raw).hexdigest() == src.record_sha256
        assert json.loads(raw)["event_type"] == src.engine_event_type
        assert src.engine is SensorKind.SURICATA
        assert src.engine_version == "8.0.8"
        assert src.pcap_sha256 == PCAP_SHA
        assert src.run_id == RUN_ID
        assert ev.sensor_id == sensor_id(SensorKind.SURICATA)


def test_golden_ipv6_and_icmp() -> None:
    res = normalize_suricata(GOLDEN / "suricata" / "eve.json", ctx())
    v6 = [e for e in res.events if e.src_ip.version == 6]
    assert v6
    assert all(str(e.src_ip) == "fd00:20::10" or str(e.dst_ip) == "fd00:20::10" for e in v6)
    icmp = [e for e in res.events if e.transport is TransportProtocol.ICMP]
    assert len(icmp) == 1
    assert icmp[0].src_port is None
    assert icmp[0].dst_port is None


def test_golden_zeek_counts() -> None:
    res = normalize_zeek(GOLDEN / "zeek", ctx(version="9.0.1"))
    assert res.records == 13
    assert len(res.events) == 11
    assert not res.rejections
    assert dict(res.skipped) == {"zeek.files": 1, "zeek.packet_filter": 1}
    kinds = Counter(e.kind for e in res.events)
    assert kinds == {
        NetworkEventKind.FLOW: 6,
        NetworkEventKind.DNS: 2,
        NetworkEventKind.HTTP: 1,
        NetworkEventKind.TLS: 1,
        NetworkEventKind.SSH: 1,
    }
    tls = next(e for e in res.events if e.kind is NetworkEventKind.TLS)
    assert tls.app_protocol == "tls"  # Zeek's "ssl" analyser maps to tls
    assert tls.transport is TransportProtocol.TCP  # taken from the same uid in conn.log
    assert tls.attributes["ssl.server_name"] == "tls.agnobet.test"
    assert tls.source is not None
    assert tls.source.ruleset is None


def test_zeek_icmp_type_code_from_ports() -> None:
    res = normalize_zeek(GOLDEN / "zeek", ctx(version="9.0.1"))
    icmp = [e for e in res.events if e.transport is TransportProtocol.ICMP]
    assert len(icmp) == 1
    assert icmp[0].src_port is None
    assert icmp[0].attributes["icmp.type"] == 8


def test_community_id_correlates_engines() -> None:
    sur = normalize_suricata(GOLDEN / "suricata" / "eve.json", ctx())
    zk = normalize_zeek(GOLDEN / "zeek", ctx(version="9.0.1"))
    s_ids = {e.community_id for e in sur.events if e.kind is NetworkEventKind.FLOW}
    z_ids = {e.community_id for e in zk.events if e.kind is NetworkEventKind.FLOW}
    assert s_ids == z_ids
    assert len(s_ids) == 6
    assert None not in s_ids


# ------------------------------------------------------------------ provenance / ids


def test_lab_fixture_is_synthetic_even_from_real_engines() -> None:
    for ev in normalize_suricata(GOLDEN / "suricata" / "eve.json", ctx()).events:
        assert ev.provenance.origin is Origin.LAB_SIMULATION
        assert ev.provenance.is_synthetic is True
        assert ev.provenance.producer == "suricata-offline"


def test_authorized_capture_is_not_synthetic() -> None:
    ev = normalize_suricata(GOLDEN / "suricata" / "eve.json", ctx(Origin.PCAP_REPLAY)).events[0]
    assert ev.provenance.origin is Origin.PCAP_REPLAY
    assert ev.provenance.is_synthetic is False


def test_deterministic_ids() -> None:
    a = normalize_zeek(GOLDEN / "zeek", ctx(version="9.0.1"))
    b = normalize_zeek(GOLDEN / "zeek", ctx(version="9.0.1"))
    assert [e.id for e in a.events] == [e.id for e in b.events]
    assert len({e.id for e in a.events}) == len(a.events)
    other_run = NormalizeContext(UUID(int=1), PCAP_SHA, Origin.LAB_SIMULATION, NOW, "9.0.1")
    c = normalize_zeek(GOLDEN / "zeek", other_run)
    assert not {e.id for e in a.events} & {e.id for e in c.events}


def test_serialised_event_roundtrips_as_v11() -> None:
    for ev in normalize_suricata(GOLDEN / "suricata" / "eve.json", ctx()).events:
        payload = ev.model_dump_json()
        assert json.loads(payload)["schema_version"] == "1.1"
        assert NetworkEvent.model_validate_json(payload) == ev


def test_v10_payload_without_source_still_valid() -> None:
    ev = normalize_suricata(GOLDEN / "suricata" / "eve.json", ctx()).events[0]
    data = json.loads(ev.model_dump_json())
    data["schema_version"] = "1.0"
    del data["source"]
    old = NetworkEvent.model_validate(data)
    assert old.schema_version == "1.0"
    assert old.source is None


# ------------------------------------------------------------------ edge cases


def test_missing_optional_fields(tmp_path: Path) -> None:
    rec = {k: v for k, v in BASE_FLOW.items() if k not in {"flow_id", "app_proto", "src_port"}}
    rec.pop("flow")
    res = normalize_suricata(_eve(tmp_path, rec), ctx())
    (ev,) = res.events
    assert ev.src_port is None
    assert ev.app_protocol is None
    assert ev.community_id is None
    assert ev.source is not None
    assert ev.source.engine_record_id is None


@pytest.mark.parametrize(
    ("patch", "code"),
    [
        ({"timestamp": "yesterday"}, "invalid_timestamp"),
        ({"timestamp": None}, "missing_timestamp"),
        ({"src_ip": "999.1.1.1"}, "invalid_ip"),
        ({"dest_ip": None}, "missing_endpoint"),
        ({"src_port": 70000}, "invalid_port"),
        ({"src_port": True}, "invalid_port"),
        ({"event_type": None}, "missing_event_type"),
    ],
)
def test_invalid_records_rejected_not_defaulted(
    tmp_path: Path, patch: dict[str, Any], code: str
) -> None:
    res = normalize_suricata(_eve(tmp_path, {**BASE_FLOW, **patch}), ctx())
    assert not res.events
    assert [(r.line_number, r.code) for r in res.rejections] == [(1, code)]


def test_garbage_lines(tmp_path: Path) -> None:
    res = normalize_suricata(_eve(tmp_path, "not json", "[1,2]", BASE_FLOW), ctx())
    assert [r.code for r in res.rejections] == ["invalid_json", "not_an_object"]
    assert len(res.events) == 1
    assert res.events[0].source is not None
    assert res.events[0].source.line_number == 3


def test_unsupported_event_types_are_skipped(tmp_path: Path) -> None:
    res = normalize_suricata(_eve(tmp_path, {**BASE_FLOW, "event_type": "stats"}), ctx())
    assert not res.events
    assert not res.rejections
    assert dict(res.skipped) == {"stats": 1}


def test_duplicate_lines_emitted_once(tmp_path: Path) -> None:
    res = normalize_suricata(_eve(tmp_path, BASE_FLOW, BASE_FLOW), ctx())
    assert len(res.events) == 1
    assert res.duplicates == 1
    assert res.records == 2


def test_zeek_invalid_timestamp(tmp_path: Path) -> None:
    d = tmp_path / "z"
    d.mkdir()
    shutil.copy(GOLDEN / "zeek" / "conn.log", d / "conn.log")
    lines = (d / "conn.log").read_text(encoding="utf-8").splitlines()
    bad = json.loads(lines[0])
    bad["ts"] = -5
    (d / "conn.log").write_text("\n".join([json.dumps(bad), *lines[1:]]) + "\n", encoding="utf-8")
    res = normalize_zeek(d, ctx(version="9.0.1"))
    assert [r.code for r in res.rejections] == ["invalid_timestamp"]
    assert len(res.events) == 5


def test_zeek_missing_logs_are_absent_not_errors(tmp_path: Path) -> None:
    res = normalize_zeek(tmp_path, ctx(version="9.0.1"))
    assert res.records == 0
    assert not res.events
    assert not res.rejections


def test_attributes_are_bounded() -> None:
    attrs = flatten_attributes([("x", {f"k{i}": i for i in range(200)}), ("y", "z" * 5000)])
    assert len(attrs) <= MAX_ATTRIBUTES
    assert attrs["attributes.truncated"] is True
    assert all(len(str(v)) <= 512 for v in attrs.values())
    assert flatten_attributes([("x", {"payload": "abc", "packet": "AAAA", "ok": 1})]) == {"x.ok": 1}


# ------------------------------------------------------------------ live-readiness guards


@pytest.mark.parametrize("origin", [Origin.LIVE_CAPTURE, Origin.EXTERNAL_FEED])
def test_offline_normaliser_refuses_live_or_external_labels(origin: Origin) -> None:
    # Every event from this normaliser carries the offline sensor id and an "-offline"
    # producer, so a live label would misrepresent replayed packets as live traffic.
    with pytest.raises(ValueError, match="offline normaliser"):
        ctx(origin)


def test_engines_seeing_the_same_flow_stay_separate_records() -> None:
    # Suricata and Zeek describe the same 6 flows: they share community ids (the correlation
    # key) but must remain distinct events from distinct sensors, never merged or overwritten.
    sur = [
        e
        for e in normalize_suricata(GOLDEN / "suricata" / "eve.json", ctx()).events
        if e.kind is NetworkEventKind.FLOW
    ]
    zk = [
        e
        for e in normalize_zeek(GOLDEN / "zeek", ctx(version="9.0.1")).events
        if e.kind is NetworkEventKind.FLOW
    ]
    assert {e.community_id for e in sur} == {e.community_id for e in zk}
    assert not {e.id for e in sur} & {e.id for e in zk}
    assert {e.sensor_id for e in sur} == {sensor_id(SensorKind.SURICATA)}
    assert {e.sensor_id for e in zk} == {sensor_id(SensorKind.ZEEK)}
    assert sensor_id(SensorKind.SURICATA) != sensor_id(SensorKind.ZEEK)
    assert {e.source and e.source.engine for e in sur} == {SensorKind.SURICATA}
    assert {e.source and e.source.engine for e in zk} == {SensorKind.ZEEK}


def test_zeek_9_streams_outside_the_contract_are_skipped_not_rejected(tmp_path: Path) -> None:
    # Zeek 9.0 adds NTP logs; streams the contract does not map are counted as skipped.
    d = tmp_path / "zeek"
    shutil.copytree(GOLDEN / "zeek", d)
    (d / "ntp.log").write_text(
        json.dumps(
            {
                "ts": 1768471200.5,
                "uid": "Cntp1",
                "id.orig_h": "10.0.0.1",
                "id.orig_p": 123,
                "id.resp_h": "10.0.0.2",
                "id.resp_p": 123,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    base = normalize_zeek(GOLDEN / "zeek", ctx(version="9.0.1"))
    res = normalize_zeek(d, ctx(version="9.0.1"))
    assert res.skipped["zeek.ntp"] == 1
    assert not res.rejections
    assert [e.id for e in res.events] == [e.id for e in base.events]
