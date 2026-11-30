"""Application factory."""

from __future__ import annotations

import re
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from agnobet_api import __version__
from agnobet_api.auth import UNSAFE_METHODS
from agnobet_api.auth_routes import admin_router, auth_router
from agnobet_api.config import Settings, get_settings
from agnobet_api.db import create_engine
from agnobet_api.detections import router as detections_router
from agnobet_api.governance import router as governance_router
from agnobet_api.incidents import router as incidents_router
from agnobet_api.intelligence import router as intelligence_router
from agnobet_api.log import configure_logging, get_logger
from agnobet_api.ml import router as ml_router
from agnobet_api.readiness import expected_schema_revision
from agnobet_api.routes import api_router, health_router
from agnobet_api.sensor_operations import router as sensor_operations_router
from agnobet_api.sensors import router as sensors_router
from agnobet_api.telemetry import router as telemetry_router
from agnobet_api.visualization import router as visualization_router

# HTTPException details that are fixed, non-sensitive codes safe to return.
SAFE_ERROR_CODES = {
    "operations_unavailable",
    "enrollment_refused",
    "visualization_unavailable",
    "not_found",
    "not_authenticated",
    "session_expired",
    "invalid_credentials",
    "too_many_attempts",
    "auth_unavailable",
    "forbidden",
    "csrf_failed",
    "csrf_origin",
    "username_taken",
    "last_admin",
    "no_changes",
    "sensor_conflict",
    "sensor_changed",
    "password_too_short",
    "password_too_long",
    "password_contains_username",
    "password_too_common",
    "telemetry_disabled",
    "local_access_only",
    "invalid_cursor",
    "invalid_time_range",
    "detections_unavailable",
    "incidents_unavailable",
    "incident_conflict",
    "invalid_transition",
    "disposition_required",
    "reason_required",
    "not_assignee",
    "assignee_invalid",
    "incident_closed",
    "note_conflict",
    "payload_too_large",
    "intelligence_unavailable",
    "provider_disabled",
    "provider_unconfigured",
    "refresh_in_progress",
    "ml_unavailable",
    "model_conflict",
    "activation_refused",
    "active_model_exists",
}

MAX_API_BODY_BYTES = 64 * 1024
"""Upper bound for any API request body (the largest legitimate one is far smaller)."""

log = get_logger("app")

_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")

# JSON API: nothing may be loaded, framed or executed from its responses.
API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-site",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Clients are lazy: the API starts (and reports liveness) even when
        # dependencies are down; readiness reflects their real state.
        app.state.settings = settings
        app.state.engine = create_engine(settings)
        app.state.redis = Redis.from_url(
            settings.redis_url.get_secret_value(),
            socket_connect_timeout=settings.dependency_timeout_seconds,
            socket_timeout=settings.dependency_timeout_seconds,
        )
        app.state.expected_revision = expected_schema_revision()
        log.info("api starting", extra={"env": settings.env, "version": __version__})
        try:
            yield
        finally:
            await app.state.redis.aclose()
            await app.state.engine.dispose()
            log.info("api stopped")

    app = FastAPI(
        title="AgNobet API",
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["X-Request-ID"],
        expose_headers=["X-Request-ID"],
        max_age=600,
    )

    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        incoming = request.headers.get("x-request-id", "")
        request_id = incoming if _REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex
        request.state.request_id = request_id
        blocked = _origin_violation(request, settings)
        response: Response
        try:
            if blocked is not None:
                # CSRF defence: state-changing requests must come from a trusted
                # origin, checked before any route (deny by default).
                response = JSONResponse({"error": blocked}, status_code=403)
            else:
                response = await call_next(request)
        except Exception:
            log.exception(
                "unhandled error", extra={"request_id": request_id, "path": request.url.path}
            )
            response = JSONResponse({"error": "internal_error", "request_id": request_id}, 500)
        response.headers["X-Request-ID"] = request_id
        for key, value in SECURITY_HEADERS.items():
            response.headers.setdefault(key, value)
        path = request.url.path
        if not (settings.docs_enabled and (path.startswith("/docs") or path == "/openapi.json")):
            response.headers.setdefault("Content-Security-Policy", API_CSP)
        if path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        if isinstance(exc.detail, str) and exc.detail in SAFE_ERROR_CODES:
            code = exc.detail
        return JSONResponse(
            {"error": code}, status_code=exc.status_code, headers=getattr(exc, "headers", None)
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Field locations only; never echo submitted values back.
        fields = [".".join(str(p) for p in e.get("loc", ())) for e in exc.errors()]
        return JSONResponse({"error": "validation_error", "fields": fields}, status_code=422)

    # Outermost: reject unexpected Host headers (DNS-rebinding protection).
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.allowed_hosts))

    app.include_router(health_router)
    app.include_router(api_router)
    app.include_router(telemetry_router)
    app.include_router(visualization_router)
    app.include_router(auth_router)
    app.include_router(admin_router)
    app.include_router(sensors_router)
    app.include_router(sensor_operations_router)
    app.include_router(governance_router)
    app.include_router(detections_router)
    app.include_router(incidents_router)
    app.include_router(intelligence_router)
    app.include_router(ml_router)
    # Outermost of all: refuse oversized bodies while they stream in, before any
    # parsing (FastAPI decodes JSON bodies before route dependencies run).
    app.add_middleware(BodyLimit, limit=MAX_API_BODY_BYTES)
    return app


class BodyLimit:
    """Pure ASGI middleware: 413 when a request body exceeds ``limit`` bytes, by
    declared ``Content-Length`` or by the bytes actually received (chunked).

    Bodies of unsafe methods are read up front (bounded by ``limit``) and
    replayed to the application, so an oversized body is refused before any
    parsing and the client gets a clear 413 rather than a parse error."""

    def __init__(self, app: ASGIApp, limit: int) -> None:
        self.app = app
        self.limit = limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method") not in UNSAFE_METHODS:
            await self.app(scope, receive, send)
            return
        for name, value in scope.get("headers", []):
            if name == b"content-length" and (not value.isdigit() or int(value) > self.limit):
                await self._reject(scope, send)
                return
        chunks: list[bytes] = []
        size = 0
        while True:
            message = await receive()
            if message["type"] != "http.request":  # client went away
                return
            body = message.get("body", b"")
            size += len(body)
            if size > self.limit:
                await self._reject(scope, send)
                return
            chunks.append(body)
            if not message.get("more_body", False):
                break
        buffered: list[Message] = [
            {"type": "http.request", "body": b"".join(chunks), "more_body": False}
        ]

        async def replay() -> Message:
            if buffered:
                return buffered.pop()
            return await receive()

        await self.app(scope, replay, send)

    @staticmethod
    async def _reject(scope: Scope, send: Send) -> None:
        response = JSONResponse({"error": "payload_too_large"}, status_code=413)
        response.headers.update(SECURITY_HEADERS)
        response.headers["Content-Security-Policy"] = API_CSP
        response.headers["Cache-Control"] = "no-store"
        await response(scope, _empty_receive, send)


async def _empty_receive() -> Message:
    return {"type": "http.request", "body": b"", "more_body": False}


def _origin_violation(request: Request, settings: Settings) -> str | None:
    """``None`` if allowed. Safe methods are always allowed here; unsafe ones
    need an ``Origin`` header that is on the trusted list."""
    if request.method not in UNSAFE_METHODS:
        return None
    origin = request.headers.get("origin")
    if origin is None or origin.rstrip("/") not in settings.trusted_origins:
        return "csrf_origin"
    return None
