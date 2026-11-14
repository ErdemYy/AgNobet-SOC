# Phase 0 report — Foundation

* Date: 2026-11-14
* Scope: architecture, developer environment, infrastructure, documentation, minimal vertical slice.
* Result legend: **PASS** (executed, succeeded) · **FAIL** · **BLOCKED** (could not run) · **NOT TESTED**.

## Environment (verified)

| Tool | Version |
|---|---|
| Windows 11 Home | 10.0.26300 |
| Node.js | 24.19.0 |
| pnpm | 12.6.0 |
| Python | 3.12.10 |
| uv | 0.12.23 |
| Docker / Compose | 29.6.2 / v5.3.1 (Docker Desktop, WSL2 backend) |
| git | 2.55.0 |
| graphify | 0.9.90 |
| Images | postgres:17.6-alpine, redis:8.2-alpine |

Docker Desktop was not running at start; it was launched (no configuration changed).

## Quality gates

| Gate | Command | Result |
|---|---|---|
| Compose config | `docker compose config --quiet` | PASS |
| PostgreSQL + Redis healthy | `docker compose up -d --wait` | PASS |
| Python deps | `uv sync --all-packages` | PASS |
| Format | `uv run ruff format --check .` | PASS |
| Lint | `uv run ruff check .` | PASS |
| Types | `uv run mypy` (strict, 17 files) | PASS |
| Migrations | `uv run alembic -c apps/api/alembic.ini upgrade head` → `0001 (head)` | PASS |
| Python tests | `uv run pytest` → **59 passed** (incl. 4 integration tests on real PostgreSQL/Redis) | PASS |
| JS deps | `pnpm install` (lockfile passes pnpm supply-chain policy) | PASS |
| Typecheck | `pnpm typecheck` | PASS |
| ESLint | `pnpm lint` (0 warnings allowed) | PASS |
| Unit tests | `pnpm test` → **20 passed** (Vitest + RTL) | PASS |
| Production build | `pnpm build` (Next.js 16.4.6, Turbopack) | PASS |
| Browser smoke | `PW_CHANNEL=chrome pnpm e2e` → **7 passed** (real API + `next start`) | PASS |
| Responsive 375 / 768 / 1440 | e2e: no horizontal overflow, correct nav mode, screenshots reviewed | PASS |
| Frontend → backend health | e2e: pill reaches `connected`, DB/Redis "Hazır" from real response | PASS |
| API live smoke | `curl` on `/health/live`, `/health/ready` (200), `/api/v1/system/info`, `/docs` (dev) | PASS |
| Dependency failure | Redis stopped → `/health/ready` 503 `redis: down/unreachable`; restarted → 200 | PASS |
| CI workflow on GitHub | `.github/workflows/ci.yml` | NOT TESTED (not pushed, by instruction) |
| Playwright bundled Chromium | `playwright install chromium` | BLOCKED (network ~30 KB/s); system Chrome used via `PW_CHANNEL=chrome` |

### Observations

* During the parallel e2e run one readiness probe logged `database check timed out`
  (2 s budget) while 7 browser workers and the web server were starting. Measured
  latency in isolation: cold 56–73 ms, warm ~18 ms. The next probe succeeded and the
  test passed. Recorded, not hidden; revisit if it recurs under normal load.
* `eslint@9.39.5` is reported deprecated by npm. ESLint 10 is not used because
  `eslint-plugin-react` (via `eslint-config-next`) declares peer support up to v9.
* TypeScript **6.0.3** is used instead of 7.x because `typescript-eslint` supports `<6.1`.
* pnpm 12 auto-added a `minimumReleaseAgeExclude` entry for Playwright 1.65.1
  (published one day earlier). This was reverted: Playwright pinned to 1.65.0 and
  `minimumReleaseAgeStrict: true` set.

## Design reference

Live site fetched and analysed statically (HTML + 8 stylesheets). It was **not**
rendered interactively; see `docs/design/design-reference.md` for exactly what was
and was not inspected.

## Graphify

* Installation inspected: `CLAUDE.md` section and `.claude/settings.json`
  PreToolUse hooks (preserved unchanged).
* Supported invocation verified from `graphify --help` and `CLAUDE.md`: `graphify update .`
  (AST only, no LLM).
* Result: 538 nodes, 935 edges, 28 communities from 73 files; `graphify path` /
  `graphify explain` queries work. Output in `graphify-out/` (git-ignored; regenerate locally).
* Limits: the browser → API link is an HTTP call, so it does not appear as a static edge;
  docs were only captured structurally (semantic doc extraction not run).

## Deviations from the requested structure

Documented in ADR-001: `apps/detector`, `sensors/`, `ml/`, `lab/`, `infrastructure/docker/`,
root `tests/` and `packages/ui` are deferred to avoid empty placeholders.

## Open items carried forward

See `docs/security/threat-model.md` (R-01 authentication is the blocker for any data endpoint).

## Recommendation

All executable Phase 0 gates pass. Recommended for **acceptance after owner review**,
with two caveats: CI has not run on GitHub, and the design study must be
complemented by an interactive browser review at the start of the landing-page work.
