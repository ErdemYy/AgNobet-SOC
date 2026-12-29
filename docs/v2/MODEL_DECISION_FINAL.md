# Model kararı · Son durum

23 Aralık 2026 · Önceki raporlar: [AI-06 karşılaştırma](AI_06_MODEL_COMPARISON.md), [veri ve özellikler](AI_06_DATA_AND_FEATURES.md), [AI-02C hazırlık](AI_02C_READINESS_M06.md)

**Karar: üründe çalışan model yok.** Denenen dört model ve bir iki eşikli kural elendi. Windows uygulaması yalnız kurallarla çalışır; gölge analiz kapalı gelir ve onaylı model olmadığı için etkinleşmesi `BLOCKED` kalır.

Precision, recall, F1, PR-AUC ve ROC-AUC **null**: hiçbir etiket bağımsız değil.

## Adaylar

| Aday | Tür | Normal kayıtta olay | Sınır | Neden elendi |
|---|---|---:|---:|---|
| AI-02B Random Forest | Model | 933 | 0 | Normal cihazları işaretledi |
| AI-02B LightGBM | Model | 114 | 0 | Aynı |
| `m06-flow-1` lojistik | Model | 1 | 42 | Yalın sayımın kaçırdığı hiçbir taramayı bulmadı |
| `m06-flow-1` LightGBM | Model | 10 | 42 | Aynı |
| `mf-scan-rule-1` | Kural, eğitim yok | 1 | 0 | Normal kayıtta tek olay ve yalın sayıma göre bir kayıtta kayıp |

İlk iki satır ile son satır **paket verisiyle**, ortadaki ikisi **AIT akış özetiyle** ölçüldü. İki grup birbiriyle karşılaştırılamaz.

## Yeni deney: iki eşikli tarama kuralı

**Soru:** Son 10 dakikadaki hedef sayısı ile bağlantı denemesi tekrarı birlikte aranınca, normal kayıtlarda hiç olay işaretlemeden daha çok yavaş tarama bulunur mu?

Plan ve kod özeti sonuç görülmeden `62f71da` ile sabitlendi: [plan](../evidence/master-final/scan-rule-preregistration.json), [sonuç](../evidence/master-final/scan-rule-results.json). Eşikler yalnız geliştirme tarafında seçildi. Akış özetleri dışarıda bırakıldı, çünkü orada tekrarın zamanı yok.

| Yöntem (aynı pencereler) | Normal olay | Hide and Seek: bulunan / 155.044 | Muhstik: bulunan / 44.040 |
|---|---:|---:|---:|
| **İki eşik birlikte** | **1** | 154.880 | 21.680 |
| Yalnız hedef sayısı | 6 | 155.010 | 20.969 |
| Yalnız tekrar | 0 | 0 | 0 |
| Yalın yayılma kuralı (dondurulmuş) | 0 | 150.412 | 21.352 |
| Üründeki hızlı tarama kuralı | 0 | 0 | 0 |

| Eleme kuralı | Sonuç |
|---|---|
| 1 · Normal kayıtta hiç olay yok | **Kaldı:** 1 olay (`quiet_4`, tek pencere) |
| 2 · Yalın yayılma kuralından iyi | Geçti: +4.468 ve +328 pencere |
| 3 · Yalnız hedef sayısından iyi | **Kaldı:** Hide and Seek'te −130, Muhstik'te +711 |
| 4 · Her bölmede kullanılabilir eşik var | Geçti |

**Durum: REJECTED.** Nasıl okunmalı:

- İkinci eşik normal olayları 6'dan 1'e indirdi, yani bir katkısı var. Önceden konan sınır yine de 0'dı ve sonuca bakarak değiştirilmedi.
- "Yalnız tekrar" 0 olay işaretliyor ama hiçbir taramayı da bulmuyor. Bu başarı değildir.
- Üründeki kuralın 0 bulması beklenen bir şeydir: hızlı tarama arar (10 saniyede 20 hedef), bu kayıtlar yavaştır.
- Her tarama kaydı dört bölmede sayıldığı için paydalar benzersiz pencerenin dört katıdır. Bu bir geliştirme sonucudur, başarı oranı değildir.

## 933 ve 114 nasıl oluştu?

Sayılar [kayıtlı sonuçtan](../evidence/ai-02b/results.json) doğrulandı.

- **16 eğitim:** 2 tarama kaydı × 4 normal grup × 2 model. MASTER-06'daki yineleme aynı tohumla aynı sayıları verdi.
- **Payda:** 10.646 benzersiz normal pencere iki kez denendi, toplam 21.292.
- **İki koşulun birimi farklı:** eşik, *pencerelerin* %1'ini işaretleyecek biçimde seçildi (yaklaşık 213 pencere). Kabul koşulu ise 0 *olaydı*; bir olay, aralarında bir dakikadan az boşluk olan pencerelerdir. İkisi birlikte pratikte sağlanamaz. Karar, önceden yazılan kabul koşuluna göre verildi.

## 21/21 ve 141/142 neyi anlatır?

- **21/21:** fox ortamında yalın hedef sayımı bütün tarama pencerelerini buldu; modellere kazanacak pencere kalmadı.
- **141/142:** iki geliştirme ortamının toplamı (21/21 ve 120/121).
- Ters yön eğitilmedi: fox'ta 21 tarama penceresi var, plan en az 30 istiyordu.
- Etiketler yayıncıya ait, tarama tek türde. **Doğruluk yüzdesi olarak kullanılamaz.**

## Neden yeni model eğitilmedi?

1. Yeni ve uygun veri yok. Gotham 2025 arşivi tek parça 23,8 GB; diskte 17 GB boş alan var ve tarama yine hızlı. UNSW-NB15'in lisansı ve kayıt noktası doğrulanamadı.
2. Kalan altı AIT ortamı aynı simülasyon ailesi; bağımsız kaynak sayılmaz ve açılmadı.
3. Aynı uyumsuz veriyle yeni eğitim yalnız deneme sayısını artırır.

**AI-02C: NOT_READY.** Gereken üç şey: elenmemiş bir aday, bağımsız etiketli yeni bir veri ailesi, kullanıcı onayı. IoT-23'ün ayrılmış 21-1, 42-1 ve 7-1 kayıtları açılmadı.

## Model kartları

| | AI-02B RF / LightGBM | `m06-flow-1` lojistik / LightGBM | `mf-scan-rule-1` |
|---|---|---|---|
| Amaç | Yavaş yatay TCP taraması | Aynı, akış başlangıcından | Aynı, eğitimsiz |
| Girdi | 10 sn pencere, cihazın iki yönlü paket başlıkları | 17 akış başlangıcı özelliği | 2 değer: hedef sayısı, tekrar payı |
| Veri | IoT-23, CSE-CIC-IDS2018, Hue, Echo | AIT Netflow v2, russellmitchell → fox | AI-02B ile aynı |
| Etiket | Yayıncı | Yayıncı | Yayıncı |
| Bilinen sınır | Hiçbir kayıtta iki sınıf birlikte yok | Tek yön, 21 pencere | Tek normal olay |
| Üründe | Yok | Yok; ürün okuyucusu reddeder | Yok |
| Kullanılamaz | Canlı ağ, başka tehdit türü, ev ağı | Paket verisi, canlı ağ | Canlı ağ |
| Tekrar | `python -m research.ai.train2 check` | `python -m research.ai.flow_pilot check` | `python -m research.coverage.scan_rule check` |

`run` komutları, kayıtlı sonuç varken bilerek reddeder.
