# ADR-002: Backend stack

* Status: Accepted (Phase 0)
* Date: 2026-11-14

## Decision

| Concern | Choice | Version (locked in `uv.lock`) |
|---|---|---|
| Language | Python ≥ 3.12 | 3.12.10 locally |
| HTTP framework | FastAPI | 0.162.7 |
| Validation / settings | Pydantic v2, pydantic-settings | 2.14.3 / 2.16.3 |
| ORM | SQLAlchemy 2 (async) | 2.0.57 |
| PostgreSQL driver | **asyncpg** | 0.32.0 |
| Migrations | Alembic (async env) | 1.20.1 |
| Redis client | redis-py (asyncio) | 8.1.0 |
| ASGI server | Uvicorn | 0.54.0 |
| Lint / format | Ruff | 0.17.5 |
| Types | mypy `--strict` + pydantic plugin | 2.4.1 |
| Tests | pytest + pytest-asyncio + httpx ASGI transport | 9.2.0 / 1.5.0 |
| Package manager | uv workspace | 0.12.x |

### Why asyncpg rather than psycopg 3

psycopg 3's async mode does not work with Windows' default `ProactorEventLoop`,
which is the primary developer platform here. asyncpg works on all platforms.

### Why FastAPI

Typed request/response models shared with Pydantic contracts, generated
OpenAPI (served only in `development`), first-class async for I/O-bound probes
and future streaming endpoints.

## Rules adopted

* Settings validated at startup; secrets held as `SecretStr`; `CHANGE_ME`
  placeholders rejected; wildcard CORS rejected; production requires https
  origins and an authenticated Redis URL.
* Readiness checks talk to real dependencies with hard timeouts; failure
  responses expose coarse reason codes only.
* All DB access via SQLAlchemy parameter binding; no string-built SQL with
  user input.
* JSON structured logs; drivers' exception messages are not logged (they can
  contain hosts/credentials) — only the exception type.

## Consequences

* Integration tests require Docker (PostgreSQL + Redis).
* ClickHouse, LightGBM and stream consumers are explicitly **not** dependencies yet.
