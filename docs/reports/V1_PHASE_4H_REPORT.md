# AğNöbet v1.0 — Faz 4H Redis bakım hazırlığı

30 Kasım 2026 · **V1 PHASE 4H READY FOR LIVE REDIS MAINTENANCE APPROVAL**

Canlı bakım için ayrı açık kullanıcı onayı bekleniyor. Bu fazın yetkisi salt okunur envanter, mevcut arşiv doğrulaması, yalıtılmış sentetik prova, hedefli testler ve belgeleme ile sınırlıydı. Canlı Redis için yeni yedek alınmadı ve bakım uygulanmadı.

## Gerçek Redis kaynak envanteri

| Alan | Gözlenen |
| --- | --- |
| Container / proje / servis | `agnobet-redis-1` / `agnobet` / `redis` |
| Container ID | `4baae42217c76eb96340dc0f3beb5dc016b7d22f9a059832d0b6fc497504586e` |
| Image ID / OCI | `sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` / aynı digest ile `redis@` referansı, Linux amd64 |
| Runtime | Redis 8.2.11, R9C, başlangıç 30 Kasım 2026 09:31:50 +03:00. `unless-stopped`, `healthy`. |
| Network ve port | `agnobet_default`, üyeler yalnız yerel Redis ve PostgreSQL, `127.0.0.1:6380` → `6379`. |
| Data / credential / config | `agnobet_redis-data` → `/data`. `agnobet-redis-secure-credentials-r9c-d7154360753a` → `/run/agnobet-redis` salt okunur. Sürümlü config `/etc/redis/agnobet.conf` salt okunur. |
| Kalıcılık | `appendonly yes`, `appendfsync everysec`. Aktif config hash’i sürümlü config ile eşleşti. AOF yazma/rewrite ve RDB son durumları `ok`. Rewrite veya BGSAVE sürmüyordu. |
| Dosya metadata | Manifest (102 bayt), base RDB (89 bayt), boş incremental AOF ve `dump.rdb` (89 bayt) mevcut. Dört dosya `0600`, sahip `999:1000`. Credential dizini `0700`, ACL ve health dosyaları `0600`, aynı sahip. |

Mevcut R9C named gözlemci hesabı kullanıldı. Komut izinleri `ACL DRYRUN` ile kontrol edildi. Default OFF ve verifier sayısı 0. API stream okuyabiliyor, yazma reddediliyor. Worker yalnız izinli stream kapsamına yazabiliyor. Health PING kullanabiliyor, INFO reddediliyor. Gözlemci rewrite yapamıyor. Yazma yetkileri yalnız ACL simülasyonuyla sınandı. Canlı Redis’e akış mutasyonu gönderilmedi.

## Yazıcı, stream ve consumer baseline

09:53:28 +03:00 ölçümünde gözlemci hariç açık istemci 0 ve bloke istemci 0. 09:55:44 host örnekleminde proje imzalarıyla eşleşen API, worker ve producer süreci 0, Redis host portunda kurulu bağlantı 0. Docker ağına bağlı PostgreSQL, Redis istemcisi olarak görünmedi. Bunlar anlık ölçümlerdir. Bakımda zamanlanmış işler ve otomatik yeniden başlatma dahil envanter tekrarlanır.

| Key | Length | İlk/son ID | Group, cursor, entries-read, lag | PEL ve consumer |
| --- | ---: | --- | --- | --- |
| `agnobet:network-events:v1` | 0 | Yok | Stream yok, group yok | Yok |
| `agnobet:network-events:dlq:v1` | 0 | Yok | Stream yok, group yok | Yok |
| `agnobet:detections:dlq:v1` | 0 | Yok | Stream yok, group yok | Yok |

16 Redis DB’sinde toplam key sayısı 0. Pending ID aralığı ve consumer başına pending uygulanamaz. PostgreSQL’e karşılık aranacak canlı gözlem ID’si bulunmadı. Canlı PostgreSQL satırları okunmadı. Gözlemci `XRANGE` iznine sahip değil. Bakım sırasında keyspace değişirse payload ve ID eşliği için mevcut, yetkili named okuma yolu ön koşuldur. Bulgular güncel bakım snapshot’ı yerine geçmez.

## Hedef imaj, backup ve izole sonuçlar

Hedef `redis@sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63`. Yerel OCI referansı Linux amd64 ile eşleşti. Ağsız geçici container’da binary `v=8.4.8`, build `4a461b82230aee57`.

Tarihsel R9C arşivi, onaylı `d6bece95b7f7ab139f2813b0a610e8c934853a79ec57c00b47af134c962098f2` SHA-256 değeriyle eşleşti. Manifest ve iki AOF parçası ile dump’ın önceki hash’leri eşleşti. İki Redis sürümünde ağsız, geçici dosya sisteminde `redis-check-aof` ve `redis-check-rdb` geçti. Tarihsel arşiv boş keyspace’e aittir. Canlı kesim için tahliye sonrası yeni soğuk yedek, dosya hash’leri, ayrı restore ve güncel PostgreSQL karşılaştırması gerekecek. Aktif volume kopyasıyla tutarlılık varsayılmaz.

Dolu sentetik 8.2.11 → 8.4.8 geçişi beş payload ve iki gruptaki cursor/PEL’yi korudu. Ayrı provada birer named API/worker bağlantısı tahliye edildi. 8.2.11 kontrollü duruşta son yazılardan sonra güncel RDB üretti. Aday 8.4.8 ilk ve ikinci başlangıçtan geçti. İki grupta canary teslim/ACK yapıldı ve önceki PEL korundu. Ayrı 8.2.11 RDB restore’u ile aynı geçiş öncesi RDB’den türetilen AOF açık rollback hedefi eşleşti. Rollback hedefi yeniden başlatıldığında eşlik sürdü. Yeni `6-0` kaydı eski snapshot’ta yoktu. Geçiş sonrası yazı halinde operatör uzlaştırması zorunlu.

Sentetik PCAP’ta 19.259 paket, 1.330 gözlem, 16 tespit ve 3 vaka elde edildi. 1.331 tekrar teslim sıfır yeni kalıcı gözlem, tespit veya vaka üyeliği üretti. İki grupta pending/lag ve dead-letter sıfır, beş PostgreSQL tablo imzası aynı. Eksik/değişmiş payload, PostgreSQL karşılığı bulunmayan ACK ve consumer/PEL farkı ayrı engeller verdi. Ayrıca 28 hedefli test geçti. İzole 17.6/`0011` şema probu yerel geliştirme modunda hazır, katı modda `schema_outdated` bildirdi. Canlı API profili bakım öncesi doğrulanmalı. [Yedek ve bakım kabul matrisi](V1_REDIS_BACKUP_RESTORE_ACCEPTANCE.md)

İzole projeler benzersiz isim, etiketli data volume’leri, ayrı sentetik credential volume’ü ve loopback portları kullandı. Sahipliği kontrol edilen geçici kaynaklar temizlendi. Kanıtlar `%LOCALAPPDATA%/AgNobet/v1-phase4h-20261130` dizinindedir. `live-readonly.json`, `host-runtime.json`, `historical-backup-proof.json`, `redis-upgrade.json`, `cold-stop-rollback-ready.json` ve `targeted.log` temel kanıtlardır.

## Koruma ve açık kapılar

Canlı Redis ve PostgreSQL container ID’leri, imajları, başlangıç zamanları, health ve mount metadata’sı önce/sonra eşleşti. PostgreSQL 17.6 imajı aynı kaldı. `0011` son doğrulanan canlı revizyondur. Git HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`, index boş ve izlenen çalışma ağacı temiz. RC2 ZIP SHA-256 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`, checksum ve sekiz model artefaktı doğrulandı.

- **P0 · Canlı Redis geçişi.** Ayrı kullanıcı onayı. Güncel writer/PEL envanteri, yeni arşiv ve ayrı iki restore, kritik eşlik veya rollback farkı yokluğu, canlı canary kapsamı ve A–J kabul.
- **P0 · Diğer yayın kapıları.** PostgreSQL `0012` ayrı onay bekliyor. Bağımsız Windows kabulü ortam bekliyor.
- **P1 · Kalıcılık sınırı.** `appendfsync everysec` ile host/güç kaybında son yazılar kaybolabilir. Fiziksel güç kesintisi, manuel ekran okuyucu ve fiziksel mobil kabulü açık.

Bakım penceresi için operatör, onaylı servis/volume’ler, arşiv yolu, tahliye ve duruş, restore, aday kesimi ve rollback yetkisi ayrı açık onayda belirtilmeli. Beklenmeyen kimlik ve ACL, eksik/bozuk yedek, yükleme hatası, payload/cursor/PEL/ACK/DB farkı veya başarısız canary hâlinde durulur. İşçiler otomatik açılmaz. [Canlı bakım prosedürü](V1_REDIS_LIVE_MAINTENANCE_RUNBOOK.md)

**Faz 4G BLOCKED · Resmî v1.0 NO-GO · Phase 5C BLOCKED · Production NO-GO.**
