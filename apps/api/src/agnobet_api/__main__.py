"""Development entrypoint: ``uv run agnobet-api``.

Binds to 127.0.0.1 only. Production serving (TLS, workers, reverse proxy) is
not configured here.

Forwarded headers: ``X-Forwarded-For`` is honoured **only** from the peers in
``AGNOBET_FORWARDED_ALLOW_IPS`` (default ``127.0.0.1`` = the local Next.js BFF
that proxies ``/api/*``). From any other peer the header is ignored, so it can
never turn a remote client into "loopback". Login throttling and the audit
trail therefore see the browser's address, not the proxy's.
"""

from __future__ import annotations

import os

import uvicorn

from agnobet_api.config import get_settings


def main() -> None:
    settings = get_settings()  # fail fast on invalid configuration
    uvicorn.run(
        "agnobet_api.main:create_app",
        factory=True,
        host="127.0.0.1",
        port=int(os.environ.get("AGNOBET_API_PORT", "8000")),
        reload=settings.env == "development",
        log_level="info",
        server_header=False,
        proxy_headers=True,
        forwarded_allow_ips=os.environ.get("AGNOBET_FORWARDED_ALLOW_IPS", "127.0.0.1"),
    )


if __name__ == "__main__":
    main()
