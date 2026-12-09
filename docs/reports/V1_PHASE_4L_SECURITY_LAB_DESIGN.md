# AğNöbet v1.0 — Phase 4L güvenlik laboratuvarı tasarımı

**V1 PHASE 4L SECURITY LAB DESIGN READY FOR REVIEW**

1 Aralık 2026 · `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5`. Karar, kaynak ve tarihsel kabul kanıtı üzerinden tasarımın incelemeye hazır olduğunu belirtir. Bu fazda laboratuvar, servis, trafik, paket yakalama, test ve bakım çalıştırılmadı. Dört Markdown raporu dışında çalışma ağacına yazılmadı.

| Başlangıç kararı | Phase 4L kaydı |
| --- | --- |
| Redis 8.4.8 / R9C | Önceki fazlarda kabul edildi. [RC2 matrisi](V1_RC2_TEST_MATRIX.md) · [Canlı geçiş kaydı](V1_REDIS_848_CUTOVER_EVIDENCE.md) |
| PostgreSQL 17.6 / Alembic `0011`, Phase 4K-T | Canlı `0012` ertelendi. RAM güvenlik kapısı nedeniyle **BLOCKED**. [4K-T raporu](V1_PHASE_4KT_POSTGRES_MAINTENANCE_REPORT.md) |
| Phase 4G | Bağımsız Windows ortamı bulunmadığı için **BLOCKED**. [4G raporu](V1_PHASE_4G_REPORT.md) |
| RC2 / resmî v1.0 | Yerel sentetik demo **GO**. Resmî v1.0 **NO-GO**. [RC2 açık kapıları](V1_RC2_OPEN_ISSUES.md) |
| Phase 5C / production | **BLOCKED** / **NO-GO**. [5C hazırlık raporu](phase-5c-production-readiness.md) |

## Doğrulanan ürün mimarisi

```mermaid
flowchart LR
    P[Yetkili yerel PCAP] --> V[Yapı doğrulama ve SHA-256]
    V --> S[Suricata EVE]
    V --> Z[Zeek JSON]
    S --> N[NetworkEvent normalizasyonu]
    Z --> N
    N --> R[Redis network events]
    R --> O[Persister]
    R --> D[Detector]
    O --> DB[PostgreSQL]
    D --> DB
    DB --> C[Correlator]
    C --> DB
    DB --> A[Yetkili ve yerel API]
    A --> U[SOC ve Yörünge]
    DB --> M[ML araştırma kayıtları]
```

- Yerel PCAP yolu CLI üzerinden çalışır. Validator boyut ve dosya yapısını denetler, paketleri sayar ve SHA-256 çıkarır. Pipeline girdi kopyasını tekrar hash’ler, yeni run ID açar, motor sonuçlarını ve kanıt yollarını kaydeder. Run manifesti motor/sürüm, ruleset, normalizasyon ve yayın durumunu bağlar. Offline motorlar ağsız, salt okunur kök, yetki düşürme ve sınırlandırılmış kaynaklarla çalışır. `analyze_pcap` iki motoru paralel başlatır. [CLI](../../apps/ingest/src/agnobet_ingest/cli.py) · [Validator](../../apps/ingest/src/agnobet_ingest/pcap.py) · [Pipeline](../../apps/ingest/src/agnobet_ingest/pipeline.py) · [Motor çalıştırıcısı](../../apps/ingest/src/agnobet_ingest/engines.py)
- `agnobet:network-events:v1` mesajı `schema_version`, `event_id`, `run_id`, `payload` taşır. Persister ve detector `persisters` ve `detectors` gruplarında bağımsız tüketir. Teslim tekrar edebilir. ACK kalıcı etki veya tanımlı dead-letter işlemini izler. PEL, lag ve iki DLQ birlikte izlenir. Correlator kalıcı tespitleri PostgreSQL’den işler. [Stream sözleşmesi](../../apps/ingest/src/agnobet_ingest/streams.py) · [Detector worker](../../apps/detector/src/agnobet_detector/worker.py) · [Correlator worker](../../apps/correlator/src/agnobet_correlator/worker.py)
- PostgreSQL `analysis_runs`, `network_observations`, `detection_signals`, detector checkpoint/geç olay kayıtları, `incidents`, `incident_signals` ve correlation state tutar. Normalizasyon ID’si run, motor, log ve satır hash’ine bağlıdır. `--reuse-existing` aynı sınıflandırma/hash için yayınlanmış run’ı yeniden kullanabilir. Aynı akış girdisinin yeniden teslimi, detector replay ve seçenek olmadan yeni run açılması farklı durumlar olarak ölçülür. [Telemetry modelleri](../../apps/api/src/agnobet_api/telemetry_models.py) · [Detection modelleri](../../apps/api/src/agnobet_api/detection_models.py) · [Incident modelleri](../../apps/api/src/agnobet_api/incident_models.py) · [CLI tekrar kullanımı](../../apps/ingest/src/agnobet_ingest/cli.py)
- Sensör güven modelinde kayıtlı kimlik, credential ve run grant sınırı vardır. Kontrollü mTLS laboratuvar yolu TLS peer kimliğini sertifikaya ve sensöre bağlar. Inbox scope, engine, hash, boyut ve tekrar sınırlarını denetler. Yerel offline PCAP akışı bu taşıma yolundan ayrıdır. Demo için public alım veya mTLS enrollment gerekmiyor. [Sensör güveni](../architecture/sensor-trust.md) · [Alım ve heartbeat](../architecture/sensor-ingestion-and-heartbeat.md) · [mTLS kararı](../adr/ADR-013-controlled-mtls-sensor-ingestion.md) · [Inbox testleri](../../apps/api/tests/test_sensor_inbox.py)
- SOC yüzeyleri Overview, Telemetry, Detections, Incidents, Yörünge, Sensors ve ML sayfalarında bulunur. Vaka kanıtı kalıcı sinyal ve gözlem ID’lerine, Yörünge soyut topolojiye dayanır. ML research/shadow inference `ml_inferences` kapsamındadır. Demo `research_only` etiketini açıklar, model çalıştırması veya durum geçişi gerektirmez. [SOC yolları](../../apps/web/src/app) · [Yörünge ADR](../adr/ADR-011-orbital-visualization.md) · [ML inference](../../apps/ml/src/agnobet_ml/infer.py) · [ML API](../../apps/api/src/agnobet_api/ml.py)

Yerel Suricata SID `9000001`, Zeek akış/DNS/SSH temelli kurallar, kural çiftleriyle vaka üretimi ve ID tabanlı Yörünge desteklenir. Genel HTTP anomali sınıflaması, her protokolde tekrar denemesi, ağ içi komşuluk değişikliği alarmı ve coğrafi saldırı takibi kapsam dışıdır. [Tespit matrisi](V1_DETECTION_CAPABILITY_MATRIX.md)

## Önerilen laboratuvar ağı

```mermaid
flowchart LR
    subgraph T[İnternet ve kampüs rotası olmayan özel segment]
        H[Zararsız temel trafik istemcisi]
        E[Test HTTP ve TCP servisi, isteğe bağlı yerel DNS]
        H --> E
        H -. pasif kayıt .-> P[Run sahibi kayıt mekanizması]
    end
    F[Önceden onaylanmış sentetik örnekler] --> K[Hash ve kaynak doğrulama]
    P --> K
    K --> X[Ağsız offline motorlar]
    X --> L[İzole ürün ve veri alanı]
    B[Loopback tarayıcı ve demo hesapları] --> L
```

VM seçilirse internal-only sanal switch, container seçilirse özel internal segment ve ayrıca doğrulanmış egress engeli öngörülür. Uçlara default gateway, host ağı veya yayımlanan hedef portu verilmez. Yerel DNS özyineleme/forwarding yapmaz ve yalnız test adlarına cevap verir. Pasif kaydedici yalnız bu segmenti görür, ağ ayrıcalığı uygulama veya analiz motorlarına taşınmaz. Offline motorların ağ erişimi kapalıdır. PCAP ve manifest aşamalar arasında kontrollü dosya aktarımıyla geçer. LAB-01, LAB-03 ve LAB-04 hazır sentetik kanıtla değerlendirilir. Segmentteki etkin trafik, onaylı zararsız temel kontroller ve HTTP canary ile sınırlıdır.

Mod A için `golden/<run-id>`, Mod B için `controlled/<run-id>` kanıt kökleri ve bağımsız PostgreSQL veritabanı/volume, Redis instance/volume, run dizini, proje adı, ACL hesabı ve browser profili ayrılır. Yerel demo API/BFF yalnız loopback’e bağlanır. Her modda kısıtlı ANALYST ve ayrı lab ADMIN tanımlanır. Kapsam dışı analist negatif kontrol içindir. Production veya canlı geliştirme verileri, sırları ve volume’leri kullanılmaz. Gerçek parola denemesi, DoS, zararlı yazılım, kampüs/başkasına ait sistemler ve public ingestion demo kapsamı dışındadır.

Kaynak manifesti çalıştırma kimliği, sahip etiketi, engine digest, config hash, volume/instance kimlikleri ve kanıt yolunu içerir. Gelecekteki otomatik temizlik yalnız manifest ve sahip etiketi eşleşen kendi geçici kaynaklarını durdurur. Paylaşılan kaynak, yol veya etiket uyuşmazlığında işlemi keser. Kanıt saklama ve yıkıcı volume silme için ayrı yetki sınırı uygulanır.

## Kaynak ve çalışma sırası

| Aşama | Eşzamanlı container | Önerilen planlama bütçesi |
| --- | --- | --- |
| Temel trafik ve pasif kayıt | 2, ayrılmış kayıt bileşeni gerekiyorsa en çok 3 | Toplam 1 vCPU ve 512–768 MiB, yalnız test segmenti. B için PCAP üst sınırı 8 MiB. |
| Tek motorlu offline ön doğrulama | 1 | 1–2 vCPU ve 1 GiB motor bütçesi. Motorlar ardışık çalışır ve sonraki fazda çıktı karşılaştırması yapılır. |
| Mevcut CLI ile uçtan uca import | 4 planlanan tepe, 2 veri servisi + 2 motor | Motor başına varsayılan 2 vCPU/1 GiB, ayrıca PostgreSQL+Redis için 1,5 GiB planlama payı ve yerel süreçler/host payı. Motorlar mevcut yoğun işlemlerle çakışırsa aşama ertelenir. |
| İnceleme ve demo | 2 veri container’ı, API/web/işçiler yerel süreç varsayımı | Veri servisleri için yaklaşık 1,5 GiB, API+web+tarayıcı için yaklaşık 2 GiB ek planlama payı. Yörünge yerine HTML kanıt yedeği hazır tutulur. |

Bu bütçeler ölçülmüş alt sınırlar değildir ve Docker Desktop/WSL ile işletim sistemi rezervi hariçtir. Gelecek go/no-go kontrolünde başlangıç için kararlı ≥6 GiB boş host RAM, dört uygun mantıksal CPU ve ≥2 GiB boş kanıt diski önerilir. Asıl kapı bir sonraki çalıştırmada pasif ölçüm, var olan iş yükü ve ayrılmış kaynakların doğrulanmasıdır. Mevcut CLI’nin paralel analizi ardışık ön doğrulamadan ayrı kapasite gerektirir. 4K-T’nin 2 GiB bakım eşiği bu tasarımın kapasite kanıtı sayılmaz. [Motor varsayılanları](../../apps/ingest/src/agnobet_ingest/config.py) · [Paralel analiz](../../apps/ingest/src/agnobet_ingest/pipeline.py) · [4K-T ölçümleri](V1_PHASE_4KT_POSTGRES_MAINTENANCE_REPORT.md)

## Uygulama sırası ve izinler

| Gelecek faz | Önkoşul ve kabul | Kullanıcı onayı |
| --- | --- | --- |
| 1. Lab altyapısı | Kaynak penceresi, sahiplik manifesti, özel segment ve loopback/egress sınırı incelenir. | VM/container/ağ/volume ve demo hesapları oluşturulmadan önce. |
| 2. Güvenli temel trafik | Segmentin kapsamı ve sadece lab hedefleri doğrulanır. Hazır sentetik örneklerin kökeni kaydedilir. | Zararsız lab trafiği ve pasif kayıt başlamadan önce. |
| 3. PCAP doğrulama | Boyut, format, kaynak, hash, sürüm ve motor digest doğrulanır. | Offline engine container’ları ve kanıt yazma alanı için. |
| 4. AğNöbet entegrasyonu | İzole veri alanı, disposable schema, kalıcı kayıt ve iki consumer group denetlenir. | Ayrı local servisler, şema kurulumu ve lab DB/Redis yazıları için. |
| 5. Demo otomasyonu | Test kartları ve sahiplik kontrolleri geçer. Otomasyon offline kanıt toplama, raporlama ve sahip olunan kaynakların kapanışıyla sınırlıdır. | Otomasyonun çalıştırılması ve yıkıcı temizliğin envanteri için. |
| 6. Akademik kanıt ve sunum | Mode, run ve hash etiketli kanıt paketi, yedek video, gerçek ekranın görsel kontrolü. | Dış paylaşım/yayın veya kayıt kapsamı için. |

Canlı servise erişim, config/secret değişikliği, restart veya PostgreSQL migration ayrı bir yazılı onay ve bakım penceresi gerektirir. Bu tasarımın izole uygulaması bunlara bağımlı değildir. Önerilen sonraki adım Phase 4L belge incelemesi ve ardından yalnız 1. faz için ayrı yetkilendirmedir.

## Açık riskler ve kabul kapsamı

RC2 fixture ile ayrıştırıcı fixture hash’leri ayrıdır. B modunda sayılar ölçülene kadar bilinmez. Küçük offline vektörlerin motor loguna dönüşümü, pencere kapanışı, Suricata/Zeek alan farkları, DNS cevap görünürlüğü, aynı domain içinde kimlik çözümleme ve düşük kaynak bütçesinde gecikme açık doğrulama maddeleridir. WebGL arızasında semantik liste ve kanıt erişimi ayrıca denenir. Bağımsız Windows, canlı `0012`, gerçek sensör PKI’sı ve üretim kabulü akademik gösterimden ayrı kapılardır.

LAB-01…04 ile negatif kontrollerin kabul adımları, donanım kısıtında uygulanacak sunum sırası ve kanıt teslimi diğer üç belgede yer alır. [Test kartları](V1_SECURITY_LAB_TEST_CASES.md) · [Akademik demo](V1_ACADEMIC_DEMO_PLAN.md) · [Tespit matrisi](V1_DETECTION_CAPABILITY_MATRIX.md)
