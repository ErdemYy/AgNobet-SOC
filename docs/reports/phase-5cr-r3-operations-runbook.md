# Phase 5C-R3 — PostgreSQL geçiş ve credential rotation runbook

19 Kasım 2026. **Hazırlık ve izole prova tamamlandı; canlı development yükseltmesi ve rotation UYGULANMADI.** Bunlar iki ayrı bakım ve kullanıcı onayı gerektiren işlemdir. Phase 5C BLOCKED / production NO-GO. Aşağıdaki adımlar otomatik çalıştırılmadı.

## Korunan image referansları

| Kullanım | Digest |
|---|---|
| Development 17.6 / rollback | `postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` |
| Yamalı 17.12 | `agnobet-postgres@sha256:b8536c4f3a0d2a4cb9342c99fdcc826b38d7ef3d17a8d3fc12fe3d2a710ae076` |
| Yamalı API | `agnobet-api@sha256:c3cccf078e81809bcdfc927b5826c50844db1d446df3336e73ab46e6ea380358` |

17.12 bir aynı-major minor geçişidir. PostgreSQL belgeleri aynı major içinde fiziksel veri formatı uyumluluğunu açıklar; binary değişimi server kapalıyken yapılır. Paket, locale ve extension uyumluluğu yine doğrulanmalıdır. [PostgreSQL 17 upgrade belgesi](https://www.postgresql.org/docs/17/upgrading.html).

## Gerçek development envanteri

`agnobet-postgres-1`, Compose project `agnobet`, servis `postgres`, mevcut image17.6; `docker-entrypoint.sh postgres`. Config.User boş: mevcut image root entrypoint ile başlar. Named volume **agnobet_postgres-data**, RW `/var/lib/postgresql/data`. PGDATA, postgresql.conf, pg_hba.conf ve pg_ident.conf bu dizinde. Restart `unless-stopped`, network `agnobet_default`, host binding **127.0.0.1:5432 → 5432/tcp**. Shared memory64MiB; memory/CPU sınırı tanımlı değil; mevcut container read-only/cap-drop profiline sahip değil. Yeni UID70 image bu ayarları otomatik değiştirmez.

Healthcheck `pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}`, interval5s/timeout3s/retries10. POSTGRES_USER/DB `agnobet`, LANG `en_US.utf8`. Parola burada veya public artifact’te bulunmaz. POSTGRES_PASSWORD init değişkenini değiştirmek mevcut cluster rol parolasını değiştirmez.

377 etkin `pg_settings` kaydı; source/sourcefile/sourceline/pending_restart; 7 HBA kuralı; 20 database’in owner/encoding/collation/ACL bilgisi; tam container host config, mount/network/healthcheck ve redakte environment, özel `data/phase5cr/r3/postgres-config-redacted.json` ve `agnobet-postgres-1-safe-inspect.json` dosyalarında kayıtlıdır. Secret alanları redakte edilmiştir. Tam config’in Git’e sır içeren ham inspect olarak aktarılması yasaktır.

| Etkin ayar | Değer |
|---|---|
| server_version / port / listen_addresses | 17.6 / 5432 / `*` (host yalnız loopback’e publish) |
| ssl / password_encryption | off / scram-sha-256 |
| fsync / synchronous_commit / full_page_writes | on / on / on |
| data_checksums | off |
| wal_level / archive_mode / archive_command | replica / off / disabled |
| max_connections / max_wal_senders | 100 / 10 |
| shared_buffers | 16384 ×8KiB =128MiB |
| shared_preload_libraries | boş |
| server_encoding | UTF8 |
| log_statement / logging_collector | none / off |
| log_parameter_max_length / on_error | -1 / 0 |
| HBA | local ve container loopback trust; diğer host bağlantıları scram-sha-256 |
| Özel tablespace | yok; sorgu sonucu NULL |

HBA trust yolları nedeniyle container içindeki psql başarısı parola iptalinin kanıtı değildir. R3 host TCP probunda doğru parola kabul edildi; yanlış parola InvalidPasswordError ile reddedildi. PostgreSQL TLS, log parameter politikası ve container-root erişimi üretim önkoşulları arasında açık kalır.

## Tamamlanan restore ve fiziksel geri dönüş provası

R2’nin 40 tablo /6 rol/grantor/ACL/parola hash/extension/0011 mantıksal 17.12 restore ve eski17.6 mantıksal rollback kanıtları korundu. R3 ayrıca yeni logical dump + roles dump’ı ayrı **17.6** klona restore etti, eşitlikleri yeniden doğruladı. Clone network-none, port yayınsız, UID70/read-only/capsiz; disk yalnız yeni sahiplik label’lı volume’dür. Trust yalnız ağsız bu klonda kullanıldı; development HBA değişmedi.

İlk klon root entrypoint + cap-drop nedeniyle chmod hatasıyla başlayamadı. İlk attempt/log/dump’lar korundu. UID70 olarak yeni isim/volume ile düzeltilen koşu PASS. Hata ne test skip’iyle ne güvenlik profilini gevşeterek kapatıldı.

Klona graceful stop uygulandı. Duran klonun **tam PGDATA** içeriği WAL/pg_xact/config dahil cold tar.gz arşivine alındı. Canlı development volume’ünden çalışırken dosya kopyalanmadı. Aynı arşiv iki yeni volume’e açıldı: biri yamalı17.12 ile, diğeri eski pinned17.6 ile başlatıldı. Her iki yolda:

- 40 tablo içerik hash’i ve sayısı eşit; gözlem24/analiz2/audit27.
- 6 rol, üyelik/grantor/seçenekler ve parola hash’leri eşit (hash değerleri raporlanmaz).
- Owner/ACL, plpgsql1.0, migration0011 ve validated FK’ler eşit.
- Server sürümleri17.12 ve17.6 doğrulandı; kaynak development önce/sonra aynı.

Arşiv: **9,020,261 byte**, SHA-256 `9bdcab52436e3d75cbb8f20977b760d49d0e5d199c718fb35ae8c62fa07afe8f`. Özel `data/phase5cr/r3/postgres-recheck/cold-cluster.tar.gz`; credential hash’leri ve kullanıcı verisi içerir, Git’e alınmaz. `physical-result.json` ve [makine raporu](phase-5cr-r3-results.json) karşılaştırma sonuçlarını taşır.

Bu, hedef development DB+rollerle doldurulan **izole cluster’ın tam fiziksel backup/restore** provasıdır. Gerçek development’taki 20 DB’nin tamamının clone’u değildir; bütün cluster’ın canlı cutover backup’ı ayrıca alınmalıdır. Ayrı post-upgrade yazı sentineli ve power-loss/PITR denenmedi. Eski cold arşivin geri yüklenmesi, backup sonrasındaki yazıları geri getirmez. [Dosya sistemi yedeği için kapatma ve tam cluster şartı](https://www.postgresql.org/docs/17/backup-file.html).

Yeni kaynaklar `agnobet.phase5cr=r3` label’lı; `agnobet-phase5cr-r3b-clone`, `...-upgrade`, `...-rollback` container’ları durdurulmuş halde ve ilgili üç volume korunur. Başarısız `agnobet-phase5cr-r3-clone` ve volume de korunur. Otomatik volume temizliği yapılmadı.

## Canlı yükseltme — uygulanacak sıra

1. **KULLANICI ONAYI GEREKİR:** bakım aralığı, hedef image digest’i, hedef volume ve kabul/geri dönüş ölçütleri onaylanmadan development container’ı durdurma veya Compose’u recreate etme. Phase5C güvenlik kabulü bu onayla kendiliğinden verilmez.
2. Operatör tüm20 DB’nin sahiplerini ve aktif yazarları envanterler. API/worker/test yazıcılarını bakımda durdurur; bağlantılar ve açık transaction’lar kontrol edilir. Development referanslarını (40 tablo/24/2/27/2 PCAP/0011) bakım öncesi yeniden alır; fark varsa silmez/geri almaz, inceleme için durur. Yeterli disk/RAM ve backup hedefi ayrılır; ~2.28GiB başlangıç boşluğu güvenli canlı tam geçiş bütçesi sayılmaz.
3. Globals+rol/veritabanı dump’ları korunarak bütün DB’ler için mantıksal backup alınır. Ardından graceful shutdown ve stopped-state doğrulaması yapılır. Named volume kimliği/mount’u tekrar doğrulanır. Tam cluster cold backup’ı, varsa WAL/tablespace ve harici config’leri kapsamalı; burada özel tablespace yoktur. Şifreli, ACL korumalı kopya ve bağımsız key erişimi sağlanır. Sadece çalışan volume dosyalarını tar etmek kabul edilmez.
4. Backuptan **yeni volume’e** restore edilir. Orijinal17.6 volume/digest ve config salt geri dönüş referansı olarak korunur. Bu yeni volume UID70 erişimine hazırlanır; kullanıcı kaynak volume’üne recursive chown uygulanmaz. 17.12 aynı PGDATA’ya iki server tarafından eşzamanlı erişemez. Locale/collation, extension binary’leri, rol hash’leri ve HBA/config dosyaları karşılaştırılır.
5. Prepared override yalnız PostgreSQL servisini pinned17.12 image + yeni volume’e yönlendirir. Aynı127.0.0.1 binding ve ağ adları korunur; UID70, socket tmpfs, pids/CPU/RAM, readonly/cap-drop politikasının somut `docker compose config` çıktısı secret redaksiyonuyla incelenir. Kaynak Compose dosyasının ilgisiz servisleri ve diğer projeler değiştirilmez. Bu tur aktif override yazılmadı/uygulanmadı.
6. Önce uygulama yazarları kapalıyken `server_version=17.12`, pg_isready,40 tablo hash’i, migration0011,6 rol/parola hash/üyelik/grantor, owner/ACL, extensions, FK’ler, database listesi, locale/collation uyarıları ve efektif ayarlar doğrulanır. R3 yalnız ana DB restore’unu doğruladığından diğer19 DB’nin kontrolü atlanamaz.
7. API read-only health/ready ve owner/migrator/runtime least-privilege kontrolleri yapılır. Yazarları açmadan kontrollü sentetik namespace’de transaction/rollback ile asyncpg/native import/receipt-recovery kontrolü yapılır; development referans kayıtları değiştirilmez. Taraması yapılan digest’in gerçekten kullanıldığı teyit edilir.
8. Eşleşme veya readiness hatasında yazarlar açılmaz. 17.12 durdurulur; korunmuş17.6 volume ile eski digest/config yeniden bağlanır veya test edildiği gibi cold backup **yeni rollback volume’e** restore edilir. Eski ve yeni volume’ler silinmez. Tüm başlangıç referansları tekrar doğrulanır. Yazarlar açıldıktan sonraki rollback için yeni yazıların korunması/uzlaştırılması ayrıca planlanmalıdır; sessiz veri kaybı kabul edilmez.
9. Kullanıcı kabulünden sonra yazarlar kademeli açılır; hata/latency/queue/DB logları izlenir. Backup/rollback kopyaları onaylı saklama politikası olmadan silinmez. Hiçbir adım production GO vermez.

## Credential exposure — doğrulanan durum

S5C-07, PostgreSQL **agnobet operator rolünün bağlantı parolası**nın başarısız pytest JUnit/private log’a yazılmasıdır. Şifreli karantinadaki iki özgün artifact AES-GCM doğrulanarak **yalnız bellekte** açıldı. Hâlen yapılandırılmış parolanın bu özgün exposure’da bulunduğu değer basılmadan doğrulandı. TCP bağlantısı doğru parola ile başarılı; rastgele yanlış parola reddedildi. Dolayısıyla eski credential **hâlen aktif**; rotation **OPEN**.

Karantina dosyası/key veya raw plaintext artifact değiştirilmedi. Önceki redaksiyon ve ilk FAIL/son PASS kayıtları korunur. Yerel exposure doğrulanmıştır; dışarı gönderildiği kanıtlanmış değildir. Bu ayrım rotation gereğini ortadan kaldırmaz.

Kullanım kapsamı: operator bağlantı kaynağı, aynı rolü kullanan `.env`/`.env.local` girdileri, migration/backup/restore ve Phase5B/5C/5CR özel profil/manifest araçları. Role bağlı yetki bütün cluster içindir; sadece `agnobet` database’i varsayılmamalı. API runtime, Redis ve sensör credential’larının aynı secret olduğu varsayılmaz; bellekte bilinen-değer karşılaştırmasıyla kaynak bazında saptanır. Eski backup/karantina tarihsel veridir, yeniden yazılmaz.

## Credential rotation — ayrı onaylı bakım

1. **KULLANICI ONAYI GEREKİR:** role password ve bağlı servis config’leri değişmeden önce bağımlı istemci listesi, kısa bakım aralığı ve bağımsız DBA erişimi onaylanır. PG yükseltmesiyle aynı anda iki değişiklik yapılarak arıza nedeni belirsizleştirilmez.
2. Mevcut doğru config’in ACL korumalı yedeği ve doğrulanmış backup tutulur. Yeni yüksek entropili değer ayrı ACL’li secret kaynağında üretilir; shell argümanı/komut geçmişi/URL/log/CI/artifact’e basılmaz. SQL statement, bind parameter ve hata logging’i önceden incelenir; log_parameter_max_length=-1 tek başına güvenli parola logging’i garantisi değildir.
3. Etkilenen operator/migrator/backup istemcileri durdurulur. Bağımsız yönetici oturumu korunur. Parola güvenilir secret-aware DBA aracıyla değiştirilir; rol adı/grant’ler değiştirilmez. Açık parola içeren `psql -c ALTER ROLE...`, terminal echo ve debug SQL kullanılmaz. SCRAM verifier korunur; yeni değer stdout’a çıkmaz.
4. Aynı role ait aktif secret kaynakları atomik güncellenir. Uygulamalar yalnız kendilerinin gerçekten bu credential’ı kullandığı kanıtlanırsa reload/restart edilir. Mount secret’ları, yerel operator URL kaynakları ve aktif lab manifest’leri birlikte ele alınır. Aynı POSTGRES_PASSWORD init değişkenini güncellemek tek başına yeterli değildir. Tarihsel şifreli kanıt/backup’lar değiştirilmez; geri yükleme sonrasında rotation gereği runbook’a eklenir.
5. Yeni değerle **host TCP/SCRAM** yeni bağlantı, doğru rol, read-only SELECT/0011, least-privilege, ilgili health/ready ve izole recovery kontrolü yapılır. Aynı endpoint’te **eski değerle yeni bağlantı** SQLSTATE28P01/InvalidPasswordError ile reddedilmelidir. Container-local trust socket denemesi iptal kanıtı değildir.
6. Eski bağlantı havuzları kapanıp yeniden açılır. Parola değişimi mevcut açık oturumları kendiliğinden iptal etmez; aktif oturumların ve client identity’lerinin incelemesi yapılır. Gerekli oturum sonlandırmaları ayrıca onaylı bakım kapsamıyla sınırlanır; ilgisiz kullanıcı oturumları kesilmez.
7. Yeni config başarısız olursa bağımsız DBA ile config/secret dağıtımı düzeltilir veya **üçüncü yeni değer** üretilir; açığa çıkan eski parolayı yeniden etkinleştirmek güvenli rollback değildir. Database/volume restore’u credential rotation rollback’i sayılmaz; eski backup verifier’ı tekrar aktif hale getirebilir.
8. Çalışma ağacı, yeni artifact’ler, bilinen eski/yeni değer ve UTF16 biçimleri, Git blob’ları ve özel log/XML yeniden taranır. Sonuçta sadece durum, kapsam, role/client kimliği ve zaman tutulur. Eski değerin negatif TCP probu, yeni pozitif prob, pool recycle ve audit kaydı birlikte doğrulanmadan rotation CLOSED yapılmaz.

Bu tur gerçek rotation, eski credential revoke, servis restart veya kullanıcı adına risk istisnası uygulanmadı.
