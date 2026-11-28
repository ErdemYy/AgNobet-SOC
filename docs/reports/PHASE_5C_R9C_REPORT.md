# AğNöbet — Phase 5C-R9C yerel Redis credential iptali ve güvenli geçiş

**Tarih** 28 Kasım 2026  
**Hedef** 28 Aralık 2026 yerel v1.0  
**Phase 5B** ACCEPTED/CLOSED  
**Phase 5C** BLOCKED  
**Production** NO-GO

## 1. Başlangıç durumu

Git `main` ve HEAD `79cc26c4262885b2e0171070c6e83d14624bcea8`. R9A planı, R9B izole doğrulaması, R8 AOF/PEL kanıtı ve kapanış matrisi incelendi. Redis **8.2.11**, Docker project `agnobet`, servis `redis`. Sağlıklı container `agnobet-redis-1` yalnız `127.0.0.1:6380` üzerinde yayımlanıyordu. AOF etkin ve yazma sağlıklıydı. Açığa çıkan `default` parolası başlangıç TCP probunda kabul edildi. Named API ve worker kimlikleri ayrı ve çalışıyordu. [R9A](PHASE_5C_R9A_REDIS_ROTATION_PLAN.md) · [R9B](PHASE_5C_R9B_REPORT.md) · [R8](PHASE_5C_R8_REPORT.md).

Host ve Docker peer envanteri kapsamındaki `agnobet_default` ağında yalnız AğNöbet Redis ve PostgreSQL vardı. Portlarda çalışır API/frontend, eşleşen AğNöbet ingest/worker/detector/correlator süreci veya kaydı bulunan etkin geliştirme görevi görülmedi. Salt okunur Redis bağlantı envanterinde doğrulama oturumu dışında açık istemci yoktu. Bu kontroller named bakım hesabı eklenmeden ve `default` iptal edilmeden önce tekrarlandı. Durdurulması gereken aktif yazıcı bulunmadı. Açık Redis oturum sayısı ve PEL kaydedildi. Kalıcı uygulama oturumları toplu olarak sorgulanmadı veya iptal edilmedi.

## 2. Kullanıcı onayının kapsamı

Onay, yalnız yerel AğNöbet Redis yazıcı yönetimi, Redis yedek ve izole restore, credential/ACL hazırlığı, açığa çıkan erişimin iptali, aynı image ile yalnız Redis container'ının yeniden oluşturulması ve güvenli geri dönüşü kapsıyordu. PostgreSQL yönetimi, üretim, diğer Docker projeleri, başka sırların değiştirilmesi ve Redis sürüm yükseltmesi kapsam dışındaydı. Onaylanan R9B Compose dosyası ve credential hazırlayıcısı kullanıldı.

## 3. Container ve volume kimlikleri

| Nesne | Önce | Sonra |
| --- | --- | --- |
| Redis container ID | `ec71c7f5061bf2172424f2374084821fcc4a416ef5a72f3ed51ebb14e8b82669` | `4baae42217c76eb96340dc0f3beb5dc016b7d22f9a059832d0b6fc497504586e` |
| Redis image SHA-256 | `da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` | Aynı |
| Veri volume'ü | `agnobet_redis-data` → `/data` | Aynı |
| Host yayını | `127.0.0.1:6380` | Aynı |
| Credential volume | — | `agnobet-redis-secure-credentials-r9c-d7154360753a`, salt okunur |

Redis-only Compose render'ında tek servis, sabit image, harici mevcut data volume ve ayrı salt okunur credential volume doğrulandı. PostgreSQL bağımlılığı yoktu. Yeniden oluşturma yalnız `redis` için `--no-deps --no-build --pull never` ile yürütüldü. [Redis-only Compose](../../docker-compose.redis-secure.yml) · [Redis config](../../deploy/local-redis/redis.conf).

## 4. Credential ve ACL değişiklikleri

- Mevcut named API ve worker ACL satırları çalışır Redis ve disk kaynağında karşılaştırıldı. İki satır staged volume'e aynen taşındı. Etkin kurallar ve named TCP erişimi restore kopyalarında ve canlı geçiş sonrasında eşleşti. İki parolada rotasyon yapılmadı.
- R9B hazırlayıcısıyla yeni, benzersiz credential volume oluşturuldu. Health ve named gözlem parolaları OS CSPRNG ile üretildi. Geçici named bakım erişimi canlı Redis üzerinde bağımsız oturumla doğrulandı, yedek/rewrite ve iptal işlemlerinde kullanıldı. Güvenli Redis ACL dosyasında geçici yazma yetkili bakım hesabı bulunmuyor.
- Named `agnobet_r9c_observer` hesabı Redis bağlantı, veri ve ACL mutabakatı için salt okunur kullanıldı. Rewrite isteği reddedildi. Credential, proje dışı Windows ACL korumalı dizinde tutuluyor. Dosyanın sahibi olan operatör ve SYSTEM bu koruma sınırında. Redis yönetim değişiklikleri için Docker'daki korumalı credential hazırlama yolu ayrı yönetim sınırı olarak kalıyor.
- Açığa çıkan `default` hesabı reset edilip kapatıldı. Sadece `default` kullanıcı filtresiyle oturum kapatma çalıştırıldı. `0` etkin oturum bulundu. `ACL SAVE` sonrası eski diskteki `default` satırı kapalı ve parola kaydı yoktu. Bu kontrol, eski pozitif başlangıç probu ile aynı port üzerinde yapıldı. [Redis ACL SETUSER](https://redis.io/docs/latest/commands/acl-setuser/) · [Redis ACL SAVE](https://redis.io/docs/latest/commands/acl-save/).

## 5. Yeni healthcheck

Docker health **healthy**. `agnobet_health_v1` PING verdi, INFO ve stream erişimi reddedildi. Sağlık secret'ı dosyadan okunuyor. Redis komutu yalnız `redis-server /etc/redis/agnobet.conf`. Docker container config ve Redis PID 1 argv/env bellekte karşılaştırıldı. Eski veya yeni parolalar ve named uygulama parolaları bulunmadı. ACL ve health dosyaları `0600`, üst dizin `0700`, sahip `999:1000`. Ayrı UID okuma probu reddedildi.

## 6. AOF, RDB ve restore

1. Başlangıçta AOF yazma, son rewrite ve RDB durumu sağlıklıydı. Bakım oturumuyla `BGREWRITEAOF` tamamlandı. Ardından `BGSAVE` tamamlandı. İki işlem de sayaç ilerlemesi ve sağlıklı sonuçla doğrulandı.
2. Canlı veri volume'ü salt okunur bağlanarak BGSAVE/RDB ve multipart AOF manifesti ile iki dosya korumalı dizine kopyalandı. Arşiv SHA-256 `d6bece95b7f7ab139f2813b0a610e8c934853a79ec57c00b47af134c962098f2`. Manifest ve tüm parçalar doğrulandı. `redis-check-aof` ve `redis-check-rdb` ayrı tmpfs kopyasında, `--fix` kullanmadan geçti. Orijinal yedek hash'leri aynı kaldı.
3. AOF ve RDB-only kopyaları ayrı izole Redis örneklerinde, aynı image ve yeni güvenli ACL ile açıldı. Ayrı Docker Compose projeleri ve yerelde ayrılmış geçici portlar kullanıldı. ACL dosyası, named rol ve veri eşitliği geçti. Canlı verinin üzerine restore uygulanmadı. Yedek, açığa çıkan parola verifier'ı olan eski ACL dosyasını taşımıyor. Güvenli ACL dosyasının ve iptalden sonra legacy ACL dosyasının dosya bütünü SHA-256 değerleri özel kanıtta kayıtlı.

R8'in ilk AOF kopyasındaki PEL kaybı nedeniyle bu sefer yazıcı yokluğu, tamamlanmış rewrite ve ayrı RDB restore'u kesim önkoşulu olarak uygulandı. Gerçek veri kaybı tetiklenmedi ve canlı rollback gerekmedi. Eski parolayı geri getirmeyen kurtarma yolu, aynı image ve güvenli credential volume ile yapılan iki ayrı restore üzerinden doğrulandı. [R8 Redis prova kanıtı](PHASE_5C_R8_REPORT.md#6-postgresql-ve-redis-geçiş-hazırlığı) · [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

## 7. Keyspace, stream, PEL ve veri hash'i

| Durum | DB kapsamı | Anahtar | Stream | Girdi | Consumer group | PEL |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rewrite öncesi canlı kaynak | 16 | 0 | 0 | 0 | 0 | 0 |
| Yedek sonrası kaynak | 16 | 0 | 0 | 0 | 0 | 0 |
| İzole AOF restore | 16 | 0 | 0 | 0 | 0 | 0 |
| İzole RDB-only restore | 16 | 0 | 0 | 0 | 0 | 0 |
| Canlı güvenli Redis | 16 | 0 | 0 | 0 | 0 | 0 |
| Uygulama smoke testi sonrası canlı Redis | 16 | 0 | 0 | 0 | 0 | 0 |

Kanonik veri SHA-256 her aşamada `4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945`. Bu hash boş keyspace'in karşılaştırmasıdır. Dolu stream/PEL kapsamındaki önceki R9B kanıtı 3 stream girdisi ve 1 PEL ile ayrı bir sentetik testtir. Canlı veri volume'ü korunarak AOF ve RDB sağlık göstergeleri geçiş sonrasında tekrar doğrulandı.

## 8. Eski parola reddi

R8'de açığa çıkan gerçek değer yalnızca yetkili süreç belleğinde işlendi. İptalden sonra önce aynı eski container'da, sonra yeniden oluşturulan canlı container'da yeni TCP oturumu `AuthenticationError` verdi. `default` kapalı, eski parola kaydı yok ve `default` istemci sayısı sıfır. Parolasız yönetim reddedildi. Named API ve worker PING geçti, yönetim ve `CONFIG GET` reddedildi. Verifier ve parola değerleri rapor, Git veya terminal kayıtlarına aktarılmadı.

## 9. API ve frontend

Başlangıçta API ve frontend çalışmıyordu. Redis geçtikten sonra mevcut masaüstü başlatıcısı ile yalnız smoke süresince açıldılar. Doğrudan API liveness/readiness ve frontend BFF readiness **HTTP 200**, Redis ve PostgreSQL `up`. Edge tarayıcıda anonim `/sensors` isteği girişe yönlendi. Yetkili test hesabıyla login **200**, sensör yönetimi sayfası hazır ve sensör API **200**. Logout sonrası `/api/v1/auth/session` **401** döndü.

İlk smoke sarmalayıcısı launcher hazır olduktan sonra tamamlanmadı. Yalnız o sarmalayıcı durduruldu ve HTTP kontrolleri zaman sınırlı bağımsız isteklerle tekrarlandı. Test bitince PID ve başlangıç zamanı doğrulanan geçici API/frontend süreçleri kapatıldı. Başlangıçta aktif yazıcı bulunmadığından yeniden açılacak iş yoktu.

## 10. PostgreSQL bütünlüğü

PostgreSQL container ID `9456873de9dec87607a8f82315a1961fa10e0f691c38a55696d1e0e0e493db65`. Image SHA-256 `ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`, volume `agnobet_postgres-data`, başlangıç zamanı **28 Kasım 2026 16:58:51 +03:00**. Bu metadata geçiş öncesi ve sonrası eşleşti. PostgreSQL yönetim işlemi, doğrudan SQL, migration, restart veya upgrade uygulanmadı. Uygulama doğrulaması, PostgreSQL'e normal readiness ve yetkili test oturumu akışı üzerinden ulaştı.

## 11. Git ve dosya bütünlüğü

Başlangıçtaki 103 mevcut değişmiş/izlenmeyen dosya SHA-256 ile karşılaştırıldı ve **103/103** aynı kaldı. Yalnız bu rapor eklendi. Son durum 36 değiştirilmiş ve 68 izlenmeyen dosya, index boş, HEAD aynı. `git diff --check` geçti. R9B kaynakları, önceki raporlar ve volume'ler korundu. Secret ve geri yükleme kanıtı repo dışında. Commit, push, production deploy, public ingestion ve canlı ağ yakalama yapılmadı.

## 12. Açık riskler

- Yerel aktif Redis `default` riski kapandı. R8 olay kaydı ve tarihsel credential içeren artefact'lar ayrı güven sınırında kalır. Legacy Compose veya geçmiş config ile yeniden oluşturma eski secret içerebilir. Onaylanmış Redis-only Compose ve geçişte kullanılan parola içermeyen metadata dosyası ile işletim sürdürülür. Repo dışı kanıt dizini `%LOCALAPPDATA%/AgNobet/phase5c-r9c-20261128`.
- Canlı Redis bu turda aynı 8.2.11 digest'i kullanıyor. Yamalı aday image geçişi ayrı onaya bağlı. Yerel credential iptali, hedef üretim TLS/PKI/KMS, immutable audit, off-host backup, PITR/HA veya uzun yük kanıtını kapatmıyor.

## 13. Yerel v1.0 etkisi

28 Aralık 2026 hedefi için yerel Redis'in açığa çıkan girişinin iptali ve güvenli başlatma kapısı kapandı. Yerel v1.0'ın diğer güvenlik ve uygulama kabul koşulları [Phase 5C kapanış matrisi](PHASE_5C_CLOSURE_GAP_MATRIX.md) kapsamında açık.

## 14. Phase 5C genel durumu

**Phase 5C BLOCKED. Production NO-GO.** Redis cutover kararı yerel kabul kanıtıdır. Phase 5D başlatılmadı.

**PHASE 5C-R9C LOCAL REDIS CUTOVER ACCEPTED — CREDENTIAL REVOKED**
