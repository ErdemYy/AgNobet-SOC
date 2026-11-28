# AğNöbet — Phase 5C-R6 güvenlik ve geçiş hazırlığı

**Tarih** 28 Kasım 2026  
**Phase 5C** BLOCKED  
**Production** NO-GO

## 1. Yönetici özeti

Zeek'in R5'ten kalan 15 benzersiz HIGH CVE'si Debian kayıtları, imzalı APT indeksleri, imajın paket bağımlılıkları ve çevrimdışı çalışma biçimi üzerinden incelendi. İncelenen Trixie depolarında bu CVE'leri kapatan paket bulunmadı. Zeek 9.0.1 aynı sentetik PCAP'te 7 log, 11 olay ve 0 ret ile R4 referansını yeniden üretti.

PostgreSQL 17.12 geri yükleme ve 17.6 geri dönüş provaları ayrı volume'lerde geçti. Kesim örneği incelenmiş yerel imaj digest'ini zorunlu kılıyor. 17.12 kopyasına gerçek uygulama kodu üzerinden bağlı readiness kontrolü geçti. Canlı PostgreSQL 17.6'da R4'te açığa çıkan parola için yerel TCP/SCRAM sonucu **VERIFIED REVOKED**. Tarihsel kümeler ve üretim kapsamındaki credential riski açık.

## 2. Başlangıç ortamı

- Git `main` ve HEAD `79cc26c4262885b2e0171070c6e83d14624bcea8`. Başlangıçta 36 değiştirilmiş ve 56 izlenmeyen dosya, boş index ve yapılandırılmamış remote. R5, R4 operasyon ve sonuç raporları, önceki güvenlik değerlendirmesi, Dockerfile'lar, Compose dosyaları, migration ve test yapılandırmaları incelendi. [R5](PHASE_5C_R5_REPORT.md) · [R4 sonuçları](phase-5cr-r4-results.md) · [Güvenlik incelemesi](phase-5c-security-review.md).
- Canlı PostgreSQL `agnobet-postgres-1`, 17.6, loopback port 5432, migration `0011`. Named volume `agnobet_postgres-data`, container mount ve sunucu veri yolu `/var/lib/postgresql/data`. Container kimliği `9456873de9dec87607a8f82315a1961fa10e0f691c38a55696d1e0e0e493db65`. Canlı Redis `agnobet-redis-1`, loopback port 6380.

## 3. Zeek CVE ve açık risk kaydı

15 satırın tamamı R5 imajının tarama kanıtından çıkarıldı. Her CVE'nin Debian Trixie durumu **açık**. Debian'ın `no DSA` veya erteleme notu, Trivy HIGH kapısındaki sınıfı değiştirmiyor. Stabil, updates, security ve ayrıca yalnız inceleme için proposed-updates indeksleri APT imza denetimiyle sorgulandı. Bu CVE'leri etkileyen paketler için imzalı APT adayları kurulu sürümlerle eşleşti. Normal yükseltme simülasyonunda `login.defs` ve `passwd` güncellemeleri çıktı. Bunlar listedeki util-linux kaynak paketinden gelen `login` kaydını düzeltmiyor. [Debian Security Tracker veri kümesi](https://security-tracker.debian.org/tracker/data/json).

Bir Debian kaynak paketi için Trivy birden fazla ikili paket kaydı oluşturabilir. Aşağıdaki erişim değerlendirmeleri imajda paket/komut varlığı, dinamik bağ ve ağsız adapter ayarlarından çıkarıldı. Özel PCAP filtresi, ayrı plugin, imajın farklı yetkilerle açılması ve diğer çağıranlar kapsamı değiştirebilir.

**Paket grupları ve kurulu sürümler**

- **U — util-linux (her CVE için 8 kayıt)** `bsdutils=1:2.41.5-0+deb13u1`, `login=1:4.16.0-2+really2.41.5-0+deb13u1`. `util-linux`, `libblkid1`, `liblastlog2-2`, `libmount1`, `libsmartcols1`, `libuuid1` paketlerinin her biri `2.41.5-0+deb13u1`. APT, `util-linux` ve `login` kaldırmayı temel sistem paketi uyarısıyla işaretledi. `mount` ve `umount` imajda bulunmadı. `nsenter` bulundu.
- **O — OpenSSL (her CVE için 2 kayıt)** `libssl3t64` ve `openssl-provider-legacy`, ikisi de `3.5.9-1~deb13u1`. Zeek doğrudan libssl/libcrypto'ya bağlı. Debian paketi legacy provider'ı zorunlu bağımlılık olarak tanımlıyor.
- **N — ncurses (3 kayıt)** `libtinfo6`, `ncurses-base` ve `ncurses-bin`, her biri `6.5+20250216-2`. Debian temel ncurses paketleri ve kabuk bağımlılığı. `infocmp` mevcut.
- **S — systemd (2 kayıt)** `libsystemd0` ve `libudev1`, ikisi de `257.13-1~deb13u1`. libsystemd Zeek'in dinamik bağımlılık zincirinde. util-linux, libudev'i gerektiriyor. `systemd-homed` komutu bulunmadı.
- **Q — SQLite (her CVE için 1 kayıt)** `libsqlite3-0=3.46.1-7+deb13u2`. Zeek'in ana yürütülebilir dosyasında dinamik bağ görülmedi. Debian'da util-linux → liblastlog2 → libsqlite3 zorunlu paket zinciri var.

| CVE | Etkilenen paket ve kayıt | Debian Trixie durumu ve yama bilgisi | Zeek gereksinimi ve gözlenen erişim | Sınıf, uygulanabilir çözüm ve mevcut engel |
| --- | --- | --- | --- | --- |
| [CVE-2025-69720](https://security-tracker.debian.org/tracker/CVE-2025-69720) | N (3) | Açık, no DSA. Debian sid düzeltme eşiği `6.6+20251231-1`. | Debian tabanı için gerekli. `infocmp` mevcut ve adaptör çağırmıyor. | **Henüz uygun yama yok.** Trixie ncurses güncellemesi gerekli. Temel ncurses paketlerini çıkarmak APT tabanını etkiler. |
| [CVE-2026-0799](https://security-tracker.debian.org/tracker/CVE-2026-0799) | `libpcap0.8t64=1.10.5-2` (1) | Açık, no DSA. Debian sid `1.10.7-1`, tracker bir sonraki nokta sürüm güncellemesini işaretliyor. | Doğrudan PCAP bağımlılığı. Kusur BPF yorumlayıcısında. Kullanıcı kontrollü BPF programı duman testinde kullanılmadı. | **İşlevsel test gerektiren alternatif paket mevcut.** Upstream 1.10.7 düzeltmeleriyle Trixie için ayrı paket adayı ancak ABI, BPF davranışı ve Zeek regresyonu doğrulanırsa değerlendirilebilir. Trixie yayın paketi yok. |
| [CVE-2026-6554](https://security-tracker.debian.org/tracker/CVE-2026-6554) | `libpcap0.8t64=1.10.5-2` (1) | Açık, no DSA. Debian sid `1.10.7-1`, nokta sürümü bekleniyor. | Doğrudan PCAP bağımlılığı. BPF yorumlayıcısı ve bazı filtre işlemleriyle ilgili. Standart fixture bu kapsamı kapsamaz. | **İşlevsel test gerektiren alternatif paket mevcut.** Aynı imzalı Trixie güncellemesi tercih edilir. Ayrı backport adayı için filtre uyumluluğu ve tarama doğrulaması gerekir. |
| [CVE-2026-107494](https://security-tracker.debian.org/tracker/CVE-2026-107494) | O (2) | Açık, ertelendi. OpenSSL duyurusu 3.5 dalı için `3.5.10` düzeltme eşiğini veriyor. | Doğrudan TLS/crypto kütüphanesi. Etkilenen OpenSSL QUIC uç noktası ağsız PCAP koşusunda açılmadı. | **Henüz uygun yama yok.** Trixie'nin birlikte güncellenen OpenSSL paketleri gerekli. Provider kaldırma simülasyonu başarısız. |
| [CVE-2026-119373](https://security-tracker.debian.org/tracker/CVE-2026-119373) | Q (1) | Açık, no DSA. Debian sid `3.54.1-1`. | Dolaylı temel paket bağımlılığı. Etkilenen FTS5 sorgu yolunu Zeek adaptörünün kullandığı görülmedi. | **Henüz uygun yama yok.** Trixie SQLite yaması gerekli. APT kaldırmayı reddetti. |
| [CVE-2026-119374](https://security-tracker.debian.org/tracker/CVE-2026-119374) | Q (1) | Açık, no DSA. Debian sid `3.54.1-1`. | Dolaylı bağımlılık. FTS5 secure-delete yolu ve SQLite veritabanı girdisi bu koşuda gözlenmedi. | **Henüz uygun yama yok.** Trixie SQLite paketi bekleniyor. Kaldırma util-linux bağımlılığını bozar. |
| [CVE-2026-119379](https://security-tracker.debian.org/tracker/CVE-2026-119379) | Q (1) | Açık, no DSA. Debian sid `3.54.1-1`. | Dolaylı bağımlılık. SQLite session changeset uygulaması adaptörün gözlenen girdi yolunda yer almıyor. | **Henüz uygun yama yok.** Trixie SQLite paketi gerekli. Ayrı bir SQLite ikilisi kurmak bağlı kütüphaneyi güncellemez. |
| [CVE-2026-124709](https://security-tracker.debian.org/tracker/CVE-2026-124709) | O (2) | Açık, ertelendi. OpenSSL 3.5 dalı düzeltme eşiği `3.5.10`. | Doğrudan libssl/libcrypto bağı. QUIC sunucusu ağsız PCAP koşusunda açılmadı. | **Henüz uygun yama yok.** Trixie güvenlik derlemesi gerekli. Alpine paketi Debian ikilisi olarak kullanılamaz. |
| [CVE-2026-16742](https://security-tracker.debian.org/tracker/CVE-2026-16742) | S (2) | Açık, no DSA. Debian sid `261.2-1`. | Bağlı sistem kitaplıkları gerekli. Duyurudaki `systemd-homed` çalışma yolu imajda gözlenmedi. | **Ek teknik araştırma gerekli.** İkili paket/kod eşleşmesi Debian ile doğrulanmalı. Kütüphaneler bağımlılık zincirinde ve kapı açık. |
| [CVE-2026-54369](https://security-tracker.debian.org/tracker/CVE-2026-54369) | `libacl1=2.3.2-2+b1` (1) | Açık. Debian nokta güncellemesini hedefliyor. Sid düzeltmesi `2.4.0-1`. | coreutils, sed ve tar için gerekli. Mevcut UID ve salt okunur mount'lar nedeniyle ayrıcalıklı ACL çağrı yolu görülmedi. | **Henüz uygun yama yok.** Trixie'nin paket güncellemesi gerekli. Kaldırma temel araçları bozar. |
| [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | U (8) | Açık, no DSA. Sid `2.42.3-1`. | Taban bağımlılıkları gerekli. Etkilenen mount işlemi normal adapter akışında yok. | **Henüz uygun yama yok.** Trixie util-linux güncellemesi gerekli. R5'te `mount` kaldırıldı, kalan bağlı paketler açık. |
| [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | U (8) | Açık, no DSA. Sid `2.42.4-1`. | `nsenter` tabanda mevcut. Adaptör çağırmıyor. UID 65534 ve capabilities kapalı çalışıyor. | **Henüz uygun yama yok.** Paket sürümü güncellenmeli. Kurulu bir sistem dosyasını elle silerek paket durumu değiştirilmeyecek. |
| [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | U (8) | Açık, no DSA. Sid `2.42.3-1`. | Taban paketleri ve libmount mevcut. Adaptörde yetkili mount ve fstab yolu kullanılmıyor. | **Henüz uygun yama yok.** İmzalı util-linux güncellemesi gerekli. Geriye kalan kaynak paket kayıtları kapıyı tutuyor. |
| [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | U (8) | Açık, no DSA. Sid `2.42.3-1`. | Taban paketleri mevcut. Etkilenen ayrıcalıklı bind-mount yolu adaptör uygulaması tarafından çalıştırılmıyor. | **Henüz uygun yama yok.** İmzalı Trixie paketi gerekli. Container mount'ları Docker tarafından önceden kuruluyor. |
| [CVE-2026-9538](https://security-tracker.debian.org/tracker/CVE-2026-9538) | `perl-base=5.40.1-6+deb13u1` (1) | Açık, ertelendi. Debian sid `5.42.3-1`. | `perl-base` temel paket. Perl mevcut, `Archive::Tar` modülü yükleme kontrolünde bulunmadı. | **Ek teknik araştırma gerekli.** Debian ikili paket kapsamı ve yeni paket düzeltmesi izlenmeli. Gözlem güvenlik kapısı için istisna sayılmadı. |

OpenSSL'in upstream eşiği Debian'ın paket düzeltmesi yerine geçmez. İncelenen taramalarda ignore, VEX veya SBOM değişikliği kullanılmadı. [OpenSSL 3.5 duyuruları](https://www.openssl-library.org/news/vulnerabilities-3.5/).

## 4. Uygulanan düzeltme

Pasif 17.12 kesim örneğindeki yerel Docker deposunda bulunmayan eski varsayılan digest kaldırıldı. `AGNOBET_UPGRADE_IMAGE` artık zorunlu ve `pull_policy: never` ile yerel aday kullanılıyor. Birleşik Compose çıktısında PostgreSQL servisinin tek PGDATA mount'u seçilen external volume ve sertleştirme ayarları etkin. Digest eksikliği render sırasında reddedildi. Ayrı Compose projesiyle imaj gerçekten başlatıldı. Zeek için bu tur paket veya imaj değişikliği uygulanmadı. [Compose örneği](../../deploy/production-example/compose.postgres-17.12-cutover.example.yml).

## 5. Güvenlik taramaları

Trivy `0.69.3`, scanner digest `sha256:bcc376de8d77cfe086a917230e818dc9f8528e3c852f7b1aff648949b6258d1c`. Aqua `ghcr.io/aquasecurity/trivy-db:2` şema 2. Aynı altı OCI arşivi önce R5 DB, sonra R6 DB ile ağsız biçimde yeniden tarandı. OCI arşivlerinin indeks digest'leri yerel imajlarla eşleştirildi. R5 DB güncellemesi **2026-11-27 13:04:37 UTC**, SHA-256 `d6ed190cec7ab8af26e8179cd32978e985e0da3d5a02d04bca9596fe35365c6e`. R6 DB güncellemesi **2026-11-28 07:04:51 UTC**, indirme **10:35:55 UTC**, SHA-256 `a90567eaa4662d6c6c01dcb12c52d2d614a48ba972f6246c872c5ce83f891f3f`. Her iki taramada aynı HIGH/CRITICAL kapısı kullanıldı. [Trivy DB](https://github.com/aquasecurity/trivy-db).

| İmaj | OCI indeks digest'i (SHA-256) | R5 DB C / H kayıt | R6 DB C / H kayıt | R5 → R6 benzersiz HIGH CVE | R6 benzersiz C+H CVE | R6 kapısı |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Zeek 9.0.1 | `bb9326237108250997dcbb4ff579691a77d41042ed94f2f5151d77f4d494e209` | 0 / 48 | 0 / 48 | 15 → 15 | 15 | FAIL (9) |
| API adayı | `85769bb86713665f03e4a4f8c3fb12fb7ef1e290f917164033c1c4346a8399d6` | 0 / 0 | 0 / 0 | 0 → 0 | 0 | PASS (0) |
| PostgreSQL 17.12 adayı | `6409b11fe88dfbfa0edb12ec9b8b38c6a79c88a1ecee224b8ab15ce67c96f84e` | 0 / 0 | 0 / 0 | 0 → 0 | 0 | PASS (0) |
| Redis 8.2.11 adayı | `54c0b4474eaab9c1e4c1511bffa8fb606fa5bb09577d339d4494b28aaa987d1b` | 0 / 0 | 0 / 0 | 0 → 0 | 0 | PASS (0) |
| Çalışan PostgreSQL 17.6 | `ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` | 3 / 59 | 3 / 66 | 48 → 55 | 57 | FAIL (9) |
| Çalışan Redis 8.2.11 | `da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` | 0 / 2 | 0 / 2 | 1 → 1 | 1 | FAIL (9) |

İmaj digest'leri değişmedi. Zeek'te CVE, ikili paket, kurulu sürüm, sabit sürüm alanı ve önem derecesi bazında 48 kaydın tamamı eşleşti. İki snapshot da bu kayıtlar için Trixie sabit sürüm alanını boş bıraktı. PostgreSQL 17.6'ya eklenen 7 HIGH, güncel DB'nin aynı imajdaki `libxml2` kayıtları. Düzeltilen Alpine paket sürümü taramada `2.13.9-r2` olarak bildirildi. 17.12 adayında `libxml2=2.13.9-r5` var. Tarama JSON'ları ve prova kanıtı repo dışındaki `%LOCALAPPDATA%/AgNobet/phase5c-r6-20261128` dizininde.

## 6. Zeek PCAP doğrulaması

- Girdi SHA-256 `4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c`. R4 arşiv girdisiyle SHA-256 eşitliği çalıştırma öncesinde kontrol edildi.
- Zeek `9.0.1`, **7 log / 11 normalize olay / 0 ret**. R4 loglarından aynı bağlamda yeniden üretilen olaylarla anlamsal alan ve attributes eşitliği geçti. 11 olayın kaynak PCAP, satır SHA-256 ve UID bağı doğrulandı. Aynı logların tekrar normalizasyonunda olay kimlikleri eşleşti.
- `node`, `nodejs`, Node paketleri, JavaScript plugin'i ve dinamik `libnode` bulunmadı. Zeek ve dağıtılan .so dosyalarında eksik dinamik bağlantı bulunmadı. Proje adaptörü sentetik dosyayı ağsız, yetkisiz, salt okunur girdiyle işledi.

## 7. PostgreSQL 17.12 geçiş provası

- R4 tarihsel tam yedeğinin SHA-256 değeri `06cee779ce588b0a98fdc0f2b7d6fc16670540be21ed64f6b3d700766783c214` ile eşleşti. TAR 9.783 girdiye kadar okunabildi, `PG_VERSION`, manifest ve WAL girdileri bulundu. R5 yerel 17.6 tam yedeği için SHA-256 `53b321ca6679b1526a81c4644756cf86f7f212441eed51939bd116c3ac053789` yeniden eşleşti. Prova için R5 yedeği salt okunur kaynak olarak kullanıldı.
- R5 arşivi ayrı `agnobet-r6-20261128-pg1712-patched-data` ve `agnobet-r6-20261128-pg176-patched-data` volume'lerine açıldı. Her ikisi `pg_verifybackup` kontrolünden geçti. 40 uygulama tablosunun satır sayıları ve sıralanmış içerik özetleri, 4 veritabanı katalog kaydı, 4 uygulama rolünün seçili özellikleri ve `0011` seviyesi R5 yedek referansına eşit. Kısıtlı API runtime rolü her iki kopyaya TCP üzerinden bağlandı. Ölçülen arşiv açılışı, doğrulama, başlangıç ve veri kontrolü 17.12 için **5,4 sn**, 17.6 için **4,8 sn**.
- Ayrı Compose projesinde aynı 17.12 kopyası UID 70, salt okunur root ve kapalı capabilities ile açıldı. SQL işlemleri varsayılan olarak salt okunur çalıştı. Uygulama, runtime rolü ve kimlik doğrulamalı ayrı Redis ile `/health/live` ve `/health/ready` için HTTP 200 döndürdü. Readiness'te PostgreSQL ve Redis `up`. Compose açılışı ve kontroller **1,6 sn**. Bu süreler küçük yerel prova için ölçüldü. Canlı kesinti tahmini penceredeki yedek, doğrulama ve istemci toparlanmasıyla belirlenir.
- 17.12 sürüm notlarına göre 17.x içinde dump/restore zorunlu değil. Uygulama kopyasının `public` şemasında incelenen B-tree BPCHAR, GIN, SP-GiST ve GiST trigram indeks anahtarı sayıları sıfır, geçersiz/hazır olmayan indeks anahtarı sayısı sıfır. Canlı kesim öncesi güncel katalog ve eklenti envanteri tüm bağlanılabilir veritabanlarında yeniden değerlendirilir. PostgreSQL'in daha eski ara sürümlerine ilişkin reindex ve eklenti notları bakım planında gözden geçirilir. [PostgreSQL 17.12 sürüm notları](https://www.postgresql.org/docs/17/release-17-12.html).

**Onaylı pencere için kesim ve geri dönüş sırası**

1. Yazarları ve planlanan işleri durdur. Kalan bağlantıları, yazan işlemleri, yedek alanını ve ayrı yönetim erişimini doğrula. Güncel katalog/migration, uygulama tablosu satır sayısı ve içerik referansını al. WAL içeren yeni tam yedeği korumalı dizine al, arşiv SHA-256 değerini kaydet ve yeni boş volume'de `pg_verifybackup` ile doğrula.
2. Kullanılacak external volume'ün yeni restore volume'ü olduğunu `docker volume inspect` ve birleştirilmiş `docker compose config` çıktısıyla teyit et. `agnobet_postgres-data` kaynak volume'ü ayrı tutulur. İncelenen adayın yerel `repository@sha256` referansını ve doğrulanan volume adını açıkça ver.
3. Onaylanan kesimde 17.12'yi yeni volume ile başlat. Yazarlar kapalıyken sürüm, `0011`, veri özetleri, indeks ve eklenti kontrolleri, runtime yetkileri, eski credential reddi, Redis ve API readiness'i doğrula. Yalnız tüm kontroller ve bakım sorumlusu onayıyla yazıları yeniden aç.
4. Başlangıç, doğrulama, readiness, rol kapsamı veya onaylı süre başarısız olursa yazılar hâlâ kapalıyken 17.12'yi durdur ve eski digest ile ayrılan 17.6 volume'üne dön. 17.6 bağlantısını, migration'ı ve API readiness'i tekrar doğrula. Yazılar açıldıktan sonra geri dönüş, 17.12'deki yeni kayıtların uzlaştırılması için ayrı karar gerektirir. Tarihsel R4 arşivi geri yüklenirse açığa çıkan verifier etkinleşmeden önce rotasyon ve negatif SCRAM probu gerekir. [R4 kesim ve rollback prosedürü](phase-5cr-r4-operations.md).

## 8. Credential güvenliği

| Kapsam | R6 durumu | Kanıt ve açık risk |
| --- | --- | --- |
| R4'te açığa çıkan development PostgreSQL `agnobet` süper kullanıcısı, bugün çalışan yerel 17.6 | **VERIFIED REVOKED** | Arşivsel `.env` değeri R4 planındaki eski değer referansıyla yalnız bellekte eşleşti. Etkin parola aynı yerel TCP hedefinde kabul edildi, tarihsel değer `InvalidPasswordError` / SQLSTATE `28P01` aldı. |
| Tarihsel R4 kümesi veya eski verifier taşıyan restore | **ROTATION STILL REQUIRED** | R4 kanıtında değer üç development profilinde yer alıyor ve o sırada çalışıyordu. Eski kümenin yeniden etkinleştirilmesinde parola, ilgili profiller ve varsa açık oturumlar ayrıca ele alınmalı. |
| Üretim, erişilemeyen servisler ve diğer credential'lar | **INSUFFICIENT EVIDENCE** | İncelenen yerel API DB, migrator DB, API Redis ve worker Redis yapılandırmalarında bellek içi değer karşılaştırması yeniden kullanım göstermedi. Üretim ve harici ortam envanteri doğrulanmadı. Başka bir secret için kesin rotasyon kararı çıkarılamadı. |

PostgreSQL rolü uygulamanın kullanıcı oturumlarından, Redis ACL'lerinden ve sensör kimliklerinden ayrı çalışıyor. Ölçüm anında başka `agnobet` DB istemci oturumu ve süre dolmamış, iptal edilmemiş uygulama oturum kaydı sayısı **0**. Parola değişimi mevcut DB oturumlarını kendiliğinden kapatmaz. Yerel PostgreSQL HBA'da container içi loopback için trust ve genel host kuralında SCRAM bulundu. Dışarıdan host portu üzerinden yapılan negatif prob SCRAM yolunu doğruluyor. Bu sonuç tarihsel token veya harici oturum iptali kanıtı olarak kullanılmadı. Bu tur credential değişikliği veya oturum sonlandırma yapılmadı. [R4 risk ve rotasyon kapsamı](phase-5cr-r4-operations.md).

## 9. Hedefli testler

| Kontrol | Gerçek sonuç |
| --- | --- |
| Backend unit ve integration | **89 passed in 37.13s**, exit 0. `test_http.py`, `test_auth.py`, `test_sensor_connection.py`, `test_phase5c_hardening.py`. Ayrı PostgreSQL 17.12 ve Redis 8.2.11 aday imajları kullanıldı. |
| İlk backend koşusu | 88 geçti, 1 başarısız. Şifreli restore testi ayrı port için açıkça sahiplenilmiş PostgreSQL araç container'ı bekliyordu. Test başlatıcısına beklenen container adı, etiket ve `AGNOBET_PG_TOOLS_CONTAINER` eklendi. Güvenlik kontrolü korundu ve tam hedefli set yeniden çalıştırıldı. |
| Authentication, RBAC, sensör kaydı ve mTLS | Hedefli sette PASS. TLS ile kayıt ve heartbeat, eşzamanlı kayıt ve rotasyon, ret ve forwarded header kontrolleri dâhil. |
| PostgreSQL ve Redis | İzole 17.12 `SELECT 1` ve ayrı Redis kimlik doğrulamalı `PING` PASS. Canlı Redis API ve worker kimlikleriyle `PING` PASS. Fiziksel 17.12 restore ve 17.6 geri dönüş PASS. |
| API health/readiness | Restore provasında HTTP `200/200`, PostgreSQL ve Redis `up`. Yerel geliştirme API'sinin yapılandırılmış loopback adresinde her iki istekte de `ConnectError`. Canlı HTTP doğrulaması açık. |
| Frontend TypeScript | `pnpm --filter @agnobet/web typecheck` exit 0. |
| Zeek | Sürüm, Node yokluğu, dinamik bağ, sentetik PCAP ve normalize olay doğrulamaları PASS. |
| Image taraması | Altı imajın iki DB snapshot'ı ile taranması tamamlandı. Sonuçlar Bölüm 5'te. |

Değişiklik Compose kesim örneğiyle sınırlı olduğundan geniş frontend E2E, Suricata ve üretim kapasite senaryoları tekrarlanmadı. Önceki koşular bu alanlarda tarihsel kanıt olarak tutuldu.

## 10. Git ve kanıtların korunması

Başlangıçtaki 92 değişmiş veya izlenmeyen dosyadan 91'i SHA-256 karşılaştırmasında aynı. Tek mevcut dosya farkı, R4'ten kalan eski imaj varsayılanını düzelten PostgreSQL kesim örneği. R6 raporu eklendi. Son durumda 36 değiştirilmiş ve 57 izlenmeyen dosya, boş index, aynı HEAD ve `git diff --check` exit 0. Git'e secret eklenmedi. R4/R5 arşivleri ve başlangıçtaki named volume'ler korundu. İki yeni restore volume'ü inceleme için durdurulmuş ortamda tutuluyor. Canlı container kimliği, digest'i, PGDATA mount'u, 17.6 ve `0011` son kontrolde eşleşti. Commit, push, production deploy, canlı yakalama ve public ingestion açma işlemi yapılmadı.

## 11. Açık riskler

- Kalan 15 Zeek CVE'si ve tarama kapısı açık. İmzalı Trixie güvenlik/point güncellemesi çıktığında aynı digest karşılaştırması ve PCAP regresyonu tekrarlanmalı.
- Canlı 17.6 ile çalışan Redis imajlarının güvenlik kapıları ve uygulamanın yerel HTTP erişimi açık. 17.12 kesim provası, canlı pencere hazırlığını doğruladı. En güncel veri, yazarların durdurulması ve operasyonel geri dönüş ölçümleri bakım penceresinde doğrulanır.
- R4 verifier içeren arşivlerin etkinleştirilmesi ve harici credential kapsamı açık. Üretim PKI/KMS, değiştirilemez audit, şifreli off-host yedek, WAL/PITR, HA ve uzun kapasite provası güvenlik/operasyon kapıları açık.

## 12. Kullanıcı onayı gereken işlemler

- Canlı PostgreSQL kesimi, yazarların durdurulması, geri dönüş süresi ve istemcilerin yeniden açılması için bakım penceresi ve açık onay.
- Erişimi etkileyen credential rotasyonu veya oturum sonlandırma için ayrı onay. R4 arşivinden geri dönüşte eski operatör erişimi etkinleştirilmeden önce bu karar alınmalı.

## 13. Phase 5C kabul değerlendirmesi

Phase 5C **BLOCKED**, production **NO-GO**. Zeek HIGH kapısı açık. Canlı PostgreSQL 17.6 geçişi ve kullanıcı erişimini etkileyen credential işlemleri onaya bağlı. Phase 5D başlatılmadı.

**PHASE 5C-R6 BLOCKED — SECURITY GATES REMAIN**
