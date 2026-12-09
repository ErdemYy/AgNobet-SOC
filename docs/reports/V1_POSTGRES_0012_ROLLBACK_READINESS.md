# PostgreSQL 0012 — Rollback hazırlığı

3 Aralık 2026 · **4K-T BLOCKED**. Eski restore kanıtı izole PostgreSQL 17.6/0011. Canlı metadata önceki raporun kapsamıyla sınırlı. Bu fazda encrypted backup byte hash’i ve manifest alanları karşılaştırıldı.

| Kapı | Tarihsel kanıt / gelecekte beklenen |
| --- | --- |
| B1 · Kimlik ve admission | PostgreSQL 17.6/0011, owner ve least-privilege runtime rolü. 4K `28P01`, 4K-T `VERIFY` PASS. Yeniden yetkili pencere, taze salt okunur kimlik, iki ardışık uygun ≥2 GiB örneği ve disk sınırları gerekir. 4P ve master tek ölçümleri yetersiz. |
| B2 · Tahliye ve kilitler | Önce yazıcı kapsamı ve başlatıcı mutex’i, iki aralıklı faaliyet/lock örneği, açık/prepared transaction ve çakışan kilit yokluğu. Bakım yürütücüsü 5 s lock/45 s statement timeout taşır. İncelenen 4K-T cutover ve runbook’ta bu canlı geçişe özgü PostgreSQL advisory-lock kanıtı **NOT_FOUND**. Başlatıcı mutex’i SQL advisory lock kanıtı sağlamaz. |
| B3 · Güncel backup | Aynı export snapshot ve 17.6 custom dump, iç/dış manifest, AES-256-GCM, ayrı DPAPI CurrentUser anahtar ve SHA-256. Eski iki hash aşağıda. Yeni pencere yeni tahliye ve backup ister. |
| B4 · Ayrı restore | 17.6, ayrı proje/ağ/volume ve loopback port. 0011, 40 tablo/41 FK, 114 indeks, dört sequence, ACL/owner ve CHECK eşliği, iki startup/readiness. Geçmişte PASS, bugünkü ayrı hedef **UNKNOWN**. |
| B5 · Transactional migration | `env.py` `context.begin_transaction()`, `0012` tek GIN ekler ve `down_revision = 0011`. İzole transactional DDL PASS; canlı commit/restart **NOT RUN**. Salt okunur VERIFY ile onaylı owner yazma oturumu ayrı. |
| B6 · Son kabul | Canlı beklenen tek GIN, FK/row/katalog/ACL, aynı volume/imaj, kontrollü restart ve loopback API/BFF. Canlı boş dataset işlevsel canary NOT TESTED. Veri içeren test ayrı izole fixture kabulü. |
| B7 · Abort/rollback | Kimlik/revizyon/DDL drift, writer, RAM/disk, GCM/SHA, restore, FK/GIN veya readiness farkı ilerlemeyi kapatır. Hata sonrası commit/revision ayrı gözlenir. 0011 tam eşse kaynak yerinde kalır. Geri yönlendirme ayrı kullanıcı kararıyla yalnız doğrulanmış restore hedefi. Yeni yazı varsa PG satırı, Redis stream/cursor/PEL/ACK, üretici payload hash ve audit uzlaştırılmadan otomatik replay yok. |

- 4K `e595e14407094c62b85d385f48aef2aa55c197445154410d30db9f74d6ba2d3c`, 4K-T `7abd408d8ac14ec3c5b4eb4d3b2af3570ea690132e5599b66d83638900d46af9`. Bu tur decrypt veya restore yapılmadı.
- Eski rollback volume’lerin katalog kayıtları tarihsel. 4P-3 bunlara bağlanmadı ve yazmadı.

[0012](../../apps/api/migrations/versions/0012_detection_evidence_index.py) · [Alembic transaction](../../apps/api/migrations/env.py) · [4K-T matrisi](V1_POSTGRES_0012_FINAL_CUTOVER_MATRIX.md) · [4K-T raporu](V1_PHASE_4KT_POSTGRES_MAINTENANCE_REPORT.md) · [Canlı bakım](V1_POSTGRES_LIVE_MAINTENANCE_RUNBOOK.md) · [Kurtarma](../runbooks/V1_LOCAL_RECOVERY.md)

