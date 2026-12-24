# PAR-003 · Hibrit tespit mimarisi

**Karar.** Davranış kuralları ve imzalar kaynaklarıyla korunacak. LightGBM ve host anomalileri ayrı araştırma çıktıları olarak kalacak. Bu öneri yeni bir API, tablo, otomatik yanıt veya etkinleştirme yolu eklemez.

## Kanıt akışı

| Katman | Girdi ve karar | Sınır ve hata davranışı |
|---|---|---|
| 1 · Suricata | Sürümü ve kuralları doğrulanmış motor → EVE → `normalize_suricata` → `ids_alert`. Windows kayıtlı SOC tarafında `ids_signature`. SID, revizyon, kural özeti, köken ve kanıt kimliği korunur. | İmza eşleşmeyen akış temiz ilan edilmez. Varsayılan fiziksel adaptörde motor kapalı. Aday kurallar ayrı negatif korpus ve onay gerektirir. |
| 2 · Zeek ve davranış | `normalize_zeek` → `observations.views` → olay zamanı pencereleri → sürümlü kurallar → açıklama ve kanıt listesi. Windows başlık kuralları kendi kalite denetiminden geçer. | Eksik motoru, tek yönü ve geç kaydı işaretle. Aynı akışı iki motor gördüğünde kanıt bağlantıları korunur, bağımsız oy sayılmaz. |
| 3 · ML ve anomali | Kalıcı Zeek conn gözlemi → `features.from_zeek_conn` → `scorable` → `build` → doğrulanmış araştırma artefaktı → kalibre skor, TreeSHAP, çekimserlik ve drift. Ayrı saatlik host referansı. | Skor yalnız araştırma değerlendirmesinde kalır. Eksik sayaç, en az iki dağılım dışı özellik veya yetersiz host geçmişi karar kapsamını azaltır. Skor yokluğu negatif etiket değildir. |

Kaynaklar `apps/ingest/src/agnobet_ingest/normalize.py`, `apps/detector/src/agnobet_detector/engine.py`, `deploy/professional-live/soc_engine.py` ve `apps/ml/src/agnobet_ml/{features,infer,anomaly,drift}.py`.

**Birleştirme önerisi.** Aynı köken, sensör kapsamı, aktör, zaman ve hedef ilişkisi aranır. Zayıf IP kimliği, NAT veya zaman sapması varsa ilişki belirsiz kalır. İmza, davranış ve IOC ayrı gerekçeler taşır. Modelin aynı akıştan öğrendiği özellikler ikinci bağımsız teyit olarak kullanılmaz. `apps/correlator/src/agnobet_correlator/{rules,scoring}.py` ve `apps/correlator/tests/test_core.py` temel alınır. Windows loopback koşusunda aynı taramaya iki olay açılması, anonim ve açık kimlikleri birleştirmeden önce kapsam içi eşleme gereğini gösterir (`docs/reports/AGNOBET_PHASE4C_LIVE_LAB_ACCEPTANCE_TR.md`, bölüm 6). Yeni ilişki veya risk ağırlığı bu fazın dışında.

## Mevcut kanıtın taşıdığı karar

Bunlar önceki değerlendirme sonuçlarıdır. Bu fazda kayıtlı modeller yeniden eğitilmedi veya yüklenmedi. ML testlerinin küçük sentetik eğitimleri geçici dizinde çalıştı.

| Model / yöntem | Kayıtlı sonuç | Karar ve kaynak |
|---|---|---|
| LightGBM `flow-bro-2026.11.1` | 14 özellik, 344 ağaç, isotonic. Ocak testinde 432.772 akış, PR-AUC 0,774 (%95 aralık 0,759–0,790), ROC-AUC 0,998. Eşik 0,619 ile P 0,712, R 0,739, F1 0,725, FPR %0,24, Brier 0,0034 ve ECE 0,0021. | PR-AUC kapısı 0,80. Kalibrasyondaki 0,95 precision hedefi başka güne taşınmadı. Bro satırlarının %47'si etikete eşlenmiş. 2015 test ağı ve yeni Zeek arasında eşdeğerlik açık. `docs/ml/model-card.md`, `docs/ml/evaluation-protocol.md`. |
| LightGBM `flow-csv-2026.11.1` | PR-AUC 0,933. Saldırı akışında IP bayt uyumu %16. | Argus ve Zeek sayacı farklı. Yüksek test skoru uyumsuz girdiyi düzeltmez. `docs/ml/feature-contract.md`, `docs/ml/model-card.md` ve `apps/ml/src/agnobet_ml/parity.py`. |
| CICIDS2017 PortScan LightGBM | Ayrı çalışmalarda 55/71 pozitif, 0/365 FP, makro F1 0,9258. 16 tam akış özelliği. | Aynı Cuma ve laboratuvar. Yeni ağ kanıtı eksik. `docs/reports/V1_CICIDS2017_GENERALIZATION_TR.md` ve `deploy/professional-live/cicids2017_generalization.py`. |
| CTU-13 botnet ve çok ağ denemeleri | CTU-13→2018 AUC 0,4707, FPR %48,75. Ayrı çok ağ deneyinde M2 recall %13,88, M3 %2,91. Yalnız benign ağları ayırma AUC'si 0,9934. | Kaynak ağ öğrenilebilir. Aileler arasında bazı özelliklerin yönü değişiyor. Bloke. `deploy/professional-live/live_ids.py`, `docs/reports/V1_MULTINET_AI_FINAL_ACCEPTANCE_TR.md`, `docs/evidence/threat-detection-phase5b/botnet-domain-shift.json`. |
| Hedefe göre DDoS | 3,1596 sabit eşik. C0 Cuma DDoS 64/69, Çarşamba DoS 4/72, HOIC 648/692, LOIC-UDP 409/409 pencere. | Farklı kampanyalardaki sonuçlar tek recall altında birleştirilmez. Gölge. `docs/evidence/ddos-false-positive/experiments.json`, `docs/evidence/threat-detection-phase5b/ddos-c0-c3-comparison.json`. |
| Host robust z | Sentetik F1 0,73. Geçmiş 12–168 temiz saat, z eşiği 3,5. | Açıklanabilir ilk referans. Ortak adresler ve soğuk başlangıçta çekimser. `apps/ml/config/host-anomaly.toml`, `docs/ml/model-card.md`. |

## Yöntem seçimi

- **LightGBM** aynı özellik sözleşmesinde birincil araştırma referansı. Sınıf ağırlığı yalnız eğitimden, erken durdurma ayrı doğrulamadan gelir. İkili modelden saldırı ailesi çıkarılmaz.
- **Random Forest** bağımsız bir aile ve ağ ayrımı sağlanırsa sınırlı derinlikte karşılaştırma. Ağaç sayısı, çıkarım maliyeti ve kalibrasyon farkı kaydedilir. **XGBoost** aynı tablosal veride ikinci boosting uygulaması olur. Mevcut kayma ve eşlik sorunu çözülmeden yeni deney maliyetini haklı çıkaran kanıt yok.
- **Robust host baselines** kısa ve yorumlanabilir ilk yaklaşım. `research/detection/peer_baseline.py` aynı sensör, host ve hizmet için son 12–168 onaylı, kesintisiz saatten farklı iç hedef sayısını değerlendirir. `z = 0,6745 × (log1p(n) − medyan) / max(MAD, 0,25)`. En az beş yeni hedef ve z ≥3,5 ise inceleme adayı. Eşikler hipotezdir. Tam saat, kurulmuş iç bağlantı, kararlı takma ad ve kapsam doğruluğu girdiyi hazırlayan araştırmacının sorumluluğundadır. Çıktı yalnız bellekte. Gerçek kötüye kullanım başarımı bilinmiyor.
- **Isolation Forest** yeterli temiz dönem ve farklı host rolleri oluşunca çok değişkenli ek değer için denenebilir. Aynı FP/saat bütçesinde ek recall, kapsam ve bellek maliyeti karşılaştırılmalı. **Autoencoder** için temsil edici temiz veri, bağımsız cihazlar, yeniden yapılandırma hatası kalibrasyonu ve kaynak bütçesi eksik. Bu dört alternatif eğitilmedi.

## Kapılar ve izleme

1. `apps/ml/config/flow-classifier.toml` ve `registry.evaluate_gates` PR-AUC ≥0,80, attack recall ≥0,50, FPR ≤0,01 ve `verified` veya `by_construction` eşlik ister. Parite yapılandırması 0,99. Kaydetme işlemi en fazla `validated` üretebilir.
2. `apps/api/src/agnobet_api/ml.py` içindeki `activation_blockers` doğrulanmış durum, veri kapıları, eşlik, geçmiş çalışma zamanı değerlendirmesi ve etkinleştirme sırasında artefakt bütünlüğü arar. Ayrı yönetici işlemi, denetim ve tek aktif model koşulu korunur. Çalışan veritabanındaki durum sorgulanmadı.
3. Windows `deploy/professional-live/model_lab.py::_ml_item` yerel doğrulanmış dosyalara sabit `validated` ve `dataset_gates_passed=True` döndürüyor. Aynı kayıtta `research_only` ve `live_feature_schema_mismatch` var. Bu alan ana kayıt defterindeki kapıların geçtiğine kanıt olamaz. `model_runtime.py` sınırları 256 MiB ve 7 sn, ölçülmüş tüketim değildir.
4. `apps/ml/src/agnobet_ml/drift.py` PSI <0,10 kararlı, 0,10–0,25 uyarı, ≥0,25 alarm düzeyi ve az satırda yetersiz veri bildirir. Ağ ve dönem bazında çekimserlik, eksik süre, eşik üstü pay, kalibrasyon ve FP/saat birlikte izlenmeli. Sapmada insan incelemesi gerekir. Otomatik eşik ayarı veya model terfisi yok.

[Deney protokolü](BENCHMARK_PROTOCOL.md) bağımsız değerlendirmeyi tanımlar. 84/84 Zeek hücresi yalnız iki sürümde aynı küçük fikstürü karşılaştırır. UNSW, Argus, Npcap veya yeni ağ eşliği için geçiş belgesi olarak kullanılamaz.
