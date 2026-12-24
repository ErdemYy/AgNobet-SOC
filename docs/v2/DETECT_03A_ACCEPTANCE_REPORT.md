# DETECT-03A Kabul Raporu · Yalnız Normal Trafik

22 Aralık 2026 · Dal `integration/v2` · Başlangıç HEAD `28085da` · Veri kaynağı `lab_live` (TEST / LAB)

**Sonuç: PASS.** Yeni Windows adayı, izole loopback üzerinde iki oturumda üç normal koşuyu beklendiği gibi yürüttü: ikisi tamamlandı, biri Durdur düğmesiyle iptal edildi. Alarm oluşmadı.

Bu test dedektörlerin kapasite yalıtımını yük altında **doğrulamaz**; normal trafik böyle bir baskı oluşturmaz. Tespit başarısı da ölçülmedi. Kayıtlar DETECT-02B örneklemine girmez. Sonuç üretim onayı değildir.

[Ölçümler](DETECT_03A_RUNTIME_METRICS.json) · [Motor manifesti](DETECT_03A_ENGINE_MANIFEST.json) · [Kalan riskler](DETECT_03A_REMAINING_RISKS.md) · [Arayüz planı](DETECT_03A_UI_INTEGRATION_PLAN.md)

## Ön kontroller

| Kontrol | Sonuç |
|---|---|
| Dal, HEAD, temiz çalışma dizini | ✓ |
| Paket SHA-256 ve manifest (3.487 dosya) | ✓ `9fd93653…0e81a6` |
| Kararlı boş RAM (sınır 6 GiB) | ✓ Oturumlardan önce 7,02 ve 7,03 GiB |
| Boş disk (sınır 10 GiB) | ✓ 22,5 GiB |
| Npcap AdminOnly, loopback yalıtımı | ✓ |
| Yetki ayrımı | ✓ Yalnız ürünün yakalama süreci yükseltilmiş; web sunucusu, test sürücüsü ve tarayıcı orta düzeyde |
| Fiziksel yakalama kapalı, otomatik başlatma yok | ✓ |
| `final-2` mührü, arşiv bütçesi, port çakışması | ✓ |

## Koşular

| Oturum | Koşu | Durum | Web / DNS / aktarım | Paket | Alarm |
|---|---|---|---|---|---|
| A | 1 | `completed` | 20 / 10 / 200.000 bayt | 284 | 0 |
| B | 1 | `completed` | 20 / 10 / 200.000 bayt | 284 | 0 |
| B | 2 | `cancelled` (Durdur düğmesi) | 7 / 4 / 0 bayt | 94 | 0 |

Başlatılan koşu sayısı 3, onaylanan üst sınır 3.

**Durdurma:** İstek sunucuya 13:50:17.396 UTC'de ulaştı, trafik 137 ms sonra bitti. `startedAfterStop` boş, dosya aktarımı başlamadı. Yakalama sayacı koşu bittikten 6 sn sonra da 94'tü ve kuyruk boştu.

## Doğrulananlar

| Konu | Gözlem |
|---|---|
| Yakalama yaşam döngüsü | Her koşuda başlatılıyor → çalışıyor → durdu. 107 yakalama örneğinin tamamı loopback |
| Dedektör sayaçları | Sekiz dedektörün sayaçları gerçek uygulamada REST üzerinden geldi; kapasite kaybı 0 |
| Kapasite kullanımı | En çok 42 durum kaydı (bütçe 120.000); koşu sonunda 0 |
| Çekimserlik | Dört gerekçe sayacı da 0, gölge gözlem 0 |
| Oturumlar arası temizlik | B oturumu boş sayaçlarla başladı; B'nin ikinci koşusunda sayaçlar yeniden sıfırdan başladı |
| Kayıt bütünlüğü | Referans ve arşiv zincirleri geçerli; altı kaydın hepsi mühürlü `final-2` özetini taşıyor |
| Araştırma okuyucusu | 2 kabul, 1 ret (`run_cancelled`). Yanlış özetle 0 kabul, 3 ret |
| Örneklemden ayrılık | `NOT_EVALUABLE`; değerlendirilen birim 0, 180 sıra yeri boş |
| REST ve SSE | Paket sayısı iki kanalda da koşu boyunca arttı ve aynı son değere ulaştı |
| Kapanış | İki oturumda da 204 ve çıkış kodu 0; kalan süreç yok |
| Korunanlar | Önceki paketler, üç eski kabul profili ve ProfessionalLive bayt düzeyinde aynı; güvenlik duvarı kural sayısı 574, AdminOnly açık |
| Ham PCAP | Profilde yok |

## Kaynak kullanımı

| | Oturum A | Oturum B |
|---|---|---|
| Bellek, ortanca / tepe | 173 / 305 MiB | 159 / 311 MiB |
| CPU, ortanca / tepe (tek çekirdeğin yüzdesi) | %3 / %108 | %3 / %151 |
| En düşük boş RAM | 6,45 GiB | 6,43 GiB |
| Disk | 0,9 MiB | 2,2 MiB |

Değerler ürünün süreç ağacına aittir; bilgisayarda 16 mantıksal işlemci var. Bellek, önceki normal trafik kabulündeki düzeyde (ortanca 175, tepe yaklaşık 300 MiB).

## Doğrulanamayanlar

- **Yük altında kapasite yalıtımı.** Yalnız çevrimdışı testlerle doğrulandı.
- **Alarm gerekçesi ve kanıt yeterliliği kararları.** Hiç sinyal oluşmadığı için bu kod yolu gerçek uygulamada çalışmadı. Yalnız sayaçların var ve sıfır olduğu görüldü.
- **Süren işlemin ortasında durdurma.** Durdurma anında süren işlem yoktu (`NOT_OBSERVED`). Bu durum daha önce A2'de gözlenmişti, bu paketle gözlenmedi.
- **Paket kaybı.** Çekirdek ve arayüz kaybı bu kurulumda ölçülemiyor.
- **Fiziksel ağ.** Denenmedi.

## Beklenmeyen veya dikkat isteyen durumlar

1. **`udp_icmp_flood` pencerelerinin tamamı "düşük kaliteli" sayıldı** (3/3, 2/2, 1/1). Kapasite kaybı 0. Motor ilk 30 saniyede konuşma geçmişini yetersiz sayar ve koşular bundan kısa sürüyor. Davranış beklenen; ancak API nedeni dedektör satırında vermiyor.
2. **Komuta Merkezi "Akış kullanılamıyor; saniyede bir yoklanıyor" gösterdi.** Oturum başına akış sınırı 2. Test, `/live` sayfasına ek olarak kendi izleme akışını açtığı için üçüncü bağlantıya yer kalmadı. Yedek yoklama çalıştı ve veri güncellendi. Bir kullanıcı üç sekme açtığında da aynısı olur.
3. **Yakalama sürerken "0/3 sensör aktif" görünüyor.** Sayı kayıtlı Suricata/Zeek sensörlerini anlatıyor, canlı yakalamayı değil. Yanıltıcı olabilir.
4. **Kapanıştan sonra "Açık olay 0" ve "Bu aralıkta sinyal yok" yazıları kaldı.** Aynı ekranda diğer alanlar "Bağlantı hatası" diyor. Son bilinen değer güncelmiş gibi görünüyor.
5. **Sensör sağlığı "Kısmi".** Paket kaybı ölçülemediği için beklenen durum.

Ürün kodu değişmediği için 2–4 düzeltilmedi; [arayüz planına](DETECT_03A_UI_INTEGRATION_PLAN.md) eklendi.

## Görsel kanıtlar

| Görüntü | Oturum |
|---|---|
| Komuta Merkezi *(görsel yerel arşivde)* | A, koşu sürerken |
| Sensör sağlığı *(görsel yerel arşivde)* | A |
| Canlı trafik *(görsel yerel arşivde)* | A |
| Laboratuvar, normal trafik *(görsel yerel arşivde)* | A |
| Durdur'a basıldı *(görsel yerel arşivde)* | B |
| Durdurulan koşu *(görsel yerel arşivde)* | B |
| Kapanış sonrası *(görsel yerel arşivde)* | B |

Uç noktalar uygulamanın maskeli etiketleriyle görünüyor; tek açık adres laboratuvar aralığı `127.77.0.0/24`. Canlı trafik görüntüsünün alt bölümü, gerçek ağın özetini içerdiği için kesildi. Diğer kesintiler yalnız boş alandır. Kapanış sonrası görüntüde uygulamaya ulaşılamadığı için laboratuvar etiketi yok; kökeni bu tablodadır.
