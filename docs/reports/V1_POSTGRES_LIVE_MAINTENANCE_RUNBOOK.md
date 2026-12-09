# AğNöbet v1.0 — Canlı PostgreSQL 0012 bakım kılavuzu

30 Kasım 2026 · Yerel Windows ve Docker Desktop · Uygulama ayrı kullanıcı onayına bağlıdır.

Bu prosedür `desktop-linux` bağlamındaki `agnobet` projesinin `postgres` servisini, PostgreSQL 17.6 üzerinde Alembic `0011` → `0012` için kapsar. Faz 4J yetkisi envanter, sentetik prova ve belgelemedir. Operatör canlı bakım penceresini, kaynak kimliğini, yazıcı tahliyesini, güncel şifreli yedek ve ayrı restore işlemlerini, migration ve PostgreSQL doğrulama restart’ını açıkça onaylatır. Geri dönüş hedefinin bağlantılara alınması gerektiğinde sonucu ve yönlendirmeyi ayrıca karara bağlar. [Yerel bakım onay planı](V1_LOCAL_MAINTENANCE_APPROVAL_PLAN.md)

## 1. Kimlik ve açılış kapısı

- `main`, HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`, boş index ve temiz izlenen ağaç. RC2 ZIP SHA-256 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`. Migration SHA-256 `8ae06a68fcfa72edc566eff7877fbf83b5513b1c544ccf2f46874ca7030e9b8f`. `alembic history` ve `heads` ile tek hedefi ve `0011` üst revizyonunu doğrulayın.
- `agnobet-postgres-1`, `9456873de9dec87607a8f82315a1961fa10e0f691c38a55696d1e0e0e493db65`, `postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`, Linux amd64, `agnobet_postgres-data` → `/var/lib/postgresql/data`, `agnobet_default`, `127.0.0.1:5432`, `healthy`. Mevcut mount’ı, başlangıç zamanını, `unless-stopped` ve yeniden başlatma sayacını kaydedin. Değişiklik varsa kaynağı yeniden inceleyip açık onaya ekleyin.
- PostgreSQL server, `pg_dump` ve `pg_restore` 17.6. `public.alembic_version` tek `0011` satırı verir. `catalog.sql` ile canlı şemayı temiz `0011` kataloğuna karşı doğrulayın. `permissions.sql` ile owner, tablo/sütun/fonksiyon/sequence yetkileri, varsayılan yetkiler ve rol üyeliklerini kontrol edin. Prova dosyaları `%LOCALAPPDATA%/AgNobet/v1-phase4j-20261130` dizininde. Kimlik bilgilerini, sorgu metnini ve satırları kanıt kayıtlarına almayın.
- Redis 8.4.8 için Faz 4I gözlemci hesabıyla health, R9C, adlandırılmış roller, AOF, stream/DLQ, cursor, pending ve producer/consumer sinyallerini kaydedin. Redis izinleri, credential volume ve config aynı kapsamda kalmalıdır. [Kesim kanıtı](V1_REDIS_848_CUTOVER_EVIDENCE.md)
- Windows arşiv biriminde ve Docker Desktop veri diskinin Windows backing biriminde yer kontrolü yapın. Sonra container içinden `df -Pk /var/lib/postgresql/data` değerini kontrol edin. Faz 4J için seçilen yerel alt sınırlar arşiv biriminde `max(1 GiB, 4 × DB boyutu)`, Docker veri biriminde `max(2 GiB, 4 × DB boyutu + 2 × detection_signals boyutu)` kullanılabilir alandır. Aynı fiziksel birimde ihtiyaçları toplayın. Bu paylar iki kopya, WAL/indeks alanı ve çalışma payı içindir. Yaklaşan VHDX sınırı, yetersiz RAM ya da 255 MiB sınırını aşan dump ayrıca durdurur. [Yedek kabulü](V1_POSTGRES_BACKUP_RESTORE_ACCEPTANCE.md)

## 2. Bağlantı ve yazıcı tahliyesi

1. Başlamadan önce API, Next/BFF, sensör/ingest üreticileri, persister, detector, correlator, ML ve yönetim CLI’larını, varsa harici okuyucu ve yazıcıları kaydedin. `Get-CimInstance Win32_Process`, `Get-NetTCPConnection` (3000, 8000, 5432, 6380), `Get-ScheduledTask`, `Win32_StartupCommand`, `Win32_Service` ve ilgili Compose etiketlerinden kimlikleri doğrulayın. Aynı PostgreSQL runtime rolü birden fazla bileşen tarafından kullanılabilir. PID ve iş tanımı envanterine göre eşleştirin.
2. Açılış/yeniden başlatma mekanizmalarını kullanıcı onayıyla geçici olarak engelleyin ve eski ayarlarını kaydedin. Başlatıcının kullandığı `Local\AgNobet.DesktopLauncher` mutex’ini bakımın tamamı boyunca tek operatör sürecinde tutun. Önceden kuyruğa alınmış başlatıcılar varsa PID’lerini doğrulayın ve kapatın. Servis/iş yetkilerinde değişiklik gerekiyorsa onay kapsamını kontrol edin. Faz 4J’de görülen `unless-stopped` yalnız Docker servis davranışıdır. Bu aşamada PostgreSQL ve Redis çalışır kalır. [Masaüstü başlatıcısı](../../scripts/desktop-launcher/README.md)
3. Yeni kullanıcı ve sensör alımını durdurun. Zamanlanmış CLI, analiz ve tekrar oynatma işlerini engelleyin. Mevcut Redis gruplarının tamamlanabilir teslimlerini kayıpsız bitirin, lag/PEL ve DLQ’yu kaydedin ve ACK’lerin PostgreSQL karşılıklarını kontrol edin. Yeni yazıcılar kapalıyken worker’ları mevcut işlerini bitirdikten sonra kontrollü kapatın. Kullanıcıya bakım başlangıcını bildirin, aktif oturum sayısını salt okunur ölçün, API/BFF süreçlerini sahiplik kontrolüyle kontrollü kapatın. Oturum satırı silme veya zorunlu iptal ayrı kullanıcı etkisidir.
4. `activity.sql` ile her bağlantının transaction, XID, bekleme ve 60 saniye üzeri sorgu durumunu örnekleyin. `pg_locks` üzerinden tablo kilitlerini, bekleyenleri ve `pg_blocking_pids` ile bloklayanları sınıflandırın. Prepared transaction’ları da kontrol edin. Sayaçları iki ayrı örnekte, en az 5 saniye arayla alın. Kapı için gözlemci hariç sıfır uygulama backend’i, açık transaction, XID, prepared transaction, bekleyen ve bakım hedefiyle çakışan kilit gerekir. Diğer DB’ye bağlı beklenmedik istemciyi de açıklayın. Kalıcı backend’i otomatik sonlandırmayın.
5. PostgreSQL tablo özetlerini, sequence değerlerini, DML sayaçlarını, yetkileri ve Redis mutation sayaçlarını ayrı zamanlarda karşılaştırın. Geçici istatistik gecikmesi için sayaçları yeni gözlem bağlantılarından okuyun. İmzalar, ACL, Redis cursor/PEL ve yazıcı envanteri birlikte eşleşmelidir. Gözlemciyi ve açık snapshot bağlantısını migration öncesinde kapatın. Bakım boyunca migration owner erişimini koruyun. API ve worker pool’ları kapalı kalır.

## 3. Güncel yedek, ayrı restore ve migration

1. Yazıcılar kapalıyken `REPEATABLE READ READ ONLY` baseline kaydedin ve 17.6 araçlarıyla aynı veri aralığında custom dump alın. Tercihen `pg_export_snapshot()` ile baseline snapshot’ını aynı açık transaction’dan dışa aktarın ve `pg_dump --snapshot=<snapshot>` tamamlanana kadar bağlantıyı açık tutun. Her iki işlem de aynı veritabanına bağlanmalıdır. Sequence değerlerini tahliye sonrası ayrıca karşılaştırın. Şifreli dosya, iç ve dış manifestler ve ayrı DPAPI anahtarı tekrar okunarak doğrulanır. [PostgreSQL 17 pg_dump](https://www.postgresql.org/docs/17/app-pgdump.html) · [Yedek kabulü](V1_POSTGRES_BACKUP_RESTORE_ACCEPTANCE.md)
2. Ayrı boş 17.6 hedefini yeni Compose adı, yeni ağ, yeni volume ve dinamik loopback portuyla açın. Kaynak volume mount’ı ve canlı Redis bağlantısı yasaktır. `pg_restore --role=agnobet_owner_v1 --exit-on-error --single-transaction --no-owner --no-acl` uygulayın. Planlanan sahiplik/ACL eşlemesini ayrı uygulayın ve test edin. Revizyon, 40 tablonun varlığı ve imzaları, PK/FK, indeks, sequence ve ACL eşliği geçmelidir. Hedef restart ve kimlik doğrulamasından sonra yazıcı erişiminden korunsun. [PostgreSQL 17 pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html)
3. Restore kanıtından sonra son kez container, image, volume, migration hash, `0011`, drift, disk, Redis ve tahliye kapılarını çalıştırın. Operatör her kontrolü zaman damgasıyla imzalasın. Tek migration süreci ile, repo kökünden, process’e özel onaylı migration URL’si üzerinden çalıştırılacak komut aşağıdadır. URL, `agnobet_migrator_v1` kimliğine, beklenen yerel porta ve veritabanına sabitlenir. Dotenv override’ının uygulama runtime URL’sine kaymadığı doğrulanır. SSL ve diğer profil ayarları onaylı yerel sözleşmeden okunur. Kimlik bilgileri terminale, loga veya komut argümanına yazılmaz.

   ```powershell
   .venv/Scripts/python.exe -m alembic -c apps/api/alembic.ini -x role=agnobet_owner_v1 upgrade 0012
   ```

4. Ayrı salt okunur gözlemci ile Alembic backend ve kilitleri izleyin. Pencere bitiyor, engelleyici transaction beliriyor veya beklenmedik lock görülüyorsa yeni girişleri kapalı tutun. Operatör yalnız kimliği doğrulanmış kendi migration PID’sine iptal kararı verebilir. Çıkış kodu, transaction ve revizyon gözlenmeden ikinci komut çalıştırmayın.
5. Önce uygulamalar kapalıyken revizyon ve izin verilen tek katalog farkını doğrulayın. Ardından yalnız doğrulanmış PostgreSQL container’ı için onaylı kontrollü restart yapın. Aynı volume/imaj, yeni başlangıç zamanı ve health ile birlikte bütün SQL kontrollerini tekrarlayın. Redis ayrı kalır. API/BFF’yi loopback üzerinde sınırlı smoke için açın. Oturum kurma ve API erişimi audit ve session satırı oluşturabilir. Bu beklenen farklar, önceki değişmez baseline eşliğinden **sonra** onaylı smoke kimliği ve zamanıyla ilişkilendirilir. Dış alım ve worker kapalı kalır.
6. Tüm koruma kontrolleri geçince worker’ları ve üreticileri başlangıç durumuna uygun sırayla açın. Grup cursor/PEL, kalıcı gözlem/ACK, DLQ ve health’i izleyin. Faz 4J’de başlangıçta worker/producer yoktu. Güncel başlangıç envanteri boşsa kendiliğinden işçi başlatmayın. Sonuç, evidence manifest ve yeniden açma kararını kaydedin.

## 4. Fail-closed ve geri dönüş

Her P0’da yeni veri alımını ve yazıcıları kapalı tutun. Beklenmeyen context/container/image/volume, `0011` dışı revizyon, migration hash farkı, şema drift, beklenmeyen erişim, açık transaction veya kilit, yetersiz disk, tutarsız yedek, SHA-256/AEAD/manifest farkı, ayrı restore hatası, FK/imza hatası, eksik/geçersiz GIN, API veya Redis readiness hatası ve doğrulanmış geri dönüş yolunun bulunamaması ilerlemeyi engeller.

- Alembic hata verirse commit durumu, açık transaction, `alembic_version`, indeks ve tablo/ACL durumunu ayrı read-only bağlantıdan okuyun. `0011` tam eşleşirse mevcut kaynak korunur. Aynı hatayı yeni bir izole kopyada değerlendirin ve gerekirse yeni bakım kararı kaydedin.
- Durum belirsizse kaynak volume’ü ve gözlem kanıtını koruyun. Doğrulanmış ön `0011` arşivini, ayrı boş 17.6 volume’ünde tekrar açın. Revizyon, sahiplik, rol erişimi, sequence, FK, tüm tablo imzaları ve restart sonrası readiness geçmeden uygulama bağlantılarını yönlendirmeyin.
- `0012` sonrasında yeni yazı, ACK, cursor/PEL değişimi veya yeni oturum/audit farkı varsa eski snapshot’a doğrudan dönmeyin. Üretici yükleri, Redis stream/PEL ve PostgreSQL kalıcılığı arasında kayıt düzeyinde mutabakat çıkarın. Açıklanamayan fark, eksik payload veya karşılıksız ACK operatör incelemesi gerektirir. Otomatik yıkıcı restore, volume değiştirme veya cursor atlatma uygulanmaz. [Yerel kurtarma](../runbooks/V1_LOCAL_RECOVERY.md)

## 5. Gelecekteki canlı kabul

| Kapı | Geçme ölçütü |
| --- | --- |
| Kimlik ve lifecycle | PostgreSQL 17.6, beklenen imaj ve volume, Alembic `0012`, health ve kontrollü restart sonrası tekrar doğrulama |
| Yapı | Güncel `0011` baseline’ındaki tüm tablolar, geçerli PK/FK, sıfır FK yetimi, beklenen owner/ACL, tek yeni geçerli ve hazır GIN |
| İçerik | Smoke öncesi uygulama tablo imzaları, adetler ve sequence değerleri eş; revizyon satırı beklenen fark |
| Uygulama | Authorized Incident liste/ayrıntı/kanıt, Orbital, Overview/Telemetry ve gözlem UUID filtresi ve başarılı API/BFF readiness |
| Redis | 8.4.8 health, loopback, R9C ve AOF; stream, cursor, PEL, ACK ve DLQ mutabakatı |
| Yazıcılar | Başlangıç envanteriyle uyumlu, kontrollü açılış ve gerekirse onaylı canary, açıklanamayan yazıcı yok |
| Kurtarma | Güncel şifreli `0011` yedeği, doğrulanmış SHA-256 manifestleri, ayrı anahtar ve ayrı restore kanıtı korunmuş |

Bütün satırlar kanıtla geçmeden canlı migration `ACCEPTED` yazılmaz. Phase 4G **BLOCKED**, resmî yerel v1.0 **NO-GO**, Phase 5C **BLOCKED** ve Production **NO-GO** ayrı yayın kararlarıdır.
