# AğNöbet v1.0 Phase 4S — Docker Desktop açılış gözlemi

**V1 DOCKER STARTUP COMPLETED WITH EXTERNAL PROJECT RISK**

4 Aralık 2026, TRT (UTC+3). Docker Desktop tek denemede açıldı ve yerel Linux daemon doğrulandı. **Otomatik başlayan container gözlenmedi.** Envanterdeki 25 container `exited` durumundaydı. Varsayılan `bridge` ağının tam ID’si değişti. Durmuş bir AFET360 container’ının kaydettiği ağ ID’si güncel katalogda bulunmuyor. Bu farkın çalışan bir sisteme etkisi gözlenmedi ve sonraki test kapısı kapalı.

## Açılış ve daemon kimliği

- Phase 4S kullanıcı onayı, olası otomatik başlangıç etkisi dahil tek normal Desktop açılışı ile salt okunur gözlemi kapsadı.
- Başlangıçta Desktop/backend ve `vmmemWSL` süreçleri gözlenmedi, Linux named pipe yoktu ve `docker-desktop` WSL2 dağıtımı `Stopped` idi. Saat 19:09:15.642 TRT’de Windows oturumundan kurulu kullanıcı uygulaması `%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe` normal açılış yöntemiyle bir kez çağrıldı. Son durumda Desktop/backend çalışıyordu, `docker-desktop` WSL2 dağıtımı `Running` idi ve varsayılan ağ metadata’sı değişmişti. Docker Desktop ile WSL açık bırakıldı.
- Yerel context `desktop-linux`, endpoint `npipe:////./pipe/dockerDesktopLinuxEngine`. `DOCKER_HOST` ve `DOCKER_CONTEXT` override’ı saptanmadı. Envanter sorguları doğrudan bu yerel named pipe’a gönderildi. Daemon ID `73b04161-5e7b-49d2-985f-d6407bf87824`, data root `/var/lib/docker`, Engine `29.9.3`, Docker Desktop Linux/WSL2 `6.18.58.1-microsoft-standard-WSL2`, storage `overlayfs`, cgroup `v2 / cgroupfs`. Daemon ID ve data root geçmiş kayıtla eşleşti.
- İlk hazır olma döngüsü CLI şablonundaki yanlış alan adı nedeniyle zaman aşımı bildirdi. İlk açılıştan gelen yerel daemon, düzeltilmiş salt okunur kimlik sorgusuna yanıt verdi. İsteğe bağlı inspect alanları ve etiketsiz volume’ler için sorgu biçimi de düzeltildi. Desktop ikinci kez açılmadı.

## Restart policy ve AFET360

- `no` 10, `unless-stopped` 15. `always` ve `on-failure` yok. Tüm restart sayaçları ve policy retry değerleri 0. Docker olay penceresi açılıştan envanter alımına kadar container olayı döndürmedi. Tüm `StartedAt` değerleri açılış zamanından önceydi. Bu iki kanıt ve `exited` durumu birlikte değerlendirildi. Docker olayları sınırlı geçmiş sunduğu için değerlendirme gözlem penceresiyle sınırlıdır. Kalıcı manuel duruş bayrağı ayrıca doğrulanmadı.
- AFET360’a ait beş tarihsel tam ID ve volume mount’u eşleşti. Beşinde de `restart=no` ve `exited`. Dördünün `StartedAt` değeri tarihsel satırla aynı. Önceki envanterde çalıştığı görülen `afet360-eq-runtime-postgis` 4 Aralık 12:17:52.951 TRT’de başlamış, 17:50:43.715 TRT’de çıkmış. Bu açılış 19:09 TRT’de yapıldı. Başlangıç öncesinde yerel daemon kapalı olduğu için anlık container inspect yapılamadı. Güncel `FinishedAt` önceki duruşu tarihliyor.
- Dört AFET360 Compose ağının global ID’leri ve AFET360 volume adları, driver ve oluşturma zamanları tarihsel katalogla eşleşti. `afet360-eq-runtime-postgis` için tarihsel inspect seçkisinde doğrulanmış ağ üyeliği yok. Bugünkü container metadata’sı `bridge` için `61fedb4f03d121fef4a7a302ca89d45c7828030f71e25fbfcf3b97ea6f958d00` gösteriyor. Bu ID güncel katalogda yok. Güncel varsayılan `bridge` ağı sıfır bağlı container bildiriyor. Bu üyeliğin bir sonraki AFET360 başlangıcında nasıl davranacağı **UNVERIFIED**.
- AFET360 ve diğer projeler dahil `docker stats --no-stream` satır döndürmedi. Bu pencerede çalışan container kaynaklı bir RAM yükü gözlenmedi. Windows’ta ölçülen WSL çalışma seti ortak backend maliyetidir. Harici uygulama ve volume içeriği doğrulanmadı.

## AğNöbet canlı servis metadata’sı

| Servis | Tam container ID | Image digest ve image config ID (ayrı alanlarda aynı SHA-256) | Durum |
| --- | --- | --- | --- |
| `agnobet-postgres-1` | `9456873de9dec87607a8f82315a1961fa10e0f691c38a55696d1e0e0e493db65` | `postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`<br>`sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` | exited · son kayıtlı health unhealthy · çıkış 0 |
| `agnobet-redis-1` | `995589615ab2a7ed5559db1ccc6e87db8c3e7f63e0735486ab284800dd69f7e5` | `redis@sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63`<br>`sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63` | exited · son kayıtlı health unhealthy · çıkış 0 |

İkisi de `agnobet` Compose etiketli, `unless-stopped`, restart count 0. PostgreSQL `StartedAt` 4 Aralık 17:50:45.533 TRT, Redis 17:50:45.535 TRT. İkisi de 18:11:56.286 TRT’de durmuştu. `unhealthy` durmuş container’ların son kayıtlı Docker health değeridir. İki container da geçmiş tam ID, image config ID, oluşturma zamanı ve mount metadata’sıyla eşleşti. Ağları `agnobet_default`, ID `01a2ceb2a4ff2931a144cf64558e51649955b81f0ffec8cd1cf2604272b06e00`.

PostgreSQL `agnobet_postgres-data` RW, Redis `agnobet-redis-4i-20261130-candidate` RW ve `agnobet-redis-secure-credentials-r9c-d7154360753a` RO volume’lerini kullanıyor. Redis yapılandırma bind mount’u RO. Bu volume’lerin oluşturma zamanları ve sahiplik etiketleri aşağıdaki katalogda. Redis veya PostgreSQL’e doğrudan sorgu yapılmadı. Canlı servis sağlığı ve veritabanı veri bütünlüğü **UNVERIFIED**.

## Tarihsel fark ve koruma

| Envanter | Önceki → güncel | Satır karşılaştırması |
| --- | --- | --- |
| Container | 25 → 25 | Tam ID kümesi 25/25. Ad, image config ID, oluşturma zamanı, Compose projesi, mount türü/adı/hedefi/erişimi ve restart sayacı aynı. Üç `StartedAt`/durum farkı açılış öncesine ait. |
| Ağ | 24 → 24 | ID/ad/driver/internal satırı 23/24. Varsayılan `bridge` önce `13e1246d90d0262c29d17f75f90c33f2189d8e07a4253d1f0681b862cde67921`, şimdi `19827c56e1f65b47e2d711d02cbd59cf7de364467e515d982adf8cde14d82cd1`. Yeni ağın oluşturma zamanı 4 Aralık 19:09:22.226 TRT. |
| Volume | 48 → 48 | Ad/driver/CreatedAt 48/48. Docker volume API’si ayrı UUID yayımlamıyor. İki rollback satırı da eşleşti. Tarihsel katalog bütün volume ve ağ sahiplik etiketlerini içermiyor. |

Rollback satırları `agnobet-phase4k-20261201_rollback|local|2026-12-01T14:56:27Z` ve `agnobet-phase4kt-20261201_rollback|local|2026-12-01T15:46:58Z`. İkisine bağlı rollback container’ları durmuş durumda. Volume içeriği okunmadı. Önceki iki toplu hash arasındaki tarihsel farkın tüm katkıları eldeki satırlardan çıkarılamadığı ve varsayılan ağda yeni fark saptandığı için **`INVENTORY_DELTA_UNRESOLVED`** sürüyor. [Önceki mutabakat](V1_DOCKER_INVENTORY_RECONCILIATION.md)

Başlangıç SHA-256 ölçümü 19:08:35 TRT’de, kapanış ölçümü 19:14:24 TRT’de alındı. HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5` ve Git index SHA-256 `e0a4a858caf3517377574ecc147b163cb7ec86a49ce9306d622ba8c6249dc17e` eşleşti. Stage edilmiş değişiklik yoktu. İki Phase 4S raporu dışarıda tutularak Git’in izlediği ve ignore edilmeyen 1.071 dosyaya ait çalışma ağacı özeti ile önceden mevcut 131 Git durum satırının özeti eşleşti. RC2 ZIP, Golden PCAP, sekiz model dosyası ve iki şifreli yedek **12/12** başlangıç, bitiş ve önceki kayıt SHA-256 eşleşmesi verdi. Repo farkı iki yeni raporla sınırlı.

## Container envanteri

Zamanlar 2026 ve UTC. `owner` ve `org.agnobet.security-lab.owner` etiketleri 25 container’da da boş veya yok. Compose projesi ayrı alan olarak gösteriliyor. Environment, secret değerleri ve health logları alınmadı. Ağ ID’leri ağ tablosunda, çözümlenemeyen AFET360 referansı yukarıdadır.

| Container | Tam ID | Compose projesi | Durum / health | Policy / restart sayısı | Created / StartedAt | Image ref / config ID | Mount hedefi ve erişimi | Ağ adı |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `afet360-db-1` | `a2a557a66fd6b321bc4729dcc9054c3cd409223ddedd668261162130dca7337a` | `afet360` | `exited` / `starting` | `no` / 0 | `11-24 11:39:14Z` / `11-25 16:11:47Z` | `postgis/postgis:17-3.6@sha256:1ac10b2551ba84ae05db8e7da477afcd0a3fede99bcb7705da2ee157390cb095`<br>`sha256:1ac10b2551ba84ae05db8e7da477afcd0a3fede99bcb7705da2ee157390cb095` | `bind` → `/docker-entrypoint-initdb.d/20-afet360-role.sh` RO<br>`bind` → `/run/secrets/db_admin_password` RO<br>`bind` → `/run/secrets/db_app_password` RO<br>`afet360_postgres_data` → `/var/lib/postgresql/data` RW | `afet360_database` |
| `afet360-eq-runtime-postgis` | `153e412f5ab7a8ee5dd6121ccb0501fa79f7e31d2efbcfd76f9ad467d70d12c9` | — | `exited` / — | `no` / 0 | `12-03 10:59:42Z` / `12-04 09:17:52Z` | `postgis/postgis:17-3.6`<br>`sha256:1ac10b2551ba84ae05db8e7da477afcd0a3fede99bcb7705da2ee157390cb095` | `afet360_eq_runtime_pgdata` → `/var/lib/postgresql/data` RW | `bridge` |
| `afet360-eq8a-closure-db-1` | `fdb762a5c02a992b66f60c0c0accd700d3b5551c7865f85a51227ad6670208d6` | `afet360-eq8a-closure` | `exited` / `starting` | `no` / 0 | `12-01 20:43:39Z` / `12-01 20:43:40Z` | `postgis/postgis:17-3.6@sha256:1ac10b2551ba84ae05db8e7da477afcd0a3fede99bcb7705da2ee157390cb095`<br>`sha256:1ac10b2551ba84ae05db8e7da477afcd0a3fede99bcb7705da2ee157390cb095` | `bind` → `/docker-entrypoint-initdb.d/20-afet360-role.sh` RO<br>`bind` → `/run/secrets/db_admin_password` RO<br>`bind` → `/run/secrets/db_app_password` RO<br>`afet360-eq8a-closure_postgres_data` → `/var/lib/postgresql/data` RW | `afet360-eq8a-closure_database` |
| `afet360-eq8c-quality-db-1` | `9df2eb80de5bff170756cbed863be324607787f2c000607841d11dc48093ea9f` | `afet360-eq8c-quality` | `exited` / `unhealthy` | `no` / 0 | `12-02 12:45:07Z` / `12-02 12:45:07Z` | `postgis/postgis:17-3.6@sha256:1ac10b2551ba84ae05db8e7da477afcd0a3fede99bcb7705da2ee157390cb095`<br>`sha256:1ac10b2551ba84ae05db8e7da477afcd0a3fede99bcb7705da2ee157390cb095` | `bind` → `/docker-entrypoint-initdb.d/20-afet360-role.sh` RO<br>`bind` → `/run/secrets/db_admin_password` RO<br>`bind` → `/run/secrets/db_app_password` RO<br>`afet360-eq8c-quality_postgres_data` → `/var/lib/postgresql/data` RW | `afet360-eq8c-quality_database` |
| `afet360-eq8d-quality-db-1` | `f631e54f733ddd9d44edbd746e5a529f43424c69a60254245a1329407b3c8118` | `afet360-eq8d-quality` | `exited` / `unhealthy` | `no` / 0 | `12-02 14:30:58Z` / `12-03 10:21:03Z` | `postgis/postgis:17-3.6@sha256:1ac10b2551ba84ae05db8e7da477afcd0a3fede99bcb7705da2ee157390cb095`<br>`sha256:1ac10b2551ba84ae05db8e7da477afcd0a3fede99bcb7705da2ee157390cb095` | `bind` → `/docker-entrypoint-initdb.d/20-afet360-role.sh` RO<br>`bind` → `/run/secrets/db_admin_password` RO<br>`bind` → `/run/secrets/db_app_password` RO<br>`afet360-eq8d-quality_postgres_data` → `/var/lib/postgresql/data` RW | `afet360-eq8d-quality_database` |
| `agnobet-phase4k-20261201-rollback-1` | `dbaa557a7b7e7fca8c91653e7831cde5f6354e83818b34977c645e79d0bbd0d2` | `agnobet-phase4k-20261201` | `exited` / `unhealthy` | `no` / 0 | `12-01 14:56:28Z` / `12-01 14:56:37Z` | `postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`<br>`sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` | `bind` → `/run/secrets/bootstrap` RO<br>`agnobet-phase4k-20261201_rollback` → `/var/lib/postgresql/data` RW | `agnobet-phase4k-20261201_default` |
| `agnobet-phase4k-20261201-validation-1` | `7f582cf544b7624b2064a0829aee972517ade152e6626953c080ad35d44e7c2b` | `agnobet-phase4k-20261201` | `exited` / `unhealthy` | `no` / 0 | `12-01 14:58:41Z` / `12-01 14:58:41Z` | `postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`<br>`sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` | `bind` → `/run/secrets/bootstrap` RO<br>`agnobet-phase4k-20261201_validation` → `/var/lib/postgresql/data` RW | `agnobet-phase4k-20261201_default` |
| `agnobet-phase4kt-20261201-rollback-1` | `d1183abe68bb486683846ef66cfd8c680589c4ea8eb603984d85ba6960403d89` | `agnobet-phase4kt-20261201` | `exited` / `unhealthy` | `no` / 0 | `12-01 15:46:58Z` / `12-01 15:47:08Z` | `postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`<br>`sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` | `bind` → `/run/secrets/bootstrap` RO<br>`agnobet-phase4kt-20261201_rollback` → `/var/lib/postgresql/data` RW | `agnobet-phase4kt-20261201_default` |
| `agnobet-phase4kt-20261201-validation-1` | `bc2995d2ea0b7d05a9a3308092969817e0c6fabaea7e59f6d537c2aeb4cf682b` | `agnobet-phase4kt-20261201` | `exited` / `unhealthy` | `no` / 0 | `12-01 15:47:12Z` / `12-01 15:47:12Z` | `postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`<br>`sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` | `bind` → `/run/secrets/bootstrap` RO<br>`agnobet-phase4kt-20261201_validation` → `/var/lib/postgresql/data` RW | `agnobet-phase4kt-20261201_default` |
| `agnobet-postgres-1` | `9456873de9dec87607a8f82315a1961fa10e0f691c38a55696d1e0e0e493db65` | `agnobet` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-27 15:09:34Z` / `12-04 14:50:45Z` | `postgres:17.6-alpine`<br>`sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` | `agnobet_postgres-data` → `/var/lib/postgresql/data` RW | `agnobet_default` |
| `agnobet-r6-cutover-check-postgres-1` | `c7bb1986a58e37462c35a32d1a361c613de1a6087eb173c23a302f04c30789c9` | `agnobet-r6-cutover-check` | `exited` / — | `no` / 0 | `11-28 10:35:51Z` / `11-28 10:35:51Z` | `agnobet-postgres@sha256:6409b11fe88dfbfa0edb12ec9b8b38c6a79c88a1ecee224b8ab15ce67c96f84e`<br>`sha256:6409b11fe88dfbfa0edb12ec9b8b38c6a79c88a1ecee224b8ab15ce67c96f84e` | `agnobet-r6-20261128-pg1712-patched-data` → `/var/lib/postgresql/data` RW | `agnobet-r6-cutover-check_default` |
| `agnobet-r9b-40e3b09b97-aof-redis-1` | `329eb444a888b6d5d31fd73ada8cb34e44e9a228a7f8c88bff2791ec0969cfb3` | `agnobet-r9b-40e3b09b97-aof` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-28 14:04:20Z` / `11-28 14:04:20Z` | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95`<br>`sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` | `bind` → `/data` RW<br>`agnobet-redis-secure-credentials-r9c-d7154360753a` → `/run/agnobet-redis` RO<br>`bind` → `/etc/redis/agnobet.conf` RO | `agnobet-r9b-40e3b09b97-aof_default` |
| `agnobet-r9b-40e3b09b97-preflight-redis-1` | `962a93a6bb6ebe547a8b500430d1a30ab2e6c9855cc709cda6ad779e6f9ed9b1` | `agnobet-r9b-40e3b09b97-preflight` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-28 14:04:06Z` / `11-28 14:04:06Z` | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95`<br>`sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` | `bind` → `/data` RW<br>`agnobet-redis-secure-credentials-r9c-d7154360753a` → `/run/agnobet-redis` RO<br>`bind` → `/etc/redis/agnobet.conf` RO | `agnobet-r9b-40e3b09b97-preflight_default` |
| `agnobet-r9b-40e3b09b97-rdb-redis-1` | `18ea2a5672fcd157bd70be6b684ecf9d86de3c474fd77b757cf36398cb990226` | `agnobet-r9b-40e3b09b97-rdb` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-28 14:04:32Z` / `11-28 14:04:32Z` | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95`<br>`sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` | `bind` → `/data` RW<br>`agnobet-redis-secure-credentials-r9c-d7154360753a` → `/run/agnobet-redis` RO<br>`bind` → `/etc/redis/agnobet.conf` RO | `agnobet-r9b-40e3b09b97-rdb_default` |
| `agnobet-r9b-7bf2ae4dbc-candidate-redis-1` | `fb9847e3b22e87eb52dcf671cc60068ef5c59ce6ad763ae888080ad836614b12` | `agnobet-r9b-7bf2ae4dbc-candidate` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-28 11:42:09Z` / `11-28 11:42:09Z` | `agnobet-redis@sha256:54c0b4474eaab9c1e4c1511bffa8fb606fa5bb09577d339d4494b28aaa987d1b`<br>`sha256:54c0b4474eaab9c1e4c1511bffa8fb606fa5bb09577d339d4494b28aaa987d1b` | `bind` → `/data` RW<br>`agnobet-redis-secure-credentials-agnobet-r9b-7bf2ae4dbc-backup` → `/run/agnobet-redis` RO<br>`bind` → `/etc/redis/agnobet.conf` RO | `agnobet-r9b-7bf2ae4dbc-candidate_default` |
| `agnobet-r9b-7bf2ae4dbc-legacy-redis-1` | `1bcfced9a0b03f263cf78f33c38488fcbe64b553ef2ab1e4555de95bfdaae81f` | `agnobet-r9b-7bf2ae4dbc-legacy` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-28 11:41:27Z` / `11-28 11:41:27Z` | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95`<br>`sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` | `bind` → `/data` RW<br>`agnobet-redis-secure-credentials-agnobet-r9b-7bf2ae4dbc-legacy` → `/run/agnobet-redis` RO<br>`bind` → `/etc/redis/agnobet.conf` RO | `agnobet-r9b-7bf2ae4dbc-legacy_default` |
| `agnobet-r9b-7bf2ae4dbc-rdb-redis-1` | `6a35a7c7c176f5f455b759e4a9360bb5f004f0c33f538f02377e6fad97fc40cb` | `agnobet-r9b-7bf2ae4dbc-rdb` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-28 11:42:36Z` / `11-28 11:42:36Z` | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95`<br>`sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` | `bind` → `/data` RW<br>`agnobet-redis-secure-credentials-agnobet-r9b-7bf2ae4dbc-backup` → `/run/agnobet-redis` RO<br>`bind` → `/etc/redis/agnobet.conf` RO | `agnobet-r9b-7bf2ae4dbc-rdb_default` |
| `agnobet-r9b-7bf2ae4dbc-rollback-redis-1` | `f2d9f2f59a30304fdb0770c5cc74ef9ccbfe84b3f92dad24d8b532117e087686` | `agnobet-r9b-7bf2ae4dbc-rollback` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-28 11:42:22Z` / `11-28 11:42:22Z` | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95`<br>`sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` | `bind` → `/data` RW<br>`agnobet-redis-secure-credentials-agnobet-r9b-7bf2ae4dbc-backup` → `/run/agnobet-redis` RO<br>`bind` → `/etc/redis/agnobet.conf` RO | `agnobet-r9b-7bf2ae4dbc-rollback_default` |
| `agnobet-r9b-7bf2ae4dbc-secure-redis-1` | `728bb11b3b51891ee3d413fb1e556fc4de2ef541ab0d444207e2424c05a453d8` | `agnobet-r9b-7bf2ae4dbc-secure` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-28 11:41:36Z` / `11-28 11:41:49Z` | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95`<br>`sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` | `bind` → `/data` RW<br>`agnobet-redis-secure-credentials-agnobet-r9b-7bf2ae4dbc` → `/run/agnobet-redis` RO<br>`bind` → `/etc/redis/agnobet.conf` RO | `agnobet-r9b-7bf2ae4dbc-secure_default` |
| `agnobet-r9b-b4e1661aee-legacy-redis-1` | `117091e7fd2c714f6b5633b55fd57ed9437c9a107e94feaa5b1301164277408f` | `agnobet-r9b-b4e1661aee-legacy` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-28 11:40:39Z` / `11-28 11:40:39Z` | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95`<br>`sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` | `bind` → `/data` RW<br>`agnobet-redis-secure-credentials-agnobet-r9b-b4e1661aee-legacy` → `/run/agnobet-redis` RO<br>`bind` → `/etc/redis/agnobet.conf` RO | `agnobet-r9b-b4e1661aee-legacy_default` |
| `agnobet-r9b-b4e1661aee-secure-redis-1` | `9b34e47f7e3ccf073afc7878b17d525ba0b6a0e616a9baf7d961b45ebe1363af` | `agnobet-r9b-b4e1661aee-secure` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-28 11:40:48Z` / `11-28 11:40:48Z` | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95`<br>`sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` | `bind` → `/data` RW<br>`agnobet-redis-secure-credentials-agnobet-r9b-b4e1661aee` → `/run/agnobet-redis` RO<br>`bind` → `/etc/redis/agnobet.conf` RO | `agnobet-r9b-b4e1661aee-secure_default` |
| `agnobet-r9b-cd59c15c52-exact-redis-1` | `1a9fbf36be74829804d360c518350fe223388d428a4daa34001c29f582e2a94a` | `agnobet-r9b-cd59c15c52-exact` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-28 11:43:50Z` / `11-28 11:43:50Z` | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95`<br>`sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` | `bind` → `/data` RW<br>`agnobet-redis-secure-credentials-agnobet-r9b-cd59c15c52` → `/run/agnobet-redis` RO<br>`bind` → `/etc/redis/agnobet.conf` RO | `agnobet-r9b-cd59c15c52-exact_default` |
| `agnobet-r9b-d26d026882-legacy-redis-1` | `664e1bb30d890dc6a57bfe5674003232230348cd7af0cd1a009d5437dffb09cb` | `agnobet-r9b-d26d026882-legacy` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-28 11:37:35Z` / `11-28 11:37:35Z` | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95`<br>`sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` | `bind` → `/data` RW<br>`agnobet-redis-secure-credentials-agnobet-r9b-d26d026882-legacy` → `/run/agnobet-redis` RO<br>`bind` → `/etc/redis/agnobet.conf` RO | `agnobet-r9b-d26d026882-legacy_default` |
| `agnobet-r9b-d8b2a0cc9d-legacy-redis-1` | `60964a49626f3327afeaa3730bb7cf7e8e50c06a1beb8dcae62224de47a0c807` | `agnobet-r9b-d8b2a0cc9d-legacy` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-28 11:39:14Z` / `11-28 11:39:14Z` | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95`<br>`sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` | `bind` → `/data` RW<br>`agnobet-redis-secure-credentials-agnobet-r9b-d8b2a0cc9d-legacy` → `/run/agnobet-redis` RO<br>`bind` → `/etc/redis/agnobet.conf` RO | `agnobet-r9b-d8b2a0cc9d-legacy_default` |
| `agnobet-redis-1` | `995589615ab2a7ed5559db1ccc6e87db8c3e7f63e0735486ab284800dd69f7e5` | `agnobet` | `exited` / `unhealthy` | `unless-stopped` / 0 | `11-30 07:19:39Z` / `12-04 14:50:45Z` | `redis@sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63`<br>`sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63` | `agnobet-redis-4i-20261130-candidate` → `/data` RW<br>`agnobet-redis-secure-credentials-r9c-d7154360753a` → `/run/agnobet-redis` RO<br>`bind` → `/etc/redis/agnobet.conf` RO | `agnobet_default` |

## Ağ envanteri

Özel `org.agnobet.security-lab.owner` etiketi ağ ve volume kataloglarında boş veya yok. Compose proje etiketleri tablolarda yer alıyor. Volume scope değerleri `local`.

| Ağ | Tam ID | Driver | Internal | Compose projesi |
| --- | --- | --- | --- | --- |
| `afet360_database` | `db50ce2b14d9976f33b138344610d7360088808df1fb8d1e762fbf2263da7699` | `bridge` | Hayır | `afet360` |
| `afet360-eq8a-closure_database` | `40caf143b76f3c2671f4ccfb8cd729d0ff53a147952ffafd29473ddcf5f34bb4` | `bridge` | Hayır | `afet360-eq8a-closure` |
| `afet360-eq8c-quality_database` | `d8241c6aca657bb5934eda243b7b27e7b62d3b3b41d7528383010618b8847910` | `bridge` | Hayır | `afet360-eq8c-quality` |
| `afet360-eq8d-quality_database` | `80a4ecebb6b341f5ce7163ddc479b7160ca31a72e43dce1b0481443da01f4220` | `bridge` | Hayır | `afet360-eq8d-quality` |
| `agnobet_default` | `01a2ceb2a4ff2931a144cf64558e51649955b81f0ffec8cd1cf2604272b06e00` | `bridge` | Hayır | `agnobet` |
| `agnobet-phase4k-20261201_default` | `9d078cccbd4c8193c01f8fd03121a26ed34e6e334efd3c9a09391004d209a709` | `bridge` | Hayır | `agnobet-phase4k-20261201` |
| `agnobet-phase4kt-20261201_default` | `069d80f1ecbe1adee38f405ed3ab36a6a951e3337a35e54af0ba5f01cf4e703c` | `bridge` | Hayır | `agnobet-phase4kt-20261201` |
| `agnobet-r6-cutover-check_default` | `78b92ae684ccae081d0a99befaf979093c8019070727586777a19c70030d9ea0` | `bridge` | Hayır | `agnobet-r6-cutover-check` |
| `agnobet-r9b-40e3b09b97-aof_default` | `e7eb4f02bc5c7a46998043c71cac226a19b5a4d99d7d2c1b163452b575334dcc` | `bridge` | Hayır | `agnobet-r9b-40e3b09b97-aof` |
| `agnobet-r9b-40e3b09b97-preflight_default` | `74fdc98ea30d1f97ff4071a0899df936c542c83bcb08045b80a6e2c5d04ac825` | `bridge` | Hayır | `agnobet-r9b-40e3b09b97-preflight` |
| `agnobet-r9b-40e3b09b97-rdb_default` | `c08b87d9670f92654a02c63b062971debae7fa104779a3115812a5dcff1f96eb` | `bridge` | Hayır | `agnobet-r9b-40e3b09b97-rdb` |
| `agnobet-r9b-7bf2ae4dbc-candidate_default` | `a390e8a154ff29bd166e06b379a85d60895b048c06b43774e1399fd15dca70ff` | `bridge` | Hayır | `agnobet-r9b-7bf2ae4dbc-candidate` |
| `agnobet-r9b-7bf2ae4dbc-legacy_default` | `f8087ab825ae8123a85a93b743b5b4724c2c6e9e8835872af2d099576644d8fd` | `bridge` | Hayır | `agnobet-r9b-7bf2ae4dbc-legacy` |
| `agnobet-r9b-7bf2ae4dbc-rdb_default` | `debf1bfcb9a950ed5dc0d94ba96277d9b6dff2a715c7d7bd0eec11d2e11383ed` | `bridge` | Hayır | `agnobet-r9b-7bf2ae4dbc-rdb` |
| `agnobet-r9b-7bf2ae4dbc-rollback_default` | `2391bbc20c44f4cb06897898acb3777c13eae7b8962f2e72cef3d372f9749f8f` | `bridge` | Hayır | `agnobet-r9b-7bf2ae4dbc-rollback` |
| `agnobet-r9b-7bf2ae4dbc-secure_default` | `4e364b7278df30de9143bc54a7f030a09502cdb79e07cb78ab515ddc9ce44456` | `bridge` | Hayır | `agnobet-r9b-7bf2ae4dbc-secure` |
| `agnobet-r9b-b4e1661aee-legacy_default` | `d485f49eb00a00b63ba44e14c5d559ab32e9e9d3fa2fac270bf4898649aa1a64` | `bridge` | Hayır | `agnobet-r9b-b4e1661aee-legacy` |
| `agnobet-r9b-b4e1661aee-secure_default` | `69cffe34bd2ed1d908cbaed987d507ce997e6f8ce00b814ac945a7b43e77787d` | `bridge` | Hayır | `agnobet-r9b-b4e1661aee-secure` |
| `agnobet-r9b-cd59c15c52-exact_default` | `a3d22ee3b0e8fa47a4d2d8bc1802b941d0b16f2a508a750776d3f792ca4de1a2` | `bridge` | Hayır | `agnobet-r9b-cd59c15c52-exact` |
| `agnobet-r9b-d26d026882-legacy_default` | `923fe31bb5737dae5c3e64730f22cac6ea1176c99c0b9bf299a463bdb6359759` | `bridge` | Hayır | `agnobet-r9b-d26d026882-legacy` |
| `agnobet-r9b-d8b2a0cc9d-legacy_default` | `05e6b900a8df0cdb3a892e51843cd948613bafda55df21be4d4823354552209e` | `bridge` | Hayır | `agnobet-r9b-d8b2a0cc9d-legacy` |
| `bridge` | `19827c56e1f65b47e2d711d02cbd59cf7de364467e515d982adf8cde14d82cd1` | `bridge` | Hayır | — |
| `host` | `55dd41874dfd098aa6c962432ba34c2834cddec07a120fff14a5e13896cd83e9` | `host` | Hayır | — |
| `none` | `b1e5ed65638530f90094d468d3a92e6a9324d6368fa16744279a617945028ad9` | `null` | Hayır | — |

## Volume envanteri

| Volume | Driver | CreatedAt (UTC) | Compose projesi |
| --- | --- | --- | --- |
| `06fb968ddf6ed639aebeda2bd279c65513608a36473e0e0c3167c8867783cfbc` | `local` | `2026-11-28T14:31:59Z` | — |
| `1831b366501ab2472bde014eefc0aec3154bce2065d1693aa5eb3a707724ec87` | `local` | `2026-11-28T14:44:06Z` | — |
| `1acfcf494aa30f4a031cade7aead87fb8608963392ee003bd19b8aabf25b6db5` | `local` | `2026-11-28T15:27:11Z` | — |
| `1f5560dc18a83c857a5ac0133b7323b35c92d939cda2394c6399d9cc03fe0bb6` | `local` | `2026-12-02T14:19:11Z` | — |
| `28e4b8441b5909e6e7b343815474ec92261588c32cb8381b54cba1a0961252f3` | `local` | `2026-11-28T14:36:05Z` | — |
| `34647430c3a3fc1726f761044188838d24586f0e2023803a15917a0d3a01525e` | `local` | `2026-11-28T15:24:56Z` | — |
| `38bcaef9fd50a8712cd54e560ba4e4279b16b514feef21a10da0adc1a8d2be68` | `local` | `2026-11-28T14:32:55Z` | — |
| `490e0217c12fdb568312ae893bca68aeb2d53840bf8b7a723c46321664923dc3` | `local` | `2026-11-28T14:34:54Z` | — |
| `5707e252162129043bb3cdad7c75d3c4f0b970d95c6f3c02ac443ec50f188b74` | `local` | `2026-11-28T14:33:31Z` | — |
| `6297f75720b80d8792c899272eed41a84b5a2223e5277bb38100cd281d64dda8` | `local` | `2026-11-28T15:23:18Z` | — |
| `6ce0d0fdcee83f3ce8faeb2c6824f15abdbe2ed47aba8acc3ac8ce297f08b50e` | `local` | `2026-11-28T15:24:00Z` | — |
| `9b78980a56113f4bcca76503467f560a372c310d47c9154f718fc7f919fb6ab0` | `local` | `2026-11-28T14:33:55Z` | — |
| `a4fd91b8f875598fa435ff078f84f8f5f3d20c7bffa94bf971d538f75f776300` | `local` | `2026-12-02T11:58:27Z` | — |
| `afet360_eq_runtime_pgdata` | `local` | `2026-12-03T10:59:42Z` | — |
| `afet360_postgres_data` | `local` | `2026-11-24T11:37:15Z` | `afet360` |
| `afet360-eq8a-closure_postgres_data` | `local` | `2026-12-01T20:43:39Z` | `afet360-eq8a-closure` |
| `afet360-eq8c-quality_postgres_data` | `local` | `2026-12-02T12:45:07Z` | `afet360-eq8c-quality` |
| `afet360-eq8d-quality_postgres_data` | `local` | `2026-12-02T14:30:57Z` | `afet360-eq8d-quality` |
| `agnobet_postgres-data` | `local` | `2026-11-27T15:09:34Z` | `agnobet` |
| `agnobet_redis-data` | `local` | `2026-11-27T15:09:34Z` | `agnobet` |
| `agnobet-phase4k-20261201_rollback` | `local` | `2026-12-01T14:56:27Z` | `agnobet-phase4k-20261201` |
| `agnobet-phase4k-20261201_validation` | `local` | `2026-12-01T14:58:41Z` | `agnobet-phase4k-20261201` |
| `agnobet-phase4kt-20261201_rollback` | `local` | `2026-12-01T15:46:58Z` | `agnobet-phase4kt-20261201` |
| `agnobet-phase4kt-20261201_validation` | `local` | `2026-12-01T15:47:12Z` | `agnobet-phase4kt-20261201` |
| `agnobet-r5-39e31b7d-pg1712-data` | `local` | `2026-11-27T15:30:52Z` | — |
| `agnobet-r5-39e31b7d-pg1712-patched-data` | `local` | `2026-11-27T15:38:06Z` | — |
| `agnobet-r5-39e31b7d-pg176-data` | `local` | `2026-11-27T15:30:57Z` | — |
| `agnobet-r6-20261128-pg1712-patched-data` | `local` | `2026-11-28T10:33:07Z` | — |
| `agnobet-r6-20261128-pg176-patched-data` | `local` | `2026-11-28T10:33:13Z` | — |
| `agnobet-redis-4i-20261130-candidate` | `local` | `2026-11-30T07:16:06Z` | — |
| `agnobet-redis-4i-20261130-rdb` | `local` | `2026-11-30T07:16:06Z` | — |
| `agnobet-redis-4i-20261130-rollback` | `local` | `2026-11-30T07:16:06Z` | — |
| `agnobet-redis-secure-credentials-agnobet-r9b-7bf2ae4dbc` | `local` | `2026-11-28T11:41:26Z` | — |
| `agnobet-redis-secure-credentials-agnobet-r9b-7bf2ae4dbc-backup` | `local` | `2026-11-28T11:41:34Z` | — |
| `agnobet-redis-secure-credentials-agnobet-r9b-7bf2ae4dbc-legacy` | `local` | `2026-11-28T11:41:26Z` | — |
| `agnobet-redis-secure-credentials-agnobet-r9b-b4e1661aee` | `local` | `2026-11-28T11:40:38Z` | — |
| `agnobet-redis-secure-credentials-agnobet-r9b-b4e1661aee-backup` | `local` | `2026-11-28T11:40:46Z` | — |
| `agnobet-redis-secure-credentials-agnobet-r9b-b4e1661aee-legacy` | `local` | `2026-11-28T11:40:38Z` | — |
| `agnobet-redis-secure-credentials-agnobet-r9b-cd59c15c52` | `local` | `2026-11-28T11:43:49Z` | — |
| `agnobet-redis-secure-credentials-agnobet-r9b-d26d026882` | `local` | `2026-11-28T11:37:34Z` | — |
| `agnobet-redis-secure-credentials-agnobet-r9b-d26d026882-legacy` | `local` | `2026-11-28T11:37:33Z` | — |
| `agnobet-redis-secure-credentials-agnobet-r9b-d8b2a0cc9d` | `local` | `2026-11-28T11:39:13Z` | — |
| `agnobet-redis-secure-credentials-agnobet-r9b-d8b2a0cc9d-legacy` | `local` | `2026-11-28T11:39:12Z` | — |
| `agnobet-redis-secure-credentials-r9c-d7154360753a` | `local` | `2026-11-28T14:04:05Z` | — |
| `d3588fda63e4f9bd38983fb11f2f64d73a48ddd43b2abe893754e42097127afe` | `local` | `2026-11-28T14:40:42Z` | — |
| `d89455d4c6579cc015da2a8053702710a36ead8653468da2c00ddbf71f3f766f` | `local` | `2026-12-01T19:57:47Z` | — |
| `e2a1dacc246ed0f2b7c069ca738f2689f295e437cb825620e31c562c5cd1d8e6` | `local` | `2026-11-28T14:42:21Z` | — |
| `e5fb668697b5e843cf5ab5e1b01c479b8624f352ec466b8f2e4d902de25d5659` | `local` | `2026-11-28T14:37:52Z` | — |

## Sonraki karar

Host kaynakları, platform engelleri ve en küçük gerçek servis testi için ayrı onay kapsamı kaynak raporunda. Phase 4S, açılış ve salt okunur gözlemle kapandı. [Kaynak kabulü](V1_DOCKER_POST_START_RESOURCE_ADMISSION.md)
