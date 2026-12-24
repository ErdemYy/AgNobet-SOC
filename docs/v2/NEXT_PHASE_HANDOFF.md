# LIVE-02 · Sonraki aşamaya devir

[Windows adayı](LIVE_02_REPORT.md) · [Güvenilirlik](TELEMETRY_RELIABILITY_REPORT.md) · [Kayıp sınırları](PACKET_LOSS_CAPABILITY_REPORT.md) · [DETECT-01](DETECT_01_TEST_PLAN.md)

Öncelik mevcut etiketli kayıtların çevrimdışı incelenmesidir. LIVE-01R2 fiziksel sonucu tarihsel kanıttır. Yeni izin verilmedi.

## INTEG-02 · Tarihsel devir

[Güncel sonuç](INTEG_02_REPORT.md) · [API koşulları](API_TEST_RECOVERY_REPORT.md) · [Windows paketi](DEPLOYMENT_VALIDATION_REPORT.md) · [LIVE-01 kartı](LIVE_01_ACCEPTANCE_CARD.md)

Önceki Redis sorunları izole koşuda kapandı. Şifreli geri yükleme korumada kaldı. Windows adayını ayrı profille ve temiz ikinci cihazda doğrulayın. Tek bağdaştırıcılı pasif gözlem için ayrıca açık kullanıcı onayı alın. Önceki sürümün karar bekleyen UDP, SYN, eşik, kota ve model konuları açık kalıyor.

## INTEG-01 · Tarihsel devir

Yerel dal `integration/v2`, çalışma alanı `%USERPROFILE%\Documents\AgNobet-INTEG-01`. Önce [entegrasyon](INTEG_01_REPORT.md), [test sonuçları](INTEGRATION_TEST_REPORT.md), [sözleşme eki](INTEGRATED_API_CONTRACTS.md) ve [paket](WINDOWS_RELEASE_CANDIDATE.md) okunmalı. Kaynak dallarda ve main'de işlem yapılmadı. Push yapılmadı.

## Önerilen sıra

1. Ayrı test ortamında yalnız test anahtarları ve gerekli stream komutları için uygun Redis test hesabıyla API pytest koşusunu tekrarla. Geliştirme hesabının yetkilerini genişletme. Docker geri yükleme denemesini yalnız ayrıca izinli ve izole edilmiş ortamda, depo korumasına uygun şekilde çalıştır. Başarısızlık ve kapanış hatalarını ayrı izle.
2. Boş profil ve DEMO matrisini *(görsel yerel arşivde)* ürün sahibiyle incele. Telefon başlıkları, yoğun listeler, tablet navigasyonu ve olay kanıt zincirini fiziksel hedeflerde doğrula. Görsel kabul açık.
3. Windows paketini temiz bir ikinci Windows cihazında yeniden doğrula. Lisans envanteri, imzalama, farklı kullanıcı ve dizin izinleri, düşük kaynak koşulları ve yükseltme/geri dönüş ayrı dağıtım kontrolleridir.
4. Gerçek ağ için ayrı izin, hedef ağ ve bağdaştırıcı kapsamı, süre, veri saklama sınırı ve durdurma prosedürü belirlenmeden yakalama yapma. İlk ölçümde örnek sürekliliği ve ölçülebilir kayıpları uygulama sayaçlarından ayrı doğrula.
5. PAR-009A UDP yön çekimserliği, SYN tekrar sınıflaması, eşikler ve alarm kotası için kullanıcı kararını bekle. Kapsam ve bağımsız etiket olmadan yanlış alarm oranı yayımlama.
6. Model özelliği eşliği, veri kabulü ve bağımsız değerlendirme açık kalıyor. İki deneysel model aktivasyona kapalı. LLM açıklaması, otomatik müdahale ve üretim onayı verilmedi.

## Tekrar koşu notları

- Bağımlılıklar pnpm kilidi ve uv kilidiyle kuruldu. Windows paketlemesinde CPython 3.12 uyumlu tekerlekler kullanılmalı. Sır veya profil dosyalarını kaynak denetimine alma.
- Playwright gerçek API ve üretim derlemesi ister. E2E veritabanında laboratuvar gözlemleri, kayıtlı dedektörler, kanıtlı korelasyon örnekleri ve yalnız araştırma amaçlı puanlanmış laboratuvar girdisi gerekir. Geçici veritabanları silindi.
- Yerel kalite, ölçüm, oturum iptali ve rol regresyonları `research/detection/tests/test_integ01.py` içinde. DEMO araç testleri için `PYTHONPATH=scripts` gerekir. Windows dizini için `python -m pytest tests -o addopts="--import-mode=prepend" -k "not test_lab_dns_answers_long_labels_with_nxdomain_only_to_lab_peers"` kullanıldı. Bu hariç tutma ağ trafiği sınırına özgüdür.
- Fiziksel kapıyı ve izin kontrollerini değiştirmeden cihaz dışı senaryoları fixture üzerinde sürdür. Önceki Foundation ve Detection raporları kendi commit'leri için tarihsel kanıttır.
