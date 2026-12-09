# AğNöbet v1.0 — Phase 4M-A3.1 platform sağlayıcısı

**V1 PHASE 4M-A3.1 PLATFORM PROVIDER IMPLEMENTED — REAL RUNTIME PILOT PENDING** · 3 Aralık 2026

Kullanıcı kod ve yalnız sentetik kabul için açık onay verdi. **273 PASS, 0 FAIL, 0 SKIP**. 88 yeni platform vakası ve önceki 185 regresyonun tamamı geçti. Gerçek Docker motoru veya container lifecycle çalıştırması yapılmadı. [Kabul matrisi](V1_PLATFORM_PROVIDER_ACCEPTANCE_MATRIX.md)

## Sağlayıcının mevcut hatta bağlanması

A2’deki `DockerPlatform` ve `SequentialAdapter` protokolleri, A3.1 sağlayıcısı ve lease sarmalayıcısıyla karşılanır. `reserve()` ortak platform lease’ini alır ve A2 adaptörünün aynı run için kendi kalıcı durum kaydını açmasına izin verir. A2’nin `EngineResult`, sahiplik, sıralama, NDJSON ve hash kontrolleri kullanılır. Birleşik `handoff.json`, mevcut `analyze_sequential` kapısından yayımlanır. Paralel `analyze` yolu mevcut Docker runner ve normalizer’ı kullanır. [A2 adaptör raporu](V1_PHASE_4MA2_SECURE_ENGINE_ADAPTER.md) · [A2 kodu](../../apps/ingest/src/agnobet_ingest/docker_sequential.py) · [A kodu](../../apps/ingest/src/agnobet_ingest/sequential.py) · [Paralel runner](../../apps/ingest/src/agnobet_ingest/engines.py)

İnceleme A2, A, B, 4M-L, 4M-R ve 4L tasarım/kabul raporlarını, CLI ve pipeline girişlerini, engine, PCAP ve test sözleşmelerini kapsadı. Ingest’e uygulanabilen ek repository `AGENTS.md` bulunmadı. [4M-A güvenlik incelemesi](V1_SEQUENTIAL_PIPELINE_SECURITY_REVIEW.md) · [4M-B kaynak kanıtı](V1_LOW_MEMORY_RESOURCE_EVIDENCE.md) · [4M-L tasarımı](V1_PHASE_4ML_LOW_MEMORY_LAB_DESIGN.md) · [4M-R kabulü](V1_PHASE_4MR_RUNTIME_ACCEPTANCE.md)

| Bileşen | A3.1 teslimi |
| --- | --- |
| Taşıma | Mutlak SHA-256 pin’li Docker binary ve sabit yerel Unix socket. Sınırlı stdout/stderr, süre ve iptal grubu. Gerçek komut izin listesi salt okunur. |
| Platform snapshot | Docker version/daemon ID, Linux, Desktop/native backend, runtime, rootless işaretleri, cgroup v2 ve controller seti. Digest ve image config ID’nin start öncesi taze eşliği. |
| Kaynak snapshot | Win32 fiziksel RAM, commit, CPU ve süreç working set probe’u. Daemon hostta ayrı Linux `MemTotal`/`MemAvailable`, controller ve disk. Ayrı host ve VM örnekleriyle uygulanabilirlik kararı. |
| Mount ve kernel | Üç bind için doğrulanmış yol ve hard kota kanıtı arayüzü. Full container ID ile PID/cgroup üyeliği. Memory, swap, CPU ve PID limitleri kernel verisiyle karşılaştırılır. |
| Lifecycle ve global lease | Süreli durum geçişleri, iki katmanlı lease, değişen lock için kalıcı karantina, taze sahiplikten sonra cleanup. A3.1 geçiş kaydına run, motor, container ID ve monotonik zaman girer. |
| Ürün kapısı | `--engine-mode sequential` çıkış **3** ve `sequential_runner_unavailable`. Mock admission kararı gerçek yürütmeyi etkinleştirmez. |

Win32 host ölçümünü Windows performans sayaçları sağlar. Linux controller okuması daemon’un kernel namespace’ine ait olmalıdır. A3.2 için host ve VM örneklerini aynı kabul saatine bağlayan güvenilir provider gerekir. [Microsoft süreç ve sistem bellek ölçümü](https://learn.microsoft.com/en-us/windows/win32/memory/memory-performance-information) · [Microsoft CPU sayaçları](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getsystemtimes) · [Güvenlik incelemesi](V1_PLATFORM_PROVIDER_SECURITY_REVIEW.md)

## Önce/sonra koruma

| Kaynak | Denetim |
| --- | --- |
| Git ve eski çalışma ağacı | `main`, HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5` ve boş index. Başlangıçtaki **67** izlenen değişiklik/izlenmeyen dosyanın hash’leri eşleşti. Phase 4M-A ve A2 kaynak ve raporları bu kapsama dahil. |
| Docker | Salt okunur metadata karşılaştırmasında **25 container, 24 network, 48 volume**, diğer proje parmak izleri ve rollback volume kayıtları eşleşti. |
| PostgreSQL ve Redis | PostgreSQL 17.6 imaj/container metadata’sı ile Redis 8.4.8 digest’i ve salt okunur R9C mount eşleşti. Binary/ACL ve Alembic `0011` son doğrudan kanıtları önceki fazlardan. A3.1 test süreci canlı servis bağlantısına gitmedi. |
| RC2 ZIP | `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277` |
| Golden PCAP | `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa` |
| Diğer dosyalar | Sekiz model artefaktı ve 4K/4K-T şifreli yedekler başlangıç/bitiş SHA-256 karşılaştırmasını geçti. |

[Başlangıç](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma31-0bb07fc0cf3248e59c5e3a5241a4a8b1/protection-before.json) · [Bitiş](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma31-0bb07fc0cf3248e59c5e3a5241a4a8b1/protection-after.json) · [Eşitlik ve yeni dosya hash’leri](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma31-0bb07fc0cf3248e59c5e3a5241a4a8b1/protection-comparison.json) · [Önceki canlı servis kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/protection-after.json)

## Çalışma ağacı teslimi

| Yeni Python yolu | Önce | Sonra SHA-256 |
| --- | --- | --- |
| `apps/ingest/src/agnobet_ingest/docker_platform.py` | Yeni | `2e7080e627eb345f168b2fdb585c32a0302aee8e8d5c67c9b03b665172872ef7` |
| `apps/ingest/src/agnobet_ingest/docker_transport.py` | Yeni | `fbfe95b58c9ac98a751e8984cb68213478340d910467125712f715ba022609fb` |
| `apps/ingest/tests/test_docker_platform.py` | Yeni | `8a29a5c4d69454deb806527caa3b7707f571e9b736957f3b06554b5e64e192c2` |

A3.1 diff’i üç yeni Python dosyası ve dört yeni rapor. Önceki izlenen CLI diff’i korunuyor. Ruff ve biçim denetimi geçti. Üretim modülleri Windows ve Linux hedeflerinde mypy kontrolünü geçti. QA yürütücü ve çıktılar repo dışında. [Kabul ve ölçüm](V1_PLATFORM_PROVIDER_ACCEPTANCE_MATRIX.md) · [A3.2 açılış kapıları](V1_PHASE_4MA32_RUNTIME_PILOT_READINESS.md)
