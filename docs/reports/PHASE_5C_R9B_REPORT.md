# AğNöbet — Phase 5C-R9B Redis güvenlik düzeltmesi

**Tarih** 28 Kasım 2026  
**Phase 5C** BLOCKED  
**Production** NO-GO  
**Yerel v1.0 hedefi** 28 Aralık 2026

## 1. Geliştirilen değişiklikler

R9A olay ve rotasyon planı, Phase 5B ACL sınırları, secret yönetimi, R8 AOF/RDB/PEL provaları ve Phase 5C kapanış matrisi temel alındı. R9B, Redis-only bir Compose tanımı, dosya tabanlı Redis yapılandırması, credential volume hazırlayıcısı ve tekrarlanabilir sentetik rehearsal ekledi. Mevcut Compose ve ACL override dosyaları çalışma ağacında korundu. [R9A](PHASE_5C_R9A_REDIS_ROTATION_PLAN.md) · [R8](PHASE_5C_R8_REPORT.md) · [Kapanış matrisi](PHASE_5C_CLOSURE_GAP_MATRIX.md).

- [Redis-only Compose](../../docker-compose.redis-secure.yml) yalnız Redis'i tanımlar. Açıkça seçilen yerel image digest, loopback portu, mevcut veri volume'ü ve ayrı credential volume'ü alır. Container `999:1000`, salt okunur root, kapalı capabilities, `no-new-privileges` ve salt okunur credential mount ile açılır. Redis argv yalnız program ve config yoludur.
- [Redis yapılandırması](../../deploy/local-redis/redis.conf) eski geliştirme persistence davranışını açıkça tanımlar. AOF ve `everysec` fsync, RDB zamanlama kuralları ve named ACL dosyası kullanılır.
- [Credential hazırlayıcısı](../../scripts/phase5cr_redis_secure.py) tam iki mevcut adlandırılmış uygulama ACL kaydını doğrular, kuralları aynı sırayla korur ve yalnız yeni bir credential volume'üne yazar. [Sentetik prova](../../scripts/phase5cr_redis_rehearsal.py) güvenli kullanım, restart, ayrı restore, rollback ve gerçek API readiness'i yeniden üretir.

Canlı salt okunur incelemede `agnobet-redis-1`, 8.2.11, `127.0.0.1:6380`, `agnobet_redis-data` ve image `sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` doğrulandı. Açığa çıkan `default` parolası hâlâ geçerliydi. İki named hesabın etkin ACL kayıtları diskteki kayıtlarla ve hazırlayıcının doğrulamasıyla eşleşti. AOF etkin ve anahtar bulunan DB yoktu. Bu ölçümler canlı bakım penceresinde tekrar alınmalı.

## 2. Healthcheck ve ACL

- `default` kapalı, parola kayıtları ve anahtar/kanal izinleri temiz, komut yetkileri kapalı.
- `agnobet_health_v1` yalnız `PING` komutuna izin verir. Sağlık kontrolü secret dosyasını her çalışmada okur. `REDISCLI_AUTH` yalnız `redis-cli` alt sürecinin geçici ortamında bulunur. `PONG` sonucu tam eşleşme olduğunda Docker health geçer.
- `agnobet_api_v1` ve `agnobet_worker_v1` için canlı cutover, doğrulanan mevcut ACL satırlarını ve parola verifier'larını korur. API ve worker, Redis yönetimi veya ACL değişiklikleri için kullanılmaz. Sentetik prova ayrı ve kapsamı sınırlandırılmış bir test bakım kimliği kullanır. Hazırlayıcının normal çıktısı bu test hesabını içermez. [Phase 5B ACL](../../scripts/phase5b_redis_acl.py) · [Redis ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/).

## 3. Secret saklama ve dosya izinleri

Hazırlayıcı probe parolasını `secrets.token_urlsafe(32)` ile üretir. ACL sunucu tarafında yalnız SHA-256 verifier içerir. Probe parolası ayrı dosyada tutulur. İki içerik Docker'a stdin üzerinden, ağsız geçici hazırlama container'ında aktarılır. Dizin `0700`, iki dosya `0600`, sahip `999:1000`. Redis ve healthcheck bu volume'ü salt okunur kullanır. Başka bir UID'nin okuma reddi de sınanır. Docker yönetim erişimi bu volume için güven sınırıdır.

Redis parolaları Compose `.env` alanlarına, Docker container komutuna veya kalıcı container ortamına konulmaz. Üretim veya canlı credential bu tur için hazırlanmadı. Eski canlı container metadata'sı R8'de açığa çıkan değeri içermeye devam ediyor. [Secret yönetimi](../architecture/secret-management.md).

## 4. İzole test sonuçları

| Kontrol | Sonuç |
| --- | --- |
| Legacy negatif/pozitif | Sentetik eski `default` parolası legacy ortamda kabul edildi. Güvenli ortamda ve restart sonrasında aynı değer ile anonim bağlantı reddedildi. |
| ACL ve healthcheck | `default` kapalı ve parola kaydı yok. Named health PING ve Docker health geçti. Health için stream ve INFO reddedildi. |
| API ve worker | Named bağlantılar ve stream okuma geçti. API'nin kendi auth key sayacı çalıştı, stream yazması reddedildi. Worker stream'e yazdı ve kayıt teslim aldı. İki hesap da ACL yönetiminde reddedildi. |
| Secret alanları ve izinler | Docker command/environment ve config alanlarında sentetik secret bulunmadı. Salt okunur mount ve `999:1000:700/600` izinleri doğrulandı. Başka UID dosyaları okuyamadı. |
| API HTTP sağlığı | Gerçek uygulama `/health/live` ve `/health/ready` için **200 / 200**. Ayrı sentetik PostgreSQL ve Redis bağımlılıkları `up`. |
| Tam çalışma | Beş izole Redis instance'ı, güvenli instance için bir Docker restart, üç bağımsız restore. `run-04` çıkış kodu 0. Ruff lint PASS. |
| Plan render | Sadece Redis, loopback 6380, onaylanacak harici veri mount'u ve parola env/argv alanı yok. `docker compose config` çalıştırıldı. |

İlk denemelerde redis-py'nin `INCRBY` komutuna ihtiyacı, doğrulayıcının yazılabilir kontrol kopyası talebi ve negatif AUTH sırasında istemcinin erken bağlanması ortaya çıktı. Sentetik ACL ve test akışı düzeltildikten sonra tam prova sıfır çıkış koduyla geçti. Gerçek named ACL kuralları ve açığa çıkan değerin izole aday reddi için ayrı doğrulama sonucu aşağıda.

Ayrı doğrulamada canlı iki named ACL satırının kuralları aynen alındı, verifier'lar yalnız sentetik değerlerle değiştirildi ve CLI ile yeni test volume'üne hazırlandı. İki hesap ayrı Redis'te PING/stream okuma testini geçti, ACL yönetimi reddedildi. R8'de açığa çıkan gerçek değer yalnız bellekte tutulup **izole** Redis'te denendi ve `AuthenticationError` ile reddedildi. Docker config alanlarına ek olarak izole Redis PID 1'in argv/env içeriğinde health veya test parolaları bulunmadı.

## 5. AOF, RDB ve PEL bütünlüğü

R8 deneyindeki PEL kaybı nedeniyle prova, API ve worker yazıcılarını kapattıktan sonra AOF rewrite'ın sayaç ilerlemesini, planlı/çalışan durumun sona ermesini ve yazma sonucunu bekliyor. RDB ayrıca oluşturuluyor. Durdurulan kaynakta multipart AOF manifestindeki dosya takımı ve backup SHA-256 değerleri karşılaştırılıyor. `redis-check-aof` salt okunur girdinin tmpfs kopyasında ve `--fix` olmadan çalıştırılıyor. Bu araç doğrulama sırasında dosyayı yazma kipinde açtığı için orijinal yedeğe doğrudan verilmedi. `redis-check-rdb` aynı kopyada çalışıyor ve yedek hash'leri değişmeden kalıyor. [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) · [BGREWRITEAOF](https://redis.io/docs/latest/commands/bgrewriteaof/).

Canlı Redis'te AOF rewrite, veri hareketi veya restore başlatılmadı.

## 6. Restart ve rollback

Legacy ve güvenli instance sıralı olarak aynı **sentetik** veri dizinini kullandı. Güvenli Compose restart'ından önce ve sonra veri/ACL hash'leri eşleşti. Başlangıç ve yeniden başlatmada Docker health ve named erişimler geçti.

Yedek ayrı veri kopyalarına açıldı. Yamalı Redis digest'i, eski digest ile güvenli rollback ve RDB-only restore üçü de **3 stream girdisi / 1 PEL** ve aynı ACL/veri hash'lerini verdi. Hash, stream alanları, group konumu, PEL mesaj kimliği, consumer ve teslim sayısı ile test anahtarının değerine bağlandı. Bekleme süresi gibi zamanla değişen alan karşılaştırmaya alınmadı. Güvenli ACL dosyası ayrı, izinli credential backup volume'üne kopyalandı ve restore'larda bu kopya kullanıldı. Eski digest rollback'inde açığa çıkmış erişimi temsil eden sentetik parola reddedildi.

Ayrı doğrulama ortamları ve test volume'leri canlı Redis'ten bağımsızdır. Canlı PostgreSQL kullanılmadı veya değiştirilmedi. API smoke yalnız yeni, ayrı loopback portunda, tmpfs verili sentetik PostgreSQL ve izole Redis ile çalıştırıldı.

## 7. Canlı geçiş için kalan koşullar ve komutlar

Aşağıdaki işlemler **onaydan sonra** uygulanır. Saat ve süre bütçesi, etkilenen istemci listesi, bağımsız named yönetim kanalı ve geri dönüş sahibi kaydedilir. Docker project ve container ID, kaynak volume, mevcut digest ve port yeniden teyit edilir. Kalıcı uygulama ve masaüstü başlatıcısının onaylı Redis-only Compose tanımını kullanması sağlanır. Eski Compose akışıyla izinsiz yeniden oluşturma engellenir.

1. Yeni credential volume adını belirle. Etkin named ACL kurallarının dosyadaki iki kayıtla aynı olduğunu yetkili salt okunur oturumda tekrar karşılaştır. Fark varsa dur. Korunan shell'de yalnız bu iki kayıt hazırlayıcı stdin'ine aktarılır. Pipe, ACL satırlarını terminale veya loga yönlendirmez. Değişkenler sadece metadata taşır.

   ```powershell
   $Image = 'redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95'
   $CredentialVolume = 'agnobet-redis-secure-credentials-<onayli-benzersiz-kimlik>'
   docker exec agnobet-redis-1 awk '$1 == "user" && ($2 == "agnobet_api_v1" || $2 == "agnobet_worker_v1")' /data/agnobet-users.acl |
     .\.venv\Scripts\python.exe -m scripts.phase5cr_redis_secure --image $Image --volume $CredentialVolume
   ```

   Yeni volume önceden bulunmamalı. Geçiş için parola içermeyen ayrı Compose env dosyasında `AGNOBET_REDIS_SECURE_IMAGE=$Image`, `AGNOBET_REDIS_SECURE_PORT=6380`, `AGNOBET_REDIS_SECURE_DATA=agnobet_redis-data` ve `AGNOBET_REDIS_SECURE_CREDENTIALS=$CredentialVolume` değerlerini çözülmüş hâlleriyle kaydet. Render'da yalnız Redis, tek data mount, salt okunur credential mount ve mevcut digest görülmeli.
2. R9A'daki named bakım oturumunu onaylı güvenli istemciden hazırla. Producer, consumer ve Redis'e yazabilen uygulama işlemlerini tahliye et. Keyspace, stream/PEL, ACL, producer/consumer oturumu ve persistence referansını al. `ACL SETUSER default off resetpass resetkeys resetchannels -@all`, ardından `CLIENT KILL USER default`, yalnız adlandırılmış bakım oturumundan yürütülür. Yeni TCP oturumunda eski parolanın auth hatasıyla reddedildiği doğrulanır. Mevcut writable ACL kaynağında güvenli durum mümkünse `ACL SAVE` ile kalıcılaştırılır ve doğrulanır. Bu adım geçmezse eski argv/env ile container restart yapılmaz.
3. Yetkili bakım istemcisinden `BGREWRITEAOF` ve tamamlandığı doğrulandıktan sonra `BGSAVE` çalıştır. Güvenli AOF manifesti ve parçaları, RDB, named ACL ve config kaynakları hash'lenmiş korumalı yedeğe alınır. Onaylı, ayrı volume veya dizinde restore ve eski credential reddi geçmeden canlı geçiş komutu çalıştırılmaz. R9A rollback eşikleri ve yazı uzlaştırma koşulları geçerli.
4. Pencere devam ederken aşağıdaki komutlar yalnız Redis hizmetini hedefler. Operatör, onaylı env dosyasını içeren `$CutoverEnv` değişkenini ve proje adını doğrular. Container ID ve veri mount geçiş öncesi ve sonrası kıyaslanır.

   ```powershell
   docker compose -p agnobet --env-file $CutoverEnv -f docker-compose.redis-secure.yml config --quiet
   docker compose -p agnobet --env-file $CutoverEnv -f docker-compose.redis-secure.yml up -d --no-deps --no-build --pull never --force-recreate redis
   docker compose -p agnobet --env-file $CutoverEnv -f docker-compose.redis-secure.yml ps redis
   ```

   Named sağlık/API/worker bağlantıları, eski parola için açık auth reddi ve sıfır `default` oturumu, hazır olma ve veri/PEL eşitliği yazılar açılmadan doğrulanır. API/worker havuzları onaylı sırayla yenilenir. AOF, ACL veya readiness farkında yazılar kapalı tutulur. Rollback, eski image digest'i ve güvenli config/credential volume ile yapılabilir. Açığa çıkmış değer tekrar etkinleştirilmez. Gerçek yedek gerekiyorsa ayrı hedefte açılır ve yeni yazılar için uzlaştırma yapılır.

## 8. Kullanıcı onayı gerektiren kesin işlemler

- Canlı named bakım erişimine, ACL ve secret kaynaklarının hazırlanmasına, `default` erişiminin iptali ve ilgili bağlantıların sonlandırılmasına açık yetki.
- Yazarların durdurulması, canlı AOF rewrite/RDB backup, gerçek verinin ayrı hedefte restore provası ve onaylı rollback penceresi.
- Yalnız Redis container'ının yeniden oluşturulması, uygulama bağlantılarının yenilenmesi, yazıların yeniden açılması ve gerekirse geri dönüş.

Bu turdaki Redis incelemesi salt okunurdu. Canlı parola, ACL, oturum, container ve veri volume'ü değişmedi. PostgreSQL üzerinde canlı işlem, production deploy, public ingestion, ağ yakalama, Git commit/push veya Phase 5D başlangıcı yapılmadı.

## 9. Git diff

R9B başlangıcındaki 98 değişmiş veya izlenmeyen dosya SHA-256 ile korundu. Bu tur dört kod/yapılandırma dosyası ve bu rapor eklendi. Mevcut HEAD `79cc26c4262885b2e0171070c6e83d14624bcea8`, index boş. İzole kanıtlar ve backup hash'leri repo dışındaki `%LOCALAPPDATA%/AgNobet/phase5c-r9b-20261128` dizininde. `git diff --check` geçti. Canlı Redis container kimliği, başlangıç zamanı, mevcut image ve veri mount'u eşleşti.

## 10. Yerel v1.0 etkisi

28 Aralık hedefi için Redis yapılandırmasının geliştirme ve izole prova adımı bu rapora bağlandı. Canlı yerel güvenlik kapısı, ayrı bakım onayı ve başarılı cutover kaydı bekliyor. Açığa çıkan credential hâlâ aktif. Redis geçişi tamamlanana kadar yerel v1.0 kabulünde bu açık madde görünür kalır. Phase 5C ve üretim kararları ayrı kapılara bağlıdır.

**R9B ISOLATED VALIDATION PASSED — LIVE CUTOVER REQUIRES APPROVAL**
