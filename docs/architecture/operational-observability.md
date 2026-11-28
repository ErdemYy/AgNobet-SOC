# Operasyonel gözlemlenebilirlik — Phase 5C

API liveness, API readiness, DB/migration, Redis, worker, sensör heartbeat,
sertifika ve son kabul ayrı kanıtlardır. Tek CONNECTED alanına indirgenmez.
ADMIN + session + loopback denetimi olmadan operasyon özeti verilmez.
Sensör detayında ANALYST yalnız görünür sensörün izinli metadata'sını alır.

| Gösterge | Kaynak / anlam | Eksik durumda |
|---|---|---|
| API live/ready | Mevcut `/health` denetimleri; DB/schema + Redis | 503/ayrı down |
| Migration | `alembic_version`; beklenen head readiness'te karşılaştırılır | null |
| Queue lag/pending/DLQ | Redis consumer group/stream | null; sıfır değil |
| Pending/needs-review receipts | PostgreSQL gerçek status count | null |
| Storage | `pg_database_size` + yapılandırılmış bütçe | unknown |
| Worker readiness | Bağımsız worker lease/telemetry yok | not_measured |
| Backup verification | Otomatik backup inventory yok | not_measured |
| Certificate | Backend verified metadata + expiry/revocation | unknown/not_verified |
| Heartbeat | Kimliği doğrulanmış sunucu received_at | not_measured/stale |
| Son batch | PostgreSQL kalıcı kabul zamanı | null |

Storage boyutu disk boşluğu/PCAP-log kullanımı değildir. Başarılı test yedeği
UI'de sürekli backup sağlığına dönüştürülmez. Yetkili recovery görünümü en fazla
50 pending/DLQ receipt'in id/status/zaman/attempt/reconciliation_due alanlarını
verir; event, IP, credential veya payload dışarı çıkarılmaz. Otomatik düzeltme
ve HTTP retry eklenmez. Mevcut yerel ADMIN retry CLI'si audit ve row lock kullanır.

Relay: PG receipt → atomik Redis publish → persister commit → ACK; eksik DB
satırları kalıcı inbox'tan tamamlanır. Deneme aralıkları 30/60/120/240/300 saniye,
en fazla 5 publication. Tamamlanmış DB satırları backoff beklemeden reconcile
edilir. Transport exception transaction'ı geri alır; publication attempt budget'i
ile ağ arızası retry sayısı aynı değildir. Servis döngüsünün mevcut dependency
backoff'u korunur. At-least-once işleme mümkündür; DB unique key tek mantıksal
gözlem sağlar. Exactly-once delivery iddiası yoktur.

Audit checkpoint `POST /api/v1/admin/operations/audit/checkpoint`: CSRF dahil
mevcut ADMIN/local politika; REPEATABLE READ, UTC, sıralı audit JSONB satırları,
newline UTF-8 SHA-256, count, migration, UUID, zaman. Exportun kendi audit kaydı
checkpoint'ten sonradır. Snapshot hash zincir değildir; dış anchor olmadan aynı
DB'yi ele geçiren owner'a karşı değişmezlik sağlamaz. 5s statement timeout;
audit yazılamazsa başarılı HTTP yanıtı verilmez. `external_immutable_anchor=false`.

Harici metrik depolama, alarm dispatch/on-call, worker lease, disk-full alarmı,
WORM checkpoint anchor ve DB yokken kalıcı denial audit'i **BLOCKED**.
