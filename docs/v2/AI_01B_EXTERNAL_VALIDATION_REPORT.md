# AI-01B · Dış Veriyle Değerlendirme

22 Aralık 2026. AI-01A'da eğitilen dört model, yeniden eğitilmeden ve eşikleri değiştirilmeden IoT-23 kayıtlarında denendi.

**Sonuç: Hiçbir model farklı ağa genelleme kuralını geçmedi.** Ağaç modelleri eğitimde hiç görmedikleri yatay taramayı buldu, ama komuta trafiğini büyük ölçüde kaçırdı. LightGBM ayrıca normal bir cihazda çok sayıda aday üretti.

| Durum | Değer |
|---|---|
| EXTERNAL_EVALUATION_STATUS | COMPLETED (tanımlayıcı) |
| METRIC_GATE | NOT_MET |
| GENERALISATION | NOT_SHOWN |
| ML_ACTIVATION_STATUS | BLOCKED |

## Ne yapıldı

1. Resmi sunucudan 7 senaryo indirildi: 895.807.289 bayt (sınır 3.000.000.000).
2. Senaryolar, dosya özetleri, modeller, eşikler, etiket kuralları ve okuma kuralı [kayda geçirildi](../evidence/ai-01b/freeze.json) ve `ca7ed7e` ile commit'lendi.
3. Pencereler çıkarıldı, modeller **bir kez** puanlandı: [sonuçlar](../evidence/ai-01b/results.json).

Program; commit'lenmiş kayıt yoksa ya da kod, veri veya model değişmişse çalışmaz.

## Açıklanması gerekenler

- **Etiketlere kısmi bakış:** Dondurmadan önce iki etiket dosyasının (1-1 ve 34-1) ilk satırları biçim için okundu. Mirai'nin dosya indirmelerinin "Benign" işaretlendiği burada görüldü. Dondurma commit'inin "hiçbir etiket okunmadan" ifadesi bu yüzden tam doğru değil. Model puanı görülmemişti.
- **İki çıkarım:** İlk çıkarım kullanıcı isteğiyle yarıda durduruldu, sonra baştan yapıldı. Sonuçlarına bakılmamıştı.
- **Sonradan yapılan kontrol:** [Keşif dosyası](../evidence/ai-01b/exploratory.json) sonuçlar görüldükten sonra tasarlandı; tek başına kanıt değildir.

## Neden oran yok

Kapı **bağımsız etiket** ister. IoT-23 etiketlerini bir analist, [aynı kayıtların akışlarına yazdığı kurallarla](https://www.stratosphereips.org/datasets-iot23) üretti. Takvimden iyidir, ama saldırganın ne yaptığını gösteren ayrı bir kayıt değildir. Precision, recall, F1, PR-AUC ve ROC-AUC `null` kaldı.

## Testler

| Kontrol | Sonuç |
|---|---|
| Araştırma paketi | 323 geçti |
| Windows arka ucu | 842 geçti, 19 atlandı |
| Ruff ve `mypy --strict` (`research/ai`) | Temiz |

**Çalıştırılmadı:** TypeScript, ESLint, Vitest ve web derlemesi (web dosyası değişmedi); `apps/ml` testleri (veritabanı ve Redis ister); canlı yakalama.

`deploy/`, `apps/`, `research/validation` ve LATENCY-RC1 değişmedi. Eğitim, yakalama, trafik üretimi yok.

## Kaynaklar

| Kaynak | Değer |
|---|---|
| Boş disk | 24,27 → 23,20 GiB |
| Araştırma klasörü | 903 MB, Git dışında |
| En düşük boş RAM | 6,60 GiB |
| Çıkarım | 4 dk 43 sn, 3 süreç; süreç başına en çok 646 MiB |
| Puanlama | 43 sn |

Ayrıntılar: [veri](AI_01B_DATASET_AUDIT.md) · [genelleme](AI_01B_GENERALIZATION_REPORT.md) · [özellikler](AI_01B_FEATURE_STABILITY_REPORT.md) · [modeller](AI_01B_MODEL_COMPARISON.md) · [sonraki aşama](AI_02_READINESS.md)

```
python -m research.ai.iot23 fetch
python -m research.ai.iot23 build
python -m research.ai.external run
```
