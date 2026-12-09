# AğNöbet v1.0 — Faz 4K-S migrator profil düzeltmesi

1 Aralık 2026 · **V1 PHASE 4K-S MIGRATOR PROFILE REMEDIATION ACCEPTED — MIGRATION STILL BLOCKED**

Kullanıcı, bakım yürütücüsünün credential kaynağını düzeltmeye ve bir canlı salt okunur bağlantıya açık onay verdi. Faz 4K’da `connection(MIGRATOR)`, Faz 5B’den kalan `data/phase5b/database-roles.json` dosyasını seçmişti. Canlı PostgreSQL bu credential’ı `28P01` ile reddetti. Faz 4K-S yürütücüsü, doğrulanmış `%LOCALAPPDATA%/AgNobet/local-dev/migrator.env` dosyasını kullanıyor. 18:34:08 +03:00’daki tek canlı bağlantı başarılı oldu. [Faz 4K-R teşhisi](V1_PHASE_4KR_MIGRATOR_AUTH_REPORT.md) · [Onaylanan düzeltme planı](V1_POSTGRES_MIGRATOR_REMEDIATION_PLAN.md)

## Değişen kod ve profil sözleşmesi

Onaylı plan uyarınca kod, repo dışındaki erişim kontrollü `%LOCALAPPDATA%/AgNobet/v1-phase4ks-20261201` dizininde. Faz 4K yürütücüsü ve kanıtları arşivsel olarak korundu.

| Dosya | Değişiklik |
| --- | --- |
| `execute.py` | Faz 4K yürütücüsünden türetilen bakım kopyası. `connection(MIGRATOR)` korumalı loader’a yönlendirildi. CLI yalnız `--verify-live-profile` kabul eder. Doğrudan migration ve bakım girişleri de `MIGRATION_ALLOWED = FALSE` ile engellenir. |
| `migrator_profile.py` | Windows Known Folder üzerinden tek yetkili yol, kanonik dosya ve reparse denetimi, operatör/SYSTEM owner-ACL kontrolü, boyut/başvuru denetimi, dotenv anahtarı ve kesin PostgreSQL hedefi doğrulaması. SQLAlchemy/asyncpg bağlantısı ve salt okunur kimlik sorgusu. |
| `test_migrator_profile.py` | Sentetik dosyalar, geçici Windows ACL ve sahte bağlantı fabrikası ile fail-closed ve redaksiyon testleri. |
| `snapshot.py` | PostgreSQL, Redis, rollback, Git/RC2 ve diğer Docker container’larının önce/sonra salt okunur koruma ölçümü. |

Loader yalnız tek `AGNOBET_DATABASE_URL` anahtarını ve `postgresql+asyncpg` ile `agnobet_migrator_v1` → `127.0.0.1:5432/agnobet` hedefini kabul eder. Hedefe etki eden ek URL seçenekleri, duplicate anahtar, eksik dosya, bozuk URL, yetkisiz ACL ve reparse point kapıyı kapatır. İlgili process env override’ları çakışma olarak reddedilir. Dosya ve dizin ACL’leri secret okunmadan önce ve sonra denetlenir. Repo dotenv, eski JSON ve runtime/owner/admin hesapları için fallback yoktur. Mevcut dotenv ayrıştırıcısı ve SQLAlchemy tekrar kullanıldı. Genel API Settings ve secret loader sözleşmeleri değişmedi.

Canlı profile yalnız bellek içi erişildi. Rapor, test fixture, log veya kanıt dosyasına parola, tam URL, verifier, profil kopyası ya da secret hash’i yazılmadı. Hata yolu sabit güvenli mesaj ve mevcutsa SQLSTATE üretir. Git index boş. Repo izlenen ağaçta diff yok. Repo dışı kod için `git diff --no-index` ile yürütücü **+81/−6**, loader **+260**, test **+346** satır. Özel dizinde diff ve kanıt manifesti korunuyor. [Güvenlik test matrisi](V1_MIGRATOR_PROFILE_SECURITY_TEST_MATRIX.md)

## Canlı salt okunur sonuç

| Kontrol | Ölçüm |
| --- | --- |
| Oturum kimliği | `session_user = current_user = agnobet_migrator_v1`, DB `agnobet` |
| PostgreSQL | 17.6, Alembic `0011`, TCP. Sunucu peer’ı container loopback dışında, yerel SCRAM yolu. TLS kapalı olan mevcut yerel bağlantı sözleşmesi kullanıldı. |
| Salt okunur başlangıç | Asyncpg başlangıç parametresi `default_transaction_read_only=on`, uygulama sorgusunun gözlediği `transaction_read_only=on`. Connection pool kullanılmadı. |
| Yetki ayrımı | Katalog `agnobet_owner_v1` için `SET` üyeliğini doğruladı, oturum rolü migrator olarak kaldı. Owner NOLOGIN. Runtime owner rolüne geçemiyor ve schema CREATE ile Alembic UPDATE yetkileri yok. |
| İşlem sınırı | Bir bağlantı, kimlik sorgusu salt okunur SELECT. DDL/DML ve `SET ROLE` uygulanmadı. Canlı Alembic ve restart çalıştırılmadı. |

## Değişmezlik ve bakım kapısı

- PostgreSQL container, imaj, volume ve başlangıç zamanı aynı. Alembic `0011`, yeni GIN yok. 40 tablo imzası, 40 PK, 41 FK, 114 indeks, dört sequence ve rol/HBA/ACL metadata’sı eşleşti.
- Redis 8.4.8/R9C sağlıklı. Container/başlangıç/mount ve ACL/AOF/stream göstergeleri eşleşti. Diğer Docker container’larının kimlik, imaj, durum, başlangıç ve mount envanteri eşleşti.
- Git `main` HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`, index boş. RC2 ZIP SHA-256 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`, 951 üye ve sekiz model doğrulandı.
- Önceki `pre-maintenance.0011.agb` SHA-256 `e595e14407094c62b85d385f48aef2aa55c197445154410d30db9f74d6ba2d3c`. Arşiv doğrulandı. `agnobet-phase4k-20261201_rollback` volume’ü ve durdurulmuş container aynı. [Faz 4K kesim kanıtı](V1_POSTGRES_0012_CUTOVER_EVIDENCE.md)

**MIGRATION_ALLOWED = FALSE.** Kimlik testi geçti. Canlı `0012` için yeni uygulama kararı, güncel yazıcı/transaction/lock envanteri, yeni bakım penceresine ait şifreli yedek ve ayrı restore doğrulaması gerekir. Bu kanıt yerel SCRAM erişimini kapsar. Canlı veri canary ve TLS için yeni kabul kanıtı üretilmedi. [Canlı bakım kılavuzu](V1_POSTGRES_LIVE_MAINTENANCE_RUNBOOK.md)

**Phase 4G BLOCKED · Resmî yerel v1.0 NO-GO · Phase 5C BLOCKED · Production NO-GO.**
