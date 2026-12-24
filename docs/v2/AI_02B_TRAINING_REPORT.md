# AI-02B · Eğitim Raporu

23 Aralık 2026. **Random Forest ve LightGBM gerçekten eğitildi; ikisi de önceden yazılmış kuralla elendi.** Seçilen model yok. Ürüne model eklenmedi.

| Durum | Değer |
|---|---|
| AI_02B_TRAINING | COMPLETED (geliştirme verisi) |
| Aday | Yok; iki aile de `REJECTED` |
| Ayrılmış kayıtlar | Açılmadı |
| Etkinleştirme | BLOCKED |

[Ön kayıt](AI_02B_PREREGISTRATION.md) ilk eğitimden önce commit'lendi. Sonuçlar: [results.json](../evidence/ai-02b/results.json).

## Sonuç

Sayılar, dışarıda bırakılan kayıtlardaki **pencere** sayılarıdır; her tarama kaydı dört katta sınandığı için dört kez sayılır. Normal veri iki kez sayılır; aşağıda bölüme çevrildi.

| Yöntem | Hide and Seek (155.044) | Muhstik (44.040) | Normal veride bölüm* |
|---|---|---|---|
| Yayılım kuralı | 150.412 | 21.352 | **0** |
| Random Forest | 155.044 | 43.722 | 466,5 |
| LightGBM | 154.330 | 27.422 | 57 |
| İstatistiksel model | 10 | 12.505 | 60 |
| Paket hızı | 8 | 0 | 64 |
| V1 tarama kuralı | 0 | 0 | 0 |
| V1, herhangi bir sinyal | 15.572 | 43.988 | 17 uzun bölüm |

\* 29,6 saatlik normal veri, iki katın ortalaması. Bölüm: aralarında bir dakikadan az boşluk olan işaretli pencereler. Bunlar **doğrulanmış yanlış alarm değildir**; yalnız normal etiketli verideki işaretlerdir.

V1'in sinyali çoğunlukla uzun süreli beacon aralıklarıdır, tarama kararı değildir.

## Neden elendiler

| Kural | Random Forest | LightGBM |
|---|---|---|
| 1. İki kayıtta da kuraldan net fazla bulmalı | Geçti (+4.632, +22.370) | Geçti (+3.918, +6.070) |
| 2. Normalde kuraldan çok işaretlememeli | **Kaldı** (933'e 0) | **Kaldı** (114'e 0) |
| 3. Kazanç tek kayıttan gelmemeli | Geçti | Geçti |
| 4. Karıştırılmış etiketle bulamamalı | Geçti | Geçti |
| 5. Aynı tohum aynı puan | Geçti, fark 0 | Geçti, fark 0 |

Taslakta **önerilen** günde 1 bölüm sınırı onaylanmamıştı ve elemede kullanılmadı. Yanına yazılırsa: Random Forest 2018 verisinde günde 95, Hue'da 894; LightGBM 81 ve 2,3.

## Sızıntı ve kısayol denetimi

- Bir kayıt ve bir normal grup bütünüyle dışarıda. Eşik yalnız eğitim tarafından, arada 10 dakika.
- Aynı vektör iki tarafta bulunmadı.
- **Eksiklik deseni taramayı ele veriyor.** Değerler silinip yalnız "hangi değer eksik" bırakıldığında bile Hide and Seek pencerelerinin %70'i bulundu, Muhstik'in ise %4–9'u. Örneğin yanıt payı yalnız bağlantı denemesi varsa hesaplanır. Bu bilgi davranıştan gelir, etiketten değil; yine de modelin kısmen kayda özgü bir kısayol öğrendiğini düşündürür.
- LightGBM'in kararı tek özelliğe dayanıyor: `syn_repeat_share` payı %99. Eşikleri de 0,29 ile neredeyse 0 arasında oynuyor; işletme noktası kararsız.
- Başka tohumla Random Forest'ın Muhstik sayısı 43.896, normal bölümü 454 oldu; sonuç değişmedi.

## Model kartları

| | Random Forest | LightGBM |
|---|---|---|
| Sürüm | `ai-02b.1`, ön kayıt `c365b54` | aynı |
| Tablo SHA-256 | `d20f1e27…355790d2` | `f0adc989…7d51f` |
| Şema | `agnobet-live-window-v2`, 42 özellik | aynı |
| Eğitim | 49.771 tarama, 7.815 normal pencere | aynı |
| Eğitim süresi | 3,8 sn | 2,0 sn |
| Kat başına süreç tepe belleği | 568 MiB (iki aile birlikte) | aynı süreç |
| Boyut | 216 KB, 200 ağaç | 199 KB, 200 ağaç |
| Tek pencere, ürün okuyucusunda | 0,08 ms (p99 0,12) | 0,11 ms (p99 0,20) |
| Bilinen yanlış işaret kaynağı | Hue gibi seyrek konuşan cihazlar, sakin sunucu | Sakin sunucuda yinelenen SYN |
| Amaç | Yalnız araştırma karşılaştırması | aynı |

Tablolar Git dışında: `%LOCALAPPDATA%\AgNobet\ai-research\ai-02b\models`. Kitaplık ile tablo puanları 4.015 pencerede en çok 10⁻¹⁹ farklı. LightGBM'de bir pencere tam eşiğe denk geldiği için bu fark kararını değiştirdi; ileride eşik iki puan arasına konmalı.

## Sınırlar

- Kayıtların hepsi önceden görülmüştü ve yayılım kuralı bu kayıtlarla seçildi. Hiçbir sayı bağımsız başarı değildir.
- İki tarama kaydı ve iki normal IoT cihazı var. Asıl engel budur: normal cihaz çeşitliliği olmadan eşik taşınmıyor.
- Isolation Forest yeniden eğitilmedi; önceki iki turda taramada işaret vermemişti.
- İlk koşu veri okurken durdu; ikinci ön kayıtta [açıklandı](AI_02B_PREREGISTRATION.md).
