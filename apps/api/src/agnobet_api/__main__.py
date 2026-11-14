"""Development entrypoint: ``uv run agnobet-api``.

Binds to 127.0.0.1 only. Production serving (TLS, workers, reverse proxy) is
out of scope for Phase 0.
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
    )


if __name__ == "__main__":
    main()
