# AI-01B · Genelleme

22 Aralık 2026.

**Sonuç: Genelleme gösterilemedi.** Eğitimde öğrenilen "bot" davranışı başka botlara taşınmadı.

## Önceden yazılan kural

Bir model ancak şu iki koşulu birlikte sağlarsa "bu veride genelliyor" sayılacaktı:

- 5 zararlı senaryonun en az 3'ünde zararlı pencerelerin en az yarısını bulmak,
- iki normal cihazın her birinde pencerelerin en çok %5'inde aday üretmek.

| Model | Yarısı bulunan senaryo | Normal cihaz sınırı | Sonuç |
|---|---|---|---|
| İstatistiksel | 1 (Torii) | Sağlandı | Geçmedi |
| Isolation Forest | 0 | Sağlandı | Geçmedi |
| Random Forest | 2 (Hide and Seek, Muhstik) | Sağlandı | Geçmedi |
| LightGBM | 1 (Hide and Seek) | **Echo'da aşıldı** | Geçmedi |
| Yalnız paket hızı | 0 | Sağlandı | Geçmedi |

## Davranışa göre

Bulunan / toplam zararlı pencere:

| Davranış | İstatistiksel | Isolation Forest | Random Forest | LightGBM | Paket hızı |
|---|---|---|---|---|---|
| Yatay tarama | 3 / 49.774 | 3 / 49.774 | **41.249** / 49.774 | **41.905** / 49.774 | 3 / 49.774 |
| Hizmete saldırı (`Attack`) | 0 / 1.762 | 0 / 1.762 | **1.737** / 1.762 | **1.446** / 1.762 | 0 / 1.762 |
| Komuta trafiği | 0 / 9.728 | 0 / 9.728 | 736 / 9.728 | 722 / 9.728 | 0 / 9.728 |
| Torii komuta | **7.671** / 8.367 | 0 / 8.367 | 1 / 8.367 | 4 / 8.367 | 0 / 8.367 |
| Sel | 7 / 7 | 3 / 7 | 7 / 7 | 7 / 7 | 6 / 7 |

## AI-01A ile fark

| Bulgu | AI-01A (aynı ağ) | AI-01B (farklı ağ) |
|---|---|---|
| Ağaç modelleri, bot | İki olayın neredeyse bütün pencereleri | Komuta pencerelerinin küçük bölümü |
| İstatistiksel, sel | 354 pencerenin 353'ü | 7 / 7; çok az örnek |
| LightGBM, normal trafik | Kat başına 5–49 yanlış aday | Echo'da 881 pencerenin 151'i |
| Isolation Forest | Yalnız LOIC selini buldu | Neredeyse hiç aday yok |

AI-01A sütunu katlarda eğitilen modellere, AI-01B sütunu kayıtlı son modellere aittir; birebir karşılaştırma değildir.

## Yorum

- **Taramanın bulunması gerçek ama dar bir sinyal.** 2018 botu pencere başına yaklaşık 5 bağlantı deniyordu; bu taramalar da düşük hızlı ve çok denemeli. Modeller büyük olasılıkla bu benzerliği kullanıyor. Aynı eşik yöntemiyle tek başına bağlantı denemesi sayısı neredeyse hiçbirini bulamadı (keşif).
- **Torii bulgusu yanıltıcı olabilir.** İncelenen adayların hepsinde en büyük katkı akışın yaşından geliyor. 2018 normalinde bu kadar uzun akış çok nadirdi; uzun süren meşru bir bağlantı da aynı puanı alabilir.
- **Eşikler taşınmıyor.** LightGBM eşiği çok düşük (0,0004), küçük bir kayma bile normal pencereleri aday yapıyor. Eşik değiştirilmedi.
- **Geçmişe göre sapma işe yaramadı.** Cihazlar kayıt boyunca enfekte olduğu için zararlı davranış kendi "normali" hâline geliyor.
