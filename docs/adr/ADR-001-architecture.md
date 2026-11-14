# ADR-001: Monorepo layout and component boundaries

* Status: Accepted (Phase 0)
* Date: 2026-11-14

## Context

AğNöbet combines a web UI, a Python control-plane API, future Python detection
workers, sensor configuration and ML experiments. These share data contracts
and must evolve together, but have different runtimes (Node.js, Python).

## Decision

1. A single repository with two workspace managers side by side:
   * **pnpm workspaces** for JavaScript (`apps/web`, `packages/config`).
   * **uv workspace** for Python (`apps/api`, `packages/schema`).
2. **Contracts live in `packages/schema`** as Pydantic v2 models (source of
   truth), with JSON Schema exported and committed for non-Python consumers.
3. **Only the API owns the database schema** (Alembic in `apps/api/migrations`).
   The web app talks only to the API.
4. **No empty placeholder directories.** `apps/detector`, `sensors/*`, `ml/`,
   `lab/`, `infrastructure/docker/` and root `tests/` from the initial plan are
   deferred until they contain real code; their responsibilities are recorded
   in `docs/architecture/system-overview.md`.
5. **`packages/ui` deferred.** With a single web app, shared components would be
   speculative; design tokens live in `apps/web/src/app/globals.css` and are
   documented in `docs/design/design-tokens.md`. Extract when a second consumer
   (e.g. a separate dashboard app) appears.
6. Local infrastructure via a root `docker-compose.yml` that runs only stateful
   dependencies (PostgreSQL, Redis); application processes run on the host for
   fast iteration. Container images for the apps come with deployment work.

## Consequences

* Two toolchains to install (Node + pnpm, Python + uv), documented in README.
* TypeScript types for contracts are not generated yet; the web app validates
  the few API responses it consumes by hand (`apps/web/src/lib/health.ts`).
  Codegen from JSON Schema is planned once the dashboard consumes contracts.
* Adding a component means creating its directory, registering it in the right
  workspace file, and updating `system-overview.md`.
