# API security

## Phase 5B — ayrı makine sınırı

Browser/session API'sine sensor secret teslimi veya public ingestion route'u
eklenmez. ADMIN hazırlık/onay/iptal ve ANALYST scope/404, CSRF ve CSP korunur.
Makine yolu ayrı, doğrudan mTLS ve izole loopback laboratuvardır:
[bağlantı/enrollment](../architecture/sensor-connectivity-and-enrollment.md),
[kalıcı kabul/heartbeat](../architecture/sensor-ingestion-and-heartbeat.md).
Sertifika kimliği HTTP header'dan alınmaz; server scope'u client JSON'u belirlemez.
Normal runtime superuser/owner hesabıyla DB bağlantısını reddeder; migration
ayrı açık control-plane yoludur. API Redis kimliği stream yazamaz.

## Phase 5A — sensör operasyonları

[Sensör güven sözleşmesi](../architecture/sensor-trust.md#yeni-yerel-api-sözleşmesi)
yeni yerel endpoint, hata ve rol matrisini tanımlar. Mevcut session/CSRF,
Host/loopback, sensor scope, CSP ve 64KiB body sınırı korunur. Enrollment
token üretme/redeem endpoint'i ve public ingestion route'u yoktur. ADMIN
parmak izi hazırlığı, ayrı onay ve iptal yapabilir; ANALYST yalnız görünür
sensörlerin secretsız metadata'sını alır. Uzak ingestion ve destructive
cleanup ayarları true yapılamaz. Operasyon/retention endpoint'leri ADMIN-only'dir.

How the AğNöbet API is protected (as of Phase 2A), how to operate it locally,
and what production still requires. Design rationale: [ADR-004](../adr/ADR-004-authentication-authorization.md).

## Request pipeline (outermost first)

1. **Host allow-list** (`AGNOBET_ALLOWED_HOSTS`, default `127.0.0.1,localhost`,
   no wildcards). Any other `Host` gets `400`; `X-Forwarded-Host` and
   `Forwarded` are ignored.
2. **Request context**: a request id is assigned, and the **CSRF origin gate**
   runs. Any `POST/PUT/PATCH/DELETE` without a trusted `Origin` gets
   `403 csrf_origin` before routing.
3. **Route dependencies**:
   * telemetry: `telemetry_access` mode (503 / 403 for non-loopback) → session;
   * everything else: session (`401`) → role (`403`).
4. **Handlers**: bodies use `extra="forbid"`; query parameters are validated;
   only parameterised SQL is used.
5. **Response headers**:
   * `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'`
   * `Cache-Control: no-store` on `/api/*`
   * `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`,
     `Permissions-Policy`, `Cross-Origin-Resource-Policy`, `X-Request-ID`
6. **Errors**: `{"error": <fixed code>}` only. Submitted values, driver
   messages and hosts are never echoed.

## Endpoint matrix

| Method & path | Anonymous | Analyst | Admin |
|---|---|---|---|
| `GET /health/live`, `GET /health/ready`, `GET /api/v1/system/info` | ✓ | ✓ | ✓ |
| `POST /api/v1/auth/login` (trusted Origin required) | ✓ | ✓ | ✓ |
| `POST /api/v1/auth/logout`, `GET /api/v1/auth/session` | ✓ (no-op / 401) | ✓ | ✓ |
| `GET /api/v1/telemetry/{events,events/{id},runs,runs/{id},summary,health}` | 401 | ✓ scoped | ✓ |
| `GET /api/v1/sensors`, `GET /api/v1/sensors/{id}` | 401 | ✓ visible only | ✓ |
| `GET /api/v1/detections/{signals,signals/{id},summary,detectors}` (loopback, telemetry access mode) | 401 | ✓ signals whose sensors are all visible; no detector config | ✓ incl. config |
| `GET /api/v1/incidents`, `…/summary`, `…/{id}`, `…/{id}/timeline`, `…/{id}/evidence` (loopback, telemetry access mode) | 401 | ✓ incidents whose sensors are all visible (others 404, excluded from counts) | ✓ |
| `GET /api/v1/incidents/assignees` | 401 | ✓ only self | ✓ all active users |
| `POST /api/v1/incidents/{id}/notes` | 401 | ✓ visible incidents | ✓ |
| `POST /api/v1/incidents/{id}/assign` | 401 | ✓ claim unassigned / release own | ✓ any active user |
| `POST /api/v1/incidents/{id}/{transition,disposition,severity}` | 401 | ✓ assignee only; reopening a closed case → 403 | ✓ |
| `GET /api/v1/intelligence/{summary,providers,providers/{id},indicators,indicators/{id},matches,vulnerabilities}` | 401 | ✓ feed data; matches/counts sensor-scoped; no provider URL/config/history | ✓ incl. refresh history |
| `POST /api/v1/intelligence/providers/{id}/refresh` (queues only) | 401 | 403 | ✓ |
| `GET /api/v1/ml/{health,models,models/{id},evaluations,drift}` (loopback, telemetry access mode) | 401 | ✓ aggregate model statements; never artifact paths or bytes | ✓ |
| `GET /api/v1/ml/{inferences,inferences/{id},anomalies}` | 401 | ✓ rows from visible sensors only (others 404) | ✓ |
| `POST /api/v1/ml/models/{id}/{activate,retire}` (gated, `expected_version`, audited) | 401 | 403 | ✓ |
| `POST /api/v1/admin/sensors`, `PATCH /api/v1/admin/sensors/{id}` | 401 | 403 | ✓ |
| `GET/POST /api/v1/admin/users`, `PATCH /api/v1/admin/users/{id}` | 401 | 403 | ✓ |
| `POST /api/v1/admin/users/{id}/password`, `…/sessions/revoke`, `GET …/sessions` | 401 | 403 | ✓ |
| `GET /api/v1/admin/audit` | 401 | 403 | ✓ |

Every unsafe request also needs a trusted `Origin` and, when authenticated,
`X-CSRF-Token`.

**Deny by default:** `agnobet_api.auth.PUBLIC_ROUTES` is the complete list of
routes reachable without a session. `test_every_non_public_route_requires_a_session`
enumerates all routes from the OpenAPI model and fails on any gap.

## Error codes

| Status | Code | Meaning |
|---|---|---|
| 400 | (plain) | `Host` not allowed |
| 401 | `not_authenticated` | no session cookie |
| 401 | `session_expired` | unknown, revoked, idle-expired or absolute-expired session, or deactivated user |
| 401 | `invalid_credentials` | wrong name/password or inactive account (indistinguishable) |
| 403 | `forbidden` | authenticated but not allowed (audited as `access.denied`) |
| 403 | `csrf_origin` / `csrf_failed` | untrusted/missing Origin / bad CSRF token |
| 403 | `local_access_only` | telemetry requested by a non-loopback peer |
| 409 | `last_admin`, `username_taken`, `sensor_conflict` | conflicts |
| 422 | `password_too_short`, `password_too_long`, `password_contains_username`, `password_too_common`, `validation_error`, `no_changes` | invalid input |
| 429 | `too_many_attempts` | login throttled (`Retry-After` header) |
| 403 | `not_assignee` | incident action reserved for the assignee or an admin |
| 409 | `incident_conflict` | stale `expected_version` (someone, or the correlator, changed the incident) |
| 409 | `invalid_transition`, `disposition_required`, `incident_closed`, `no_changes`, `note_conflict` | lifecycle conflicts |
| 413 | `payload_too_large` | request body over 64 KiB (checked before parsing) |
| 422 | `reason_required`, `assignee_invalid` | missing reason / unknown or inactive assignee |
| 409 | `provider_disabled`, `provider_unconfigured`, `refresh_in_progress` | intel refresh cannot be queued |
| 503 | `detections_unavailable` / `incidents_unavailable` / `intelligence_unavailable` | tables unreachable |
| 503 | `auth_unavailable` / `telemetry_disabled` | Redis or DB unavailable for auth (fail closed) / telemetry disabled |

## Local procedures

```powershell
# 0. If host port 6379 is taken (e.g. by another project's Redis), create a
#    git-ignored .env.local with REDIS_PORT=6380 and the matching
#    AGNOBET_REDIS_URL (…@127.0.0.1:6380/0). API, ingest CLI and Next.js read
#    it automatically; docker compose needs both env files:
docker compose --env-file .env --env-file .env.local up -d --wait
uv run alembic -c apps/api/alembic.ini upgrade head

# 1. Create the first administrator (prompts twice, no echo; refuses if an admin exists)
uv run agnobet-admin bootstrap --username <name> --display-name "Your Name"

# 2. Start API and web, then sign in at http://127.0.0.1:3000/login
uv run agnobet-api
pnpm dev            # or: pnpm build; pnpm --filter @agnobet/web start

# 3. Register the local offline sensors (Sensörler → Sensör kaydet, mode
#    "offline_pcap") so analysts can see Phase 1 telemetry.
```

### Recovery (requires shell + database access)

| Situation | Command |
|---|---|
| Forgotten password (any user) | `uv run agnobet-admin reset-password --username <name>` (revokes that user's sessions) |
| Last admin demoted, deactivated or locked out | `uv run agnobet-admin recover-admin --username <name> --confirm` (re-activates as ADMIN, sets a new password, revokes sessions) |
| Suspected session theft | `uv run agnobet-admin revoke-sessions --username <name>`, or Admin → Users → Revoke sessions |
| Throttled by your own typos | wait for `Retry-After` (≤ 15 min); counters live only in Redis |
| Inventory | `uv run agnobet-admin list-users` (never shows hashes) |

All of these are audited (`auth.recovery`, `user.password.reset`,
`user.sessions.revoke`, actor `agnobet-admin-cli`). For automation, pass the
password on stdin with `--password-stdin`. Never put it in arguments, because
command lines are visible to other processes.

## Production requirements

These are not done; they are required before any non-loopback deployment.

1. **TLS end to end.** HTTPS for the UI origin and HSTS; `rediss://`; PostgreSQL
   `sslmode=verify-full`. Re-enable `upgrade-insecure-requests` in the web CSP.
2. **One origin behind a reverse proxy.** Set `AGNOBET_FORWARDED_ALLOW_IPS` to
   the proxy's address only; `AGNOBET_ALLOWED_HOSTS` and `AGNOBET_CORS_ORIGINS`
   to the public https host. Keep the API itself unreachable from outside.
3. **Telemetry exposure decision.** Production configuration still forces
   `AGNOBET_TELEMETRY_ACCESS=disabled` (fail closed). Enabling remote
   telemetry needs a reviewed access mode, which is planned.
4. **Least-privilege DB roles (R-10).** A migration owner, plus a runtime role
   with only the needed grants. With that split, the audit trigger cannot be
   dropped by the app.
5. **SSO/MFA.** OIDC for analysts/admins, with local accounts kept as
   break-glass; MFA for ADMIN.
6. **Secrets.** A secret manager instead of `.env`; rotate DB/Redis credentials.
7. **Rate limiting at the edge** in addition to login throttling (R-11).
8. **Session store hygiene.** Periodic deletion of expired/revoked
   `user_sessions` rows (they are kept now for forensics).
9. **Sensor enrollment.** No remote enrollment exists. It must use mutual TLS
   or signed, rotatable sensor credentials before any remote sensor sends data.
