# Veri Etiketi Doğrulaması · DETECT-01B

21 Aralık 2026. Metrik kabul kapısı DETECT-01A'da önceden kaydedildi ve değiştirilmedi (`research/detection/flood_benchmark.py`, `METRIC_GATE`). Kapının dört koşulu vardır:

- bağımsız etiket kaynağı,
- en az 30 pozitif birim,
- en az 30 negatif birim,
- en az 2 bağımsız yakalama.

## 1. Soru bazında değerlendirme

| Soru | CSE-CIC-IDS2018 DDoS (21 Şubat) | CSE-CIC-IDS2018 Botnet (2 Mart) | CICIDS2017 DoS/DDoS | CTU-13 | UNSW-NB15 |
|---|---|---|---|---|---|
| Etiket yalnız zaman aralığından mı? | **Evet.** Takvim ve kurban adresi. | **Evet.** Takvim ve kurban adresi. | **Evet.** Takvim. DistriNet düzeltmesi akış düzeyinde. | Hayır. Bilinen enfekte host adresine göre akış etiketi. | Hayır. Yayıncının ground-truth tablosu. |
| Bağımsız olay referansı var mı? | **Yok.** Saldırgan araç kaydı ya da hedef uygulama günlüğü yerelde yok. | Yok | Yok | Kısmen. Enfekte host bilgisi. | Kısmen |
| Eğitim ve değerlendirme ayrılabilir mi? | Yalnız saldırı aracı düzeyinde: LOIC-UDP ve HOIC. Her biri **tek oturum**. | Host düzeyinde, 4 host | Gün ve kampanya düzeyinde. Strict split `insufficient_independent_support`. | Senaryo düzeyinde, evet | Evet, yayıncı bölmesi |
| Aynı saldırı oturumu iki bölüme düşüyor mu? | Pencere düzeyinde rastgele bölmede **evet**. Araç düzeyinde bölmede hayır, ama Benign pencereleri ortak. | Host düzeyinde bölmede hayır | Kampanya bölmesinde hayır | Senaryo bölmesinde hayır | Bilinmiyor |
| Ağ veya cihaz kimliği sızıntı yaratıyor mu? | **Evet.** Saldırı yalnız `.28`'de, normal trafiğin %75'i `.10`'da. | Evet, host adresi | Evet, kurban adresi | Evet, host tabanlı etiket | Olası |
| Yeterli normal trafik var mı? | Sayıca evet (6.344 pencere). Çeşitlilik **hayır**: kurbanda en çok 37 paket/5 sn, zor negatif yok. | Bu turda ölçülmedi | Sınırlı | Evet | Evet |
| Farklı ağlarda genelleme test edilebilir mi? | Yalnız 2018→2017 yönünde. Önceki sonuç AUC 0,50–0,59, yani genelleme yok. | CTU-13→2018 denendi. 663 botnet akışından 13'ü yakalandı. | 2017→2018 | CTU→2018 | Hayır, canlı şema uyuşmuyor |

## 2. Kapı kararı

| Veri | Bağımsız etiket | Pozitif birim ≥ 30 | Negatif birim ≥ 30 | Bağımsız yakalama ≥ 2 | Karar |
|---|---|---|---|---|---|
| CSE-CIC-IDS2018 DDoS | ✗ (`schedule_context`) | ✓ (539 uygun 10 sn birim) | ✓ (2.352) | ✗ (tek kurban, tek gün, iki araç oturumu) | **NOT_MET** |
| CICIDS2017 kesitleri | ✗ | ✗ (4 pencere) | ✗ | ✗ | **NOT_MET** |
| Sentetik senaryolar | ✗ (`constructed`) | ✗ (9) | ✗ (3) | ✗ | **NOT_MET** |

- Kapı geçilmediği için precision, recall, F1, PR-AUC ve yanlış alarm oranı **hesaplanmadı**. Değerler `null` kalır.
- Yalnızca ham karar sayımları raporlanır (`DETECTION_POLICY_EVALUATION.md`).
- Kapıyı sonuç almak amacıyla gevşetme yoluna gidilmedi.
- Takvim etiketinin "bağımsız" sayılması reddedildi. Takvim etiketi, saldırı penceresinde kurbana gelen her paketi saldırı sayar. Bu yüzden kurala karşı bağımsız bir hakem değildir.

## 3. Ne sağlanırsa kapı geçilebilir

1. **Bağımsız olay referansı.** Saldırgan tarafındaki araç günlükleri (başlangıç, bitiş, hedef, hız) ya da hedef uygulamanın erişim ve hata günlükleri. Akıştan ayrı bir kaynak gerekir.
2. **En az iki bağımsız yakalama.** Farklı ağ, farklı kurban, farklı gün. Aynı oturumun iki parçası sayılmaz.
3. **Zor negatifler.** Flash crowd, yedekleme, yazılım güncellemesi, video akışı. Etiketi bağımsız olarak doğrulanmış olmalı.
4. **Birim düzeyinde etiket denetimi.** Her pozitif birimde saldırı paketlerinin oranı ölçülmeli. Takvim aralığına düşen her pencere pozitif sayılamaz.

Bu verilerin hiçbiri yerelde yok. Edinmek yeni indirme ya da izole laboratuvar üretimi gerektirir ve kullanıcı onayına tabidir (`AI_01_TRAINING_PLAN.md`).
