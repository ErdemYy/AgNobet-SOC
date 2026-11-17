# Faz 4C — Görsel doğrulama

## Son görsel rötuş

17 Kasım 2026. Mevcut 4C uygulaması üzerinde; aynı izole sentetik laboratuvar
ve üretim web derlemesi. Gerçek headless Chrome 157.0.8103.52 / RTX 4050.
Önceki 14 PNG aşağıda korunur; `polish/` içinde **23 yeni PNG** bulunur.

| Genişlik | Türkçe | İngilizce |
|---|---|---|
| 375 | [Telefon](phase-4c-screens/polish/tr-375-topology.png) | [Telefon](phase-4c-screens/polish/en-375-topology.png) |
| 768 | [Tablet](phase-4c-screens/polish/tr-768-topology.png) | [Tablet](phase-4c-screens/polish/en-768-topology.png) |
| 1024 | [Topoloji](phase-4c-screens/polish/tr-1024-topology.png) | [Topoloji](phase-4c-screens/polish/en-1024-topology.png) |
| 1440 | [Topoloji](phase-4c-screens/polish/tr-1440-topology.png) | [Topoloji](phase-4c-screens/polish/en-1440-topology.png) |
| 1600 | [Topoloji](phase-4c-screens/polish/tr-1600-topology.png) | [Seçili uç](phase-4c-screens/polish/en-1600-topology.png) |
| 1920 | [Topoloji](phase-4c-screens/polish/tr-1920-topology.png) | [Seçili uç](phase-4c-screens/polish/en-1920-topology.png) |

| İnceleme senaryosu | Son ekran |
|---|---|
| Tam sayfa, filtreler ve sahne hiyerarşisi | [1600](phase-4c-screens/polish/tr-1600-overview.png) |
| Açık kamera grupları | [Kontroller](phase-4c-screens/polish/tr-1600-camera-controls.png) |
| Telefonda uç seçimi ve kanıt kısayolu | [375](phase-4c-screens/polish/tr-375-node-selection.png) |
| Seçilen ilişki ve iki ucun öncelikli etiketleri | [İlişki](phase-4c-screens/polish/tr-1600-edge-focus.png) |
| Kaynak kanıt paneli | [Uç](phase-4c-screens/polish/tr-1600-node-evidence.png) |
| Kalıcı olay üyeliği | [Olay](phase-4c-screens/polish/tr-1600-incident.png) |
| Korunan kanıt bağlamı; uç/rota içermeyen küre | [Küre](phase-4c-screens/polish/tr-1600-illustrative-globe.png) |
| Aynı seçim/vurguyla statik SVG | [Statik](phase-4c-screens/polish/tr-1600-static.png) |
| Azaltılmış hareket | [Reduced motion](phase-4c-screens/polish/tr-1600-reduced-motion.png) |
| Boş kapsam | [EN 375](phase-4c-screens/polish/en-375-empty.png) |
| Gerçek WebGL başlatılamama alternatifi | [EN 375](phase-4c-screens/polish/en-375-webgl-unavailable.png) |

TR/EN altı genişliğin tamamı ve özel senaryo ekranları görsel olarak
incelendi. Fiziksel materyal ve kenar aydınlatması gezegene derinlik verir;
masaüstünde daha geniş sahne, daralan kanıt paneliyle dengelidir. En fazla
3/6 görünür etiket ve ekran çakışma kontrolü önceki IP örtüşmesini giderir.
Seçilen uç/ilişki vurgusu tam kanıt listesine erişimi değiştirmez.

Kamera seçenekleri klavyeyle açılabilir ve en az 44 px yüksekliğindedir.
Hover/focus açıklamaları, döndürme/kaydırma grupları, yerel seçici ve kanıta
odak taşıyan kısayol doğrulandı. 148 gözlemlik doğru sınır sayısı sayfalamanın
yanındadır; açıklaması açılır. Küreye geçiş seçimi ve kamera pozunu korur.
Topolojiye/olaya dönüş uygulanan kapsam ve seçimi geri getirir.

Son üretim derlemesi üzerinde 20/20 E2E geçti (40,4 s); olay bağlamını
geri yükleme testi sonradan güçlendirilip 1/1 ayrıca geçti. Matris boyunca
yatay taşma 0; görünür etiketler için çakışma 0. API/RBAC/sensör erişim
testleri 67/67, hedefli birim testleri 30/30. Kamera, seçim, kanıt çekmecesi,
boş/hata, sınır/sayfalama, WebGL yokluğu/kaybı, retry, tam ekran, reduced
motion, klavye ve disposal kapsanır. Ölçüm betiğinde sayfa hatası/CSP ihlali
0/0; [son performans](phase-4c-performance-polish.json).

Ekranların çoğu sahneye kaydırılmış viewport kayıtlarıdır; tam sayfa yalnızca
belirtilen overview dosyasıdır. EN topoloji ekranları korunan seçimi de
gösterir. Statik fallback sabit SVG projeksiyonudur; 3B kamera pozunun birebir
kopyası değildir. Fiziksel telefon, Safari/Firefox ve tam ekran okuyucu
oturumu denenmedi. Görsel kullanıcı kabulü bekleniyor.

## İlk teknik tur

17 Kasım 2026. Gerçek yerel API ve ayrı sentetik laboratuvar veritabanı;
üretim web derlemesi; headless Chrome 157.0.8103.52.

| Senaryo | Görsel |
|---|---|
| TR telefon 375 | [Topoloji](phase-4c-screens/tr-375-topology.png) |
| TR tablet 768 | [Topoloji](phase-4c-screens/tr-768-topology.png) |
| TR 1024 | [Topoloji](phase-4c-screens/tr-1024-topology.png) |
| TR 1440 | [Topoloji](phase-4c-screens/tr-1440-topology.png) |
| TR 1600 | [Topoloji](phase-4c-screens/tr-1600-topology.png) |
| TR 1920 | [Topoloji](phase-4c-screens/tr-1920-topology.png) |
| Seçili uç ve kaynak kanıt | [Detay](phase-4c-screens/tr-1600-node-evidence.png) |
| Kalıcı olay üyeliği | [Olay](phase-4c-screens/tr-1600-incident.png) |
| Konumsuz, rotasız küre | [Küre](phase-4c-screens/tr-1600-illustrative-globe.png) |
| WebGL yerine statik SVG | [Statik](phase-4c-screens/tr-1600-static.png) |
| Azaltılmış hareket | [Reduced motion](phase-4c-screens/tr-1600-reduced-motion.png) |
| EN masaüstü | [Topoloji](phase-4c-screens/en-1600-topology.png) |
| EN telefon | [Topoloji](phase-4c-screens/en-375-topology.png) |
| EN telefon, boş kapsam | [Boş durum](phase-4c-screens/en-375-empty.png) |

Masaüstü ve telefon topolojisi, olay, küre ve statik ekranlar doğrudan
görsel olarak incelendi. Koyu SOC kabuğu, mavi gezegen, önem renkleri,
kanıt paneli ve statik alternatif tutarlıdır. Telefonda kontrol düğmeleri
satıra yayılır; detay alanı sahnenin altına geçer. Otomatik tarayıcı
matrisinde TR/EN altı genişliğin hepsinde yatay taşma sıfırdır.

Yoğun topolojinin yakın IP etiketlerinde örtüşme görülebilir. Bu etiketler
yardımcıdır; uç/ilişki listelerinde tam kimlik ve klavye seçimi bulunur.
Görüntüler sahne ve inceleme alanına kaydırılmış viewport kayıtlarıdır;
tüm sayfanın tek parçada kaydı değildir. Render edilen coğrafi harita veya
gerçek konum iddiası yoktur. Kürede uç ve ilişki sayısı sıfırdır.

Bağlam kaybı, yeniden deneme, tam ekran, reduced motion, route çıkışında
kaynak temizliği, WebGL yokluğu ve API hatası 16 E2E testinde doğrulandı.
Ölçüm betiğinde sayfa hatası ve CSP ihlali sıfırdır. Fiziksel telefon,
Safari/Firefox ve tam ekran okuyucu oturumu denenmedi. Görsel kullanıcı
kabulü bekleniyor.
