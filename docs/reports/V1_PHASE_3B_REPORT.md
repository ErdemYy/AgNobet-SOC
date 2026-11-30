# AğNöbet v1.0 — Faz 3B teslim raporu

**29 Kasım 2026 · yerel sürüm hedefi 28 Aralık 2026.** Phase 5C BLOCKED. Production NO-GO.

## 1. Başlangıç durumu

Faz 1A–3A yerel kapsamda ACCEPTED/CLOSED. `main` HEAD `c9b30d7`, Git index boş ve çalışma ağacında 74 değişen veya izlenmeyen yol vardı. Geliştirme PostgreSQL 17.6 / Alembic `0011`, Redis 8.2.11 / R9C ve `127.0.0.1:3000` readiness HTTP 200 olarak doğrulandı. Faz 3B çalıştırmaları ayrı loopback portlarında ve izole `0012` şemasında yapıldı. [Ürün denetimi](V1_PRODUCT_AUDIT.md) · [Faz 1A](V1_PHASE_1A_REPORT.md) · [Faz 1B](V1_PHASE_1B_REPORT.md) · [Faz 1C](V1_PHASE_1C_REPORT.md) · [Faz 2A](V1_PHASE_2A_REPORT.md) · [Faz 2B](V1_PHASE_2B_REPORT.md) · [Faz 3A](V1_PHASE_3A_REPORT.md)

## 2. Yapılan UX geliştirmeleri

- Vaka listesinde uygulanan durum, önem, atama, köken, kural, dedektör, sinyal, UTC aralığı ve sıralama URL’ye yazılıyor. Vaka ayrıntısı aynı filtreleri geri bağlantıda koruyor. Sunucu izinli değerleri ayıklıyor ve mevcut vaka API’sini kullanıyor.
- Ortak dialog ile Telemetri çekmecesi portalı tarayıcı bağlandıktan sonra açıyor. Doğrudan tespit bağlantısı ve sayfa yenileme bu yolu kullanıyor. Klavye döngüsü görünür ve etkin denetimleri kapsıyor. Escape arka plan kilidini kaldırıp odağı açan denetime döndürüyor. Mobil SOC menüsü, atlama bağlantısı dahil arka planın önceki durumunu geri yüklüyor.
- Yönetici Telemetri boş durumunda izole sentetik kabulün çıktısı ile kendi çalışma alanına kayıt işleme adımlarını ayırt edebiliyor. Analiste görünür sensör kapsamı açıklanmaya devam ediyor. Başlıklar TR/EN `h2` semantiğini kullanıyor.
- Birincil SOC düğmesinde beyaz metnin kontrastı 3,77:1’den 5,78:1’e çıktı. Axe, 375 pikselde mavi durum rozetinde 4,47:1 ölçtü. Rozet metni ölçülen koyu yüzeyde 6,38:1’e çıkarıldı. Mevcut koyu yüzeyler ve renk yanında durum metni kullanımı korundu.

## 3. Değiştirilen dosyalar

| Alan | Dosyalar |
| --- | --- |
| Vaka filtreleri | `apps/web/src/app/incidents/page.tsx`, `incidents/[id]/page.tsx`, `src/components/incidents/incidents-view.tsx`, `incident-detail-view.tsx`, `src/lib/incidents.ts` ve `incidents.test.ts` |
| Erişilebilir modal ve menü | `apps/web/src/components/ui/primitives.tsx`, `use-modal-environment.ts`, `src/components/telemetry/event-detail.tsx`, `src/components/shell/app-navigation.tsx`, `page-frame.tsx` |
| Görsel ve boş durum | `apps/web/src/app/soc.css`, `src/components/telemetry/telemetry-view.tsx`, `src/i18n/dictionaries/en.ts` ve `tr.ts` |
| Teslim | Bu rapor ve yerel sürüm hazırlık listesi |

## 4. Sayfa bazlı tutarlılık

| Gerçek route | Gözlenen durum |
| --- | --- |
| `/` | Landing başlığı, dar menü, klavye ve Reduced Motion çalıştı. |
| `/login` | TR/EN giriş formu, bağlantı durumu ve dar yerleşim görüntülendi. |
| `/overview` | Boş durumda ilk PCAP yönlendirmesi, kayıtlı durumda gerçek sayaçlar ve panel bağlantıları. |
| `/telemetry` | Filtre, olay listesi, kaynak ayrıntısı ve ilk kullanım açıklaması. |
| `/detections` | Laboratuvar ve önem etiketleri, kanıt dialogu ve doğrudan sinyal bağlantısı. |
| `/incidents` | Uygulanan kapsam URL’de. Dar ekran kayıt kartları ve geniş ekran tablo yerleşimi. |
| `/incidents/[id]` | Vaka eylemleri, risk içeriği, delil ve kapsamı koruyan geri dönüş. |
| `/intelligence` | Sekmeler, gerçek API özeti ve istihbaratın kanıt sınırı. |
| `/intelligence/indicators/[id]` | İzole sentetik sağlayıcıdan kayıtlı gösterge, kaynak ve zaman bilgisi. |
| `/sensors` | Kaynak, trafik, heartbeat ve görünürlük filtreleri. |
| `/sensors/[id]` | Kayıt ve etkinlik bilgisi, sertifika, trust ve gözlem bağlantıları. |
| `/ml` | Araştırma özeti ve görünür model/çıkarım bağlamı. |
| `/ml/models/[id]` | Deneysel durum, tarihsel metrikler, artefakt ve değerlendirme içeriği. |
| `/ml/inferences/[id]` | Kalibre olasılık, ham marj, SHAP ve kaynak kayıt bağlantısı. |
| `/orbital` | 3B etkileşim, statik alternatif, filtre ve kanıt paneli. |
| `/admin/users` | Yönetici kontrolleri ve işlem dialogları. Analist erişim reddi doğrulandı. |
| `/admin/audit` | Kayıtlı işlemler, filtreler ve satır ayrıntısı. |

## 5. Mobil ve masaüstü QA

Edge/Chromium’da **17 rota × 6 genişlik × 2 dil = 204** gezinme çalıştı. 375, 390, 768, 1024, 1440 ve 1920 pikselde beklenen sayfa durumları, tek ana başlık ve yatay taşma kontrolü geçti. Klavye, dokunmatik giriş emülasyonu ve modal kontrolleri ayrı senaryolarda denendi. 375 ve 1440 piksel görselleri, ilk kullanım ve ek incelemeler repo dışındaki QA dizininde. Fiziksel telefon testi yapılmadı.

## 6. Erişilebilirlik

Axe-core 4.11.1 ile 375 ve 1440 pikselde TR/EN **68** tarama çalıştı. Seçilen kurallar WCAG 2.0/2.1 A/AA etiketli otomatik kurallardır. İlk koşuda üç rotanın iki dildeki dar görünümünde aynı rozet kontrastı bulgusu çıktı. Bu rotaların son derlemedeki **12** hedefli taramasında bulgu kalmadı. Klavyeyle menü ve dialog odağı, Escape, arka plan kilidi, görünür durum metinleri ve Reduced Motion doğrulandı. Manuel ekran okuyucu kabulü finalde açık.

## 7. Orbital performans ve kararlılık

Faz 3A ile aynı makine, Edge/Chromium headless, 1440 × 900, DPR 1, aynı üç sentetik küme boyutu ve aynı ölçüm betiği kullanıldı. İzole servis ve çalışma anı farklıydı. 500 gözlem, 96 uç ve 160 ilişkide üç ısınma sonrası 10 tekrar alındı.

| Ölçü | Faz 3A medyan / p95 | Faz 3B medyan / p95 |
| --- | ---: | ---: |
| İlk veri çizimi | 363,70 / 454,30 ms | 363,05 / 431,50 ms |
| Seçimden çizime | 28,25 / 35,00 ms | 27,80 / 32,30 ms |
| Filtre tıklamasından çizime | 192,65 / 287,30 ms | 175,15 / 301,90 ms |

İlk çizim ve seçim medyanları referans düzeyinde kaldı. Filtre p95’i bu küçük örneklemde yükseldi. API büyük kümede 54,99 ms medyan, SQL sürücü süreleri toplamı 16,83 ms medyan verdi. Ölçülen 18 bırakma olayında Three geometri ve doku sayaçları sıfıra döndü. Büyük sahnede route geçişi öncesi/sonrası GC sonrası JS heap 9,18 / 7,82 MiB. WebGL context loss, geri yükleme, elle yeniden deneme ve statik seçim geçti. Ham ölçümler `browser-measurements.json` ve `scopes.json` dosyalarında.

Ayrı kısa dayanıklılık koşusunda seçili kanıt paneli 45 saniye açık kaldı ve sakin sahnede sıfır ek çizim görüldü. 10 statik/3B dönüşü sonrası 11 bırakma olayının geometri ve doku sayaçları sıfırdı. GC sonrası JS heap 8,85 MiB’den 10,59 MiB’ye çıktı. Bu iki örnek JS heap’ini ölçüyor. Artışın uzun oturumda sürüp sürmediği ve GPU süreç belleği finalde açık. Ham kayıt `stability.json`.

## 8. ML ve sensör doğrulaması

İki model `experimental` ve `research_only` kapsamındaydı. Tarihsel metrik ve gerçek runtime kaydı, kalibre olasılık ve SHAP ham marjı ayrı sunuldu. Kaynak gözlem ve model bağlantısı 390 ve 1440 pikselde açıldı. Yetersiz baseline ve drift durumları izole akışta hesaplandı. Eğitim, terfi ve otomatik karar verme bu çalışmanın kapsamı dışındaydı.

Sensör testleri kayıt/düzenleme, devre dışı bırakma, kaynak ayrımı, operasyonel panel, trust hazırlama/onay/iptal, analist rol sınırı ve sensörden Yörüngeye delil geçişini kapsadı. PostgreSQL gözlemi ile doğrulanmış heartbeat ve sertifika durumu ayrı alanlarda görünür. İki yönetici sekmesinde ilk kayıt HTTP 200, eski form HTTP 409 aldı ve güncel sürüm uyarısı gösterildi.

## 9. Ana SOC akışı ve uygulama süreleri

1440 ve 390 pikselde Genel Bakış → Telemetri → Tespit → Vaka → Yörünge → Vaka Yönetimi zinciri gerçek izole kayıtlarla geçti. Doğrudan sinyal sayfası HTTP 200 döndü. Vaka ayrıntısını yenileyip geri bağlantıyı izlemek durum, köken ve sıralamayı korudu. Genel Bakış’ta kesilen bir Telemetri özet isteği paneli hata durumuna geçirdi ve yeniden denemeyle sayaç geri geldi. Ayrı izole Redis kesintisinde BFF readiness **503 → 200** döndü. Sentetik kayıt işaretleri korundu.

12 TR/EN ve genişlik örneğinin medyan ilk hazır durum süreleri Genel Bakış 250,7 ms, Telemetri 275,2 ms, vaka ayrıntısı 240,7 ms, sensör listesi 239,8 ms, ML model 247,0 ms ve çıkarım 246,0 ms. Bunlar sayfa gezinmesi başlangıcından DOM hazır ölçümüne kadar tarayıcı süreleridir. Bu örneklerde ölçülen istemci API yolları ilk hazır durumdan önce tekrar etmedi. Sunucu oturum doğrulaması ve sonraki sağlık yoklamaları bu istek sayımına dahil değil.

## 10. Testler

- **88 pytest**, kritik Visualization API, auth/CSRF, RBAC, vaka, sensör ve ML API testlerinde geçti.
- **216 Vitest**, hedefli ESLint, TypeScript ve Next.js üretim derlemesi geçti.
- **20 Playwright**, analist vaka, Orbital, sensör yönetimi, ML, mobil menü, kısa ekran dialogu, erişim ve CSRF senaryolarında geçti. Son derlemede modal, mobil menü ve Orbital için **4 seçilmiş senaryo** tekrar geçti. Ürün rota matrisi, doğrudan bağlantı, iki sekmeli sensör ve axe kontrolleri ayrı Chromium koşularında çalıştı.

## 11. PCAP regresyonu

`uv run --locked python -m scripts.v1_local_acceptance --prepare-images` komutu **PASSED** döndürdü. 19.259 paket, 711 Suricata ve 619 Zeek kaydı, **1.330 gözlem, 16 tespit, 3 vaka** doğrulandı. Tekrar iletilen kayıt bir kopya olarak tanındı ve yeni gözlem yazılmadı. Replay sıfır yeni tespit ve vaka üyeliği üretti. Gruplarda bekleyen, geciken veya ölü mektup kaydı kalmadı. Ham kayıt `pcap-exact-acceptance.json`.

## 12. Git checkpoint önerisi

Faz 1C’den Faz 2A’ya geçerken 26 dosyanın hash’i korundu. Faz 2A sonrası 48 yoldan Faz 3A başlangıç belgesindeki ortak 46 yol önceki hash’le eşleşti. İki Orbital yolu bilinen ortak kapsamdır. Faz 3A başlangıcı ile Faz 3B başlangıcı arasında karşılaştırılan 64 yolda yalnız Faz 3A Telemetri çekmecesi farklı. Faz 3B’nin başlangıç envanterinde dört değişiklik ortak Telemetri çekmecesi, Telemetri görünümü ve TR/EN sözlükleridir. Kalan 70 yol ve 81 model dosyası başlangıç hash’iyle eşleşti.

930 yolluk ana secret taramasında bulgu yoktu. 87 aday yolun ek taramasında sentetik, erişilemeyen loopback test dizesi dışında bulgu çıkmadı. Binary veya büyük dosya bulunmadı. Git HEAD `c9b30d7`, index boş. PostgreSQL ve Redis kimliği, başlangıç zamanı ve bağlama noktaları eşleşti. Geliştirme şeması `0011` ve readiness HTTP 200. Onay planında 1C performans/UTC, 2A sensör, 2B ML, 3A Yörünge ve 3B ortak UX için tam yol izin listeleri bulunuyor. [Hazırlık ve izin listeleri](V1_RELEASE_READINESS_CHECKLIST.md)

## 13. Final release hazırlığı

Checkpoint onayı, canlı `0012` bakım kararı, temiz Windows ve Docker kurulumu, motor digest’leri, R9C Redis profili, PCAP, tam regresyon, fiziksel mobil, manuel erişilebilirlik, sürüm numarası, kılavuz ve aday paket bağımsız kabul kapıları olarak kaydedildi. Git ve veri değişiklikleri için ayrı onay gerekir. [Yerel sürüm hazırlığı](V1_RELEASE_READINESS_CHECKLIST.md)

## 14. Açık P0/P1/P2

- **P0 final kapıları** Temiz Windows kurulumu, onaylı migration ve yedek/geri yükleme provası, tam aday regresyonu ve paket doğrulaması.
- **P1 doğrulamalar** Fiziksel mobil GPU, ekran okuyucuyla elle kullanım ve uzun oturumda GPU süreç belleği.
- **P2 gezinme** Vaka filtre kapsamı korunur. Sensör, ML ve İstihbarat listelerindeki serbest arama değerleri ayrıntının doğrudan geri bağlantısında kalıcı değildir.

## 15. Kullanıcı manuel QA

1. İzole boş profilde Genel Bakış ve Telemetriyi açın. Yönetici mesajındaki yerel işleme yolunu ve analist sensör görünürlüğü açıklamasını karşılaştırın.
2. Vaka listesinde açık durum, laboratuvar kökeni ve risk sıralaması seçin. Vaka açın, yenileyin ve listeye dönün. Filtreleri kontrol edin.
3. Klavyeyle mobil menüyü ve doğrudan tespit/Telemetri ayrıntısını açın. Tab, Shift+Tab, Escape ve odak iadesini kontrol edin.
4. İzole sensör kaydını iki sekmede düzenleyin. İkinci sekmede çakışma mesajını kontrol edin. Kaynaktan Yörüngeye ve statik delile gidin.
5. ML çıkarımında ham marj ve kalibre olasılığı karşılaştırın. Aynı kayıt UUID’sini Telemetride açın.

## 16. Sonraki final faz

Onaylanan checkpoint’ten başlayıp temiz Windows ortamında yerel aday üretin. Sürüm hazırlık listesinin kabul sonuçlarını aynı aday kimliği altında kaydedin. Faz 5C üretim kapıları ayrı kalır.

Ham tarama, test, ekran görüntüsü ve performans kayıtları repo dışındaki `%LOCALAPPDATA%/AgNobet/v1-phase3b-20261129/` dizininde.

**V1 PHASE 3B READY FOR REVIEW**
