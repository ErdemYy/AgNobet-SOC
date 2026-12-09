# AğNöbet DDoS Shadow Mode | Son frontend kabulü

7 Aralık 2026

**Frontend, mevcut Windows API’siyle paketlemeye hazır.** Durum açıklamaları ve mobil kanıt deneyimi tamamlandı. 12+ pencereli gerçek araştırma kaydının Model Lab’da gösterimi, Windows API kataloğuna vaka eklenmesini bekliyor.

## Değişen dosyalar

| Dosya | Değişiklik |
| --- | --- |
| [ddos-shadow-card.tsx](../../apps/web/src/components/windows-live/ddos-shadow-card.tsx) | Teknik durumların açıklamaları, hedef hazır göstergesi ve kısa pencere kanıtı özeti. |
| [replay-panel.tsx](../../apps/web/src/components/windows-live/replay-panel.tsx) | Replay kimliği, PCAP ve varsa model SHA-256 değerleri açılır bölümde. Son kanıt özeti zaman, paket sayısı ve süreyi gösteriyor. |
| [evidence-references.tsx](../../apps/web/src/components/windows-live/evidence-references.tsx) | Ortak erişilebilir ayrıntı ve mevcut SOC kopyalama denetimi. |
| [ddos-shadow.ts](../../apps/web/src/lib/ddos-shadow.ts) | API ayrı kanıt kimliği döndürürse gözlem kimliğiyle birlikte korunuyor. |
| [ddos-shadow.ts çevirileri](../../apps/web/src/i18n/ddos-shadow.ts) | Türkçe ve İngilizce durum, kanıt ve pano mesajları. |
| [ddos-shadow.test.tsx](../../apps/web/src/components/windows-live/ddos-shadow.test.tsx) | Durum açıklamaları, kapalı ayrıntılar ve tam değer kopyalama testleri. |

## Türkçe ve İngilizce mesajlar

| Teknik değer | Türkçe açıklamanın anlamı | İngilizce açıklamanın anlamı |
| --- | --- | --- |
| `INSUFFICIENT_BASELINE` | Hedefin alışılmış trafiği öğreniliyor. Skor için 12 gözlem penceresi gerekiyor. | The system learns the target’s usual traffic and needs 12 windows before scoring. |
| `NO_ATTACK_OBSERVED` | Değerlendirilen pencerelerde eşiği aşan DDoS adayı gözlenmedi. Sıfır değerlendirmede ilk skorun beklendiği açıklanıyor. | The result covers evaluated windows. With zero evaluations, the card explains that the first score is pending. |
| `READY` | Hedef için yeterli gözlem toplandı ve sonraki pencereler puanlanabilir. Gösterge, hedefin API’deki `ready` alanından gelir. | Enough baseline observations are available to score subsequent windows for the target. |
| `strict_complete_flows_only` | Model girdisi için gerekli başlıklar ve akış kapanışı gözlemlenmiş olmalı. | Model input requires the observed headers and an observed close. |
| `natSourceCountUncertain` | NAT, cihazları aynı görünen adres altında birleştirebilir. | NAT can group multiple devices behind one visible address. |
| `research_shadow_only` | Model araştırma kapsamında çalışır. Gölge gözlemleri alarm veya incident açmaz. | The model runs for research. Shadow observations generate no alerts or incidents. |

## Mobil kanıt deneyimi

375 px görünümde son replay özeti ve açılan pencere listesi kısa kalıyor. Her pencere zamanını, maskeli hedefini, mevcut skorunu veya çekimserlik nedenini gösteriyor. Tam kimlikler ve özetler, kullanıcı ilgili ayrıntıyı açtığında görünür. Kopyalama denetimleri görüntüdeki satır kırılımlarından bağımsız olarak API’nin tam değerlerini panoya yazar.

Chrome’da Enter ile ayrıntı açma ve kopyalama, kapalı alanların erişilebilirlik ağacından çıkarılması, açık denetimlerin erişilebilir adları ve pano geri bildirimi doğrulandı. Ayrı bir ekran okuyucu uygulamasıyla manuel test yapılmadı.

## Gerçek 12+ pencereli replay

**Yerel araştırma kanıtı var, paketli API üzerinden uzun gösterim bekliyor.** CICIDS2017 Cuma DDoS kabul kaydında 12 ısınma penceresi, 69 değerlendirme, 64 eşik üstü aday ve 5,7293 tepe skor doğrulandı. Sabit eşik 3,1596. Yerel pencere özetinde ayrıca 22 Cuma referans penceresi ve 69 DDoS penceresi bulunuyor. Mevcut araştırma olayındaki `eval-2017_DDoS` girdi tanımlayıcısının yerine paket için gerçek girdi SHA-256 değeri gerekiyor. [RC araştırma kabulü](V1_DDOS_SHADOW_SOC_RELEASE_CANDIDATE_TR.md) · [PCAP doğrulaması](V1_CICIDS2017_WINDOWS_VALIDATION_TR.md)

Paket kataloğu PortScan ile kısa DoS ve DDoS vakalarını sunuyor. Paketli PCAP özetleri kataloğa karşı doğrulandı. Gerçek DoS ve DDoS API çağrılarının her biri üç ısınma penceresi, sıfır değerlendirme, boş skor ve sıfır alarm/incident döndürdü. Hazır, sakin ve aday durumları frontend sözleşme testlerinde kapsandı. Uzun kayıt için önerilen uç, gerekli alanlar ve kabul testleri teknik notta yer alıyor. [Antigravity devir notu](V1_DDOS_SHADOW_ANTIGRAVITY_HANDOFF_TR.md)

## Yörünge veri hazırlığı

Windows RC’de `/api/v1/visualization/observations` boş gözlem listesi ve `geography: unavailable` döndürdü. Mevcut soyut topoloji yetkili gözlemler üzerinden kaynak/hedef ilişkisi oluşturabilecek sözleşmeye sahip. İllüstratif DEMO küresi ve WebGL geçişleri korundu. Gerçek Windows ilişkilerinin servis edilmesi için alan, yetki ve test gereksinimleri Antigravity’ye devredildi. [Yörünge sözleşmesi](../../apps/web/src/lib/orbital.ts) · [Antigravity devir notu](V1_DDOS_SHADOW_ANTIGRAVITY_HANDOFF_TR.md)

## Kalite kontrolleri

| Kontrol | Sonuç |
| --- | --- |
| TypeScript | **PASS** · `pnpm.cmd --dir apps/web exec tsc --noEmit --incremental false` |
| Next.js üretim derlemesi | **PASS** · Windows SOC bayrağı açık, loopback API adresi, standalone çıktı |
| Değişen frontend dosyalarında ESLint | **PASS** · sıfır uyarı |
| İlgili Vitest dosyaları | **14/14 PASS** · 8 Shadow Mode, 6 Yörünge sözleşme/grafik testi |
| Gerçek Shadow Mode API | **PASS** · canlı boş oturum ve yerleşik DoS/DDoS replay, kaynak, durum, pencere sayısı, gerçek SHA-256 |
| Baseline ve aday | **PASS** · gerçek API’de ısınma/çekimserlik, test yanıtlarında hazır, ilk skor bekleme, sakin ve aday |
| 1366×768, 1280×800, 375×812 ve TR/EN | **PASS** · Chrome/Playwright, kanıt açıldığında sayfa düzeyinde yatay taşma yok |
| Klavye, erişilebilirlik ve pano | **PASS** · erişilebilirlik ağacı ve gerçek panoda tam replay/gözlem kimlikleri ile girdi ve pencere SHA-256 eşleşmesi |
| Orbital WebGL | **PASS** · Chrome headless SwiftShader, DEMO küresi, sıfır uç, statik görünüm ve WebGL’e dönüş |
| Tarayıcı ve ağ | **PASS** · sıfır sayfa hatası, sıfır harici istek |

## Görsel kabul

| Görsel | Boyut |
| --- | --- |
| [Canlı Ağ İzleme durum ve kapasite açıklamaları · TR](../evidence/ddos-shadow-final-polish/01-canli-masaustu-tr.png) | 1366×768 |
| [Yerleşik kısa DDoS replay ve ısınma açıklaması · TR](../evidence/ddos-shadow-final-polish/02-replay-tablet-tr.png) | 1280×800 |
| [Mobil kısa pencere kanıtı listesi · EN](../evidence/ddos-shadow-final-polish/03-mobil-ozet-en.png) | 375×812 |
| [Mobil açılmış kimlik ve SHA-256 kopyalama denetimleri · EN](../evidence/ddos-shadow-final-polish/04-mobil-tam-refs-en.png) | 375×812 |

## Windows paketleme kararı

Antigravity mevcut frontend’i üretim çıktısından paketleyebilir. Nihai paketin 12+ pencereli gerçek replay’i göstermesi için önce uzun vaka API kataloğuna alınmalı ve ardından aynı paketle uçtan uca kabul yapılmalı. Bu çalışma yeni ZIP üretmedi. Önceki RC ZIP’in SHA-256 değeri devir raporundaki `12a139ce97767074fd4f64627d440e87c7f10a093b13d1906449111971d7730d` değeriyle eşleşti.
