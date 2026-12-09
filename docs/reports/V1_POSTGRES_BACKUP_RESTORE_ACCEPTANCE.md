# AğNöbet v1.0 — PostgreSQL yedek ve ayrı restore kabulü

30 Kasım 2026 · PostgreSQL 17.6 · Alembic `0011` ön kopyası

Faz 4J’de yedek ve restore yalnız sentetik veriler üzerinde yürütüldü. Güncel canlı yedek ve temiz canlı restore kanıtı, açık bakım onayından sonra migration öncesinde üretilir. [Canlı bakım kılavuzu](V1_POSTGRES_LIVE_MAINTENANCE_RUNBOOK.md)

## Yedek ve kurtarma sözleşmesi

1. Başlangıç kimliğini ve erişim yetkisini doğrulayın. Kaynaktaki PostgreSQL 17.6 imajından `pg_dump`, restore imajından `pg_restore` kullanın. Uygulama yazıcılarının tahliyesi, `0011` revizyonu, kaynak şema ve rol envanteri ile disk eşikleri geçsin. Önce SHA-256 kayıt yolunu, geri yükleme hedefini ve anahtar kurtarma yetkisini test edin.
2. Yazıcılar kapalıyken tutarlı custom-format logical snapshot alın. Gözlemci transaction’ının snapshot’ı paylaşılırsa `--snapshot=<dışa-aktarılan-kimlik>` ekleyin ve transaction’ı dump bitene kadar açık tutun. Hata veya açıklanamayan uyarıda kapıyı geçirmeyin. Mevcut sözleşme tek uygulama veritabanı içindir. Rol üyelikleri ve sahiplik/grant eşlemesi ayrı SQL katalog kaydından sağlanır. Cluster rol parolalarını ve verifier’ları arşive almayın. [PostgreSQL 17 pg_dump](https://www.postgresql.org/docs/17/app-pgdump.html)

   ```text
   pg_dump --format=custom --no-owner --no-acl --dbname=<onaylı-kaynak>
   pg_restore --list
   pg_restore --role=agnobet_owner_v1 --exit-on-error --single-transaction --no-owner --no-acl --dbname=<yeni-izole-hedef>
   ```

3. İkili pipe kullanın. `pg_dump` stdout’unu operatöre ait Python süreç belleğine alın ve `agnobet_api.backup_archive.seal_backup` ile AES-256-GCM mühürleyin. Bu format tek seferde bellekte işler, rastgele 96 bit nonce üretir ve üye SHA-256 ile boyutlarını doğrular. Dump ve diğer üyeler toplamı **en fazla 255 MiB** olabilir. Çıktıyı sınırlı okuyun ve bu sınır veya RAM yetersizliğinde durun. Düz dump, parola veya anahtar stdout, PowerShell metin pipeline’ı, komut geçmişi ve repo yoluna gitmemelidir.
4. Her bakım için yeni 256 bit anahtar üretin. Onaylı Windows oturumunda DPAPI CurrentUser ile koruyun ve arşivden ayrı, erişim listesi denetlenen `%LOCALAPPDATA%/AgNobet/maintenance-keys/<bakım-kimliği>` dizinine yazın. Archive ve SHA-256 manifesti için `%LOCALAPPDATA%/AgNobet/<bakım-kimliği>` altında yeni özel dizin açın. ACL mirasını kaldırın, onaylı kullanıcı ve gerekli sistem erişimini denetleyin. Dosyaları yeni adla oluşturun, flush sonrası salt okunur işaretleyin ve işaretleri ile ACL’yi doğrulayın. Salt okunur öznitelik yerel yanlış yazmayı sınırlar. Bağımsız değişmez saklama veya başka Windows hesabında DPAPI kurtarması için ayrı onaylı yöntem ve kanıt gerekir.
5. Dış manifestte şifreli arşiv SHA-256 ve boyutu, UTC/bakım saati, kaynak container/image/volume, PostgreSQL araç sürümleri, revizyon ve baseline kimliği bulunur. Kapalı arşivi diskten tekrar okuyun, dış hash’i karşılaştırın, ayrı anahtarla AEAD ve iç manifesti doğrulayın, beklenen `pg.dump` üyesini ve migration metadata’sını denetleyin. `pg_restore --list` ile doğru sürüm ve TOC doğrulayın. SHA-256 manifestini kısıtlı kanıt kaydına da sabitleyin.
6. Yeni boş 17.6 volume, ayrı proje/ağ ve farklı loopback portuyla restore edin. Önce kaynakla aynı veritabanı encoding/collation ve gerekli owner/migrator/runtime rol yapısını hazırlayın. Restore oturumu yalnız izole hedefi açmalı ve DDL nesnelerini `agnobet_owner_v1` ile oluşturmalıdır. Source ACL planında tablo ve sütun grant’leri, schema/database, fonksiyon, sequence, default-ACL ve rol üyelikleri ayrı doğrulanır. `--no-owner --no-acl` ile kaynak owner ve grant’leri otomatik taşınmaz. Aynı isimler için hedefe özgü sırlar kullanın. [PostgreSQL 17 pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html)
7. Ayrı hedefte Alembic `0011`, tabloların SHA-256 ve satır sayıları, PK/FK ve yetim denetimi, indeks, sequence değerleri, audit trigger’ları ve runtime yetkileri geçsin. Bu provada gözlenen PostgreSQL CHECK deparser farkları yalnız tam ifade çiftleri ve constraint adları onaylanan listede eşleşirse kabul edilir. Diğer katalog farkları durdurur. Hedef restart’ından sonra eşliği tekrar karşılaştırın. Restore kanıtını arşiv ve anahtar ile birlikte koruyun.
8. Saklama süresi bakım onayında kaydedilir. Faz 4J planında yerel varsayılan, geçiş öncesi kopyayı **en az 30 gün** ve en az bir sonraki bağımsız doğrulanmış yedeğe kadar saklamaktır. Aktif rollback ihtiyacı, açıklanamayan fark veya açık olay varken silme uygulanmaz. Erişim, hash ve anahtar kurtarma kayıtları bakım dosyasıyla saklanır. Süresi dolan kopyanın kaldırılması ayrı operatör kararıdır. Bu mantıksal yerel kopya, WAL/PITR, host kaybı ve üretim saklama kapılarını kapatmaz.

## Geri dönüş kriteri

Alembic başarısızlığında bağımsız oturumdan transaction sonucunu ve revizyonu gözleyin. Kaynak `0011` ve baseline ile eş ise doğrulanmış kaynak kullanımı operatör kararına bağlıdır. Ayrı restore her durumda hazır tutulur. Yeni yazı veya Redis ACK oluştuysa eski kopyaya dönmeden PostgreSQL satırları, üretici payload’ları, Redis cursor/PEL ve replay kapsamı uzlaştırılır. Açıklanamayan veri farkı P0’dır. Kaynak volume üzerinde otomatik restore çalıştırılmaz. [Yerel kurtarma](../runbooks/V1_LOCAL_RECOVERY.md)

## Faz 4J sentetik kanıtı

| Denetim | Sonuç |
| --- | --- |
| Kaynak | Ayrı PostgreSQL 17.6 fixture ve temiz `0011` maintenance volume’leri. Faz 4D/4E sentetik PCAP, analist oturumları, sensör ve model verileri. |
| Şifreli arşiv | `0011.synthetic.r3.agb`, 362.214 bayt. SHA-256 `7c87fabef64496f2a9e47dd9e712accee7ddfcb6883438316d993b9e964256c9`. |
| Dump üyesi | `pg.dump`, 361.662 bayt. SHA-256 `27ac1ac79b34929dc2957f0685e3294d46889ea1ec1cb6b429544c027f12d496`. `pg_restore --list` doğru format, sürüm ve data TOC’sini doğruladı. |
| Anahtar ve arşiv bütünlüğü | DPAPI CurrentUser anahtarı ayrı dizinden yeniden açıldı. Dış hash, AEAD ve üye manifesti geçti. Bir baytı değiştirilmiş şifreli kopya reddedildi. Şifreli dosya, manifest ve DPAPI blob’u salt okunur işaretlendi. |
| Ayrı restore | Boş rollback ve failure volume’lerinde `pg_restore --exit-on-error --single-transaction` geçti. `0011`, 40 tablo, 41 doğrulanmış FK, 114 indeks, dört sequence ve sıfır yetim eşleşti. |
| CHECK karşılaştırması | 43 constraint için eşdeğer tanım gösterimi incelendi ve tam ifade çiftleri kaydedildi. 42 fark karakter dizisinin `text` dönüşümünde, bir fark `AND` gruplanmasındaydı. Diğer yapısal karşılaştırmalar tam eşleşti. |
| Hata ve kurtarma | Ayrı volume’de SQLSTATE `42P07` sonrası şema ve içerik sabit. Bağımsız rollback volume’ü yeniden açıldı ve başlangıçtaki `0011` kanıtı eşleşti. |
| Yetki eşliği | Ayrı 17.6 hedefinde 55 ACL nesnesi ve yerel rol üyeliği eşleşti. Restore owner ve `0012` GIN owner `agnobet_owner_v1`. Kısıtlı runtime bağlantısı restart sonrasında katı readiness’i geçti. |
| Hedefli test | 12 PASS. Şifreli arşiv kimlik doğrulaması, yasak üye yolları ve uyumsuz restore preflight. |
| Canlı yedek | Bakım onayı bekliyor. Bu fazda canlı PostgreSQL’den dump alınmadı. |

Kanıt yolu `%LOCALAPPDATA%/AgNobet/v1-phase4j-20261130`. Kabul edilen dış manifest `synthetic-backup-manifest-r3.json`. Restore ve migration ölçümleri `rehearsal.json`, kabul edilen arşivle owner/runtime ve HTTP filtresi ölçümleri `role-and-filter-rehearsal.json`. İlk denemelerin arşivleri ve CHECK tanılama kaydı denetim izi olarak saklandı. Kabul edilen arşivin anahtarı ayrı `%LOCALAPPDATA%/AgNobet/maintenance-keys/4j-20261130-r3` altındadır.

**Sentetik yedek ve ayrı restore · PASS. Canlı yedek ve restore · Ayrı bakım onayı bekliyor.**
