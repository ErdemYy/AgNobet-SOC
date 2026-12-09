# AğNöbet v1.0 — Yerel bakım onay planı

29 Kasım 2026 · Yalnız yerel AğNöbet profili · Redis ve PostgreSQL için ayrı kullanıcı onayları gerekir.

Aday kaynak `Agnobet-1.0.0-rc.2-rc-review.zip`, SHA-256 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`. Servis etkisini ayrı gözleyebilmek için iki ayrı bakım penceresi önerilir. Her pencere ayrı envanter, yedek, karar ve gözlem kaydı üretir.

## Kaynak kimlikleri

| Bileşen | Kaynak container ve volume | Kaynak ve hedef |
| --- | --- | --- |
| Redis | `agnobet-redis-1`, ID `4baae42217c76`, data `agnobet_redis-data`, salt okunur credential `agnobet-redis-secure-credentials-r9c-d7154360753a` | 8.2.11 `sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` → 8.4.8 `redis@sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63`, Linux amd64 |
| PostgreSQL | `agnobet-postgres-1`, ID `9456873de9de`, `agnobet_postgres-data` | PostgreSQL 17.6 `postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`, Alembic `0011` → `0012` |

Tam container kimlikleri, imajlar, mount’lar ve başlangıç zamanları `%LOCALAPPDATA%/AgNobet/v1-phase4e-20261129/services-start.txt` içinde kayıtlı. Bakım başlamadan önce kimlikleri ve sağlığı yeniden okuyun. Fark veya açıklanamayan bir yazıcı varsa durun.

## B · Redis 8.4.8

**Durum · İzole hazırlık PASS · Canlı geçiş için ayrı kullanıcı onayı bekleniyor.**

1. **Yazıcı envanteri ve tahliye.** Uygulama, üreticiler, persister/detector süreçleri, yeniden başlatma mekanizmaları ve zamanlanmış işleri listeleyin. Yetkili gözlem oturumuyla client rolü, consumer üyeliği, PEL sahipliği ve lag değerlerini alın. Yeni alımı durdurun, tamamlanabilir işleri bitirin ve uygulama yazıcılarını kapalı tutun. Açık yazıcı bağlantıları veya açıklanamayan PEL değişimi sürerse durun. Mevcut PEL’yi kanıt olarak koruyun.
2. **Checkpoint ve değişmez yedek.** Yetkili bakım erişiminden AOF rewrite tamamlanana ve yazma durumu sağlıklı olana kadar bekleyin. RDB snapshot tamamlanınca Redis’i planlı kapatın. Multipart manifest, manifestte referans verilen tüm base/incremental parçalar ve `dump.rdb` için dosya bazında boyut ve SHA-256 çıkarın. Eksik veya fazladan parça, bozuk hash ya da izin farkında durun. Kaynak data volume’ünü ve erişim kontrollü, şifreli yedeği salt okunur saklama politikasına alın. ACL ve health materyali mevcut korunan credential volume’ünde ayrı kalır. Yedek ve kanıt kayıtlarına sır veya verifier yazmayın.
3. **Ayrı restore ve doğrulama.** Yedek kopyasını yeni data volume’ünde sabit 8.4.8 ile açın. Redis-only Compose, loopback, salt okunur config/credential mount, `default off` ve boş default verifier listesi doğrulansın. API stream okuma ve yazma reddini, worker izinli komutları ve kapsam dışı reddi, health PING ve diğer komutların reddini sınayın. Aynı güvenlik kontrolünü yeniden başlatma sonrasında tekrarlayın.
4. **Veri mutabakatı ve kesim.** Stream ID ve payload SHA-256, TTL, iki grubun cursor/entries-read/lag/PEL bilgileri, consumer ve teslim sayıları, DLQ ve PostgreSQL’de kalıcı gözlem/ACK karşılıklarını kıyaslayın. İzole restore ve yeniden başlatmanın ardından onaylı yerel hedefi seçin. Health olumlu olsa bile hash, ACK, cursor, PEL, kullanıcı veya komut kapsamı farkında durun.
5. **Kontrollü açılış.** Hedef ve bağlantı ayarları doğrulandığında sınırlı canary ile yazma, worker teslimi/ACK ve PostgreSQL kalıcılığını kontrol edin. Sonra üreticileri kademeli açın. İki grup ve DLQ izlenir. Onaylı bakım penceresinin dışına taşan bir değişiklik için operatör kararı alın.

**Rollback.** 8.2.11’i yalnız geçiş öncesi değişmez yedekten ayrı restore hedefinde başlatın. 8.4.8’in yazdığı volume’ü koruyun. Eski snapshot’ın hash, rol ve veri mutabakatı geçmezse rollback `BLOCKED`. Geçiş sonrası yazı varsa önce kaynak/stream/PEL ve PostgreSQL ACK kayıtlarını uzlaştırın. Eksik payload, ileri cursor, açıklanamayan işlem veya uyuşmazlıkta otomatik replay kapalı kalır. Sağlıklı hedef ve belgelenmiş uzlaştırma sonrasında işçileri kontrollü açın.

**Faz 4E kanıtı.** İzole 8.2.11’de birer named API/worker bağlantısı görüldü. İkisi kapatıldığında yazıcı envanteri boşaldı. Rewrite ve RDB sonrası manifest, tüm parçalar ve dump hash’lendi. Ayrı 8.4.8 data volume’ü, salt okunur credential mount, restart sonrası stream/PEL ve kontrollü canary teslimi/ACK geçti. R9C’de gerçek eski değerin reddi ilk iptal sırasında kaydedildi. Faz 4E’de izole hedefte `default off`, boş verifier listesi, aktif default bağlantısı bulunmadığı ve rastgele default denemesinin reddi doğrulandı. Tarihsel değer bu fazda tekrar kullanılmadı. [R9C iptal kanıtı](PHASE_5C_R9C_REPORT.md#8-eski-parola-reddi) · [Kurtarma](../runbooks/V1_LOCAL_RECOVERY.md)

## C · PostgreSQL 0012

**Durum · İzole hazırlık PASS · Canlı migration için ayrı kullanıcı onayı bekleniyor.**

1. **Envanter.** Kaynak container/volume, 17.6 ve `0011` durumunu doğrulayın. API ve worker süreçleri, operatör oturumları, bakım/cron görevleri, açık transaction ve kilitleri envantere alın. `pg_stat_activity` ile backend, transaction ve yazıcı sinyallerini kontrol edin. Yazıcıları durdurun, pool ve yeniden başlatma mekanizmalarını tahliye edin. Açıklanamayan aktif transaction veya kilit varsa durun.
2. **Yedek ve ayrı restore.** Durdurulmuş yazıcılar altında 40 tablo adet ve satır özetlerini, revizyonu ve FK durumunu kaydedin. `pg_dump --format=custom --no-owner --no-acl` yedeğini şifreleyin, arşiv hash’ini ve erişim kontrollü bağımsız anahtar yolunu doğrulayın. Beklenen owner/grant ve rol eşlemesini ayrıca kaydedin. Ayrı 17.6 rollback volume’ünde `pg_restore --exit-on-error --single-transaction` tamamlanmalı. `0011`, 40 tablo, rol erişimleri ve imzalar eşleşmelidir.
3. **Migration ve doğrulama.** Onaylı hedefte `0011` ile başlayın, `0012` migration’ını uygulayın. Hata, indeks çakışması, doğrulanmamış FK veya satır farkında durun, revizyon ve transaction sonucunu kaydedin. `ix_detection_signals_event_ids` GIN indeksini, üyelik sorgusunda uygun planı ve yetkili API/BFF, Incident ve Orbital sorgularını sınayın. Yeniden başlatınca tekrar doğrulayın.
4. **Yeniden açılış ve rollback.** Canlı yazıları ancak şema, hash, erişim ve okuma smoke testleri geçtikten sonra sınırlı canary ile açın. Geri dönüşte önce yazıları durdurun ve ayrı `0011` restore hedefini doğrulayın. Yeni yazı varsa değişen satırlar ve audit ile Redis teslim/ACK kayıtlarını uzlaştırın. Uzlaştırma veya restore doğrulaması eksikse hizmet yazmaya kapalı kalır.

**Faz 4E kanıtı.** Ayrı izole PostgreSQL’de okuma oturumu ve transaction içindeki yazıcı ayrıştırıldı. İki istemci kapatılınca envanter boşaldı. Paketli prova `0011` yedeği/restore, kontrollü migration hatası, `0012`, 40 tablo, FK, GIN, API ve yeniden başlatma kontrolünü tamamladı. Ayrı 0011 restore’unda tablo imzaları eşleşti. 0012’de doğrulanmamış FK sayısı sıfırdı ve yetkili API 1.330 Orbital gözlemi döndürdü. [Kurtarma](../runbooks/V1_LOCAL_RECOVERY.md#postgresql-0012)

Hosted/production PKI, KMS, off-host yedek, PITR, HA ve fiziksel güç kaybı bu yerel hazırlık kabulünün dışında kalan yayın kapılarıdır. **Phase 5C BLOCKED. Production NO-GO.** [Faz 4E raporu](V1_PHASE_4E_REPORT.md)
