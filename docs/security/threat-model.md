# Initial threat model (Phase 0)

Scope: the Phase 0 foundation — web shell, control-plane API, PostgreSQL,
Redis, local developer environment. Method: STRIDE over the components in
`docs/architecture/system-overview.md`. This document records what **is**
implemented and what is **not**; it does not claim production readiness.

## Assets

* Future security telemetry (network metadata can reveal internal topology, user behaviour).
* Incident verdicts and the audit trail (integrity matters as much as confidentiality).
* Credentials: database, Redis, future sensor and user credentials.

## Trust boundaries

1. Browser ↔ API (HTTP, CORS-restricted).
2. API ↔ PostgreSQL / Redis (credentialed, loopback in dev).
3. *(Planned)* Sensors ↔ ingest API — the highest-risk boundary: untrusted, high-volume, attacker-influenced input.
4. *(Planned)* Analyst ↔ response actions.

## Controls implemented in Phase 0

| Control | Where | Verified by |
|---|---|---|
| No secrets in repo; `.env` git-ignored; `.env.example` contains only `CHANGE_ME` | `.gitignore`, `.env.example` | review + git status check |
| Placeholder secrets rejected at startup | `config.py` | `test_placeholder_secret_rejected` |
| Secrets held as `SecretStr`, never in repr/logs | `config.py` | `test_secrets_not_in_repr` |
| Strict CORS allow-list, wildcards rejected, GET only, no credentials | `config.py`, `main.py` | `test_bad_cors_rejected`, `test_cors_allow_list` |
| Production guard: https origins, authenticated Redis, docs disabled | `config.py` | `test_production_rules` |
| OpenAPI/docs only in `development` | `main.py` | `test_docs_hidden_outside_development` |
| Generic error bodies; no driver messages, hosts or values echoed | `main.py`, `readiness.py` | `test_ready_leaks_no_connection_details`, `test_unknown_route_generic_error` |
| Request-ID validation (no header injection) | `main.py` | `test_security_headers_and_request_id` |
| Security headers (nosniff, frame DENY, referrer, permissions) on API and web | `main.py`, `next.config.ts` | test + e2e |
| Parameterised DB access only | `db.py` | review |
| Append-only audit log enforced by DB trigger | migration `0001` | `test_audit_table_is_append_only` |
| Strict input contracts (bounded, typed, no extra fields) | `packages/schema` | `test_contracts.py` |
| Synthetic-data labelling cannot be spoofed | `Provenance.is_synthetic` computed | `test_synthetic_flag_cannot_be_injected` |
| Redis requires a password; all container ports bound to 127.0.0.1 | `docker-compose.yml` | compose config |
| Locale cookie: httpOnly, SameSite=Lax, strict value validation | `i18n/actions.ts` | `dictionaries.test.ts` |

## Risks and unresolved controls

| ID | Risk | STRIDE | Priority | Status / plan |
|---|---|---|---|---|
| R-01 | **No authentication or authorisation** on the API. Acceptable only because the API exposes health/info and binds to loopback. | S, E | **Critical before any data endpoint** | Planned: OIDC (analyst SSO) for humans, mTLS or signed tokens for sensors, RBAC (viewer / analyst / admin). No data or admin endpoint may ship before this. |
| R-02 | Sensor ingest will accept attacker-influenced data (spoofed fields, oversized payloads, log injection). | T, D | High | Contracts already bound sizes and formats; add per-sensor auth, rate limits, payload size caps, and back-pressure in Phase 1–2. |
| R-03 | Incident verdict / response actions could be abused to disrupt the network. | T, E | High | Contract requires an analyst for verdicts; response actions will require explicit analyst approval + audit event + dry-run. |
| R-04 | ML anomaly scores misread as confirmed attacks. | — (safety) | High | Enforced in schema (signals have no verdict); UI must label ML signals as "anomaly" when built. |
| R-05 | Dependency supply chain (npm, PyPI, container images). | T | Medium | Lockfiles committed (`pnpm-lock.yaml`, `uv.lock`), exact image tags. Add `pnpm audit`, `pip-audit`, Dependabot/Renovate and image digest pinning in CI. |
| R-06 | No TLS anywhere (local only). | I | Medium | Required for any non-loopback deployment; terminate at reverse proxy, `rediss://`, Postgres `sslmode=verify-full`. |
| R-07 | No Content-Security-Policy on the web app yet. | T | Medium | Add nonce-based CSP via Next.js proxy when the dashboard lands. |
| R-08 | Readiness endpoint is unauthenticated and reveals dependency up/down + latency. | I | Low | Acceptable on loopback; restrict to internal network/probe identity in deployment. |
| R-09 | Local DB/Redis passwords stored in plain `.env`. | I | Low (dev) | Use a secret manager in any shared environment. |
| R-10 | Audit trigger can be dropped by a DB superuser; the app currently connects as the owner role. | T, R | Medium | Separate migration (owner) and runtime (least-privilege, INSERT/SELECT only) roles before production. |
| R-11 | No rate limiting on the API. | D | Low now / High later | Add at reverse proxy and per-sensor in Phase 1. |

## Not in scope of Phase 0

Packet capture hardening, sensor isolation, multi-tenancy, data retention /
privacy (KVKK/GDPR) policy — each to be addressed in the phase that introduces it.
