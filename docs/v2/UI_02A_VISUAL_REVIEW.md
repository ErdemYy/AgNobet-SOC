# UI-02A Görsel İnceleme

22 Aralık 2026. Kaynak: gerçek lab koşusunun görüntüleri *(görsel yerel arşivde)*; mobil ve kalabalık topoloji için çevrimdışı durumlar *(görsel yerel arşivde)*. Kod değişmedi. Karar kullanıcınındır.

## İyi çalışanlar

- Durum renkleri tutarlı; lab oturumu her ekranda belli.
- Dedektör tablosu hizalı ve okunuyor, ayrıntı satır açılınca geliyor.
- Bilinmeyen değerler sıfır görünmüyor.
- İki boyutta da yatay taşma yok.

## Bulgular

Önem: **Y** yanlış anlaşılabilir · **O** işi zorlaştırır · **D** görünüm

| # | Önem | Bulgu | Görüntü |
|---|---|---|---|
| G1 | Y | Komuta Merkezi grafiği "Son 120 sn" diyor ama eksen yalnız geçen süreyi gösteriyor (5 saniye tüm genişliğe yayılıyor). Canlı trafik sayfası 120 saniyeyi sabit gösteriyor; aynı veri iki farklı biçimde görünüyor | `01`, `04` |
| G2 | O | Grafiğin saat etiketleri 1920 genişlikte panelin alt sınırını aşıyor | `03` |
| G3 | O | Merkez cihazın adı kesiliyor. Kalabalık topolojide bütün adlar "IPv4 peer ·…" oluyor, cihazlar ayırt edilemiyor | `02`; çevrimdışı `01` |
| G4 | O | Yerel cihaz, özel ağ cihazı ve loopback aynı simgeyi kullanıyor | `02` |
| G5 | Y | Düğümdeki yeşil nokta "sağlıklı" gibi okunuyor; oysa yalnız adres sınıfının yanında duran bir süs | `02` |
| G6 | O | Bağlantı çizgileri trafik miktarından bağımsız, hepsi aynı kalınlıkta | `02` |
| G7 | O | İzleme kapalıyken topoloji ve grafik panelleri ekranın büyük bölümünü boş tutuyor. Biten oturumun özeti Komuta Merkezi'nde görünmüyor | `11` |
| G8 | O | Bağlantı kesilince aynı durum üst bildirimde, dedektör satırında, iki boş panelde ve iki "Tekrar dene" kutusunda yineleniyor | `13` |
| G9 | Y | "Ortak kapasite" ile satırdaki "Tutulan kayıt" arasındaki ilişki belli değil. Dedektörün kendi sınırı görünmüyor; beacon ayrı bir sınır kullanıyor | `05` |
| G10 | D | AI analizi kartı çoğu zaman yalnız neyin kapalı olduğunu anlatıyor | `01` |
| G11 | Y | Aynı kaynak için "İzole lab", "Sanal lab" ve "Canlı lab" kullanılıyor. Son olaylarda lab oturumu "Canlı oturum başladı" diye geçiyor | `01`, `05` |
| G12 | Y | Alarm paneli lab koşusu sürerken "Canlı" sekmesinde açılıyor; sayılar fiziksel kaynağa, "Yakalıyor" bilgisi lab'a ait | `05` |
| G13 | O | Kaynak → hedef tablosunun paket sütunu 1920 genişlikte kesiliyor | `04` |
| G14 | D | Alt bilgide "Sürüm 1.6.0" yazıyor; ürün 2.0 olarak geliştiriliyor | `11` |
| G15 | D | Türkçe arayüzde "PHYSICAL · BLOCKED", "OFFLINE REPLAY" gibi İngilizce etiketler kalmış | `07`, `05` |
| G16 | O | Canlı trafik sayfası uzun; dedektör sağlığı, alarm ve laboratuvar için çok kaydırmak gerekiyor | `04`, `05` |
| G17 | O | Telefonda ilk ekranı göstergeler dolduruyor; topoloji ve tehditler aşağıda kalıyor | çevrimdışı `01` 390 |

G1 ve G2 UI-02A öncesinden kalmadır. Bu görevde hiçbiri düzeltilmedi.
