# AI-02B · Ön Kayıt

23 Aralık 2026. İlk eğitimden **önce** commit'lendi. Makine tarafından denetlenen kayıt: [preregistration-2.json](../evidence/ai-02b/preregistration-2.json) (plan, veri ve kod özetleri). Kod, kayıt değişmişse eğitimi reddeder. DETECT-02B `final-2` ile ilgisi yoktur.

## Sürüm 2

[Birinci kayıtla](../evidence/ai-02b/preregistration.json) başlatılan koşu **hiçbir model eğitilmeden** veri okurken durdu: V1, 2018 bloklarında hiç çalıştırılmamıştı. Yalnız bu karşılaştırma verisi ve eğitimsiz bir denetim adımı eklendi. Soru, katlar, ayarlar ve eleme kuralları aynıdır.

## Onay

Kullanıcı 23 Aralık 2026'da MASTER-AI03-RC3 göreviyle `TRAIN_LOCAL=EVET` iznini verdi: yalnız doğrulanmış yerel geliştirme verileriyle AI-02B araştırma eğitimi. Etkinleştirme onaylanmadı. Taslaktaki bütçe önerileri (günde 1 yanlış bölüm, 1 ms, 200 MiB) ayrıca onaylanmadı; bu yüzden yalnız sonucun yanında yazılır, model geçirmek için kullanılmaz.

## Soru

Eğitilmiş model, görmediği bir kayıttaki yavaş yatay taramada **basit yayılım kuralının kaçırdığını** buluyor mu?

## Tasarım

| Konu | Karar |
|---|---|
| Birim | Bir cihaz, 10 saniye |
| Hedef | Yayıncının yatay tarama etiketi; normal: 2018 normal pencereleri, Hue, Echo |
| Özellikler | v2 şemasından seçilmiş 42 özellik; eksik değer sıfır sayılmaz |
| Aileler | Random Forest, LightGBM. Ayar araması yok |
| Katlar | 2 tarama kaydı × 4 normal grup = 8. Dışarıda kalan kayıt ve grup bütündür |
| Eşik | Eğitim tarafındaki normal pencerelerin ilk %20'si, en çok %1'i işaretli; arada 10 dakika |
| Karşılaştırma | V1, V1 tarama kuralı, yayılım kuralı (86 hedef), paket hızı, istatistiksel model |
| Kontroller | Karıştırılmış etiket, yalnız eksiklik deseni, aynı tohumla tekrar, başka tohum |

## Eleme kuralları

1. Bir tarama kaydında, kuralın kaçırdığından fazlasını bulamıyorsa.
2. Dışarıda kalan normal veride kuraldan çok bölüm işaretliyorsa.
3. Kazanç tek kayıttan geliyorsa.
4. Karıştırılmış etiketle de taramaların en az yarısı kadarını buluyorsa.
5. Aynı tohumla aynı puanlar çıkmıyorsa.

İki aile de elenirse ayrılmış kayıtlar **açılmaz**.

## Sınırlar

- Bütün kayıtlar önceden incelendi ve yayılım kuralı bu kayıtlar üzerinde seçildi. Sonuç bağımsız başarı değildir.
- Tarama için iki, normal IoT için iki cihaz var. Genelleme iddiası kurulamaz.
- Precision, recall, F1, PR-AUC ve ROC-AUC `null` kalır.
