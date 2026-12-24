# LIVE-02 · Telemetri güvenilirliği

## Önceki gözlemin yorumu

[İlk deneme](LIVE_01R2_ATTEMPT_01.json) 12:02:30.213 UTC'de başladı. İlk örnek ve iki SSE istemcisi `starting` gördü. Durdurma isteği 12:02:30.301, kapanış 12:02:30.308 UTC. Kaydedilen neden `observer_treated_starting_as_terminal`, ürün sonucu `user_stopped`. [Oturum raporu](LIVE_01R2_CAPTURE_REPORT.md) geçici gözlem betiğinin erken durdurduğunu doğruluyor. Yakalama işçisi PCAP başlığını okuyana kadar başlangıç aşaması normaldir. İlk betik silindiği için yeniden yürütülmedi. Sıfır paket ağın sessiz olduğunu göstermez.

İkinci deneme *(yerel arşivde)* ayrı onayla 30,1 saniyede 7.379 paket ve 5.803.820 bayt işledi. Aynı oturumun 41 HTTP okumasında 23 farklı kalite zamanı vardı. Yinelenen okumalar yeni kalite ölçümü sayılmaz. Her iki SSE istemcisinin son sayacı 7.379 oldu. Bu sonuç INTEG-02'ye aittir. LIVE-02 fiziksel olarak denenmedi.

## Zaman ekseni

Önceki grafik *(görsel yerel arşivde)* 00:31 gösterirken sensör *(görsel yerel arşivde)* 15:05 gösteriyordu. İşleme grubu `int(time.monotonic())` ile açılıyordu. Arayüz bu saniyeyi 1.000 ile çarpıp Unix milisaniyesi gibi yorumluyordu. Birim dönüşümü tek başına saatlerin başlangıç noktalarını eşitlemez.

| Alan | Anlam ve uygulama |
|---|---|
| `series[].t` | İşleme saatiyle saniyelik grup. Sıra, göreli mesafe ve boşluk için kullanılır. |
| `series[].measuredAt` | Gruptaki ilk işlenmiş paketin PCAP zaman damgası. Mikro/nanosaniye çözünürlüğünden Unix saniyesine, sonra UTC ISO 8601 metnine çevrilir. Tarayıcı yerel saati gösterir. |
| `offset` | Eski sunucuda ölçüm zamanı yoksa oturum başlangıcına göre saniye. O da yoksa çizgi gösterilir. |
| `quality.sample.measuredAt` | Kalite sağlayıcısının ölçüm zamanı. Paket zamanı değildir. |
| `lastDataAt` | IDS sağlayıcısının son paket zamanı. Eksikse bilinmiyor. |
| `generatedAt` | Yanıtın üretim zamanı. Ölçüm yaşını denetler, eksen üretmez. |

HTTP ve SSE aynı runtime-v2 projeksiyonunu kullanır. V1 alanları korunur. Önceki 120 saniyedeki tamamlanmış gruplar çizilir. Aynı grup ikinci kez gelirse son değeri kullanılır. Eksik saniyeye sıfır eklenmez, çizgi kesilir. Hız ve güvenlik sınırları monoton saatte kalır. Paketler gecikmeli gelebilir. Etiket, işleme grubunun kesin duvar saati sınırı değildir. Sistem saati geri alınırsa etiket gerileyebilir. Sayaç sırası gerçek işleme sırasını korur.

İstemci aynı V2 oturumunda gerileyen paket ve ölçüm sayaçlarını, eski oturumları ve kapanmış oturumu canlandıracak yanıtları mevcut görünüm varken reddeder. Bağlantı kesilince görünüm temizlenir. Yeniden bağlantıda tam görüntü alınır. Teslim sıra numarası olmadığından arada kaç örnek kaybolduğu bilinmez. Beş saniyeden eski ölçüm taşıyan aktif yanıtta grafik ve hız göstergeleri gizlenir. Tamamen sessiz SSE için mevcut 6,5 saniyelik bağlantı zaman aşımı ayrıdır.

## Kalite ve görünüm doğrulaması

Sağlayıcı hata sayısı, örnek durumu, kapsam, son veri zamanı, son aralıktaki sıfırlamalar, ölçüm sürekliliği ve dedektör doğruluğu ayrı sunulur. Sıfırlama, belirsiz kapsam, bayat ölçüm veya beş saniyeden uzun ölçüm aralığı süreklilik iddiasını engeller. [Kayıp yetenekleri](PACKET_LOSS_CAPABILITY_REPORT.md) ayrıca değerlendirilir.

Playwright ile gerçek pakette önce boşta oturum ve SSE kontrol edildi. Ardından yalnız tarayıcı testinde SSE yerine sorgulama kullanıldı. LIVE-01R2'nin maskeli 29 grup değeri ve 27. saniye boşluğu korundu. Eski kayıt ilk paket zamanlarını içermediği için test saatleri UTC başlangıç ve ofsetten türetildi. Bu dönüşüm yalnız test girdisindedir. İzole lab görünümüne TEST / OFFLINE etiketi eklendi. Ekranlardaki çalışma durumu ve yardımcı alanlar gerçek yakalama veya lab kanıtı değildir.

| Chromium görünümü | Komuta Merkezi | Canlı Trafik | Sağlık |
|---|---|---|---|
| 1440 × 960 | Grafik *(görsel yerel arşivde)* | Seriler *(görsel yerel arşivde)* | Panel *(görsel yerel arşivde)* |
| 820 × 1050 | Grafik *(görsel yerel arşivde)* | Seriler *(görsel yerel arşivde)* | Panel *(görsel yerel arşivde)* |
| 390 × 844 | Grafik *(görsel yerel arşivde)* | Seriler *(görsel yerel arşivde)* | Panel *(görsel yerel arşivde)* |

Ölçülen yerleşim *(görsel yerel arşivde)* altı görünümde yatay sayfa taşması, hedef alanlarda taşma veya çakışan saat etiketi göstermedi. Europe/Istanbul için 15:05:13, 15:05:25 ve 15:05:42 okundu. İngilizce ve UTC birim testinde kontrol edildi. Fiziksel telefon, tablet ve kullanıcı görsel kabulü açık.
