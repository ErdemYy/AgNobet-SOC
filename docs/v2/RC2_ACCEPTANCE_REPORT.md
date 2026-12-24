# RC2 Kabul Raporu · Yalnız Normal Trafik

23 Aralık 2026 · `integration/v2` · Başlangıç HEAD `b00a347` · Veri kaynağı `lab_live` (TEST / LAB)

**Teknik kabul: PASS, bir düzeltmeyle.** `2.0.0-rc.2` izole loopback'te üç normal koşuyu yürüttü: ikisi tamamlandı, biri arayüzden iptal edildi. Alarm oluşmadı. Dört RC2 düzeltmesinden üçü gerçek koşuda doğrulandı. Dördüncüsü **kısmen**: telefonda Durdur hep erişilebilir, ama sayfa RC2 raporunda yazdığı kadar kısalmadı.

Bu sonuç üretim onayı değildir. Tespit başarısı ölçülmedi; kayıtlar DETECT-02B örneklemine girmez. Görsel kabul kullanıcınındır.

[Ölçümler](RC2_RUNTIME_METRICS.json) · [Performans](RC2_PERFORMANCE_COMPARISON.md) · [LIVE-03 kartı](LIVE_03_ACCEPTANCE_CARD.md)

## Ön kontroller

| Kontrol | Sonuç |
|---|---|
| Dal, HEAD, temiz çalışma dizini | ✓ |
| Paket `6f7188c6…910d7f`; arşiv ve açılmış klasör 3.491 / 3.491 | ✓ |
| Boş RAM (sınır 6 GiB) | ✓ İki oturumdan önce de 7,39 GiB, Docker kapalı |
| Boş disk (sınır 10 GiB) | ✓ 29,3 GiB |
| Npcap AdminOnly, loopback yalıtımı | ✓ |
| Yetki ayrımı | ✓ Web sunucusu, test sürücüsü ve tarayıcı standart düzeyde |
| AğNöbet'in kendi Python'u, `final-2` mührü | ✓ |
| Fiziksel izleme, otomatik başlatma, ağ yetkisi | ✓ Kapalı / yok |

Gözlem aracı önce kurgulanmış veriyle, yakalama ve koşu olmadan denendi.

## Koşular

| Oturum | Sonuç | Paket | Ortalama | Alarm |
|---|---|---|---|---|
| A | Tamamlandı | 287 | 12,8 paket/sn | 0 |
| B | Tamamlandı | 283 | 12,6 paket/sn | 0 |
| B | Arayüzden iptal | 102 | 9,5 paket/sn | 0 |

- İki uygulama oturumu ayrı kimlik taşıyor; ikisi de çıkış kodu 0 ile kapandı.
- Referans ve arşiv zincirleri sağlam. Okuyucu 2 kaydı kabul etti, iptali `run_cancelled` olarak ayırdı. Yanlış özetle 0 kayıt kabul edildi.
- Bütün yakalamalar loopback'teydi. Ham PCAP dosyası yok.

## RC2 düzeltmeleri

| Konu | Sonuç | Kanıt |
|---|---|---|
| İki sayfanın dedektör eşliği | **Doğrulandı** | En uzun uyuşmazlık 38 ms; ikisi birlikte 46,6 sn izlendi |
| Güncelleme gecikmesi | **Doğrulandı** | Okuma 2 saniyede bir, en uzun aralık 2,4 sn; ekrana en çok 104 ms'de yansıdı |
| Beacon doluluğu | **Doğrulandı** | 1 / 4.096 ve 2 / 4.096 için "<%0,1" |
| Sabit Durdur düğmesi | **Doğrulandı** | 360, 390 ve 820 genişlikte, üç kaydırma konumunda erişilebilir |
| Telefonda sayfa uzunluğu | **Kısmen** | Aşağıda, bulgu 1 |
| Durduruluyor / Durduruldu | **Doğrulandı** | Metin 5 ms'de değişti; "Durduruldu" 2,2 sn sonra, sunucu durumu gelince |
| Tekrarlanan durdurma | **Doğrulandı** | Üç basış, 1 istek |
| Üreticinin durması | **Doğrulandı** | 179 ms; sonrasında yeni işlem başlamadı, 6 sn sonra paket sayısı aynı |
| HTTP ve SSE | **Doğrulandı** | Sekme başına en çok 1 akış; sınır dolunca 0,5 sn'de HTTP'ye geçti, 15 sn'de SSE'ye döndü |
| Oturumlar arasında sayaçlar | **Doğrulandı** | Üç koşu da sıfırdan başladı |
| Grafik ve topoloji | **Doğrulandı** | 4 grafik ve 3 topoloji denetimi API ile eşleşti; 8 dedektör satırında uyuşmazlık 0 |

## Bulgular

Kritik değil; [iş listesine](RC2_BACKLOG.md) eklendi, yeni paket hazırlanmadı.

1. **Telefonda sayfa test sürerken hâlâ uzun (B9).** 390 genişlikte 6.615–6.761 px, 360'ta 6.982 px, 820'de 6.886 px ölçüldü. RC2 raporundaki 4.376 px bu koşulda geçerli değil. Neden: testi başlatmak için Senaryolar bölümünü açmak gerekiyor ve kullanıcının açtığı bölüm açık kalıyor. RC2'nin çevrimdışı denemesi bu adımı atlamıştı.
2. **Durdurmadan sonra 0,3 saniyelik eski metin (B10).** Laboratuvar "Durduruldu" yazarken alt çubuk 270 ms boyunca "İzleme sürüyor" ve etkin bir Durdur gösterdi, sonra "Oturum bitti"ye geçti.

## Doğrulanmadı

- Reddedilen, bağlantısı kopan ve zaman aşımına uğrayan durdurma: gerçek koşuda oluşmadı, yalnız çevrimdışı denendi.
- Durdurmanın süren bir işleme denk gelmesi: **NOT_OBSERVED**.
- UDP/ICMP ısınmasının bitişi: normal koşu 30 saniyeden kısa.
- Dolu beacon tablosu, "Veri bayat", "Ölçülmüyor" ve "Bilinmiyor".
- Gerçek telefon, Firefox, Safari, ekran okuyucu. Telefon ve tablet boyutları masaüstü tarayıcısında taklit edildi.
- Fiziksel ağ, tespit başarısı, çekirdek paket kaybı.

## Görseller

Gerçek laboratuvar oturumundan; adresler maskeli kodlarla görünür.

Toplu inceleme *(görsel yerel arşivde)*

Komuta Merkezi *(görsel yerel arşivde)* · Canlı trafik *(görsel yerel arşivde)* · Topoloji *(görsel yerel arşivde)* · Grafik *(görsel yerel arşivde)* · Dedektörler *(görsel yerel arşivde)* · Sensör *(görsel yerel arşivde)* · Telefon *(görsel yerel arşivde)* · Telefon, tam sayfa *(görsel yerel arşivde)* · Durduruluyor *(görsel yerel arşivde)* · Durduruldu *(görsel yerel arşivde)*

## Korunanlar

Önceki paketler ve profiller 53/53 ve 23/23, ProfessionalLive 39/39 değişmedi. Güvenlik duvarı kural sayısı önce ve sonra 575. `RC2\user-profile` oluşturulmadı. Ürün kodu değişmedi. Üç koşuluk onay kullanıldı.
