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

from agnobet_api import __version__
from agnobet_api.auth import UNSAFE_METHODS
from agnobet_api.auth_routes import admin_router, auth_router
from agnobet_api.config import Settings, get_settings
from agnobet_api.db import create_engine
from agnobet_api.detections import router as detections_router
from agnobet_api.log import configure_logging, get_logger
from agnobet_api.readiness import expected_schema_revision
from agnobet_api.routes import api_router, health_router
from agnobet_api.sensors import router as sensors_router
from agnobet_api.telemetry import router as telemetry_router

# HTTPException details that are fixed, non-sensitive codes safe to return.
SAFE_ERROR_CODES = {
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
    "password_too_short",
    "password_too_long",
    "password_contains_username",
    "password_too_common",
    "telemetry_disabled",
    "local_access_only",
    "invalid_cursor",
    "invalid_time_range",
    "detections_unavailable",
}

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
    app.include_router(auth_router)
    app.include_router(admin_router)
    app.include_router(sensors_router)
    app.include_router(detections_router)
    return app


def _origin_violation(request: Request, settings: Settings) -> str | None:
    """``None`` if allowed. Safe methods are always allowed here; unsafe ones
    need an ``Origin`` header that is on the trusted list."""
    if request.method not in UNSAFE_METHODS:
        return None
    origin = request.headers.get("origin")
    if origin is None or origin.rstrip("/") not in settings.trusted_origins:
        return "csrf_origin"
    return None
