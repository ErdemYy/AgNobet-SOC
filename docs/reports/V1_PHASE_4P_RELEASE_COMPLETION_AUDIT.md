# AğNöbet v1.0 — Phase 4P kapanış denetimi

**V1 PHASE 4P COMPLETED WITH EVIDENCE GAPS** · 3 Aralık 2026, TRT

Kapanış planı incelemeye hazır. **Resmî yerel v1.0 NO-GO, Production NO-GO.** RC2’nin yerel inceleme ve sentetik demo için verilen tarihsel GO kararı dar kapsamıyla geçerli. Eksik olan kanıtlar arasında gerçek ardışık pilot, tam lab, canlı `0012`, bağımsız Windows ve son adaya bağlı SOC regresyonu var. **Phase 4N NOT STARTED** ve önkoşulları kapalı.

## Güncel gözlem ve koruma

- `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5`, Git index boş. Açılışta değişmiş veya izlenmeyen 88 dosya vardı. Bunların 83’ü 4M-A3.2-R kapanış hash’leriyle eşleşti. Diğer beşi o fazın raporları. Mevcut CLI değişikliği, motor/bridge/quota/lease kodu, testler ve lab dosyaları bu tabana dahil. 19:01:17 TRT kapanış kontrolünde 88 önceki dosyanın hash’i, HEAD ve boş index eşleşti. Çalışma ağacına dört 4P raporu eklendi. Korunan 12 dosyanın (RC2, Golden, sekiz model, iki şifreli yedek) önce ve sonra hash’leri aynı.
- RC2 ZIP, Golden PCAP, sekiz model ve iki şifreli yedeğin SHA-256 değerleri yeniden okundu ve 4M-A3.2-R tabanıyla eşleşti. RC2 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277` ve Golden `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa`. PCAP yalnız hash için okundu. Rollback volume ve canlı servis bilgisi önceki fazın metadata kanıtından geliyor. [4M-A3.2-R karşılaştırması](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32r-readonly-20261203/comparison.json)
- 18:56:36’da Windows `Win32_PerfFormattedData_PerfOS_Memory` tek örneği **2.246.160.384 bayt (2,09 GiB)** kullanılabilir RAM, **23.068.438.528 / 27.410.665.472 bayt** commit/limit gösterdi. Tarihsel 1,94–2,34 GiB aralığıyla uyumlu. Bu tek örnek, 4 GiB motor veya 6 GiB tam lab kabulünün ya da 4K-T’nin kararlı 2 GiB bakım ölçümünün yerine geçmez. Guest kaynakları ve canlı servis sürümleri 4P’de yeniden ölçülmedi.
- Depo talimatları, Git durumu, Graphify indeksi, seçili kaynak/test yolları ve geçmiş kanıtlar kullanıldı. Bu fazda ürün kodu çalıştırılmadı, yeni test sonucu üretilmedi, Docker/WSL veya PostgreSQL/Redis sorgulanmadı. Tek Windows sayaç sorgusu ve sınırlı dosya hash’leri alındı.

## Tamamlanan ve açık fazlar

| Alan | Sınıf | Son kanıt ve kapsam | Kaynak ve kanıt |
| --- | --- | --- | --- |
| 4D RC2 inceleme paketi | IMPLEMENTED / VERIFIED | 29 Kasım. İzole RC2 kaynak paketi, manifest ve test matrisi. ZIP tabanı `c9b30d7…`, test edilen overlay ayrı kayıtlı. | [Paketleme](../../scripts/v1_local_release.py) · [RC2 raporu](V1_PHASE_4D_REPORT.md) · [Matris](V1_RC2_TEST_MATRIX.md) |
| 4F Git checkpoint | ACCEPTED / CLOSED | 29 Kasım. 115 yol, yerel checkpoint `899eb486…`. Yeni A3 kodu ve final aday kimliği ayrı inceleme bekliyor. | [Paketleme](../../scripts/v1_local_release.py) · [4F](V1_PHASE_4F_CHECKPOINT_REPORT.md) |
| 4G bağımsız Windows | BLOCKED BY EXTERNAL ENVIRONMENT | 30 Kasım. Aynı hostta değişmez ZIP ve 951 üye doğrulandı. Bağımsız hedef yok. | [Başlatıcı](../../scripts/desktop-launcher/Launch-AgNobet.ps1) · [4G](V1_PHASE_4G_REPORT.md) · [Kabul formu](V1_INDEPENDENT_WINDOWS_ACCEPTANCE.md) |
| 4I / R9C yerel Redis | ACCEPTED / CLOSED | 30 Kasım. Canlı 8.4.8 geçişi, iki açılış, R9C ACL ve boş kuyruk tabanı. | [Güvenli Compose](../../docker-compose.redis-secure.yml) · [4I](V1_PHASE_4I_LIVE_REDIS_REPORT.md) · [Kesim](V1_REDIS_848_CUTOVER_EVIDENCE.md) |
| 4K ve 4K-T canlı PostgreSQL | BLOCKED BY RESOURCES | 1 Aralık. 4K auth hatası; 4K-T’de canlı salt okunur migrator VERIFY ve izole `0012` geçti. Son blokaj kararlı host RAM, canlı `0011` korundu. | [Migration](../../apps/api/migrations/versions/0012_detection_evidence_index.py) · [4K](V1_PHASE_4K_LIVE_POSTGRES_REPORT.md) · [4K-T](V1_PHASE_4KT_POSTGRES_MAINTENANCE_REPORT.md) · [Kesim matrisi](V1_POSTGRES_0012_FINAL_CUTOVER_MATRIX.md) |
| 4L lab ve test tasarımı | DOCUMENTED ONLY | 1 Aralık. İzolasyon ve kabul sözleşmesi. 4M yapılandırması aşağıda ayrı değerlendirildi. | [Tasarım](V1_PHASE_4L_SECURITY_LAB_DESIGN.md) · [Test kartları](V1_SECURITY_LAB_TEST_CASES.md) · [İlgili ingest](../../apps/ingest/src/agnobet_ingest/pipeline.py) |
| 4M lab altyapısı | IMPLEMENTED / REAL RUNTIME PENDING | 1 Aralık. Compose, controller, statik policy. | [Compose](../../deploy/security-lab/compose.yml) · [Controller](../../deploy/security-lab/controller.py) · [4M](V1_PHASE_4M_SECURITY_LAB_IMPLEMENTATION.md) |
| 4M-R tam lab | BLOCKED BY RESOURCES | 3 Aralık. Controller kaynak kapısında durdu, runtime kabulü açık. | [Ölçümler](../../deploy/security-lab/runtime-acceptance-20261203.json) · [4M-R](V1_PHASE_4MR_RUNTIME_ACCEPTANCE.md) |
| 4M-B offline pilot | ACCEPTED / CLOSED | 3 Aralık. **56 PASS** · arşiv parser örnekleri ve saf/sentetik Python, servisli kabul ayrı. | [Parser testleri](../../apps/ingest/tests/test_ingest_normalize.py) · [4M-B](V1_PHASE_4MB_LOW_MEMORY_PILOT_REPORT.md) |
| 4M-A ardışık koordinasyon | IMPLEMENTED / SYNTHETIC VERIFIED | 3 Aralık. **134 PASS** · fake adapter, çıktı ve handoff. | [Koordinatör](../../apps/ingest/src/agnobet_ingest/sequential.py) · [4M-A](V1_PHASE_4MA_SEQUENTIAL_PIPELINE_REPORT.md) |
| 4M-A2 Docker adaptörü | IMPLEMENTED / SYNTHETIC VERIFIED | 3 Aralık. **185 PASS** · 51 yeni mock senaryo ve önceki regresyon. | [Adaptör](../../apps/ingest/src/agnobet_ingest/docker_sequential.py) · [4M-A2](V1_PHASE_4MA2_SECURE_ENGINE_ADAPTER.md) |
| 4M-A3.1 platform | IMPLEMENTED / SYNTHETIC VERIFIED | 3 Aralık. **273 PASS** · 88 yeni platform vakası ve önceki regresyon. | [Sağlayıcı](../../apps/ingest/src/agnobet_ingest/docker_platform.py) · [4M-A3.1](V1_PHASE_4MA31_PLATFORM_PROVIDER.md) |
| 4M-A3.2-P hazırlık | ACCEPTED / CLOSED | 3 Aralık. **336 PASS** · 63 yeni hazırlık vakası ve önceki regresyon; Windows QA’da ayrıca iki bağımsız lease prosesi. Kabul hazırlıkla sınırlı. | [Köprü](../../apps/ingest/src/agnobet_ingest/runtime_bridge.py) · [Kota](../../apps/ingest/src/agnobet_ingest/runtime_quota.py) · [Lease](../../apps/ingest/src/agnobet_ingest/runtime_lease.py) · [4M-A3.2-P](V1_PHASE_4MA32P_RUNTIME_PREPARATION.md) |
| 4M-A3.2-R salt okunur denetim | IMPLEMENTED / VERIFIED | 3 Aralık. Yerel daemon ve WSL backend gözlendi. İmzalı guest platformu, hard kota ve eski container hash farkı kısmen açık. | [Transport](../../apps/ingest/src/agnobet_ingest/docker_transport.py) · [4M-A3.2-R](V1_PHASE_4MA32R_READONLY_ENVIRONMENT_AUDIT.md) · [Matris](V1_REAL_PLATFORM_OBSERVATION_MATRIX.md) |
| 4M gerçek ardışık pilot | BLOCKED BY RESOURCES | 3 Aralık. Yetersiz RAM ve ayrıca guest, kota, imaj, lease ve transport kanıtı eksik. | [CLI](../../apps/ingest/src/agnobet_ingest/cli.py) · [Pilot kararı](V1_PHASE_4MA32_REAL_PILOT_DECISION.md) |
| 4N yürütme | NOT STARTED | 3 Aralık. Golden restore doğrulandı, kartlar hazır, runtime ve ayrı yetki bekleniyor. | [Golden](V1_PHASE_4MQ_GOLDEN_PCAP_RESTORATION.md) · [İlk hazırlık](V1_PHASE_4N_EXECUTION_READINESS.md) · [Güncel hazırlık](V1_PHASE_4N_UPDATED_READINESS.md) |
| 5C / üretim | BLOCKED BY EXTERNAL ENVIRONMENT | 28 Kasım kapanış matrisi ve sonraki yerel bakım kanıtları. Gerçek hedef PKI/KMS, off-host restore, PITR/HA, audit, tedarik zinciri ve kabul eksik. | [Hardening testi](../../apps/api/tests/test_phase5c_hardening.py) · [5C matrisi](PHASE_5C_CLOSURE_GAP_MATRIX.md) · [R9C](PHASE_5C_R9C_REPORT.md) |

PASS sayıları art arda gelen regresyonları içerir. Toplanarak benzersiz test sayısı üretilmez. RC2 izole kabuldeki 753 Python PASS ve 3 skip, 568 Vitest, 187 Playwright, 7 analist smoke ve gerçek paralel motor referansı kendi adayına bağlıdır.

## Kanıt uzlaştırması ve açık riskler

| Düzey | Uzlaştırılmış karar |
| --- | --- |
| P0 | Eski RC2 A checkpoint kapısı 4F ile, B canlı yerel Redis 8.4.8 bakım kapısı 4I ile kapanmış. Son adaya bağlı kaynak/digest ve temiz hedef Redis recovery hâlâ açık. R8 yerel Redis default credential bulgusunun aktif yerel kapsamı R9C’de kapalı. Tarihsel backup/restore sırrı ve production kapsamı açık. |
| P0 | Canlı `0012` için 4K’nın auth engeli son 4K-T denemesinde aşıldı. `0012` kodda var ve izole kabul geçmiş. En son doğrudan servis kanıtı PostgreSQL 17.6 / `0011` ve Redis 8.4.8 / R9C. 4M-A3.2-R metadata gözlemi bu sürümleri yeniden doğrulayan servis sorgusu sayılmaz. |
| P0 | Paralel motor referansı RC2’de mevcut. Güncel `sequential` CLI adaptörü bağlamıyor. A3 kod ve raporları çalışma ağacında. `RUNTIME_PILOT_ALLOWED = FALSE`, `REAL_QUOTA_ACCEPTED = FALSE`. Engine digest, config ID ve binary sürümü son aday ve hedefte eşlenmeli. |
| P0 | Bağımsız Windows kurulumu, hedef güvenlik regresyonu ve tam SOC zinciri final aday için açık. Üretim Zeek/SBOM ve HIGH/CRITICAL hedef tarama kapısı mevcut 5C ölçütleriyle açık. R8 taraması güncel aday taraması sayılmaz. |
| P1 | Canlı PostgreSQL boş dataset canary’si, dolu stream/PEL/DLQ ve worker replay, fiziksel mobil GPU, NVDA/eşdeğeri ve gerçek güç kaybı kanıtı açık. Yayın için her satır mevcut ölçütüne göre kapanmalı veya izin veriliyorsa kullanıcı tarafından açıkça karara bağlanmalı. |
| P1 | Tarihsel `INVENTORY_DELTA_UNRESOLVED`. AFET360 start olayı ve `StartedAt` eşleşti. Eski satır verisi yok. Denetlenen yeni pencerenin değişmezliği tarihsel farkın tüm nedenlerini açıklamaz. |
| P2 | Soğuk hedef indirme/tanılama, uzun yük ve opsiyonel lab DNS gibi konular temel kapılardan sonra değerlendirilir. |

[RC2 açık kapıları](V1_RC2_OPEN_ISSUES.md) · [Güncel pilot açıkları](V1_PHASE_4MA32_REAL_PILOT_DECISION.md) · [Docker uzlaştırması](V1_DOCKER_INVENTORY_RECONCILIATION.md) · [5C kapanış matrisi](PHASE_5C_CLOSURE_GAP_MATRIX.md)

İstenen raporlar depoda bulundu. Final adaya bağlı birleşik kabul, bağımsız Windows sonuç kaydı, gerçek guest attestation ve kota enforcement için gerekli nihai kanıtlar **NOT_FOUND**. Raporlarda tarihsel hedef olarak geçen **28 Aralık 2026** için yeni teslim taahhüdü oluşturulmadı.

[Kalan işler](V1_REMAINING_WORK_REGISTER.md) · [Kaynak planı](V1_RESOURCE_AWARE_EXECUTION_PLAN.md) · [Kritik yol ve çıkış ölçütleri](V1_RELEASE_CRITICAL_PATH.md)

