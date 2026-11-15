# ADR-004: Authentication, authorization, sessions and sensor registry

* Status: Proposed (Phase 2A) — becomes Accepted with Phase 2A acceptance
* Date: 2026-11-14
* Resolves: threat model **R-01** for unauthenticated API access (see §8)
* Related: [ADR-003](ADR-003-telemetry-pipeline.md), [API security](../security/api-security.md)

## Context

Phase 1 shipped read-only telemetry endpoints protected only by "loopback
peer + Host allow-list" (accepted temporarily as R-01). Before any real
monitoring or remote access, AğNöbet needs real users, roles, server-side
sessions, an auditable administration path and a persisted sensor inventory.
The UI is Next.js (port 3000) and the API is FastAPI (port 8000), both on
127.0.0.1 in development.

## Decision

### 1. Opaque server-side sessions in a hardened cookie (no bearer tokens in JS)

* Login (`POST /api/v1/auth/login`) issues a random 256-bit token
  (`secrets.token_urlsafe(32)`). PostgreSQL stores only `SHA-256(token)`
  (`user_sessions.id`); a database leak does not yield usable sessions.
* Cookie: `__Host-agnobet_session`, `HttpOnly`, `Secure`, `SameSite=Strict`,
  `Path=/`, no `Domain` (host-only), `Max-Age` = absolute lifetime.
* Lifetime: sliding idle timeout **30 min** (renewed at most once a minute) and
  an absolute cap of **12 h**. A new session id on every login (no fixation).
* Server-side invalidation: logout, password reset, role change, deactivation
  and admin "revoke sessions" set `revoked_at`; deactivated users fail the
  session lookup immediately.
* Nothing session-related is stored in `localStorage`/`sessionStorage`.

### 2. Same-origin BFF instead of credentialed CORS

The browser talks only to the Next.js origin. Next.js rewrites `/api/*` and
`/health/*` to the API (`AGNOBET_API_INTERNAL_URL`, default
`http://127.0.0.1:8000`). Consequences:

* the cookie is first-party and host-only; no `Access-Control-Allow-Credentials`;
* production can serve UI and API behind one TLS origin with the same shape;
* the API stays the **only** enforcement point; Next.js route guards are UX.

Cookies ignore ports, and Chromium treats `http://127.0.0.1` and
`http://localhost` as secure contexts. This was verified with Edge on
2026-11-14: a `__Host-`/`Secure` cookie is stored and sent. Local development
therefore uses exactly the production cookie settings. The only
development-specific switch is `AGNOBET_SESSION_COOKIE_SECURE=false`, for
plain HTTP on a non-loopback host. Production refuses it.

### 3. CSRF: trusted Origin + session-bound token

* Middleware rejects every `POST/PUT/PATCH/DELETE` whose `Origin` is missing or
  not in `AGNOBET_CORS_ORIGINS`, before routing (`403 csrf_origin`). This also
  covers login CSRF.
* Authenticated unsafe requests also need
  `X-CSRF-Token = HMAC-SHA256(session token, "agnobet-csrf-v1")`, compared in
  constant time (`403 csrf_failed`). The UI obtains the token from the login
  response or `GET /api/v1/auth/session`. It can only be computed with the
  HttpOnly cookie, and it reveals nothing about the session token, so no extra
  server secret or storage is needed.
* `SameSite=Strict` is a third, independent layer.

### 4. Passwords and login abuse

* Argon2id (argon2-cffi 25.1.0 defaults: t=3, m=64 MiB, p=4; RFC 9106
  low-memory profile). Hashes are upgraded on login if the parameters change.
  A DB CHECK requires `$argon2id$` hashes.
* Hashing never runs on the event loop. `verify_password_async` /
  `hash_password_async` run it in a worker thread (argon2-cffi releases the
  GIL). A process-wide `threading.BoundedSemaphore(4)` caps parallel hashes,
  bounding memory to 4 × 64 MiB during a login flood. Login reads the stored
  hash, releases its database connection, verifies, and then re-reads the
  user in the write transaction. A hash that changed in between (a concurrent
  reset) counts as a failure. *Found during Phase 2A verification:* hashing
  inline inside the async handler stalled every request, telemetry included,
  under a few parallel logins and produced 500s (`TimeoutError` on
  dependencies). Regression test:
  `test_password_hashing_does_not_block_the_event_loop`.
* Policy: 12–128 characters, must not contain the username, rejects
  trivially weak values (NIST SP 800-63B style — length over composition).
* No enumeration: unknown names, wrong passwords and inactive accounts all
  answer `401 invalid_credentials`. Unknown names are verified against a
  dummy Argon2id hash, so their timing matches.
* Throttling (Redis): at most 5 failures per account and 20 per client
  address per 15 minutes; then `429 too_many_attempts` with `Retry-After`.
  Account keys use a hash of the name, so unknown names are throttled
  identically. If Redis is down, login **fails closed** (`503 auth_unavailable`).

### 5. Authorization: two roles, centralized, deny by default

| Capability | ADMIN | ANALYST |
|---|---|---|
| Telemetry (`/api/v1/telemetry/*`) | all observations | only observations from sensors registered with `analyst_visible=true` |
| Sensor registry read (`/api/v1/sensors*`) | all | visible sensors only (others → 404) |
| Sensor register / update (`/api/v1/admin/sensors*`) | ✓ | 403 |
| Users, password reset, session revocation (`/api/v1/admin/users*`) | ✓ | 403 |
| Audit history (`/api/v1/admin/audit`) | ✓ | 403 |

* `require_user` → 401; `require_admin` → 403 (and an `access.denied` audit
  record). Routers attach them as router-level dependencies.
* `PUBLIC_ROUTES` lists the only unauthenticated routes: liveness, readiness,
  system info, login, logout, session. A test walks the app's OpenAPI model and
  fails if any other route answers without a session. Future streaming APIs
  inherit this.
* Request bodies use `extra="forbid"`, so `role`, `id`, `password_hash` or
  `is_active` cannot be smuggled into create/login/update payloads.
* Users cannot change their own role. The last active admin cannot be demoted
  or deactivated (`409 last_admin`, row-locked against races).
* The Phase 1 controls still apply first: Host allow-list, loopback-only
  telemetry, telemetry `disabled` mode.

### 6. Administrator bootstrap and recovery (CLI, never HTTP)

`agnobet-admin bootstrap` creates the first ADMIN only while none exists. It
uses an advisory lock against concurrent runs and refuses afterwards (exit 3).
The password is read without echo (typed twice), or from stdin with
`--password-stdin`; it is never printed or logged. The API never creates
users at startup, and there are no default credentials. Recovery
(`recover-admin --confirm`, `reset-password`) needs shell plus database
credentials, i.e. local control of the deployment. Every command is audited
as actor `agnobet-admin-cli`.

### 7. Sensor registry

`sensors` table: name, kind (suricata | zeek), mode (`offline_pcap` |
`remote`), engine/config versions, description, hostname, CIDR scope,
`enabled`, `analyst_visible`, registered_at/by. The status is **derived on
read**, never stored:

* `disabled`: the sensor is administratively disabled.
* `error`: the latest analysis run reported this engine failed, with no data
  since.
* `active`: data was persisted within 15 minutes.
* `inactive`: older data only.
* `registered`: no data ever.

Offline-PCAP sensors reuse the deterministic id that Phase 1 stamps on
observations, so the evidence is real. `remote` sensors are inventory only:
there is no enrollment, credential or ingestion path, so they can never
appear active.

### 8. Audit

Login success/failure/denial, logout, bootstrap/recovery, user create/update,
password reset, session revocation, sensor register/update and every 403 are
written to the append-only `audit_events` table. Each is a validated
`AuditEvent` in its own transaction, so failures are recorded even when the
request fails. Details never contain passwords, tokens or session ids. Login
names appear only as `sha256:` fingerprints, because a mistyped name may be a
password.

### 9. Browser security of the web app (CSP)

`apps/web/src/proxy.ts` issues a fresh nonce per page request. `buildCsp`
(`src/lib/csp.ts`) then emits:

| Directive | Production (`next start`) | Development (`next dev`) |
|---|---|---|
| `script-src` | `'self' 'nonce-…' 'strict-dynamic'` | same + `'unsafe-eval'` (React dev tooling) |
| `style-src` | `'self' 'nonce-…'` | `'self' 'unsafe-inline'`: the Turbopack dev runtime injects un-nonced `<style>` elements; the nonce must be omitted because browsers ignore `'unsafe-inline'` when a nonce is present |
| `style-src-attr` | `'unsafe-inline'` (React SSR `style=""` attributes) | same |
| `connect-src` / `default-src` / `img-src` / `font-src` | `'self'` (`img-src` also `data: blob:`) | same (HMR WebSocket is same-origin) |
| `object-src` / `frame-ancestors` | `'none'` | same |
| `base-uri` / `form-action` | `'self'` | same |

There is no wildcard source and no `unsafe-inline` for scripts in any mode.
`upgrade-insecure-requests` is left out only because local development is
plain HTTP; it returns with TLS (production requirement 1). Verified in Edge:
there are zero violations across all pages of the production build (e2e),
and zero in `next dev` after the style exception. Un-nonced inline scripts,
inline event handlers and string-to-code are blocked and reported (e2e
`an injected inline script is blocked by the policy`). Note: code passed to
Playwright's `page.evaluate` runs through the DevTools protocol, which
Chromium exempts from CSP, so CSP tests must make the *page* execute the
injected code.

## Alternatives considered

| Option | Why not |
|---|---|
| JWT access/refresh tokens in JS storage | XSS-exfiltratable; revocation needs a server-side list anyway. |
| Credentialed CORS from :3000 to :8000 | Works same-site, but needs `allow_credentials`, and production would need sibling domains. The BFF is simpler and tighter. |
| CSRF token stored server-side | Equivalent security to the HMAC derivation, but more state and no recovery after a page reload without rotation. |
| OIDC / SSO now | The right production target for humans (roadmap), but it needs an IdP. Local accounts are the foundation and remain the break-glass path. |
| Account lockout | Lets attackers lock out admins; time-window throttling chosen instead. |

## Consequences

* R-01 is resolved for local API access: every telemetry, sensor and admin
  route requires a valid session (verified by tests, including from localhost).
* Production still refuses to start with telemetry enabled
  (`TELEMETRY_ACCESS=disabled`), without `Secure` cookies, or without trusted
  origins. Remote exposure needs TLS, a reverse proxy and a deployment review
  (Phase 2B+).
* Remaining production requirements are in
  [api-security.md](../security/api-security.md#production-requirements).
