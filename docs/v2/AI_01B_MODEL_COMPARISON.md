# AI-01B · Model Karşılaştırması

22 Aralık 2026. Bütün modeller aynı 78.266 pencerede, AI-01A eşikleriyle. Yalnız sayım; oran yok ([neden](AI_01B_EXTERNAL_VALIDATION_REPORT.md)).

## Aday sayıları

Zararlı pencerede aday = etiketle uyuşan. Normal pencerede aday = yanlış alarm adayı.

| | Pencere | İstatistiksel | Isolation Forest | Random Forest | LightGBM | Paket hızı |
|---|---|---|---|---|---|---|
| Hide and Seek, zararlı | 38.761 | 0 | 0 | 36.452 | 37.121 | 0 |
| Muhstik, zararlı | 12.788 | 0 | 0 | 6.532 | 6.231 | 0 |
| Hakai, zararlı | 5.697 | 0 | 0 | 0 | 309 | 0 |
| Torii, zararlı | 8.367 | 7.671 | 0 | 1 | 4 | 0 |
| Mirai, zararlı | 4.025 | 10 | 6 | 745 | 419 | 9 |
| **Hue, normal** | 3.777 | 0 | 0 | 1 | 1 | 0 |
| **Echo, normal** | 881 | 4 | 0 | 38 | **151** | 4 |
| Karışık | 2.686 | 162 | 1 | 1.275 | 1.394 | 7 |
| Zararlı işaretsiz | 1.284 | 0 | 0 | 0 | 3 | 0 |
| **Toplam aday** | 78.266 | 7.847 | 7 | 45.044 | 45.633 | 20 |
| Çekimser | | 0 | 0 | 0 | 0 | 0 |

Eksik özellik değerleri bütün modellerde aynıdır ([denetim](AI_01B_DATASET_AUDIT.md)). İstatistiksel model eksikleri atlar, ağaçlar kendi eksik değer yolunu kullanır.

## Maliyet

| | İstatistiksel | Isolation Forest | Random Forest | LightGBM |
|---|---|---|---|---|
| Tek pencere | 0,007 ms | 13 ms | 14 ms | 0,37 ms |
| Toplu, pencere başına | 7 µs | 8 µs | 6 µs | 8 µs |
| Tepe RAM (bütün veriyle) | 276 MiB | 399 MiB | 399 MiB | 394 MiB |

RAM'in yaklaşık 275 MiB'ı bellekteki pencerelerdir.

## V1 kurallarıyla yan yana

V1 aynı kayıtlarda çevrimdışı çalıştırıldı. V1 sütunu, bir V1 sinyalinin zaman aralığına düşen pencereleri sayar. Bir sinyal çok sayıda pencereyi kapsayabilir; bu yüzden **iki sütun aynı ölçü değildir**.

| Zararlı pencere | V1 kapsıyor | Hangi V1 kuralı | Yalnız Random Forest | Yalnız LightGBM |
|---|---|---|---|---|
| Hide and Seek (38.761) | 3.893 | periyodik bağlantı, oturum açma hızı | **32.709** | **33.509** |
| Muhstik (12.788) | 12.774 | çoğunlukla periyodik bağlantı | 4 | 4 |
| Hakai (5.697) | 5.674 | periyodik bağlantı | 0 | 0 |
| Torii (8.367) | 0 | – | 1 | 4 |
| Mirai (4.025) | 269 | periyodik bağlantı, tek kaynaklı sel, dışa aktarım | 732 | 409 |

Torii'de istatistiksel model 7.671 pencereyi tek başına işaretledi; gerekçesi zayıf ([genelleme](AI_01B_GENERALIZATION_REPORT.md)).

**V1 için iki bulgu** (kod ve eşik değiştirilmedi):

1. Hue'da 3 periyodik bağlantı sinyali 2.586 normal pencereyi kapsadı. V1'in belgelenmiş yanlış alarm riski budur.
2. Yatay taramada V1 durum sınırına ulaştı: 193.430 ve 60.094 kapasite olayı. `portscan_behavior` Hide and Seek'te hiç sinyal vermedi, Muhstik'te 34 verdi.

## Değerlendirme

Etiketler ve iki normal cihaz, bir modeli üstün ilan etmeye yetmez.

| Aile | Araştırma önerisi |
|---|---|
| Random Forest | Sürsün: taramada V1'e ek bilgi veriyor, normal cihazlarda 39 aday |
| LightGBM | Sürsün: benzer sinyal, tek pencerede hızlı; eşiği başka ağa taşınmadı |
| İstatistiksel | Yalnız referans olarak kalsın |
| Isolation Forest | Bu hâliyle bırakılsın; iki veri setinde de zayıf |

AI-01A önerisi Random Forest'ı yalnız karşılaştırma için tutuyordu. Bu sonuçla iki ağaç modeli eşit adaydır.
