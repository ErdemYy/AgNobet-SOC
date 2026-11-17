"""Controlled lab admission: PG receipt + event keys + quota + audit in one commit.

The PostgreSQL inbox is the durable queue; Redis is delivery infrastructure,
never the authority for an admission ACK. No real/live origin is accepted.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid5

from aiohttp import web
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.auth_models import SensorRecord
from agnobet_api.sensor_connection import (
    authorized_credential,
    laboratory_application,
)
from agnobet_api.sensor_ids import NAMESPACE
from agnobet_api.sensor_ingestion_models import (
    SensorBatchReceipt,
    SensorEventKey,
    SensorIngestionCounter,
    SensorRunGrant,
)
from agnobet_api.sensor_limits import laboratory_limits
from agnobet_api.sensor_tls import VerifiedPeer
from agnobet_api.sensor_trust import TrustError, _audit
from agnobet_api.telemetry_models import AnalysisRun, NetworkObservation
from agnobet_ingest.admission import AdmissionError, decode_batch
from agnobet_schema import Origin
from agnobet_schema.models import AuditOutcome

MAX_REQUESTS_PER_MINUTE = 30
MAX_SENSOR_PENDING = 20
MAX_GLOBAL_PENDING = 100
ADMISSION_LOCK = 0x41474E4351


class AdmissionRefused(ValueError):
    def __init__(self, code: str, status: int) -> None:
        super().__init__(code)
        self.status = status


async def accept_batch(engine: AsyncEngine, peer: VerifiedPeer, raw: bytes) -> dict[str, object]:
    # Parsing errors are audited/counted after the same authenticated identity check.
    failure: tuple[str, int] | None = None
    try:
        batch = decode_batch(raw, strict=True)
    except AdmissionError as exc:
        batch = None
        failure = (str(exc), 413 if str(exc) == "payload_too_large" else 422)
    result: dict[str, object] = {}
    async with AsyncSession(engine) as session, session.begin():
        await laboratory_limits(session)
        credential = await authorized_credential(session, peer)
        # Global bounded lab capacity, serialized across processes (not in-memory).
        await session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": ADMISSION_LOCK})
        now = datetime.now(UTC)
        counter = await session.get(SensorIngestionCounter, peer.sensor_id, with_for_update=True)
        if counter is None:
            counter = SensorIngestionCounter(
                sensor_id=peer.sensor_id,
                window_start=now,
                window_requests=0,
                accepted_batches=0,
                rejected_batches=0,
            )
            session.add(counter)
        if now - counter.window_start >= timedelta(minutes=1):
            counter.window_start, counter.window_requests = now, 0
        first_rate_rejection = counter.window_requests == MAX_REQUESTS_PER_MINUTE
        counter.window_requests = min(counter.window_requests + 1, MAX_REQUESTS_PER_MINUTE + 1)
        if counter.window_requests > MAX_REQUESTS_PER_MINUTE:
            failure = ("sensor_rate_limited", 429)
        if batch is not None and failure is None:
            grant = await session.get(SensorRunGrant, batch.run_id, with_for_update=True)
            run = await session.get(AnalysisRun, batch.run_id)
            if (
                grant is None
                or run is None
                or grant.sensor_id != peer.sensor_id
                or batch.sensor_id != peer.sensor_id
                or grant.expires_at <= now
                or run.origin != "lab_simulation"
                or run.classification != "lab_fixture"
            ):
                failure = ("run_authorization_refused", 403)
            else:
                sensor = await session.get(SensorRecord, peer.sensor_id)
                if sensor is None:
                    raise TrustError("sensor_refused")
                canonical = batch.model_dump(mode="json")
                for event in canonical["events"]:
                    # Client clocks and producer identity can never become server receipt facts.
                    event.pop("ingested_at", None)
                    for name in ("produced_at", "producer", "producer_version"):
                        event["provenance"].pop(name, None)
                canonical["events"].sort(key=lambda event: event["id"])
                receipt_id = hashlib.sha256(
                    json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest()
                existing = await session.get(SensorBatchReceipt, receipt_id)
                if existing:
                    result = {
                        "receipt_id": existing.id,
                        "accepted_at": existing.received_at.isoformat(),
                        "duplicate": True,
                    }
                else:
                    seen: set[UUID] = set()
                    for event in batch.events:
                        source = event.source
                        if event.observed_at > now + timedelta(minutes=5):
                            failure = ("event_time_out_of_window", 422)
                            break
                        if sensor.network_scope and not (
                            event.src_ip in sensor.network_scope
                            or event.dst_ip in sensor.network_scope
                        ):
                            failure = ("network_scope_conflict", 422)
                            break
                        if (
                            source is None
                            or event.schema_version != "1.1"
                            or event.sensor_id != peer.sensor_id
                            or source.run_id != grant.run_id
                            or source.engine != batch.engine
                            or source.engine.value != sensor.kind
                            or source.pcap_sha256 != run.pcap_sha256
                            or event.provenance.origin != Origin.LAB_SIMULATION
                            or event.id
                            != uuid5(
                                NAMESPACE,
                                f"{source.run_id}|{source.engine.value}|{source.log_file}|{source.record_sha256}",
                            )
                        ):
                            failure = ("provenance_conflict", 422)
                            break
                        if event.id in seen:
                            failure = ("duplicate_event", 422)
                            break
                        seen.add(event.id)
                    if failure is None and (
                        await session.scalar(
                            select(SensorEventKey.id).where(SensorEventKey.id.in_(seen)).limit(1)
                        )
                        or await session.scalar(
                            select(NetworkObservation.id)
                            .where(NetworkObservation.id.in_(seen))
                            .limit(1)
                        )
                    ):
                        failure = ("event_identity_conflict", 409)
                    if (
                        failure is None
                        and grant.accepted_events + len(batch.events) > grant.event_budget
                    ):
                        failure = ("run_quota_exceeded", 429)
                    pending = SensorBatchReceipt.status != "processed"
                    global_pending = (
                        await session.scalar(
                            select(func.count()).select_from(SensorBatchReceipt).where(pending)
                        )
                        or 0
                    )
                    sensor_pending = (
                        await session.scalar(
                            select(func.count())
                            .select_from(SensorBatchReceipt)
                            .where(pending, SensorBatchReceipt.sensor_id == peer.sensor_id)
                        )
                        or 0
                    )
                    if failure is None and (
                        global_pending >= MAX_GLOBAL_PENDING or sensor_pending >= MAX_SENSOR_PENDING
                    ):
                        failure = ("inbox_backpressure", 503)
                    if failure is None:
                        events = [
                            event.model_copy(
                                update={
                                    "ingested_at": now,
                                    "provenance": event.provenance.model_copy(
                                        update={
                                            "produced_at": now,
                                            "producer": "agnobet-sensor-lab",
                                            "producer_version": "0.1.0",
                                        }
                                    ),
                                }
                            ).model_dump(mode="json")
                            for event in batch.events
                        ]
                        session.add(
                            SensorBatchReceipt(
                                id=receipt_id,
                                sensor_id=peer.sensor_id,
                                credential_id=credential.id,
                                run_id=grant.run_id,
                                received_at=now,
                                status="pending",
                                events=events,
                            )
                        )
                        await session.flush()
                        session.add_all(
                            [
                                SensorEventKey(id=event.id, receipt_id=receipt_id)
                                for event in batch.events
                            ]
                        )
                        grant.accepted_events += len(batch.events)
                        counter.accepted_batches += 1
                        counter.last_accepted_at = now
                        await _audit(session, None, "sensor.batch.accept", peer.sensor_id)
                        result = {
                            "receipt_id": receipt_id,
                            "accepted_at": now.isoformat(),
                            "duplicate": False,
                        }
        if failure:
            counter.rejected_batches += 1
            counter.last_rejected_at = now
            # Aggregate repeated rate violations in a fixed row instead of
            # allowing a compromised authenticated sensor to exhaust audit storage.
            if failure[0] != "sensor_rate_limited" or first_rate_rejection:
                await _audit(
                    session,
                    None,
                    "sensor.batch.reject",
                    peer.sensor_id,
                    AuditOutcome.DENIED,
                    reason=failure[0],
                )
    if failure:
        raise AdmissionRefused(*failure)
    return result


def controlled_laboratory_application(engine: AsyncEngine) -> web.Application:
    async def handler(peer: VerifiedPeer, raw: bytes) -> dict[str, object]:
        try:
            return await accept_batch(engine, peer, raw)
        except AdmissionRefused as exc:
            kind = {
                403: web.HTTPForbidden,
                409: web.HTTPConflict,
                413: web.HTTPRequestEntityTooLarge,
                422: web.HTTPUnprocessableEntity,
                429: web.HTTPTooManyRequests,
                503: web.HTTPServiceUnavailable,
            }[exc.status]
            if exc.status == 413:
                raise web.HTTPRequestEntityTooLarge(
                    max_size=128 * 1024, actual_size=len(raw)
                ) from None
            raise kind(
                text=json.dumps({"error": str(exc)}), content_type="application/json"
            ) from None

    return laboratory_application(
        engine, isolated_database_acknowledged=True, batch_handler=handler
    )
