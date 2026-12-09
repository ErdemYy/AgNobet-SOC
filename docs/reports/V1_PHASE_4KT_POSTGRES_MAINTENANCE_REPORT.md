# AğNöbet v1.0 — Faz 4K-T PostgreSQL bakım raporu

1 Aralık 2026 · **V1 PHASE 4K-T BLOCKED — SAFETY OR DATA INTEGRITY GATE**

**Canlı Alembic başlatılmadı.** PostgreSQL 17.6, Alembic `0011` üzerinde sağlıklı. Yeni şifreli yedek, bağımsız restore, izole `0012` provası ve korumalı canlı migrator kimliği geçti. Disk yeterliydi. Host RAM’i son kapasite kapısında kararlı değildi ve **`MIGRATION_ALLOWED = FALSE`** kaldı. Canlı PostgreSQL restart edilmedi. [Kesim matrisi](V1_POSTGRES_0012_FINAL_CUTOVER_MATRIX.md)

## Onay, yürütücü ve testler

Kullanıcının Faz 4K-T açık onayı, güvenli migrator entegrasyonunu, yeni yedek ve restore’u, kapılar geçtiğinde yerel PostgreSQL 17.6 üzerinde yalnız `0011 → 0012` geçişini, kontrollü restart’ı ve kabul testlerini kapsıyordu. Yeni yürütücü ve kanıtlar erişimi sınırlı `%LOCALAPPDATA%/AgNobet/v1-phase4kt-20261201` altında hazırlandı. Git kaynak ağacı ve önceki yürütücüler korunarak Faz 4K-S dosya yolları ve SHA-256 manifesti doğrulandı. [Faz 4K-S raporu](V1_PHASE_4KS_MIGRATOR_REMEDIATION_REPORT.md) · [Canlı bakım kılavuzu](V1_POSTGRES_LIVE_MAINTENANCE_RUNBOOK.md)

- Varsayılan VERIFY modu, Faz 4K-S loader’ı üzerinden yalnız korumalı `%LOCALAPPDATA%/AgNobet/local-dev/migrator.env` profilini açar. ACL, kanonik yol, reparse, kesin rol ve loopback hedefi doğrulanır. Eski JSON veya runtime/owner/admin hesabına fallback yok. Çakışan ortam ayarları reddedilir.
- Onaylı bakım modu ayrı başlangıç koşulu, başlatıcı mutex’i, `FALSE` başlangıç kararı, tam kapı listesi ve tek Alembic hedefi `0012` gerektirir. Yazma bağlantısı ayrı ve kısa ömürlüdür. İzole provada migrator kimliği, owner geçişi, transaction DDL ve bağlantı kapanışı doğrulandı. Canlı yazıcı oturumu kurulmadı.
- **48** önceki güvenlik, **27** Settings/secret regresyonu ve **30** yeni entegrasyon testi geçti. Entegrasyon testleri kapasite yeniden ölçümü için hazırlanan yürütücüde de geçti. Taze sentetik PostgreSQL 17.6 projesinde VERIFY oturumu hem DDL hem DML’yi `25006` ile reddetti. Eksik kapı ile bakım engellendi. Ayrı onaylı test oturumu `0011 → 0012` geçişini tamamladı. Beklenen GIN, 40 tablo, 41 FK, dört sequence ve sentetik audit satırının imzası doğrulandı. Oturum kapandı ve sentetik proje kaynakları kaldırıldı.

## Canlı başlangıç, veri ve kurtarma

| Alan | Gözlem |
| --- | --- |
| PostgreSQL | `desktop-linux`, `agnobet/postgres`, container `9456873de9dec87607a8f82315a1961fa10e0f691c38a55696d1e0e0e493db65`, imaj `sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`, volume `agnobet_postgres-data`, ağ `agnobet_default`, `127.0.0.1:5432`, binary ve araçlar 17.6. |
| Redis | 8.4.8/R9C, container `995589615ab2a7ed5559db1ccc6e87db8c3e7f63e0735486ab284800dd69f7e5`, imaj `sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63`, loopback 6380, healthy. |
| Migrator | 18:46:57 +03:00’da `session_user = current_user = agnobet_migrator_v1`, `transaction_read_only=on`, `0011`, owner SET üyeliği. Canlı oturum rol değiştirmedi. |
| Yazıcı tahliyesi | En az beş saniye aralıklı örneklerde uygulama istemcisi, açık/prepared transaction, bekleyen lock ve uzun sorgu gözlenmedi. API/worker/producer ve otomatik başlangıç işi bulunmadı. Başlatıcı mutex’i tutuldu. Durdurulacak veya yeniden açılacak süreç yoktu. |
| Baseline | `REPEATABLE READ READ ONLY`. 40 tablo ve 40 PK, 41 doğrulanmış FK, sıfır yetim, 114 indeks, dört sequence. Satır imzaları, constraint/trigger/RLS, owner/ACL ve DML sayaçları önce/sonra eşleşti. Gözlem, tespit, vaka ve üyelik 0. Audit 10, kullanıcı 1, kayıtlı oturum 6. |

Yeni yedek 18:47:03 +03:00’da ortak dışa aktarılan snapshot ile oluşturuldu ve AES-256-GCM ile şifrelendi. Dump, katalog ve ACL üyeleri, ayrı DPAPI CurrentUser anahtarıyla arşiv açılarak doğrulandı. 335.845 baytlık `pre-maintenance.0011.agb` SHA-256 değeri `7abd408d8ac14ec3c5b4eb4d3b2af3570ea690132e5599b66d83638900d46af9`. Faz 4K’nın önceki yedeğinin SHA-256 değeri `e595e14407094c62b85d385f48aef2aa55c197445154410d30db9f74d6ba2d3c`.

Yeni kopya ayrı PostgreSQL 17.6 projesinde `0011` olarak restore edildi. 40 tablo imzası, 41 FK, 114 eski indeks, dört sequence, 55 ACL nesnesi ve Faz 4J’de kayıtlı 43 CHECK ifade çifti doğrulandı. İkinci açılış ve kısıtlı runtime readiness geçti. Yeni `agnobet-phase4kt-20261201_rollback` ve eski `agnobet-phase4k-20261201_rollback` durdurulmuş durumda korunuyor. Kaynak yönlendirmesi uygulanmadı. [Yedek kabulü](V1_POSTGRES_BACKUP_RESTORE_ACCEPTANCE.md)

## Kapasite kararı ve son durum

İlk çalıştırma, yeni restore ve izole ürün kontrolünden sonra 18:47:44 +03:00’da `backup_capacity` kapısında durdu. İlk kayıttaki hata adı disk ile RAM’i ayırmıyordu. Başarısız karar, arşiv ve rollback referansı korunarak aynı eşiklerle ikinci doğrulama yapıldı. Host ve Docker diskinde sırasıyla 234.036.404.224 ve 987.322.937.344 bayt boş alan vardı. Yedi RAM ölçümü 1.913.528.320 ile 2.277.117.952 bayt arasında değişti. Yalnız bir örnek 2 GiB yerel eşiğini geçti. Son örnek 2.092.269.568 bayttı. Eşik düşürülmedi ve ikinci doğrulama 18:50:18 +03:00’da kapandı. Bu 2 GiB eşiği, bakım yürütücüsünün yerel güvenlik payıdır.

Canlı PostgreSQL 17.6 / `0011` kaldı. Yeni GIN, commit, kısmi migration ve restart yok. Canlı cutover sonrası API/BFF readiness yapılmadı. Güncel yedekten ayrı ürün kopyasında `0012` ile Incident liste/özet, Orbital, Overview/Telemetry ve gözlem → tespit filtresi HTTP 200. Boş kopyada bulunmayan Incident detay ve kanıtı 404, RBAC 401/403. **LIVE DATA FUNCTIONAL CANARY = NOT TESTED — EMPTY LIVE DATASET.** Canlıya sentetik satır eklenmedi. [Kesim matrisi](V1_POSTGRES_0012_FINAL_CUTOVER_MATRIX.md)

Son salt okunur kontrolde PostgreSQL/Redis kimlikleri, başlangıç zamanı, tablo ve yetki imzaları, Redis ACL/AOF/stream, diğer Docker container’ları, Git/RC2 ve sekiz model doğrulandı. Branch `main`, HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`, index boş. RC2 SHA-256 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`, 951 dosya ve 115 yolluk checkpoint korundu. [Git checkpoint](V1_PHASE_4F_CHECKPOINT_REPORT.md)

- **P0** · Yeterli ve kararlı host belleği, güncel bakım kapısında yeniden doğrulanmalı. Canlı `0012`, restart ve API/BFF kabulü bunun ardından değerlendirilebilir.
- **P1** · Canlı dataset boş. Veri içeren canlı Incident ve gözlem zinciri ile bağımsız Windows kabulü ayrı kapılardır.
- **P2** · Bu fazda yeni P2 engeli saptanmadı. Kapasite ölçümleri, sonraki bakımın aynı nedenle durup durmadığını ayırt edebilmek için saklandı.

**Phase 4G BLOCKED · Resmî yerel v1.0 NO-GO · Phase 5C BLOCKED · Production NO-GO.**
