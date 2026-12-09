# Phase 4P-2 — Kalıcılık, güvenlik ve SOC kapsam denetimi

**WITH COVERAGE GAPS** · 3 Aralık 2026. 4P-1’deki C kaynak taslağı incelendi. Testler çalıştırılmadı. Eski RC2 gerçek kabulü ve 4M-B saf test kanıtı kendi kapsamlarında tutuldu.

## Kodda izlenen gerçek zincir

`validate_pcap` → paralel `pipeline.py`/motorlar → EVE/Zeek normalizasyonu → Redis Streams. Bu noktada **iki consumer grubu** bulunur. Persister gözlemleri PostgreSQL’e commit eder. Detector kendi tüketim ve checkpoint/replay yoluna sahiptir ve değerlendirmeyi kalıcı run/işlem durumuyla uzlaştırır. Correlator PostgreSQL’deki DetectionSignal satırlarından incident/sinyal üyeliği üretir. API canlandırma ve Incident query’leri üyelik ile kapsam koşullarını birlikte uygular. Next rewrite ile API’ye giden BFF üstünde liste, detay, delil ve Yörünge aynı kimlikleri gösterir. [Pipeline](../../apps/ingest/src/agnobet_ingest/pipeline.py) · [Detector](../../apps/detector/src/agnobet_detector/worker.py) · [Correlator](../../apps/correlator/src/agnobet_correlator/worker.py) · [API](../../apps/api/src/agnobet_api/visualization.py) · [BFF](../../apps/web/next.config.ts)

Ardışık yol aynı normalizer’ı kullanır, ancak ürün CLI kasıtlı olarak `sequential_runner_unavailable` ile durur. Koordinatörün sentetik handoff’u Redis/DB/SOC için kanıt değildir. UUID5, run ID, motor, log dosyası ve satır SHA’ya bağlı. Aynı koşu/satır sabit ID verir. Yeni run’ın aynı PCAP için ID’leri farklı olabilir. Capture domain ve replay/reuse sözleşmeleri ayrı katmanlardır. [Normalizasyon](../../apps/ingest/src/agnobet_ingest/normalize.py) · [Ardışık](../../apps/ingest/src/agnobet_ingest/sequential.py)

## Açık P0 kanıtı

- Son adayda Golden→motor→iki grup ve kalıcılık→exact ID ile API/BFF yetkisi→SOC birleşik kabulü **NOT_FOUND**. RC2’de 1.330/16/3 ve sıfır tekrar kaydı, 4P’de yeniden koşu yok.
- Persister DLQ akışı PostgreSQL başarısızlık kaydı, Redis `XADD` ve `XACK` için tek atomik işlem kullanmıyor. `pipeline(transaction=False)` mevcut. Karşılıklı servis arızasının bu sınırda tam DLQ eşliği ve tekrar etkisini kanıtlayan özel test **NOT_FOUND**. Geçerli mesajın başarı ACK’si commit sonrasında. Buradan bütün arıza türleri için sıfır kayıp veya exactly-once sonucu çıkmaz.
- Canlı `0012`, gerçek ardışık handoff tüketimi, hedef imajlar ve farklı bir Windows ortamında API–BFF kapsam/rol retleri için final kanıtı **NOT_FOUND**. API seviyesinde 401/403/kapsam dışı 404 için mevcut testler aşağıdaki matriste.

[Kalıcılık/Redis matrisi](V1_PERSISTENCE_AND_STREAM_TEST_MATRIX.md) · [RBAC/SOC matrisi](V1_RBAC_SOC_TEST_COVERAGE_MATRIX.md) · [Test seçimi](V1_TARGETED_REGRESSION_EXECUTION_PLAN.md) · [RC2 tarihsel kanıtı](V1_RC2_TEST_MATRIX.md)

