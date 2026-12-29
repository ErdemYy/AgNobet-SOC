# AI-01A · Yerel Eğitim Raporu

22 Aralık 2026. Dört model ailesi yerel CSE-CIC-IDS2018 kayıtlarıyla **gerçekten eğitildi**. Hiçbiri etkin değil, ürüne eklenmedi.

**Sonuç:** Eğitim hattı çalışıyor ve sonuçlar tekrar üretilebiliyor. Hiçbir model görmediği saldırı türüne genellemiyor. Sayılar tespit başarısı değildir.

| Durum | Değer |
|---|---|
| TRAINING_STATUS | COMPLETED (geliştirme verisi) |
| RESEARCH_MODEL_STATUS | DEVELOPMENT_ONLY |
| INDEPENDENT_VALIDATION_STATUS | NOT_DONE |
| LIVE_INFERENCE_STATUS | NOT_CONNECTED |
| ML_ACTIVATION_STATUS | BLOCKED |
| PRODUCTION_STATUS | NOT_APPROVED |

## Onay

Kullanıcı 22 Aralık 2026'da AI-01A göreviyle dört ailenin yalnız yerel CSE-CIC-IDS2018 kayıtlarıyla, geliştirme amaçlı eğitimini onayladı. Etkinleştirme onaylanmadı. `experiment.APPROVAL` bu bölüme işaret eder.

## Veri

- 12 blok, 5 cihaz, 2 gün (21 Şubat ve 2 Mart 2018), tek ağ. Blok başına yeni çıkarıcı; geçmiş bloklar arasında taşınmaz.
- 12.508 pencere üretildi. Kullanılan: **3.065 saldırı, 5.988 normal**.
- Kullanılmayan: 3.119 belirsiz etiket, 169 geçiş payı, 143 ısınma, 24 kısmi pencere.
- LOIC selinin yalnız ilk 5 dakikası okundu (30 pencere, 31 milyon paket).
- 1.189 pencerede okunamayan IP başlığı var. Çıkarılmadı, bayrakla işaretli.
- Zaman ve saldırgan adresleri [yayıncının tablosuyla](https://www.unb.ca/cic/datasets/ids-2018.html) karşılaştırıldı.

## Eğitim

37 özellik, dört ailede de aynı. Tasarım ilk eğitimden önce `1afc8c9` ile commit'lendi. Ayarlar sonuca göre değiştirilmedi.

| Aile | Ayarlar | Eğitim penceresi (saldırı) | Dosya | Aynı dosya yeniden üretildi |
|---|---|---|---|---|
| İstatistiksel davranış | en büyük 3 sapmanın ortalaması | 4.155 (0) | 1,9 KB | Evet |
| Isolation Forest | 200 ağaç | 4.155 (0) | 1,88 MB | Evet |
| Random Forest | 200 ağaç, yaprak ≥ 5, dengeli | 7.031 (2.876) | 0,72 MB | Evet |
| LightGBM | 200 ağaç, 15 yaprak, hız 0,05, dengeli | 7.031 (2.876) | 0,36 MB | Evet |

Tablo kayıtlı son modellere aittir. Sonuç sayımları, her katta ayrıca eğitilen modellerden gelir: [karşılaştırma](AI_01A_MODEL_COMPARISON.md). Kayıtlı son modeller bütün veriyi gördüğü için onların başarısı ölçülemez.

Random Forest'ta iş parçacığı sırası puanın son basamağını oynatıyordu; puanlama tek iş parçacığına alındı.

## Artefaktlar

- Kayıt: [AI_01A_MODEL_REGISTRY.json](AI_01A_MODEL_REGISTRY.json). Dosyalar Git dışında, `%LOCALAPPDATA%\AgNobet\ai-research\ai-01a\models`.
- Yükleyici SHA-256, özellik sözleşmesi ve `BLOCKED` durumunu denetler. Üç dosya `pickle` biçimindedir ve yalnız kayıttaki özetle eşleşirse açılır.
- Ürün kodu bu modelleri veya klasörü anmaz; test bunu denetler.

## Testler

| Kontrol | Sonuç |
|---|---|
| `research/ai` (eğitim, yükleme, eşlik, sızıntı, eksik veri) | 36 geçti |
| Diğer araştırma testleri | 271 geçti |
| Windows arka ucu | 842 geçti, 19 atlandı |
| Ruff ve `mypy --strict` (`research/ai`), `git diff --check` | Temiz |

**Çalıştırılmadı:** TypeScript, ESLint, Vitest ve web derlemesi (web dosyası değişmedi); `apps/ml` testleri (veritabanı ve Redis ister); canlı yakalama ile eşlik.

Korunanlar: `final-2` mührü sağlam, `deploy/` ve `apps/` değişmedi, LATENCY-RC1 özeti aynı.

```
python -m research.ai.dataset2018 build
python -m research.ai.experiment run <sonuç.json> <kayıt.json>
```
