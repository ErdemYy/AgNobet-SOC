"""Untrusted batch input cannot choose identity, provenance or acceptance time."""

import json
from dataclasses import replace
from typing import Any
from uuid import uuid4

import pytest

from agnobet_ingest.admission import (
    MAX_BATCH_BYTES,
    AdmissionError,
    OfflineContext,
    batch_identity,
    validate_offline_batch,
)
from agnobet_schema import Origin
from agnobet_schema.ingestion import SensorBatch

from .conftest import golden_events


@pytest.fixture
def sample() -> tuple[dict[str, Any], OfflineContext]:
    event = golden_events(uuid4())[0]
    assert event.source is not None
    batch = SensorBatch(
        schema_version="sensor-batch/1",
        sensor_id=event.sensor_id,
        engine=event.source.engine,
        run_id=event.source.run_id,
        events=(event,),
    )
    context = OfflineContext(
        event.sensor_id,
        event.source.engine,
        event.source.run_id,
        event.source.pcap_sha256,
        Origin.LAB_SIMULATION,
        event.ingested_at,
    )
    return batch.model_dump(mode="json"), context


def test_valid_idempotent_and_reordered_content(
    sample: tuple[dict[str, Any], OfflineContext],
) -> None:
    payload, context = sample
    first = validate_offline_batch(json.dumps(payload).encode(), context)
    again = validate_offline_batch(json.dumps(payload, sort_keys=True).encode(), context)
    assert batch_identity(first) == batch_identity(again)
    assert first.events[0].provenance.is_synthetic
    assert first.events[0].ingested_at == context.received_at


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("schema_version", "sensor-batch/2", "unsupported_schema_version"),
        ("sensor_id", str(uuid4()), "identity_mismatch"),
        ("run_id", str(uuid4()), "identity_mismatch"),
        ("engine", "zeek", "identity_mismatch"),
        ("role", "admin", "contract_violation"),
        ("events", [], "contract_violation"),
    ],
)
def test_batch_claims(
    sample: tuple[dict[str, Any], OfflineContext], field: str, value: Any, code: str
) -> None:
    payload, context = sample
    payload[field] = value
    with pytest.raises(AdmissionError, match=code):
        validate_offline_batch(json.dumps(payload).encode(), context)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("sensor_id", str(uuid4())),
        ("ingested_at", "2026-11-17T12:00:00Z"),
    ],
)
def test_event_identity_and_receive_time(
    sample: tuple[dict[str, Any], OfflineContext], field: str, value: str
) -> None:
    payload, context = sample
    payload["events"][0][field] = value
    with pytest.raises(AdmissionError, match="provenance_conflict"):
        validate_offline_batch(json.dumps(payload).encode(), context)


@pytest.mark.parametrize("origin", ["pcap_replay", "live_capture"])
def test_cannot_upgrade_lab_origin(
    sample: tuple[dict[str, Any], OfflineContext], origin: str
) -> None:
    payload, context = sample
    payload["events"][0]["provenance"].update(origin=origin, is_synthetic=False)
    with pytest.raises(AdmissionError, match="provenance_conflict"):
        validate_offline_batch(json.dumps(payload).encode(), context)


def test_source_lineage_and_deterministic_id(sample: tuple[dict[str, Any], OfflineContext]) -> None:
    payload, context = sample
    payload["events"][0]["source"]["pcap_sha256"] = "f" * 64
    with pytest.raises(AdmissionError, match="provenance_conflict"):
        validate_offline_batch(json.dumps(payload).encode(), context)
    payload["events"][0]["source"]["pcap_sha256"] = context.pcap_sha256
    payload["events"][0]["id"] = str(uuid4())
    with pytest.raises(AdmissionError, match="idempotency_mismatch"):
        validate_offline_batch(json.dumps(payload).encode(), context)


def test_batch_bounds_and_duplicates(sample: tuple[dict[str, Any], OfflineContext]) -> None:
    payload, context = sample
    event = payload["events"][0]
    payload["events"] = [event, event]
    with pytest.raises(AdmissionError, match="duplicate_event"):
        validate_offline_batch(json.dumps(payload).encode(), context)
    payload["events"] = [event] * 101
    with pytest.raises(AdmissionError, match=r"contract_violation|payload_too_large"):
        validate_offline_batch(json.dumps(payload).encode(), context)
    with pytest.raises(AdmissionError, match="payload_too_large"):
        validate_offline_batch(b" " * (MAX_BATCH_BYTES + 1), context)


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        (b'{"a":1,"a":2}', "duplicate_json_key"),
        (b"[[[[[[[[[[[[[[[[[0]]]]]]]]]]]]]]]]]", "json_too_deep"),
        (b'{"x":NaN}', "invalid_json"),
        (b"\xff", "invalid_json"),
        (b"[]", "invalid_json"),
        (b"{", "invalid_json"),
    ],
)
def test_hostile_json(sample: tuple[dict[str, Any], OfflineContext], raw: bytes, code: str) -> None:
    with pytest.raises(AdmissionError, match=code):
        validate_offline_batch(raw, sample[1])


def test_untrusted_context_is_not_a_remote_identity(
    sample: tuple[dict[str, Any], OfflineContext],
) -> None:
    payload, context = sample
    with pytest.raises(AdmissionError, match="identity_mismatch"):
        validate_offline_batch(json.dumps(payload).encode(), replace(context, sensor_id=uuid4()))
