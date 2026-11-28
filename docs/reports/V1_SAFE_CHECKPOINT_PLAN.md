# AğNöbet v1.0 — Güvenli checkpoint planı

**28 Kasım 2026 · main · `79cc26c4262885b2e0171070c6e83d14624bcea8`**

Başlangıç envanterinde 36 izlenen değişiklik ve 68 izlenmeyen dosya vardı. Bunlar Phase 5C güvenlik/işletim çalışmaları, R9C yerel Redis profili ve ilgili doğrulama, masaüstü başlatıcı, CI ve belgelerden oluşuyor. Git index başlangıçta boştu. Aşağıdaki liste kullanıcının mevcut değişikliklerini koruyan checkpoint aday kapsamıdır. Staging, commit ve push için ayrı kullanıcı kararı gerekir.

## İçerik ve dışlama

- `git diff --check` başarılı. Git, bazı dosyalar için gelecekteki CRLF → LF dönüşümü uyarısı veriyor.
- Son doğrulamada üç yeni rapor dahil 917 dosya tarandı ve eşleşme bulunmadı. İlk taramada 11 bilinen değer ve anahtar/token imzaları tarandı. Eşleşme 0. Yerel profil ve sentetik QA değerleri için ek aday dosya taraması eşleşmesi 0. Git geçmişi ve biçimsel olarak tanınmayan bilinmeyen değerler bu ölçümün dışında.
- `git check-ignore` örnekleri `.env.local`, `data/` içindeki RDB/tar, tarayıcı `test-results`, geçici Next build, `.key`, `.pem` ve `.dump` için geçti. Genel `.sql`, `.rdb`, `.aof` ve `.zip` dosyaları kökte otomatik dışlanmıyor. Bu tür dosyaları izin listesi dışında tut. `.env.example` şablon istisnası olarak yalnız yer tutucu değerlerle kullanılabilir.
- Çalışan sistemin credential dosyaları, ACL hash materyali, backup/restore paketleri, PKI özel anahtarları, DB dökümü, PCAP, model artefact’ları, ekran görüntüleri, test oturumları, loglar ve build çıktıları teslim listesi dışında. İşletim scriptleri, yapılandırma örnekleri ve Markdown raporları gözden geçirilerek izin listesine alınır.
- Başlangıç SHA-256 ölçümüyle farklılaşan dosya sayısı 0. Tarama sonucu ve başlangıç envanteri repo dışındaki QA dizininde.

## Aday checkpoint

Önerilen mesaj `chore(phase-5c): checkpoint local hardening and product audit`

1. Kullanıcı onayı geldiğinde aşağıdaki yol listesini geçerli durumla yeniden karşılaştır. İmaj ve servis tanımlarını R9C güvenli varsayılanlarına göre gözden geçir. Raporların özel veya git-ignored kanıta yaptığı atıflarda paylaşım sınırını koru.
2. Aday kapsamı yalnız listelenen yollardan oluştur. Staged diff, secret taraması, hariç tutulan dosyalar ve whitespace sonucunu tekrar incele.
3. Commit öncesi açık Phase 5C kapısını ve Production NO-GO durumunu checkpoint açıklamasında belirt. Ürün çalışmasına ayrı değişiklik setinde başla.

## Tam dosya listesi

`M` repo tarafından izlenen değişiklik, `?` başlangıçta izlenmeyen dosya, `+` bu denetimde oluşturulan rapor. Geçici ya da hassas çıktı aday listesine alınmadı.

| Durum | Sınıf | Yol |
| --- | --- | --- |
| M | Yapılandırma ve bağımlılıklar | `.github/workflows/ci.yml` |
| M | Yapılandırma ve bağımlılıklar | `.gitignore` |
| M | Belge ve rapor | `README.md` |
| M | Kaynak ve işletim aracı | `apps/api/src/agnobet_api/config.py` |
| M | Kaynak ve işletim aracı | `apps/api/src/agnobet_api/governance.py` |
| M | Kaynak ve işletim aracı | `apps/api/src/agnobet_api/lab_pki.py` |
| M | Kaynak ve işletim aracı | `apps/api/src/agnobet_api/sensor_operations.py` |
| M | Kaynak ve işletim aracı | `apps/api/src/agnobet_api/sensor_trust.py` |
| M | Test ve test yardımı | `apps/api/tests/test_http.py` |
| M | Test ve test yardımı | `apps/api/tests/test_sensor_connection.py` |
| M | Test ve test yardımı | `apps/api/tests/test_visualization_api.py` |
| M | Kaynak ve işletim aracı | `apps/ingest/src/agnobet_ingest/config.py` |
| M | Kaynak ve işletim aracı | `apps/ingest/src/agnobet_ingest/sensor_delivery.py` |
| M | Kaynak ve işletim aracı | `apps/ingest/src/agnobet_ingest/sensor_lab_cli.py` |
| M | Test ve test yardımı | `apps/web/e2e/accounts.ts` |
| M | Test ve test yardımı | `apps/web/e2e/auth.spec.ts` |
| M | Test ve test yardımı | `apps/web/e2e/incidents.spec.ts` |
| M | Test ve test yardımı | `apps/web/e2e/intelligence.spec.ts` |
| M | Test ve test yardımı | `apps/web/e2e/ml.spec.ts` |
| M | Test ve test yardımı | `apps/web/e2e/sensor-operations.spec.ts` |
| M | Yapılandırma ve bağımlılıklar | `apps/web/eslint.config.mjs` |
| M | Yapılandırma ve bağımlılıklar | `apps/web/next.config.ts` |
| M | Yapılandırma ve bağımlılıklar | `apps/web/playwright.config.ts` |
| M | Kaynak ve işletim aracı | `apps/web/src/components/sensors/sensor-operations.tsx` |
| M | Kaynak ve işletim aracı | `apps/web/src/i18n/dictionaries/app-en.ts` |
| M | Kaynak ve işletim aracı | `apps/web/src/i18n/dictionaries/app-tr.ts` |
| M | Kaynak ve işletim aracı | `apps/web/src/i18n/dictionaries/sensor-operations-en.ts` |
| M | Kaynak ve işletim aracı | `apps/web/src/i18n/dictionaries/sensor-operations-tr.ts` |
| M | Test ve test yardımı | `apps/web/src/lib/sensor-operations.test.ts` |
| M | Kaynak ve işletim aracı | `apps/web/src/lib/sensor-operations.ts` |
| M | Test ve test yardımı | `apps/web/src/lib/server-session.test.ts` |
| M | Yapılandırma ve bağımlılıklar | `apps/web/tsconfig.json` |
| M | Belge ve rapor | `docs/adr/ADR-003-telemetry-pipeline.md` |
| M | Yapılandırma ve bağımlılıklar | `pnpm-lock.yaml` |
| M | Yapılandırma ve bağımlılıklar | `pnpm-workspace.yaml` |
| M | Kaynak ve işletim aracı | `scripts/phase5b_database.py` |
| ? | Yapılandırma ve bağımlılıklar | `.dockerignore` |
| ? | Kaynak ve işletim aracı | `apps/api/src/agnobet_api/audit_checkpoint.py` |
| ? | Kaynak ve işletim aracı | `apps/api/src/agnobet_api/backup_archive.py` |
| ? | Kaynak ve işletim aracı | `apps/api/src/agnobet_api/certificate_lifecycle.py` |
| ? | Kaynak ve işletim aracı | `apps/api/src/agnobet_api/runtime_secrets.py` |
| ? | Test ve test yardımı | `apps/api/tests/test_phase5c_hardening.py` |
| ? | Test ve test yardımı | `apps/web/e2e/phase5c.spec.ts` |
| ? | Yapılandırma ve bağımlılıklar | `deploy/local-redis/redis.conf` |
| ? | Yapılandırma ve bağımlılıklar | `deploy/production-example/Dockerfile.api` |
| ? | Yapılandırma ve bağımlılıklar | `deploy/production-example/Dockerfile.postgres` |
| ? | Yapılandırma ve bağımlılıklar | `deploy/production-example/Dockerfile.redis` |
| ? | Yapılandırma ve bağımlılıklar | `deploy/production-example/Dockerfile.suricata` |
| ? | Yapılandırma ve bağımlılıklar | `deploy/production-example/Dockerfile.zeek` |
| ? | Yapılandırma ve bağımlılıklar | `deploy/production-example/Dockerfile.zeek-offline` |
| ? | Yapılandırma ve bağımlılıklar | `deploy/production-example/Dockerfile.zeek-r3` |
| ? | Yapılandırma ve bağımlılıklar | `deploy/production-example/Dockerfile.zeek-r4-krb5` |
| ? | Yapılandırma ve bağımlılıklar | `deploy/production-example/Dockerfile.zeek-ubuntu` |
| ? | Belge ve rapor | `deploy/production-example/README.md` |
| ? | Yapılandırma ve bağımlılıklar | `deploy/production-example/compose.postgres-17.12-cutover.example.yml` |
| ? | Yapılandırma ve bağımlılıklar | `deploy/production-example/compose.yml` |
| ? | Yapılandırma ve bağımlılıklar | `deploy/production-example/redis.conf` |
| ? | Yapılandırma ve bağımlılıklar | `deploy/production-example/zeek-r4-package-krb5.sh` |
| ? | Yapılandırma ve bağımlılıklar | `docker-compose.redis-secure.yml` |
| ? | Belge ve rapor | `docs/adr/ADR-014-operational-hardening.md` |
| ? | Belge ve rapor | `docs/architecture/backup-and-disaster-recovery.md` |
| ? | Belge ve rapor | `docs/architecture/certificate-lifecycle.md` |
| ? | Belge ve rapor | `docs/architecture/data-lifecycle.md` |
| ? | Belge ve rapor | `docs/architecture/operational-observability.md` |
| ? | Belge ve rapor | `docs/architecture/secret-management.md` |
| ? | Belge ve rapor | `docs/reports/PHASE_5C_CLOSURE_GAP_MATRIX.md` |
| ? | Belge ve rapor | `docs/reports/PHASE_5C_R5_REPORT.md` |
| ? | Belge ve rapor | `docs/reports/PHASE_5C_R6_REPORT.md` |
| ? | Belge ve rapor | `docs/reports/PHASE_5C_R7_REPORT.md` |
| ? | Belge ve rapor | `docs/reports/PHASE_5C_R8_REPORT.md` |
| ? | Belge ve rapor | `docs/reports/PHASE_5C_R9A_REDIS_ROTATION_PLAN.md` |
| ? | Belge ve rapor | `docs/reports/PHASE_5C_R9B_REPORT.md` |
| ? | Belge ve rapor | `docs/reports/PHASE_5C_R9C_REPORT.md` |
| ? | Belge ve rapor | `docs/reports/POST_FORMAT_RECOVERY_REPORT.md` |
| ? | Belge ve rapor | `docs/reports/phase-5c-initial-inventory.md` |
| ? | Belge ve rapor | `docs/reports/phase-5c-performance.md` |
| ? | Belge ve rapor | `docs/reports/phase-5c-production-readiness.md` |
| ? | Belge ve rapor | `docs/reports/phase-5c-remediation.md` |
| ? | Belge ve rapor | `docs/reports/phase-5c-security-review.md` |
| ? | Belge ve rapor | `docs/reports/phase-5c-technical-report.md` |
| ? | Belge ve rapor | `docs/reports/phase-5c-visual-qa.md` |
| ? | Belge ve rapor | `docs/reports/phase-5cr-r3-operations-runbook.md` |
| ? | Belge ve rapor | `docs/reports/phase-5cr-r4-operations.md` |
| ? | Belge ve rapor | `docs/reports/phase-5cr-r4-results.md` |
| ? | Belge ve rapor | `docs/reports/phase-5cr-resume.md` |
| ? | Belge ve rapor | `docs/reports/phase-5cr-zeek-cve-analysis.md` |
| ? | Masaüstü başlatıcı varlığı | `scripts/desktop-launcher/AgNobet.ico` |
| ? | Kaynak ve işletim aracı | `scripts/desktop-launcher/Install-Shortcut.ps1` |
| ? | Kaynak ve işletim aracı | `scripts/desktop-launcher/Launch-AgNobet.ps1` |
| ? | Belge ve rapor | `scripts/desktop-launcher/README.md` |
| ? | Kaynak ve işletim aracı | `scripts/desktop-launcher/next-config-compat.cjs` |
| ? | Kaynak ve işletim aracı | `scripts/phase5c_lab_audit.py` |
| ? | Kaynak ve işletim aracı | `scripts/phase5c_postgres_fault.py` |
| ? | Kaynak ve işletim aracı | `scripts/phase5c_reporting.py` |
| ? | Kaynak ve işletim aracı | `scripts/phase5c_secret_scan.py` |
| ? | Kaynak ve işletim aracı | `scripts/phase5c_seed_lab.py` |
| ? | Kaynak ve işletim aracı | `scripts/phase5c_validate.py` |
| ? | Kaynak ve işletim aracı | `scripts/phase5c_worker_fault.py` |
| ? | Kaynak ve işletim aracı | `scripts/phase5cr_redis_rehearsal.py` |
| ? | Kaynak ve işletim aracı | `scripts/phase5cr_redis_secure.py` |
| ? | Kaynak ve işletim aracı | `scripts/phase5cr_rotate_operator.py` |
| ? | Test ve test yardımı | `scripts/test_phase5c_reporting.py` |
| ? | Test ve test yardımı | `scripts/test_phase5cr_database.py` |
| ? | Test ve test yardımı | `scripts/test_phase5cr_rotation.py` |
| + | Belge ve rapor | `docs/reports/V1_PRODUCT_AUDIT.md` |
| + | Belge ve rapor | `docs/reports/V1_30_DAY_ROADMAP.md` |
| + | Belge ve rapor | `docs/reports/V1_SAFE_CHECKPOINT_PLAN.md` |
