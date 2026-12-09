# AğNöbet — Redis yedek, restore ve bakım kabul matrisi

30 Kasım 2026 · Kaynak 8.2.11 R9C · Hedef 8.4.8 Linux amd64

**İzole teknik hazırlık PASS. Canlı bakım kabulü onay bekliyor.**

## Bakım öncesi 4H kanıtı

| Kontrol | Durum | Kanıt |
| --- | --- | --- |
| Canlı Redis kimliği, R9C ve boş başlangıç örneği | PASS | `live-readonly.json`. Gözlemci dışında istemci yok, 16 DB boş, ana stream ve iki DLQ yok. Gözlemci `XRANGE` iznine sahip değil. |
| 8.4.8 imaj platformu ve binary | PASS | Sabit digest yerel OCI referansıyla ve Linux amd64 ile eşleşti. Ağsız geçici container binary 8.4.8 bildirdi. |
| Var olan R9C arşivi | PASS | `historical-backup-proof.json`. SHA-256 `d6bece95b7f7ab139f2813b0a610e8c934853a79ec57c00b47af134c962098f2`. Manifest, base, incremental ve dump ayrı hash’lendi. 8.2.11 ve 8.4.8 parser kontrolleri geçti. Eski boş snapshot yeni bakım yedeği olarak kullanılamaz. |
| Dolu sentetik 8.2.11 AOF → 8.4.8 | PASS | `redis-upgrade.json`. Beş ID ve payload, TTL, iki group cursor, entries-read, lag ve PEL eşleşti. 8.4.8 restart sonrasında altıncı kayıt korundu. |
| Tahliye, kontrollü duruş ve canary | PASS | `cold-stop-rollback-ready.json`. Birer API/worker bağlantısı algılandı ve kapatıldı. 8.2.11 normal duruşta güncel RDB üretti. Ayrı 8.4.8 hedefinde canary iki grupta teslim/ACK edildi, önceki PEL korundu ve ikinci restart eşleşti. |
| 8.2.11 ayrı rollback | PASS | Geçiş öncesi RDB ayrı 8.2.11 RDB-only volume’ünde eşleşti. Başka bir rollback volume’ünde aynı RDB’den oluşturulan multipart AOF, R9C ve AOF açık 8.2.11’de iki başlangıçta eşleşti. Eski snapshot yeni `6-0` kaydını içermedi. |
| PostgreSQL ve idempotency | PASS · sentetik | `redis-upgrade.json`. 1.331 kopya ve sıfır yeni gözlem/tespit/vaka üyeliği. Beş PostgreSQL tablo imzası değişmedi. İki grupta pending/lag ve dead-letter sıfır. |
| Fail-closed negatifler | PASS · sentetik | Eksik/değişmiş payload, PostgreSQL karşılığı olmayan ACK ve consumer/PEL farkı ayrı engeller verdi. |
| Hedefli doğrulama | PASS | `targeted.log`. 28 test. Release/preflight ve Redis yetki/operatör korumaları. |
| Güncel canlı backup, restore, kesim, canary ve restart | ONAY BEKLİYOR | Yeni bakım penceresinde ayrı kapsam. |

Dolu fixture’da ilk ve son ID `1-0` / `5-0`. Her iki grupta cursor `4-0`, entries-read 4, lag 1. İki pending ID `2-0` ve `4-0`. Sahip beta, teslim sayıları 3 ve 1. Canary `6-0` ve bekleyen teslim `5-0` iki grupta ACK edildi. Başlangıç PEL’si korundu, lag sıfıra indi.

## Canlı bakım sonrası A–J

Bu satırların tamamı Faz 4H sonunda **ONAY BEKLİYOR**. Bakım penceresinde her satıra zaman, operatör, gözlem ve kanıt eklenir. Kritik retlerde işlem durur. [Canlı bakım prosedürü](V1_REDIS_LIVE_MAINTENANCE_RUNBOOK.md)

| Kapı | Beklenen | Kanıt |
| --- | --- | --- |
| A · Sürüm | 8.4.8, sabit OCI digest’i, Linux amd64, onaylı container/volume | Docker metadata ve binary sürümü |
| B · Güvenlik | Default OFF ve verifier sıfır. API/worker/health sınırları, loopback ve salt okunur R9C mount’ları | ACL dry-run/rol smoke, config ve mount özeti |
| C · Stream | Tip, expiry, tüm ID/payload hash’leri ve DLQ eşliği | Duruştan önce ve restore sonrası envanter |
| D · Group ve PEL | Cursor, entries-read, lag, pending ID/sahip/teslim ve consumer karşılaştırması | ID bazında karşılaştırma kaydı ve açıklanan zaman farkları |
| E · PostgreSQL | Gözlem/tespit/vaka/üyelik/audit ve persister ACK karşılıkları eşleşir | Salt okunur satır imzaları ve receipt mutabakatı |
| F · Readiness | Redis health, mevcut API/BFF readiness ve kademeli worker smoke | Durumlar, log özeti ve onaylı yazıcı planı |
| G · İdempotency | Onaylı canary/replay çift kalıcı kayıt üretmez | Gerçek veri varsa sınırlı test veya ilk izinli normal akış, audit ve satır imzaları |
| H · Rollback | Geçiş öncesi değişmez yedek ve ayrı R9C 8.2.11 restore hazır | Arşiv hash’i, üyeler, AOF açık rollback ve ikinci başlangıç |
| I · Kalıcılık | Kontrollü ikinci 8.4.8 başlangıcından sonra stream/cursor/PEL aynı | Aday restart öncesi ve sonrası envanter |
| J · Audit | Onay, operatör, süre, varsayımlar, kapı sonuçları ve nihai karar kayıtlı | Bakım günlüğü ve redakte kanıt listesi |

Kritik koşullar tamamlandığında canlı kabul kararı `LIVE REDIS MAINTENANCE ACCEPTED` yazılabilir. Boş canlı queue nedeniyle ölçülemeyen canary sonucu ayrı kanıtla doğrulanana kadar açık kalır.
