# DETECT-01A · ML araştırma hazırlığı (AI-01 öncesi)

**Model eğitimi, aktivasyonu veya yeni veri indirmesi yapılmadı.** Bu belge mevcut deneysel LightGBM modellerinin özellik şemalarını, canlı trafik uyumsuzluğunu ve kayıtlı sonuçlarını derler. Yeni ölçüm yoktur. Git dışı yerel dosyalar SHA-256 önekiyle anılır.

> **22 Aralık 2026:** Dördüncü şema `agnobet-live-window-v1` hazır. Eski modellerin uyumsuzluğu ve ML blokajı sürüyor. [AI_01_FEATURE_PIPELINE_REPORT.md](AI_01_FEATURE_PIPELINE_REPORT.md) · [AI_01_DATA_REQUIREMENTS.md](AI_01_DATA_REQUIREMENTS.md)

> **AI-01A, 22 Aralık 2026:** Dört araştırma modeli eğitildi. ML blokajı sürüyor. [AI_01A_TRAINING_REPORT.md](AI_01A_TRAINING_REPORT.md)

## Durum

| Alan | Durum | Dayanak |
|---|---|---|
| ML aktivasyonu | BLOCKED | `model_lab.ML_BLOCKERS = ["research_only", "live_feature_schema_mismatch"]` |
| ML'den sinyal | Kapalı | [ML doğrulama planı](ML_VALIDATION_PLAN.md) §1 |
| AI-01'e hazırlık | Kısmi | Özellik şeması ve sızıntı kuralları tanımlı. Bağımsız değerlendirme verisi eksik |

## Üç ayrı özellik şeması

| Şema | Özellik | Üretici | Kullanan model | Canlı kullanılabilirlik |
|---|---|---|---|---|
| `agnobet-flow-v1` | 14: süre, iki yön paket ve IP bayt, ortalama boyut, bayt hızı, yanıt payları, taşıma, servis, port sınıfı | Zeek `conn` (`apps/ml/src/agnobet_ml/features.py`) | `flow-bro-2026.11.1` (UNSW-NB15) | **Yok.** Windows canlı yakalama Zeek `conn` sayaçlarını ve `service` anlamını üretmez |
| `agnobet-pcap-flow-v1` | 16: taşıma, port sınıfı, süre (µs), iki yön paket ve IP bayt, min/maks/ortalama boyut, paket ve bayt hızı, SYN/FIN/RST/ACK | `deploy/professional-live/pcap_features.py` (PCAP ve Dumpcap ortak) | CICIDS2017 PortScan, CTU-13 botnet araştırma modelleri | **Tasarımda var**, kanıtı dar. Aynı çıkarıcı iki yolda çalışır |
| `agnobet-target-window-v1` / `-relative-v1` | Hedef başına 5 sn pencere: paket, hız, benzersiz dörtlü, görünür kaynak, protokol payları | `cicids2017_target_windows.py`, `ddos_relative_window.py` | İstatistiksel göreli kural, D1–D4 deneyleri | Gölge modunda çalışır, alarm sayacı sıfır |

**Şemalar arası eşleme yok.** `flow-v1`'in `service` ve Zeek `conn_state` tabanlı sayaçları `pcap-flow-v1`'de bulunmaz. `pcap-flow-v1` TCP bayraklarını ve min/maks boyutu içerir. Birinde eğitilmiş model diğerine taşınamaz.

### Canlı özellik kullanılabilirliği ve eşlik

- `pcap-flow-v1` eşliği yalnız yerel sentetik PCAP'ta ölçüldü: 5 akış, 3 vektör × 16 alan tam eşit, 2 akış yakalama sınırında çekimser (Git dışı `cicids2017-generalization-20261207/feature-parity.json`). 3 vektör canlı eşlik iddiası için yetersiz. Gerçek canlı akış sonu (TTL, kapanış, bellek sınırı) ile kayıt sonu farklıdır.
- `flow-v1` için `flow-csv-2026.11.1` eşlik kapısını geçemedi ve asla etkinleştirilemez. `flow-bro-2026.11.1` test PR-AUC 0,774, kapı 0,80.
- 128 bayt snaplen ile tam çerçeve eşliği CICIDS2017 hedef pencerelerinde `PASS` (`target-windows.json`). Bu pencere özellikleri içindir, akış modelleri için değil.

## Kayıtlı araştırma sonuçları

| Deney | Sonuç | Yorum |
|---|---|---|
| CICIDS2017 katı zaman bölmesi (Çarşamba geliştirme, Cuma açık alan) | `insufficient_independent_support`. İkili destek: eğitim 2.640/30, doğrulama 1.326/0, kalibrasyon 7.822/0, test 0/0 | Pozitif destek yok. Model değerlendirilemez (`strict-replay-split.json`, `c8a7d653…`) |
| CICIDS2017 PortScan | Aynı kayıt içi değerlendirme, `live_eligible: false` | Ağlar arası kanıt değil (`portscan-research.json`, `70651740…`) |
| Botnet M1: CTU-13 + 2018 eğitim, görülmemiş 2017 test | 663 botnet akışından 13 doğru, 28.680 benign akışta 85 FP | Ağlar arası duyarlılık çok düşük (`multinet_botnet_results.json`, `8e581a35…`) |
| Botnet M2: yalnız CTU-13 | 663'ten 65 doğru, 1.324 FP | Aynı |
| Kaynak kökeni denetimi | Benign CTU-13 ile 2017 akışlarını ayıran AUC 0,993 | Özellikler ağ kimliğini taşıyor. Veri seti kökeni sızıntısı riski |
| DDoS göreli D1–D4 | Hepsi `genuinely_new_test: false` | Daha önce incelenmiş verilerde. Bağımsız test sayılmaz |

## AI-01 için kurallar

1. **Etiket güvenilirliği.** CICIDS2017 yayıncı akış etiketlerinde düzeltme ihtiyacı DistriNet revizyonuyla belgelendi. Yayıncı etiketi, DistriNet etiketi ve zaman aralığı bağlamı ayrı etiket kaynakları olarak taşınmalı. Zaman aralığından türetilen pencere etiketi bağımsız pencere etiketi değildir.
2. **Eğitim ve test ayrımı.** Zaman, kampanya, kayıt ve ağ bazında bölme. Aynı PCAP, aynı beşli, aynı kampanya ve örtüşen pencereler tek bölümde. Sınırlarda gömme (CICIDS2017 deneylerinde 60 sn). Tekrarlanan float32 vektörleri bölümler arasında elenir (PortScan deneyinin eğitim bölümünde 910 tekrar vektör elendi).
3. **Sızıntı önleme.** Adres, port değeri, zaman damgası, dosya adı, senaryo kimliği ve etiket türetilen alan özellik olamaz (`features.LEAKAGE_EXCLUDED`). Benign veriden veri seti kökeni yüksek doğrulukla tahmin ediliyorsa ağlar arası iddia durdurulur. Bugünkü AUC 0,993. Sayısal sınır AI-01 ön kaydında kullanıcıyla belirlenmeli.
4. **Ağlar arası genelleme.** Eğitim ağı dışında, daha önce incelenmemiş en az bir test. Yeniden kullanılan test `genuinely_new_test: false` olarak kalır.
5. **Bağımsız değerlendirme.** Metrikler kural tarafındaki ön kayıtlı kapının aynısıyla: bağımsız etiket, ≥30 pozitif ve ≥30 negatif birim, ≥2 kayıt. PR-AUC yalnız sürekli skorla. Birimler (akış, pencere, epizot) ayrı tablolarda.
6. **Canlı eşlik.** Eğitim ve çıkarım aynı `pcap_features` fonksiyonunu çağırır. Eşlik kapısı (≥%99) gerçek kayıt ve yerel canlı yakalama karşılaştırmasıyla ayrıca geçilir. Sentetik 3 vektör yetmez.

## Eksik veri ve öneri (indirilmedi)

Öncelik, yeni veri indirmeden önce yerelde var olanı tüketmektir.

| Veri | Durum | Boyut | Lisans | Bilimsel gerekçe |
|---|---|---|---|---|
| CSE-CIC-IDS2018 DDoS kurban kayıtları (`abc-botnet-ddos-20261207/paket_c_2018_ddos`) | **Yerelde var**. 5 sn pencerelerde bağlam etiketi: HOIC 692, LOIC-UDP 409, benign 6.344 (`paket_c_windows.json`, `46b5918a…`) | 2,3 GiB sıkıştırılmış | CIC kullanım koşulları, atıf gerekir. Yeniden dağıtım ayrıca doğrulanmalı | DETECT-01B kural kapısı için yeterli birim içerebilir. Önce daha önce incelenmiş olduğu ve görünür kaynakların en çok 14 olduğu dikkate alınmalı |
| CIC-DDoS2019 | İndirilmedi | Onlarca GB PCAP, indirmeden önce kaynakta doğrulanmalı | CIC kullanım koşulları | Yansıtma ve sömürü DDoS'unda gerçekten çok kaynaklı görünüm. Dağıtık kuralın 20 kaynak koşulunu sınayabilecek kamuya açık bir aday |
| Kullanıcıya ait izole lab benign ve saldırı kayıtları | Yok | Saatlik kayıt yüzlerce MB | Projeye ait | Ağlar arası ve gerçek Windows uç görünümü. Ön kayıtlı lab planı gerekir |

Boyut ve lisans indirmeden önce yayıncı sayfasından doğrulanmalı. Kullanıcı onayı olmadan indirme yapılmaz.
