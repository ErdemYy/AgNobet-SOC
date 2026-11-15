# Phase 2A report — Authentication, authorization, sensor registry

* Date: 2026-11-15
* Baseline: Phase 1 commit `57e6ff5` (accepted)
* Design: [ADR-004](../adr/ADR-004-authentication-authorization.md) ·
  operations: [API security](../security/api-security.md) ·
  risks: [threat model](../security/threat-model.md)
* Status: delivered, **awaiting acceptance**

This phase was implemented in a session that was interrupted by a usage limit
(the frontend subagent ended with `HTTP 429`). It was then recovered and
completed in a second session. Every number below comes from commands
executed in the recovery session.

## 1. Recovery

* No other Claude session or dev server was running; nothing was staged.
  40 modified and ~45 untracked files were preserved as-is. No reset, clean or
  revert was used.
* Frontend state at recovery: complete. Typecheck and ESLint were clean, and
  Vitest had 231/232 passing (one jsdom timeout under parallel load). Every
  UI action maps 1:1 onto an implemented API route; there are no decorative
  controls.
* Infrastructure: AğNöbet's own containers were restarted with
  `--env-file .env --env-file .env.local` (Redis on **127.0.0.1:6380**, because
  host port 6379 belongs to another project's Redis, which was not touched).

## 2. Defects found and fixed during verification

| # | Defect | Fix |
|---|---|---|
| 1 | **Argon2id (64 MiB) ran synchronously inside the async login handler, inside an open DB transaction.** A few parallel logins stalled the whole event loop, telemetry included, and produced `500 TimeoutError`. This is a denial-of-service lever. | Hashing runs in worker threads (the GIL is released; verified) behind a `threading.BoundedSemaphore(4)`. Login no longer holds a pooled connection while hashing: read → verify → re-read in the write transaction, and a hash changed meanwhile counts as a failure. Admin create/reset also hash off the loop. New test `test_password_hashing_does_not_block_the_event_loop`. |
| 2 | `/admin/audit` overflowed horizontally by up to 22 px at 768 px with real failure/denied/sensor rows: CSS-table min-content (nowrap time, 12 rem details, unbreakable dotted action codes). | `lg:` for nowrap/min-width and `overflow-wrap:anywhere` for action codes. Re-probed all 20 filter combinations at 768/1024/1440 px: 0 px overflow. |
| 3 | `next dev`: the Turbopack dev runtime injects un-nonced `<style>` elements, all blocked by the CSP (dev pages lost their CSS). | Development-only `style-src 'self' 'unsafe-inline'`; scripts keep nonce + `strict-dynamic` in every mode, and production is unchanged. 0 violations in dev afterwards. ADR-004 §9. |
| 4 | Login used the generic 10 s client timeout. On a loaded host a slow (queued) login was reported as "server unreachable". | Login-specific budget `LOGIN_TIMEOUT_MS = 30 s`. |
| 5 | The e2e test "injected inline script is blocked" was invalid. `page.evaluate` runs through the DevTools protocol, which Chromium exempts from CSP, so the script ran. A probe proved the policy itself works: un-nonced parser-inserted scripts, inline handlers and string timers were all blocked. | Rewritten so the *page* executes the injected code (an un-nonced document under the real policy, an inline handler and a string timer), with browser violation reports as evidence. Stricter than before. |
| 6 | Stale Phase 1 assertions: migration head `0002` (now `0003`); `test_missing_required_rejected` was satisfied by process env vars. The audit e2e test read rows before the filtered response arrived. | Updated head and table set; the test clears the env vars itself; auto-retrying assertion. No assertion was weakened. |

Test-harness tuning (no assertion changed): Vitest `testTimeout` 15 s (jsdom
workers on a loaded Windows host); Playwright 4 local workers (`PW_WORKERS`
overrides; CI keeps its default); `test.slow()` on the one e2e test that
performs four Argon2 operations.

**Host contention observed.** During verification a background Blender process
used 3–12 of the 16 logical CPUs. With 8 Playwright browsers, Argon2 hashes
slowed to about 1 s each, and logins queued past client timeouts. The final
runs (below) pass with both 2 and 4 workers.

## 3. Test isolation (no development data touched)

* Integration tests, ingestion and Playwright ran against a separate database
  **`agnobet_test`** (same container) and **Redis DB index 1**. They were
  selected through process environment variables, which take precedence over
  `.env`/`.env.local`. The procedure is in README → *Isolated test database*.
* The test DB was populated by the real Phase 1 pipeline:
  `agnobet-ingest analyze` (Suricata 8.0.8 + Zeek 9.0.1) → Redis Streams →
  `consume` gave 24 observations (Suricata 13, Zeek 11), 0 pending, 0
  dead-lettered, run `persisted`.
* Development database before vs after: 2 runs, 24 observations, 0 users,
  0 sensors, 9 audit events. The observation-id fingerprint
  `md5 = 4bccd630507e805aa637ad3b266cfddc` is **identical**, and the
  development audit table did not grow either.
* Ephemeral e2e accounts are deleted by global teardown (verified: 0 left).
  Users created through the UI by tests (`e2e-user-*`, deactivated) and audit
  rows remain in `agnobet_test` by design.

## 4. Results (executed)

| Gate | Result |
|---|---|
| `docker compose config` / `up --wait` | OK; postgres 17.6 and redis 8.2 healthy |
| Alembic | empty → 0001 → 0002 → 0003 OK; 0003 ↔ 0002 round-trip OK; scratch-DB round-trip test OK |
| Ruff format / lint | 69 files formatted, all checks passed |
| mypy (strict) | no issues, 50 source files |
| pytest (unit + integration) | **284 passed, 1 skipped** (285 total: 167 unit, 118 integration incl. 3 real-engine). Skip: symlink creation not permitted on this Windows host |
| TypeScript / ESLint | clean (`--max-warnings=0`) |
| Vitest | **233 passed**, 17 files |
| `next build` | OK; 8 dynamic routes + Proxy |
| Playwright (Edge 'msedge', real API + DB) | **55/55** with 2 workers (1.0 min) and **55/55** with 4 workers (45.9 s) |
| CSP, production | e2e: 0 violations on every page; nonce fresh per request; no `unsafe-eval`/`unsafe-inline` in `script-src` |
| CSP, development | `next dev` probe in Edge: hydration OK, HMR WebSocket under `connect-src 'self'`, 0 violations |

The Playwright suite covers 375/768/1440 px layouts, login validation,
success, generic invalid-credential errors, the expired-session banner,
logout, protected redirects, the open-redirect guard, ADMIN vs ANALYST
navigation, API 403s, user create/deactivate, duplicate and weak passwords,
self-targeting warnings, sensor register/disable/conflict, audit
filter/paginate/no-secrets, CSRF refusal, CSP, the mobile menu and Turkish/
English.

## 5. R-01 (unauthenticated API access) — live verification

Live sweep against the running servers. The route inventory was taken from
the app's OpenAPI model.

* 23 routes: 6 public (liveness, readiness, system info, login, logout,
  session) and 17 protected. **All 17 answered 401** to anonymous requests,
  both directly (`:8000`) and through the BFF (`:3000`), 34 of 34.
* Cookie: `__Host-agnobet_session; HttpOnly; Secure; SameSite=strict; Path=/`,
  no `Domain`, `Max-Age` 43199 s (12 h absolute).
* ADMIN and ANALYST each retrieved **24/24** events, exactly the database
  contents. ANALYST → `403` on `/api/v1/admin/users` and `/api/v1/admin/audit`.
  An admin write without `X-CSRF-Token` → `403 csrf_failed`.
* After logout, replaying the old cookie → **`401 session_expired`**
  (server-side invalidation). Idle and absolute expiry, deactivation and
  revocation are covered by `test_auth.py`.

**R-01 is resolved for API access.** SSO/MFA (R-15) and machine
authentication for sensors (R-16) remain open, as tracked in the threat model.

## 6. Security scan

* All 109 files that would be committed were checked against the real
  secret values in `.env`/`.env.local`: no match. A pattern scan (private
  keys, cloud/API tokens, JWTs, hard-coded password assignments) found only
  UI labels.
* `.env`, `.env.local`, `apps/web/test-results/` (e2e credentials file,
  screenshots), `/data/` (run artefacts) and `graphify-out/` are git-ignored.
* No default administrator credentials exist. The first admin is created by
  `agnobet-admin bootstrap` (no echo). The development database currently
  has **no users**, so run the bootstrap before signing in.

## 7. Graphify

`graphify update .` (0.9.90, AST only): 1818 nodes, 5185 edges, 82
communities (Phase 1: 1170 nodes). The static edges confirm one enforcement
core: `telemetry.py`, `sensors.py` and `admin_cli.py` → `auth.py`;
`auth_models.py` → `db.py`; ingest `normalize.py` → API `sensor_ids.py`
(shared deterministic sensor id). The frontend and backend have **no code
edge** (the only path runs through documentation). Their real coupling is
HTTP, listed with the other runtime-only links in
[system overview](../architecture/system-overview.md#runtime-topology-phase-2a).
`graphify-out/` is not committed.

## 8. Known limitations

* Local accounts only: no SSO/MFA (R-15) and no TLS. Keep everything on
  loopback; production settings refuse insecure cookies, missing trusted
  origins and enabled telemetry.
* No sensor enrollment or machine authentication (R-16); `remote` sensors are
  inventory only.
* Login throughput is deliberately bounded (4 concurrent Argon2id hashes per
  API process). Under a flood, logins queue rather than fail; throttling and
  edge rate limiting (R-11) remain the outer defence.
* Expired and revoked session rows are retained (R-18). The audit trigger can
  be dropped by the DB owner role (R-10).
* `next dev` relaxes `style-src` for injected `<style>` elements
  (development only).
