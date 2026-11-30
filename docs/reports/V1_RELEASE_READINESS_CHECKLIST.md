# AğNöbet v1.0 — Yerel sürüm hazırlık listesi

**29 Kasım 2026 · hedef 28 Aralık 2026 · HEAD `c9b30d7`.** Teslim kapsamı Windows ve loopback üzerinde çalışan çevrimdışı PCAP araştırma ürünüdür. Phase 5C BLOCKED. Production NO-GO. [Ürün yol haritası](V1_30_DAY_ROADMAP.md) · [Üretim kapıları](PHASE_5C_CLOSURE_GAP_MATRIX.md)

## Sürüm kapıları

| Kapı | Durum | Kapatma ölçütü |
| --- | --- | --- |
| 1. Faz 1C–3B checkpoint | Kullanıcı onayı bekliyor | Aşağıdaki izin listelerini mevcut HEAD ile karşılaştır. Adayları ayrı incele, bütünleşik ağacı doğrula ve onaylanan commit kapsamını kaydet. |
| 2. PostgreSQL `0012` | İzole test geçti | Geliştirme bakımı için ayrıca onay al. Yedek ve geri yükleme provası, `0011` → `0012` geçişi, sürüm/indeks kontrolü ve salt okunur API smoke sonucunu kaydet. |
| 3. Temiz Windows kurulumu | Finalde açık | Boş test profiline README’den başlayarak kur. İlk ve ikinci başlatmada loopback adresleri, giriş ve ilk kullanım ekranı çalışmalı. |
| 4. Docker Desktop | Finalde açık | Linux container motoru, desteklenen platform, disk kapasitesi, bağlama erişimi ve ayrılmış portlar ön kontrolü geçmeli. |
| 5. Sabit motor imajları | Faz 1A profili geçti | Hedef Windows kurulumunda Suricata 8.0.8 ve Zeek 9.0.1 imaj kimliği, platform, digest ve sürüm çıktısını kaydet. [Faz 1A raporu](V1_PHASE_1A_REPORT.md) |
| 6. Redis güvenli başlangıç | Mevcut R9C çalışıyor | Temiz test profilinde R9C başlatma, ayrı API/worker kimlikleri, izin retleri, yeniden başlatma ve kuyruk toparlanmasını doğrula. [R9C raporu](PHASE_5C_R9C_REPORT.md) |
| 7. Çevrimdışı PCAP | Faz 3B koşusu geçti | Adayda `uv run --locked python -m scripts.v1_local_acceptance --prepare-images` çalıştır. 1.330 gözlem, 16 tespit, 3 vaka, sıfır replay kopyası ve temiz kuyruk beklenir. |
| 8. Tam regresyon | Finalde açık | Kilitli bağımlılıklarla backend, frontend ve E2E tam seti. RBAC, CSRF, görünürlük, vaka/audit kalıcılığı, PostgreSQL–Redis kesinti/toparlanma ve restore senaryolarını dahil et. |
| 9. Fiziksel mobil ve erişilebilirlik | Finalde açık | Fiziksel telefonda dokunma, dar viewport, uzun içerik ve WebGL/statik akışları ölç. NVDA veya eşdeğeriyle TR/EN menü, tablo, form hatası ve dialog akışını elle tamamla. |
| 10. Sürüm numarası ve kılavuz | Finalde açık | Uygulama sürümü, README, başlatıcı, ilk PCAP, hata/toparlanma ve kullanım kılavuzunu aynı adayla eşleştir. |
| 11. Release candidate | Finalde açık | Manifest, imaj digest’leri, SHA-256, kurulum talimatı ve sentetik kanıtı ayrı temiz dizinde paketle. P0 kapanışı ve P1 kararı sonrası aday kararı al. |
| 12. Yerel MVP / üretim ayrımı | Üretim kapısı açık | Yerel kapsamı ve üretim engellerini pakette belirt. Phase 5C kabulü ve dağıtım onayı ayrı kararlardır. |

## Checkpoint onay akışı

1. Kullanıcı onayında önce HEAD, boş index, başlangıç envanteri ve iş ağacı SHA-256 değerlerini yeniden karşılaştır. Aşağıdaki her satırı tam repo yolu olarak kullan. Yeni yol eklenirse yeniden incele.
2. Önerilen beş grup birbiri ardına incelenebilir. Sensör ve ML kanıt geçişlerinin tam tarayıcı regresyonu dördüncü grupla kapanır. Ara commitlerin bağımsız kabulü gerekiyorsa kullanıcı onayı sonrası önce yalıtılmış bir adayda her ara ağacı derle ve ilgili testi çalıştır. Ara ağaçta ortak bağımlılık başarısızsa birbiriyle bağımlı grupları tek yerel commit adayı olarak birleştir.
3. Onaylanan izin listesiyle oluşturulan aday diff’te değişen yol, içerik, blob boyutu, whitespace ve secret taramasını yeniden kontrol et. Manuel hunk bölme yoluna gidilirse eski faza ait ara ağacı eldeki SHA-256 ile eşleştir. Eşleşmeyen ara sürümü ayrı faz checkpoint’i olarak işaretleme.
4. Yerel checkpoint için ayrı kullanıcı kararı al. Bu fazın sonunda index boş. Herhangi bir sonraki uzak gönderim ayrı karara bağlıdır.

### Ortak dosya kararı

- Faz 1C’den gelen `telemetry-view.tsx` ile ana TR/EN sözlüklerine Faz 3B ilk kullanım açıklaması eklendi. Bu üç dosyanın güncel bütünü Grup 1’de incelenir.
- Faz 2A sensör bağlamının işlendiği Orbital rota ve görünüm dosyaları Faz 3A ile ortak. İki dosya ve sensör tarayıcı entegrasyonu Grup 4’te birlikte incelenir.
- Telemetri delil çekmecesi Faz 2B’deki ML bağlantısını, Faz 3A Telemetri geçişini ve Faz 3B ortak portalını içerir. Çekmece, ortak modal altyapısı ve ML E2E geçişi Grup 4’te birlikte incelenir. Model sunucusu ve arayüzü Grup 3’tedir.
- Çalışma ağacı denetimi repo dışındaki `checkpoint-audit.json` dosyasında. Ana taramanın bilinen değerler ve anahtar/token imzalarında bulgusu yok. Aday taramasındaki bağlantı dizesi eşleşmesi, erişilemeyen loopback hedefli mevcut sertifika/ayar testinin sentetik fixture’ıdır. Kimlik doğrulama değeri rapora taşınmadı.
- Çalışan `.env*`, credentials, private key, token, ACL doğrulayıcı, PCAP, veritabanı/Redis çıktısı, backup, QA PNG, trace, build ve ML artefaktları aday kapsamı dışında. `.zip`, `.rdb` ve kök PNG örnekleri otomatik ignore kapsamına girmediğinden tam yol izin listesi uygulanmalı.

## Tam yol izin listeleri

### Grup 1 · Faz 1C performans, UTC ve başlatıcı · 26 dosya

Önerilen mesaj `fix(v1): checkpoint local performance and UTC workflows`

```text
apps/api/migrations/versions/0012_detection_evidence_index.py
apps/api/src/agnobet_api/auth.py
apps/api/src/agnobet_api/auth_routes.py
apps/api/src/agnobet_api/detection_models.py
apps/api/src/agnobet_api/incidents.py
apps/api/src/agnobet_api/readiness.py
apps/api/src/agnobet_api/routes.py
apps/api/src/agnobet_api/telemetry.py
apps/api/src/agnobet_api/visualization.py
apps/api/tests/test_phase5c_hardening.py
apps/api/tests/test_sensor_connection.py
apps/api/tests/test_sensor_migration.py
apps/api/tests/test_visualization_api.py
apps/ingest/tests/test_ingest_persistence_integration.py
apps/web/e2e/investigation.spec.ts
apps/web/src/components/telemetry/filters.tsx
apps/web/src/components/telemetry/telemetry-view.test.tsx
apps/web/src/components/telemetry/telemetry-view.tsx
apps/web/src/i18n/dictionaries/en.ts
apps/web/src/i18n/dictionaries/tr.ts
apps/web/src/lib/telemetry.test.ts
apps/web/src/lib/telemetry.ts
apps/web/src/lib/utc-range.ts
docs/reports/V1_PHASE_1C_REPORT.md
scripts/desktop-launcher/Launch-AgNobet.ps1
scripts/desktop-launcher/README.md
```

### Grup 2 · Faz 2A sensör operasyonları · 19 dosya

Önerilen mesaj `feat(v1): checkpoint sensor operations`

```text
apps/api/src/agnobet_api/audit.py
apps/api/src/agnobet_api/main.py
apps/api/src/agnobet_api/sensor_connection.py
apps/api/src/agnobet_api/sensor_operations.py
apps/api/src/agnobet_api/sensor_trust.py
apps/api/src/agnobet_api/sensors.py
apps/api/tests/test_rbac.py
apps/api/tests/test_sensor_inventory_health.py
apps/web/src/components/sensors/sensor-detail.tsx
apps/web/src/components/sensors/sensor-form.tsx
apps/web/src/components/sensors/sensor-operations.tsx
apps/web/src/components/sensors/sensor-status.tsx
apps/web/src/components/sensors/sensors-view.test.tsx
apps/web/src/components/sensors/sensors-view.tsx
apps/web/src/i18n/dictionaries/app-en.ts
apps/web/src/i18n/dictionaries/app-tr.ts
apps/web/src/lib/sensor-operations.ts
apps/web/src/lib/sensors.ts
docs/reports/V1_PHASE_2A_REPORT.md
```

### Grup 3 · Faz 2B deneysel ML · 16 dosya

Önerilen mesaj `feat(v1): checkpoint research ML workspace`

```text
apps/api/src/agnobet_api/ml.py
apps/ml/tests/test_api.py
apps/web/src/app/ml/page.tsx
apps/web/src/components/ml/anomalies-panel.tsx
apps/web/src/components/ml/drift-panel.tsx
apps/web/src/components/ml/inference-detail-view.tsx
apps/web/src/components/ml/inferences-panel.tsx
apps/web/src/components/ml/ml-view.test.tsx
apps/web/src/components/ml/ml-view.tsx
apps/web/src/components/ml/model-detail-view.tsx
apps/web/src/components/ml/models-panel.tsx
apps/web/src/components/ml/overview-panel.tsx
apps/web/src/i18n/dictionaries/ml-en.ts
apps/web/src/i18n/dictionaries/ml-tr.ts
apps/web/src/lib/ml.ts
docs/reports/V1_PHASE_2B_REPORT.md
```

### Grup 4 · Faz 3A Yörünge ve ortak delil geçişleri · 15 dosya

Önerilen mesaj `feat(v1): checkpoint orbital evidence and dialog integration`

```text
apps/web/e2e/ml.spec.ts
apps/web/e2e/orbital.spec.ts
apps/web/e2e/sensor-operations.spec.ts
apps/web/src/app/orbital.css
apps/web/src/app/orbital/page.tsx
apps/web/src/components/orbital/orbital-scene.tsx
apps/web/src/components/orbital/orbital-view.tsx
apps/web/src/components/telemetry/event-detail.tsx
apps/web/src/components/ui/primitives.tsx
apps/web/src/components/ui/use-modal-environment.ts
apps/web/src/i18n/dictionaries/orbital-en.ts
apps/web/src/i18n/dictionaries/orbital-tr.ts
apps/web/src/lib/orbital.test.ts
apps/web/src/lib/orbital.ts
docs/reports/V1_PHASE_3A_REPORT.md
```

### Grup 5 · Faz 3B ortak UX ve teslim belgeleri · 11 dosya

Önerilen mesaj `fix(v1): checkpoint release UX and review evidence`

```text
apps/web/src/app/incidents/[id]/page.tsx
apps/web/src/app/incidents/page.tsx
apps/web/src/app/soc.css
apps/web/src/components/incidents/incident-detail-view.tsx
apps/web/src/components/incidents/incidents-view.tsx
apps/web/src/components/shell/app-navigation.tsx
apps/web/src/components/shell/page-frame.tsx
apps/web/src/lib/incidents.test.ts
apps/web/src/lib/incidents.ts
docs/reports/V1_PHASE_3B_REPORT.md
docs/reports/V1_RELEASE_READINESS_CHECKLIST.md
```
