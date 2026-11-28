# AğNöbet — Phase 5C-R5 güvenlik kurtarma ve doğrulama raporu

**Tarih** 27 Kasım 2026  
**Phase 5C** BLOCKED  
**Production** NO-GO

## 1. Başlangıç durumu

- `main` HEAD `79cc26c4262885b2e0171070c6e83d14624bcea8`. Başlangıçta 35 modified, 54 untracked, boş index ve yapılandırılmış remote yoktu. Phase 5B kapanış kararı korunuyor.
- Phase 5C ilk teslimi, R1 remediation, R2 continuation, R3 ve R4 raporları incelendi. Kabul kapısı HIGH ve CRITICAL bulgularına izin vermiyor. Geçmiş raporlar 19 Kasım kanıtı olarak kullanıldı. [Phase 5C güvenlik incelemesi](phase-5c-security-review.md) · [R1](phase-5c-remediation.md) · [R2 ve R3](phase-5cr-resume.md) · [R4](phase-5cr-r4-results.md).
- Geliştirme API ve web loopback üzerinde, PostgreSQL 17.6 port 5432 ve Redis 8.2 port 6380 üzerinde çalışıyordu. PostgreSQL Compose volume’ü `agnobet_postgres-data`, migration `0011`. Bu format sonrası oluşturulmuş veri kümesi. Eski R4 arşivinin SHA-256 değeri `06cee779ce588b0a98fdc0f2b7d6fc16670540be21ed64f6b3d700766783c214` ile eşleşti.

## 2. Yapılan değişiklikler

- Node.js olmadan derlenen Zeek 9.0.1 için çalışma zamanı Debian Trixie imajı `sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0` digest’ine ve dört Debian Kerberos runtime paketi `1.21.3-5+deb13u2` sürümüne sabitlendi. APT imza ve indeks kontrolleri etkin. Runtime build, Node komutları, dinamik bağımlılıklar ve Zeek sürümünü denetliyor. [Dockerfile](../../deploy/production-example/Dockerfile.zeek-offline) · [DSA-6650-1](https://security-tracker.debian.org/tracker/DSA-6650-1).
- PostgreSQL adayı, upstream 17.12 Alpine digest’ine ve resmî `libxml2=2.13.9-r5` paketine sabitlendi. Container doğrudan UID 70 ile çalıştığı için upstream root başlangıç dalında kullanılan `gosu` çıkarıldı. Pasif cutover örneği, incelenen adayın digest’ini açıkça alabiliyor. [PostgreSQL Dockerfile](../../deploy/production-example/Dockerfile.postgres) · [Cutover örneği](../../deploy/production-example/compose.postgres-17.12-cutover.example.yml) · [Alpine paketi](https://pkgs.alpinelinux.org/packages?arch=x86_64&branch=v3.24&name=libxml2).
- Redis 8.2.11 adayında Alpine OpenSSL paketleri `libssl3` ve `libcrypto3` `3.5.9-r2` sürümüne sabitlendi. Upstream giriş noktası ve Redis yapılandırması kullanılıyor. [Redis aday Dockerfile’ı](../../deploy/production-example/Dockerfile.redis).
- Windows laboratuvar PKI’si, boş dizinin DACL’sini yalnız geçerli kullanıcı ve SYSTEM için kuruyor. Windows PowerShell çağrısı, PowerShell 7 modül yolu çakışmasından yalıtıldı. Yalnız erişim ACL’si okunup değiştiriliyor. Teslim dosyasının ACL doğrulaması ve değişmiş dosyayı silmeme kuralı yürürlükte. [PKI](../../apps/api/src/agnobet_api/lab_pki.py) · [Sensör laboratuvarı](../../apps/ingest/src/agnobet_ingest/sensor_lab_cli.py).

## 3. Tarayıcı ve CVE karşılaştırması

Trivy **0.69.3**, imaj digest’i `sha256:bcc376de8d77cfe086a917230e818dc9f8528e3c852f7b1aff648949b6258d1c`. Aqua’nın `ghcr.io/aquasecurity/trivy-db:2` kaynağından DB şema **2**, **2026-11-27 13:04:37 UTC** güncellemesi kullanıldı. İndirilen DB dosyasının SHA-256 değeri `d6ed190cec7ab8af26e8179cd32978e985e0da3d5a02d04bca9596fe35365c6e`. İmaj arşivleri aynı snapshot ile ağsız tarandı. Sayılar paket ve advisory eşleşmesi. Benzersiz CVE sütunu yalnız `CVE-*` kimliklerini bir kez sayıyor. Ignore, VEX ve risk istisnası uygulanmadı. [Aqua Trivy veritabanı](https://github.com/aquasecurity/trivy-db).

| İmaj | Eski Critical / High | R5 Critical / High | R5 benzersiz CVE | Kapı |
| --- | ---: | ---: | ---: | --- |
| API adayı | 0 / 0 | 0 / 0 | 0 | PASS |
| Çalışan PostgreSQL 17.6 | 3 / 57 | 3 / 59 | 50 | FAIL |
| Resmî PostgreSQL 17.12 Alpine | — | 1 / 32 | 33 | FAIL |
| Önceki PostgreSQL aday tarifinin yeniden derlemesi | — | 0 / 7 | 7 | FAIL |
| R5 PostgreSQL 17.12 adayı | R3 adayı 0 / 0 | 0 / 0 | 0 | PASS |
| Çalışan Redis 8.2.11 | — | 0 / 2 | 1 | FAIL |
| R5 Redis 8.2.11 adayı | — | 0 / 0 | 0 | PASS |
| Tarihsel Zeek R3/R4 imajı | ikisi de 0 / 100 | yeniden elde edilemedi | eski 27 | tarihsel FAIL |
| R5 Zeek runtime paket katmanı | — | 0 / 48 | 15 | FAIL |
| R5 Zeek 9.0.1 ilk tam aday | — | 0 / 53 | 16 | FAIL |
| R5 Zeek 9.0.1 nihai tam aday | — | 0 / 48 | 15 | FAIL |

PostgreSQL 17.6’da 62 eşleşmenin tamamında tarayıcı sabit sürüm alanı bildirdi. R3 ve R5 kayıtlarının farkı `CVE-2026-124709` için `libcrypto3` ve `libssl3` üzerine eklenen iki High eşleşmeydi. Resmî 17.12 imajındaki 33 eşleşmenin 26’sı `gosu` içine derlenmiş Go standart kütüphanesinden, 7’si `libxml2` paketindendi. Redis’in iki kaydı da aynı OpenSSL CVE’sine aitti. Geçmiş ve güncel ölçümler farklı tarihlerdeki advisory snapshot’ları ve bazı satırlarda farklı imaj digest’leri kullanıyor. Aday iyileşmesi aynı R5 snapshot’ında karşılaştırıldı.

| İmaj | İndeks digest’i |
| --- | --- |
| R5 API | `sha256:85769bb86713665f03e4a4f8c3fb12fb7ef1e290f917164033c1c4346a8399d6` |
| Çalışan PostgreSQL 17.6 | `sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` |
| Resmî PostgreSQL 17.12 | `sha256:f9cf3e1f0066f0eb0c48707d864f0ac5941e9ff454a072077d97a4d278d07d73` |
| R5 PostgreSQL 17.12 | `sha256:6409b11fe88dfbfa0edb12ec9b8b38c6a79c88a1ecee224b8ab15ce67c96f84e` |
| Çalışan Redis | `sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` |
| R5 Redis | `sha256:54c0b4474eaab9c1e4c1511bffa8fb606fa5bb09577d339d4494b28aaa987d1b` |
| R5 Zeek 9.0.1 | `sha256:bb9326237108250997dcbb4ff579691a77d41042ed94f2f5151d77f4d494e209` |

## 4. Zeek güvenlik sonuçları

Debian’ın 22 Kasım tarihli backport’u R4’teki 14 Kerberos High CVE’sinin tamamını kapsıyor. APT, dört paket için de aynı sürümü imzalı `trixie-security` indeksinde gösterdi. R4’teki özel Kerberos paketleri adayda kullanılmadı. Kerberos kitaplıkları, Zeek’in ve kütüphane zincirinin işlevsel bağımlılıkları olarak korundu. [Debian duyurusu](https://lists.debian.org/debian-security-announce/2026/msg00572.html) · [MIT Kerberos 1.22.3](https://web.mit.edu/kerberos/krb5-1.22/krb5-1.22.3.html).

Runtime paketlerinin ilk ara taramasında Kerberos bulgusu kalmadı. Tarama, `libzstd1` için düzeltilebilir `CVE-2026-124851` eşleşmesini ve `mount` için dört util-linux paket eşleşmesini gösterdi. DSA-6657-1 sürümü `1.5.7+dfsg-1+deb13u1` eklendi. APT simülasyonunda yalnız `mount` çıkınca normal paket kaldırma uygulandı. Diğer util-linux kitaplıkları ve paket veritabanı korundu. Son paket katmanı 53 High/16 benzersiz CVE’den **48 High/15 benzersiz CVE’ye** indi. Bunlar Zeek binary’si eklenmeden yürütülen ara taramalar. [DSA-6657-1](https://security-tracker.debian.org/tracker/DSA-6657-1).

Trixie’de `libpcap` adayı `1.10.5-2`. `CVE-2026-0799` ve `CVE-2026-6554` için Trixie güvenlik backport’u bulunmadı. `util-linux 2.41.5-0+deb13u1` bazı düzeltmeleri içeriyor. R4’teki `CVE-2026-76642` ve `CVE-2026-78408/78409/78410` Trixie için hâlâ açık. Alpine’da giderilen `CVE-2026-124709` Debian’ın Trixie OpenSSL paketinde açık ve Debian güncellemeyi ertelemiş. Debian testing/unstable paketleri Stable imajına alınmadı. CVE istisnası eklenmedi. [Debian libpcap](https://security-tracker.debian.org/tracker/source-package/libpcap) · [Debian util-linux](https://security-tracker.debian.org/tracker/source-package/util-linux) · [Debian OpenSSL CVE kaydı](https://security-tracker.debian.org/tracker/CVE-2026-124709).

Zeek 9.0.1 adayının içinde Node.js yürütülebilir dosyası, `nodejs/libnode` paketi, JavaScript eklentisi veya dinamik `libnode` bağımlılığı bulunmadı. Dinamik kütüphane kontrolünde eksik bağlantı çıkmadı. [Projede doğrulanmış Zeek sürümü](https://github.com/zeek/zeek/releases/tag/v9.0.1).

Projenin salt okunur girdi ve kural mount’larıyla, ağsız, yetkisiz ve kaynak sınırlı Zeek adapter’ı sentetik fixture’da **7 log, 11 normalize olay ve 0 ret** üretti. R4 arşiviyle anlamsal alanlar ve attributes eşleşti. 11 kaydın PCAP SHA-256, ham satır SHA-256 ve UID bağı doğrulandı. Aynı loglardan tekrar normalizasyon aynı olay kimliklerini üretti. İki aday bu smoke kontrolünü geçti. Aday varsayılan ingest imajına alınmadı.

Nihai imajın tam Trivy taraması **0 Critical, 48 High, 15 benzersiz CVE** gösterdi. R4’teki 14 Kerberos CVE’si güncel sonuçta yer almıyor. 13 eski CVE sürüyor ve OpenSSL’den `CVE-2026-107494` ile `CVE-2026-124709` eklendi. 48 eşleşmenin dağılımı util-linux 32, OpenSSL 4, SQLite 3, ncurses 3, libpcap 2, systemd 2, ACL 1 ve Perl 1. Güncel Trivy taraması bu 48 eşleşme için sabit Trixie sürümü bildirmedi. Nihai pakette Zstandard eşleşmesi kalmadı. HIGH/CRITICAL kapısı başarısız.

Başlangıç tarifinin yeniden derlemesi ve nihai adayda Zeek yürütülebilir dosyasının SHA-256 değeri aynıydı: `b92a8c1712cc4b5b8c62f34d4a5ac144675ec669d882df86cd3f3ef27d86ee07`. Build ve runtime temel imaj digest’leri, Zeek kaynak hash’i ve hedeflenen yama sürümleri sabit. Diğer APT paketleri doğrulanmış depo indekslerinden çözülüyor. Gelecekteki bir derleme için tüm ikili çıktının bayt düzeyinde eşitliği garanti edilmiyor.

## 5. PostgreSQL ve veri güvenliği

- Geçerli 17.6 kümesinden WAL içeren yeni bir `pg_basebackup` alındı. SHA-256 `53b321ca6679b1526a81c4644756cf86f7f212441eed51939bd116c3ac053789`. Arşiv, eski R4 yedeğinden ayrı ve kullanıcıya ait yerel korumalı dizinde.
- Üç ayrı volume’de `pg_verifybackup` ve açılış denendi. Resmî 17.12, 17.6 rollback imajı ve yamalı 17.12 adayının her birinde 4 DB katalog girdisi, 4 uygulama rolünün listelenen özellikleri, ana uygulamada 40 tablo için satır sayısı ve içerik özeti, migration `0011` ve kısıtlı runtime parola bağlantısı eşleşti. Yamalı aday UID 70, salt okunur root, kapatılmış capabilities ve socket tmpfs ile açıldı.
- Canlı PostgreSQL 17.6 ve kaynak volume kullanımda. Geçişi güvenli kılmak için yazan süreçlerin durdurulacağı bakım penceresi, yazma durdurulduktan sonra yeni yedek ve onaylı rollback aralığı gerekiyor. Bu turdaki prova açık uygulamaya karşı canlı geçişi veya prova snapshot’ından sonraki yazıları doğrulamıyor. PostgreSQL aynı major sürümde dump/restore zorunluluğu olmadığını belirtiyor. [17.12 sürüm notları](https://www.postgresql.org/docs/17/release-17-12.html) · [R4 operasyon planı](phase-5cr-r4-operations.md).
- Onaylı pencerede önce DB yazarları durdurulur ve yeni yazı gelmediği doğrulanır. O andaki yedek yeni volume’e açılır. Cutover örneğinde doğrulanan R5 digest’i ve bu yeni volume seçilir. Kaynak volume rollback için ayrılır. Bağlantı, `0011`, veri özetleri ve API readiness yazılar yeniden açılmadan kontrol edilir. Yazılar açıldıktan sonra rollback gerekirse aradaki kayıtlar uzlaştırılır. [Cutover örneği](../../deploy/production-example/compose.postgres-17.12-cutover.example.yml).

## 6. Credential rotation

Etkin yerel PostgreSQL operatörünün SCRAM parolası TCP üzerinden kabul edildi. Arşivlenmiş `.env` dosyasındaki R4 operatör parolası aynı loopback hedefinde `InvalidPasswordError` ile reddedildi. Etkin operatör ve API runtime parolaları ayrı. Redis API ve worker kimliklerinin ikisi de ayrı ACL ile parola doğrulamasını geçti. Etkin geliştirme profilleri ayrı yerel dizinde, eski proje profilleri ise arşivsel durumda. Production kimlik bilgileri bu makineden doğrulanmadı.

Etkin DB’de rotasyon uygulanmadı. Eski küme veya yedek geri alınırsa operatör ve bağlı secret kaynakları ayrı bakım onayıyla değiştirilmeli. Bağımsız DBA erişimi ve güncel yedek doğrulandıktan sonra yeni parola yayımlanır, ilgili pool’lar yenilenir, yeni parola kabulü ve eski parola reddi TCP üzerinden sınanır. Açığa çıkan değerin yeniden etkinleşmesi rollback seçeneği olarak kullanılmamalı. [R4 rotation prosedürü](phase-5cr-r4-operations.md).

## 7. Test ortamı ve sonuçları

- Yerel API canlılık ve readiness HTTP 200 döndü. Readiness PostgreSQL ve Redis’i `up` bildirdi. Frontend `pnpm typecheck` geçti. `uv lock --check --offline`, 68 paketlik OSV kontrolü ve pnpm dependency audit başarılı.
- İlk hedefli Windows koşusu 86 geçti, 3 başarısız oldu. İki sensör testi ACL kurulumunu ortaya çıkardı. Şifreli restore testi için PostgreSQL araç container’ı, izolasyon policy’sine uyan ad, etiket ve ayrı loopback portuyla açıkça bağlandı. Sonraki prova, Windows PowerShell ACL işleminin yalnız DACL bölümüne sınırlandırılması gerektiğini gösterdi.
- Son hedefli Windows koşusunda **89 geçti, 0 başarısız**. HTTP, authentication/RBAC, sensör mTLS ve Phase 5C hardening setleri ayrı loopback portlu PostgreSQL 17.12 ve yamalı Redis 8.2.11 ile çalıştı. Son kaynakta Ruff lint, biçim kontrolü ve mypy geçti.
- Aday API imajında ağsız, salt okunur ve yetkisiz kullanıcı altında Python, SSL, native asyncpg ve uygulama import kontrolü geçti. PostgreSQL testleri yalnız ayrı volume’lerde, uygulama entegrasyon testleri yalnız atılabilir test PostgreSQL ve Redis container’larında yürütüldü.

## 8. Git değişiklikleri

R5 başındaki 89 değişmiş veya izlenmeyen dosyanın SHA-256 karşılaştırmasında 85 dosya birebir aynı kaldı. Dört mevcut dosyada R5 değişiklikleri yapıldı. Sensör CLI’si, Redis aday Dockerfile’ı ve bu rapor da çalışma ağacındaki R5 farkları arasında. Kilit dosyaları korundu. Graphify’ın yerel, izlenmeyen AST çıktısı güncellendi. `git diff --check` geçti. Git’e görünür 902 dosyada tarihsel ve etkin geliştirme sırlarıyla yapılan taramada bulgu çıkmadı. Son durum 36 modified ve 56 untracked. Index boş, HEAD Phase 5B’de ve remote yok.

## 9. Açık riskler ve kabul

- Çalışan PostgreSQL ve Redis hâlâ başlangıç digest’lerini kullanıyor. Yamalı adayların canlı servise alınması ayrı ve kontrollü bakım adımı.
- Zeek PCAP smoke geçti. Kalan 15 benzersiz High CVE adayın varsayılan imaja alınmasını engelliyor. Harici PKI/KMS, off-host yedek, immutable audit, WAL/PITR, HA, uzun kapasite ve üretim operasyonu kapıları açık.
- **Phase 5C BLOCKED, production NO-GO.** Bu çalışma yerel adaylar ve R5 doğrulamasını kapsıyor.

**PHASE 5C-R5 BLOCKED — SECURITY GATES REMAIN**
