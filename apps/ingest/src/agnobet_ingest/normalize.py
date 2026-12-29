"""Normalise real Suricata EVE and Zeek JSON records into ``NetworkEvent`` (schema 1.1).

Rules (see docs/architecture/event-pipeline.md, "Normalisation rules"):

* Fields are copied, never invented. A required field that is missing or
  invalid rejects the record with a stable reason code; it is not defaulted.
* Each event keeps a ``SourceRecord`` (engine, version, log file, line,
  SHA-256 of the raw line) so analysts can trace it back to the engine output.
* Event ids are deterministic (UUIDv5 of run, engine, log file, record hash),
  which makes Redis redelivery and database writes idempotent.
* Byte-identical records within one log file are counted as duplicates and
  emitted once.
* Engine-specific details go to ``attributes`` as flattened scalars (bounded
  count and length). Packet payloads are never copied.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import math
import re
from collections import Counter
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid5

from pydantic import ValidationError

from agnobet_api.sensor_ids import NAMESPACE, offline_sensor_id
from agnobet_ingest import zeek_source
from agnobet_schema import NetworkEvent, Origin, Provenance
from agnobet_schema.models import NetworkEventKind, SensorKind, SourceRecord, TransportProtocol

MAX_LINE_BYTES = 1024 * 1024
MAX_ATTRIBUTES = 64
MAX_VALUE_CHARS = 512
_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_EXCLUDED_KEYS = {"payload", "payload_printable", "packet", "packet_info", "http_request_body",
                  "http_response_body", "http_request_body_printable",
                  "http_response_body_printable"}  # fmt: skip

SURICATA_KINDS: dict[str, NetworkEventKind] = {
    "alert": NetworkEventKind.IDS_ALERT,
    "flow": NetworkEventKind.FLOW,
    "dns": NetworkEventKind.DNS,
    "http": NetworkEventKind.HTTP,
    "tls": NetworkEventKind.TLS,
    "ssh": NetworkEventKind.SSH,
    "anomaly": NetworkEventKind.OTHER,
}
ZEEK_KINDS: dict[str, NetworkEventKind] = {
    "conn": NetworkEventKind.FLOW,
    "dns": NetworkEventKind.DNS,
    "http": NetworkEventKind.HTTP,
    "ssl": NetworkEventKind.TLS,
    "ssh": NetworkEventKind.SSH,
}
# Zeek's "ssl" analyser covers TLS; normalised app_protocol uses "tls".
APP_PROTOCOL_ALIASES = {"ssl": "tls"}
# The only origins an offline PCAP run can carry (see pipeline.Classification).
OFFLINE_ORIGINS = frozenset({Origin.LAB_SIMULATION, Origin.PCAP_REPLAY})


def sensor_id(engine: SensorKind) -> UUID:
    """Stable id of the local offline-PCAP sensor for ``engine`` (shared with the
    API's sensor registry, see ``agnobet_api.sensor_ids``)."""
    return offline_sensor_id(engine.value)


@dataclass(frozen=True, slots=True)
class NormalizeContext:
    run_id: UUID
    pcap_sha256: str
    origin: Origin
    ingested_at: datetime
    engine_version: str
    ruleset: str | None = None

    def __post_init__(self) -> None:
        # This normaliser stamps every event with the offline-PCAP sensor id and an
        # "<engine>-offline" producer. A live or external origin would therefore be a
        # mislabelled record, so it is refused here, not only by the callers.
        if self.origin not in OFFLINE_ORIGINS:
            raise ValueError(f"offline normaliser cannot label events as {self.origin.value}")


@dataclass(slots=True)
class Rejection:
    log_file: str
    line_number: int
    code: str


@dataclass(slots=True)
class NormalizationResult:
    events: list[NetworkEvent] = field(default_factory=list)
    records: int = 0
    duplicates: int = 0
    skipped: Counter[str] = field(default_factory=Counter)
    """Records of an event type outside the supported set (not errors)."""
    rejections: list[Rejection] = field(default_factory=list)
    source_gaps: dict[str, str] = field(default_factory=dict)
    """Streams whose log is gone, unreadable or shorter than the engine left it (B18)."""

    def merge(self, other: NormalizationResult) -> None:
        self.events += other.events
        self.records += other.records
        self.duplicates += other.duplicates
        self.skipped.update(other.skipped)
        self.rejections += other.rejections
        self.source_gaps.update(other.source_gaps)


class _Reject(Exception):
    def __init__(self, code: str) -> None:
        self.code = code


# --------------------------------------------------------------------------- helpers


def _scalar(value: Any) -> str | int | float | bool | None:
    if isinstance(value, bool | int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, str):
        return value[:MAX_VALUE_CHARS]
    return None


def flatten_attributes(sections: list[tuple[str, Any]]) -> dict[str, str | int | float | bool]:
    """Flatten engine sub-objects into ``prefix.key`` scalars (bounded)."""
    out: dict[str, str | int | float | bool] = {}
    truncated = False

    def put(key: str, value: Any) -> None:
        nonlocal truncated
        if not _KEY.fullmatch(key):
            return
        scalar = _scalar(value)
        if scalar is None:
            return
        if isinstance(value, str) and len(value) > MAX_VALUE_CHARS:
            truncated = True
        if len(out) >= MAX_ATTRIBUTES - 1:
            truncated = True
            return
        out[key] = scalar

    def walk(prefix: str, value: Any, depth: int) -> None:
        if isinstance(value, dict):
            if depth > 3:
                return
            for k, v in value.items():
                if str(k) in _EXCLUDED_KEYS:
                    continue
                walk(f"{prefix}.{k}" if prefix else str(k), v, depth + 1)
        elif isinstance(value, list):
            if all(_scalar(v) is not None for v in value):
                put(prefix, ",".join(str(v) for v in value))
            else:
                for i, v in enumerate(value[:4]):
                    walk(f"{prefix}.{i}", v, depth + 1)
        else:
            put(prefix, value)

    for prefix, value in sections:
        walk(prefix, value, 0)
    if truncated:
        out["attributes.truncated"] = True
    return out


def _ip(value: Any) -> str:
    if not isinstance(value, str):
        raise _Reject("missing_endpoint")
    try:
        return str(ipaddress.ip_address(value))
    except ValueError as exc:
        raise _Reject("invalid_ip") from exc


def _port(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 65535:
        raise _Reject("invalid_port")
    return value


def _transport(value: Any) -> TransportProtocol:
    if not isinstance(value, str):
        return TransportProtocol.OTHER
    v = value.lower()
    if v in {"icmp", "ipv6-icmp", "icmp6", "icmpv6"}:
        return TransportProtocol.ICMP
    return TransportProtocol(v) if v in {"tcp", "udp"} else TransportProtocol.OTHER


def _app_protocol(value: Any) -> str | None:
    if not isinstance(value, str) or value in {"", "failed", "unknown", "-"}:
        return None
    v = APP_PROTOCOL_ALIASES.get(value.lower(), value.lower())
    return v if _KEY.fullmatch(v) and len(v) <= 64 else None


def _suricata_ts(value: Any) -> datetime:
    if not isinstance(value, str):
        raise _Reject("missing_timestamp")
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            return datetime.strptime(value, fmt).astimezone(UTC)
        except ValueError:
            continue
    raise _Reject("invalid_timestamp")


def _zeek_ts(value: Any) -> datetime:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise _Reject("missing_timestamp" if value is None else "invalid_timestamp")
    if not math.isfinite(value) or value <= 0 or value > 32503680000:  # year 3000
        raise _Reject("invalid_timestamp")
    return datetime.fromtimestamp(float(value), UTC)


def _lines(path: Path) -> Iterator[tuple[int, bytes]]:
    with path.open("rb") as fh:
        for number, raw in enumerate(fh, start=1):
            line = raw.rstrip(b"\r\n")
            if line.strip():
                yield number, line


def _parse_line(line: bytes) -> dict[str, Any]:
    if len(line) > MAX_LINE_BYTES:
        raise _Reject("line_too_long")
    try:
        record = json.loads(line)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise _Reject("invalid_json") from exc
    if not isinstance(record, dict):
        raise _Reject("not_an_object")
    return record


def _event_id(ctx: NormalizeContext, engine: SensorKind, log_file: str, digest: str) -> UUID:
    return uuid5(NAMESPACE, f"{ctx.run_id}|{engine.value}|{log_file}|{digest}")


def _build(
    ctx: NormalizeContext,
    engine: SensorKind,
    log_file: str,
    line_number: int,
    digest: str,
    event_type: str,
    record_id: str | None,
    fields: dict[str, Any],
    *,
    identity: str | None = None,
) -> NetworkEvent:
    source = SourceRecord(
        engine=engine,
        engine_version=ctx.engine_version,
        engine_event_type=event_type,
        engine_record_id=record_id,
        run_id=ctx.run_id,
        log_file=log_file,
        line_number=line_number,
        record_sha256=digest,
        pcap_sha256=ctx.pcap_sha256,
        ruleset=ctx.ruleset if engine is SensorKind.SURICATA else None,
    )
    provenance = Provenance(
        origin=ctx.origin,
        producer=f"{engine.value}-offline",
        producer_version=ctx.engine_version,
        produced_at=ctx.ingested_at,
    )
    return NetworkEvent(
        id=_event_id(ctx, engine, identity or log_file, digest),
        sensor_id=sensor_id(engine),
        ingested_at=ctx.ingested_at,
        provenance=provenance,
        source=source,
        **fields,
    )


def _normalize_file(
    path: Path,
    ctx: NormalizeContext,
    engine: SensorKind,
    convert: Any,
    *,
    seen: set[str] | None = None,
    identity: str | None = None,
) -> NormalizationResult:
    """``seen`` and ``identity`` let the rotated pieces of one log count as that one log: the same
    record keeps its id and is emitted once, whichever piece it is found in."""
    result = NormalizationResult()
    seen = set() if seen is None else seen
    for number, line in _lines(path):
        result.records += 1
        digest = hashlib.sha256(line).hexdigest()
        if digest in seen:
            result.duplicates += 1
            continue
        seen.add(digest)
        try:
            record = _parse_line(line)
            converted = convert(record)
            if converted is None:
                continue
            event_type, record_id, fields = converted
            result.events.append(
                _build(
                    ctx,
                    engine,
                    path.name,
                    number,
                    digest,
                    event_type,
                    record_id,
                    fields,
                    identity=identity,
                )
            )
        except _Reject as rej:
            if rej.code.startswith("unsupported:"):
                result.skipped[rej.code.removeprefix("unsupported:")] += 1
            else:
                result.rejections.append(Rejection(path.name, number, rej.code))
        except ValidationError:
            result.rejections.append(Rejection(path.name, number, "contract_violation"))
    return result


# --------------------------------------------------------------------------- Suricata


def _convert_suricata(record: dict[str, Any]) -> tuple[str, str | None, dict[str, Any]]:
    event_type = record.get("event_type")
    if not isinstance(event_type, str):
        raise _Reject("missing_event_type")
    kind = SURICATA_KINDS.get(event_type)
    if kind is None:
        raise _Reject(f"unsupported:{event_type}"[:80])
    transport = _transport(record.get("proto"))
    src_port, dst_port = _port(record.get("src_port")), _port(record.get("dest_port"))
    if transport is TransportProtocol.ICMP:
        src_port = dst_port = None
    app = _app_protocol(record.get("app_proto"))
    if kind in {NetworkEventKind.DNS, NetworkEventKind.HTTP, NetworkEventKind.TLS,
                NetworkEventKind.SSH}:  # fmt: skip
        app = app or event_type  # the engine's own classification of the record
    sections: list[tuple[str, Any]] = [(event_type, record.get(event_type, {}))]
    if kind is NetworkEventKind.IDS_ALERT:
        for app_section in ("http", "dns", "tls", "ssh"):
            if isinstance(record.get(app_section), dict):
                sections.append((app_section, record[app_section]))
    for key in ("icmp_type", "icmp_code", "app_proto", "direction", "tx_id", "pkt_src"):
        if key in record:
            sections.append((key, record[key]))
    flow_id = record.get("flow_id")
    community = record.get("community_id")
    return (
        event_type,
        str(flow_id) if isinstance(flow_id, int) and not isinstance(flow_id, bool) else None,
        {
            "kind": kind,
            "observed_at": _suricata_ts(record.get("timestamp")),
            "src_ip": _ip(record.get("src_ip")),
            "dst_ip": _ip(record.get("dest_ip")),
            "src_port": src_port,
            "dst_port": dst_port,
            "transport": transport,
            "app_protocol": app,
            "community_id": community if isinstance(community, str) else None,
            "attributes": flatten_attributes(sections),
        },
    )


def normalize_suricata(eve_path: Path, ctx: NormalizeContext) -> NormalizationResult:
    return _normalize_file(eve_path, ctx, SensorKind.SURICATA, _convert_suricata)


# --------------------------------------------------------------------------- Zeek


def _zeek_converter(stream: str, uid_transport: dict[str, TransportProtocol]) -> Any:
    kind = ZEEK_KINDS[stream]
    core = {"ts", "uid", "id.orig_h", "id.orig_p", "id.resp_h", "id.resp_p", "proto",
            "community_id"}  # fmt: skip

    def convert(record: dict[str, Any]) -> tuple[str, str | None, dict[str, Any]]:
        uid = record.get("uid")
        uid = uid if isinstance(uid, str) and 0 < len(uid) <= 128 else None
        if "proto" in record:
            transport = _transport(record.get("proto"))
        elif uid is not None and uid in uid_transport:
            transport = uid_transport[uid]  # taken from the same run's conn.log
        else:
            transport = TransportProtocol.OTHER
        src_port, dst_port = _port(record.get("id.orig_p")), _port(record.get("id.resp_p"))
        extra: list[tuple[str, Any]] = []
        if transport is TransportProtocol.ICMP:
            extra = [("icmp.type", src_port), ("icmp.code", dst_port)]
            src_port = dst_port = None
        app = _app_protocol(record.get("service") if stream == "conn" else stream)
        details = {k: v for k, v in record.items() if k not in core}
        community = record.get("community_id")
        return (
            stream,
            uid,
            {
                "kind": kind,
                "observed_at": _zeek_ts(record.get("ts")),
                "src_ip": _ip(record.get("id.orig_h")),
                "dst_ip": _ip(record.get("id.resp_h")),
                "src_port": src_port,
                "dst_port": dst_port,
                "transport": transport,
                "app_protocol": app,
                "community_id": community if isinstance(community, str) else None,
                "attributes": flatten_attributes([(stream, details), *extra]),
            },
        )

    return convert


def _conn_transports(conn_logs: list[Path]) -> dict[str, TransportProtocol]:
    mapping: dict[str, TransportProtocol] = {}
    for _, line in (row for path in conn_logs for row in _lines(path)):
        try:
            rec = _parse_line(line)
        except _Reject:
            continue
        uid = rec.get("uid")
        if isinstance(uid, str):
            mapping[uid] = _transport(rec.get("proto"))
    return mapping


def normalize_zeek(
    log_dir: Path, ctx: NormalizeContext, recorded: Mapping[str, int] | None = None
) -> NormalizationResult:
    """Normalise every supported Zeek log present in ``log_dir``. Logs Zeek did
    not write (because the traffic had no such protocol) are simply absent.

    ``recorded`` is the engine's own line count per file. A log that is gone, unreadable or shorter
    than that is named in ``source_gaps``; what can still be read is normalised as before."""
    total = NormalizationResult()
    files = {s: zeek_source.parts(log_dir, s) for s in zeek_source.STREAMS}
    known = {p for paths in files.values() for p in paths}
    for path in sorted(log_dir.glob("*.log")):
        if path not in known:
            lines = sum(1 for _ in _lines(path))
            total.records += lines
            total.skipped[f"zeek.{path.stem}"] += lines
    try:
        uid_transport = _conn_transports(files["conn"])
    except OSError:
        uid_transport = {}
    read: dict[str, int | None] = {}
    for stream, paths in files.items():
        part, seen = NormalizationResult(), set[str]()
        convert = _zeek_converter(stream, uid_transport)
        try:
            for path in paths:
                part.merge(
                    _normalize_file(
                        path, ctx, SensorKind.ZEEK, convert, seen=seen, identity=f"{stream}.log"
                    )
                )
        except OSError:
            read[stream] = None
        else:
            read[stream] = part.records
        total.merge(part)
    for stream, paths in files.items():
        others = sum(n or 0 for s, n in read.items() if s != stream)
        found = zeek_source.judge(
            stream, read[stream], files=len(paths), recorded=recorded, others=others
        )
        if found.kind in zeek_source.FAULTS:
            total.source_gaps[stream] = found.kind
    return total
