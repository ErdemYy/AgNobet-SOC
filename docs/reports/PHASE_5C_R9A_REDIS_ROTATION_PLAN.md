# AğNöbet — Phase 5C-R9A Redis credential rotasyon planı

**Tarih** 28 Kasım 2026  
**Phase 5C** BLOCKED  
**Production** NO-GO  
**Kapsam** Yerel geliştirme Redis'i. Canlı uygulama için açık kullanıcı onayı bekleniyor.

## 1. Olayın güvenlik etkisi

R8'de container başlatma argümanları incelenirken geçerli Redis `default` parolası araç çıktısına yansıdı. R9A, mevcut değeri bellekte okuyup yerel TCP üzerinden tek bir salt okunur oturumla doğruladı. Parola hâlâ kabul ediliyor ve tehlikeye girmiş sayılıyor. Container komutunda `--requirepass`, container ortamında ilgili parola değişkeni ve healthcheck'te bu değeri kullanan bağlantı gözlendi. Olay çıktısı, eski container metadata'sı ve credential içeren backup'lar kısıtlı erişimle ele alınmalı. Bu çalışma, yetkisiz kullanım olup olmadığını belirlemiyor. [R8 olay kaydı](PHASE_5C_R8_REPORT.md#7-credential-güvenlik-durumu) · [Secret yönetimi](../architecture/secret-management.md).

Canlı hedef `agnobet-redis-1`, Redis **8.2.11**, image `sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95`, host yayını `127.0.0.1:6380`, volume `agnobet_redis-data`. Loopback yayını erişim alanını daraltıyor. Özel Docker ağından erişebilen istemciler ve yerel host işlemleri kapsam içinde. `default` etkin, tüm anahtar ve komut ACL kapsamına sahip. `ACL DRYRUN`, yönetim ve veri silme yetkisinin bulunduğunu gösterdi. Bu komutların etkileri çalıştırılmadı. Ele geçirilen yetki veri okuma/yazma/silme, ACL değişikliği ve stream veya consumer group durumunun bozulmasına izin verebilir. [Redis ACL kuralları](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/).

## 2. Etkilenen hesaplar

| Hesap | R9A canlı kanıtı | Karar |
| --- | --- | --- |
| `default` | Etkin. Bir credential kaydı, tüm komut ve anahtar yetkileri. Olay parolasıyla loopback PING başarılı. Ölçüm anında R9A probu hariç bu kullanıcı adına açık bağlantı görülmedi. | Eski değer geçersizleştirilecek. Bakım öncesi tüketici kontrolü temizse `default` kapatılacak. |
| `agnobet_api_v1` | Ayrı isim ve parola. Kimlik doğrulamalı PING geçti. Stream okuma izinli, stream yazma ve yönetim `ACL DRYRUN` ile reddedildi. İki açık API bağlantısı görüldü. | Parola ve ACL kuralları korunacak. Gerekli bağlantı havuzları kontrollü biçimde yenilenecek. |
| `agnobet_worker_v1` | Ayrı isim ve parola. Kimlik doğrulamalı PING geçti. Stream okuma/yazma izinli, yönetim reddedildi. Sürekli worker bağlantısı görülmedi. | Parola ve ACL kuralları korunacak. Kapalı/zamanlanmış worker ve producer'lar bakım öncesinde tekrar envanterlenecek. |

API ve worker parolalarının birbirinden ve açığa çıkan değerden farklı olduğu bellekte doğrulandı. Canlı ACL envanterinde bu üç hesap dışında ayrı bir bakım veya healthcheck hesabı yok. [Phase 5B ACL sözleşmesi](../../scripts/phase5b_redis_acl.py).

## 3. Credential bağımlılıkları

- **Doğrulanan kullanım.** Etkin özel yerel Compose profilinin Redis parolası container'ın `--requirepass` ve ortam değeriyle eşleşiyor. Mevcut Docker healthcheck aynı ortam değerini kullanarak `default` üzerinden PING yapıyor. Bu bağımlılık, yeni adlandırılmış healthcheck hesabıyla birlikte değiştirilir. Eski container yeniden başlatılana veya yeniden oluşturulana kadar eski komut ve ortam metadata'sı durur. [Yerel Compose](../../docker-compose.yml) · [ACL override](../../docker-compose.acl.yml).
- **Uygulama bağımlılıkları.** API, etkin runtime profilindeki adlandırılmış API URL'sini kullanıyor. Ingest, detector ve correlator giriş noktaları worker yapılandırmasını seçiyor. Bu yapılandırma worker URL'si yoksa API ayarına dönebildiği için bakım öncesinde her gerçek hizmetin seçtiği named URL doğrulanır. UI, Redis'e API üzerinden dolaylı bağımlı. Sır koruması için repo dosyaları yeniden yazılmadan mevcut adlandırılmış kimlikler korunur. [API yapılandırması](../../apps/api/src/agnobet_api/config.py) · [Ingest giriş noktası](../../apps/ingest/src/agnobet_ingest/cli.py).
- **Bilinen ek profiller.** Kök `.env`, `.env.local` ve tarihsel Phase 5B operatör profilinde incelenen Redis alanlarıyla eşleşme görülmedi. Kapalı geliştirici araçları, görev zamanlayıcıları, başka makineler ve üretim kapsamı doğrulanmadı. Pencere öncesinde her tüketicinin sahibi, named ACL hesabı ve kaynak dosyası değer yazdırmadan envanterlenir.
- **`default` gereksinimi.** Mevcut uygulama hesapları `default` kullanmıyor. Gözlenen kalıcı bağımlılık Docker sağlık kontrolü ve mevcut başlangıç yapılandırması. Bu bağımlılık adlandırılmış probe'a taşınıp diğer yetkili tüketiciler doğrulanınca hedef durum `default off`. Otomasyonun desteklemediği bir tüketici bulunursa geçiş durdurulur ve tüketici adlandırılmış, en az yetkili bir hesaba geçirilir.

## 4. Rotasyon işlemleri

1. **Onay ve izole prova.** Container kimliği, mevcut digest, loopback portu, data mount ve bakım kapsamını tekrar teyit et. Aday Redis yapılandırmasını mevcut **aynı image digest** ile yeni sentetik ortamda başlat. Redis komut satırı yalnız `redis-server` ve config dosyası yolunu içerir. Config ACL dosyasını kullanır. `--requirepass` ve container'a verilen parola ortam değişkeni çıkarılır. Ayrı sağlık hesabı yalnız PING ve gereken bağlantı el sıkışması yetkilerine sahip olur. Probe, yalnız kendisinin okuyabildiği dosyadan parolayı işlem içinde alır. [Depodaki secret dosyası örneği](../../deploy/production-example/compose.yml) · [Redis ACL yönetimi](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/).
2. **Yeni gizli değerler ve bağımsız yönetim erişimi.** Onaylı bakımda her yeni hesap için ayrı en az 32 bayt OS CSPRNG ile değer üret. Örneğin `secrets.token_urlsafe(32)` sonucu doğrudan süreç belleğinde tutulur ve yalnız korumalı secret kaynağına atomik yazılır. ACL dosyasında Redis SHA-256 verifier kuralları kullanılır. Verifier içeren dosya da hassas kabul edilir. Windows'ta kullanıcı/SYSTEM ile sınırlandırılmış özel dizin, container tarafında yalnız gerekli UID erişimi ve gerçek mount izinleri doğrulanır. Parola argv, Compose render çıktısı, log, Git veya yedek manifestine girmez. Bu hazırlıkta canlı kullanım için yeni parola üretilmedi.
3. **Adlandırılmış bakım hesabını doğrula.** Mevcut operatör kanalı üzerinden yalnız onaylı pencere için ayrı bir yönetim kimliği aç. Salt okunur gözlem ile ACL/persistence değişiklik yetkilerini ayır. Değişiklik kimliğine onaylı görev için gereken ACL alt komutları, oturum kapatma ve persistence alt işlemleri verilir. ACL yazma yetkisi kendi başına yüksek riskli olduğundan bu hesap kalıcı servis kullanıcısı olmaz. Yeni bağımsız TCP oturumunun ve korumalı kurtarma yolunun çalıştığı görülmeden `default` erişimine müdahale edilmez.
4. **İşleri durdur ve eski erişimi kes.** Producer, consumer ve Redis'e yazabilen API trafiğini tahliye et. Zamanlanmış yeniden bağlanmaları önle ve işlemde iş kalmadığını doğrula. Adlandırılmış yönetim oturumundan `default` hesabını kapat, parola kayıtlarını temizle ve etkin yetki kurallarını güvenli hedef duruma getir. Özel hesap silinmez. `off` mevcut oturumları kapatmadığından yalnız `default` oturumları kullanıcı filtresiyle sonlandırılır. API/worker hesapları korunur. Etkin ACL durumunun güvenli biçimde diske yayımlandığını ve eski değerle yeni TCP bağlantısının **kimlik doğrulama hatası** aldığını doğrula. Mevcut Docker healthcheck yeni config ile değiştirilene kadar başarısız olabilir. Planlanan bu ara durum, uygulama PING/readiness ve bakım hesabıyla ayrı gözlenir. [Redis ACL SETUSER ve oturum davranışı](https://redis.io/docs/latest/commands/acl-setuser/) · [Redis ACL SAVE](https://redis.io/docs/latest/commands/acl-save/).
5. **Yedek ve güvenli yeniden başlatma.** Bölüm 5 ve 6'daki kuyruk/yedek/restore kontrolleri geçince, aynı Redis digest ve aynı doğrulanmış volume ile yalnız Redis container'ını şifreyi argv/env'e yerleştirmeyen config ve adlandırılmış sağlık kontrolü kullanarak yeniden oluştur. Etkin ACL dosyasını Redis'in çalışma hesabıyla yazması gerekiyorsa ACL SAVE için atomik yazmaya uygun korumalı yol prova edilir. Salt okunur ACL mount'unda güncellemeler korumalı kaynak dosya değişimi ve doğrulanmış yükleme akışıyla yapılır. Compose kapsamı Redis ile sınırlı tutulur. Eski parolalı container tanımı kurtarma başlangıcı olarak kullanılmaz.
6. **Bağlantıları yenile.** Yeni Redis üzerinden named healthcheck, API ve worker kimliklerini sınayarak yeniden aç. API ve ilgili worker süreçlerinin Redis havuzlarını kontrollü biçimde yenile, frontend'in mevcut bağlantısını doğrula. Stream/PEL eşitliği ve sağlık kontrolleri geçince yazıcılar kademeli açılır. Geçici bakım kimliğinin kapsamı kapatılır ya da onaylı, süreli kurtarma erişimine alınır. Olay credential'ını barındıran eski container metadata'sı ve erişim kayıtları, onaylı delil saklama prosedürüne göre ele alınır.

## 5. Veri bütünlüğü önkoşulları

| Salt okunur R9A ölçümü | Sonuç |
| --- | --- |
| Keyspace ve stream | `INFO keyspace` dolu DB göstermedi, DB 0 key sayısı 0. Birincil stream bulunmadı. Ölçümde stream ve PEL kaydı 0. |
| Client durumları | R9A probu hariç iki API bağlantısı. `default` veya worker bağlantısı ve bloklu stream okuyucu görülmedi. Bu bir anlık ölçüm. |
| AOF | Etkin, `appendfsync everysec`, son rewrite ve yazma durumları `ok`. Rewrite çalışmıyor veya planlı görünmüyordu. Current/base boyutu 89 bayt. Multipart manifest mevcut. |
| RDB | Zamanlanmış RDB kuralları etkin. `dump.rdb` mevcut, 89 bayt, dosya değişiklik zamanı **27 Kasım 2026 18:11:33 +03:00**. Son BGSAVE durumu `ok`, ölçümde bildirilen son kayıttan beri değişiklik 0. Dosyanın varlığı güncel restore kanıtı sağlamıyor. |
| ACL dosyası | Canlı config `/data/agnobet-users.acl` kullanıyor. Üç hesap durumu salt okunur sorgulandı. Dosya değeri ve verifier'lar çıktı olarak kaydedilmedi. |

Onaylı pencerede bu ölçümler yeniden alınır. Producer/consumer ve API yazıları durduktan sonra ilgili tüm DB'ler için key sayısı ve TTL kapsamı, stream baş/son kimlikleri ve uzunluğu, gruplar, consumer sahipliği, teslim konumu ve PEL kimlikleri/sayıları referanslanır. İçerik referansı gerekiyorsa yalnız korumalı kanıtta hash kullanılır. Zamana bağlı TTL farkları ayrı kaydedilir. Devreye alınacak bakım penceresinde `BGREWRITEAOF` tamamlanır. Planlı/çalışan rewrite bayrakları sıfır, ilgili son iş `ok`, yazma/flush sağlıklı ve yeni manifestin oluştuğu doğrulanır. Ayrı tamamlanmış RDB yedeği alınır. Manifest ve tüm AOF parçaları, RDB ve kısıtlı ACL/config referansı hash'lenerek ayrılmış dizinde tutulur. Backup doğrulaması yeni izole Redis dizininde gerçekleştirilir.

R8'in ilk AOF kopyasında iki digest de üç stream girdisini açmış, bir PEL kaydını geri getirmemişti. Aynı fixture'ın RDB restore'u ve yazarlar durdurulup AOF rewrite tamamlandıktan sonraki aday/geri dönüş restore'ları **3 stream girdisi / 1 PEL** ile geçti. R9A kararı canlı veriyi yerinde tutar ve penceredeki yeni backup üzerinden eşitlik ister. [R8 restore ve rollback kanıtı](PHASE_5C_R8_REPORT.md#6-postgresql-ve-redis-geçiş-hazırlığı) · [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

## 6. Test ve rollback planı

| Kapı | Kabul ölçütü |
| --- | --- |
| Sentetik başlangıç provası | Aynı Redis digest'i, ayrı veri yolu ve loopback veya ağsız test. Redis argv ve kalıcı container ortamında parola yok. ACL, dosya izinleri, adı belirtilen bağlantılar ve restart sonrasında erişimler doğru. |
| İzole backup restore | Geçerli AOF manifesti, parçalar, RDB ve korunan ACL ile ayrı temiz veri yolunda başlangıç. Stream/consumer/PEL ve veri hash eşitliği. Dosya/veri farkı veya şüpheli TTL farkı bakım kapısını durdurur. |
| Credential negatif testi | Eski değer yeni TCP oturumunda açık auth hatası alır. Parolasız bağlantı korumalı komut çalıştıramaz. `default` için eski oturum kalmaz. Bu kontroller yeniden başlatmadan sonra tekrarlanır. |
| Named kullanıcı ve uygulama sağlığı | Probe PING ve Docker healthy. API named PING, izinli okumalar, izole yetki retleri; worker named PING ve kendi namespace yetkisi. API `/health/live` ve `/health/ready`, gerektiğinde frontend ve worker smoke. Bakım sonrasındaki readiness tüm bağımlılıklarını kendi normal koduyla okur. |
| Yazıları açma | Yeniden başlatma sonrası yeni iş kabulü kapalıyken stream/PEL/rol mutabakatı ve named süreç bağlantıları eşleşir. Ardından kademeli açılış ve queue/ACL hatası izlemesi yapılır. |

**Geri dönüş tetikleri.** Yönetim erişimi, sağlık, named ACL, eski parola reddi, yedek bütünlüğü, stream/PEL eşitliği veya onaylı süre hedeflerinden biri geçmezse yazılar kapalı kalır. Bağımsız named kurtarma erişimi ile ACL/config düzeltilir. Gerekirse aynı eski image digest'i, doğrulanmış mevcut volume ve **temiz başlangıç config/ACL** ile açılır. Açığa çıkmış değeri kabul eden eski ACL, ortam veya komut satırı geri getirilmez. Veri şüphesinde mevcut volume inceleme için ayrılır. Doğrulanmış yedek ayrı hedefe restore edilir, mutabakat ve ikinci açık onaydan sonra bağlantılar o hedefe alınabilir. Yazılar tekrar açıldıysa yeni kayıtlar ve PEL için uzlaştırma olmadan eski kopyaya dönülmez.

## 7. Kullanıcı onayı gerektiren adımlar

1. Bakım penceresi, etkilenen API/producer/consumer listesinin ve tahliye/geri dönüş süresinin onayı.
2. Yeni named yönetim ve probe erişiminin oluşturulması, ACL/secret kaynaklarının kalıcı değiştirilmesi, `default` hesabının kapatılması ve yalnız ilgili oturumların sonlandırılması.
3. Canlı backup/rewrite ve ayrı hedefte gerçek verinin restore provası, sadece Redis container'ının yeniden oluşturulması, ilgili uygulama bağlantılarının yenilenmesi ve kontrollü rollback.

R9A salt okunur Redis envanteri ve bu planla tamamlandı. Canlı parola, ACL, Redis süreci, kullanıcı bağlantıları ve volume değiştirilmedi. PostgreSQL üzerinde işlem yapılmadı. Git commit veya push yapılmadı.

**REDIS ROTATION PLAN READY — EXPLICIT USER APPROVAL REQUIRED**
