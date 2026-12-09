# AğNöbet v1.0 — Phase 4M-A3.2-P düşük bellekli pilot hazırlığı

**V1 PHASE 4M-A3.2-P RUNTIME PREPARATION ACCEPTED — REAL MOTOR PILOT STILL PENDING** · 3 Aralık 2026

Kullanıcı kod, statik/sentetik doğrulama ve sınırlı iki Python prosesli lease yarışına onay verdi. **336 PASS, 0 FAIL, 0 SKIP** ve ayrı **TWO-PROCESS VERIFIED**. Gerçek Docker container lifecycle, motor çalıştırma, canlı DB/Redis yazısı, Golden PCAP replay ve Phase 4N/4O kapsamın dışındaydı. [Test ve kaynak kanıtı](V1_RUNTIME_BRIDGE_QUOTA_LEASE_ACCEPTANCE.md)

## Tasarım ve mevcut ürün

A3.1 `HostResources`, `VmResources`, `PilotAuthorization` ve `assess_pilot` yeniden kullanılıyor. A3.1 platform/transport, A2 engine adapter, `EngineResult`, normalizer, A ardışık koordinatörü ve CLI önceki kaynak yollarında. Yeni doğrulama modülleri mevcut arayüzleri tüketiyor. Hazırlık fonksiyonu, ürün çalıştırma girişine bağlanmadı. Varsayılan `analyze` paralel. Açık `--engine-mode sequential` çıkış **3** ve `sequential_runner_unavailable` döndürüyor. [A3.1 sağlayıcı](../../apps/ingest/src/agnobet_ingest/docker_platform.py) · [Salt okunur taşıma](../../apps/ingest/src/agnobet_ingest/docker_transport.py) · [CLI](../../apps/ingest/src/agnobet_ingest/cli.py)

| Alan | Teslim | Durum |
| --- | --- | --- |
| Docker Desktop / WSL | Tek kullanımlık challenge ve imzalı guest sample, Windows ve guest saatleri arasında ölçüm aralığı, daemon/context/endpoint/boot/namespace ve filesystem kimliği bağlama. | MOCK VERIFIED. Gerçek collector komisyonlanmadı. |
| Hard disk kotası | Inspect + kernel mount eşliği, pozitif hard byte/inode kanıtı, read-only PCAP ve root, private output, bütçeli tmpfs ve cleanup. | MOCK VERIFIED. **REAL_QUOTA_ACCEPTED = FALSE**. |
| Lease | OS exclusive lock, daemon’a kanonik slot, imzalı ve atomik state, run UUID, PID/start, nonce, engine ve container ID. Belirsiz launch ve crash sonrası kalıcı karantina. | **TWO-PROCESS VERIFIED** ve sentetik doğrulama. |
| Admission | Taze bridge, kaynak bütçesi, scope’a bağlı quota ve lease, orphan yokluğu, image ve policy kanıtı. | Hazırlık kararı sentetik. **RUNTIME_PILOT_ALLOWED = FALSE**. |

İki gerçek QA worker’ı normal dışlayıcılığı, ortak bariyer yarışını ve crash sonrası karantinayı doğruladı. Windows GUI-subsystem CPython kullanılarak Job bildirimleri iki kabul edilen PID, iki çıkış ve sıfır etkin süreç gösterdi. Gerçek Docker/WSL kernel davranışı Windows lease testinden çıkarılmadı. [İki proses kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/two-process-result.json) · [Güvenlik incelemesi](V1_RUNTIME_PREPARATION_SECURITY_REVIEW.md)

## Koruma ve çalışma ağacı

- `main`, HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`, boş index. Başlangıçtaki **74** çalışma ağacı dosyası hash karşılaştırmasını geçti. A/A2/A3.1 değişiklikleri bu karşılaştırmaya dahil.
- **25 container, 24 network, 48 volume** ve rollback volume kayıtları bu görevin başlangıç/bitiş anlarında eşleşti. Container envanter hash’i bir önceki fazın kapanış kaydından farklıydı ve A3.2-P başlangıcında ayrı kaydedildi. Canlı PostgreSQL ve Redis container metadata’sı eski gözlemle de eşleşti. Postgres **17.6 / `0011`**, Redis **8.4.8 / R9C** için son doğrudan servis kanıtı önceki fazlardan. Bu fazda servis sorgusu yerine salt okunur Docker metadata kullanıldı.
- RC2 ZIP SHA-256 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`. Golden PCAP SHA-256 `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa`. Sekiz model ve iki şifreli 4K/4K-T yedeği başlangıç/bitiş hash’inde eşleşti.

[Başlangıç manifesti](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/protection-before.json) · [Bitiş manifesti](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/protection-after.json) · [Koruma karşılaştırması](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/protection-comparison.json)

Diff, üç yeni üretim modülü, iki yeni test/QA helper dosyası ve dört Türkçe rapordan oluşur. Ruff ve format kontrolleri beş Python dosyasında, mypy üretim modüllerinde Windows ve Linux hedeflerinde geçti. QA yürütücüsü, vaka logları, Job bildirimi, dosya hash’leri ve rapor hash’leri özel repo dışı QA dizinindedir. [Önce/sonra teslim hash’leri](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/deliverable-sha256.json)

Tam laboratuvar için **6 GiB** kapısı geçerli. Doğrulanmış gerçek attester ve quota enforcement, önce ayrı yetkilendirilmiş A3.2 pilotunun giriş kapısıdır. [A3.2 gerçek pilot hazırlığı](V1_PHASE_4MA32_REAL_PILOT_READINESS.md)
