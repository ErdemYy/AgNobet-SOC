# Threat model (Phase 0, updated for Phase 1 and Phase 2A)

## Phase 5B güncel sınır

Başlangıç `47cc540`; [18 bulgunun eşlemesi ve kanıtları](../reports/phase-5b-security-review.md).
Doğrudan mTLS peer kimliği, bounded PG inbox, atomik kota/idempotency,
ayrılmış Redis ACL ve gerçek heartbeat yalnız izole loopback laboratuvarda
uygulanır. Client origin/clock/header güven yükseltmez. Makine ve browser
kimlikleri ayrıdır. Genel uzak alım kapalı; production PKI, ayrı OS kimlikleri,
WORM/IdP/HA ve host/Docker güvenliği çözülmüş sayılmaz.

## Phase 5A güncel güven sınırı

[Güvenlik incelemesi](../reports/phase-5a-security-review.md) HIGH/MEDIUM/LOW
bulguları, uygulanmış korumaları ve kalan deployment engellerini kaydeder.
Yeni [ADR-012](../adr/ADR-012-secure-sensor-foundation.md): remote ingestion
ve destructive cleanup kapalı; yalnız yerel ADMIN hazırlama/onay/iptal ve
test edilen iç tek-kullanımlık enrollment çekirdeği. Kayıt veya onay bağlantı
kanıtı değildir; heartbeat ölçülmez. Runtime superuser, TLS/CA eksikliği,
Docker daemon ayrıcalığı ve durable remote admission hâlâ açık konulardır.
R-07'nin tarihsel CSP eksikliği Phase 2A'da çözülmüştür; nonce CSP korunur.
R-12 için yalnız politika/dry-run eklendi; silme/mahremiyet uyumu iddia edilmez.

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

## Controls added in Phase 1

| Control | Where | Verified by |
|---|---|---|
| Host allow-list (DNS-rebinding), explicit, wildcards rejected; `X-Forwarded-Host`/`Forwarded` ignored | `main.py`, `config.py` | `test_unexpected_host_rejected`, `test_forwarded_host_does_not_bypass`, `test_allowed_hosts_explicit` |
| Telemetry served to loopback peers only (socket address; `X-Forwarded-For` ignored) | `telemetry.py` | `test_non_loopback_client_refused`, `test_forwarded_for_does_not_grant_local_access` |
| Production fail-closed: refuses to start unless `TELEMETRY_ACCESS=disabled`; disabled mode answers 503 | `config.py`, `telemetry.py` | `test_production_rules`, `test_disabled_mode_fails_closed` |
| Telemetry API is GET-only | `telemetry.py` | `test_write_methods_not_allowed`, OpenAPI method test |
| Query input validated; submitted values never echoed | `telemetry.py`, `main.py` | `test_query_validation` |
| Engines: no network, read-only FS, no caps, no-new-privileges, non-root, pids/mem/cpu limits, timeout kill, argv only, 3 fixed mounts, pinned images | `engines.py` | `test_command_is_locked_down`, `test_exactly_three_bind_mounts`, real runs |
| PCAP validated before analysis (magic/structure/size/symlink); engines see a fixed file name | `pcap.py` | `test_ingest_pcap.py` |
| No packet payloads copied to events, stream or DB | `normalize.py`, EVE config `payload: no` | `test_attributes_are_bounded`, `test_payload_never_contains_raw_packets` |
| Synthetic lab data cannot be stored as real (DB CHECK) | migration `0002` | `test_db_enforces_synthetic_matches_origin` |
| Run artefacts (`/data/`) git-ignored | `.gitignore` | `git check-ignore` |

## Controls added in Phase 2A

| Control | Where | Verified by |
|---|---|---|
| Local accounts with Argon2id hashes (DB CHECK `$argon2id$`), length-based password policy | `auth.py`, migration `0003` | `test_password_policy`, `test_bootstrap_creates_first_admin_once` |
| Opaque server-side sessions; only SHA-256 of the token stored; idle 30 min (sliding) + absolute 12 h | `auth.py` | `test_successful_login_sets_hardened_cookie`, `test_idle_expiry`, `test_absolute_expiry_caps_sliding_renewal`, `test_sliding_renewal` |
| Cookie `__Host-` + HttpOnly + Secure + SameSite=Strict + Path=/, no Domain | `auth.py` | `test_successful_login_sets_hardened_cookie` |
| Server-side logout / revocation on password reset, role change, deactivation | `auth.py`, `auth_routes.py` | `test_logout_invalidates_server_side`, `test_admin_user_lifecycle`, `test_deactivated_user_loses_access_immediately` |
| CSRF: trusted-Origin gate on all unsafe methods + session-bound HMAC token | `main.py`, `auth.py` | `test_csrf_origin_required_for_state_changes`, `test_csrf_token_required_for_authenticated_writes` |
| No user enumeration (identical 401, dummy-hash timing, identical throttling) | `auth.py`, `auth_routes.py` | `test_invalid_password_and_unknown_account_look_identical`, `test_unknown_account_costs_a_real_hash_verification`, `test_unknown_accounts_are_throttled_identically` |
| Login throttling per account and per client; fails closed without Redis | `auth.py` | `test_bruteforce_is_throttled_per_account`, `…_per_client`, `test_login_fails_closed_without_throttle_store` |
| Password hashing off the event loop, at most 4 concurrent (login floods cannot stall the API or exhaust memory) | `auth.py`, `auth_routes.py` | `test_password_hashing_does_not_block_the_event_loop` |
| Web CSP: per-request nonce, `strict-dynamic`, no inline script in any mode; dev-only `unsafe-eval` and inline `<style>` | `apps/web/src/lib/csp.ts`, `proxy.ts` | `csp.test.ts`, e2e `Content-Security-Policy` |
| Deny-by-default route inventory | `auth.PUBLIC_ROUTES` | `test_every_non_public_route_requires_a_session` |
| RBAC (ADMIN / ANALYST), server-side only; escalation via payload impossible (`extra=forbid`) | `auth.py`, routers | `test_analyst_write_attempts_are_forbidden_and_audited`, `test_payload_cannot_smuggle_privileges` |
| Last-admin guard (row-locked) | `auth_routes.py` | `test_last_admin_cannot_be_removed` |
| Analyst telemetry scope = analyst-visible registered sensors (deny by default) | `telemetry.py`, `sensors.py` | `test_analyst_telemetry_scope_follows_sensor_visibility` |
| Security audit trail (auth, admin, sensor actions, every 403), no secrets in details | `audit.py` | `test_authentication_is_audited_without_secrets`, `test_admin_user_lifecycle` |
| Bootstrap only via CLI, only while no admin exists, no echo, no default credentials | `admin_cli.py` | `test_admin_cli.py` |
| API CSP `default-src 'none'`, `Cache-Control: no-store` on `/api/*` | `main.py` | `test_security_headers_on_api` |
| Production fail-closed: Secure cookies, trusted origins, telemetry disabled | `config.py` | `test_production_requires_secure_session_cookie`, `…_trusted_origins`, `…_keeps_telemetry_disabled_in_phase_2a` |

## Controls added in Phase 2B

| Control | Where | Verified by |
|---|---|---|
| Detection API behind telemetry gates; analysts see a signal only if every contributing sensor is visible; config admin-only; read-only | `detections.py` | `test_detections_api.py` (`test_analyst_scope_follows_sensor_visibility`, `test_detections_are_read_only`, route inventory) |
| Signals cannot claim verdicts; synthetic evidence ⇒ `lab_simulation`; required conditions must hold | schema 1.2, migration `0004` checks | `test_contract_rejects_inconsistent_conditions`, `test_lab_signals_are_marked_synthetic` |
| Deterministic signal ids + one-transaction checkpoint before XACK (no duplicates, no loss on crash) | `engine.py`, `store.py`, `worker.py` | `test_crash_before_commit_*`, `test_crash_after_commit_*`, `test_replay_reproduces_the_same_signal_ids` |
| Bounded state (entities, records, partitions, pending/evaluated runs), overflow counted | `base.py`, `engine.py`, `worker.py` | `test_state_is_bounded` |
| Untrusted DNS names normalized (printable ASCII, ≤ 253); config is validated data only | `observations.py`, `config.py` | `test_invalid_config_is_rejected` |
| Poison/invalid entries dead-lettered; single worker (advisory lock, explicit unlock) | `worker.py` | `test_poison_and_invalid_entries_are_dead_lettered`, `test_only_one_worker_per_group` |
| Back-pressure waits for the slowest group (no silent trimming of unread entries) | `streams.max_group_lag` | `test_backpressure_waits_for_the_slowest_group` |

## Controls added in Phase 2C

Threats to the new incident actions (STRIDE) and their controls:

| Threat | Control | Where | Verified by |
|---|---|---|---|
| S/E: unauthenticated or cross-role mutation | session + CSRF Origin + session-bound token on every POST; status/disposition/severity only by admin or assignee; analysts only claim/release; reopening a closed case admin-only | `incidents.py`, `incident_lifecycle.py` | `test_every_incident_route_requires_a_session`, `test_mutations_require_csrf_token_and_trusted_origin`, `test_assignment_rules`, `test_state_machine_and_dispositions`, `test_severity_override` |
| I: cross-sensor leakage / id enumeration | visible only if every contributing sensor is analyst-visible; out-of-scope ≡ nonexistent (404) on all routes; excluded from lists, counts, summary, recent changes; assignee directory admin-only | `incident_scope()` | `test_analyst_cannot_see_incidents_from_hidden_sensors`, e2e "unknown or malformed ids" |
| T: lost update (analyst vs analyst / correlator) | `expected_version` + row lock → 409 `incident_conflict` | `_Mutation.locked` | `test_concurrent_updates_never_overwrite_silently`, e2e conflict test |
| T/R: history rewriting | `incident_history`, `incident_notes` append-only (DB triggers); every write audited (success/denied/failure, never note text) | migration `0005` | `test_history_is_append_only`, `test_every_mutation_is_audited_without_note_content` |
| T: stored XSS / content injection | notes/reasons stored verbatim, rendered as React text only, control and bidi-override characters rejected, JSON + `nosniff` + API CSP | `incidents.py`, timeline UI | `test_notes_are_text_idempotent_and_bounded`, Vitest XSS test, e2e workflow (`window.__xss` unset) |
| D: oversized bodies | 64 KiB pre-parse limit (also chunked) + field bounds | `main.BodyLimit` | `test_chunked_oversized_body_is_refused` |
| Replayed requests | stale `expected_version` → 409; notes idempotent per `client_request_id` | | idem |
| Unfounded incidents / misleading claims | `IncidentCase` needs a ≥ 2-signal basis; explicit relations; shared/NAT addresses refused; no `contained` state; wording forbids compromise/containment claims | `rules.py`, `entities.py`, `text.py`, schema 1.3 | `test_core.py`, `test_scenario_correlates_through_real_engines` |
| Score inflation by replay | fingerprint dedup (weight 0), overlap-aware independence | `scoring.py` | `test_duplicates_add_nothing`, `test_same_pcap_analyzed_again_yields_duplicates_only` |

## Controls added in Phase 3A

| Threat | Control | Verified by |
|---|---|---|
| SSRF via provider URLs | per-kind allowlist checked at config load and per request; admins cannot change URLs via the API | `TestFetch::test_allowlist`, `TestConfig::test_invalid_configs` |
| Private-address / metadata-service fetch | resolve first, refuse if any address is non-global | `test_private_resolution_is_refused` |
| Redirect abuse | 3xx refused | `test_redirects_are_refused`, integration outage test |
| Oversized feeds, decompression bombs | declared and decoded byte caps while streaming | `test_size_limits_and_decompression_bomb` |
| Hostile JSON (depth, encoding) | depth pre-scan, strict UTF-8, bounded records | `test_json_depth_encoding_and_repairs`, `test_corrupt_documents` |
| Feed poisoning (private IPs, broad CIDRs, wildcard domains, hostile metadata) | rejected with counted reasons; metadata reduced to bounded scalars | `test_non_global_or_invalid_ips…`, `test_lab_fixture_rejections` |
| Provider outage / corrupt feed deletes intelligence | failures change no data; degraded/failed status | `test_outage_and_corrupt_feeds_keep_previous_intelligence` |
| Stale/expired/revoked intelligence treated as current | active = not revoked, not expired, provider fresh | `test_expired_revoked_and_stale_sources_never_match` |
| Credential exposure | keys only from env, `SecretStr`, never stored/logged/returned | `test_secret_never_in_error`, `test_providers_…_never_expose_keys`, `test_unconfigured_provider_is_never_contacted` |
| Unauthorized refresh / CSRF | admin-only, CSRF token, audited | `test_refresh_is_admin_only_csrf_protected_queued_and_audited` |
| Cross-sensor leakage | matches and match counts sensor-scoped | `test_matches_and_counts_follow_sensor_visibility` |
| Stored XSS from feed metadata | rendered as text only | API returns verbatim; Vitest XSS test |
| Duplicate/replay signal inflation | deterministic ids, flow-identity independence | `test_refresh_match_signal_and_idempotent_replay`, `test_same_flow_adds_no_independent_evidence`, real-engine chain test |
| Lab data contaminating real data | synthetic sources only match lab observations | `test_lab_fixture_domains_dns_side_and_origin_isolation` |

## Controls added in Phase 3B

| Threat | Control | Verified by |
|---|---|---|
| Code execution via model files | LightGBM text model + JSON calibrator only; no pickle/joblib anywhere; no upload endpoint | `registry.load`, `test_pipeline` unsafe-deserialization tests |
| Tampered / swapped artifacts | per-file SHA-256 vs manifest **and** registry, combined artifact hash, path must resolve inside `data/ml/models` | `test_registration_inference_and_refusals` (checksum_mismatch), `test_activation_gates_rbac_csrf_and_audit` (artifact_integrity_failed) |
| Unvalidated model becomes operational | activation is admin-only, CSRF, audited, optimistic lock; refused without validated status, verified parity, passed runtime evaluation, intact artifact; DB check forbids an active research-only model | `test_activation_gates_rbac_csrf_and_audit`, `ck_ml_model_active` test |
| Weak ML output creating incidents | no code path from `ml_inferences` / `ml_host_anomalies` to signals or incidents | signal/incident counts unchanged in integration and real-engine tests |
| Training/serving skew | one `features.build` for both; feature-name check on load; schema check before inference; parity report | `test_scenario_engines`, feature contract tests |
| Inference resource exhaustion | batch ≤ 2000, row cap, deadline, `statement_timeout` | `max_rows` test in `test_integration` |
| Cross-sensor leakage of inferences/anomalies | analyst scope = `analyst_visible` sensors, 404 out of scope | `test_inference_and_anomaly_sensor_scope` |
| Lab and real traffic mixed in host baselines | scope = `origin/sensor`; `is_synthetic` constraint | `test_host_baseline_scopes_cold_start_and_spike` |
| Dataset tampering / supply chain | allowlisted HTTPS host, size caps, atomic writes, SHA-256 manifest re-verified on refetch | `apps/ml/tests/test_datasets.py` |
| Path disclosure | API returns file names and hashes, never paths or bytes | `test_reads_and_no_artifact_path_disclosure` |

## Risks and unresolved controls

| ID | Risk | STRIDE | Priority | Status / plan |
|---|---|---|---|---|
| R-01 | ~~No authentication or authorisation on the API~~ | S, E, I | — | **Resolved in Phase 2A for API access** (ADR-004): every telemetry, sensor and admin route requires a valid session, roles are enforced server-side, and unauthenticated requests are rejected even from localhost (verified by the route-inventory test). Still open, tracked separately: SSO/MFA and sensor (machine) authentication; see R-15 and R-16. |
| R-15 | Local password accounts without MFA; no SSO. | S | Medium | Argon2id, throttling, audit and session revocation are in place. Add OIDC + MFA for ADMIN before shared use. Local accounts remain as break-glass. |
| R-16 | No machine authentication for sensors. | S, T | High before remote sensors | No remote enrollment or ingestion path exists (`remote` sensors are inventory only). mTLS or signed rotatable credentials are required first. |
| R-17 | Anyone with shell + DB credentials can create or recover admins (`agnobet-admin`). | E | Low (by design) | Equivalent to controlling the deployment; every use is audited. Protect DB credentials (R-09, R-10). |
| R-18 | Expired/revoked session rows accumulate. | D | Low | Retained for forensics; add a retention job before production. |
| R-19 | Behavioral signals are heuristic: false positives (periodic software, scanners, backups) and false negatives (slow/low scans, encrypted tunnels, NAT) are expected. | — | Medium | Signals are hypotheses, labelled heuristic; no automatic action. Precision/recall on labelled data is planned (Phase 3). Allow-lists per detector. |
| R-20 | A stopped detection worker eventually blocks publishing (back-pressure on the slowest group). | D | Low | Fail-loud by design (no silent loss); `agnobet-detect detach --confirm` when detection is intentionally off; `status` shows lag. |
| R-21 | High-cardinality input can hit state caps, so some entities or records are not evaluated. | D, I | Medium | Caps are counted (`overflow`), shown on the detector status; tune caps or partition before large captures. |
| R-22 | Rules can link unrelated activity of one internal address (DHCP reuse in a long capture, shared hosts not listed in `shared_addresses`) or miss activity split across captures. | — | Medium | Explicit relations, NAT/proxy list, per-capture domains; incidents are analyst hypotheses (ADR-006 §11); labelled real data needed. |
| R-23 | Risk score read as a probability of attack. | — (safety) | Medium | Labelled heuristic in API (`score_basis`), UI and docs; full breakdown shown. |
| R-24 | One correlation worker (~28 ms/signal on dev hardware) can lag behind large bursts. | D | Low now | Lag visible in `agnobet-correlate status`; batch queries / partitioned workers before production volumes. |
| R-03 | Incident dispositions / future response actions could be abused. | T, E | Medium | Phase 2C: dispositions only via authenticated, authorized, audited analyst actions; no response actions exist. Phase 5 response actions require approval + audit + dry-run. |
| R-25 | DNS rebinding between the resolver check and httpx's own resolution. | T | Low | Fixed allowlisted provider hosts; pin connections to the checked address before adding user-configurable sources. |
| R-26 | Reputation feeds list shared/reassigned infrastructure (false positives) or miss new infrastructure. | — | Medium | Low severity by default, corroboration-only correlation, provenance and limitations shown. |
| R-27 | Optional providers' terms restrict redistribution. | — (legal) | Medium | Documented in intel-sources-and-licensing.md; data stays local. |
| R-12 | Analysed PCAPs and engine logs on disk (`data/runs/`) may contain sensitive traffic of authorised captures. | I | Medium | Git-ignored, local only. Add retention/deletion policy and access controls before analysing real captures at scale. |
| R-13 | A malicious PCAP could exploit an engine parser. | E, D | Medium | Engines are isolated (no network, no caps, read-only, non-root, limits, timeout). Keep images patched; Suricata runs as image uid 998, not `nobody` (ADR-003). |
| R-14 | Launching engines via the Docker CLI implies the operator controls the Docker daemon (root-equivalent on the host). | E | Medium | Inherent to local container execution; use a dedicated operator account; evaluate rootless Docker/Podman. |
| R-02 | Sensor ingest will accept attacker-influenced data (spoofed fields, oversized payloads, log injection). | T, D | High | Contracts already bound sizes and formats; add per-sensor auth, rate limits, payload size caps, and back-pressure in Phase 1–2. |
| R-04 | ML anomaly scores misread as confirmed attacks. | — (safety) | High | Enforced in schema (signals have no verdict); UI must label ML signals as "anomaly" when built. |
| R-05 | Dependency supply chain (npm, PyPI, container images). | T | Medium | Lockfiles committed (`pnpm-lock.yaml`, `uv.lock`), exact image tags. Add `pnpm audit`, `pip-audit`, Dependabot/Renovate and image digest pinning in CI. |
| R-06 | No TLS anywhere (local only). | I | Medium | Required for any non-loopback deployment; terminate at reverse proxy, `rediss://`, Postgres `sslmode=verify-full`. |
| R-07 | No Content-Security-Policy on the web app yet. | T | Medium | Add nonce-based CSP via Next.js proxy when the dashboard lands. |
| R-08 | Readiness endpoint is unauthenticated and reveals dependency up/down + latency. | I | Low | Acceptable on loopback; restrict to internal network/probe identity in deployment. |
| R-09 | Local DB/Redis passwords stored in plain `.env`. | I | Low (dev) | Use a secret manager in any shared environment. |
| R-10 | Audit trigger can be dropped by a DB superuser; the app currently connects as the owner role. | T, R | Medium | Separate migration (owner) and runtime (least-privilege, INSERT/SELECT only) roles before production. |
| R-11 | No general rate limiting on the API (login is throttled since Phase 2A). | D | Low now / High later | Add at the reverse proxy; per-sensor limits with sensor enrollment. |

## Not in scope of Phase 0

Packet capture hardening, sensor isolation, multi-tenancy, data retention /
privacy (KVKK/GDPR) policy — each to be addressed in the phase that introduces it.
