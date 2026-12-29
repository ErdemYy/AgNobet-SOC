# PAR-007 · Tespit ve model durumları

Kapsam Windows standalone. Aşağıdaki Python dosyaları `deploy/professional-live/` altındadır. Bu belge iç kararları tarif eder. Dış API için alan eklenmedi.

## Alarm izni ve kanıt

`live_ids.py::DETECTORS` yetki kaynağıdır. `detector_state` bu kaydı okur. `matrix()` dışarıya derin kopya verir. `live_alerts.py::AlertEngine.ingest` izin ve kapı bilgisini gelen sinyalden devralmaz.

| Kavram | Kaynak ve yorum |
|---|---|
| Araştırma | `gate=research_only` CICIDS2017 PortScan modelinin durumudur. CTU-13 ve iki canlı motor `blocked`. Bilinmeyen kimlik kapalı kabul edilir. |
| Gölge | `shadow_ready` ve kapalı izin, hedefe göre DDoS kuralı için gölge kabiliyetini ifade eder. Fiili çalışma için oturumda `ddosShadow` ve pencere kanıtı gerekir. Alarm deposundaki `shadow` kararı tek başına çalışma kanıtı sağlamaz. |
| Alarm izni | `liveAlert` sekiz deterministik adayda açık. Port taraması, kimlik doğrulama hızı, DNS anomalisi, periyodiklik, dışa aktarım hacmi, tek kaynaklı SYN, UDP/ICMP ve dağıtık yük. Eşikler ve yetki listesi korundu. |
| Laboratuvar | `historicalLabScenario` ve `evidenceBasis` ayrı. [İzole loopback kaydı](../../evidence/attack-lab/ATTACK_LAB_RESULTS_2026-12-14.md) v1.6.0’a ait. UDP sonucu ICMP’ye aktarılmaz. Yeni derleme için otomatik kabul yok. |
| Fiziksel doğrulama | `acceptance.liveVerified` tüm kayıtlarda false. Kaynak adı, laboratuvar başarısı ve olay açılması bu alanı değiştirmez. |
| Çekimserlik | `dataQuality.status` ok dışında veya eksikse izinli sinyal `abstained`. UDP/ICMP geçmişi ve eksik gözlem gibi koşullar sinyalden önce de çekimserliğe yol açabilir. |

Kaynak kontrolü önce gelir. `lab_simulation` reddedilir. `offline_replay`, `lab_live` ve `live` sayaçları ayrıdır. Aynı kaynakta aynı kanıt tekrar işlenmez. Sonra izin, kalite, birleştirme, bekleme süresi, bastırma ve hız sınırı uygulanır. Yalnız `alerted` yeni alarm sayılır. `merged` açık alarmı günceller.

UDP/ICMP metni artık görünen adresten gelen paket sayısını ve doğrulanmamış aday durumunu bildirir. `metrics.shadowOnly=false` güncel politikayla uyumludur. Eski V1 parmak izi hesabında sunum bayrağı sabit true olarak yer alıyordu. `LiveIdsPipeline.emit` yalnız kimlik hesabında aynı kodlamayı korur. Bu sayede sunum düzeltmesi aynı kaydı yeni kanıt gibi göstermez. Eski sinyal ve alarm dosyaları yeniden yazılmaz.

## Model Lab

| Kontrol | Kaynak | Sonuç |
|---|---|---|
| Bütünlük | `model_lab.verified` izin listesi, yol, boyut, sabit SHA-256, manifest ve şema | Doğrulanamayan paket liste ve sağlık sayımına girmez. |
| Araştırma ölçümü | Sabit raporun ayrılmış test bölümü | Eğitim tekrarlanmadı. Raporun bulunması kabul anlamına gelmez. |
| Veri seti ölçütleri | `research_checks` ve `apps/ml/config/flow-classifier.toml` | PR-AUC ≥ 0,80, attack recall ≥ 0,50, FPR ≤ 0,01. |
| Özellik eşliği | Windows profilinde `live_feature_schema_mismatch` | İki model için de başarısız. |
| Birleşik kabul | `apps/ml/src/agnobet_ml/registry.py::evaluate_gates` | `dataset_gates_passed` sayısal üç koşulla birlikte eşliği de gerektirir. İki kayıt `experimental`. |
| Aktivasyon | `apps/api/src/agnobet_api/ml.py::activation_blockers` ve Windows `ML_BLOCKERS` | Ana API’de doğrulama, eşlik ve çalışma zamanı kanıtı gerekir. Windows’ta `research_only=true`, `activated_at=null`, çıkarım kapalı. |

Windows paketi ana ML modülünü içe aktarmaz. Sayısal eşikler değişirse iki profili birlikte kontrol et. [Çapraz profil testleri](../../../research/detection/tests/test_runtime.py) sınır değerlerini ve sağlanan sabit raporları gerçek `evaluate_gates` fonksiyonuyla karşılaştırır. `ml_models`, `ml_model_detail` ve `LocalSocStore.ml_health` mevcut durum sözlüğünü kullanır. Kalıcı alanlar, yetki, şema ve aktivasyon uçları değişmedi.

## Ölçüm yorumu

[Kalite sözleşmesi](CAPTURE_QUALITY_CONTRACT.md) V3 gözlem ve pencere sürelerini tanımlar. Eski `falseAlarms` alanı varsayılan olağan trafikte işaretli pencere sayısıdır. Bu alanı doğrulanmış yanlış alarm sayısı olarak kullanma. `ValidationStore.aggregate` kabul kararına `assumed_benign` işaretiyle gider. `decide_gate` bağımsız etiket eksikliğini bildirir ve hiçbir kapıyı değiştirmez.
