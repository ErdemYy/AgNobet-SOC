# RBAC, SOC ve Yörünge test kapsamı

3 Aralık 2026 · Son kanıt RC2 izole browser + API ve önceki sensör QA. C son aday için yeni test **NOT RUN**.

| Sınır | Pozitif test ve fixture | Negatif test / beklenen | Ortam ve açık kapı |
| --- | --- | --- | --- |
| Kimlik / oturum | `test_each_login_gets_a_new_session`, `AuthKit`; geçerli oturum döner. | `test_session_endpoint_requires_session` ve `test_every_non_public_route_requires_a_session` 401. Logout/expiry ve audit adayda tekrar. | API + C, BFF F. |
| CSRF ve local access | Yetkili incident mutation ve doğru origin/token. | `test_mutations_require_csrf_token_and_trusted_origin`, `test_csrf_token_required_for_authenticated_writes` ve `test_non_loopback_peer_is_refused`. CSRF/izin ret 403. | API + C, F üzerinde dürüst BFF hedefi. |
| Admin / analyst / audit | `test_admin_user_lifecycle`, `test_sensor_registry_admin_and_analyst`. Audit admin görünümü ve atomik güncelleme. | `test_analyst_cannot_use_admin_routes` 403, `test_analyst_write_attempts_are_forbidden_and_audited`. Ayrı viewer rolü veya tenant sınırı kabul testi **NOT_FOUND**; gözlenen sınır kullanıcı, rol ve sensör scope. | C; hedef BFF uyumu F. |
| Incident ve evidence | `test_list_detail_timeline_evidence`, `test_evidence_membership_pagination_and_replay`. Aynı incident ve gözlem/sinyal ID’si. | `test_analyst_cannot_see_incidents_from_hidden_sensors` ve bilinmeyen/hidden path eşliği 404. | C; final UI akışı F. |
| Observation/sensör trust | Telemetry scope ve `test_actual_tls_durable_acceptance_duplicate_restart_and_redis_recovery`. | `test_analyst_telemetry_scope_follows_sensor_visibility` ve `test_hidden_sensors_and_cases_do_not_leak`. Çoklu endpoint join’de kapsam dışı veriler gizlenir. | C/D ve gerçek TLS fixture, production PKI ayrı. |
| Dashboard, list/detail ve navigasyon | `incidents.spec.ts` real counts, detail provenance ve TR/EN navigasyon; `investigation.spec.ts` kanıttan vaka/filtreye geçiş. | Anonim yönlendirme ve API ret, conflict mesajı, bilinmeyen/hidden eşliği, stored XSS metin olarak kalır. | F + C+D, gerçek aday DB/API. |
| Yörünge request ve UI | `getObservations` BFF üzerinden scope/cursor HTTP ve AbortSignal; `orbital.spec.ts` filters/membership/fallback; aynı event ve incident izini tutar. | Context loss, reddedilmiş/üstüne yeni filtre gelmiş yanıt, loading/empty/error, static fallback, reduced motion. İncelenen Yörünge yolunda WebSocket veya periyodik polling kanıtı bulunmadı. | F + C+D; fiziksel GPU/NVDA kabulü açık. |

BFF Next rewrite ve API izinlerini birlikte doğrula. Buton görünürlüğü yetki kanıtı olarak kullanılmaz. Browser emülasyonu gerçek fiziksel mobil, ekran okuyucu ve canlı kalıcılık yerine geçmez.

[Auth](../../apps/api/tests/test_auth.py) · [RBAC](../../apps/api/tests/test_rbac.py) · [Incident API](../../apps/api/tests/test_incidents_api.py) · [Visualization API](../../apps/api/tests/test_visualization_api.py) · [Sensor inbox](../../apps/api/tests/test_sensor_inbox.py) · [Incident browser](../../apps/web/e2e/incidents.spec.ts) · [Analist akışı](../../apps/web/e2e/investigation.spec.ts) · [Orbital browser](../../apps/web/e2e/orbital.spec.ts) · [Orbital API client](../../apps/web/src/lib/orbital.ts)

