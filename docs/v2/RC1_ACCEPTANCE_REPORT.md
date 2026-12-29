# RC1 Kabul Raporu · Yalnız Normal Trafik

22 Aralık 2026 · `integration/v2` · Başlangıç HEAD `88529c8` · Veri kaynağı `lab_live` (TEST / LAB)

**Teknik kabul: PASS.** 2.0.0-rc.1 paketi izole loopback'te üç normal koşuyu yürüttü: ikisi tamamlandı, biri Durdur düğmesiyle iptal edildi. Alarm oluşmadı. Karşılaştırılan arayüz değerleri API ile eşleşti. Dört küçük arayüz bulgusu açık.

**Görsel kabul: karar kullanıcının.** Bu sonuç üretim onayı değildir. Tespit başarısı ölçülmedi; kayıtlar DETECT-02B örneklemine girmez.

[Ölçümler](RC1_RUNTIME_METRICS.json) · [Görsel inceleme](RC1_VISUAL_REVIEW.md) · [Kalan testler](RC1_REMAINING_TESTS.md) · [LIVE-03](LIVE_03_READINESS.md) · [Kullanıcı rehberi](KULLANICI_BASLANGIC_REHBERI.md)

## Ön kontroller

| Kontrol | Sonuç |
|---|---|
| Dal, HEAD, temiz çalışma dizini | ✓ |
| Paket `bd980fc1…1e0755`; arşiv ve açılmış klasör manifestle 3.492/3.492 | ✓ |
| Boş RAM (sınır 6 GiB) | ✓ Oturumlardan önce 6,99 ve 7,18 GiB |
| Boş disk (sınır 10 GiB) | ✓ 32,4 GiB |
| Npcap AdminOnly, loopback yalıtımı | ✓ |
| Yetki ayrımı | ✓ Web sunucusu, test sürücüsü ve tarayıcı standart düzeyde |
| `final-2` mührü, arşiv bütçesi | ✓ |
| Fiziksel izleme ve otomatik başlatma | ✓ Kapalı |

Gözlem aracı önce kurgulanmış veriyle, yakalama yapmadan bir kez denendi. Bu deneme koşu sayısına girmez.

## Koşular

| Oturum | Koşu | Durum | Web / DNS / aktarım | Paket | Ekrandaki bitiş nedeni |
|---|---|---|---|---:|---|
| A | 1 | `completed` | 20 / 10 / 200.000 bayt | 279 | Başarıyla tamamlandı |
| B | 1 | `completed` | 20 / 10 / 200.000 bayt | 287 | Başarıyla tamamlandı |
| B | 2 | `cancelled` | 7 / 4 / 0 bayt | 94 | Kullanıcı durdurdu |

**Durdurma:** İstek 20:12:01.648 UTC'de ulaştı, trafik üreteci 148 ms sonra bitti. Sonrasında yeni işlem başlamadı; paket sayısı altı saniye sonra da 94'tü.

## Doğrulananlar

| Konu | Gözlem |
|---|---|
| Bitiş nedenleri | Tamamlanma ve kullanıcı iptali iki sayfada da doğru; API kodlarıyla aynı. Ekranda ham kod yok |
| Kaynak ve hedef adları | 40 görüntüde kesilen metin yok (1920, 1440, 820, 390 px) |
| Cihaz kimliği | Canlı sayfanın üç tablosu ve topoloji aynı kodları ve aynı "bu bilgisayar" rolünü gösterdi |
| İlk pencere bekleniyor | Kaydı olan ama penceresi bitmeyen dedektörlerde göründü; kaydı olmayan "İlgili trafik bekleniyor" dedi |
| Beacon ve ortak havuz | `1 / 4.096 · kendi tablosu`; ortak havuz ayrı: `32 / 120.000` |
| Sekiz dedektör | Sekiz okuma, 64 satır, API ile 0 uyuşmazlık |
| Grafik | Dört okumada değerler, oturum başı ve boşluklar API ile aynı; bit/sn iki okumada aynı |
| Topoloji | Üç okumada paket ve pay API ile aynı; adlar anonim |
| Sayaçların sıfırlanması | Her yeni koşu 0 paket, 0 pencere ve 0 kayıtla başladı |
| SSE ve HTTP | Sekme başına en çok 1 akış; üçüncü sekme 959 ms'de HTTP'ye geçti, 15,1 sn sonra akışa döndü |
| Kapanış sonrası | Göstergeler ve dedektör tablosu "Bilinmiyor"; son okuma saati yazıyor |
| Yetkiler | Analist veri okudu; yönetici uçları 403, çalıştırma düğmesi yok |
| Sürüm | Alt bilgi, `/health/ready`, `RELEASE.json`, manifest ve arşiv adı `2.0.0-rc.1` |
| Hata, dış istek | 0 / 0 |

## Doğrulanamayanlar

- **Diğer bitiş nedenleri:** uygulama kapanışı, oturum sonu, kaynak sınırı, yakalama hatası, güvenlik koşulu. Yalnız otomatik testlerde görüldü.
- **UDP/ICMP ısınmasının bitmesi.** En çok 22 saniye trafik vardı, 30 gerekiyor. Süre uzatılmadı.
- **Alarmlı ekranlar, kapasite kaybı, dolu beacon tablosu, farklı bağlantı kalınlıkları.** Bu trafikte oluşmadı.
- **Süren işlemin ortasında durdurma:** `NOT_OBSERVED`. Daha önce A2'de gözlenmişti.
- **Koşu sürerken akışa dönüş.** Dönüş koşu bittikten sonra oldu.
- **Fiziksel ağ, gerçek telefon ve tablet.** Küçük ekranlar masaüstü tarayıcısında taklit edildi.

## Bulgular

Ürün kodu değiştirilmedi.

| # | Bulgu | Önem |
|---|---|---|
| K1 | Komuta Merkezi'ndeki dedektör özeti 10 saniyede bir yenileniyor. Koşunun başında "7 İlgili trafik bekleniyor" yazarken canlı sayfa "İlk pencere bekleniyor" diyordu | Düşük |
| K2 | Beacon doluluğu 1 / 4.096 iken "%0" yazıyor; ortak havuz aynı durumda "<%0,1" diyor | Düşük |
| K3 | Telefonda koşu sürerken senaryo tablosu açılıyor ve sayfa 7.006 piksele uzuyor. Boştaki kısalma bu durumda geçerli değil | Düşük |
| K4 | Durdur'a basıldıktan hemen sonra (150 ms) ekranda hâlâ "Normal test trafiği oluşturuluyor" yazıyor; ara durum metni görülmedi | Düşük |

## Performans

| Ölçüm | UI-02B.1 kabulü | RC1 |
|---|---|---|
| Açılış | Ölçülmemişti | 2,71 ve 2,42 sn |
| RAM, ortalama / tepe | A 185 / 306, B 175 / 305 MiB | A 183 / 317, B 178 / 311 MiB |
| CPU, ortalama / tepe (tek çekirdek) | A %14 / 134, B %14 / 142 | A %20 / 192, B %18 / 146 |
| CPU, yalnız trafik sürerken | %7,0 ve %7,6 | %9,6 ve %10,7 |
| Paket, tamamlanan koşular | 283 ve 279 | 279 ve 287 |
| Ortalama paket/sn | — | 12,4 ve 12,8 |
| Durdurma | 240 ms | 148 ms |
| Kontrollü kapanış | Ölçülmemişti | 0,21 ve 0,28 sn |
| Arayüz gecikmesi | Ölçülmemişti | Ortanca 19, %95 38, en çok 55 ms |
| Profil boyutu | 16 KiB | 17 KiB |

- **CPU daha yüksek.** RC1 gözlemi daha fazla sayfa görüntüsü aldı ve analist oturumu açtı; bu yüzden artışın ne kadarının üründen geldiği ayrılamıyor.
- **Açılış ve kapanış** ayrıca iki pakette, yakalama yapmadan üçer kez ölçüldü. Açılış ortancası UI-02B.1'de 2,36, RC1'de 2,41 sn; kapanış 0,57 ve 0,58 sn. UI-02B.1'in ilk açılışı 11,7 sn sürdü; ilk dosya okumaları olası neden.
- **Arayüz gecikmesi** sunucunun veriyi hazırlamasından ekrana çizilmesine kadardır (98 akış örneği). Saniyede bir yenileme aralığını ve paketin yakalanmasını içermez.
- Oturum sırasında disk alanı sistem genelinde 20–23 MiB oynadı; ürün kayıtları bunun yalnız 17 KiB'ıdır.

## Kayıt bütünlüğü

- Referans ve arşiv zincirleri geçerli; üç koşu da mühürlü `final-2` özetini taşıyor.
- Araştırma okuyucusu iki koşuyu kabul etti, iptal edileni `run_cancelled` ile reddetti. Yanlış özetle kabul 0.
- Mühürlü değerlendirme `NOT_EVALUABLE`; 180 sıranın hiçbiri kullanılmadı.
- İki oturum da 204 ve çıkış kodu 0 ile kapandı. Kalan süreç ve ham PCAP yok; kayıtlarda IP adresi bulunmadı.
- Önceki paket ve kanıtlar 53/53, eski kabul profilleri 23/23, ProfessionalLive 39/39 aynı. `user-profile` oluşturulmadı.
- Güvenlik duvarı kural sayısı görev öncesi ve sonrası 574.
