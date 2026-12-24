# Tespit Gecikmesi Ölçüm Sözleşmesi

21 Aralık 2026 · DETECT-02A.1 · Şema `agnobet-detection-latency-v1` · Kod `research/validation/latency.py`

## 1. Aşamalar ve bölümler

Aşamalar sırasıyla şunlardır:

1. `reference_onset`
2. `packet_observed`
3. `detector_decision`
4. `alert_persisted`
5. `frontend_visible`

Bölümler:

| Bölüm | Arası |
|---|---|
| `detection` | paket gözlemi → dedektör kararı |
| `persistence` | karar → alarm kaydı |
| `presentation` | alarm kaydı → arayüzde görünme |
| `onset_to_decision` | referans başlangıcı → karar |
| `end_to_end` | referans başlangıcı → arayüzde görünme |

## 2. Saat kuralları

- Her zaman damgası kendi saatini taşır:
  - `utc`: alan ve beyan edilen eşzamanlama hatası.
  - `monotonic`: tek süreç ya da tek açılış (boot) alanı.
- **Monotonik ve UTC asla birbirinden çıkarılmaz** (`clock_kind_mismatch`).
- Monotonik aralıklar yalnız aynı alan içinde hesaplanır (`monotonic_domain_mismatch`).
- Farklı makinelerin UTC saatleri ancak ikisi de eşzamanlama hatası beyan ederse karşılaştırılır:
  - Toplam hata sonuca belirsizlik olarak eklenir.
  - Her iki tarafın hatası en çok 0,25 sn olabilir.
  - Beyan yoksa sonuç `utc_not_synchronised`.
- Aynı alanda monotonik saat tercih edilir. Alanlar farklıysa iki tarafta da UTC kullanılır.
- Referans başlangıcı sensör kaynaklı olamaz: `live_ids`, `alert_store` ve `frontend` reddedilir.
- Negatif aralıklar belirsizlik sınırı içinde değilse `negative_interval` olarak işaretlenir.

## 3. Ortam ayrımı

| Ortam | Bölüm türü | `end_to_end`, `onset_to_decision`, `presentation` |
|---|---|---|
| `offline_replay` | `offline_processing` | `requires_live_lab` (hesaplanmaz) |
| `lab_live` | `detection_latency` | ölçülür; yalnız lab kanıtıdır |
| `real_live` | `detection_latency` | ölçülür |

Çevrimdışı işlem süresi hiçbir yerde fiziksel tespit gecikmesi olarak sunulmaz.

DETECT-01B'deki `packet_time` değeri (pencere sonu eksi referans başlangıcı) paket zamanına dayalı bir göstergedir. Duvar saati gecikmesi değildir.

## 4. Özet

`summarise()` şunları verir:

- medyan ve en büyük değer,
- en büyük belirsizlik,
- ölçülemeyen izlerin gerekçeye göre sayısı,
- medyan için kesin, dağılımdan bağımsız %95 güven aralığı sıraları: n = 30 için 10. ve 21. değerler. n < 6 için aralık verilemez.

> **22 Aralık güncellemesi:** Alarm deposunun yazma anı (`stored`), sensör gözlemi (`observed`) ve tarayıcı görünme damgası artık kaydediliyor; izler `research/validation/latency_traces.py` ile üretiliyor ([rapor](LAB_A2_LATENCY_REPORT.md)). Gerçek alarmla ölçüm yok.

## 5. Canlı koşuya bırakılan kontroller

Bunlar DETECT-02B'de, ayrı onayla yapılır:

- `sensor_and_generator_clock_sync_measured`: sensör ve üreteç saatlerinin farkı ölçülür.
- `frontend_visibility_timestamp_from_browser`: alarmın ekranda göründüğü an tarayıcıdan alınır.
- `alert_store_write_timestamp_instrumented`: alarm deposunun yazma anı kaydedilir. Bugün V1 bu damgayı ayrı tutmuyor; V1 bu aşamada değiştirilmedi.
- `capture_drop_counter_during_run`: koşu sırasında yakalamada düşen paket sayısı.

## 6. Mevcut kayıtlardaki durum

Attack Lab raporu yalnız koşu başlangıcını saklar; saldırının başladığı anı ayrıca tutmaz. Raporun `detectedAfterSeconds` değeri bu yüzden doğrulanamaz ve adaptör onu kullanmaz.

Mevcut kayıtlardan ölçülmüş bir uçtan uca gecikme **yoktur**.
