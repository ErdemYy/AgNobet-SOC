# AI-02A Yatay Tarama Karşılaştırması

22 Aralık 2026. Kanıt: `docs/evidence/ai-02a/comparison.json`. Adaylar **doğrulanmış tespit değildir**. Precision, recall, F1, PR-AUC ve ROC-AUC üretilmedi (metrik kapısı NOT_MET).

## Karşılaştırılanlar

**Yayılım kuralı** (yeni, araştırma): Cihaz son 10 dakikada 86'dan fazla farklı adrese bağlanmayı denediyse ve son 1 dakikadaki denemelerin en çok %20'si yanıt aldıysa aday. 86 sınırı 2018 normal pencerelerinden, önceden yazılan yolla hesaplandı. Gereken ölçüm yoksa kural çekimser kalır.

Diğerleri: V1, AI-01A'nın Random Forest ve LightGBM modelleri, paket hızı. Hepsinin eşiği aynı kaldı.

## Tarama olarak etiketli 49.774 pencere

| | Hide and Seek (38.761) | Muhstik (11.010) | Mirai (3) | Toplam |
|---|---|---|---|---|
| Yayılım kuralı | 37.603 | 5.338 | 0 | **42.941** |
| LightGBM | 37.121 | 4.781 | 3 | 41.905 |
| Random Forest | 36.452 | 4.794 | 3 | 41.249 |
| V1, bütün kurallar | 3.893 | 10.997 | 3 | 14.893 |
| V1, yalnız tarama kuralı | 0 | 0 | 0 | 0 |
| Paket hızı | 0 | 0 | 3 | 3 |

- V1'in Muhstik kapsamı taramayı değil, aynı anda süren **düzenli bağlantıları** görmesinden geliyor. V1 tarama sinyallerinin 34'ü "Attack" etiketli pencerelerde.
- Mirai'deki 3 pencere saniyeler süren yoğun bir patlama; 10 dakikalık kural bunu göremez, V1 görüyor.

## Kim neyi tek başına buluyor? (tarama)

| Karşılaştırma | Ortak | Yalnız ilki | Yalnız ikincisi |
|---|---|---|---|
| Random Forest – yayılım kuralı | 39.914 | 1.335 | 3.027 |
| LightGBM – yayılım kuralı | 40.606 | 1.299 | 2.335 |
| Random Forest – V1 | 8.537 | 32.712 | 6.356 |
| LightGBM – V1 | 8.393 | 33.512 | 6.500 |
| Yayılım kuralı – V1 | 8.686 | 34.255 | 6.207 |

## Pencere değil olay

Ardışık pencereler (arada en çok 60 saniye) tek bölüm sayıldı. Hide and Seek taramasının tamamı **tek bir cihazın tek bir uzun davranışı**; 38.761 bağımsız saldırı değil.

| İlk adaya kadar geçen süre | Hide and Seek | Muhstik |
|---|---|---|
| Random Forest | 0 sn | 940 sn |
| Yayılım kuralı | 10 sn | 1.020 sn |
| V1 | 8.840 sn | 0 sn |

Süreler o kaydın ilk tarama penceresinden sayılıyor.

## Normal kayıtlardaki adaylar

| | Hue (3.777) | Echo (881) |
|---|---|---|
| Yayılım kuralı | 0 | 0 |
| Random Forest | 1 | 38 |
| LightGBM | 1 | 151 |
| Paket hızı | 0 | 4 |
| V1 | 2.586 (3 sinyal) | 0 |

2018'in 5.988 normal penceresinde kural 0 aday üretti; bunların bir bölümü sınırı belirlemek için kullanıldı. Yalnız iki IoT cihazı var, bu yüzden yanlış alarm oranı **belirlenemedi**.

## Sınır ne kadar önemli?

İlk sonuçtan sonra eklendi, seçim için kullanılmadı.

| Sınır | Hide and Seek | Muhstik | 2018 normal | Hue + Echo |
|---|---|---|---|---|
| 20 | 37.604 | 5.570 | 51 | 0 |
| 40 | 37.604 | 5.497 | 12 | 0 |
| **86** | 37.603 | 5.338 | 0 | 0 |
| 150 | 37.593 | 5.101 | 0 | 0 |
| 300 | 18.415 | 4.607 | 0 | 0 |

Sonuç 20–150 arasında kararlı.

## Kapasite, maliyet, açıklanabilirlik

- **Kapasite yüzünden değerlendirilemeyen pencere:** kural ve modellerde 0. V1'de port tarama penceresi Hide and Seek'te 40.286'nın 39.568'i, Muhstik'te 12.826'nın 6.057'si bozuk sayıldı ([neden](V1_DETECTION_RELIABILITY_REVIEW.md)).
- **Maliyet:** Kural iki sayı karşılaştırıyor. Modeller toplu puanlamada pencere başına 6–8 µs; tek pencerede Random Forest 14 ms, LightGBM 0,4 ms.
- **Açıklama:** Kural tek cümleyle anlatılıyor. Ağaç modellerinin adaylarında en sık öne çıkan özellik de bağlantı denemesi sayısı (`tcp_attempts_out`); yani büyük ölçüde aynı şeye bakıyorlar.

## Sınırlar

Kuralın biçimi, AI-01B'de bu kayıtlar incelendikten sonra seçildi. Karşılaştırma kurala bu yönden avantaj sağlar. Bağımsız doğrulama, hiç açılmamış kayıtlarda bir kez yapılmalı. Yoğun ama meşru yayılım (ağ tarayıcısı, eşler arası yazılım) bu kayıtlarda yok.
