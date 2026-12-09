# AğNöbet v1.0 — Phase 4M-A ardışık çevrimdışı analiz

**V1 PHASE 4M-A SEQUENTIAL PIPELINE IMPLEMENTED — REAL ENGINE ACCEPTANCE PENDING** · 3 Aralık 2026

Kullanıcı, düşük RAM için ardışık motor yürütmesinin geliştirilmesine ve sentetik kabule onay verdi. Phase 4M-A’da **134 PASS, 0 FAIL, 0 SKIP**. Gerçek motorlar ve canlı veri teslimi kabul kapsamı dışında. Varsayılan `analyze` çağrısı paralel yola gider. Açık `sequential` çağrısı güvenli gerçek adaptör sağlanıncaya kadar çalıştırma kapısında durur. [Kabul matrisi](V1_SEQUENTIAL_ENGINE_ACCEPTANCE_MATRIX.md) · [Gerçek motor hazırlığı](V1_PHASE_4MA_REAL_ENGINE_READINESS.md)

## Mevcut paralel sözleşme

| Katman | Kodda doğrulanan davranış |
| --- | --- |
| Girdi ve run | `validate_pcap` PCAP/PCAPNG yapısını ve paket sınırlarını doğrular. Varsayılan azami girdi 64 MiB. Pipeline UUID4 run açar, `input/capture.pcap` kopyasını yeniden hash’ler ve PostgreSQL’e `running` kaydını ekler. |
| Sürüm ve süreç | Önce sürümler, sonra iki motor ayrı `asyncio.gather` ve `to_thread` gruplarında. Docker CLI liste argv ve `shell=False` ile çalışır. Run bazlı üç bind mount, ağ kapalı, salt okunur kök, non-root, yetenekler düşürülmüş, 256 PID, varsayılan 1 GiB ve 2 vCPU. Ana analiz timeout’u 300 sn, sürüm sorgusu 120 sn, timeout sonrası container adıyla 30 sn kill komutu. |
| Çıktı ve kısmi hata | `runs/<UUID hex>/suricata` ve `zeek` ayrı. `EngineResult` sürüm, durum, çıkış kodu, süre ve dosya başına satır sayısını döndürür. Sürüm hatası run’ı failed yapar ve yükseltilir. İki motor sonucundan biri başarısızsa normalizasyon ve Redis yayını başlamaz. `manifest.json` normal koşum sonu özeti. Eski çıktı dosyalarına yönelik kriptografik teslim kapısı bulunmaz. |
| Redis ve PostgreSQL | Mevcut normalizer iki olay listesini hazırlar. Producer Redis’e `schema_version`, `event_id`, `run_id`, `payload` ile yayınlar. Backpressure sırasında kısmi yayın mümkün. Consumer PostgreSQL’e conflict-ignore yazar. Yayımlanmış run, kalıcı sayı `expected_events` eşiğini karşıladığında `persisted` olur. |
| Detector, korelasyon, kanıt | Detector kalıcı PCAP run girdilerini `observed_at, id` sırasıyla okur. Correlator, PostgreSQL’de işlenmemiş DetectionSignal ve `correlation_processed` üzerinden ilerler. Vaka kanıtı, sinyal üyeliğinin event ID’leriyle gözlemlere bağlanır. |

[Pipeline](../../apps/ingest/src/agnobet_ingest/pipeline.py) · [Motor runner](../../apps/ingest/src/agnobet_ingest/engines.py) · [Redis](../../apps/ingest/src/agnobet_ingest/streams.py) · [Kalıcılık](../../apps/ingest/src/agnobet_ingest/persistence.py) · [Detector replay](../../apps/detector/src/agnobet_detector/replay.py) · [Correlator](../../apps/correlator/src/agnobet_correlator/worker.py)

## Ardışık yol ve CLI

```powershell
agnobet-ingest analyze .\capture.pcap --classification lab_fixture --engine-mode sequential
```

Ürün CLI’si uygun adaptör yokken çıkış **3** ve `sequential_runner_unavailable` verir. İlgili ortam override’ı çıkış **2** ile reddedilir. `--reuse-existing` yalnız paralel modda geçerlidir. O seçenek, mevcut PostgreSQL kilidi altında sınıflandırma ve hash eşleşmesine göre yayımlanmış veya kalıcı run’ı yeniden kullanır. Sentetik başarı, Python’daki `analyze_sequential` girişine açıkça sahte adaptör verilerek ve CLI yönlendirmesiyle doğrulandı. [CLI](../../apps/ingest/src/agnobet_ingest/cli.py) · [Sentetik kabul kodu](../../apps/ingest/tests/test_ingest_sequential.py)

Başarılı akış, salt okunur kaynaktan sınırlı kopya ve SHA oluşturur, kopyanın biçimini doğrular, tek ortak scope ile Suricata’yı çalıştırır ve süreç boşluğu ile dosya manifestini doğrular. Zeek sonrasında aynı doğrulamalar yapılır. İlk motorun kanıtı da yeniden okunur. İki sonuç birlikte kabul edilince mevcut normalizer’lar çağrılır. Dosya ölçüleri ve hash’ler normalizasyon sonrasında yeniden doğrulanır. Dönüş değeri yerel gözlemler ve `handoff.json` yolu içerir. Kalıcı yayın bu yürütme yoluna bağlı değildir. [Ardışık yürütme](../../apps/ingest/src/agnobet_ingest/sequential.py)

Run dizini UUID ile özel oluşturulur. `handoff.pending` aynı dizinde exclusive açılır, flush/fsync yapılır ve tek yeniden adlandırmayla görünür olur. Zorunlu dosya eksikliği, yanlış süreç sonucu, scope sapması, değişen veri, hatalı NDJSON/UTC, normalizer reddi, timeout veya belirsiz temizlik tamamlanmış teslimi engeller. Kalan ham çıktı denetim içindir. [Örnek atomik teslim](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/test-tmp/test_seq03_order0/runs/5a2cc586b15e42448631657837bf60d0/handoff.json) · [Güvenlik incelemesi](V1_SEQUENTIAL_PIPELINE_SECURITY_REVIEW.md)

## Run, capture ve olay kimliği

`capture_id` manifestte PCAP SHA-256 değeridir. Korelasyon domain’i mevcut `lab|real:pcap:<sha256>` sözleşmesini izler. Normalize edilen her olay engine, sürüm, olay türü ve engine olay kimliği mevcutsa onu, run ID, dosya, satır, satır SHA, PCAP SHA ve Suricata ruleset bilgisini taşır. Zaman UTC’ye çevrilir. Dedup aynı motor dosyasında tam satır hash’ine göre oluşur. UUID5 girdisi `run_id|engine|log_file|record_sha256` olduğundan aynı run ve aynı kaynak satırı aynı ID’yi üretir. Ayrı paralel/ardışık run’lar ayrı UUID4 alır ve gözlem ID’leri farklı olur. Vaka üyeliği alanları mevcut normalizer çıktısıyla uyumludur. Canlı üyelik ve servis replay kabulü bekliyor. [Normalizer](../../apps/ingest/src/agnobet_ingest/normalize.py) · [Domain çözümleme](../../apps/correlator/src/agnobet_correlator/store.py)

Sentetik PCAP **100 bayt, 1 paket**, SHA-256 `26c71b5d0fe938d841dc04927b7bb13d0fcd42af15f677456feb3ad16b44ac2a`. Her motorun iki aynı kayıt içeren dosyası bir gözlem ve bir duplicate üretti. Tekrar koşumunda dosya hash’leri ve satır pointer’ları eşleşti. Tarihsel RC2 referansı **711 Suricata / 619 Zeek / 1.330 gözlem / 16 tespit / 3 vaka**. [Sentetik manifest](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/test-tmp/test_seq03_order0/runs/5a2cc586b15e42448631657837bf60d0/handoff.json) · [RC2 matrisi](V1_RC2_TEST_MATRIX.md)

## Koruma denetimi

| Kaynak | Önce ve sonra |
| --- | --- |
| Git | `main`, HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`, index boş. Başta izlenen ağaç temizdi. Önceden var olan untracked yollar korundu. |
| Canlı PostgreSQL | Salt okunur sorgu **17.6 / `0011`**. |
| Canlı Redis | Binary **8.4.8**. R9C credential volume, salt okunur /run mount’u ve önce/sonra container parmak izi eşleşti. Redis ACL işlev testi ayrı kabul kapsamı. |
| Docker | **25 container, 24 network, 48 volume** ve envanter parmak izleri eşit. Kapsam diğer projeleri ve iki rollback volume’ü içerir. |
| RC2 ZIP | `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`. |
| Golden PCAP | `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa`. Yalnız hash kontrolü. |
| Model ve yedekler | Sekiz model ve iki şifreli 4K/4K-T yedek SHA-256 özeti birebir eşleşti. |

[Başlangıç kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/protection-before.json) · [Bitiş kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/protection-after.json) · [Eşitlik ve R9C mount kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/protection-comparison.json)

Çalışma ağacı teslimi bir izlenen CLI diff’i, yeni `sequential.py`, yeni `test_ingest_sequential.py` ve dört rapordan oluşur. CLI ve yeni mod için mypy, değişen Python dosyaları için Ruff ve format kontrolü geçti. Test, ürün ve altyapı kanıtı yukarıdaki repo dışı QA dizinindedir. [Kabul matrisi](V1_SEQUENTIAL_ENGINE_ACCEPTANCE_MATRIX.md)
