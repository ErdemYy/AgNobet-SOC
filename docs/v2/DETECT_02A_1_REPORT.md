# DETECT-02A.1 Raporu · Laboratuvar Koşusu İçin Çevrimdışı Hazırlık

21 Aralık 2026 · Dal `integration/v2` · Başlangıç HEAD `cd09a2d`

Bu aşamada şunların hiçbiri yapılmadı:

- trafik üretme, lab başlatma, fiziksel yakalama, tarama,
- Docker başlatma, indirme, dosya silme, süreç sonlandırma,
- işletim sistemi ayarı değişikliği, model eğitimi ya da aktivasyonu.

V1 eşikleri ve alarm politikası değişmedi. `deploy`, `apps` ve `packages` altında değişiklik yok.

## 1. Attack Lab rapor adaptörü

Kod `research/validation/attack_lab_adapter.py`, şema `agnobet-attack-lab-adapter-v1`, mekanizma `v1_lab_live`.

- **Girdi:**
  - Attack Lab durum dosyası (`results` ve `history`),
  - isteğe bağlı referans etiket günlüğü.
- **Senaryo eşlemesi:**
  - Senaryolar sürüm 1 olarak `attack_lab/<id>` biçiminde kaydedilir.
  - Beklenen dedektörler `attack_lab.py` kaynağından okunup bir testle sabitlendi.
  - UDP flood için iki yönlü görünürlük gerekir (DETECT-01B).
- **Kaynak ayrımı:**
  - Etiket referans günlüğünden gelir.
  - Günlük yoksa etiket lab programından gelir (`schedule_context`) ve kapıyı açamaz.
  - Gözlem raporun sensör tarafından (`detected`, `unexpected`) gelir.
  - Görünürlük günlükteki beyandan gelir; beyan yoksa `unknown`.
- **Beklenen ve gözlenen sonuç:**
  - Beklenen dedektör ateşlediyse onun sınıfı ve pencere sonu kullanılır.
  - Ateşlemediyse en erken diğer dedektörün sınıfı kullanılır.
  - Hiç ateşleme yoksa sonuç `no_candidate` olur.
- **Eksik ve geçersiz kayıtlar** silinmez, gerekçesiyle `rejected` listesine girer:
  - `malformed_record`, `unknown_scenario`, `expected_detectors_mismatch`
  - `isolation_not_verified`, `run_<hata>`, `no_captured_packets`
  - `unknown_detector`, `candidate_without_decision_time`
  - `ambiguous_reference`, `no_matching_reference`, `reference_class_mismatch`, `reference_run_<durum>`
  - `coverage_requirement_unmet`

  Yalnız özet içeren `history` satırları sayılır ama değerlendirilmez.
- **Bütünlük ve tekrarlanabilirlik:**
  - Kaynak dosyanın SHA-256 değeri raporlanır.
  - Kabul edilen her koşu hash zincirli deftere girer.
  - Aynı girdi her zaman bayt bayt aynı çıktıyı üretir.

## 2. Bağımsız referans etiket günlüğü

- Ayrıntı `LAB_REFERENCE_LABEL_CONTRACT.md`'de.
- JSONL formatında, hash zincirli, `fsync` ile ekleyen bir yazıcı. Okuyucu katı ve fail-closed.
- Sensör alanları her derinlikte reddedilir.
- Süreler yalnız monotonik saatten hesaplanır. UTC yalnız hizalama içindir.
- Saat atlaması, tamamlanmamış koşu ve önceden kayıtlı sınıfla uyuşmazlık görünür ret nedenleridir.
- Yalnız statik fixture ile doğrulandı.

## 3. Gecikme ölçüm altyapısı

- Ayrıntı `DETECTION_LATENCY_CONTRACT.md`'de.
- Beş aşama ve beş bölüm tanımlı.
- Monotonik ve UTC saatleri karışmaz. Makineler arası ölçümde eşzamanlama belirsizliği taşınır.
- Çevrimdışı ölçümler `offline_processing` olarak etiketlenir; uçtan uca gecikme `requires_live_lab` döner.
- Dört kontrol canlı koşuya bırakıldı.

## 4. Ön kayıt

- Ayrıntı `LAB_PREREGISTRATION_DRAFT.md`'de.
- Kullanıcının önerdiği hedefler değiştirilmeden kaydedildi. Özet `ef77375f…4b0be6`, bir testle sabitlendi.
- Hedefler değişmemiş metrik kapısının arkasında. Çekimser kararlar kaçırma sayılır. Wilson aralıkları raporlanır.
- **İstatistiksel bulgu:** n = 30 ile hedeflerin nokta tahmini değerlendirilebilir, ama %95 güvenle kanıtlanamaz.
  - 30/30 doğruda bile recall alt sınırı 0,887 kalır.
  - 0/30 yanlış alarmda bile üst sınır 0,114 olur.
  - Aralık sınırıyla kanıt için recall'da sınıf başına 35, yanlış alarmda 73 birim gerekir.

## 5. Mevcut kayıtların sonucu

Kanıt dosyaları `docs/evidence/detect-02a-1/` altında. İkişer kez üretildi; iki koşu aynı çıktıyı verdi.

| Girdi | Kabul | Ret | Kapı |
|---|---|---|---|
| `attack-lab.json` (15 Aralık, SHA `29e059b9…`) | 1 (normal, `schedule_context`) | 8 × `run_lab_capture_not_running` | `NOT_EVALUABLE` |
| Sentetik rapor ve sentetik günlük | 5 (`constructed`) | 4 (yalıtım yok, yakalama yok, bozuk kayıt, iptal edilmiş referans) | `NOT_MET` |

- Hiçbir oran üretilmedi. Doğrulanmış başarı oranı yok.
- 14 Aralık'taki 8/8 özet tablosu bağımsız etiket ve ham koşu kaydı içermediği için değerlendirmeye alınmadı.

## 6. Testler

| Paket | Sonuç |
|---|---|
| `research/validation/tests/test_detect02a_1.py` (yeni) | 27 geçti |
| Araştırma paketi (`research/detection`, `research/validation`, `scripts/test_v2_fixture_tools.py`) | 165 geçti (önceki 138 ve 27 yeni) |
| Windows: `test_attack_lab.py`, `test_detect02a_classification.py` | 18 geçti |
| DETECT-02A kanıtının yeniden üretimi | SHA `2d02872a…5c9258` aynı |
| Ruff ve Mypy (`research/validation`) | Temiz. Mypy `research/validation` ve `research/detection` için temiz. |
| Ruff (`research/detection`) | 7 PT018 uyarısı; bu aşamada dokunulmayan `tests/test_integ01.py` dosyasında |
| Çalıştırılmadı | Web paketleri (değişiklik yok), tam Windows arka uç paketi (değişiklik yok), Docker gerektiren testler, canlı koşu kontrolleri |

## 7. Laboratuvar koşusu için durum

**Hazır:** adaptör, referans günlüğü, gecikme sözleşmesi, ön kayıt değerlendirmesi, defter ve kapı.

**Eksik ön koşullar** (ayrıntı `DETECT_02B_ACCEPTANCE_CARD.md` §3):

- P2: boş RAM 4,4 GB, en az 6 GiB gerekli.
- P6: referans günlüğü Attack Lab üretecine bağlanmadı.
- P8: koşu başına ham sonuç arşivi yok; senaryo başına yalnız son sonuç saklanıyor.
- P9: alarm kayıt ve arayüz görünme damgaları yok.
- P10: son yakalama denemesi başarısız oldu.
- P11: meşru yük negatif kontrolleri yok.

**Beklenen onaylar:**

- O1–O4,
- isteğe bağlı O5 ve O6,
- P6, P8 ve P9 için ürün kodu değişikliğini kapsayan ayrı bir adım (DETECT-02A.2).
