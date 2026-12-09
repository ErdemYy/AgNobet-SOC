"""Faults at the PostgreSQL failure record / Redis handoff boundary."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from redis.asyncio import Redis
from redis.exceptions import ResponseError
from redis.exceptions import TimeoutError as RedisTimeout
from sqlalchemy.ext.asyncio import AsyncEngine

from agnobet_ingest import streams
from agnobet_ingest.config import IngestSettings

from .conftest import golden_events

MESSAGE = ("1-0", {"schema_version": "unsupported"})
Boundary = tuple[streams.StreamConsumer, "Queue", list[str]]


class Queue:
    """Model Redis response loss separately from the commands it applies."""

    def __init__(self) -> None:
        self.pending = True
        self.entries: list[str] = []
        self.fault = ""
        self.queued: list[str] = []

    def pipeline(self, *, transaction: bool) -> "Queue":
        assert not transaction
        return self

    def xadd(self, _stream: str, fields: dict[str, str], **kwargs: object) -> None:
        self.queued.append(fields["original_id"])

    def xack(self, *args: object) -> None:
        pass

    async def execute(self) -> None:
        if self.fault != "append_rejected":
            self.entries.extend(self.queued)
        self.queued.clear()
        if self.fault != "before_ack":
            self.pending = False
        if self.fault == "append_rejected":
            raise ResponseError("append rejected")
        if self.fault:
            raise RedisTimeout("response lost")

    async def eval(
        self,
        script: str,
        numkeys: int,
        source: str,
        target: str,
        group: str,
        message_id: str,
        *args: str,
    ) -> int:
        assert numkeys == 2
        assert source != target
        assert group
        if not self.pending:
            return 0
        if self.fault == "append_rejected":
            raise ResponseError("append rejected")
        if self.fault == "before_ack":
            raise RedisTimeout("command did not reach Redis")
        self.entries.append(message_id)
        self.pending = False
        if self.fault == "reply_lost":
            raise RedisTimeout("response lost")
        return 1


@pytest.fixture
def boundary(monkeypatch: pytest.MonkeyPatch) -> Boundary:
    commits: list[str] = []
    queue = Queue()

    @asynccontextmanager
    async def transaction() -> AsyncIterator[None]:
        yield
        commits.append("failure_record")

    @asynccontextmanager
    async def session(engine: AsyncEngine) -> AsyncIterator[SimpleNamespace]:
        yield SimpleNamespace(begin=transaction)

    monkeypatch.setattr(streams, "AsyncSession", session)
    monkeypatch.setattr(streams, "record_failure", AsyncMock())
    consumer = streams.StreamConsumer(
        cast(Redis, queue), cast(AsyncEngine, None), IngestSettings(_env_file=None), name="qa"
    )
    return consumer, queue, commits


async def test_dlq_rejection_leaves_pending(boundary: Boundary) -> None:
    consumer, queue, commits = boundary
    queue.fault = "append_rejected"
    with pytest.raises(ResponseError):
        await consumer.process([MESSAGE])
    assert commits == ["failure_record"]
    assert queue.pending
    assert queue.entries == []


async def test_dlq_ack_response_loss_is_idempotent(boundary: Boundary) -> None:
    consumer, queue, _ = boundary
    queue.fault = "reply_lost"
    with pytest.raises(RedisTimeout):
        await consumer.process([MESSAGE])
    assert not queue.pending
    queue.fault = ""
    await consumer.process([MESSAGE])  # stale concurrent delivery
    assert queue.entries == [MESSAGE[0]]


async def test_dlq_repeated_delivery_is_idempotent(boundary: Boundary) -> None:
    consumer, queue, _ = boundary
    await consumer.process([MESSAGE, MESSAGE])
    await consumer.process([MESSAGE])
    assert queue.entries == [MESSAGE[0]]
    assert not queue.pending


async def test_dlq_uncertain_execution_recovers_after_worker_restart(boundary: Boundary) -> None:
    consumer, queue, commits = boundary
    queue.fault = "before_ack"
    with pytest.raises(RedisTimeout):
        await consumer.process([MESSAGE])
    assert commits == ["failure_record"]
    assert queue.pending
    queue.fault = ""
    recovery = streams.StreamConsumer(
        consumer.redis, consumer.engine, consumer.settings, name="qa-restart"
    )
    await recovery.process([MESSAGE])
    assert queue.entries == [MESSAGE[0]]
    assert not queue.pending


@pytest.mark.parametrize("phase", ["begin", "insert", "commit"])
async def test_db_failure_keeps_message_pending(
    phase: str, boundary: Boundary, monkeypatch: pytest.MonkeyPatch
) -> None:
    consumer, queue, _ = boundary
    run_id = uuid4()
    event = golden_events(run_id)[0]
    fields = {
        "schema_version": "1.1",
        "event_id": str(event.id),
        "run_id": str(run_id),
        "payload": event.model_dump_json(),
    }

    @asynccontextmanager
    async def failed_transaction() -> AsyncIterator[None]:
        if phase == "begin":
            raise TimeoutError("connection unavailable")
        yield
        if phase == "commit":
            raise TimeoutError("commit outcome unknown")

    @asynccontextmanager
    async def session(engine: AsyncEngine) -> AsyncIterator[SimpleNamespace]:
        yield SimpleNamespace(begin=failed_transaction)

    insert = AsyncMock(return_value=1, side_effect=TimeoutError if phase == "insert" else None)
    monkeypatch.setattr(streams, "AsyncSession", session)
    monkeypatch.setattr(streams, "insert_observations", insert)
    monkeypatch.setattr(streams, "mark_runs_persisted", AsyncMock())
    with pytest.raises(TimeoutError):
        await consumer.process([(MESSAGE[0], fields)])
    assert insert.await_count == int(phase != "begin")
    assert queue.pending
    assert queue.entries == []
    assert consumer.stats.persisted == 0


async def test_wrong_stream_rejected_before_dispatch(
    boundary: Boundary, monkeypatch: pytest.MonkeyPatch
) -> None:
    consumer, queue, _ = boundary
    monkeypatch.setattr(consumer, "_pending", AsyncMock(return_value=[]))
    read: Any = AsyncMock(
        return_value=[(consumer.settings.stream, [MESSAGE]), ("agnobet:unexpected", [MESSAGE])]
    )
    monkeypatch.setattr(queue, "xreadgroup", read, raising=False)
    process = AsyncMock()
    monkeypatch.setattr(consumer, "process", process)
    with pytest.raises(ResponseError, match="unexpected stream"):
        await consumer.step()
    process.assert_not_awaited()


def test_wrong_envelope_run_rejected() -> None:
    event = golden_events(uuid4())[0]
    decoded = streams.decode_message(
        MESSAGE[0],
        {
            "schema_version": "1.1",
            "event_id": str(event.id),
            "run_id": str(uuid4()),
            "payload": event.model_dump_json(),
        },
    )
    assert decoded.event is None
    assert decoded.error_code == "envelope_mismatch"
