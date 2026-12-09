# AğNöbet v1.0 — Faz 4K canlı PostgreSQL bakım raporu

1 Aralık 2026 · **V1 PHASE 4K BLOCKED — SAFETY OR DATA INTEGRITY GATE**

**Canlı migration başlatılmadı.** PostgreSQL 17.6, Alembic `0011` üzerinde kaldı. Güncel şifreli yedek, ayrı restore ve rollback hedefinin ikinci açılışı geçti. Canlı `agnobet_migrator_v1` TCP kimlik doğrulaması 17:58:50 +03:00’da PostgreSQL tarafından reddedildi. Nedeni `InvalidPasswordError` (`28P01`). Kaynakta transaction, commit, kısmi migration veya yeni GIN bulunmadı.

**PRE-MAINTENANCE SAFETY GATE = FAIL** · **MIGRATION_ALLOWED = FALSE**. Bağlantı profili değişikliği, parola rotasyonu veya başka bir rol ile ilerleme uygulanmadı. Canlı bakımın devamı, mevcut migrator rolü için yetkili bağlantı profilinin kullanıcı tarafından doğrulanmasını ve bakım kapısının yeniden değerlendirilmesini gerektirir.

## Açık onay ve kaynak

Kullanıcı `desktop-linux` üzerindeki yerel AğNöbet PostgreSQL 17.6 için güncel envanter, ilgili süreçlerin tahliyesi, şifreli yedek, ayrı restore, kontrollü `0011 → 0012`, PostgreSQL restart’ı ve bakım sonrası smoke testlerine açıkça onay verdi. Bakımın uygulama sözleşmesi Faz 4J runbook’udur. [Canlı bakım kılavuzu](V1_POSTGRES_LIVE_MAINTENANCE_RUNBOOK.md)

| Alan | 1 Aralık’ta doğrulanan |
| --- | --- |
| Docker | `desktop-linux`, yerel Docker Desktop Linux amd64, Compose `agnobet/postgres` |
| PostgreSQL | `agnobet-postgres-1`, ID `9456873de9dec87607a8f82315a1961fa10e0f691c38a55696d1e0e0e493db65`, `healthy`, `unless-stopped` |
| İmaj ve araçlar | `postgres:17.6-alpine`, OCI `postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`. Binary, `pg_dump`, `pg_restore` ve `psql` 17.6. |
| Veri ve ağ | `agnobet_postgres-data` → `/var/lib/postgresql/data`, `agnobet_default`, `127.0.0.1:5432` |
| Başlangıç zamanları | Faz 4J’den daha yeni iki container açılışı görüldü. Faz 4K öncesi PostgreSQL ve Redis 17:50:08 +03:00’da açılmıştı. ID, imaj, mount, ağ, port ve veri Faz 4J’ye uyuyordu. Faz 4K içinde iki canlı başlangıç zamanı aynı kaldı. |
| Alembic | Kaynak `0011`. Tek hedef `0012`, üst revizyon `0011`, kod SHA-256 `8ae06a68fcfa72edc566eff7877fbf83b5513b1c544ccf2f46874ca7030e9b8f`. |
| Tahliye | Gözlemci hariç 0 istemci, açık veya prepared transaction, bekleyen lock ve uzun sorgu. API/worker/producer, 3000/8000 dinleyicisi ve eşleşen başlangıç işi bulunmadı. İki örnek en az beş saniye arayla alındı. Başlatıcı mutex’i bakım boyunca tutuldu. Durdurulacak veya yeniden açılacak uygulama süreci yoktu. |
| Kapasite | Kaynak DB 9.858.195 bayt. Windows biriminde 236.729.954.304, Docker veri dosya sisteminde 987.524.173.824 bayt kullanılabilir alan. Faz 4J yerel disk eşikleri karşılandı. |

## Veri, yedek ve geri dönüş

Güncel `REPEATABLE READ READ ONLY` snapshot’ında 40 tablo, 40 geçerli PK, 41 doğrulanmış FK, 114 geçerli indeks ve dört sequence kaydedildi. FK yetim sayısı sıfır. Gözlem, tespit, vaka ve vaka üyeliği 0. Audit 10, kullanıcı oturumu 6, kullanıcı 1. Kullanılabilir kullanıcı oturumu 0. Şema, içerik özetleri ve SQL DML sayaçları son okumada eşleşti. Canlı tablo sahibi `agnobet_owner_v1`; 55 ACL katalog nesnesi ve yerel rol üyeliği ayrı kayda alındı.

17.6 `pg_dump` ile baseline’ın dışa aktarılan snapshot’ı paylaşıldı. Custom-format dump, baseline ve ACL manifesti bellekte AES-256-GCM ile şifrelendi. Ayrı DPAPI CurrentUser anahtarıyla diskten yeniden açma, SHA-256, arşiv üyeleri ve değiştirilen şifreli baytın reddi doğrulandı. 335.845 baytlık `pre-maintenance.0011.agb` SHA-256 değeri `e595e14407094c62b85d385f48aef2aa55c197445154410d30db9f74d6ba2d3c`.

Güncel yedek `agnobet-phase4k-20261201` projesindeki ayrı PostgreSQL 17.6 hedefinde açıldı. `0011`, 40 tablo imzası, 41 FK, 114 indeks, dört sequence, owner/ACL ve Faz 4J’de tanımlanan 43 CHECK ifade çifti doğrulandı. Kısıtlı runtime ile yerel `0011` readiness geçti. Kontrollü restart sonrasında eşlik yeniden doğrulandı. `agnobet-phase4k-20261201_rollback` volume’ü, motor durdurulmuş durumda korunuyor. Geri dönüş hedefi canlı bağlantılara alınmadı. [Kesim kanıtı](V1_POSTGRES_0012_CUTOVER_EVIDENCE.md)

## Karar ve ürün kanıtı

İlk kimlik, kapasite, anahtar ve boş restore hedefi kontrolü geçti. Canlı migrator bağlantısı son kapıda başarısız oldu ve ilk olumlu ön kontrol nihai kapı kararına dönüştürülmedi. Canlı Alembic, owner oturumu, GIN oluşturma ve PostgreSQL restart adımları çalıştırılmadı.

Güncel yedekten gelen ikinci, ayrı doğrulama kopyasında `0012` commit’i ve geçerli GIN geçti. Yetkili analist için Incident liste/özet, Orbital, Overview/Telemetry ve gözlem → tespit filtresi HTTP 200 döndü. Boş veri setinde bulunmayan Incident ayrıntı ve kanıt bağlantıları 404 döndü. Anonim istek 401, analistin admin isteği 403 döndü. Canlı cutover sonrası API ve BFF readiness aşaması çalıştırılmadı.

**LIVE DATA FUNCTIONAL CANARY = NOT TESTED — EMPTY LIVE DATASET.** Canlıya test gözlemi, tespiti veya vaka eklenmedi. Faz 4J’nin 1.330 gözlem, 16 tespit ve 3 vaka sonuçları sentetik referans olarak duruyor. [Faz 4J raporu](V1_PHASE_4J_REPORT.md)

## Koruma ve açık riskler

- Canlı Redis 8.4.8/R9C sağlıklı kaldı. Önce/sonra container, imaj, start zamanı, data ve salt okunur credential/config mount’ları eşleşti. AOF, named rol erişimi, ACL sınırları, stream/DLQ yokluğu ve mutation sayaçları aynıydı. [Faz 4I kesim kanıtı](V1_REDIS_848_CUTOVER_EVIDENCE.md)
- Git `main` HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`, boş index ve temiz izlenen ağaç. RC2 ZIP SHA-256 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`. 951 üye, sekiz model ve Faz 4J kanıt manifesti doğrulandı. Faz 4K raporları Git checkpoint dışında. [RC2 test matrisi](V1_RC2_TEST_MATRIX.md)
- **P0 açık.** Canlı migrator kimlik doğrulaması. Canlı `0012`, restart, GIN ve API/BFF kabulü bu kapının kapanmasına bağlı.
- **P1 açık.** Boş veri setinde mevcut bir vakayla canlı kanıt zinciri çalıştırılamadı. Fiziksel mobil GPU, manuel ekran okuyucu ve gerçek güç kesintisi kanıtları ayrı yayın kapsamlarında açık.

**Phase 4G BLOCKED · Resmî yerel v1.0 NO-GO · Phase 5C BLOCKED · Production NO-GO.**
