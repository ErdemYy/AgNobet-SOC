# AğNöbet v1.0 — Faz 1B teslim raporu

**28 Kasım 2026 · yerel v1.0 hedefi 28 Aralık 2026.** Faz 1A ACCEPTED/CLOSED. Phase 5C BLOCKED. Production NO-GO.

## 1. Yapılan geliştirmeler

Overview sayaçlarından ilgili listeler açılıyor. Açık vaka sayacı açık statülerle, protokol dağılımı seçilen protokolle filtreleniyor. Son üç tespit doğrudan açılabiliyor. Yenileme sırasında geçerli sayaçlar görünür kalıyor. Bir veri kaynağı arızalandığında diğer kartlar çalışıyor. İlk kullanım kartı Telemetry’ye yönlendiriyor.

Telemetry motor, tür, protokol ve saat filtrelerini URL’de tutuyor. Drawer içinden ilişkili tespit, tespitten ilgili vaka ve her iki ekrandan kaynak gözlem açılabiliyor. Gözlem zamanı, alınma zamanı ve kaydedilme zamanı ayrı etiketleniyor.

## 2. Değiştirilen dosyalar

| Alan | Faz 1B değişiklikleri |
| --- | --- |
| API | `apps/api/src/agnobet_api/detections.py`, `incidents.py`, `apps/api/tests/test_visualization_api.py` |
| Çevrimdışı PCAP | `apps/ingest/src/agnobet_ingest/cli.py`, `README.md` |
| Web rotaları | `apps/web/src/app/telemetry/page.tsx`, `detections/page.tsx`, `incidents/page.tsx` |
| Web bileşenleri | `apps/web/src/components/overview/overview-view.tsx`, `telemetry/telemetry-view.tsx`, `telemetry/event-detail.tsx`, `detections/detections-view.tsx`, `detections/signal-detail.tsx`, `incidents/incidents-view.tsx`, `incidents/detail-sections.tsx`, `incidents/evidence-panel.tsx`, `orbital/orbital-view.tsx`, `ui/soc.tsx`, `ui/use-resource.ts` |
| Web istemci ve sözlük | `apps/web/src/lib/telemetry.ts`, `detections.ts`, `incidents.ts`. TR/EN ana sözlükler ile `detect-*`, `incident-*`, `soc-*` |
| Kabul | `apps/web/e2e/investigation.spec.ts`, bu rapor |

## 3. Araştırma akışı

Overview → Telemetry filtreleri → olay kimliğiyle kaynak drawer → SQL delil üyeliğiyle tespit → SQL üyeliğiyle vaka → risk, kronoloji ve delil → vaka kapsamlı Orbital → mevcut vaka işlemleri. Sinyal ve vaka bağlantısı yoksa yetki kapsamındaki boş durum metni gösteriliyor. Telemetry URL’sinde tarih alanları tarayıcı yerel saatinde. API’ye UTC’ye çevrilerek gidiyor.

## 4. API ve veri ilişkileri

- `GET /api/v1/detections/signals?event_id=…` tespitin `event_ids` alanında kesin üyelik ve görünür `network_observations` satırı ister. Tespit için mevcut `signal_scope` da uygulanır.
- `GET /api/v1/incidents?signal_id=…` `incident_signals` kaydını, görünür tespiti ve mevcut `incident_scope` kapsamını birlikte doğrular.
- Parametreler isteğe bağlı UUID filtresi. Mevcut listeler, detay yanıtları ve mutasyon API’leri kullanılmaya devam eder. Migration `0011`, Redis R9C named ACL ve secure Compose korunur.

## 5. Vaka yaşam döngüsü

Risk bileşenleri, ilgili tespitler, kronoloji ve kaynak deliller aynı vaka kimliği altında. Risk sezgisel öncelik olarak sunuluyor. Yönetim mevcut claim/release, durum, not, beklenen sürüm ve CSRF sözleşmesini kullanıyor. Tarayıcıdaki durum değişimi API ve sayfa yenilemesiyle denetleniyor.

## 6. Orbital

Vaka kapsamı mevcut `incident_id` filtresinden geliyor. Kaynak/hedef, koordinatsız topoloji ve kaynak motor/kayıt öznitelikleri gösteriliyor. Statik ve 3B modları aynı gözlem setini kullanıyor. Mobil delil kısayolu ilgili başlığa odaklanıyor. Vaka bağlamı API’de doğrulandığında yönetim ekranına geri dönüş görünür. Uç etiketi çözümleri, sahnedeki düğümler için tek kimlik haritasıyla yapılıyor.

## 7. Mobil ve masaüstü

Edge/Chromium’da 1.440 ve 390 pikselde iki analist zinciri geçti. Oturum, sayaç, motor ve zaman filtresi, URL yenilemesi, kaynak kimliği, tespit, vaka riski, delilden kaynağa dönüş, sahiplenme, durum ve notun yenilemede kalması, statik Orbital delili, vakaya geri dönüş, bırakma ve çıkıştan sonra anonim ret gerçek verilerle doğrulandı. Masaüstü koşusu 7,8 sn, mobil 7,2 sn. İlk koşuda testin risk ondalık biçimi varsayımı hatalıydı. Sayısal değer API ile karşılaştırılınca iki genişlik geçti.

## 8. İlk kullanım, kesinti ve toparlanma

Boş kurulumda sayaçlar 0 ve başlangıç komutu görünür. Kontrollü tek kart arızası sırasında diğer sayaçlar geçerli kalır ve yenileme mevcut değeri korur. PostgreSQL duraklatıldığında oturum doğrulama ekranı uyarı verir. Redis duraklatıldığında telemetri kayıtları erişilebilir kalır ve kuyruk kısıtlı gösterilir. Her iki arızada readiness 503, toparlanmada 200 görüldü.

İzole PostgreSQL, Redis, API ve web arka arkaya yeniden başlatıldı. Sabit test portlarıyla readiness 4.339 ms’de tekrar 200. PostgreSQL verisi, Redis stream uzunluğu ve Overview sayaçları korundu. İlk provada dinamik test portları yeniden başlatma sonrası yeniden bağlanamadı. Sabit loopback portlu ikinci prova geçti. Ekranlar ve ölçüm JSON’ı `%LOCALAPPDATA%/AgNobet/v1-phase1b-20261128/` altında.

## 9. Hedefli testler

- Phase 1A kabul komutu geçti. 1.330 gözlem, 16 davranışsal tespit, 3 vaka ve Orbital delili tekrar doğrulandı. Kanıt `data/v1-acceptance/203e40b80852.json`.
- 111 detector/korelasyon/risk domain testi, 32 gerçek motor/persistence/stream testi ve 40 API testi geçti. Yeni join testi doğru üyelikleri, bilinmeyen kimliği, anonim reddi, saklı ilişkiyi ve admin görünürlüğünü doğruladı.
- TypeScript, Next production build, hedefli ESLint, Ruff ve 167 hedefli Vitest testi geçti. Dokuz farklı Playwright senaryosu geçti. Bunların ikisi masaüstü/mobil uçtan uca koşuda tekrar doğrulandı. Boş, kesinti ve restart smoke’ları ayrıca geçti.
- `--reuse-existing` aynı SHA-256 ve sınıflandırmanın yayımlanmış veya saklanmış çalışmasını tekrar kullanır. Repeat run ID ve Redis stream uzunluğu aynı kaldı. Ayrıca standart sentetik örnekte eşzamanlı iki çağrı bir yayın ve bir reuse döndürdü. Çalışma kimliği ortaktı ve 24 kayıt bir kez saklandı.

## 10. Performans gözlemleri

Overview son tespitleri 3 kayıtla, drawer başına ilk ilişki listesi 5 kayıtla sınırlar. Orbital mevcut API sayfa/sahne sınırında kalır. İki kritik tarayıcı akışı tamamlandı ve ölçülen vaka görünümünde sayfa genişliği taşmadı. Faz 1A ile kontrollü bir hız karşılaştırması yapılmadı. Büyük arşiv ve GPU kapasitesi bu ölçümün dışında.

## 11. P0 ve P1 açık maddeler

Hedefli yerel kabulde açık P0 bulunmadı.

Tarayıcı dışındaki tam release regresyonu ve büyük arşivde gözlem kimliğiyle tespit aramasının sorgu planı ölçümü P1. Zamana bağlı filtre URL’leri tarayıcı yerel saatine göre yorumlandığı için başka saat dilimlerinde paylaşımın UTC olarak sabitlenmesi P1. Phase 5C üretim güvenlik kapısı ve üretim dağıtım kararı ayrı kalır. [R9C yerel kabulü](PHASE_5C_R9C_REPORT.md)

## 12. Manuel QA kontrol listesi

1. İzole kabul için depo kökünde `uv run --locked python -m scripts.v1_local_acceptance --prepare-images` çalıştırın.
2. Yerel uygulamada bir analyst oturumuyla Overview sayacından Telemetry’yi açın. Motor ve zaman filtresini uygulayın, URL’yi yenileyin. Kaynak hash, kayıt kökeni ve UTC zaman etiketlerini kontrol edin.
3. İlişkili tespitten gerçek vakayı açın. Risk parçaları ve kronolojiyi, ardından delil tablosundan gözlemi inceleyin.
4. Yetkili QA vakasında sahiplenme, durum ve notu kaydedin. Yenileyin, değişiklikleri kontrol edin ve sahiplenmeyi bırakın.
5. Orbital’i vaka bağlantısından açın. Mobilde uç seçin, delil kısayolunu ve statik görünümü deneyin. Vakaya dönün. Çıkıştan sonra korumalı bağlantıyı tekrar açın.

## 13. Git ve güvenli commit planı

HEAD `591e707489fac8b552f1bcbe0f1ebcdb05b0ff9e`. Faz 1A kabul scripti ve raporu korunuyor. Faz 1A ve 1B değişiklikleri çalışma ağacında. 35 izlenen değişiklik ve 4 izlenmeyen dosya. Git index boş. Canlı PostgreSQL ve Redis container kimlikleri korundu, API ve web readiness bitişte 200, izole kaynaklar temizlendi.

Kullanıcı onayıyla Faz 1A için ayrı yerel commit. Ortak web dosyalarında Faz 1A ve 1B hunk’larını önce inceleyerek ayırın. Ardından yeni API ve web araştırma değişiklikleri, hedefli testler ve bu rapor için ikinci yerel commit. Stage edilen izin listesini, boyut, secret, Git diff ve ortak dosya sınırları açısından tekrar kontrol edin. `data/`, PCAP, backup, QA logları, PNG ve credential dosyaları commit kapsamı dışında. [Önceki checkpoint planı](V1_SAFE_CHECKPOINT_PLAN.md)

## 14. Sonraki geliştirme önerisi

Faz 1C’de yerel yayın adayına yönelik analist günlük kullanım ekranlarını ve kurulum kalıcılığını kapsamlı smoke’a bağlayın. Büyük fixture ile sorgu gecikmesini ölçün ve üretim kapılarını ayrı takip edin. [30 günlük plan](V1_30_DAY_ROADMAP.md)

V1 PHASE 1B READY FOR REVIEW
