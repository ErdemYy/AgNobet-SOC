# AI-03 · Canlı Gölge Analiz Yolu

23 Aralık 2026. Yol ürün koduna bağlandı ve **kapalı gelir**. V1'in yanında, ayrı süreçte, 10 saniyelik pencereleri değerlendirir. Alarm, olay, önem, bildirim veya işlem üretemez.

## Kanıt düzeyleri

| Düzey | Durum |
|---|---|
| Koda bağlandı | Evet |
| Sahte modelle sınandı | Evet, 35 kalıcı test ve tarayıcı zinciri |
| Gerçek yerel modelle çevrimdışı çıkarım | Evet, **ürün dışından verilen** elenmiş AI-02B tablolarıyla: 5 kayıt, 13.663 pencere, hepsi doğrudan hesapla aynı |
| İzinli normal laboratuvar | NOT_DONE; koşular başlamadı ([neden](RC3_ACCEPTANCE_REPORT.md)). Gölge zaten laboratuvar oturumlarını almaz |
| Fiziksel ağ | NOT_DONE |
| Operasyonel etkinleştirme | BLOCKED |

## Akış

```text
yakalama iş parçacığı → oturuma özel maskeli başlık alanları → sınırlı kuyruk (20.000)
  → ayrı süreç (384 MiB sınırı): özellikler → yayılım kuralı [+ sabitlenmiş model yok]
  → bellekte ayrı sonuç listesi (son 360 pencere) → GET /api/v1/ml/shadow → AI Analisti
```

- Ham paket, içerik, IP, MAC, ad veya kalıcı cihaz kimliği kuyruğa girmez. Adresler oturum anahtarıyla maskelenir; anahtar diske yazılmaz.
- Yakalama hiç beklemez. Kuyruk dolarsa yalnız gölge gözlemi düşer, sayılır ve o andaki pencere çekimser kalır.
- İşçi 7 saniye yanıt vermezse kapatılır; V1 ve durdurma sürer.
- Anahtarı yalnız yönetici, onay kutusuyla açar. Yönetici çıkış yapınca, oturumu bitince veya ürün yeniden başlayınca kapanır. Açma ve kapama denetim kaydına yazılır.
- Laboratuvar ölçüm oturumları ve sanal laboratuvar saldırıları gölgeye verilmez; DETECT-02B ölçümü etkilenmesin diye.
- Ürün hiçbir model sabitlemez. Panel bunu "onaylı aday yok" diye gösterir. Yayılım kuralının puanı yoktur; yüzde gösterilmez.

Ana sistemde (FastAPI) aynı uç `supported: false` döner; orada yerel yakalama yoktur.

## Sınanan olumsuz durumlar

Bozuk, büyük, tanınmayan veya şeması uymayan model · eksik özellik · yavaş, donan ve çöken işçi · kuyruk taşması · saat sıçraması · yarım pencere · eski oturumun geç sonucu · kopan bağlantı · analistin anahtarı açma denemesi (403) · CSRF'siz istek. Gölge kapalı, açık, çökmüş ve taşmışken V1 sonuçları aynıdır.

## Performans (çevrimdışı)

60.000 paket, bellekten, **hız sınırı olmadan**, üç tekrar, ısınma ayrı. Bu bir yük denemesidir, canlı kapasite değildir. Ayrıntı: [shadow-speed.json](../evidence/master-ai03/shadow-speed.json).

| Kayıt | V1, paket/sn | Gölge açıkken | Yavaşlama | V1 sinyali aynı, kayıpsız | Gölgenin düşürdüğü |
|---|---|---|---|---|---|
| LOIC UDP | 21.938 | 19.914 | %10 | Evet | 0 |
| HOIC | 23.404 | 20.889 | %12 | Evet | 0 |
| Hide and Seek | 17.412 | 14.582 | **%19** | Evet | 0 |
| Muhstik | 17.541 | 15.911 | %10 | Evet | 0 |
| Mirai | 20.265 | 19.254 | %5 | Evet | **30.272** |
| Amazon Echo | 24.396 | 22.188 | %10 | Evet | 0 |
| Sakin sunucu | 23.197 | 20.414 | %14 | Evet | **14.912** |
| Kurgu, çok akış | 20.344 | 17.633 | %15 | Evet | 0 |

- **V1'e etkisi sıfır değildir:** paket başına 2–11 µs CPU. Tam hızda V1 yavaşlar ama paket kaybetmez, kararı değişmez.
- En uzun duraklama (256 paketlik parça): kapalıyken 113 ms, açıkken 100 ms; ikisi de V1'in kendi işinden.
- İşçinin tepe belleği: kuralla 13–25 MiB, dolu akış tablosunda 118 MiB; gerçek modellerle 46 MiB.
- Pencere kararı: kuralla p99 0,02 ms; üç değerlendiriciyle p50 0,2–0,3 ms, p99 0,3–0,4 ms.
- API p50 3,3 ms, p95 4,1–4,9 ms (40 istek, yerel, iki koşu). Pencere kapandıktan sonra sonuç 0,2–0,3 saniyede hazır; arayüz 5 saniyede bir sorduğu için **5–6 saniyeye kadar** gecikebilir (ölçülen en çok 5,4).
- Çözme ve özellik hızı önceki [ölçümden](../evidence/ai-02a/benchmark.json) alınmalıdır; çıkarıcı kodu değişmedi.

**Tam paket ile 128 bayt eşliği:** 9 kayıtta 31.688 pencerenin hepsinde, hem 37 özellikli hem yeni şemada değerler ve eksiklik nedenleri aynı ([shadow-parity.json](../evidence/master-ai03/shadow-parity.json)).

## Bilinen sınırlar

- Ürün tek onaylı değerlendiriciyle, yayılım kuralıyla çalışır. Kural AI-01B kayıtları görüldükten sonra seçildi; başarısı bağımsız olarak bilinmiyor.
- İlk değerlendirme yaklaşık 13 saniye sonra gelir. Kısa oturumda sonuç oluşmayabilir.
- Sonuçlar bellektedir; ürün kapanınca silinir.
- Kernel ve ağ kartı kaybı gölge tarafından ölçülemez.

Görüntüler *(görsel yerel arşivde)* · [Eğitim](AI_02B_TRAINING_REPORT.md)
