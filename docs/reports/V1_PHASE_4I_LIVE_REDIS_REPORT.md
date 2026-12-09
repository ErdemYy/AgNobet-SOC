# AğNöbet v1.0 — Faz 4I canlı yerel Redis bakımı

30 Kasım 2026 · **V1 PHASE 4I LIVE REDIS 8.4.8 MAINTENANCE ACCEPTED**

Kullanıcı, yalnız `desktop-linux` bağlamındaki `agnobet` projesinin `redis` servisi için kontrollü duruş, şifreli soğuk yedek, ayrı restore, 8.4.8 kesimi, doğrulama ve gerekirse doğrulanmış yedekten rollback’e açıkça izin verdi. Canlı PostgreSQL için kapsam salt okunur karşılaştırmaydı. [Uygulama sözleşmesi](V1_REDIS_LIVE_MAINTENANCE_RUNBOOK.md)

## Başlangıç güvenlik kapısı ve tahliye

| Alan | Doğrulanan |
| --- | --- |
| Repo | `main`, HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`, index boş |
| Kaynak | `agnobet-redis-1`, ID `4baae42217c76eb96340dc0f3beb5dc016b7d22f9a059832d0b6fc497504586e`, Redis 8.2.11, Linux amd64 |
| Kaynak OCI | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` |
| R9C | Data `agnobet_redis-data`; credential `agnobet-redis-secure-credentials-r9c-d7154360753a` ve sürümlü Redis config salt okunur |
| Ağ | `agnobet_default`, yalnız `127.0.0.1:6380` → 6379 |
| İş yolları | Projeye ait çalışan API/producer/worker, eşleşen zamanlanmış görev veya başlangıç girişi gözlenmedi. Başlatıcı mutex’i pencere boyunca tutuldu. |
| Baseline | İki ardışık son ölçümde 16 DB boş, gözlemci hariç istemci 0. Ana stream ve iki DLQ yok. Group/PEL yok. API ve BFF ön smoke HTTP 200. |
| PostgreSQL | 17.6, `0011`, aynı container, imaj ve volume. Beş tablo `REPEATABLE READ READ ONLY` içinde sayım ve SHA-256 ile kaydedildi. |

Duruş kapısı 10:16:20 +03:00’da geçti. Kaynak Redis SIGTERM ile 10:16:21’de exit 0 verdi. Duruş kayıtlarında AOF fsync ve son RDB gözlendi. Docker için `--timeout -1` ile SIGKILL’e otomatik geçiş kapalıydı. [Docker stop davranışı](https://docs.docker.com/reference/cli/docker/container/stop/)

## Şifreli soğuk yedek ve ayrı restore

İlk denetleyici geçerli AOF `endoffset` alanını kabul etmedi. Kesim kapalı kaldı. Devam doğrulamasındaki dosya yolu hatası düzeltildi. Kaynak duruyorken aynı üyeler ve hash’ler tekrar doğrulandı. Hem 8.2.11 hem 8.4.8 yerleşik AOF/RDB denetleyicileri geçti. PostgreSQL baseline’ı ve korunmuş R9C ACL referansı yeniden karşılaştırıldı. [Kesim kanıt matrisi](V1_REDIS_848_CUTOVER_EVIDENCE.md)

Yedek `pre-upgrade.redis.agb`, AES-256-GCM. SHA-256 `b8f2af8f21133fb1b685f84980e46ee03d871565a09bce9f3cbb806eed77ebe5`. Anahtar ayrı Windows DPAPI CurrentUser korumasında. Şifreli dosya yeniden açılarak manifest ve dört üye doğrulandı. Dosya ve hash manifesti salt okunur işaretlendi. Credential, verifier ve ham payload rapora alınmadı.

| Restore | Sonuç |
| --- | --- |
| Ayrı 8.2.11 RDB-only | PASS · `agnobet-redis-4i-20261130-rdb`, iki açılış, boş baseline ve R9C eşliği |
| Ayrı 8.2.11 AOF açık rollback | PASS · `agnobet-redis-4i-20261130-rollback`, geçiş öncesi RDB’den türetilen multipart AOF, iki açılış |
| Ayrı 8.4.8 aday | PASS · `agnobet-redis-4i-20261130-candidate`, soğuk arşiv AOF/RDB kopyası, iki açılış |

`CUTOVER_ALLOWED = TRUE` 10:19:38’de tüm kapılar geçtikten sonra kaydedildi. Rollback hazır tutuldu. Canlı rollback gerekmemiştir.

## Canlı kesim ve ikinci başlangıç

Yalnız Redis servisi, mevcut Redis-only Compose ile yeni aday volume’e alındı. Son container `995589615ab2a7ed5559db1ccc6e87db8c3e7f63e0735486ab284800dd69f7e5`, Redis **8.4.8**, `healthy`. İmaj `redis@sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63`, Linux amd64. İlk açılış 10:19:47’de, ikinci açılış 10:19:57’de doğrulandı. AOF yükleme, loopback, named API/worker TCP auth, health/rol sınırları, default OFF ve sıfır verifier doğrulandı. Credential/config mount’ları ve ACL/health dosya içeriği eşleşti.

Canlı 16 DB, stream, DLQ, cursor ve PEL baseline’ı her iki başlangıçta eşleşti. Canlı canary ve replay/idempotency **NOT TESTED — EMPTY LIVE STREAM**. Sentetik canary kanıtı Faz 4H kapsamındadır. Başlangıçta çalışan üretici veya worker olmadığı için yeni yazıcı açılmadı. Geçici API ve BFF readiness probları son durumda **HTTP 200** verdi ve kapatıldı.

PostgreSQL 17.6 / `0011` kaldı. Gözlem, tespit, vaka ve vaka üyeliği sayıları 0, audit sayısı 10. Beş tablonun önce/sonra imzaları aynı. PostgreSQL container/imaj/volume ve başlama zamanı aynı kaldı. 16 diğer container metadata’sı karşılaştırmada eşleşti. Eski Redis data volume’ü ayrı ve durmuş kaynak olarak korundu, soğuk arşiv hash’i aynı kaldı. Restore container’ları ve özel test ağı kaldırıldı. Doğrulanmış restore volume’leri korundu. Başlatıcının yalnız Redis’e ait yerel profili yeni image/volume’e bağlandı. API/worker runtime profilinin hash’i ve repo kaynakları aynı.

## Koruma ve açık riskler

RC2 ZIP SHA-256 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`, checksum, 951 üye ve sekiz model korunuyor. Git HEAD aynı, index boş. Tam regresyon önceki doğrulanmış ZIP kanıtına bağlıdır. Faz 4I yalnız hedefli canlı kontrolleri yürüttü.

Canlı stream dolduğunda gerçek replay/idempotency henüz ölçülmeli. `appendfsync everysec` için fiziksel güç kaybı riski açık. Bağımsız Windows kabulü ortam bekliyor. PostgreSQL `0012` ayrı onay bekliyor. **Resmî v1.0 NO-GO · Phase 5C BLOCKED · Production NO-GO.**
