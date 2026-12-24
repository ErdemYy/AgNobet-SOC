# UI-02A Kabul Raporu · Yalnız Normal Trafik

22 Aralık 2026 · `integration/v2` · Başlangıç HEAD `1494643` · Veri kaynağı `lab_live` (TEST / LAB)

**Sonuç: PASS.** UI-02A paketi izole loopback'te üç normal koşuyu beklendiği gibi yürüttü: ikisi tamamlandı, biri Durdur düğmesiyle iptal edildi. Alarm oluşmadı. Yeni arayüzün gösterdiği değerler API ile eşleşti.

Sonuç üretim onayı veya görsel kabul değildir. Tespit başarısı ölçülmedi; kayıtlar DETECT-02B örneklemine girmez.

[Ölçümler](UI_02A_RUNTIME_METRICS.json) · [Görsel inceleme](UI_02A_VISUAL_REVIEW.md) · [UI-02B planı](UI_02B_DESIGN_PLAN.md) · [LIVE-03 hazırlığı](LIVE_03_READINESS.md) · Görüntüler *(görsel yerel arşivde)*

## Ön kontroller

| Kontrol | Sonuç |
|---|---|
| Dal, HEAD, temiz çalışma dizini | ✓ |
| Paket `84dbf553…2328c27c`, manifest (3.489 dosya) | ✓ |
| Boş RAM (sınır 6 GiB) | ✓ Oturumlardan önce 6,20 ve 6,16 GiB. İlk bakışta 5,0 GiB'dı; kendiliğinden yükselene kadar beklendi, hiçbir uygulama kapatılmadı |
| Boş disk (sınır 10 GiB) | ✓ 18,2 GiB |
| Npcap AdminOnly, loopback yalıtımı | ✓ |
| Yetki ayrımı | ✓ Web sunucusu, test sürücüsü ve tarayıcı orta düzeyde |
| Arşiv bütçesi, `final-2`, fiziksel yakalama kapalı | ✓ |

Gözlem kodu önce kurgulanmış veriyle, yakalama yapmadan iki kez denendi. Bu denemeler koşu sayısına girmez.

## Koşular

| Oturum | Koşu | Durum | Web / DNS / aktarım | Paket | Alarm |
|---|---|---|---|---|---|
| A | 1 | `completed` | 20 / 10 / 200.000 bayt | 282 | 0 |
| B | 1 | `completed` | 20 / 10 / 200.000 bayt | 281 | 0 |
| B | 2 | `cancelled` | 7 / 4 / 0 bayt | 95 | 0 |

**Durdurma:** İstek 15:03:42.620 UTC'de ulaştı, trafik 215 ms sonra bitti. `startedAfterStop` boş, dosya aktarımı başlamadı. Paket sayısı altı saniye sonra da 95'ti.

## Arayüz doğrulaması

| Konu | Sonuç | Gözlem |
|---|---|---|
| Komuta Merkezi değerleri | ✓ | Trafik, cihaz sayısı ve grafiğin son değeri canlı akışla aynı; üç okumada da eşleşti |
| Trafik grafiği | ✓ veri, ✗ yerleşim | Değer doğru. "Son 120 sn" yazarken yalnız geçen süreyi gösteriyor; saat etiketleri 1920 genişlikte panelin dışına taşıyor |
| Ağ topolojisi | ✓ veri, ✗ yerleşim | İki uç ve aralarındaki bağlantı doğru. Merkez cihazın adı kesiliyor |
| Sekiz dedektör ve API eşliği | ✓ | Altı okumada 48 satır, 0 uyuşmazlık |
| UDP/ICMP ısınması | ✓ kısmen | "Isınıyor", süre ve neden doğru. Isınmanın tamamlanması görülmedi |
| Ölçülmeyen / oluşmamış / bilinmeyen | ✓ | "Ölçülmüyor", "—" ve "Bilinmiyor" ayrı |
| Windows yakalama ve kayıtlı sensör | ✓ | Yakalama "Çalışıyor" iken Suricata/Zeek "0/3 aktif" ayrı satırda |
| Oturum başında sıfırlama | ✓ | Üç koşu da 0 paket ve 0 pencereyle başladı; B'nin ikinci koşusu öncekinin sayaçlarını taşımadı |
| Yakalama bitince | ✓ | Tablo "son oturumun kaydı" diyor; canlı değerler "İzleme kapalı" |
| Uygulama kapanınca | ✓ | Beş gösterge, kayıtlı sensör ve dedektör tablosu "Bilinmiyor" |
| Sekme başına tek SSE | ✓ | Beş sayfada en çok 1 açık akış |
| HTTP yedeği | ✓ | Üçüncü sekmenin akışı reddedildi; 0,6 sn içinde HTTP'ye geçti. Grafik 5 noktadan 9 noktaya ilerledi |
| Akışa dönüş | ✓ | Bir sekme kapanınca 15,1 sn sonra SSE geri geldi. Bu an koşunun bitişinden sonraya denk geldi |
| Köken | ✓ kaynak, alarm yok | Yakalama kaynağı bütün koşularda `lab_live` |
| Durdurmadan sonra yeni işlem | ✓ | Yok |

## Kayıt bütünlüğü

- Referans ve arşiv zincirleri geçerli; altı kaydın hepsi mühürlü `final-2` özetini taşıyor.
- Araştırma okuyucusu 2 kaydı kabul etti, 1 kaydı `run_cancelled` ile reddetti. Yanlış özetle 0 kabul.
- Mühürlü değerlendirme `NOT_EVALUABLE`; değerlendirilen birim 0, 180 sıra yeri boş.
- İki oturum da 204 ve çıkış kodu 0 ile kapandı; kalan süreç yok, ham PCAP yok.
- Önceki paketler, profiller ve ProfessionalLive aynı (92/92). Güvenlik duvarı kural sayısı koşulardan önce ve sonra 580.

## Kaynak kullanımı

| | Oturum A | Oturum B |
|---|---|---|
| Bellek, ortanca / tepe | 181 / 308 MiB | 161 / 307 MiB |
| CPU, ortanca / tepe (tek çekirdek yüzdesi) | %6 / %136 | %6 / %141 |
| En düşük boş RAM | 5,58 GiB | 5,52 GiB |
| Disk | 0,2 MiB | 3,0 MiB |

6 GiB sınırı başlatma koşuludur. Koşu sırasında ürün ve test tarayıcısı çalışırken boş RAM bunun altına indi; 2,2 GiB'lık acil durdurma sınırına yaklaşmadı.

## Doğrulanamayanlar

- **Isınmanın tamamlanması.** Trafik en çok 19,3 saniye gözlendi, 30 saniye gerekiyor. Süre uzatılmadı.
- **Alarmın `lab_live` kökeni.** Alarm oluşmadığı için alarm satırında görülmedi.
- **Süren işlem ortasında durdurma.** O anda süren işlem yoktu (`NOT_OBSERVED`); daha önce A2'de gözlenmişti.
- **Kapasite kaybı görünümü.** Gerçek yakalamada oluşmadı; yalnız çevrimdışı doğrulandı.
- **Koşu sürerken SSE'ye dönüş.** Dönüş, koşu bittikten sonra gerçekleşti.
- **Fiziksel ağ, tablet ve telefon.** Denenmedi.
