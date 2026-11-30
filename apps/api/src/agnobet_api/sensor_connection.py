"""Direct mTLS laboratory control plane; admission needs an explicit inbox handler.

This module is deliberately separate from the browser/session API. It cannot
be mounted behind HTTP forwarding or enabled with remote_ingestion_enabled.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from aiohttp import web
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, SecretStr, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from agnobet_api.sensor_connection_models import SensorHeartbeat
from agnobet_api.sensor_limits import LaboratoryUnavailable, laboratory_limits
from agnobet_api.sensor_tls import CertificateRejected, VerifiedPeer, peer_identity
from agnobet_api.sensor_trust import TrustError, TrustStore, _audit, _sensor
from agnobet_api.sensor_trust_models import SensorCredential

HEARTBEAT_FRESHNESS = timedelta(seconds=90)
HEARTBEAT_SKEW = timedelta(seconds=60)


class EnrollmentRedeem(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    enrollment_id: UUID
    token: SecretStr = Field(min_length=43, max_length=43)


class HeartbeatInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    sensor_id: UUID
    sequence: Annotated[int, Field(ge=0, le=2**63 - 1)]
    sent_at: AwareDatetime


async def authorized_credential(session: AsyncSession, peer: VerifiedPeer) -> SensorCredential:
    # One lock order shared with enrollment/revocation prevents TOCTOU and deadlocks.
    await _sensor(session, peer.sensor_id)
    credential = await session.scalar(
        select(SensorCredential)
        .where(
            SensorCredential.sensor_id == peer.sensor_id,
            SensorCredential.certificate_sha256 == peer.certificate_sha256,
        )
        .with_for_update()
    )
    now = datetime.now(UTC)
    if (
        credential is None
        or credential.authenticated_at is None
        or credential.revoked_at is not None
        or credential.expires_at <= now
        or peer.expires_at <= now
    ):
        raise TrustError("credential_refused")
    return credential


async def heartbeat(engine: AsyncEngine, peer: VerifiedPeer, body: HeartbeatInput) -> datetime:
    async with AsyncSession(engine) as session, session.begin():
        await laboratory_limits(session)
        credential = await authorized_credential(session, peer)
        now = datetime.now(UTC)
        if body.sensor_id != peer.sensor_id:
            raise TrustError("heartbeat_refused")
        if abs(now - body.sent_at) > HEARTBEAT_SKEW:
            raise TrustError("heartbeat_timestamp_refused")
        row = await session.get(SensorHeartbeat, peer.sensor_id, with_for_update=True)
        if row:
            if row.credential_id == credential.id and body.sequence <= row.sequence:
                raise TrustError("heartbeat_replay")
            if now - row.received_at < timedelta(seconds=1):
                raise TrustError("heartbeat_rate_limited")
            row.sequence, row.sent_at, row.received_at = body.sequence, body.sent_at, now
            row.credential_id = credential.id
        else:
            session.add(
                SensorHeartbeat(
                    sensor_id=peer.sensor_id,
                    credential_id=credential.id,
                    sequence=body.sequence,
                    sent_at=body.sent_at,
                    received_at=now,
                )
            )
        # Same transaction: an audit failure must never produce success.
        await _audit(session, None, "sensor.heartbeat.accept", peer.sensor_id)
        return now


def connection_state(
    evidence: SensorHeartbeat | None, credential: SensorCredential | None, now: datetime
) -> str:
    if evidence is None:
        return "not_measured"
    if (
        credential is None
        or credential.revoked_at
        or credential.expires_at <= now
        or (
            credential.certificate_expires_at is not None
            and credential.certificate_expires_at <= now
        )
        or credential.authenticated_at is None
        or evidence.credential_id != credential.id
    ):
        return "credential_unavailable"
    return "verified_recent" if now - evidence.received_at <= HEARTBEAT_FRESHNESS else "stale"


def laboratory_application(
    engine: AsyncEngine,
    *,
    isolated_database_acknowledged: bool = False,
    batch_handler: Callable[[VerifiedPeer, bytes], Awaitable[dict[str, object]]] | None = None,
) -> web.Application:
    """Explicit test/lab opt-in. No default CLI/listener or public bind exists.

    The serving process must use server_context and bind 127.0.0.1; this factory
    also refuses the development DB. Without an explicit handler batches return 503.
    """
    database = urlsplit(str(engine.url.render_as_string(hide_password=False))).path[1:]
    if (
        not isolated_database_acknowledged
        or not re.fullmatch(r"agnobet_(?:[a-z0-9_]+_test|authtest_[a-f0-9]{8})", database)
        or engine.url.host not in {"127.0.0.1", "localhost"}
    ):
        raise ValueError("isolated_laboratory_database_required")
    slots = asyncio.Semaphore(16)

    @web.middleware
    async def boundary(
        request: web.Request, handler: Callable[[web.Request], Awaitable[web.StreamResponse]]
    ) -> web.StreamResponse:
        if (
            request.transport is None
            or request.transport.get_extra_info("sockname")[0] != "127.0.0.1"
        ):
            return web.json_response({"error": "loopback_tls_required"}, status=403)
        if request.path not in {"/sensor/v1/enroll", "/sensor/v1/heartbeat", "/sensor/v1/batches"}:
            return web.json_response({"error": "not_found"}, status=404)
        if request.method != "POST":
            return web.json_response({"error": "method_not_allowed"}, status=405)
        if slots.locked():
            return web.json_response({"error": "backpressure"}, status=503)
        async with slots:
            try:
                # Extract only from the actual OpenSSL session, never a header.
                peer = peer_identity(request.transport.get_extra_info("ssl_object"))
                if request.headers.get("Content-Encoding", "identity") != "identity":
                    return web.json_response({"error": "unsupported_encoding"}, status=415)
                if request.content_type != "application/json":
                    return web.json_response({"error": "json_required"}, status=415)
                async with asyncio.timeout(3):
                    raw = await request.read()
                if request.path != "/sensor/v1/batches" and len(raw) > 4096:
                    return web.json_response({"error": "payload_too_large"}, status=413)
                if request.path == "/sensor/v1/enroll":
                    body = EnrollmentRedeem.model_validate_json(raw)
                    await TrustStore(engine).redeem_verified(peer, body.enrollment_id, body.token)
                    return web.json_response({"status": "enrolled"}, status=201)
                async with AsyncSession(engine) as session, session.begin():
                    await authorized_credential(session, peer)
                if request.path == "/sensor/v1/heartbeat":
                    beat = HeartbeatInput.model_validate_json(raw)
                    received = await heartbeat(engine, peer, beat)
                    return web.json_response({"received_at": received.isoformat()})
                if batch_handler is not None:
                    return web.json_response(await batch_handler(peer, raw), status=202)
                # Fail closed: no receipt, ACK or success before durable admission exists.
                return web.json_response({"error": "durable_admission_not_enabled"}, status=503)
            except LaboratoryUnavailable as exc:
                return web.json_response({"error": str(exc)}, status=503)
            except TrustError as exc:
                code = str(exc)
                if code in {
                    "heartbeat_replay",
                    "heartbeat_rate_limited",
                    "heartbeat_timestamp_refused",
                }:
                    status = {
                        "heartbeat_replay": 409,
                        "heartbeat_rate_limited": 429,
                        "heartbeat_timestamp_refused": 422,
                    }[code]
                    return web.json_response({"error": code}, status=status)
                return web.json_response({"error": "sensor_authorization_refused"}, status=403)
            except CertificateRejected:
                return web.json_response({"error": "sensor_authorization_refused"}, status=403)
            except ValidationError:
                return web.json_response({"error": "contract_violation"}, status=422)
            except (SQLAlchemyError, OSError, TimeoutError):
                return web.json_response({"error": "dependency_unavailable"}, status=503)

    async def unused_handler(request: web.Request) -> web.Response:
        return web.Response(status=404)

    application = web.Application(
        middlewares=[boundary],
        client_max_size=128 * 1024 + 1,
        handler_args={"auto_decompress": False},
    )
    for path in ("/sensor/v1/enroll", "/sensor/v1/heartbeat", "/sensor/v1/batches"):
        application.router.add_post(path, unused_handler)
    return application
