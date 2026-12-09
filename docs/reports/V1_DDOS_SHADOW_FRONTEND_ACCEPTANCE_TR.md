# AğNöbet DDoS Shadow Mode frontend kabulü

7 Aralık 2026

**Frontend kabulü geçti.** DDoS Shadow Mode, Canlı Ağ İzleme ve Model Lab içindeki Offline Replay bölümünde mevcut SOC bileşenleriyle gösteriliyor. Üretim derlemesi, paketli Windows RC API’sine bağlanarak canlı yakalama başlatılmadan doğrulandı.

## Değişen frontend dosyaları

| Dosya | Değişiklik |
| --- | --- |
| [live-network.tsx](../../apps/web/src/components/windows-live/live-network.tsx) | Canlı API özetini, kapasiteyi ve hedef pencerelerini bağlar. Durum metni dedektör yanıtından gelir. |
| [replay-panel.tsx](../../apps/web/src/components/windows-live/replay-panel.tsx) | DoS ve DDoS replay kanıtına Shadow Mode özetini ve hedef pencerelerini ekler. Yükleme ve hata durumlarını gösterir. |
| [ddos-shadow-card.tsx](../../apps/web/src/components/windows-live/ddos-shadow-card.tsx) | Ortak araştırma kartını, erişilebilir durum metnini, hedef tablosunu ve açılır kanıt listesini sağlar. |
| [ddos-shadow.ts](../../apps/web/src/lib/ddos-shadow.ts) | Sözleşme alanlarını eşler, kaynağı doğrular ve eksik sayısal alanları boş bırakır. |
| [ddos-shadow.test.tsx](../../apps/web/src/components/windows-live/ddos-shadow.test.tsx) | Entegrasyon ve durum geçişleri için yedi hedefli frontend testi ekler. |

## Ekranlar ve tasarım

| Ekran | Kabul |
| --- | --- |
| **Canlı Ağ İzleme** `/live` | Canlı Wi-Fi rozeti, araştırma skoru ve eşik, hedef bazında baseline, kapasite sayaçları, pencere tablosu ve kanıt ayrıntıları. |
| **Model Lab** `/model-lab` | DoS ve DDoS replay için ayrı Offline Replay rozeti. Sonuç, oturumun mevcut kanıt alanında gösterilir. |
| **Overview, Detections, Incidents ve Telemetry** | Mevcut ekranların açılışı doğrulandı. Shadow gözlemleri bu akışların sayaçlarına, sinyallerine veya incident listesine eklenmedi. |
| **Orbital** `/orbital` | Mevcut illüstratif küre, WebGL ve statik görünüm geçişi doğrulandı. |

Mevcut gezinme, panel yüzeyleri, tipografi, tema ve TR/EN dil geçişi korundu. Araştırma adayı sarı uyarı, `NO_ATTACK_OBSERVED` nötr durum olarak gösteriliyor. Mobilde metrikler iki sütuna iniyor ve geniş pencere tablosu kendi alanında kayıyor.

## Gerçek API eşleşmesi

| API alanı | Arayüz karşılığı |
| --- | --- |
| `ddosShadow.shadowMode`, `source`, `status` | Shadow Mode araştırma kartı, kaynak rozeti ve duruma özgü açıklama. Kaynağı uçla uyuşmayan özet kullanılmaz. |
| `threshold`, `maxScore`, `alertsGenerated`, `incidentsGenerated` | Türkçede `3,1596`, İngilizcede `3.1596`. `null` skor çizgiyle, gerçek sıfır değerleri sayıyla gösterilir. |
| `baselines`, `warmupWindows`, `abstainedWindows`, `evaluatedWindows`, `aboveThresholdCandidates`, `duplicateWindowsSkipped` | Hedef bazında hazır/ısınıyor durumu, pencere sayaçları ve ilerleme. 12 pencere gereksinimi devir sözleşmesinden gelir. |
| `detectorName`, `modelVersion`, `modelValidationStatus`, `calibrationStatus`, `recentObservations` | Model adı ve sürümü, araştırma geçerliliği, kalibrasyon ve son gözlemlerin maskeli hedefleri, pencere skorları, çekimserlik nedenleri ve mevcut SHA-256 referansları. |
| Canlı `capacityTelemetry` ve `targetWindows`, replay `windows`, gözlem `dataQuality` | Akış kapasitesi, kayıp sayaçları, NAT belirsizliği, paket hızı, akış ve kaynak sayımları, protokol paketleri, eksik başlıklar ve pencere kapasitesi işaretleri. |

Paketli `GET /api/v1/windows/live` boş oturumda `idle`, `live`, `INSUFFICIENT_BASELINE`, sıfır değerlendirme ve boş skor döndürdü. Akış sınırı API’den 256 olarak okundu. Paketli `POST /api/v1/windows/replay` iki vaka için de `offline_replay`, hedef başına `3 / 12` ısınma, üç çekimser pencere, sıfır değerlendirme, boş skor ve sıfır alarm/incident döndürdü. Pencere ve girdi SHA-256 değerleri yanıt ve kanıt görünümünde eşleştirildi.

## Test sonuçları

| Kontrol | Sonuç |
| --- | --- |
| TypeScript | **PASS** · `pnpm.cmd --dir apps/web exec tsc --noEmit --incremental false` |
| Next.js üretim derlemesi | **PASS** · `pnpm.cmd --dir apps/web build`, Windows SOC bayrağı açık ve API loopback adresine bağlı |
| Hedefli Vitest | **7/7 PASS** · `pnpm.cmd --dir apps/web test src/components/windows-live/ddos-shadow.test.tsx` |
| Değişen dosyalarda ESLint | **PASS** · sıfır uyarı |
| Gerçek API eşleme | **PASS** · canlı boş oturum, yerleşik DoS ve DDoS replay, pencere sayıları, kaynaklar ve SHA-256 |
| Baseline ve aday durumları | **PASS** · gerçek yerleşik replay ile eksik baseline. Hazır, ilk skor bekleniyor, sakin ve aday durumları hedefli frontend testlerinde sözleşme örnekleriyle doğrulandı. |
| 1366×768 masaüstü, 1280×800 tablet, 375×812 mobil | **PASS** · Chrome/Playwright, sayfa düzeyinde yatay taşma yok, TR → EN → TR dil geçişi |
| Orbital ve WebGL | **PASS** · DEMO küresi, sıfır uç, statik görünüme geçiş ve WebGL’e dönüş. Chrome headless ortamında SwiftShader kullanıldı. |
| Tarayıcı ve ağ | **PASS** · sıfır sayfa hatası, sıfır harici istek |

Canlı Wi-Fi kabulü boş oturumla sınırlıydı. Paket içindeki 15 saniyelik kayıtlar baseline hazırlığını tamamlamadığı için hazır ve aday durumları gerçek uçtan uca ekran görüntülerine dahil edilmedi.

## Görsel kabul

| Görsel | Boyut |
| --- | --- |
| [Canlı Ağ İzleme, kapasite ve boş baseline · TR](../evidence/ddos-shadow-frontend/01-canli-masaustu-tr.png) | 1366×768 |
| [DDoS Offline Replay, 3 / 12 ısınma ve hedef tablosu · TR](../evidence/ddos-shadow-frontend/02-replay-tablet-tr.png) | 1280×800 |
| [Offline Replay araştırma kartı · EN](../evidence/ddos-shadow-frontend/03-replay-mobil-en.png) | 375×812 |
| [Offline Replay, açılır pencere kanıtı ve SHA-256 · EN](../evidence/ddos-shadow-frontend/04-replay-kanit-mobil-en.png) | 375×812 |
| [Orbital illüstratif WebGL küresi · TR](../evidence/ddos-shadow-frontend/05-orbital-webgl-tr.png) | 1366×768 |

## Antigravity’ye bırakılan konular

12. ısınma penceresinin ardından API’nin `NO_ATTACK_OBSERVED` ile birlikte sıfır değerlendirme ve boş skor döndürebildiği doğrulandı. Arayüz ilk skorun beklendiğini gösteriyor. JSON özeti hedef başına gereken pencere sayısını ayrı bir alan olarak vermediğinden sabit gereksinim devir sözleşmesinden alındı. [Antigravity teknik notu](V1_DDOS_SHADOW_ANTIGRAVITY_HANDOFF_TR.md)

## Windows RC paket kararı

**Yeni frontend’i Windows üzerinden dağıtmak için RC yeniden paketlenmeli.** Mevcut ZIP önceki frontend derlemesini içeriyor. Bu kabul çalışmasında yeni ZIP üretilmedi. Mevcut RC ZIP’in `12a139ce97767074fd4f64627d440e87c7f10a093b13d1906449111971d7730d` SHA-256 değeri devir raporuyla eşleşti.
