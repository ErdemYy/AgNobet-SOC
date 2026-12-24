# DETECT-03A · V1 Güvenilirlik ve Kapasite Yalıtımı

22 Aralık 2026. Başlangıç `ab8a4ce`, motor düzeltmesi `56c449e`.

**Sonuç:** Bir dedektörün dolan tablosu artık diğerlerinin alarmını susturmuyor ve bütün durum tabloları sınırlı. Ortak sensör veya veri kusurunda bütün dedektörler hâlâ çekimser kalıyor. Eşikler, birleştirme, kota ve tekrar kuralları aynı.

Sonuçlar yalnız çevrimdışıdır. Kayıtların bağımsız etiketi yok; daha çok alarm oluşması tespit başarısı değildir.

## Durumlar

| Durum | Değer |
|---|---|
| TECHNICAL_STATUS | PASS (çevrimdışı) |
| CAPACITY_ISOLATION_STATUS | PASS |
| ALARM_RELIABILITY_STATUS | PASS çevrimdışı; gerçek ağda doğrulanmadı |
| MEMORY_STABILITY_STATUS | PASS çevrimdışı |
| WINDOWS_PACKAGE_STATUS | READY, yalnız loopback HTTP ile denendi |
| DETECT_02B_READINESS_STATUS | NOT_READY |
| REAL_NETWORK_STATUS | NOT_VERIFIED |
| ML_ACTIVATION_STATUS | BLOCKED |
| PRODUCTION_STATUS | NOT_APPROVED |

## Raporlar

- [Kapasite yalıtımı ve dedektör tabloları](V1_CAPACITY_ISOLATION_REPORT.md)
- [Alarm güvenilirliği](V1_ALARM_RELIABILITY_REPORT.md)
- [Bellek ve performans](V1_MEMORY_PERFORMANCE_REPORT.md)
- [Eski ve yeni motor](V1_BEFORE_AFTER_COMPARISON.md)
- [Mühre etkisi](DETECT_02B_SEAL_IMPACT_REPORT.md)
- [Windows adayı](WINDOWS_DETECT_03A_RELEASE_CANDIDATE.md)
- Kanıt: [`docs/evidence/detect-03a/`](../evidence/detect-03a/)

## Önce üretilen hatalar

Sekiz test, kod değişmeden önce eski motorda başarısız oldu; şimdi geçiyor (`test_detect03a_reproduction.py`).

| Hata | Kök neden |
|---|---|
| Dolan periyodiklik tablosu tarama sinyalini düşürüyor | Kapasite sayacı bütün dedektörlerde ortaktı |
| Tarama tabloları bütçe bittikten sonra büyüyor | Anahtarlar bütçe ayrılmadan açılıyordu |
| Periyodiklik penceresi silinen hedefleri tutuyor | Yardımcı küme sınırsızdı |
| DNS istemci ve sonek tabloları büyüyor | Hiç sayılmıyorlardı |
| DNS, almadığı bütçeyi iade ediyor | Boş kayıt da iadeye giriyordu |
| UDP kuralı bir kez dolunca hiç düzelmiyor | "Tablo dolu" işareti kalıcıydı |
| Sinyal listesi sınırsız | Üst sınır yoktu |
| Bir dedektör ortak bütçenin tamamını tüketiyor | Diğerlerine ayrılmış pay yoktu |

İlk yazdığım bütçe testi eski motorda da geçti, yani hatayı göstermiyordu. Gerçek açlık durumunu kuran testle değiştirildi.

## Testler

| Kontrol | Sonuç |
|---|---|
| Windows arka ucu | 874 geçti, 19 atlandı (32 yeni test) |
| Araştırma | 394 geçti (5 yeni test) |
| Ruff, Mypy (yeni araştırma kodu), `git diff --check` | Temiz |
| Mühür, AI-01B dondurma kaydı, eski kanıt ve paketler | Değişmedi |

Çalıştırılmayanlar:

- TypeScript, ESLint, Vitest ve web derlemesi: web kodu değişmedi. Pakette LATENCY-RC1'in web derlemesi var.
- `apps/ml` testleri: veritabanı ve Redis ister.
- Gerçek yakalama, laboratuvar koşusu ve canlı yük ölçümü: kapsam dışı.

`test_integ01.py` dosyasındaki 7 Ruff uyarısı ve `deploy/professional-live` altındaki biçim uyarıları önceden vardı; dokunulmadı.

## Açık sınırlar

1. **Kendi tablosu dolan dedektör hâlâ çekimser kalır.** Bütçeyi tek başına dolduran çok hızlı bir tarama alarm üretmez; kayıp sayılır ve gerekçesi yazılır.
2. Kernel ve arayüz paket kaybı pencere kalitesine girmiyor; yalnız yakalama sağlığında görünüyor. Bu, düzeltmeden önce de böyleydi.
3. Dedektör bazındaki sayaçlar API'de var, arayüzde gösterilmiyor.
4. Sahte kaynaklı UDP baskısında paket başına maliyet yaklaşık %16 arttı.
5. Periyodiklik kuralı normal Hue cihazında yine sinyal veriyor.
