# AğNöbet — PostgreSQL 0012 nihai kesim matrisi

1 Aralık 2026 · **V1 PHASE 4K-T BLOCKED — SAFETY OR DATA INTEGRITY GATE**

Kanıt dizini `%LOCALAPPDATA%/AgNobet/v1-phase4kt-20261201`. İlk bakım ve yeniden ölçüm ayrı tutulur. `capacity-recheck` yalnız ikinci ölçüm kanıtlarını içerir. [Faz 4K-T raporu](V1_PHASE_4KT_POSTGRES_MAINTENANCE_REPORT.md)

| Kapı | Durum | Kanıt ve ölçüt |
| --- | --- | --- |
| Açık onay ve kaynak | PASS | `initial-readonly.json`. Yerel `desktop-linux`, `agnobet/postgres`, beklenen container, image, data volume ve 17.6/`0011`. |
| Güvenli profil entegrasyonu | PASS | Faz 4K-S manifest eşliği, tek onaylı loader, varsayılan VERIFY, ayrı write oturumu, sabit `0012` hedefi ve session timeout sınırları. |
| Hedefli testler | PASS | `tests-4ks.xml` 48, `tests-regression.xml` 27, `tests-integration.xml` 30. Yeniden ölçüm yürütücüsünde 30 entegrasyon testi yeniden geçti. |
| Taze sentetik E2E | PASS | `isolated-e2e.json`. DDL/DML `25006`, izinsiz işlem reddi, ayrı owner oturumuyla `0012`, geçerli GIN, veri eşliği, sıfır açık migrator oturumu. |
| Canlı migrator VERIFY | PASS | `live-auth.json`. Korumalı profil, salt okunur TCP, gerçek migrator kimliği, 17.6/`0011`, owner SET üyeliği. |
| Yazıcı, lock ve transaction | PASS | `pre-maintenance.json`. İki kararlı örnek, başlatıcı mutex’i, sıfır gözlenen istemci, açık/prepared transaction, bekleyen lock ve eşleşen API/worker/producer. |
| `0011` baseline | PASS | 40 tablo ve PK, 41 FK, sıfır yetim, 114 indeks, dört sequence, katalog, ACL ve tablo SHA-256. `pre-maintenance.json` ve `final-protection.json`. |
| Yeni yedek | PASS | `backup-manifest.json`. 17.6 custom dump, ortak snapshot, AES-256-GCM, ayrı DPAPI anahtarı ve manifest. SHA-256 `7abd408d8ac14ec3c5b4eb4d3b2af3570ea690132e5599b66d83638900d46af9`. |
| Ayrı restore ve rollback | PASS | `rollback-restore.json`. İki başlangıç, `0011`, imza, FK/PK, indeks, sequence, owner/ACL, 43 bilinen CHECK karşılığı ve kısıtlı runtime readiness. Yeni hedef `agnobet-phase4kt-20261201_rollback` durdurulmuş. |
| İzole ürün kopyası | PASS | `isolated-application.json`. Güncel yedekten `0012`, ayrı volume, yetkili Incident/Orbital/Overview/Telemetry ve gözlem filtresi 200. Yokluk detay/kanıt 404. RBAC 401/403. |
| Disk | PASS | `capacity-recheck/capacity-observations.jsonl`. Host, Docker ve kaynak DB boyutu eşik içinde. |
| RAM | **FAIL · P0** | İlk karar `backup_capacity`. Yeniden ölçümde yedi örneğin biri ≥ 2 GiB, son örnek 2.092.269.568 bayt. İki ardışık geçerli örnek yok. `backup_memory_capacity_not_stable`. |
| Migration kapısı | **FALSE** | Her iki `migration-allowed.json` dosyası. Kapı açılmadı ve canlı Alembic çağrısı yok. |
| Canlı `0012` / GIN / restart | **NOT RUN** | Canlı `0011` korundu. GIN yok. Restart, kısmi geçiş ve rollback gerektiren migration transaction’ı yok. |
| Canlı API/BFF ve canary | **NOT RUN** | Cutover sonrası readiness aşamasına geçilmedi. **LIVE DATA FUNCTIONAL CANARY = NOT TESTED — EMPTY LIVE DATASET.** |
| Redis, Git, RC2, diğer Docker | PASS | `final-protection.json`. Redis 8.4.8/R9C, named erişim ve ACL/AOF/stream eşliği. HEAD/index, 951 RC2 üyesi, sekiz model ve Docker envanteri eşliği. |
| Eski ve yeni varlıklar | PASS | Eski Faz 4K yedeği SHA-256 `e595e14407094c62b85d385f48aef2aa55c197445154410d30db9f74d6ba2d3c`. Eski ve yeni rollback hedefleri aynı kimlikle durdurulmuş. Yeni arşiv tekrar açılıp doğrulandı. |

**Canlı durum · PostgreSQL 17.6 / Alembic `0011` · migration başlatılmadı.**
