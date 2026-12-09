# AğNöbet v1.0 — Faz 4K-R migrator kimlik doğrulama raporu

1 Aralık 2026 · **V1 PHASE 4K-R READY FOR AUTH REMEDIATION APPROVAL**

**Kök neden, Faz 4K bakım aracının eski credential kaynağını seçmesiydi.** Araç `data/phase5b/database-roles.json` içindeki `migration_url` değerini kullandı ve PostgreSQL 17.6 aynı hedefte `28P01` döndürdü. Korumalı `%LOCALAPPDATA%/AgNobet/local-dev/migrator.env` kaynağındaki farklı credential, tek salt okunur TCP denemesinde kabul edildi. Bu nedenle önerilen düzeltme **A — profil seçimi**. Uygulama ayrı açık onay bekliyor. [Düzeltme planı](V1_POSTGRES_MIGRATOR_REMEDIATION_PLAN.md)

## Başlangıç ve koruma kanıtı

| Kontrol | Sonuç |
| --- | --- |
| Canlı PostgreSQL | `desktop-linux`, Compose `agnobet/postgres`, container `agnobet-postgres-1`, ID `9456873de9dec87607a8f82315a1961fa10e0f691c38a55696d1e0e0e493db65`, Linux amd64 imaj `sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`, `agnobet_postgres-data`, loopback 5432, healthy, 17.6 / `0011`. Tek Alembic head `0012`. |
| Şema ve veri | Faz 4K son snapshot’ıyla 40 tablo imzası, 40 PK, 41 FK, sıfır yetim, 114 indeks, dört sequence, owner/ACL ve katalog eşleşti. |
| Redis | 8.4.8 / R9C healthy. Container, imaj, başlama zamanı, data ve cred/config mount’ları ile gözlenen ACL/AOF/stream durumu eşleşti. |
| Git ve RC2 | `main` HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`, index boş, izlenen ağaç temiz. RC2 SHA-256 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`, 951 üye ve sekiz model doğrulandı. |
| Faz 4K yedek | `pre-maintenance.0011.agb`, SHA-256 `e595e14407094c62b85d385f48aef2aa55c197445154410d30db9f74d6ba2d3c`. Ayrı DPAPI anahtarıyla AES-GCM ve manifest doğrulandı. |
| Faz 4K rollback | `agnobet-phase4k-20261201_rollback` volume ve bağlı 17.6 container korunuyor. Önceki doğrulanmış `0011` restore referansı durdurulmuş durumda. |

Kanıt `%LOCALAPPDATA%/AgNobet/v1-phase4kr-20261201` altında. `initial.json`, `profile-provenance.json`, `pg-role-hba.json`, `auth-result.json` ve `final.json` yalnız redakte özet ve metadata içerir. Kaynak dosyalar ve sırlar kopyalanmadı. [Faz 4K raporu](V1_PHASE_4K_LIVE_POSTGRES_REPORT.md) · [Kesim kanıtı](V1_POSTGRES_0012_CUTOVER_EVIDENCE.md)

## Bağlantı profili ve provenance

| Kaynak | Kullanım ve kanıt |
| --- | --- |
| `data/phase5b/database-roles.json` | Faz 5B rol kurulum çıktısı. Faz 4K yürütücüsünün `connection(MIGRATOR)` dalı doğrudan `migration_url` okudu. Dosyanın son yazımı 17 Kasım. Etkin profilden farklı credential içeriyor. Devralınan ACL’de operatör/SYSTEM dışında yönetici ve başka bir okuma girdisi var. ACL gözlemi bir erişim veya sızıntı olayı kanıtlamaz. |
| `%LOCALAPPDATA%/AgNobet/local-dev/migrator.env` | Repo dışı mevcut migrator profili. Son yazım 27 Kasım. Faz 5C-R6 credential denetiminde migrator kaynağı olarak yer alıyor. Dosya ve üst dizinin erişim listesinde yalnız operatör ve SYSTEM var. ACL koruması AğNöbet yerel dizininden devralınıyor. Faz 4K-R tek bağlantıyı bu kaynaktan açtı. |
| `local-dev/runtime.env`, `.env.local`, `.env` | Başlatıcı, `local-dev/runtime.env` ile API’yi `agnobet_runtime_v1` olarak başlatır. Repo `.env.local` aynı runtime rolüne, `.env` ise `agnobet` rolüne işaret ediyor. Runtime ile doğrulanmış migrator credential’ı bellekte farklı bulundu. |
| Process env ve secret dosyası | Uygulama ayar sırası açık init değeri, runtime secret dosyası, process env, dotenv ve son dosya kaynağı. İnceleme shell’inde DB URL veya DB URL dosyası override’ı bulunmadı. Faz 4K’nın hata veren doğrulaması doğrudan seçilen JSON URL’sini SQLAlchemy/asyncpg’ye verdi, dolayısıyla Settings önceliği o denemeyi değiştirmedi. |
| Faz 4J izole migrator | Ayrı PostgreSQL 17.6, dinamik loopback portu ve sentetik kimlik bilgisi. Alembic owner rol modeli geçti. Canlı credential provenance bu provanın konusu değildi. |

İki migrator URL’si aynı sürücüyü, rolü, host `127.0.0.1`, port `5432` ve DB `agnobet` değerini içeriyor. Query override ve URL kaçış farkı bulunmadı. URL parser’ı ile SQLAlchemy çözümlemesi ve yeniden serileştirme sonucu bellekte eşleşti. Yerel dosyanın etkinliği, dosya tarihinden bağımsız olarak başarılı TCP oturumuyla doğrulandı. Eski credential bu fazda tekrar denenmedi. Geçmişte hangi işlemin iki kaynağı farklılaştırdığı ve eski değerin bu kümede ne zamana kadar geçerli olduğu kanıtlanamadı. Bu belirsizlik, Faz 4K’nın seçtiği kaynak ile etkin kaynak arasındaki doğrulanmış farkı değiştirmez. [Faz 4J raporu](V1_PHASE_4J_REPORT.md)

## PostgreSQL rol, ACL ve HBA

| Rol | LOGIN | Parola geçerlilik sonu | CONNECT ve public erişimi | Owner ilişkisi |
| --- | --- | --- | --- | --- |
| `agnobet_migrator_v1` | Evet | Sınır yok | CONNECT, USAGE ve üyelikten devralınan CREATE | Owner üyeliği `INHERIT=true`, `SET=true`, `ADMIN=false` |
| `agnobet_owner_v1` | Hayır | Sınır yok | CONNECT ve public sahipliği | `public` ve `detection_signals` sahibi |
| `agnobet_runtime_v1` | Evet | Sınır yok | CONNECT ve USAGE, schema CREATE ve Alembic revision UPDATE reddediliyor | Owner üyeliği yok |

Üç rolde superuser, CREATEROLE, CREATEDB, REPLICATION ve BYPASSRLS kapalı. `pg_hba_file_rules` parse hatası 0. Container’ın kendi socket ve loopback’i için mevcut kurallar, Windows üzerinden yayımlanan TCP portundan gelen bağlantıdan ayrılıyor. Başarılı denemede sunucu TCP peer’ı container loopback dışında gördü ve eşleşen host kuralı SCRAM-SHA-256 idi. Sunucu SSL ayarı kapalı, denemede TLS kullanılmadı. SCRAM parola doğrulamasını sağlar. Bu yerel test TLS kapsamını doğrulamaz. [PostgreSQL 17 rol görünümü](https://www.postgresql.org/docs/17/view-pg-roles.html) · [HBA görünümü](https://www.postgresql.org/docs/17/view-pg-hba-file-rules.html) · [Parola doğrulaması](https://www.postgresql.org/docs/17/auth-password.html)

## Sonuç ve onay kapısı

17:58:50 +03:00’daki Faz 4K hatası, sunucudan gelen `InvalidPasswordError / 28P01` ile kayda geçti. Faz 4K-R’de 18:10:56 +03:00’da yalnız korumalı profille açılan tek yeni bağlantıda `session_user = current_user = agnobet_migrator_v1`, PostgreSQL 17.6, `transaction_read_only = on` ve Alembic `0011` doğrulandı. Owner rolüne geçiş yetkisi katalogdan kontrol edildi. Oturumda rol değiştirilmedi. Yeni izole deney yerine Faz 4J ve 4K’daki mevcut rol seçimi kanıtı kullanıldı.

Faz 4K’nın `MIGRATION_ALLOWED = FALSE` kararı duruyor. Önce operatörün onayıyla bakım yürütücüsünün korumalı profili seçmesi sağlanır. Ardından bağlantı, yazar/lock, yedek ve restore kapıları güncel bakım penceresinde sıfırdan değerlendirilir. Bu fazda canlı PostgreSQL veya Redis değişikliği ve profil düzenlemesi yapılmadı. [Düzeltme planı](V1_POSTGRES_MIGRATOR_REMEDIATION_PLAN.md) · [Canlı bakım kılavuzu](V1_POSTGRES_LIVE_MAINTENANCE_RUNBOOK.md)

**Phase 4G BLOCKED · Resmî yerel v1.0 NO-GO · Phase 5C BLOCKED · Production NO-GO.**
