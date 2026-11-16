# Phase 4B — Görsel QA

Tarih: 2026-11-16. Baseline: `f16b00a`. Next.js production build ve gerçek
Chrome. İlk teslim: `agnobet_test`, Redis DB 1; son gösterim:
`agnobet_demo4b_final_test`, Redis DB 2. Onaylanan görsel yön korunmuştur.

## Son rötuş görsel kanıtları

Son görüntüler `phase-4b-screens/final/` altındadır; önceki `before/` ve
`after/` dosyaları tarihsel kanıt olarak korunur. Test koşumlarının görüntüleri
artık git-ignored `apps/web/test-results/soc-screens/` alanına gider;
ürün gösterimi E2E koşumunun değişken envanterinden üretilmez.
Toplam **38 final PNG** vardır.

Yeni ve ayrı laboratuvarın tüm envanteri iki yerel sensördür. Hesap adı
**Laboratuvar Analisti**, rolü **ANALYST**. Yetkiye göre yönetim aksiyonlarının
görünmemesi normaldir; API'nin döndürdüğü gerçek kayıtlar UI filtresiyle
saklanmaz. E2E artıkları temizlenerek elde edilmiş bir görünüm değildir.
Seed kapsamı ve dışlanan tablolar [manifestte](phase-4b-lab-manifest.json)
yer alır. Kaynak ve geliştirme DB'sinde silme yapılmadı.

| Son kanıt | Görüntü |
|---|---|
| Masaüstü genel bakış | [1600 px](phase-4b-screens/final/tr-1600-overview.png) |
| Mobil genel bakış ve modül etiketi | [375 px](phase-4b-screens/final/tr-375-overview.png), [768 px](phase-4b-screens/final/tr-768-overview.png) |
| İngilizce genel bakış | [375 px](phase-4b-screens/final/en-375-overview.png), [768 px](phase-4b-screens/final/en-768-overview.png), [1600 px](phase-4b-screens/final/en-1600-overview.png) |
| Mobil menü ve analist kimliği | [375 px](phase-4b-screens/final/tr-375-navigation.png) |
| Telemetri | [1600 px](phase-4b-screens/final/tr-1600-telemetry.png), [kayıtlar](phase-4b-screens/final/tr-1600-telemetry-records.png) |
| Olay yönetimi | [liste](phase-4b-screens/final/tr-1600-incidents.png), [analist çalışma alanı](phase-4b-screens/final/tr-1600-investigation-workspace.png) |
| Tespit ayrıntısı | [375 px](phase-4b-screens/final/tr-375-signal-detail.png), [768 px](phase-4b-screens/final/tr-768-signal-detail.png), [1600 px](phase-4b-screens/final/tr-1600-signal-detail.png) |
| ML değerlendirmesi | [metrikler](phase-4b-screens/final/tr-1600-model-metrics.png), [karışıklık matrisi](phase-4b-screens/final/tr-1600-model-confusion.png) |
| Sensör envanteri | [1600 px](phase-4b-screens/final/tr-1600-sensors.png), [375 px](phase-4b-screens/final/tr-375-sensors.png) |
| Reduced motion | [1600 px](phase-4b-screens/final/tr-1600-overview-reduced-motion.png) |

375 px genel bakış, tespit penceresi; 1600 px sensör envanteri ve ML
metrikleri ayrıca görüntü dosyaları açılarak incelendi. Mobil modül adı,
yerelleştirilmiş koşul/ölçüm değerleri, kalıcı kapatma kontrolü, iki sensörlü
envanter ve opak üst çubuk doğrulandı. Sayfa kayarken önceki bölümün bir
kısmının çubuğa yaklaşması normaldir; çubuğun arkasından görünmesi giderildi.
Altı genişlikte anchor hedeflerinin üst kenarı ≥64 px ölçüldü.

### Son doğrulamalar

| Kontrol | Sonuç |
|---|---|
| TypeScript | PASS |
| ESLint, sıfır uyarı | PASS |
| Vitest | **31 dosya, 524/524 geçti** |
| Production build | PASS |
| Tam Playwright, Chrome 157, 4 worker | **135/135 geçti, 2,7 dakika** |
| Son CLI/config güvenlik düzenlemesi sonrası hedefli Playwright | **SOC 18/18 geçti, 1,0 dakika**; tüm responsive/klavye/scroll kontrolleri dahil |
| Kaynak izolasyonu birim testleri | **8/8 geçti**; eksik/dev DB, yanlış DB adı, eksik/dev/yanlış Redis indeksi reddi |
| CLI izolasyonu | Açık test bağlantısı kabul edildi; örtük bağlantı reddedildi; bağlantı bilgileri stdout'a yazılmaz |
| Mobil ve responsive | TR/EN × 375/768/1024/1440/1600/1920 px × 9 modül; tek nav, taşma 0, görünür üst çubuk kontrolleri ≥44 px |
| Klavye / modal | 375×480 px TR/EN; Enter ile kanıt kimliklerini açma, görünür kapatma, Escape, odak dönüşü; mobil menü focus trap/inert |
| Kaydırma / reduced motion | Telemetri, model metrikleri/matrisi, sensör ayrıntısı tüm genişliklerde; opak çubuk; modal animasyonu reduced-motion altında bastırılır |
| Güvenlik | Auth/RBAC/403, CSRF, logout/expiry, CSP nonce ve inline-script engelleme, stored-XSS ve kapsam regresyonları tam 135 içinde geçti |
| Python tooling | Dört değişen betikte Ruff lint/format PASS; runtime backend veya motor değişikliği yok, pahalı motor/ML testleri yeniden koşulmadı |
| Veri izolasyonu sonrası kontrol | `agnobet` kullanıcı/sensör/gözlem/çalışma/audit sayı ve içerik özetleri değişmedi; test DB'sindeki mevcut 25 sensör aynı; demo hesapları kaldırıldı |
| Performans örneği | 5 saniye: 125 ms main thread, 0 layout, 58,21 MiB heap, 0 page error; saha/Lighthouse sonucu değildir |

İlk polish tarayıcı koşumu 125/135 geçti. Yeni dokunma hedefi kontrolü
tablet dil düğmelerindeki 36 px kuralını yakaladı; CSS önceliği düzeltildi.
Masaüstünde gizli hamburgerin ölçülmesi test hatasıydı; kontrol artık görünür
kontrollerin tamamını ölçer. Eski assertion'lar korunur. Son tam koşum
135/135'tir. Türkçe ondalık beklentisi doğru `0,76` olarak doğrulanır;
sayı kaynaktan değiştirilmez.

### Kalan sınırlar

Fiziksel telefon, Safari/Firefox, 200% zoom ve tam ekran okuyucu oturumu
bu teslimin kapsamı dışındadır. 359 px altında modül kimliği çubuk altındaki
H1'e bırakılır. 9–11 px teknik etiketler ve uzun kanıt listesindeki dikey
kaydırma korunmuştur. API'nin listeleme/erişilemeyen kanıt sınırları açıkça
gösterilir; istemci tarafındaki ek 50 satır kesimi kaldırılmıştır.
Kaynak sensör adları (`Local … offline`), serbest metin açıklamalarındaki
sayılar, model `status_reason` metni ve teknik kimlikler aynen korunur;
veritabanı metinlerine otomatik çeviri uygulanmaz. Landing'in önceki statik
ürün önizlemeleri korunur. ML araştırma aşamasındadır; canlı yakalama,
otomatik engelleme veya Phase 4C uygulanmadı.
Zorla kesilen bir test koşumu geçici kaynak bırakabilir; kurtarma yalnızca
DB'ye bağlı state ve kesin creator ID'leriyle yapılmalıdır. Ad öneki tek
başına silme yetkisi veya sahiplik kanıtı sayılmaz.

PHASE 4B READY FOR FINAL ACCEPTANCE

## Önceki teslimin tarihsel QA kaydı

## Referans ve önce envanteri

https://www.dark-moon.org/ gerçek Chrome'da açıldı; hero ve kaydırılmış
sahne incelendi. Büyük editoryal başlıklar, siyah zemin, ince kurallar,
mavi ışık ve ölçülü kontroller uygulama ölçeğine uyarlandı. 3D/VR sahneleri
operasyon ekranlarına taşınmadı; dış site varlıkları kopyalanmadı veya commit
edilmedi. Referansın yavaş açılan animasyonu beklenerek yeniden incelendi.

`phase-4b-screens/before/`: 375 ve 1600 px'de Telemetri, Tespitler, Olaylar,
Olay ayrıntısı, İstihbarat, ML, Sensörler, Kullanıcılar, Denetim kaydı ve
mobil menü. Genel Bakış baseline'da yoktu. 1600 px hata ölçümü: ML etiketi
40 px/iki satır; çıkış düğmesi 54 px. Eski kabuğun yatay modül dizisi gerçek
veri ile kaydedildi.

## Önce / sonra

| Ekran | Önce | Sonra / kanıt dosyası |
|---|---|---|
| Gezinme | Uzun etiketler satıra bölünüyor | Sol panel ve kompakt üst çubuk: `after/tr-1600-overview.png` |
| Mobil menü | Başlık altında açılan modül listesi | Tek panel, modal odak ve inert arka plan: `after/tr-375-navigation.png` |
| Genel Bakış | Rota yok | Gerçek API özetleri: `{tr,en}-{375,768,1024,1440,1600,1920}-overview.png` |
| Telemetri | Büyük kaynak/run blokları kayıtları aşağı itiyor | Kompakt özet ve işleme disclosure: `tr-1600-telemetry.png`, kayıtlar: `tr-1600-telemetry-records.png` |
| Çekmece | Siyah panel, uzun hash/id satırları | Aynı kanıt, ortak yüzey ve kopyalama: `tr-{375,1600}-telemetry-drawer.png` |
| Tespitler | Birbirinden kopuk başlık ve kontrol dili | Ortak önem ve yoğunluk: `{tr,en}-{375,1600}-detections.png`; geniş açıklama: `tr-{375,1600}-signal-detail.png` |
| Olay listesi | Uzun son değişiklikler listesinden sonra filtreler | Disclosure ve öncelikli liste: `{tr,en}-{375,1600}-incidents.png` |
| İnceleme | Genel sayfa içinde iki sütun | Duyarlı çalışma alanı: `tr-{375,1600}-incident-detail.png`, `investigation-workspace.png`, `investigation-timeline.png` |
| İstihbarat | Eski kabuk ve kartlar | Ortak KPI ve sekmeler: `{tr,en}-{375,1600}-intelligence.png` |
| ML | Eski kabuk | Araştırma durumu korunmuş kartlar: `{tr,en}-{375,1600}-ml.png`, `tr-{375,1600}-ml-registry.png`, `model-metrics.png`, `model-confusion.png` |
| Sensör / ADMIN | Eski genel başlık/tablo | Yeni kabuk ve içerik genişliğine bağlı kayıtlar: `{tr,en}-{375,1600}-{sensors,admin-users,admin-audit}.png`, `tr-{375,1600}-sensor-detail.png` |

Dosyalar `docs/reports/phase-4b-screens/after/` altındadır. Test senaryoları
ve `scripts/phase4b_visual_audit.cjs` görselleri yeniden üretebilir; geçici
kimlik bilgisi dosyası git-ignored alanda tutulur. Ekranlarda görülen E2E
kimlikleri yalnızca test hesaplarının görünen adlarıdır; parolalar, cookie
ve CSRF değerleri kaydedilmez.

## Kontroller ve düzeltmeler

| Konu | Kanıt |
|---|---|
| 375 / 768 / 1024 / 1440 / 1600 / 1920, TR ve EN | `e2e/soc.spec.ts`: dokuz modül, body overflow 0, tek nav, masaüstü etiketleri tek satır ve scrollWidth ile kırpılma kontrolü |
| Aktif modül / yetki | Prefix eşleşmesi; ANALYST yönetim bağlantılarını görmez; mevcut backend 403 testleri korunur |
| Mobil odak | Shift+Tab ve Tab döngüsü, Escape, odak geri dönüşü, arka plan inertness ve scroll lock |
| Tablo düzeni | Sidebar sonrası kullanılabilir konteyner ≤800 px: hücre etiketli kayıt kartı; daha geniş: sütun başlıkları. Eski iki viewport testi bu yeni kontratı ve etiketleri doğrulayacak şekilde güçlendirildi |
| Loading görüntüsü | İlk capture erken tetikleniyordu. Son capture skeleton/data-state yüklenmesi ve gerçek backend sağlık cevabını bekler |
| Zaman damgası | Kompakt telemetri özetinde UTC'nin son harfi ayrı satıra düşüyordu; alanın word-break davranışı düzeltildi |
| İşlem paneli | Masaüstü sticky panel ekran yüksekliğiyle sınırlı ve kendi içinde kaydırılabilir; dar alanlarda tek sütuna döner |
| Modal | Portallar üst katmanda; arka plan inert, scroll kilitli. Mevcut focus trap, Escape ve odak geri dönüşü korunur |
| CSP | Mevcut güvenlik testleri + yeni modül matrisi; yeni origin, unsafe script veya inline script izni eklenmedi |
| Reduced motion | Global kural kısa giriş geçişlerini de bastırır; `tr-1600-overview-reduced-motion.png` |

İlk tam koşu 130/132; iki hata eski tablo breakpoint varsayımıydı. Sonraki
koşu 128/132; trace'te health ve event-detail istemci iptalleri gözlendi.
Devam oturumundaki son tam koşu temiz sunucu başlangıcıyla dört worker
üzerinden **132/132 geçti (3,1 dakika)**; uygulama güvenlik/timeout ayarları
korundu. TypeScript, sıfır uyarılı ESLint, 524 Vitest testi ve production
build de yeniden geçti. Önceki iki tespit sayfası yükleme hatası bu koşuda
tekrarlanmadı. Bu sonuç backend motor testlerinin yeniden koşulduğu anlamına gelmez.

## Görsel değerlendirme sınırları

Devam oturumunda önceki masaüstü telemetri ekranı ile yeni 1600 px genel
bakış; 375 px telemetri, mobil menü, kanıt çekmecesi ve sinyal açıklaması;
1600 px olay çalışma alanı ve model karışıklık matrisi görsel olarak incelendi.
Gezinme etiketlerinde önceki satır kırılması giderilmiş; incelenen mobil
panellerde metinler okunabilir ve içerik genişlik içinde kalmıştır. Diğer
modül/boyut kombinasyonları otomatik matrisle doğrulanmıştır.

Ek görsel denetim betiği başarıyla tamamlandı. Beş saniyelik yerel boşta
ölçüm: 24 ms main thread, 0 layout, 42,67 MiB JS heap ve 0 page error.
Son tekrar: **35 ms main thread, 0 layout, 45,84 MiB heap, 0 page error**.
Son ek tam Playwright koşusu: **132/132 geçti, iki worker, 3,0 dakika**;
`.last-run.json` passed ve başarısız test listesi boş. 19 önce / 66 sonra PNG
bulunur. Ham sonuç: [performans kaydı](phase-4b-performance.json). Bu ölçüm bir
Lighthouse veya saha performansı sonucu değildir.

Test başarısı tasarım kabulü değildir. Chrome headless viewport emülasyonu
fiziksel cihaz veya Safari/Firefox testi sayılmaz. Küçük 9–11 px mono teknik
etiketlerin yoğunluğu ve uzun inceleme ekranlarındaki dikey kaydırma kullanıcı
değerlendirmesine açıktır. Landing önizleme görselleri eski kabuğu gösterir;
kabul edilmiş public sayfanın varlıkları bu fazda değiştirilmedi. Grafikler
gerçek yanıtların dağılımlarıdır; canlı tehdit akışı veya üretim ML algılaması
iddiası yoktur.
