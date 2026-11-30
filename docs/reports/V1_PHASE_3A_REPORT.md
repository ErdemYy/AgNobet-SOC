# AğNöbet v1.0 — Faz 3A teslim raporu

**29 Kasım 2026 · yerel teslim hedefi 28 Aralık 2026.** Phase 5C BLOCKED. Production NO-GO.

## 1. Başlangıç durumu

`main` HEAD `c9b30d7`, başlangıçta Git index boştu. Faz 1A, 1B, 1C, 2A ve 2B ACCEPTED/CLOSED durumundaydı. Çalışma ağacında önceki fazların değişiklikleri, geliştirme ortamında PostgreSQL 17.6 / Alembic `0011` ve Redis 8.2.11 / R9C profili bulunuyordu. Faz 3A testleri ayrı loopback servislerinde, ayrı PostgreSQL ve Redis üzerinde çalıştı. [Ürün denetimi](V1_PRODUCT_AUDIT.md) · [Faz 1B](V1_PHASE_1B_REPORT.md) · [Faz 1C](V1_PHASE_1C_REPORT.md) · [Faz 2A](V1_PHASE_2A_REPORT.md) · [Faz 2B](V1_PHASE_2B_REPORT.md) · [Yol haritası](V1_30_DAY_ROADMAP.md)

## 2. Orbital mimarisi

`/orbital` korumalı Next.js sayfası, aynı origin üzerinden `/api/v1/visualization/observations` uç noktasını çağırır. FastAPI PostgreSQL gözlemlerinden izinli sayfayı ve o sayfanın sinyal, vaka ve istihbarat ilişkilerini döndürür. İstemci sözleşmeyi doğrular ve sınırlandırılmış grafiği oluşturur. Three.js, OrbitControls, SVG ve klavyeyle erişilen listeler ortak grafiği kullanır. Faz 1C sorgu iyileştirmeleri ve `0012` test şeması bu koşuda kullanıldı.

## 3. Görsel ve işlevsel geliştirmeler

Topolojiye soyut referans ızgarası ve yön okları eklendi. İllüstratif küre kendi modunda, coğrafi veri olmadığını belirten etiketle gösteriliyor. Seçim, ilgili uçları ve ilişkileri öne çıkarıyor. Etiketler yakınlığa, sahne genişliğine, çakışmaya ve seçime göre sıralanıyor. Kaynak kanıtlar panelin ilk bölümünde. Kamera ve filtre kontrolleri, dar genişlikte satır atlayan 44 piksel dokunma hedefleri ve TR/EN etiketleri kullanıyor.

## 4. Değiştirilen dosyalar

| Alan | Dosyalar |
| --- | --- |
| Sahne ve düzen | `apps/web/src/components/orbital/orbital-scene.tsx`, `orbital-view.tsx`, `apps/web/src/app/orbital.css` |
| Filtre ve sözleşme | `apps/web/src/app/orbital/page.tsx`, `apps/web/src/lib/orbital.ts` |
| Telemetri delili | `apps/web/src/components/telemetry/event-detail.tsx` |
| Dil | `apps/web/src/i18n/dictionaries/orbital-en.ts`, `orbital-tr.ts` |
| Test ve teslim | `apps/web/src/lib/orbital.test.ts`, `apps/web/e2e/orbital.spec.ts`, bu rapor |

## 5. Gerçek veri bağlantıları

Uç kimliği kayıt çalışması, köken ve IP’den türetilir. İlişki anahtarı kaynak, hedef, uygulama protokolü, taşıma protokolü ve port çiftini içerir. Ok yönü kaynak → hedeftir. Sayılar gruptaki gözlemlerin sayısıdır ve birden çok motor aynı iletişimi gözlemleyebilir. Her sinyal ve vaka bağı kayıt kimliği üzerinden gelir. Renk eşleşen sinyallerin en yüksek kayıtlı önemini, çizgi yoğunluğu gözlem sayısını ve seçimi gösterir. Eşleşmeyen ilişkiler nötr renktedir.

## 6. Düğüm ve ilişki davranışları

Uç seçildiğinde gözlemdeki kaynak/hedef rolleri, bağlı ilişkiler, protokol, zaman aralığı, motor, sensör, köken, run kimliği ve görünür bağlam gösterilir. İlişki ayrıntısı iki uca geri seçim sağlar. IPv6 adresi portla birlikte köşeli parantez içinde gösterilir. Gözlem ayrıntısı log dosyası, satır, SHA-256 ve sensör kimliğini aynı kayıttan açar. API, sayfa başına en fazla 500 gözlem döndürür. Sahne 96 uç ve 160 ilişki gösterir. Aşılan kayıtlar sayılır ve kanıt sayfaları arasında gezinilebilir.

## 7. Kamera ve kullanıcı etkileşimleri

Sürükleme, kaydırma ve yakınlaştırma mevcut OrbitControls üzerinden sürer. Başlangıç, kadraja sığdırma, seçim odağı, yakınlaştırma, döndürme ve pan düğmeleri klavyeyle çalışır. Seçime odaklanma açık bir kullanıcı eylemidir. Reduced Motion açıkken sönümleme ve giriş animasyonu kapalıdır. Bağlantı yoğunluğu ve Reduced Motion değişiklikleri sahneyi yeniden oluşturmadan işlenir. Yeniden boyutlandırma görüş oranını ve kadraj hesabını günceller.

## 8. Vaka, sensör ve telemetri bağlantıları

Vaka → Yörünge, sensör → Yörünge, Yörünge → gözlem, gözlem → Telemetri ve Yörünge → vaka yönetimi kayıt UUID’lerini kullanır. Gözlem penceresindeki **Telemetride aç** komutu, API tarafından doğrulanan aynı kaydı Telemetri sayfasında açar. Telemetri çekmecesinin portalı tarayıcı bağlandığında oluşturulur. Böylece doğrudan bağlantıda sunucu tarafında `document` erişimi oluşmaz.

## 9. Filtre sonuçları

Vaka, sensör, protokol, sinyal önemi ve UTC zaman aralığı uygulandığında URL güncellenir. Paylaşım ve yenileme aynı kapsamı korur. Açık saat farkıyla verilen bağlantılar UTC’ye çevrilir ve 366 günlük API sınırı istemcide doğrulanır. Filtre ve kanıt sayfası değişimleri seçimi temizler. Önceki istek iptal edilir ve `useResource` yeni istek tamamlanana kadar eski yanıtı kullanmaz. Boş kapsam ile API hatası farklı durumlarda gösterilir. Hata durumunda Yenile aynı filtreyi yeniden çalıştırır.

## 10. Performans ölçümleri

PostgreSQL 17.6 ve `0012` üzerinde birbirinden ayrı üç sentetik gözlem kümesi oluşturuldu. Aynı izole veritabanındaki zaman aralıkları her kümeyi ayırdı. Performans kümeleri yalnız gözlem içeriyordu. Tespit ve vaka join kapsamı ayrıca PCAP kabulü ve pytest ile doğrulandı.

| Ölçü (ms, medyan / p95) | Küçük · 24 gözlem, 8 uç, 14 ilişki | Orta · 180 gözlem, 36 uç, 72 ilişki | Büyük · 500 gözlem, 96 uç, 160 ilişki |
| --- | ---: | ---: | ---: |
| ASGI API toplamı | 31,44 / 41,75 | 43,21 / 48,09 | 57,09 / 137,41 |
| SQL sürücü süreleri toplamı | 10,91 / 13,29 | 14,99 / 16,54 | 18,70 / 20,59 |
| `buildGraph` dönüşümü | 0,13 / 0,24 | 0,80 / 1,72 | 2,45 / 4,34 |
| Gezinmeden ilk veri çizimine | 287,45 / 404,40 | 303,75 / 322,90 | 363,70 / 454,30 |
| Seçimden seçili çizime | 17,35 / 20,70 | 21,40 / 22,80 | 28,25 / 35,00 |
| Filtre tıklamasından yeni çizime | 116,25 / 184,40 | 128,20 / 152,60 | 192,65 / 287,30 |
| Sürüklerken çizimler arası süre | 15,40 / 17,50 | 15,40 / 18,50 | 15,40 / 18,50 |

ASGI ve SQL için üç ısınma, 20 tekrar kullanıldı. Her API çağrısı beş SQL ifadesi çalıştırdı. Dönüşüm için aynı uygulama fonksiyonu Node/V8’de 20 ısınma, 40 tekrar çalıştı. İlk çizim, seçim ve filtre için üç ısınma, 10 tekrar kullanıldı. Sürükleme için bir ısınmanın ardından dört gerçek fare sürüklemesinden sırayla 120, 120 ve 121 çizim aralığı toplandı. Ölçüm JavaScript’te ilk veri çizimini ve sonraki çizimler arası süreyi kaydeder. Ekrana sunum ve GPU komut bitiş süreleri ayrı ölçülmedi. p95 en yakın sıra yöntemiyle hesaplandı. Sonuçlar 1440 × 900 masaüstü Edge/Chromium headless, DPR 1, Ryzen 7 7735HS ve 16 GB RAM ile alınan yerel örneklemlerdir. Ham kayıtlar `scopes.json` ve `browser-measurements.json` dosyalarındadır.

## 11. Bellek ve kaynak temizliği

Sahne seçiminde mevcut instanced mesh ve çizgi renk buffer’ı güncellenir. Route değişiminde aktif çizim isteği iptal edilir. ResizeObserver, görünürlük, pointer ve WebGL listener’ları kaldırılır. OrbitControls, mesh, geometri, materyal ve renderer kaynakları serbest bırakılır.

Üç ölçekte de ilk sakin 600 ms penceresinde sıfır ek çizim kaydedildi. Sürüklemeden hemen sonraki 700 ms penceresinde sönümlemeyle 27–28 çizim sürdü. Ayrı Playwright koşusu, dokunmatik sürükleme sonrasında sönümleme bitince 350 ms boyunca sıfır ek çizimi doğruladı. Üç sahne de sabit **3 draw call, 3 geometri ve 0 doku** gösterdi. 18 bırakma olayı sonrası üç boyutta da Three geometri ve doku sayaçları sıfırdı. GC sonrası renderer JavaScript heap’i, Yörünge → Telemetri geçişinden önce/sonra küçük sahnede 8,45/7,82 MiB, ortada 8,79/7,83 MiB, büyükte 9,15/7,81 MiB ölçüldü. Bu değerler Chromium JS heap örnekleridir. GPU belleğinin bayt tahsisi ayrı ölçülmedi.

## 12. Statik mod ve erişilebilirlik

Statik SVG, seçim kutusu ve uç/ilişki listeleri aynı filtreli, yetkili API sayfasını kullanır. Klavye, erişilebilir bölge adları, odak durumu ve kanıt paneline atlama ile araştırma yapılabilir. Gerçek WebGL context loss tetiklendi. Otomatik geri yükleme ve 3B yeniden deneme ayrı ayrı geçti. WebGL başlangıcı engellendiğinde statik görünüm yüksek kontrast ve klavyeyle kullanılabildi. Renk semantiği yön okları, seçili durum ve kayıtlı önem etiketleriyle desteklenir.

## 13. Mobil ve masaüstü QA

Edge/Chromium masaüstünde 375, 390, 768, 1024, 1440, 1600 ve 1920 piksel genişliklerde TR/EN, yatay taşma, düğüm seçimi, etiket bütçesi ve başlıklar kontrol edildi. Vaka kapsamındaki statik görünüm 390 pikselde ayrıca kaydedildi. 375 pikselde ayrı sentetik arayüz örneği tam IPv6 adresi, port ve 64 karakterlik SHA-256 ile yüksek kontrastta yatay taşma olmadığını doğruladı. Görsel kanıtlar ve test çıktıları repo dışında `%LOCALAPPDATA%/AgNobet/v1-phase3a-20261129/` altında. Dar viewport kontrolleri masaüstü tarayıcı emülasyonudur.

## 14. Backend ve frontend testleri

- İzole PostgreSQL ve Redis ile **57 pytest** geçti. Visualization API, gözlem ilişkileri, vaka üyeliği, sensör/vaka görünürlüğü, RBAC ve envanter kapsamda.
- **64 Vitest**, hedefli ESLint, TypeScript ve Next.js üretim derlemesi geçti.
- Son tarayıcı turunda **29 Playwright** geçti. 24 Yörünge senaryosuna ek olarak iki Faz 1B araştırma akışı, bir Faz 2A sensör geçişi ve iki Faz 2B ML gözlem geçişi çalıştı. Fare, tekerlek, sağ tuşla pan, emüle dokunma, klavye, Reduced Motion, context loss/restore, grafik başlangıç hatası, geciken filtre yanıtı ve API yeniden deneme doğrulandı.

## 15. PCAP ana akış regresyonu

Faz 1A sabit fixture’ı çevrimdışı işlendi. 19.259 paketten Suricata 8.0.8 **711**, Zeek 9.0.1 **619** kayıt üretti. Toplam **1.330 gözlem, 16 davranışsal tespit, 3 vaka** oluştu. Tekrar teslim mevcut gözlemi çoğaltmadı. Replay yeni tespit veya vaka üyeliği eklemedi. Orbital API sayfaları 1.330 gözlemi doğruladı. Tarayıcıda Overview → Telemetri → Tespit → Vaka → Yörünge → vaka yönetimi ve sensör/ML kaynak gözlem geçişleri denendi.

## 16. Git ve veri bütünlüğü

`0012` izole kaynaklarda uygulandı. Çalışan geliştirme veritabanı `0011` döndürdü. PostgreSQL/Redis container kimlikleri, başlangıç zamanları ve bağlama noktaları eşleşti. Redis 8.2.11 ve yerel readiness HTTP 200 doğrulandı. Başlangıçta Orbital dışı 64 çalışma ağacı dosyasının 63’ü SHA-256 ile eşleşti. Değişen dosya `event-detail.tsx` ve önceki ML bağlantısını sürdürüyor. `data/ml` altındaki 81 dosyanın SHA-256 değeri eşleşti. Git index boş, HEAD `c9b30d7`.

## 17. Açık P0/P1 maddeler

Hedefli yerel kabulde açık P0 görülmedi. Fiziksel mobil GPU, uzun süreli GPU süreç belleği ve ekran okuyucuyla manuel kullanım P1 doğrulamaları final QA’ya açık.

## 18. Manuel QA listesi

1. İzole analist hesabıyla bir vakadan Yörünge’yi açın ve sayfayı yenileyin. Hızlı seçimden bir ilişki açıp yönü, zaman aralığını ve gözlem kimliğini karşılaştırın.
2. Kaynak delili açın, Telemetriye geçin ve sayfayı yenileyin. Tarayıcı geri tuşuyla vaka filtreli Yörünge’ye, oradan vaka yönetimine dönün.
3. 390 ve 1440 pikselde dokunma veya fareyle döndürme, pan, yakınlaştırma, kadraja sığdırma ve sıfırlamayı deneyin. Reduced Motion ve statik görünümü açın. Klavyeyle aynı gözlemi seçin.
4. WebGL context loss ve bağlantı hatasını izole profilde ayrı ayrı deneyin. Kanıt kapsamını, yeniden denemeyi ve erişilebilir seçim listesini kontrol edin.

## 19. Faz 3B önerisi

Faz 3A incelemesinde önce fiziksel mobil ve uzun oturum ölçümlerini tamamlayın. Sonraki fazda temiz kurulum ve geri yükleme provasında aynı PCAP gözlem zincirini ve Yörünge performans temelini tekrar ölçün. Faz 3B bu teslimde başlatılmadı.

**V1 PHASE 3A READY FOR REVIEW**
