"""Bounded offline admission validator, deliberately without a network adapter.

The caller is trusted local normalization code. Remote callers, HTTP headers
and request JSON cannot create OfflineContext. Validation is NOT acceptance:
no queue write, receipt or ACK is emitted here.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal
from uuid import UUID, uuid5

from pydantic import ValidationError

from agnobet_api.sensor_ids import NAMESPACE, offline_sensor_id
from agnobet_schema import Origin
from agnobet_schema.ingestion import SensorBatch
from agnobet_schema.models import SensorKind

MAX_BATCH_BYTES = 128 * 1024
MAX_JSON_DEPTH = 16


class AdmissionError(ValueError):
    """Stable classification only; no untrusted payloads in error messages."""


@dataclass(frozen=True)
class OfflineContext:
    sensor_id: UUID
    engine: SensorKind
    run_id: UUID
    pcap_sha256: str
    origin: Literal[Origin.LAB_SIMULATION, Origin.PCAP_REPLAY]
    received_at: datetime


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in pairs:
        if key in out:
            raise AdmissionError("duplicate_json_key")
        out[key] = value
    return out


def _constant(value: str) -> None:
    raise AdmissionError("invalid_json")


def _depth(raw: bytes) -> None:
    depth, quoted, escaped = 0, False, False
    for char in raw:
        if quoted:
            if escaped:
                escaped = False
            elif char == 92:
                escaped = True
            elif char == 34:
                quoted = False
        elif char == 34:
            quoted = True
        elif char in (123, 91):
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise AdmissionError("json_too_deep")
        elif char in (125, 93):
            depth -= 1


def decode_batch(raw: bytes, *, strict: bool = False) -> SensorBatch:
    """Bounded decoder shared by offline and authenticated laboratory adapters."""
    if len(raw) > MAX_BATCH_BYTES:
        raise AdmissionError("payload_too_large")
    _depth(raw)
    try:
        document = json.loads(
            raw.decode("utf-8"), object_pairs_hook=_object, parse_constant=_constant
        )
    except (ValueError, UnicodeDecodeError) as exc:
        if isinstance(exc, AdmissionError):
            raise
        raise AdmissionError("invalid_json") from exc
    if not isinstance(document, dict):
        raise AdmissionError("invalid_json")
    if document.get("schema_version") != "sensor-batch/1":
        raise AdmissionError("unsupported_schema_version")
    try:
        batch = (
            SensorBatch.model_validate_json(raw, strict=True, context={"sensor_strict_json": True})
            if strict
            else SensorBatch.model_validate(document)
        )
    except ValidationError as exc:
        raise AdmissionError("contract_violation") from exc
    return batch


def validate_offline_batch(raw: bytes, context: OfflineContext) -> SensorBatch:
    batch = decode_batch(raw)
    if (
        context.origin not in (Origin.LAB_SIMULATION, Origin.PCAP_REPLAY)
        or context.received_at.tzinfo is None
        or batch.sensor_id != context.sensor_id
        or batch.engine != context.engine
        or batch.run_id != context.run_id
        or context.sensor_id != offline_sensor_id(context.engine.value)
    ):
        raise AdmissionError("identity_mismatch")
    seen: set[UUID] = set()
    for event in batch.events:
        source = event.source
        if (
            event.schema_version != "1.1"
            or source is None
            or source.run_id != context.run_id
            or source.engine != context.engine
            or source.pcap_sha256 != context.pcap_sha256
            or event.sensor_id != context.sensor_id
            or event.provenance.origin != context.origin
            or event.ingested_at != context.received_at
            or event.provenance.produced_at != context.received_at
        ):
            raise AdmissionError("provenance_conflict")
        expected = uuid5(
            NAMESPACE,
            f"{source.run_id}|{source.engine.value}|{source.log_file}|{source.record_sha256}",
        )
        if event.id != expected:
            raise AdmissionError("idempotency_mismatch")
        if event.id in seen:
            raise AdmissionError("duplicate_event")
        seen.add(event.id)
    return batch


def batch_identity(batch: SensorBatch) -> str:
    """Deterministic content identity; receive time is not an event identity.

    UUID/source ids remain those of the accepted offline normalizer. This
    digest is useful for a future receipt, but no durable receipt exists yet.
    """
    content = batch.model_dump(mode="json")
    content["events"] = sorted(content["events"], key=lambda event: event["id"])
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
