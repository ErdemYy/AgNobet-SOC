# Faz 4C — Kanıta bağlı 3B Yörünge

Tarih: 17 Kasım 2026. Başlangıç commit'i: `7a04d6a`.
Durum: teknik doğrulama tamamlandı; kullanıcı görsel kabulü bekleniyor.

## Son yeniden doğrulama — 17 Kasım 2026, 15:00 TRT

Bu devam oturumunun başlangıcında çalışma ağacı temizdi; Phase 4C ve görsel
rötuşlar zaten `46d2224` yerel commit'inde bulunuyordu. `7a04d6a` ile diff,
ADR, raporlar ve mevcut QA ekranları incelendi. Önceki uygulama ve commit
korundu; sahne yeniden kurulmadı. Bu tur yalnızca son etiket geçişi düzeltmesi,
QA betiğinin kapsamı ve ayrı doğrulama kayıtlarını ekler.

Dil değişiminde yeni sahnenin etiketleri ilk projeksiyondan önce kısa süre
topluca görünebiliyordu. Etiketler artık oluşturulurken gizlenir; ilk çizim
öncelik, örtüşme ve görünürlük kurallarını uygulayınca açılır. E2E, yeni
canvas'ın etiket projeksiyonunun tamamlanmasını bekler. QA betiği ayrı çıktı
yollarını destekler ve WebGL alternatif sayfasının hata/CSP kayıtlarını da
izler. Uygulamanın modül/çağrı ilişkileri değişmediği için Graphify bu tur
yenilenmedi.

Sonuçlar: **30/30 Vitest** (2 dosya, 2,58 s), **67/67 API/RBAC/sensör erişimi**
(72,17 s), **20/20 Chrome E2E** (35,0 s, 2 işçi): toplam **117 benzersiz test**.
TypeScript, tam ESLint ve değişen dosyalarda son ESLint kontrolü geçti.
Son üretim derlemesi TypeScript dahil başarılı; korumalı `/orbital` dinamiktir.
QA betiği `node --check` ile ve gerçek tarayıcıda doğrulandı.

İlk E2E turu 19/20 idi: giriş `200` yanıtı 18.636,91 ms sürdü, yönlendirme
20 s sınırını aştı. API testleriyle çakışan yük azaltıldı; güvenlik, oturum
ve timeout ayarları değiştirilmedi. İkinci turdaki 19/20 sonucu yukarıdaki
ilk-projeksiyon sorununu ortaya çıkardı. Düzeltmeden sonraki **son tam tur
20/20** geçti. Tekrar koşuları benzersiz test toplamına eklenmez.

[Yeni ölçüm](phase-4c-performance-recheck.json): Chrome **157.0.8103.79**,
RTX 4050 Laptop GPU, 1600×1000, DPR 1. İlk hazır olma **781 ms**; 1,5 s
boşta **18 ms ana iş parçacığı / 0 ek çizim**. 831 ms kamera örneğinde
**119 çizim**, tarayıcı frame ritmi **144,4 FPS**, p50 **7,0 ms**, p95
**7,4 ms**. JS heap **11,05 MiB**; **8 draw call / 8 geometri / 1 texture**.
Statik geçiş **39 ms**; WebGL yokken hazır olma **518 ms**. **10/10**
temizlik örneğinde kalan geometri/texture **0/0**. Tüm izlenen sayfalarda
JS hatası **0**, CSP ihlali **0**. Bu kısa masaüstü örneklemi, önceki
60 Hz örneğiyle aynı tarayıcı frame ritmine sahip değildir; mobil cihaz
performansı veya uzun süreli FPS garantisi değildir.

[Yeni görsel QA](phase-4c-visual-qa.md): `recheck/` içinde **23 yeni PNG**;
önceki 37 PNG ve iki performans kaydı korunur. TR/EN × 375, 768, 1024,
1440, 1600, 1920 px; uç/ilişki seçimi, kamera, kanıt, olay, küre, statik,
reduced motion, boş durum ve WebGL yokluğu kaydedildi. Matris boyunca
yatay taşma **0**. Sahne sınırındaki **148** dışarıda kalan gözlem sayısı
ve sonraki kanıt sayfası erişimi korundu.

Mevcut geliştirme/laboratuvar veritabanı yeniden oluşturulmadı; mevcut
izole laboratuvar kullanıldı ve geçici QA hesapları temizlendi. API, RBAC,
sensör kapsamı, kanıt kimlikleri, tarihsel çevrimdışı etiketler ve CSP
değiştirilmedi. Yeni coğrafi konum, saldırı rotası veya kanıt üretilmedi.
Fiziksel telefon, Safari/Firefox ve tam ekran okuyucu sınırları geçerlidir.
Kullanıcı görsel kabulü hâlâ beklenir. Bu tur için tek ek yerel commit
oluşturulur; önceki commit geçmişi korunur. Push/deploy ve Phase 5 yoktur.

## Son görsel rötuş ve teslim

Mevcut 4C sahnesi geliştirildi; yeniden kurulmadı. Başlangıçta Git durumu,
diff'ler, ADR, önceki rapor ve masaüstü/telefon ekranları incelendi.
[Darkmoon](https://www.dark-moon.org/) görsel referans olarak yeniden
incelendi; varlık kopyalanmadı. AğNöbet'in özgün mavi/karanlık dili korundu.

Fiziksel gezegen materyali, matematiksel yüzey dokusu, yarımküre/ana/kenar
aydınlatması, filmik ton eşleme ve Fresnel atmosferi eklendi. Masaüstü sahnesi
560–740 px yüksekliğe çıkarıldı; kanıt paneli 290–320 px ile dengelendi.
Temel kamera kompozisyonu ve kırpma mesafeleri iyileştirildi. Yeni paket yok;
mevcut sabitlenmiş Three.js kullanılır.

IP etiketlerinde seçim, hover, seçilen ilişkinin uçları ve gözlem sayısı
önceliği uygulanır. Ekran çakışma ve gezegen arkasında kalma kontrolleriyle
telefon sahnesinde en fazla 3, büyük sahnede 6 etiket gösterilir. Gözlem
sayısı yalnızca görsel önceliktir; risk anlamına gelmez. Bağlantılar normalde
düşük parlaklıktadır; seçim yalnızca gerçekten ilişkili bağları belirginleştirir.
Kullanıcı tüm yüklü bağları daha görünür kılabilir. Bu tercihler graf üyeliğini,
kanıtları veya sayfalama sınırlarını değiştirmez.

Kamera kontrolleri başlangıç/yakınlaştırma, açılır döndürme/kaydırma ve
görünüm gruplarına ayrıldı. Klavye odağında ve hover'da açıklamalar görünür;
kamera menüsü dokunma alanı en az 44 px. Telefonda yerel uç/ilişki seçicisi ve
kanıt başlığına odak taşıyan kısayol bulunur. 148 dışarıda kalan gözlem bilgisi
doğru sayısıyla sakin bir açılır açıklamaya taşındı; sayfalama yanındadır.

Topoloji ve olay modlarının uygulanan filtreleri, kanıt sayfası ve seçimi
hatırlanır. Küre mevcut kanıt bağlamını korur; sahnede uç veya ilişki çizmez.
Kamera konumu/hedefi mod ve sahne yenilenmelerinde korunur. Statik görünüm
aynı kanıt seçimini ve ilişki vurgusunu kullanır. Azaltılmış harekette kamera
damping'i, görünme animasyonları ve yumuşak kanıt kaydırması devre dışıdır.

### Son doğrulama sonuçları

| Kontrol | Son koşu sonucu |
|---|---|
| Web TypeScript, ESLint ve üretim derlemesi | Geçti |
| Hedefli Vitest: orbital + safe-redirect | **2 dosya, 30/30** |
| API: visualization + RBAC + telemetry access | **67/67**, 24,70 saniye |
| Chrome orbital E2E | **20/20**, 40,4 saniye |
| Olay → topoloji → olay bağlamını geri yükleme ek kontrolü | **1/1**, 14,5 saniye; yukarıdaki testin güçlendirilmiş yeniden koşusu |
| Python Ruff lint/format ve yeni API/test mypy | Geçti |
| Gerçek Chrome görsel/performans denetimi | **23 son PNG**, 0 sayfa hatası, 0 CSP ihlali |

20 benzersiz E2E testi TR/EN × 375, 768, 1024, 1440, 1600, 1920 px
matrisini; fareyle uç seçimini; yerel seçiciyle uç/ilişki seçimini; kamera
etkileşimini; görünür etiketlerin çakışmamasını; tooltip ve klavye odağını;
kanıt çekmecesini; mod bağlamını; sayfalama ve 148 gözlemlik sınırı;
boş/hatalı yanıtları; WebGL yokluğunu/context kaybını; yeniden denemeyi;
tam ekranı; reduced motion'ı ve disposal'ı kapsar. Tüm matriste yatay taşma
sıfırdır. 30 + 67 + 20 = **117 benzersiz hedefli test**; ek 1 koşu yeni bir
benzersiz test olarak sayılmaz. Pahalı ilgisiz monorepo süitleri tekrar edilmedi.

Son ölçüm [phase-4c-performance-polish.json](phase-4c-performance-polish.json)
içindedir. Chrome 157.0.8103.52, RTX 4050 Laptop GPU, 1600×1000, DPR 1:
ilk hazır olma **1.501 ms**; 1,5 saniye boşta **15 ms ana iş parçacığı,
0 ek çizim**; 1.989 ms kamera örneğinde **119 çizim, 60,3 FPS**, p50 16,6 ms,
p95 17,6 ms. JS heap **10,91 MiB**, 8 draw call, 8 geometri ve 1 Three.js
materyal lookup texture. Uzak texture kullanılmaz. Statik geçiş **51 ms**,
WebGL yokken açılış **402 ms**. Kayıtlı bütün temizlik örneklerinde kalan
geometri/texture **0/0**. Bunlar kısa masaüstü örneklemidir; fiziksel telefon
performansı veya tüm cihazlar için garanti değildir. Önceki kısa polish
örnekleri 1.462–1.467 ms / 60,4 FPS idi; rapordaki JSON son koşudur.

[Son görsel QA](phase-4c-visual-qa.md#son-görsel-rötuş): 23 yeni ekran ve
14 önceki ekran korunur. İki dilin altı genişliği ile olay, küre, statik,
WebGL yokluğu, boş durum, seçili ilişki ve kamera ekranları doğrudan incelendi.

API semantiği, server-side oturum/yetki ve sensör scope'u; tarihsel çevrimdışı
etiketler; kaynak SHA-256 kimlikleri ve kalıcı olay üyeliği korunmuştur.
Mevcut kaynak/laboratuvar veritabanı yeniden oluşturulmadı. Bu turda güvenlik
ayarları veya CSP değiştirilmedi; yeni konum, saldırı rotası, önem veya olay
kanıtı üretilmedi. Geçici görsel hesaplar temizlendi. Push, deploy ve Phase 5 yok.

Sınırlar: sahne etiketleri yardımcı ve sınırlıdır; tüm yüklü uç/ilişki
kimlikleri listelerde bulunur. Yerleşim soyuttur ve kamera değişince etiket
görünürlüğü değişebilir. Tüm API bağlamı ve gözlemler aynı atomik snapshot
olarak garanti edilmez. Safari/Firefox, fiziksel telefon ve tam ekran okuyucu
oturumu denenmedi. Kullanıcı görsel kabulü henüz verilmiş sayılmaz.

Son diff için yerel secret değerleri ve anahtar örüntüleri tarandı; rapor
bağlantıları ve whitespace kontrolü yapıldı. İlgili kamera/denetim ilişkileri
değiştiği için Graphify bir kez güncellendi: **4.856 düğüm, 15.985 kenar,
170 topluluk**. Bu belge ve kaynaklar tek yerel Phase 4C commit'iyle teslim
edilir; kesin commit kimliği ve commit sonrası Git durumu son kullanıcı
raporunda verilir.

**PHASE 4C READY FOR FINAL VISUAL ACCEPTANCE**

## İlk teknik teslimin kayıtları

Aşağıdaki bölümler görsel rötuştan önceki teknik teslimi ve ilk ölçümleri
korur. Güncel görseller, test kapsamı ve performans yukarıdaki son turdadır.

Korumalı `/orbital` çalışma alanı tamamlandı. Ağ topolojisi, olay incelemesi
ve illüstratif küre modları mevcut SOC kabuğuna bağlandı. Olay detayından
ilgili olayın yörünge görünümüne geçilebilir. TR/EN, protokol, sensör, sinyal
önemi ve UTC zaman filtreleri; sınırlı kanıt sayfaları; uç/ilişki seçimi;
sinyal, olay, istihbarat ve kaynak gözlem bağlantıları sunulur.

## Verinin anlamı ve sınırlar

[ADR-011](../adr/ADR-011-orbital-visualization.md) fizibilite ve mimari kararı
kaydeder. Veritabanında doğrulanmış coğrafi koordinat yoktur. Bu nedenle ana
görünüm deterministik, soyut ağ topolojisidir. Küre yalnızca illüstratiftir;
üzerine IP, konum pini veya saldırı rotası yerleştirilmez. Harici GeoIP
servisi, konum izni veya uzak görsel kaynağı kullanılmaz.

Uç kimliği çalışma + köken + IP ile sınırlıdır; ayrı kayıtlardaki aynı IP
birleştirilmez. İlişkiler yön, protokol ve portlarla gruplanan motor
gözlemleridir. Benzersiz oturum, saldırı sayısı veya saldırı olasılığı olarak
sunulmaz. Renk, gözleme bağlı mevcut sinyal önemini gösterir. Olay ilişkisi
kalıcı IncidentSignal → DetectionSignal.event_ids zincirinden, istihbarat
ise IntelMatch.observation_id üzerinden kurulur. ML yeni risk veya ilişki
üretmez. Mevcut olay risk puanı sezgisel olarak etiketlenir.

Yeni salt okunur `/api/v1/visualization/observations` endpoint'i mevcut
oturum, yerel erişim ve sensör görünürlüğünü uygular. Sinyal ve olaylar bütün
nesne görünürlüğüne tabidir. Saklı ve bulunmayan olay aynı 404 davranışını
verir. Sayfa başına en fazla 500 gözlem; 256 sinyal, 512 olay-sinyal bağı ve
512 istihbarat eşleşmesi döner. Bağlam kesilirse `context_limited` bildirilir.
Sahne en fazla 96 uç / 160 ilişki gösterir; dışarıda kalan gözlem sayısı
arayüzde açıklanır. Bunlar toplam ağ sayıları değildir.

## Render, erişim ve laboratuvar

Three.js `0.187.0` doğrudan ve istemci tarafında dinamik yüklenir. Kamera
döndürme, kaydırma, yakınlaştırma, sıfırlama ve tam ekran kontrolleri vardır.
Sahne talep üzerine çizilir, gizli sekmede durur; azaltılmış harekette damping
kapanır. DPR telefonda 1, büyük ekranda en fazla 1,5'tir. WebGL yokluğu veya
context kaybında statik SVG ve semantik uç/ilişki listeleri kullanılabilir.
Yeniden deneme render'ı kurar. Geometri, materyal, kontrol, gözlemci,
dinleyici ve frame kaynakları sahne değişiminde/çıkışta temizlenir.

[Laboratuvar manifesti](phase-4c-lab-manifest.json): ayrı
`agnobet_orbital_lab_test` veritabanında 2.191 sentetik gözlem, 33 sinyal ve
4 olaylık önceki laboratuvarın salt okunur kaynağından alınmış snapshot'ı.
Kaynak hesaplar, oturumlar, notlar ve güvenlik denetim kayıtları kopyalanmaz.
Bu oturumda snapshot yeniden oluşturulmadı; mevcut izole kaynak doğrulandı.
Görsel denetim hesabı geçici oluşturuldu ve iş bitiminde kaldırıldı.

Docker başlangıçta kapalıydı. Açıldıktan sonra 6379'un başka projenin Redis'i
tarafından kullanıldığı görüldü. O projeye müdahale edilmeden AğNöbet Redis'i
6380 loopback portunda, testler ayrı Redis index 4 ile çalıştırıldı.
Kalıcı `.env` dosyaları değiştirilmedi. İlk bağlantı hataları son koşularda
tekrarlanmadı.

## Çalıştırılan doğrulamalar

| Kontrol | Sonuç |
|---|---|
| Web TypeScript kontrolü | Geçti |
| Web ESLint | Geçti |
| Web Vitest | 32 dosya, 529 test geçti |
| Üretim Next.js derlemesi | Geçti; `/orbital` korumalı dinamik route |
| Değişen Python kaynaklarında Ruff | Geçti |
| Yeni API ve test dosyasında mypy | Geçti |
| Yeni görselleştirme API testleri | 10/10 geçti |
| Olay, telemetri erişimi ve tespit API regresyonu | 47/47 geçti |
| Orbital Chrome E2E | 16/16 geçti; 36,6 saniye |
| Görsel/performance denetimi | 14 PNG; 0 sayfa hatası, 0 CSP ihlali |

Tarayıcı testleri TR/EN × 375, 768, 1024, 1440, 1600, 1920 piksel matrisini;
yetkisiz erişimi; gerçek API → graf sayıları tutarlılığını; fare/klavye
seçimini; kaynak gözlem çekmecesini; olay üyeliğini; boş/hatalı yanıtları;
WebGL yokluğunu; context kaybı/yeniden denemeyi; tam ekranı ve kaynak
temizliğini kapsar. Yatay sayfa taşması matris boyunca sıfırdır.

İlk E2E koşusunda context kaybı testi veri yüklemesi sürerken geçici boş
sahneyi kapatıyordu. Test, veri ve ilk kanıt çizimi hazır olmasını bekleyecek
şekilde düzeltildi. Ardından 16 testin tamamı tek koşuda geçti; ürün hata
işleme veya güvenlik sınırları bu sebeple değiştirilmedi.

## Ölçülen performans ve görseller

[Ham ölçüm](phase-4c-performance.json): Chrome 157.0.8103.52,
RTX 4050 Laptop GPU, 1600×1000, DPR 1. İlk hazır olma 640 ms; 1,5 saniye
boşta 7 ms ana iş parçacığı ve **0 ek çizim**. Yaklaşık iki saniyelik kamera
etkileşiminde 119 sahne çizimi, tarayıcı frame ritmi 60,3 FPS, p95 17,4 ms.
JS heap 13,08 MiB; 8 draw call, 8 geometri, 0 texture. Statik geçiş 53 ms,
WebGL bulunmayan sayfanın hazır olması 314 ms. Kayıtlı tüm disposal
örneklerinde kalan geometri ve texture sayısı sıfırdır. Bu değerler bu
makinenin kısa örneklemidir; tüm cihazlar için performans garantisi değildir.

İlk kanıt sayfası 500 gözlem, 12 sinyal, 2 olay ve 240 eşleşme döndürdü.
Graf 35 uç ve 160 ilişki gösterdi; sahne sınırı nedeniyle dışarıda kalan
148 gözlem açıkça bildirildi. Sonraki kanıt sayfası mevcuttur.

14 ekran görüntüsü ve inceleme kapsamı
[görsel QA raporunda](phase-4c-visual-qa.md) kayıtlıdır. Masaüstü/telefon,
olay, küre ve statik ekranlar görsel olarak incelendi. Yoğun topolojide
yakın IP etiketleri kesişebilir; tam kimlik, kanıt ve seçim semantik
listelerde korunur. Fiziksel telefon, Safari/Firefox ve tam ekran okuyucu
oturumu denenmedi. Tüm monorepo testleri veya bütün eski E2E dosyaları
yeniden çalıştırılmış gibi bir iddia yoktur.

İlk teknik çalışma ve raporlama bu aşamada tamamlandı. Kullanıcının görsel
tasarımı kabul ettiği iddia edilmedi; o aşamada commit yapılmamıştı.

Son kontrol: rapor bağlantıları geçerli, `git diff --check` temiz; değişen
metinlerde yerel secret değerleriyle tarama 0 eşleşme verdi. `graphify update .`
başarıyla tamamlandı: 4.855 düğüm, 15.983 kenar, 157 topluluk. Güncelleme AST
tabanlıdır; görsel veya doküman semantiği çıkarıldığı iddia edilmez.
