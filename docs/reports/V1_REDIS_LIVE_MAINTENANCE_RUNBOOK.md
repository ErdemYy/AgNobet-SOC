# AğNöbet v1.0 — Redis 8.4.8 canlı bakım prosedürü

30 Kasım 2026 · **Uygulama için ayrı açık kullanıcı onayı gerekli**

Bu belge yalnız AğNöbet yerel Redis’i içindir. Onay bakım penceresini, kapsamı, operatörü, yazıcı tahliyesini, planlı duruşu, yeni yedeği, ayrı restore’u, hedef volume’e kesimi, ikinci başlangıcı, varsa canary/replay yazılarını ve rollback yetkisini açıkça belirtmeli. PostgreSQL 17.6 üzerinde şema `0011` olarak kalır. Uygulama sürümü, PostgreSQL, dış trafik ve diğer Docker servisleri bakım kapsamı dışındadır. [Faz 4H hazırlık raporu](V1_PHASE_4H_REPORT.md)

## Sabit kimlik ve onay kaydı

| Nesne | Başlangıç referansı |
| --- | --- |
| Docker bağlamı / proje / servis | `desktop-linux` / `agnobet` / `redis` |
| Kaynak container | `agnobet-redis-1`, ID `4baae42217c76eb96340dc0f3beb5dc016b7d22f9a059832d0b6fc497504586e` |
| Kaynak 8.2.11 / Linux amd64 | `redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` |
| Hedef 8.4.8 / Linux amd64 | `redis@sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63` |
| Ağ ve yayın | `agnobet_default`, yalnız beklenen proje üyeleri, host `127.0.0.1:6380` → container `6379` |
| Kaynak data volume | `agnobet_redis-data` → `/data`; duruş sonrası korunur |
| R9C credential volume | `agnobet-redis-secure-credentials-r9c-d7154360753a` → `/run/agnobet-redis` salt okunur |
| Yapılandırma | `deploy/local-redis/redis.conf` → `/etc/redis/agnobet.conf` salt okunur |
| Yeni volume ve kanıt yolları | Aday ve rollback için iki farklı boş volume. İsimleri, sahiplik etiketlerini, arşiv konumunu, şifreleme/anahtar saklamayı ve veri sahibi operatörü onay kaydında belirtin. |

Canlı pencere başında kaynak kimliği, imaj, start zamanı, health, mount, ACL özeti ve portu tekrar kaydedin. Önceki ölçümü başlangıç noktası olarak kullanın. Kanıt dosyasında bakım kimliği, yetki kapsamı, kontrolü yapan kişi, zaman ve sonuç bulunmalı. Gizli değerleri, ACL satırlarını/verifier’ları, ham payload veya düz metin bağlantı dizelerini rapora koymayın.

## 1. Yazıları durdurma ve bakım baseline’ı

1. API ve Web profili, ingest/sensör üreticileri, persister ve detector worker’ları, varsa correlator, zamanlanmış görevler ve süreçleri yeniden başlatabilen launcher’ları listeleyin. Redis `CLIENT LIST` rol/bağlantı sayıları ve consumer envanteriyle karşılaştırın. Compose network üyeliği açık Redis istemcisi kanıtı yerine geçmez.
2. Yeni alımı ve otomatik yeniden başlatmayı onaylı pencere kapsamında durdurun. Çalışan üreticileri kapatın. Normal çalışan worker’ların bitirebileceği işlemleri tamamlamasını bekleyin. Sonra persister ve detector’u kontrollü kapatın. Stream’ye yazabilen API iş yollarını ve DB’ye yazan ilgili süreci dondurun. Açıklanamayan writer ya da işlem varsa ilerlemeyin.
3. İki ardışık kararlı ölçüm alın. Tüm Redis DB’leri, stream tipi, TTL/absolute expiry, giriş sayısı, ilk/son ID, her ID için bayt düzeyinde payload SHA-256, DLQ sayı/hash’leri. Group bazında last-delivered ID, entries-read, lag, pending aralığı, her PEL ID’si, sahibi, teslim sayısı ve consumer başına pending. Beklenen pending varsa sahip ve payload’ı tek tek doğrulayın. Lag bilinmiyorsa `null` olarak kaydedin. Duvar saati, idle ve last-save bilgileri için karşılaştırma dışında bırakılan değişkenleri yazın.
4. Eşleştirilebilir observation UUID’leri ile kalıcı PostgreSQL gözlem, tespit, vaka, üyelik ve audit satır imzalarını salt okunur referans olarak kaydedin. ACK’li persister ID’sinin PostgreSQL karşılığını doğrulayın. Gözlemci `XRANGE` kapsamı yetersizse mevcut yetkili named rol üzerinden yalnız okuma için onaylı erişim gerekir. Tam payload veya PostgreSQL eşlemesi alınamıyorsa durun. Gözlenen keyspace boşsa bu durumu sayım ve iki örnekle kaydedin.

## 2. Duruş, yedek ve doğrulama

R9C gözlemci hesabı salt okunurdur. Hazırlıkta sürekli yazılabilir bakım rolü açılmadı. Onaylanacak yöntem, tahliye sonrasında Redis’in kalıcılık ayarlarıyla kontrollü SIGTERM duruşu ve kapalı kaynak volume’den soğuk yedektir. İzole prova bu yöntemi dolu PEL ile sınadı. Bakım öncesi gerçek RDB eski veya eksikse, duruş zorlandıysa ya da restore karşılaştırması eşleşmezse ilerlemeyin. Başka bir checkpoint yöntemi veya yetki değişikliği için ayrı operatör kararı gerekir. Default kullanıcıyı açmayın.

1. Kaynak container ve mount’u son kez doğrulayın. Operatör onayı ile yalnız Redis servisinde kontrollü duruş uygulayın. Grace period tamamlanmadan SIGKILL’e geçilmemeli. Duruş kodu, OOM durumu, RDB kaydı ve AOF flush/sonlandırma durumunu kısıtlı log kanıtında kontrol edin. Eski Redis’in kendiliğinden yeniden açılmadığını doğrulayın.
2. Yalnız durmuş, doğru etiketli source data volume’ü salt okunur bağlayın. `appendonlydir/appendonly.aof.manifest`, referans verdiği bütün base/incremental dosyalar ve `dump.rdb` ile yeni yedek hazırlayın. Manifestte eksik, fazladan veya tekrar eden parça, beklenmeyen dosya, symlink veya traversal varsa durun. Şifreli arşiv ve dosya başına boyut/SHA-256 doğrulama kaydı oluşturun. Şifreleme anahtarı ayrı korunmalı. Güvenli config, ACL ve credential volume bilgisi yalnız kimlik/izin metadata’sı olarak kaydedilir. Arşive credential eklemeyin.
3. Yazıcılar açıkken alınan kopya tutarsız olabilir. `appendfsync everysec` güç/host kaybında son yazıları kaybedebilir. Tam manifest geçerli bir payload/consumer eşliği garantilemez. RDB ve AOF farklı mantıksal anları gösterebilir. Duruş öncesi son güvenilir referans ile iki formatı ayrı ayrı karşılaştırın. Kapalı kaynak volume’ü ve doğrulanan arşivin değişmez kopyasını koruyun.
4. Arşiv bir çalışma kopyasında `redis-check-aof` ve `redis-check-rdb` ile salt okunur doğrulansın. Onarım işaretçisi kullanmayın. Eski 8.2.11 rollback hedefi ve 8.4.8 hedefi farklı, yeni, sahipliği doğrulanmış volume’lerde olmalı. Hedefe yalnız arşiv kopyası, test edilmiş R9C salt okunur credential/config mount ve geçici loopback portu verin. Rollback önce RDB-only olarak doğrulanır. Sonra aynı eski RDB baytlarını base olarak içeren ayrı, boş artımlı AOF ve yeni manifest ile 8.2.11 rollback volume’ü hazırlanır. Bu türetilmiş kopyanın dosya hash’leri kaydedilir, parser denetimi yapılır, AOF açık güvenli profilde başlatılıp ikinci kez açılır ve iki kez baseline ile karşılaştırılır. Kaynak yedek aynen saklanır. İki restore da baseline ve ACL karşılaştırmalarını geçmeden kesim yasaktır.

## 3. Kesim ve kabul sırası

Onaylı operatör, kaynak durduktan ve ayrı restore’lar geçtikten sonra Redis-only Compose profilini hazırlar. Profilin sabit 8.4.8 digest’i, yeni doğrulanmış aday data volume’ü, mevcut R9C credential volume’ü ve `127.0.0.1:6380` yayını açıkça yazılır. Aday restore container’ı data volume’ünü bırakmış olmalı. Bir data volume’ünü iki çalışan Redis’e aynı anda bağlamayın. Compose çıktı kontrolünde yalnız `redis` servisini, isimleri, salt okunur mount’ları ve portu doğrulayın. Kaynak 8.2.11 volume’ü bağlı kalmamalı. [Redis-only Compose](../../docker-compose.redis-secure.yml)

Penceredeki doğrulama için repo kökünden yalnız onaylı profil kullanılır. Aşağıdaki örnekler bu fazda çalıştırılmadı. Profildeki gerçek değerleri güvenli incelemek için çıktıları paylaşılmayan operatör oturumunda tutun.

```powershell
docker compose --env-file $ApprovedRedisProfile -p agnobet -f docker-compose.redis-secure.yml config --services
docker compose --env-file $ApprovedRedisProfile -p agnobet -f docker-compose.redis-secure.yml config --images
docker compose --env-file $ApprovedRedisProfile -p agnobet -f docker-compose.redis-secure.yml up -d --no-deps --no-build --pull never redis
```

1. Binary/digest, health, named API/worker ve health sınırlarını, default OFF ve sıfır verifier’ı gözleyin. Sözü edilen eski sızmış değer için R9C iptal kaydını kullanın. Yeniden etkinleştirme veya parola materyali aktarımı yapmayın. AOF yükleme/red/truncate kayıtlarını inceleyin.
2. Yazılar kapalıyken Redis ve PostgreSQL’de veri eşliğini tekrar doğrulayın. Kontrollü ikinci başlangıç için aday baseline alıp aynı kontrolleri tekrarlayın. PostgreSQL migration veya API dağıtımı başlatmayın. API mevcut onaylı profille doğrudan ve BFF readiness geçmeli. 0011/0012 uyumu yerel geliştirme profiline özgüdür.
3. Canlı canary ancak onaylı kapsam ve kanıtlanmış kaynak kimliğiyle yapılır. Sahte veri eklemeyin. Mevcut, kalıcı kaydı doğrulanmış bir örnekte beklenen tekrar teslim/ACK ve sıfır ek kalıcı satırı izleyin. Boş keyspace’te mevcut veri canary’sini `NOT TESTED` kaydedin. Ayrı sentetik canary kanıtı hazırdır. Canlı canary/idempotency gerekiyorsa ilk izinli normal iş veya ayrı onaylı kontrollü replay tamamlanana kadar ilgili kabul kapısı açık kalır.
4. Operatör kabulüyle önce sınırlı persister/detector, sonra diğer gerekli worker’lar ve en son alım açılır. İki grupta lag/PEL, DLQ, PostgreSQL karşılıkları ve audit izlenir. Readiness tek başına veri kabulü yerine geçmez. Tüm gerekli kabul kontrolleri tamamlanınca bakım kararı yazılır. [Kabul matrisi](V1_REDIS_BACKUP_RESTORE_ACCEPTANCE.md)

## 4. Rollback ve fail-closed

Kritik farkta yazıcıları kapalı tutun, aday volume ve logları koruyun, hangi kapıda durulduğunu kaydedin. 8.4.8’in yazdığı AOF/RDB dosyaları 8.2.11’e verilmez. Geri dönüş yalnız geçiş öncesi değişmez kaynak arşivinden ayrı 8.2.11 restore ile yapılır. İmaj, ACL, stream payload, cursor, PEL, DLQ ve PostgreSQL referansı eşleşmeden eski hedefe yazı açılmaz.

Aday açıldıktan sonra yeni veya değişen ID, ACK, pending sahipliği veya PostgreSQL satırı varsa üretici/receipt arşivi ve PostgreSQL ile operatör uzlaştırması zorunludur. Eksik payload, geçersiz ACK, açıklanamayan PEL ya da ileri/geri cursor farkında otomatik replay ve rollback durur. Yeni yazı yokluğu da iki kaynak karşılaştırmasıyla kanıtlanır.

Durdurma nedenleri, beklenmeyen container/volume/OCI digest veya ACL genişlemesi, açık default/geri gelen verifier, tahliye edilmemiş producer/worker, eksik/bozuk yedek veya AOF parçası, parser/load hatası, restore başarısızlığı, stream/payload/cursor/PEL farkı, PostgreSQL mutabakat hatası, beklenmeyen DLQ, canary hatası ve doğrulanmış rollback yolunun kaybıdır. Servisleri otomatik açmayın. Gerekirse bakım penceresini durdurun veya uzatma ve yeni operatör kararını isteyin.
