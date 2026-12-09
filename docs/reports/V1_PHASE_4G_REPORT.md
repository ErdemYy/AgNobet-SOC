# AğNöbet v1.0 — Faz 4G bağımsız Windows kabulü

30 Kasım 2026 · Yerel v1.0 hedefi 28 Aralık 2026

**V1 PHASE 4G BLOCKED — INDEPENDENT ENVIRONMENT REQUIRED**

Değişmez RC2 ve Git checkpoint doğrulandı. Bağımsız Windows kabulü için yetkilendirilmiş ikinci bir işletim sistemi ve Docker ortamı gerekiyor. RC2 yerel inceleme ve sentetik demo için **GO**. Resmî yerel v1.0 **NO-GO**. **Phase 5C BLOCKED. Production NO-GO.**

## Gerçek ortam ve bağımsızlık

Bu fazda yalnız mevcut geliştirme Windows 11 Home Single Language build 26300 hostunda salt okunur doğrulama yapıldı. Yerel bağlam `desktop-linux`, Docker Engine 29.9.3 Linux amd64, Docker Desktop CLI 4.100.1, Compose 5.7.1, Python 3.12.16, uv 0.13.9, Node 26.13.1 ve pnpm 12.6.0 gözlendi. Yerel sanallaştırma göstergesi etkin, ancak bu oturuma ikinci Windows bilgisayarı veya yetkilendirilmiş Windows 11 VM erişimi verilmedi. Yaygın Hyper-V, VMware ve VirtualBox yönetim komutları ve varsayılan VM konumlarında kullanılabilir bir hedef bulunmadı. İnceleme bilinen yerel araçlar ve yollarla sınırlıydı. Hyper-V, WSL, VM ve Windows Sandbox başlatılmadı.

Bağımsız kabul için ayrı Windows 11 kurulumu, ayrı kullanıcı/uygulama ayarları, bağımsız yerel Docker data root ve volume’leri, boş kurulum dizini, aynı ZIP hash’i ve üretim ağı ile mevcut geliştirme verilerinden izolasyon gerekiyor. Hedefte işletim sistemi, araç sürümleri, OCI digest’leri, çalışma süresi ve kanıt yolları kayıt altına alınacak. [Bağımsız kabul matrisi](V1_INDEPENDENT_WINDOWS_ACCEPTANCE.md)

## RC2 ZIP ve checkpoint eşliği

| Denetim | Sonuç |
| --- | --- |
| Arşiv ve harici checksum | **PASS** · `Agnobet-1.0.0-rc.2-rc-review.zip` · `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277` |
| Manifest ve ham dosyalar | **PASS** · 951 üyenin SHA-256 ve boyutu, mevcut çalışma ağacı/artefakt baytları ve payload özeti `bc9bfd25e1eec96d6bf26e6ffcac93d2d829ebd5b321b2e83b89835041f6fbb4` eşleşti. |
| Git checkpoint | **PASS** · `main`, HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`, ağaç `c527fd02aa4521a83efb6c4852005600a00b8d1f`, 115 checkpoint yolu ve boş index. ZIP manifestinin tabanı, paket oluşturulduğundaki `c9b30d70e0fad51e467b359b6cd8d3ae2d1314f7`. |
| ZIP ↔ Git blob | **PASS** · 776 ham bayt eşleşmesi ve 167 yalnız CRLF → LF eşleşmesi. 167’nin 28’i Faz 4F’nin 115 yolunda, 139’u tabandan gelen izlenen dosyalarda. 943 izlenen üyenin tamamı açıklanıyor. |
| Modeller ve rapor sınırı | **PASS** · Diğer 8 arşiv üyesi onaylı ve Git dışında tutulan model artefaktları. Üç Faz 4E onay belgesi ve Faz 4F checkpoint raporu arşiv ve commit dışında. |
| Sürüm, kilit ve şema | **PASS** · Python API `1.0.0rc2`, Web `1.0.0-rc.2`, `uv.lock`, `pnpm-lock.yaml`, tek Alembic head `0012` ve üst revizyon `0011`. |
| İmajlar, kurulum ve recovery | **PASS** · Redis 8.4.8, PostgreSQL 17.6, Suricata 8.0.8 ve Zeek 9.0.1 pin’leri, mevcut hostta Linux amd64 imaj metadata’sı, R9C Compose ve iki runbook doğrulandı. |

ZIP yeniden oluşturulmadı. Faz 4E’nin tam regresyonu bu hash’e bağlıdır. Bu fazda aynı hostta kurulum veya tam regresyon tekrarlanmadı. [Faz 4E kanıtı](V1_PHASE_4E_REPORT.md) · [Faz 4F checkpoint](V1_PHASE_4F_CHECKPOINT_REPORT.md)

## Kurulum, ürün ve kalıcılık

Bağımsız kurulum **BLOCKED**. Oturum ve yetkiler, 12 ürün bölümü, SOC araştırma zinciri, çevrimdışı PCAP, Redis stream/cursor/PEL, PostgreSQL `0012` ve tablo bütünlüğü, oturum ve audit sürekliliği, kontrollü restart ve hata senaryoları hedef ortamda **NOT TESTED**. Beklenen PCAP kanıtı 19.259 paket, 711 Suricata, 619 Zeek, 1.330 gözlem, 16 davranışsal tespit ve 3 vaka. Replay sonrasında sıfır yeni kayıt, iki grupta pending/lag sıfır ve iki dead-letter kuyruğu boş olmalı.

Manuel ekran okuyucu, fiziksel mobil GPU ve gerçek güç kesintisi **NOT TESTED**. Tarayıcı emülasyonu ve kontrollü proses duruşu önceki fazlarda kendi kapsamlarında kayıtlıdır. Hedefte hangi kanıtın hangi ölçüte karşılık geldiği uygulama kılavuzunda yer alıyor. [Bağımsız kurulum ve QA kılavuzu](../runbooks/V1_INDEPENDENT_INSTALL_QA.md)

Canlı Redis ve PostgreSQL için container, imaj, mount ve başlangıç zamanı bilgileri görev başı ile sonunda eşleşti. Redis 8.2.11/R9C imajı ve PostgreSQL 17.6 imajı doğrulandı. PostgreSQL `0011` son kayıtlı canlı şema durumudur. Bu fazda canlı veritabanına sorgu yapılmadı.

## Aktarım paketi

%LOCALAPPDATA%/AgNobet/v1-phase4g-20261130 dizinindeki Agnobet-Phase-4G-Windows-QA.zip, orijinal RC2 ZIP’ini ve checksum dosyasını aynı baytlarla taşır. QA kılavuzu, kabul matrisi ve iki salt okunur kanıt da içindedir. Aktarım zarfı SHA-256 değeri b7e4da571f117a1a8575ce9ad64b6f8786bd48b608fb14980a5120ea50e138ff.

## Yayın kapıları ve sonraki adım

| Öncelik | Kapı | Durum |
| --- | --- | --- |
| P0 | Bağımsız Windows kurulumu ve ürün kabulü | **BLOCKED** · Yetkilendirilmiş ikinci Windows 11 bilgisayarı veya VM gerekli. |
| P0 | Redis 8.4.8 canlı bakım ve PostgreSQL `0012` canlı bakım | **BLOCKED** · Her işlem için ayrı açık onay, güncel yedek ve ayrı restore doğrulaması gerekli. |
| P1 | Manuel ekran okuyucu, fiziksel mobil ve gerçek güç kesintisi | **NOT TESTED** · Uygun donanım ve kapsam için ayrı kanıt. |
| P2 | Soğuk ortam indirme, araç ve hata senaryoları | **NOT TESTED** · Bağımsız hedefte önkoşul ve tanılama tablosu doldurulacak. |
| — | Git checkpoint ve son ZIP bütünlüğü | **PASS**. |
| — | Resmî yerel v1.0 ve production | Yerel **NO-GO**. **Phase 5C BLOCKED. Production NO-GO.** |

Önerilen sonraki adım, bağımsız hedefi yetkilendirmek ve aynı ZIP ile kurulum kabulünü çalıştırmak. Canlı Redis ve PostgreSQL bakım önerileri ayrı onay ve rollback koşullarıyla kayıtlıdır. [Bakım onay planı](V1_LOCAL_MAINTENANCE_APPROVAL_PLAN.md) · [RC2 yayın kapıları](V1_RC2_OPEN_ISSUES.md)

**V1 PHASE 4G BLOCKED — INDEPENDENT ENVIRONMENT REQUIRED**
