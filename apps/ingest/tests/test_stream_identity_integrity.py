"""Persister identity and content checks with in-memory stores only."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError
from redis.asyncio import Redis
from redis.exceptions import ResponseError
from sqlalchemy.dialects.postgresql import dialect
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_detector.replay import event_from_row
from agnobet_ingest import persistence, streams
from agnobet_ingest.config import IngestSettings
from agnobet_schema import NetworkEvent

from .conftest import PCAP_SHA, golden_events

MID = "1740000000000-0"


def consumer(
    stream: str, redis: Any, *, namespace: str = "local", group: str = "qa"
) -> streams.StreamConsumer:
    return streams.StreamConsumer(
        cast(Redis, redis),
        cast(AsyncEngine, None),
        IngestSettings(
            _env_file=None,
            stream=stream,
            dead_letter_stream=f"{stream}:dlq",
            stream_namespace=namespace,
            consumer_group=group,
        ),
        name="qa",
    )


class Store:
    """Model PostgreSQL unique keys and the statement bind values."""

    def __init__(self) -> None:
        self.observations: dict[UUID, dict[str, Any]] = {}
        self.failures: dict[tuple[str, str], dict[str, Any]] = {}
        self.audit: dict[UUID, dict[str, Any]] = {}
        self.fail_audit = False

    @asynccontextmanager
    async def begin(self) -> AsyncIterator[None]:
        before = self.observations.copy(), self.failures.copy(), self.audit.copy()
        try:
            yield
        except BaseException:
            self.observations, self.failures, self.audit = before
            raise

    begin_nested = begin

    async def execute(self, statement: Any) -> Any:
        params = statement.compile(dialect=dialect()).params  # type: ignore[no-untyped-call]
        if statement.is_select:
            ids = next(iter(params.values()))
            return SimpleNamespace(
                mappings=lambda: [
                    {**self.observations[key], "pcap_sha256": PCAP_SHA}
                    for key in ids
                    if key in self.observations
                ]
            )
        table = statement.table.name
        if table == "network_observations":
            out = []
            for index in range(len(params)):
                suffix = f"_m{index}"
                row = {
                    key.removesuffix(suffix): val
                    for key, val in params.items()
                    if key.endswith(suffix)
                }
                if not row:
                    break
                if row["id"] not in self.observations:
                    self.observations[row["id"]] = row
                    out.append((row["id"],))
            return SimpleNamespace(all=lambda: out)
        if table == "audit_events":
            if self.fail_audit:
                raise TimeoutError("audit write failed")
            self.audit.setdefault(params["id"], params)
            return None
        assert table == "ingestion_failures"
        key = (params["stream_message_id"], params["stage"])
        self.failures.setdefault(key, params)
        return None


@pytest.fixture
def db(monkeypatch: pytest.MonkeyPatch) -> Store:
    db = Store()

    @asynccontextmanager
    async def session(engine: AsyncEngine) -> AsyncIterator[Store]:
        yield db

    monkeypatch.setattr(streams, "AsyncSession", session)
    monkeypatch.setattr(streams, "mark_runs_persisted", AsyncMock())
    return db


class Queue:
    def __init__(self) -> None:
        self.pending: set[tuple[str, str, str]] = set()
        self.dlq: dict[tuple[str, str, str], dict[str, str]] = {}
        self.acked: list[tuple[str, str, str]] = []
        self.fail_append = False

    async def eval(
        self,
        script: str,
        numkeys: int,
        source: str,
        target: str,
        group: str,
        message_id: str,
        limit: str,
        *fields: str,
    ) -> int:
        assert script == streams._DEAD_LETTER
        assert numkeys == 2
        assert target == f"{source}:dlq"
        delivery = source, group, message_id
        if delivery not in self.pending:
            return 0
        if self.fail_append:
            raise ResponseError("DLQ append failed")
        entries = iter(fields)
        assert delivery not in self.dlq, "DLQ was appended twice for one delivery"
        self.dlq[delivery] = dict(zip(entries, entries, strict=True))
        self.pending.remove(delivery)
        return 1

    async def xack(self, stream: str, group: str, *ids: str) -> None:
        for mid in ids:
            delivery = stream, group, mid
            self.acked.append(delivery)
            self.pending.remove(delivery)


async def test_cross_stream_same_id_keeps_two_failure_records(db: Store) -> None:
    redis = Queue()
    stream_a, stream_b = "agnobet:scope:a", "agnobet:scope:b"
    redis.pending.update({(stream_a, "qa", MID), (stream_b, "qa", MID)})
    entry = [(MID, {"schema_version": "unsupported"})]
    await consumer(stream_a, redis).process(entry)
    assert redis.pending == {(stream_b, "qa", MID)}
    await consumer(stream_b, redis).process(entry)
    await consumer(stream_b, redis).process(entry)
    assert len(db.failures) == 2
    assert not redis.acked
    assert not redis.pending
    assert len(redis.dlq) == 2
    assert {fields["source_message_key"] for fields in redis.dlq.values()} == {
        key for key, _ in db.failures
    }


async def test_same_event_id_different_payload_must_be_rejected() -> None:
    db = Store()
    event = golden_events(uuid4())[0]
    session = cast(AsyncSession, db)
    assert await persistence.insert_observations(session, [event]) == 1
    changed = event.model_copy(update={"attributes": {**event.attributes, "qa_conflict": True}})
    with pytest.raises(persistence.ObservationConflict):
        await persistence.insert_observations(session, [changed])
    assert db.observations[event.id]["attributes"] == event.attributes


async def test_scope_separates_same_stream_but_groups_share_source_identity(db: Store) -> None:
    redis_a, redis_b = Queue(), Queue()
    stream = "agnobet:test:events"
    entry = [(MID, {"schema_version": "unsupported"})]
    for store, scope, group in (
        (redis_a, "lab-a", "group-a"),
        (redis_a, "lab-a", "group-b"),
        (redis_b, "lab-b", "group-a"),
    ):
        store.pending.add((stream, group, MID))
        await consumer(stream, store, namespace=scope, group=group).process(entry)
    key_a = redis_a.dlq[stream, "group-a", MID]["source_message_key"]
    assert redis_a.dlq[stream, "group-b", MID]["source_message_key"] == key_a
    assert redis_b.dlq[stream, "group-a", MID]["source_message_key"] != key_a
    assert len(db.failures) == 2
    assert len(key_a) == 64
    assert key_a == persistence.stream_message_key("lab-a", stream, MID)


def test_failure_key_does_not_alias_legacy_or_delimiter_collisions() -> None:
    a = persistence.stream_message_key("a:b", "c", MID)
    b = persistence.stream_message_key("a", "b:c", MID)
    assert a != b
    assert a != MID
    with pytest.raises(ValidationError, match="string_pattern_mismatch"):
        IngestSettings(_env_file=None, stream="Agnobet:events")


def _message(mid: str, event: NetworkEvent) -> streams.Message:
    assert event.source is not None
    return mid, {
        "schema_version": event.schema_version,
        "event_id": str(event.id),
        "run_id": str(event.source.run_id),
        "payload": event.model_dump_json(),
    }


async def test_same_canonical_content_is_idempotent_across_delivery_times(db: Store) -> None:
    event = golden_events(uuid4())[0]
    shifted = event.model_copy(
        update={
            "ingested_at": event.ingested_at + timedelta(seconds=60),
            "provenance": event.provenance.model_copy(
                update={"produced_at": event.provenance.produced_at + timedelta(seconds=60)}
            ),
            "attributes": dict(reversed(list(event.attributes.items()))),
        }
    )
    session = cast(AsyncSession, db)
    assert await persistence.insert_observations(session, [event, shifted]) == 1
    assert await persistence.insert_observations(session, [shifted]) == 0
    assert len(db.observations) == 1


def test_fingerprint_canonicalization_schema_and_domain() -> None:
    row = persistence.observation_row(golden_events(uuid4())[0])
    fingerprint = persistence.observation_fingerprint(row, PCAP_SHA)
    assert fingerprint == persistence.observation_fingerprint(
        dict(reversed(list(row.items()))), PCAP_SHA
    )
    assert fingerprint != persistence.observation_fingerprint(
        row | {"schema_version": "1.0"}, PCAP_SHA
    )
    assert fingerprint != persistence.observation_fingerprint(row, "1" * 64)
    assert fingerprint != persistence.stream_message_key("local", "agnobet:events", MID)


def test_fingerprint_preserves_attribute_type_and_jsonb_numeric_equivalence() -> None:
    row = persistence.observation_row(golden_events(uuid4())[0])
    a = row | {"attributes": {"large": 1e20, "zero": -0.0, "ratio": 1.0}}
    b = row | {"attributes": {"large": 10**20, "zero": 0, "ratio": 1}}
    c = row | {"attributes": {**b["attributes"], "ratio": True}}
    assert persistence.observation_fingerprint(a, PCAP_SHA) == persistence.observation_fingerprint(
        b, PCAP_SHA
    )
    assert persistence.observation_fingerprint(b, PCAP_SHA) != persistence.observation_fingerprint(
        c, PCAP_SHA
    )


async def test_first_delivery_with_wrong_capture_hash_cannot_persist(db: Store) -> None:
    event = golden_events(uuid4())[0]
    assert event.source is not None
    forged = event.model_copy(
        update={"source": event.source.model_copy(update={"pcap_sha256": "1" * 64})}
    )
    redis = Queue()
    stream = "agnobet:test:events"
    key = stream, "qa", MID
    redis.pending.add(key)
    await consumer(stream, redis).process([_message(MID, forged)])
    assert not db.observations
    assert len(db.audit) == 1
    assert not redis.acked
    assert redis.dlq[key]["error_code"] == "observation_content_conflict"


async def test_cross_stream_reply_cannot_ack_equal_local_pending_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    redis = Queue()
    source, other = "agnobet:qa:source", "agnobet:qa:other"
    delivery = source, "qa", MID
    redis.pending.add(delivery)
    worker = consumer(source, redis)
    monkeypatch.setattr(worker, "_pending", AsyncMock(return_value=[]))
    monkeypatch.setattr(
        redis,
        "xreadgroup",
        AsyncMock(return_value=[(other, [(MID, {"schema_version": "unsupported"})])]),
        raising=False,
    )
    with pytest.raises(ResponseError, match="unexpected stream"):
        await worker.step()
    assert redis.pending == {delivery}
    assert not redis.acked
    assert not redis.dlq


async def test_conflict_is_durable_before_dlq_and_keeps_replay_evidence(db: Store) -> None:
    stream = "agnobet:test:events"
    redis = Queue()
    worker = consumer(stream, redis)
    original = golden_events(uuid4())[0]
    changed = original.model_copy(update={"dst_port": 65000})
    first, repeated, conflict = "1-0", "1-1", "1-2"
    original_key = stream, "qa", first
    conflict_key = stream, "qa", conflict
    redis.pending.update({original_key, conflict_key})
    redis.fail_append = True
    with pytest.raises(ResponseError, match="append failed"):
        await worker.process([_message(first, original), _message(conflict, changed)])
    assert len(db.observations) == 1
    assert len(db.audit) == 1
    assert len(db.failures) == 1
    assert redis.pending == {original_key, conflict_key}
    assert not redis.acked
    assert not redis.dlq
    assert worker.stats.persisted == 1

    redis.fail_append = False
    redis.pending.add((stream, "qa", repeated))
    restart = consumer(stream, redis)
    await restart.process(
        [_message(first, original), _message(conflict, changed), _message(repeated, original)]
    )
    await restart.process([_message(conflict, changed)])
    assert len(db.observations) == 1
    [row] = db.observations.values()
    assert row["dst_port"] == original.dst_port
    [audit] = db.audit.values()
    assert audit["outcome"] == "denied"
    assert audit["details"]["expected_sha256"] != audit["details"]["received_sha256"]
    assert audit["details"]["source_message_key"] == redis.dlq[conflict_key]["source_message_key"]
    assert redis.dlq[conflict_key]["error_code"] == "observation_content_conflict"
    assert redis.acked == [original_key, (stream, "qa", repeated)]
    assert not redis.pending
    assert len(redis.dlq) == 1
    replay = event_from_row(SimpleNamespace(**row), PCAP_SHA)
    assert replay.id == original.id
    assert replay.dst_port == original.dst_port


async def test_audit_failure_preserves_conflict_pel(db: Store) -> None:
    stream = "agnobet:test:events"
    redis = Queue()
    worker = consumer(stream, redis)
    original = golden_events(uuid4())[0]
    await persistence.insert_observations(cast(AsyncSession, db), [original])
    delivery = stream, "qa", MID
    redis.pending.add(delivery)
    db.fail_audit = True
    with pytest.raises(TimeoutError, match="audit write failed"):
        await worker.process([_message(MID, original.model_copy(update={"dst_port": 65000}))])
    assert redis.pending == {delivery}
    assert not db.failures
    assert not redis.acked
    assert not redis.dlq
