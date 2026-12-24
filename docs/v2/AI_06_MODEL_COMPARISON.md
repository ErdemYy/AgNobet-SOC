# AI-06 · Eski modeller neden elendi, yeni adaylar ne yaptı

23 Aralık 2026 · Veri: [AI_06_DATA_AND_FEATURES](AI_06_DATA_AND_FEATURES.md) · Ön kayıt: [plan](MASTER_06_EXPERIMENT_PLAN.md)

**Kısa yanıt**

- Random Forest ve LightGBM yalnız kural 2'den elendi: normal kayıtlarda yalın kural 0 olay işaretlerken onlar 933 ve 114 olay işaretledi. Kararlar kayıtlı sayılardan yeniden hesaplandı ve aynı çıktı.
- AIT akış verisiyle iki yeni aday eğitildi. İkisi de **REJECTED**: yalın hedef sayımı bütün tarama pencerelerini zaten buluyor, kazanılacak pencere kalmıyor.
- Hiçbir sonuç bağımsız etiketle desteklenmiyor. Precision, recall, F1, PR-AUC ve ROC-AUC `null`.

## 1. AI-02B kök neden

Kanıt: [ai-02b-rootcause.json](../evidence/master-06/ai-02b-rootcause.json). Önce 16 eğitim (8 bölünme × 2 model) aynı tohumla yinelendi ve kayıtlı sayılar bire bir çıktı. Sonra her seferinde tek koşul değiştirildi.

| Kural | Beklenen | Random Forest | LightGBM |
|---|---|---:|---:|
| 1 · Yalın kurala göre kazanç | iki kayıtta da > 0 | 27.002, geçti | 9.988, geçti |
| **2 · Normal kayıtta olay** | **≤ 0** | **933, kaldı** | **114, kaldı** |
| 3–5 · Tek kayıt, karışık etiket, tekrar | – | geçti | geçti |

### Nedenler, kanıt gücüne göre

1. **Veri: sınıf ile ortam ayrılamıyor (kanıtlı, asıl sınır).** Hiçbir kayıtta hem tarama hem normal trafik yok. Tarama yalnız IoT-23'ten, normal yalnız CIC2018, Hue ve Echo'dan geliyor. Tarama kanıtının bir kaydı da tek kesintisiz olaydır.
2. **Çalışma noktası ile kabul şartı çelişiyor (kanıtlı).** Eşik, kalibrasyonda %1 yanlış işaret bırakacak biçimde seçildi. Bu, 21.292 normal pencerede yaklaşık 213 işaret demek; kabul şartı ise 0 olaydı.
3. **Eşik yeni cihaza taşınmıyor (kanıtlı).** RF'de gerçek işaret payı hedef %1 yerine %10,6. 933 olayın 782'si (%83,8) Hue köprüsünden. İşaretlenen pencereler düzenli, tek yönlü, küçük paketli trafik. Hue çıkarılsa da 151 olay kalıyor.
4. **Öğrenilen modelin katkısı gösterilemedi (kanıtlı).** Tek sütun `syn_repeat_share`, aynı kalibrasyonla RF kadar tarama buluyor (kazanç 26.984'e karşı 27.002) ve daha az olay işaretliyor (234'e karşı 933).

| Tek değişiklik | RF: olay / kazanç | LightGBM: olay / kazanç |
|---|---:|---:|
| Kayıtlı durum | 933 / 27.002 | 114 / 9.988 |
| Eşik, kalibrasyonda hiç işaret bırakmıyor | 13 / 15.345 | 2 / −39.114 |
| Eşik, denenen cihazın kendi ilk beşte birinden | 130 / 21.525 | 54 / 4.412 |
| Puan ≥ 0,5 | 2 / 931 | 11 / −12.716 |

Hiçbiri 0 olaya inmiyor. **Eleme kararı geçerli.** Bu tablo teşhistir; eşik değiştirilerek model kurtarılmadı.

### Denetlenen ama neden bulunmayanlar

- **Sızıntı:** Aynı grup iki tarafta değil, kayıtlar arasında özdeş vektör yok. `contact_interval_cv_min` 3.600 saniye geriye bakıyor ve 600 saniyelik boşluğu aşıyor; bu yalnız eğitim tarafındaki kalibrasyonu etkiler, deneme kayıtlarını etkilemez.
- **128 bayt görünümü ve paket sırası:** AI-01B ve AI-03'te tam paket ile 128 bayt görünümü bütün pencerelerde aynı değerleri verdi. Eleme nedeni değil.
- **Cihaz kimliği ezberi:** Tek bir sütun normal ortamları 0,85'ten iyi ayıramıyor (0,5 rastgele, 1 tam ayrım). Tamamen dışlanmıyor, çünkü sütunların birleşimi denenmedi.
- **Yalnız eksiklik deseni** Hide and Seek pencerelerinin yaklaşık %70'ini buluyor. Bu, 1. nedenin bir belirtisi.

## 2. Yeni deney: `m06-flow-1`

`FLOW_RESEARCH_ONLY`. Plan `1326f07` ile, herhangi bir model eğitilmeden önce sabitlendi. Ham sonuç: [flow-results.json](../evidence/master-06/flow-results.json).

| Yön | Eğitim taraması | Sonuç |
|---|---:|---|
| russellmitchell → fox | 121 | Eğitildi |
| fox → russellmitchell | 21 / en az 30 | **Eğitilmedi**; kural düşürülmedi |

fox tarafında 21 tarama, 118.967 normal etiketli pencere:

| Yöntem | Bulunan tarama | Normal etiketli olay | Normal etiketli pencere |
|---|---:|---:|---:|
| `start_spread` (10 dk'da 86'dan çok hedef) | **21 / 21** | 42 | 882 |
| `one_column` (penceredeki hedef sayısı) | 20 / 21 | 8 | 8 |
| `robust_behaviour` | 0; tümünde çekimser | 0 | 0 |
| **`logistic`** | 21 / 21 | 1 | 1 |
| **`lightgbm`** | 21 / 21 | 10 | 10 |

Eğitilmeyen yönde yalın kural 121 pencerenin 120'sini buldu, 24 normal etiketli olay işaretledi.

| Kural | Lojistik | LightGBM |
|---|---|---|
| 1 · Yalın kuralın kaçırdığını bulma | **0, kaldı** | **0, kaldı** |
| 2 · Normal olay ≤ 42 | 1 | 10 |
| 3 · İki yönlülük | uygulanamadı | uygulanamadı |
| 4 · Karışık etiket (taramada) | 0 | 0 |
| 5 · Tekrar aynı puan | evet | evet |
| 6 · Tek sütun daha iyi değil | geçti | geçti |
| **Karar** | **REJECTED** | **REJECTED** |

**Nasıl okunmalı**

- Bu bir tavan etkisidir: taramalar birkaç dakikada binlerce hedefe gittiği için sayım yetiyor. Veri, modelin değerini ölçmeye elverişli değil.
- Lojistik modelin 42 yerine 1 olay işaretlemesi ilginçtir ama **başarı kanıtı değildir**. Kabul kuralı bu değildi, tek ortam ve tek tarama olayı var, etiketler yayıncının.
- `start_spread`'in 42 olayının bir kısmı 10 dakikalık belleğinden gelebilir: tarama bittikten sonra da aynı cihazı işaretler. Tarayan cihazda 168 normal pencere işaretli; kalan 714 pencere başka bir cihazda.
- Kural 1 geçilseydi bile sonuç en çok `INSUFFICIENT_DATA` olabilirdi (21 < 30).
- AI-02B'nin %1 çalışma noktasında lojistik 1.216, LightGBM 713 olay işaretliyor. 1. bölümdeki 2. neden burada da görülüyor.

**NOT_COMPARABLE:** V1 (paket ve yanıt zamanı ister), dondurulmuş yayılma kuralı (yanıt payı pencere sonunda bilinmez), AI-02B modelleri (başka şema).

## 3. Maliyet

| | Lojistik | LightGBM |
|---|---:|---:|
| Eğitim | 2,145 sn | 0,606 sn |
| Pencere başına çıkarım p50 / p95 | 0,0123 / 0,0133 ms | 0,370 / 0,401 ms |
| Model dosyası | 1.877 bayt | 160.997 bayt |

Çıkarım 300 pencerede, 1 iş parçacığıyla; eğitim en çok 4 ile. Özellik üretimi ayrı: pencere başına 0,023–0,027 ms, arşiv okuma 5–6 sn. Süreç başına en yüksek RAM 805 MB. İki yön toplam 0,93 dakika. Sayılar bu bilgisayara özgüdür.

## 4. Model kartları

| | `m06-flow-1-logistic` | `m06-flow-1-lightgbm` |
|---|---|---|
| Durum | **REJECTED** | **REJECTED** |
| Kapsam | FLOW_RESEARCH_ONLY | FLOW_RESEARCH_ONLY |
| Dosya SHA-256 | `3ee42f24…4eaf1393` | `9a88245…e0277dd0` |
| Ayar | L2, C=1, dengeli sınıf | AI-02B ayarları |

Ortak:

- **Veri:** AIT Netflow v2, russellmitchell. Etiket yayıncının.
- **Şema:** `agnobet-flow-start-v1`, 17 özellik. **Tohum:** 20261222.
- **Kod:** kod dosyalarının özetleri [deney tanımında](../evidence/master-06/flow-experiment.json); commit `1326f07`.
- **İzin:** MASTER-06, `TRAIN_LOCAL=EVET`; yalnız yerel araştırma.
- **Kullanım:** bu raporu yeniden üretmek. Canlı ağda, paket verisiyle, port taraması dışındaki tehditlerde veya gerçek ev ağında kullanılamaz.
- **Konum:** `%LOCALAPPDATA%\AgNobet\ai-research\ait-netflow-v2\models`; Git ve paket dışında.
- **Tekrar:** `python -m research.ai.flow_pilot check`. `run`, kayıtlı sonuç varken bilerek reddeder.

Ürün okuyucusu iki dosyayı da reddeder; şema özeti taklit edilse bile özellik adları tutmaz (testli). Sentetik eğitim yalnız kod yolunu sınadı.
