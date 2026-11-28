# AğNöbet — Phase 5C-R8 güvenlik kanıtı ve çalışma zamanı kabulü

**Tarih** 28 Kasım 2026  
**Phase 5B** ACCEPTED/CLOSED  
**Phase 5C** BLOCKED  
**Production** NO-GO

## 1. Yönetici özeti

`runtime-minimal` Zeek adayı yalnız ileri laboratuvar doğrulaması için seçildi. İki Ubuntu imajı da aynı Trivy veritabanıyla yeniden tarandı ve **0 CRITICAL / 0 HIGH** gösterdi. Aynı sentetik PCAP iki imajda da **11 olay / 0 ret** verdi. İmzalı Zeek kaynak arşivi, Ubuntu taban katmanları, paket envanteri, R6 payload'ı ve Ubuntu native configure kanıtı doğrulandı. Son üretim binary'sinin kaynak ve link kapsamını uçtan uca gösteren kanıt hâlâ eksik.

PostgreSQL 17.12 ve Redis 8.2.11 yamalı adayları aynı CRITICAL/HIGH kapısını geçti. Redis'in izole provasındaki ilk AOF kopyası iki digest'te de bekleyen stream kaydını geri getirmedi. Kontrollü rewrite sonrası aday ve rollback kopyaları eşleşti. Canlı PostgreSQL 17.6, migration `0011`, ve canlı Redis mevcut digest'lerinde kaldı.

R8 sırasında Redis başlatma argümanlarını incelerken canlı yerel `default` hesabının parolası araç çıktısına yansıdı. İzleyen bellek içi prob değerin hâlâ kabul edildiğini doğruladı. API ve worker parolaları bu değerle eşleşmedi. Risk açık ve rotasyon ayrı kullanıcı onayına bağlı.

## 2. Zeek güvenlik incelemesi

Başlangıç `main`, HEAD `79cc26c4262885b2e0171070c6e83d14624bcea8`, 36 değiştirilmiş ve 59 izlenmeyen dosya. R7/R6 raporları, Phase 5C kabul matrisi, Dockerfile, offline adapter, PCAP testleri, taramalar, CycloneDX, cutover ve credential belgeleri incelendi. [R7](PHASE_5C_R7_REPORT.md) · [R6](PHASE_5C_R6_REPORT.md) · [Üretim kabul matrisi](phase-5c-production-readiness.md).

- Taban OCI indeks digest'i `sha256:d66b366dac61b575bee2aef07e9c26e8070096fbe84a3d4d3eb0da069b5d76db`, amd64 manifesti `sha256:0d5255be560e2d2ddcfbfda88549e9e815ef29e7cd7fc62183d5709e6e2963c6`. İki adayın amd64 manifesti bu tabanın iki rootfs katmanıyla başlıyor. OCI attestation bağlantısı ve blob hash'leri doğrulandı.
- Paket kökeni kurulu binary/source paket adı ve sürümü üzerinden kaydedildi. Tabanla eşleşen satırlar sabit OCI tabanına, eklenen/güncellenen satırlar APT katmanlarına bağlandı. R7 build logunda imzalı Ubuntu arşivinden CA ve OpenSSL bootstrap, diğer runtime paketleri için `20261127T180000Z` snapshot kanıtı var. Paket bazlı doğrulama ve sınırları Bölüm 4'te. [Dockerfile](../../deploy/production-example/Dockerfile.zeek-ubuntu) · [Ubuntu Snapshot](https://snapshot.ubuntu.com/).
- İki adayda Zeek ELF SHA-256 `b92a8c1712cc4b5b8c62f34d4a5ac144675ec669d882df86cd3f3ef27d86ee07`. R6 ile iki adayda aynı kurulum ağacı kullanılıyor. Ağaç dosyaları ve symlink hedefleri iki aday arasında eşit. ELF yükleyici taramasında eksik kitaplık ve libnode yoktu. Offline adapter root'suz, ağsız, salt okunur input ve policy ile çalıştı. Dış eklenti ve bütün protokol yollarının dinamik yükü ayrı doğrulama gerektiriyor.

Trivy **0.69.3**, image digest `sha256:bcc376de8d77cfe086a917230e818dc9f8528e3c852f7b1aff648949b6258d1c`. Aqua DB **2026-11-28 07:04:51 UTC**, SHA-256 `a90567eaa4662d6c6c01dcb12c52d2d614a48ba972f6246c872c5ce83f891f3f`. R8'de dört sabit OCI arşivi aynı DB ile ağsız yeniden tarandı. Ignore/VEX istisnası uygulanmadı. [Trivy DB](https://github.com/aquasecurity/trivy-db).

| Tarama | OCI indeks SHA-256 | CRITICAL / HIGH | MEDIUM / LOW | Kapı |
| --- | --- | ---: | ---: | --- |
| Zeek runtime | `432429c35cb5fce52f0f3ff1d2dd436cedfd1adb90a6d9653c24cbd0a364a498` | 0 / 0 | 58 / 5 | PASS |
| Zeek runtime-minimal | `fbffe5246dfdd863f8a7e8803b39a0911288a9f5bef22ea9c517adc802760737` | 0 / 0 | 55 / 5 | PASS |
| PostgreSQL 17.12 yamalı | `6409b11fe88dfbfa0edb12ec9b8b38c6a79c88a1ecee224b8ab15ce67c96f84e` | 0 / 0 | 6 / 4 | PASS |
| Redis 8.2.11 yamalı | `54c0b4474eaab9c1e4c1511bffa8fb606fa5bb09577d339d4494b28aaa987d1b` | 0 / 0 | 1 / 0 | PASS |

## 3. Canonical advisory değerlendirmesi

R7'nin 15 CVE'lik Canonical karşılaştırması, R8 kurulu paket sürümleri ve tam Trivy çıktısı ile eşleştirildi. Canonical'de **Needs evaluation**, erteleme ve Trivy'de görülmeyen kayıtlar açık risk olarak tutuldu. Güvenlik etkisi izole PCAP çalışma biçimiyle sınırlı değerlendirildi. [R7 aday karşılaştırması](PHASE_5C_R7_REPORT.md#6-cve-bazında-açık-kalan-bulgular).

| Durum / CVE | Paket ve kanıt | Erişim, etki ve karar |
| --- | --- | --- |
| **Giderildi** · CVE-2026-0799, CVE-2026-6554 | `libpcap0.8t64=1.10.6-1ubuntu1.2`. Canonical eşikleri sırasıyla `1.10.6-1ubuntu1.1` ve `1.10.6-1ubuntu1.2`. | PCAP/BPF doğrudan bağımlılığı. Kurulu sürüm iki düzeltme eşiğini karşılıyor. [0799](https://ubuntu.com/security/CVE-2026-0799) · [6554](https://ubuntu.com/security/CVE-2026-6554) |
| **Sürüm kanıtıyla sonuçlandı** · CVE-2025-69720, CVE-2026-16742 | ncurses `6.6+20251231-1` Resolute kaydında etkilenmiyor. `libsystemd0=259.9-0ubuntu0.1` eşik `259.5-0ubuntu3.4` üzerinde. | `infocmp` mevcut, systemd kitaplığı dolaylı bağlı. İlgili kurulu sürümler için kapatma kanıtı var. [ncurses](https://ubuntu.com/security/CVE-2025-69720) · [systemd](https://ubuntu.com/security/CVE-2026-16742) |
| **Paket yüzeyi kaldırılmış** · CVE-2026-119373, CVE-2026-119374, CVE-2026-119379 | İki imajın dpkg ve dinamik link envanterinde SQLite yok. | Etkilenen bağımsız SQLite paketi ve gözlenen dinamik yol bulunmadı. Gömülü kaynak kapsamı için mutlak yokluk iddiası yapılmadı. [119373](https://ubuntu.com/security/CVE-2026-119373) · [119374](https://ubuntu.com/security/CVE-2026-119374) · [119379](https://ubuntu.com/security/CVE-2026-119379) |
| **Açık değerlendirme** · CVE-2026-107494, CVE-2026-124709 | `libssl3t64`, `openssl`, legacy provider `3.5.5-1ubuntu3.7`. Resolute OpenSSL değerlendirmesi açık, R8 tam taramasında kayıt yok. | SSL/crypto Zeek'in doğrudan bağımlılığı. Ağsız PCAP, OpenSSL QUIC sunucusu/peer yolu açmadı. Zeek'in pasif protokol işleme kapsamından OpenSSL backport sonucu çıkarılamaz. [107494](https://ubuntu.com/security/CVE-2026-107494) · [124709](https://ubuntu.com/security/CVE-2026-124709) |
| **Açık** · CVE-2026-76642, CVE-2026-78408, CVE-2026-78410 | util-linux `2.41.3-3ubuntu2.2` kaynak ailesi. Üç CVE'nin her biri 8 → 7 MEDIUM kayıt. | Minimal adayda `mount` ve `umount` yok. `libmount1`, `nsenter` ve diğer paketler duruyor. Adaptör ayrıcalıklı mount veya namespace işlemi çalıştırmıyor. Genel runtime kullanımı değişirse bu varsayım yeniden incelenir. [76642](https://ubuntu.com/security/CVE-2026-76642) · [78408](https://ubuntu.com/security/CVE-2026-78408) · [78410](https://ubuntu.com/security/CVE-2026-78410) |
| **Açık değerlendirme** · CVE-2026-78409 | Aynı util-linux ailesi, Canonical değerlendirmesi açık. Tam taramada kayıt yok. | Minimalde komut kaldırıldı, kitaplık ve dağıtım değerlendirmesi açık kaldı. [Canonical](https://ubuntu.com/security/CVE-2026-78409) |
| **Açık** · CVE-2026-54369 | `libacl1=2.3.2-2`. Canonical backport kapsamı nedeniyle düzeltmeyi uygulamamış. | Temel araçların ACL kitaplığı mevcut. Düşük ayrıcalık ve salt okunur mount'lar bu probda maruziyeti daraltıyor. Paket riski açık. [Canonical](https://ubuntu.com/security/CVE-2026-54369) |
| **Açık** · CVE-2026-9538 | `perl-base=5.40.1-7ubuntu0.3`, MEDIUM, Trivy sabit sürüm alanı boş. | Perl mevcut, `Archive::Tar` modülü yükleme probunda bulunmadı. Dağıtım kaydı açık. [Canonical](https://ubuntu.com/security/CVE-2026-9538) |
| **Açık ek bulgu** · CVE-2026-97054 | Resmî tabandan gelen `pebble` Go stdlib `v1.27.3`, MEDIUM, Trivy düzeltme eşiği `1.27.4`. | Zeek adapter'ı bu süreci başlatmıyor. Yeni taban seçilirken tekrar kontrol edilir. [R7 taban ve SBOM](PHASE_5C_R7_REPORT.md#5-güvenlik-tarama-sonuçları) |

## 4. Tamamlanan ve eksik SBOM çalışmaları

- Resmî Zeek arşivi iki upstream uçtan alındı. İkisi de 101.149.818 bayt ve SHA-256 `fbee2eb5ee6ebd64ef0db830fbb9fa1d702d58807643c719e8338a59329197f2`. Ayrı OpenPGP imzası doğrulandı. İmzalayan alt anahtar `E9690B2B7D8AC1A19F921C4AC68B494DF56ACC7E`, Zeek'in yayımladığı birincil parmak izi `962FD2187ED5A1DD82FC478A33F15EAEF8CB8019`. [Zeek kaynak ve anahtar](https://zeek.org/get-zeek/) · [9.0.1 release](https://github.com/zeek/zeek/releases/tag/v9.0.1).
- CycloneDX 1.6 OS kapsamı runtime için **105/105**, minimal için **104/104** dpkg paketi. Ad ve sürüm çiftleri gerçek container envanteriyle eşleşti. Her iki SBOM'da ayrıca Ubuntu OS, Pebble ve 11 Go bileşeni bulunuyor. Bu oranlar dpkg paketlerine ait. Tam binary/SBOM kapsamı için güvenilir payda henüz yok.
- İlk APT build logunda dokuz kurulu satır için tam indirme satırı yoktu. Ayrı container'ın yazılabilir katmanında imza doğrulamalı snapshot indeksleriyle bu dokuz kurulu sürümün hepsi tekrar eşleşti. `adduser`, D-Bus, keyutils ve netlink satırları Resolute Main. Dört Kerberos satırı aynı sürümle Resolute Updates ve Security Main'de. İki pocket'ta da aynı sürüm olan paketler için ilk derlemenin seçtiği pocket kesinleşmedi. `apt-policy-origin.txt` eşleşmeleri içeriyor.

| Sınıf | Kaynak, sürüm ve lisans kanıtı | Binary bağı |
| --- | --- | --- |
| Zeek ve dağıtılan C/C++ kitaplıkları | Zeek **9.0.1** BSD-3-Clause. Broker **2.8.0-dev.329** (`7cc7a56b`), Spicy/HILTI **1.17.0** (`bb47cff8`), ilgili `COPYING`/lisans metinleri doğrulandı. | Broker, BinPAC, Spicy ve HILTI ayrı ELF dinamik kitaplıklar. R5 build logu, R6 OCI digest'i, R8 aynı payload hash'i ve `ldd` kanıtı var. |
| Statik/nesne derlemeleri | CAF core/io/net **0.18.5** (kaynak ve native CMake), c-ares **1.34.8** (`c7a3138d`, MIT), Paraglob **0.7.0-8** (`a77a1702`, BSD-3-Clause), HighwayHash (`5ad3bf84`, Apache-2.0), Spicy fiber (MIT), reproc **14.2.4** (MIT) ve JustRX (BSD) kaynak/lisans kanıtlarına sahip. | R5 build logunda ilgili objeler/statik arşivler ve R8 native grafiğinde target'lar var. Build'de üretilen her arşivin final ELF'e girdiği varsayılmadı. |
| Başlıklar ve dolaylı kaynaklar | RapidJSON **1.1.0** (`6089180e`, MIT ve vendor notices), nlohmann/json **3.11.3** (MIT), utfcpp **4.2.0** (BSL-1.0), utf8proc **2.11.3** (MIT/Unicode notice), SafeInt **3.0.26** (MIT), expected-lite (`3583e95b`, BSL-1.0), out_ptr ve LibACA. | Arşiv dosyası, lisans hash'i ve varsa Git linki kaynak envanterinde. Başlık-only veya isteğe bağlı kaynaklar paket SBOM'unda görünmüyor. Son link kapsamı ek kanıt gerektiriyor. |
| Diğer derleme/isteğe bağlı bileşenler | Prometheus-cpp **1.2.4** (MIT), IXWebSocket **12.0.1** (BSD-3-Clause), light_pcapng ve libkqueue izleri. ZeekJS **0.24.0** arşivde mevcut, yapılandırmada devre dışı. | Ağaç ve R5/R8 configure kanıtına göre kayıtlı. Test-only, build-only ve derlemeye alınmayan bileşenler final binary kapsamına otomatik eklenmedi. |
| Ubuntu dinamik sistem bağımlılıkları | libpcap, OpenSSL/crypto, Kerberos/GSS, libzmq, zlib, MaxMindDB, libstdc++ ve dolaylı D-Bus, systemd, zstd ve netlink. Ubuntu binary/source sürümleri makine envanterinde. | Final imajdaki `ldd` yolları ve dpkg purl'ları kontrol edildi. Gömülü kod, `dlopen`, lisans bildirimleri ve link-map ayrı kanıt gerektiriyor. |

Ham CycloneDX dosyaları değiştirilmedi. Ek kaynak envanteri, arşiv SHA-256, Git linkleri, lisans dosyası hash'leri ve build izleri ayrıca tutuldu. Bu zincir, tarihsel derleme ile iki final imaj arasındaki payload aynılığını gösteriyor. Bayt düzeyinde kaynak rebuild ve eksiksiz per-object link-map/redistribution denetimi açık. Kanıt dizini `%LOCALAPPDATA%/AgNobet/phase5c-r8-20261128`. İlgili dosyalar `zeek-*-provenance.json`, `zeek-*-linkage.txt`, `zeek-*-sbom.cdx.json`, `zeek-source-inventory.json` ve `native-configure/`.

## 5. Seçilen veya reddedilen Zeek adayı

| Aday | İşlev ve güvenlik | Bakım, boyut ve karar |
| --- | --- | --- |
| Ubuntu runtime-minimal | 0 C/H, 55 M / 5 L. Aynı PCAP geçti. Paketten `mount` çıkarıldı, dpkg/CycloneDX kapsamı korunuyor. Açık Canonical durumları ortak. | Yaklaşık 1,948 GB. Üç MEDIUM eşleşme azalıyor. Basit APT değişikliği ve aynı Canonical LTS bakım yolu. **ACCEPTED FOR FURTHER VALIDATION** · laboratuvar. |
| Ubuntu runtime | 0 C/H, 58 M / 5 L. Aynı PCAP geçti. `mount` taban paketi var. | Yaklaşık 1,947 GB. Referans olarak korunur. **REJECTED** · ileri aday seçimi. |
| Üretim Zeek seçimi | Açık advisory'ler ve eksik nihai kaynak/işletim kanıtı. | **BLOCKED — ADDITIONAL EVIDENCE REQUIRED**. Ingest/production varsayılanı değiştirilmedi. |

**Native kararı.** Adayların bugünkü ağsız laboratuvar kullanımı için mevcut ABI ve PCAP kanıtı yeterli. Üretim hedefinde final binary için yeni Ubuntu kaynak build'i, program link-map ve lisans kanıtı gerekiyor. Ortam **16 vCPU**, Docker RAM **7,93 GB**, host serbest disk yaklaşık **266 GB**. R5 tam derlemesi 4 iş ile yaklaşık 36 dk sürdü. R8'de imzalı arşiv, Ubuntu APT snapshot ve aynı Node'suz yapılandırmayla ağsız `configure`/CMake üretimi geçti. CMake aşaması **50,2 sn**. CMakeCache, compile commands, target grafiği ve kurulu paket sürümleri dışa aktarıldı. Tam compile/link, native image ya da native PCAP sonucu üretilmedi.

İzole tam derleme planı mevcut host ölçüsünde **4 build işi**, aynı Ubuntu digest/snapshot ve arşiv SHA-256/PGP ile başlar. `native-configure/build-packages.tsv` sürümleri kilit olarak kullanılır. Bunlara GCC/G++ 15 `15.2.0-16ubuntu1`, CMake `4.2.3-2ubuntu2`, CA `20260816ubuntu0.26.04.2` ve bootstrap OpenSSL `3.5.5-1ubuntu3.7` dahil. Elde edilen imaj ayrı tag ve digest ile tutularak mevcut adaylara dokunulmaz. Link haritası, lisans notice, kaynak SBOM ile imaj SBOM eşleştirmesi, sonra aynı tarama ve geniş offline PCAP/ABI seti çalıştırılır.

## 6. PostgreSQL ve Redis geçiş hazırlığı

**PostgreSQL.** Canlı `17.6`, migration `0011`, kaynak volume `agnobet_postgres-data`. Yamalı 17.12 digest'i ve 0 C/H doğrulandı. R4 tarihsel ve R5 tam yedek SHA-256 değerleri yeniden eşleşti. R5 tam arşivi ayrı, ağsız tmpfs'te 17.12 `pg_verifybackup` ile tekrar doğrulandı. R6'da 40 tablo, 4 DB, 4 rol, runtime bağlantısı ve ayrı 17.6 rollback geçti. R8 canlı kesim uygulamadı. [R6](PHASE_5C_R6_REPORT.md#7-postgresql-1712-geçiş-provası) · [R7](PHASE_5C_R7_REPORT.md#9-postgresql-cutover-hazırlığı) · [Pasif override](../../deploy/production-example/compose.postgres-17.12-cutover.example.yml).

Yazıcılar ve iş kabulü onaylı pencerede durdurulur. Yeni WAL'lı tam yedek, manifest ve SHA-256, kaynak volume korunarak yeni boş volume'de doğrulanır. Migration, veri/rol, indeks/eklenti ve 17.12 API smoke'u yazılar öncesinde geçmelidir. Zaman, eşitlik veya readiness hatasında eski 17.6 digest ve ayrılan volume ile rollback yapılır. Yeniden açılan yazılar varsa ayrı uzlaştırma gerekir.

**Redis.** Canlı 8.2.11 `da23c247…` ve `agnobet_redis-data` korunuyor. Aday aynı sürümü upstream entrypoint ve ACL uyumuyla, yamalı Alpine OpenSSL kitaplıkları üzerinden kullanıyor. İzole sentetik denemede üç stream girdisi ve bir PEL kaydı yazıldı. İlk sıradan AOF kopyasında aday ve eski digest üç girdiyi açtı, PEL **0** oldu. AOF kapalı izole RDB restore'u **3/1** verdi. Durum, ilk fixture'da AOF paketinin tek başına PEL eşitliğini kanıtlamadığını gösterdi. Yeni provada writer quiescence ve tamamlanmış `BGREWRITEAOF` sonrasında hash'li kopya, adayda **5,6 sn**, eski digest rollback'inde **4,9 sn** içinde **3 stream / 1 PEL**, anahtar değeri, API/worker ACL probu, yanlış parola reddi ve API yazma reddini korudu. Süreler sentetik prova ölçümü. [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

Redis hazırlığı **PARTIAL**. Pencerede producer/consumer tahliyesi, stream ve PEL referansı, tamamlanmış rewrite, bütün multipart AOF dizini ve manifest, RDB ve erişimi kısıtlı ACL yedeği gerekir. Aday ve eski digest ayrı restore'lardan aynı data/ACL/PEL'i verir. Readiness, yetki, queue parity veya süre başarısızsa yazılar açılmadan eski volume ve digest'e dönülür. Canlı Redis/PG cutover, writer durdurma, rollback penceresi, credential/ACL değişikliği, harici veri taşıma ve production deploy ayrı kullanıcı onayı gerektirir.

## 7. Credential güvenlik durumu

Yerel PostgreSQL eski operatör credential'ı **VERIFIED REVOKED**. Etkin erişim aynı loopback TCP/SCRAM hedefinde çalıştı ve tarihsel değer `28P01` aldı. Eski değer yerel API DB, migrator DB ve Redis API/worker profilleriyle eşleşmedi. Bu ölçüm harici ortam veya tarihsel verifier için üretim kanıtı sağlamıyor.

**Redis default credential BLOCKED.** R8’de doğrudan container başlatma argümanlarını yazdıran inceleme komutu, parola değerini araç çıktısına yansıttı. Değer rapora yazılmadı. Bellek içi doğrulama bu değerin canlı `default` hesabında TCP üzerinden kabul edildiğini ve yerel Compose Redis parolasıyla eşleştiğini gösterdi. API ve worker kullanıcıları ayrı değerler kullanıyor. `default` ACL kaydı etkin ve tüm komutlar ile anahtarları kapsıyor. Docker host yayını loopback ile sınırlı. Bu parola açığa çıkmış olarak ele alınır. Onaylı bakımda yeni credential/ACL, tüketici envanteri ve eski parola reddi doğrulanır. Başlatma argümanında plaintext secret bırakmayan onaylı secret/ACL yöntemi uygulanır. Rotasyon veya oturum iptali bu tur yapılmadı.

Tarihsel backup'larda credential riski **BLOCKED**. Restore izole ve ağsız kalır. Tarihsel verifier ile açıldığı doğrulanan cluster'da gerekli yönetim kanalı, onaylı yeni değer, eski değer reddi ve etkilenen oturum/token iptal kanıtı hazır olmadan erişim verilmez. Üretim secret kapsamı **BLOCKED**, ortam bazında sahiplik ve yeniden kullanım kanıtı eksik. [R4 credential operasyonları](phase-5cr-r4-operations.md) · [Secret yönetimi](../architecture/secret-management.md).

## 8. Üretim kabul engelleri

| Başlık | Durum | Kanıt veya kalan koşul |
| --- | --- | --- |
| Yerel loopback auth/readiness | **COMPLETE** | R8 HTTP, login/RBAC ve sensör sayfası kanıtı. |
| Yerel Redis default credential | **BLOCKED** | Açığa çıkan geniş yetkili parola aktif. Onaylı rotasyon ve eski değer reddi gerekli. |
| Tarihsel yedek credential ve restore sonrası iptal | **BLOCKED** | R4 restore ailelerine özgü verifier/token kapsamı. Onaylı rotasyon ve negatif doğrulama gerekli. |
| Üretim secret kapsamı ve harici PKI/KMS | **BLOCKED** | Lab mTLS var. Harici CA/CSR/keystore, KMS/escrow, yenileme, iptal ve anahtar kurtarma kanıtı bekleniyor. |
| Değiştirilemez audit | **BLOCKED** | Yerel append-only/checkpoint kanıtı mevcut. Ayrı güven alanı ve hedef DB-down senaryosu eksik. |
| Off-host şifreli backup | **BLOCKED** | İzole restore ve arşiv bütünlüğü kanıtı var. Harici şifreli kopya, anahtar ayrımı ve restore testi bekleniyor. |
| WAL/PITR | **BLOCKED** | WAL içeren tam backup kanıtı var. Sürekli arşiv ve hedef zaman restore'u yok. |
| Yüksek erişilebilirlik | **NOT STARTED** | Hedef topolojide failover, fencing, rejoin ve host kaybı egzersizi yok. |
| Kapasite ve yük | **PARTIAL** | Sınırlı lab kanıtı var. Hedef workload, soak ve ölçülmüş RPO/RTO eksik. |
| Üretim runtime ve bağımlılık güvenliği | **BLOCKED** | Dört adayın C/H kapısı geçti. Üretim digest zinciri, Canonical triage ve mevcut PostgreSQL/Redis cutover bekliyor. |

## 9. Test sonuçları

| Kontrol | R8 sonucu |
| --- | --- |
| Zeek runtime ve runtime-minimal | Her biri Zeek 9.0.1, engine exit 0, 7 log, 11 olay, 0 ret. DNS/HTTP/TLS/SSH analyzer, aynı PCAP SHA-256, R4 olay eşitliği ve ham satır lineage doğrulandı. |
| Image tarama ve SBOM | 4 OCI arşivi, her birinde 0 C/H. Zeek dpkg/CycloneDX karşılaştırması 105/105 ve 104/104. Tarama çıktıları UTF-8 ile tekrar doğrulandı. |
| Backend hedefli | **89 passed in 40.99s**, exit 0. Auth/RBAC, HTTP, mTLS ve güvenli restore seti ayrı PostgreSQL/Redis adaylarıyla. |
| Frontend TypeScript | `pnpm --filter @agnobet/web typecheck`, exit 0. |
| API ve tarayıcı | Yerel API `/health/live` ve `/health/ready` 200, PostgreSQL/Redis up. Oturumsuz sensör yolu girişe yönlendi. Yetkili login 200, sensör paneli ready ve sensör API 200. Logout sonrası `/auth/session` 401. |
| PostgreSQL/Redis | PostgreSQL 17.6 ve `0011`, izole 17.12 SELECT 1, PG yedek manifesti PASS. Canlı iki Redis ACL kimliği PING PASS. Redis ilk AOF PEL kontrolü FAIL, rewrite sonrası iki izole restore PASS. |

## 10. Git ve dosya bütünlüğü

Başlangıçtaki 95 mevcut değişmiş/izlenmeyen dosyanın SHA-256 değerleri korundu. Yalnız R8 raporu ve kapanış matrisi eklendi. Son durum 36 değiştirilmiş ve 61 izlenmeyen dosya, aynı HEAD ve boş index. `git diff --check` geçti. Canlı PostgreSQL ve Redis container kimlikleri, image digest'leri, named volume'ler ve mevcut yedekler korundu. Redis credential değeri iki teslim dosyasına veya Git'e eklenmedi. Commit, push, production deploy, kullanıcı credential rotasyonu, public ingestion, canlı capture ve Phase 5D başlatma uygulanmadı.

## 11. Kabul matrisi

[Bağımsız Phase 5C kapanış matrisi](PHASE_5C_CLOSURE_GAP_MATRIX.md) mevcut ölçütleri, kanıtları, riskleri, istisnasız kapanış koşullarını ve kullanıcı onaylarını içeriyor. Yerel MVP alt kümesi ve gerçek üretim gereksinimleri örtüşen Phase 5C kapılarını taşımıyor.

## 12. Sonraki geliştirme için önceliklendirilmiş plan

1. Açığa çıkan Redis default erişimini ayrı onaylı pencerede düzelt. Yetkili tüketici envanterini, yeni değer kabulünü, eski değerin reddini ve yeniden başlatmada secret kaynağını doğrula.
2. `runtime-minimal` için açık Canonical kayıtlarını takip et, sabit native build'i doğrula ve link-map, transitif SBOM/lisans ve geniş offline regresyon kanıtını tamamla.
3. PostgreSQL ve Redis maintenance kapsamını ayrı ayrı onayla. Güncel tam yedekler ve rollback referanslarıyla PG tablo/rol, Redis AOF/ACL/PEL mutabakatı sağla.
4. Mevcut Phase 5C liveness, güvenlik ve operasyon kapılarını kapanış matrisiyle tamamla. Üretime geçişi bağımsız onayla değerlendir.

**Phase 5C BLOCKED. Production NO-GO.**

**PHASE 5C-R8 BLOCKED — SECURITY GATES REMAIN**
