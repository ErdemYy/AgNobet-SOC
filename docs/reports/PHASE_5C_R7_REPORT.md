# AğNöbet — Phase 5C-R7 Zeek, yerel API ve güvenlik kabulü

**Tarih** 28 Kasım 2026  
**Phase 5C** BLOCKED  
**Production** NO-GO

## 1. Yönetici özeti

Ubuntu 26.04 LTS tabanında iki izole Zeek 9.0.1 imajı oluşturuldu. İkisi de aynı sentetik PCAP'te 11 olay ve 0 ret üretti. Ubuntu paket envanteri önceki libpcap bulgularının giderildiğini gösterdi. Tarayıcının 0 CRITICAL / 0 HIGH sonucu, Canonical'in hâlâ açık veya değerlendirmede gösterdiği bulguları kapatmıyor.

Yerel API ve frontend loopback üzerinde yeniden çalışıyor. PostgreSQL 17.6, Redis ve veri volume'leri mevcut container'larda kaldı. PostgreSQL 17.12 kesim planı son hâline getirildi. Canlı geçiş ve erişimi etkileyen credential işlemleri ayrı onay gerektiriyor.

## 2. Başlangıç durumu

- Git `main`, HEAD `79cc26c4262885b2e0171070c6e83d14624bcea8`, 36 değiştirilmiş ve 57 izlenmeyen dosya. R5, R6, kabul matrisi, Zeek tarifi ve PCAP adapter'ı, Docker Compose, migration ve masaüstü başlangıç sözleşmesi incelendi. Güvenlik kabul kapısı CRITICAL ve HIGH kayıtlarına izin vermiyor. [R5](PHASE_5C_R5_REPORT.md) · [R6](PHASE_5C_R6_REPORT.md) · [Üretim kabul matrisi](phase-5c-production-readiness.md).
- Çalışan PostgreSQL 17.6 `agnobet-postgres-1`, port 5432, migration `0011`, volume `agnobet_postgres-data`. Redis 8.2.11 `agnobet-redis-1`, port 6380, volume `agnobet_redis-data`. İkisi de loopback ve Docker health sonucu healthy. API 8000 ve web 3000 başlangıçta dinlenmiyordu.
- R6 referansı `agnobet-zeek:9.0.1-r5-verified`, 0 CRITICAL / 48 HIGH kaydı / 15 benzersiz HIGH CVE ve PCAP'te 11 olay / 0 ret. İmaj CI, Compose veya ingest varsayılanına alınmamış adaydı.

## 3. Zeek alternatiflerinin teknik karşılaştırması

| Yaklaşım | Kaynak, sürüm ve destek | Güvenlik, bağımlılık ve SBOM | Derleme, boyut ve operasyon |
| --- | --- | --- | --- |
| A · Daha küçük Debian Trixie çalışma zamanı | İmzalı Debian 13 + doğrulanmış Zeek 9.0.1. R6 tabanı zaten `trixie-slim`. | R6 sonucunda temel paketleri güvenli biçimde kaldırma alanı sınırlı. Dpkg tabanlı SBOM korunabilir. Aynı paketleri farklı etiketle kullanmak CVE durumunu değiştirmez. | En düşük geçiş maliyeti. Daha agresif Trixie küçültmesi yeniden paketleme ve destek maliyeti getirir. R6 boyutu ve taraması Bölüm 5'te. |
| B · Resmî kaynaktan çok aşamalı build | Zeek 9.0.1 yayın arşivi ve SHA-256 sabit. Node olmadan offline analiz profili derlenebilir. Zeek BSD-3-Clause. | Derleyici ayrı aşamada. Sistem paketleri SBOM'da izlenebilir. Kaynaktan derlenmiş Zeek ve gömülü bileşenler için ek kaynak envanteri gerekir. | Digest ve paket snapshot'ı çözümlemeyi tekrarlanabilir kılar. Tam native build pahalı. Durum ve maliyet Bölüm 4'te. |
| C · Ubuntu 26.04 LTS | Canonical resmî amd64 tabanı, imzalı snapshot, Zeek 9.0.1. Standard güvenlik bakımı Mayıs 2031'e kadar. Ubuntu Main ve Universe kapsamı paket bazında değerlendirilir. | Apt/dpkg ve paket kökenleri korunur. Canonical advisory sonuçları tarama sayısının yanında kontrol edilir. Runtime, glibc ve Zeek'in paylaşılan kütüphane uyumu sınanır. | İkinci dağıtım için paket/advisory takibi gerekir. Son boyut, digest ve testler Bölüm 5 ve 7'de. [Canonical yaşam döngüsü](https://ubuntu.com/about/release-cycle). |
| D · Elle seçilmiş kütüphaneleri taşıma | Yalnız paket yöneticisiyle kurulan, destekli Ubuntu runtime bağımlılıkları ve doğrulanmış Zeek kurulum ağacı kullanıldı. | Salt .so dosyası taşıyan `scratch` yaklaşımında paket/patch, lisans, NSS ve dolaylı yükleme kapsamını elle yönetmek gerekir. Bu yöntemle güvenlik taraması kapsamı azalma riski taşır. | Paket yönetimli aday küçük bir runtime katmanı ekliyor. Paket veritabanını ve lisans izlerini elle yeniden kurma maliyeti için ayrı imaj üretilmedi. |
| E · Resmî Zeek dağıtımı | `zeek/zeek:9.0.1`, Debian 13. Üretici tarafından yayımlanan referans. 8.x serileri 9.0.1 uyumluluk hedefinin dışında. | Stok imaj Node.js, libnode115 ve yerleşik JavaScript eklentisini içeriyor. İzole PCAP çalıştı. Güvenlik ve Node içermeme koşulları ayrı değerlendirilir. | Düşük build maliyeti. Daha geniş araç zincirinin bakım/güvenlik kapsamı da gelir. İncelenen digest ve boyut Bölüm 5'te. [Resmî Zeek imajı](https://hub.docker.com/r/zeek/zeek) · [Zeek sürümleri ve lisans](https://github.com/zeek/zeek). |

## 4. Oluşturulan adaylar

Her iki aday, Canonical Ubuntu 26.04 amd64 tabanını, imzalı APT arşivini ve doğrulanmış R6 Zeek 9.0.1 kurulum ağacını kullanıyor. Ubuntu taban indeksi `sha256:d66b366dac61b575bee2aef07e9c26e8070096fbe84a3d4d3eb0da069b5d76db`, amd64 manifesti `sha256:0d5255be560e2d2ddcfbfda88549e9e815ef29e7cd7fc62183d5709e6e2963c6`. APT snapshot `20261127T180000Z`. TLS bootstrap için imzalı Ubuntu deposundan çözülen `ca-certificates=20260816ubuntu0.26.04.2` sürümü kaydedildi. CA'nın ilk çözümlemesi canlı depoya bağlı. Paket sürümleri, snapshot ve Zeek kaynağı sabit olsa da bayt düzeyinde yeniden üretim bu tur ölçülmedi. [Dockerfile](../../deploy/production-example/Dockerfile.zeek-ubuntu) · [Ubuntu APT snapshot](https://snapshot.ubuntu.com/).

- **Ubuntu runtime.** `runtime` hedefi, `--build-context build=oci-layout://…@sha256:bb9326237108250997dcbb4ff579691a77d41042ed94f2f5151d77f4d494e209` ile R6 arşivinin doğrulanmış OCI layout'unu kullanır. Taşınan tek dizin `/usr/local/zeek`. Debian sistem kitaplıkları taşınmadı. Ubuntu'daki dinamik bağımlılıklar `ldd` ve paket envanteriyle doğrulandı. Zeek ELF SHA-256 `b92a8c1712cc4b5b8c62f34d4a5ac144675ec669d882df86cd3f3ef27d86ee07` R6 ile eşit.
- **Ubuntu runtime-minimal.** Aynı girdi ve `runtime-minimal` hedefi. APT simülasyonu yalnız `mount` paketini seçince paket ağsız aşamada normal purge ile kaldırıldı. `dpkg --audit` temiz ve `mount` / `umount` komutları yok. `libmount1` ve `nsenter` taban paketlerinde duruyor. Bu paket kaldırma gerçek çalışma yüzeyini azaltıyor. İmaj katmanı nedeniyle boyut kazanımı ölçülmedi.

Her iki hedef `linux/amd64` için yerel Buildx ile üretildi. Son kullanıcı UID 10001. Adapter UID 65534 ile çalıştı. Node, nodejs, libnode, JavaScript eklentisi, derleyiciler, Make ve CMake final çalışma zamanı denetiminde bulunmadı. Zeek ağacının tüm dosya hash'leri ve sembolik bağlantı hedefleri R6 ile eşleşti. Dağıtılan Zeek ağacında BSD lisans metni bulundu.

Native Ubuntu seçeneği, Zeek upstream `v9.0.1` arşivini GitHub yayın varlığının SHA-256 değeri `fbee2eb5ee6ebd64ef0db830fbb9fa1d702d58807643c719e8338a59329197f2` ile doğrulayacak ayrı aşamada tanımlı. İlk deneme CA sertifikası yokken TLS doğrulamasında durdu. CA bootstrap sonrasında imzalı build paketleri kuruldu. Kaynak indirme aşaması bitmedi ve geçmiş tam derlemenin yaklaşık 36 dakikalık maliyetiyle birlikte değerlendirilerek bu deneme sonlandırıldı. İki başarılı aday yalnız R6'nın resmî kaynaktan derlenmiş payload'ını kullanıyor. Cross-ABI sınaması Bölüm 7'deki kullanımı kapsıyor. Yeni Zeek sürümleri için native derleme ve geniş regresyon ayrıca gerekli. [Zeek 9.0.1 yayını](https://github.com/zeek/zeek/releases/tag/v9.0.1) · [Buildx OCI bağlamı](https://docs.docker.com/reference/cli/docker/buildx/build/).

## 5. Güvenlik tarama sonuçları

Trivy **0.69.3**, scanner digest `sha256:bcc376de8d77cfe086a917230e818dc9f8528e3c852f7b1aff648949b6258d1c`. Aqua DB şema 2, güncelleme **28 Kasım 2026 07:04:51 UTC**, SHA-256 `a90567eaa4662d6c6c01dcb12c52d2d614a48ba972f6246c872c5ce83f891f3f`. Dört OCI arşivi aynı DB ile **28 Kasım 2026, 10:52–11:01 UTC** arasında ağsız tarandı. Ignore, VEX, bulgu istisnası veya tarayıcı çıktısı değişikliği uygulanmadı. [Trivy DB](https://github.com/aquasecurity/trivy-db).

| İmaj | OCI indeks SHA-256 | Boyut (Docker, GB) | C / H paket kaydı | Benzersiz HIGH CVE | Trivy kapısı |
| --- | --- | ---: | ---: | ---: | --- |
| R6 Zeek | `bb9326237108250997dcbb4ff579691a77d41042ed94f2f5151d77f4d494e209` | 1,981 | 0 / 48 | 15 | FAIL, exit 9 |
| Ubuntu runtime | `432429c35cb5fce52f0f3ff1d2dd436cedfd1adb90a6d9653c24cbd0a364a498` | 1,947 | 0 / 0 | 0 | PASS, exit 0 |
| Ubuntu runtime-minimal | `fbffe5246dfdd863f8a7e8803b39a0911288a9f5bef22ea9c517adc802760737` | 1,948 | 0 / 0 | 0 | PASS, exit 0 |
| Resmî Zeek 9.0.1 | `524cb0ce29f26a6a954fb9c357a8f92b95812476d8240f0ece26617ace249dd0` | 0,699 | 8 / 227 | 109 | FAIL, exit 9 |

Resmî `latest` etiketi aynı 9.0.1 digest'ini veriyor. Resmî imaj Debian 13.7, R6 Debian 13.8, yeni adaylar Ubuntu 26.04 olarak algılandı. Ubuntu runtime tam taramada **58 MEDIUM / 5 LOW**, runtime-minimal **55 MEDIUM / 5 LOW** üretti. Aradaki üç eşleşme, kaldırılan `mount` paketinde CVE-2026-76642, CVE-2026-78408 ve CVE-2026-78410 kayıtları. Başka bulgu farkı yok. `libmount1` ve diğer kurulu util-linux kayıtları kalıyor.

CycloneDX 1.6 envanterleri R6'da **90 dpkg paketi + OS**, resmî imajda **158 dpkg paketi + OS** içeriyor. Ubuntu runtime ve runtime-minimal sırasıyla **105 ve 104 dpkg paketi** içeriyor. İkisinde OS, `/usr/bin/pebble` Go ikilisi ve 11 Go bağımlılığı bulundu. Dpkg kaydı bulunmayan Pebble ikilisinin SHA-256 değeri resmî Ubuntu tabanıyla eşleşti. Pebble'da Go stdlib `v1.27.3` için CVE-2026-97054 MEDIUM, Trivy düzeltme eşiği 1.27.4. Zeek adapter'ı Pebble'ı başlatmıyor. Trivy, kaynaktan derlenen Zeek ikilisinin ve gömülü C/C++ bileşenlerinin tamamını paket olarak tanımlayamıyor. Bu kapsam için Zeek kaynak arşivi, OCI payload ve ELF SHA-256 kaydedildi. Tam transitif kaynak SBOM'u ve yeniden dağıtım lisans envanteri sonraki kabul işidir.

Ham paket/CVE/düzeltme sürümü kayıtları, tam Ubuntu taramaları ve CycloneDX kanıtı repo dışındaki `%LOCALAPPDATA%/AgNobet/phase5c-r7-20261128` dizininde. `baseline-scan.json`, `official-scan.json`, `ubuntu-scan-all.json` ve `minimal-scan-all.json` her paketin kurulu ve varsa sabit sürümünü içeriyor.

## 6. CVE bazında açık kalan bulgular

R6 tablosundaki 15 benzersiz HIGH CVE'nin her biri iki Ubuntu adayının tam taramasında ve Canonical 26.04 advisory durumunda kontrol edildi. Dpkg sorgusu Canonical'in libpcap ve systemd düzeltme eşiklerini doğruladı. Her iki Ubuntu adayı HIGH/CRITICAL kapısını geçse de aşağıdaki açık, düşük öncelikli veya değerlendirme bekleyen kayıtlar güvenlik borcu olarak tutuluyor. [R6 paket ve erişim tablosu](PHASE_5C_R6_REPORT.md#3-zeek-cve-ve-açık-risk-kaydı).

| R6 CVE | Ubuntu paketi, mevcut sürüm ve düzeltme kanıtı | Adayda işlevsel erişim ve açık durum |
| --- | --- | --- |
| CVE-2025-69720 | `ncurses-bin` ve ilişkili ncurses paketleri `6.6+20251231-1`. Canonical 26.04 etkilenmiyor. | `infocmp` mevcut. Sürüm/advisory kapsamındaki önceki kayıt kapandı. [Canonical](https://ubuntu.com/security/CVE-2025-69720) |
| CVE-2026-0799 | `libpcap0.8t64=1.10.6-1ubuntu1.2`, Canonical düzeltmesi `1.10.6-1ubuntu1.1`. | Zeek doğrudan bağlı. Kurulu paket düzeltme eşiğini karşılıyor. [Canonical](https://ubuntu.com/security/CVE-2026-0799) |
| CVE-2026-6554 | Aynı libpcap, Canonical düzeltmesi `1.10.6-1ubuntu1.2`. | Zeek PCAP ve BPF kitaplığı doğrudan bağlı. Kurulu paket düzeltme eşiğini karşılıyor. [Canonical](https://ubuntu.com/security/CVE-2026-6554) |
| CVE-2026-107494 | `openssl`, `libssl3t64`, legacy provider `3.5.5-1ubuntu3.7`. Canonical'de ilgili 26.04 değerlendirmesi açık. Tam Trivy çıktısında yok. | SSL/crypto doğrudan bağlı. Ağsız offline test OpenSSL QUIC uç noktası açmadı. Kurulu sürüm için doğrulanmış backport kanıtı gerekli. [Canonical](https://ubuntu.com/security/CVE-2026-107494) |
| CVE-2026-124709 | Aynı OpenSSL paketi. Canonical değerlendirmesi açık. Tam Trivy çıktısında yok. | OpenSSL QUIC sunucusu PCAP koşusunda açılmadı. Düzeltme veya dağıtım etkilenme kararı bekleniyor. [Canonical](https://ubuntu.com/security/CVE-2026-124709) |
| CVE-2026-119373 | Ubuntu iki imajda `libsqlite3-0` paketi yok. | Test edilen çalışma zamanında SQLite dinamik bağı yok. FTS5 yolu gözlenmedi. Paket yokluğu, statik kaynak envanterini tamamlamaz. [Canonical](https://ubuntu.com/security/CVE-2026-119373) |
| CVE-2026-119374 | Aynı SQLite paket yokluğu. | FTS5 secure-delete yolu gözlenmedi. Ayrı kaynak envanteri koşulu geçerli. [Canonical](https://ubuntu.com/security/CVE-2026-119374) |
| CVE-2026-119379 | Aynı SQLite paket yokluğu. | SQLite changeset yolu gözlenmedi. Ayrı kaynak envanteri koşulu geçerli. [Canonical](https://ubuntu.com/security/CVE-2026-119379) |
| CVE-2026-16742 | `libsystemd0=259.9-0ubuntu0.1`, Canonical düzeltmesi `259.5-0ubuntu3.4`. | Kitaplık dolaylı bağlı, `systemd-homed` komutu bulunmadı. Kurulu sürüm düzeltme eşiğini karşılıyor. [Canonical](https://ubuntu.com/security/CVE-2026-16742) |
| CVE-2026-54369 | `libacl1=2.3.2-2`. Canonical backport'u kapsamı nedeniyle uygulamamış. Tam Trivy çıktısında yok. | Temel araçların ACL kitaplığı mevcut, ayrıcalıklı yol adapter smoke'unda gözlenmedi. Paket riski açık. [Canonical](https://ubuntu.com/security/CVE-2026-54369) |
| CVE-2026-76642 | `util-linux=2.41.3-3ubuntu2.2` kaynak ailesi. Ubuntu runtime'da 8 MEDIUM, minimalde 7, sabit sürüm boş. | Minimalde `mount`/ `umount` yok. Kitaplık ve taban kayıtları açık. [Canonical](https://ubuntu.com/security/CVE-2026-76642) |
| CVE-2026-78408 | Aynı util-linux ailesi, 8 → 7 MEDIUM, sabit sürüm boş. | `nsenter` mevcut, normal adapter akışı çağırmıyor. Paket riski açık. [Canonical](https://ubuntu.com/security/CVE-2026-78408) |
| CVE-2026-78409 | Aynı util-linux ailesi, Canonical değerlendirmede. Tam Trivy çıktısında yok. | Minimalde mount komutu kaldırıldı, `libmount1` devam ediyor. Açık dağıtım değerlendirmesi izlenir. [Canonical](https://ubuntu.com/security/CVE-2026-78409) |
| CVE-2026-78410 | Aynı util-linux ailesi, 8 → 7 MEDIUM, sabit sürüm boş. | Minimalde ayrıcalıklı mount komutu yok, kitaplık kayıtları devam ediyor. [Canonical](https://ubuntu.com/security/CVE-2026-78410) |
| CVE-2026-9538 | `perl-base=5.40.1-7ubuntu0.3`. İki adayda MEDIUM, sabit sürüm boş. | Perl mevcut, `Archive::Tar` modülü yükleme probunda yok. Paket kaydı açık. [Canonical](https://ubuntu.com/security/CVE-2026-9538) |

Resmî imaja özgü 8 CRITICAL kaydın beşi `node-undici=7.3.0+dfsg1+~cs24.12.11-1` üzerinde CVE-2026-109383, CVE-2026-109829, CVE-2026-13697, CVE-2026-1525 ve CVE-2026-84961. Trivy sabit sürüm vermedi. Diğer üçü `python3-git=3.1.44-1` üzerinde CVE-2026-110858, CVE-2026-42284 ve CVE-2026-78676. Tarayıcının düzeltme sürümü `3.1.44-1+deb13u1`. Bunlar stok imajın Node ve Python araç zincirinde. Normal offline PCAP koşusunda bu araçlar çağrılmadı. Zeek JavaScript eklentisi stok ikilide mevcut. HIGH kayıtların CVE, paket ve düzeltme sürümü bazındaki ayrıntısı aynı resmî imaj taramasında tutuldu.

## 7. PCAP işlevsel testleri

Girdi SHA-256 `4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c`. R4 arşiv girdisiyle çalıştırmadan önce eşleşti. R6, iki Ubuntu adayı ve resmî imaj uygulamanın ağsız, yetkisiz ve salt okunur adapter'ıyla çalıştırıldı.

| İmaj | Zeek | Çıkış | Log | Olay | Ret |
| --- | --- | ---: | ---: | ---: | ---: |
| R6 referansı | 9.0.1 | 0 | 7 | 11 | 0 |
| Ubuntu runtime | 9.0.1 | 0 | 7 | 11 | 0 |
| Ubuntu runtime-minimal | 9.0.1 | 0 | 7 | 11 | 0 |
| Resmî 9.0.1 | 9.0.1 | 0 | 7 | 11 | 0 |

DNS, HTTP, SSL/TLS ve SSH analyzer'ları `zeek -N` çıktısında bulundu. Her koşuda `conn.log`, `dns.log`, `files.log`, `http.log`, `packet_filter.log`, `ssh.log` ve `ssl.log` üretildi. R4 olaylarıyla anlamsal alanlar ve attributes eşleşti. 11 kaydın her birinde kaynak PCAP, ham satır SHA-256 ve UID bağı doğrulandı. Aynı logların tekrar normalizasyonu aynı olay kimliklerini üretti. Harici plugin ve farklı PCAP regresyonu bu kapsamın dışında.

## 8. Yerel API bağlantı sorununun kök nedeni

Windows 8000 ve 3000 portlarında dinleyici bulunmadı. Docker tarafında yalnız PostgreSQL ve Redis portları yayımlanıyor ve ikisi de beklenen loopback adresine bağlı. HTTP API, Windows üzerinde `.venv\Scripts\python.exe -m agnobet_api` ile açılıyor.

Başlatıcının aldığı repo varsayılanı PostgreSQL'de `InvalidPasswordError`, her iki Redis kimliğinde `AuthenticationError` üretti. Aynı hedeflere mevcut özel `local-dev/runtime.env` profiliyle PostgreSQL `0011` ve iki Redis `PING` başarılı oldu. Yani süreç yokluğu R6'daki `ConnectError`'ı açıklıyor ve repo profili düzgün bir readiness'i ayrıca engelliyordu.

Masaüstü başlatıcısı varsa ayrı profili yalnız backend alt sürecine yükler. Uvicorn portu ve Next BFF origin'i başlatıcının `127.0.0.1:8000` adresiyle tutarlı. `-ServicesOnly` ile mevcut başlatma yolunu tarayıcı penceresi açmadan doğruladım. PostgreSQL, Redis ve credential dosyaları bu işlemde korunuyor. [Başlatıcı](../../scripts/desktop-launcher/Launch-AgNobet.ps1) · [Başlatıcı kullanımı](../../scripts/desktop-launcher/README.md).

API `/health/live` ve `/health/ready` HTTP 200 döndü. Readiness PostgreSQL ve Redis'i `up` gösterdi. BFF `/health/ready` ve giriş sayfası da HTTP 200. Edge'de anonim `/sensors` oturum açmaya yönlendirildi. Mevcut yerel admin test hesabıyla gerçek login HTTP 200, `/sensors` operasyon paneli `ready`, sensör API HTTP 200 ve çıkış sonrası `/auth/session` HTTP 401 doğrulandı.

## 9. PostgreSQL cutover hazırlığı

R6 kanıtı 17.12 aday digest'i `sha256:6409b11fe88dfbfa0edb12ec9b8b38c6a79c88a1ecee224b8ab15ce67c96f84e` için 0 CRITICAL / 0 HIGH. Restore ve 17.6 geri dönüşü ayrı volume'lerde geçti. 40 tablonun sayıları ve içerik özetleri, 4 DB katalog kaydı, 4 rolün seçili özellikleri, `0011` ve kısıtlı runtime bağlantısı eşleşti. R6 küçük ortamındaki 5,4 sn restore ve 4,8 sn geri dönüş süreleri hazırlık ölçümüdür. R7'de çalışan 17.6 ve kaynak volume üzerinden sürüm geçişi yapılmadı. [R6 prova kanıtı](PHASE_5C_R6_REPORT.md) · [Pasif Compose override](../../deploy/production-example/compose.postgres-17.12-cutover.example.yml).

| Aşama | Kontrol ve karar |
| --- | --- |
| Pencere öncesi | Açık kullanıcı onayı, bakım sorumlusu, geri dönüş son saati, DB yönetim erişimi ve yeterli disk alanı kaydedilir. Yerel aday digest'i, tarama yaşı, PostgreSQL sürüm notları, eklenti/indeks envanteri, kaynak mount'u ve bağımsız geri dönüş erişimi denetlenir. |
| Yazıları durdurma | Yeni iş kabulünü kapat, çalışan API/yazıcı, ingest ve worker'ları tahliye edip durdur, zamanlanmış görevlerin yeniden başlamasını engelle. Kuyruk derinliği ve checkpoint durumu kaydedilir. Migration/DBA yazıları bakım sorumlusuyla koordine edilir. `pg_stat_activity` ve açık transaction'lar üzerinden beklenen bakım oturumu dışında yazıcı kalmadığı doğrulanır. |
| Tam yedek ve restore | Yazılar kapalıyken WAL içeren yeni tam yedeği oluştur, arşiv SHA-256 ve `pg_verifybackup` sonucunu kaydet. Yeni boş external volume'e aç. Restore sonrası tüm bağlanılabilir DB'lerde rol, şema ve eklenti envanterine, 40 tablo referansına, `0011` ve indeks bakımına bak. Compose render'ında tek PGDATA mount'un restore volume'ü olduğunu doğrula. |
| Paralel kontrol ve kesim | 17.12'yi ilk olarak yazıcılar kapalıyken başlat. Sürüm/digest, SCRAM, migration, veri özetleri, API/worker rol ayrımı, Redis, `/health/live`, `/health/ready` ve izinli oturumdan salt okunur sensör smoke'u doğrulanır. Başlangıç kontrolleri tamamlanınca iş kabulünü kademeli aç ve hata oranını izle. |
| Geri dönüş | Backup/digest/manifest, veri referansı, indeks, rol veya readiness hatası ya da kararlaştırılan sürenin aşılması geri dönüş tetikler. Yazılar kapalıyken 17.12 durdurulur ve ayrılan 17.6 image/volume ile önceki bağlantı ve smoke kontrolleri tekrarlanır. Yazılar açılmışsa aradaki kayıtlar için uzlaştırma kararı gerekir. |

Planlanan kesinti yazar tahliyesi, son tam yedek, doğrulama/restore, servis değişimi ve kabul smoke'u boyunca devam eder. Yerel veri büyüklüğü ve R6 provasıyla ilk pencere tahmini tahliye 1–2 dk, yedek ve restore 1–2 dk, geçiş ve smoke 2–3 dk, toplam 4–7 dk. Geri dönüş ve karar tamponu ayrıca ayrılır. Bunlar canlı SLA ölçümü değildir. Yaklaşık 50,8 MB R5 tam yedek ve R7'de yaklaşık 9,9 MB ölçülen ana DB ile sınırlı tahmin, pencere öncesi güncel küme boyutu ve prova ile yenilenir. [PostgreSQL 17.12 indeks ve geçiş notları](https://www.postgresql.org/docs/17/release-17-12.html).

## 10. Credential risk değerlendirmesi

R7'de etkin yerel operatör parolası TCP/SCRAM kabul edildi, R4'te açığa çıkan değer aynı hedefte `28P01` aldı. **VERIFIED REVOKED** yalnız bu çalışan yerel DB için geçerli. Eski değerin API DB, migrator DB, API Redis ve worker Redis profillerinde yeniden kullanıldığına dair eşleşme bulunmadı. R4 kanıtı üç development profiliyle sınırlı. Görülmeyen ortam ve üretim için **INSUFFICIENT EVIDENCE**. R4 verifier'ı taşıyan restore için **ROTATION STILL REQUIRED**.

Tarihsel arşiv erişimi adlandırılmış yetkiliye ve izole makine/volume'e verilir. Şifreli arşiv ve anahtar ayrı, ACL korumalı tutulur. Erişim ve arşiv SHA-256 kaydedilir. Plaintext döküm, eski parola ve verifier Git'e, terminale ve rapora çıkarılmaz. Arşiv sadece okuma mount'uyla açılır. R6'da eşleşen R4 arşiv hash'i ve R5 prova referansı, açma öncesi tekrar doğrulanır.

Restore sonrası harici iş ve portlar kapalıyken eski superuser verifier'ı kullanıcı tarafından onaylanan ayrı bakım işlemiyle geçersizleştirilir. Bağımlı secret kaynakları ve bağlantı havuzları güncellenir. Eski oturumlar/uygulama token'ları restore edilmişse yetkili prosedürle geçersizleştirilir. Yeni SCRAM kabulü, eski SCRAM `28P01` reddi, rol kapsamı ve eski oturum reddi kaydedilir. Risk kapanışı için harici servislerde secret sahipliği ve yeniden kullanım taraması, onaylı rotasyon/iptal kanıtı ve ilgili backup restore kanıtı gerekir. Bu tur parola rotasyonu uygulanmadı. [R4 credential runbook](phase-5cr-r4-operations.md).

## 11. Test sonuçları

| Kontrol | Sonuç |
| --- | --- |
| Backend unit ve integration | İzole, digest sabitli 17.12/R5 Redis ortamında `89 passed in 36.49s`, exit 0. Auth/RBAC, HTTP, mTLS, sensör kaydı ve güvenli restore testleri dâhil. |
| Frontend TypeScript | `pnpm --filter @agnobet/web typecheck` exit 0. |
| Yerel başlangıç | Windows PowerShell başlatma başarılı. İkinci çağrıda API ve web dinleyici PID'leri aynı. |
| HTTP ve RBAC | Doğrudan API liveness/readiness 200/200, BFF readiness 200. Edge gerçek login 200, anonim yönlendirme ve yetkili sensör sayfası PASS. Son smoke oturumu logout ile kapandı ve session uç noktası 401 döndü. İlk iki tarayıcı denemesi liste sayfasında ayrıntı paneli seçicisini bekledi. Bu denemelerin kapatılan tarayıcı bağlamlarındaki oturumları doğal zaman aşımına bırakıldı. |
| PostgreSQL ve Redis | Canlı migration `0011`, Redis API/worker kimlikleriyle `PING` PASS. Eski operatör SCRAM reddi `28P01`. İzole adaylarda `SELECT 1` ve kimlik doğrulamalı Redis `PING` PASS. |
| Zeek ve güvenlik | İki Ubuntu adayı, R6 ve resmî imajda aynı PCAP PASS. Trivy ve CycloneDX karşılaştırması Bölüm 5'te. |

## 12. Git ve dosya bütünlüğü

Başlangıçtaki 93 dosyanın 91'i SHA-256 karşılaştırmasında aynı. Mevcut başlatıcı ve README'si yerel API onarımı için düzenlendi. Ubuntu aday Dockerfile'ı ve R7 raporu eklendi. Son durum 36 değiştirilmiş ve 59 izlenmeyen dosya, boş index, aynı HEAD ve `git diff --check` çıkış kodu 0. Çalışan PostgreSQL/Redis container kimlikleri, imajları ve sekiz named volume korundu. Var olan backup'lar ve credential dosyaları yerinde. Commit, push, production deploy, public ingestion veya canlı capture uygulanmadı.

## 13. Açık kalan engeller

- Ubuntu adayları tarayıcı kapısını ve aynı PCAP'i geçti. Canonical'de açık veya değerlendirmedeki kayıtlar ile yeniden paketlenmemiş Zeek kaynak bağımlılıklarının SBOM kapsamı ayrıca doğrulanmalı. R6 ve resmî runtime HIGH/CRITICAL kapıları hâlâ başarısız. Adaylar varsayılan imaja alınmadı.
- Canlı PostgreSQL 17.6 ve Redis aday digest'lerine geçirilmedi. PostgreSQL onaylı bakım penceresi, yeni tam yedek ve doğrulanmış geri dönüş süresi bekliyor.
- Tarihsel verifier ve üretim credential kapsamı, harici PKI/KMS, değiştirilemez audit, off-host şifreli backup, WAL/PITR, HA ve kapasite kapıları açık. Phase 5C **BLOCKED**, üretim **NO-GO**. Phase 5D başlatılmadı.

## 14. Sonraki adım önerisi

Önce Ubuntu adayındaki paket/advisory kapsamını ve açık yüksek riskleri doğrula. İmzalı düzeltmelerle yeniden derleme, aynı PCAP regresyonu ve aynı kabul kapısını çalıştır. PostgreSQL 17.12 için ayrı bakım penceresini ve geri dönüş süresini onayla. Tarihsel credential'ların harici kullanımını envanterleyip restore sonrası iptal provası için ayrı yetki al.

**PHASE 5C-R7 BLOCKED — SECURITY GATES REMAIN**
