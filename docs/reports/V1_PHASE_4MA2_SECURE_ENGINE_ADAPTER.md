# AğNöbet v1.0 — Phase 4M-A2 güvenli Docker motor adaptörü

**V1 PHASE 4M-A2 SECURE ENGINE ADAPTER IMPLEMENTED — REAL RUNTIME ACCEPTANCE PENDING** · 3 Aralık 2026

Kullanıcı adaptör geliştirmesine ve sentetik kabule onay verdi. **185 PASS, 0 FAIL, 0 SKIP** sonucunun 51’i yeni mock Docker vakası ve 134’ü Phase 4M-A regresyonu. Gerçek motor, container lifecycle ve veri teslimi kabulü ayrı faza bağlıdır. [Kabul matrisi](V1_DOCKER_ENGINE_ADAPTER_ACCEPTANCE_MATRIX.md)

## İncelenen kaynak ve uyumluluk

Phase 4M-A raporu, matris, güvenlik incelemesi ve gerçek motor hazırlığı ile Phase 4M-B, 4M-L, 4M-R, 4L ve RC2 kanıtları incelendi. Kaynak incelemesi CLI, paralel engine runner, ardışık handoff, PCAP doğrulama, normalizer ve mevcut testleri kapsadı. Repo kökünde ingest için bir `AGENTS.md` bulunmadı. Önceki Phase 4M-A çalışma ağacı dosyaları hash karşılaştırmasına dahil edildi. [4M-A raporu](V1_PHASE_4MA_SEQUENTIAL_PIPELINE_REPORT.md) · [4M-R raporu](V1_PHASE_4MR_RUNTIME_ACCEPTANCE.md)

| Katman | Varsayılan paralel runner | Yeni ardışık adaptör |
| --- | --- | --- |
| İmaj ve sürüm | `agnobet-suricata:8.0.8-runtime`, `agnobet-zeek:9.0.1-runtime`. Açık etiket doğrulaması. Sürüm için ayrı `-V` veya `--version` container sorgusu. | Sabit engine deposu, sağlanan `sha256` manifest digest’i, image config ID ve doğrulanmış sürüm. Local image inspect eşliği, `--pull never`. Sürüm bilgisi platform provizyonundan gelir. |
| Python ve Docker | Liste argv, `shell=False`, `docker run --rm`, iki paralel sürüm sorgusu ve iki paralel analiz. | Aynı normalizer ve `EngineResult` kullanılır. Tek `DockerPlatform` sınırı liste argv, süre ve cevap bütçesini taşır. Fake transport ile create/inspect/start/wait/kill/rm/ls işleyişi sınandı. |
| Isolation ve sınırlar | Ağ kapalı, salt okunur kök, non-root, capability drop, üç bind, 256 PID. Varsayılan 1 GiB, 2 vCPU ve 300 sn. | Aynı motor komutları ve UID:GID. 512 MiB, swap kapalı, 1 vCPU, 64 PID, 120 sn. Yapılandırma ve cgroup v2 geri okuması zorunlu. Özel scratch ve kota kapıları. |
| Sahiplik ve temizlik | Run bazlı container adı. Timeout’ta adla kill. Başarı için çıkış kodu ve Suricata EVE dosyası kontrolü. | Run, PCAP SHA, engine, nonce, imaj kimliği ve tam 64 haneli container ID karşılaştırılır. Kill ve rm’den önce taze sahiplik denetimi. ID ile kaldırma, all-state yokluk ve kaynak serbestliği kanıtı. |
| Çıktı | Run başına motor dizini, satır sayısı ve `EngineResult`. | Aynı `StageResult` ve handoff sözleşmesi. Çıktı allowlist, hash, boyut, kaynak kimliği, UTC ve sayım denetimleri. |

[Paralel runner](../../apps/ingest/src/agnobet_ingest/engines.py) · [Ayarlar](../../apps/ingest/src/agnobet_ingest/config.py) · [Ardışık adaptör](../../apps/ingest/src/agnobet_ingest/docker_sequential.py)

## Yürütme ve teslim

Daemon başına ortak özel lease kökünde atomik dizin rezervasyonu yapılır. Mevcut stale lease veya adaptör etiketli orphan ilerlemeyi kapatır. Her create öncesi benzersiz run, engine ve nonce girişimi diske yazılır. Create yanıtından sonra tam ID kaydedilir. Kimlik belirsizliğinde otomatik temizlik yerine karantina uygulanır.

Suricata doğrulanmış exit ve cleanup aşamalarını tamamlar. Adaptör mevcut manifest denetimini çalıştırır ve Zeek öncesinde Suricata çıktı hash’ini tekrar karşılaştırır. Zeek de aynı aşamalardan geçer. Mevcut `analyze_sequential` koordinatörü iki çıktıyı yeniden doğrular, normalizasyonu çalıştırır ve `handoff.json` dosyasını atomik yayımlar. Run/capture ID, PCAP SHA, domain, normalize olay kimliği ve kayıt kaynağı Phase 4M-A sözleşmesini izler. [Handoff kodu](../../apps/ingest/src/agnobet_ingest/sequential.py) · [Normalizer](../../apps/ingest/src/agnobet_ingest/normalize.py)

`--engine-mode sequential` ürün CLI’sında adaptör bağlamaz. Açık seçim, ortam kontrolünü geçtiğinde **çıkış 3** ve `sequential_runner_unavailable` verir. Yeni modül üretim subprocess, daemon endpoint veya filesystem/cgroup sağlayıcısını otomatik keşfetmez. Gerçek platform sağlayıcısı ayrı runtime kabulünün parçasıdır. [CLI](../../apps/ingest/src/agnobet_ingest/cli.py) · [A3 kapıları](V1_PHASE_4MA3_REAL_ENGINE_READINESS.md)

## Önce/sonra koruma

| Alan | Phase 4M-A2 sonucu |
| --- | --- |
| Git ve çalışma ağacı | `main`, HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`, index boş. Başlangıçtaki 61 değişmiş veya izlenmeyen dosyanın SHA-256 değerleri eşleşti. Önceki izlenen CLI diff’i korundu. |
| Docker ve diğer projeler | Salt okunur envanterde **25 container, 24 network, 48 volume**. Önce/sonra parmak izleri, mount kaynakları, container başlangıç/restart bilgisi ve rollback volume kayıtları eşleşti. |
| PostgreSQL ve Redis | Docker metadata’da aynı PostgreSQL 17.6 imajı ve aynı container başlangıcı görüldü. Redis 8.4.8 digest’i ve salt okunur R9C credential mount’u eşleşti. Alembic `0011` ve binary sürüm referansı önceki 4M-A salt okunur kanıtından gelir. Bu fazda servis içine sorgu gönderilmedi. |
| Korunan dosyalar | RC2 ZIP ve Golden PCAP beklenen SHA-256 değerleriyle eşleşti. Sekiz model ve iki şifreli 4K/4K-T yedeğinin hash’i eşleşti. Golden PCAP yalnız hash doğrulamasında okundu. |

[Başlangıç](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma2-90f818e1dc724fa1b61cefe977e76e1d/protection-before.json) · [Bitiş](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma2-90f818e1dc724fa1b61cefe977e76e1d/protection-after.json) · [Karşılaştırma](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma2-90f818e1dc724fa1b61cefe977e76e1d/protection-comparison.json) · [Önceki DB/binary kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/protection-after.json)

Değişiklikler yeni `docker_sequential.py`, yeni `test_docker_sequential.py` ve dört Türkçe rapordan oluşur. Ruff ve biçim kontrolü iki Python dosyasında geçti. Yeni üretim modülü mypy kontrolünü geçti. Purge, migration, DB veya Redis yazısı, commit, tag ve push yapılmadı. [Güvenlik incelemesi](V1_DOCKER_ENGINE_ADAPTER_SECURITY_REVIEW.md)
