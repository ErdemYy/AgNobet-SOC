# AğNöbet v1.0 — Redis kurtarma matrisi

29 Kasım 2026 · Redis 8.2.11 kontrolü / Redis 8.4.8 adayı · R9C

## Sentetik referans

Beş stream ID’si `1-0`–`5-0`. `1-0` ve `3-0` ACK durumunda. `2-0` ve `4-0` pending. `5-0` henüz teslim edilmemiş. Her iki grup için cursor `4-0`, `entries-read=4`, lag 1. Her grupta alpha ve beta kayıtlı. Beta iki pending girdiye sahip. `2-0` üç, `4-0` bir teslim. Stream tipi `stream`, TTL `-1`. Kanonik JSON’da bütün stream ID’leri, payload SHA-256 değerleri ve grup/consumer durumları karşılaştırıldı. Duvar saati, PEL idle süresi ve consumer inactivity eşitlik dışında tutuldu.

## Sonuçlar

| Senaryo | Stream ve key | Grup / PEL / consumer | PostgreSQL, ACL ve readiness |
| --- | --- | --- | --- |
| Negatif 8.2.11 | Beş ID/payload ve TTL eşit | Detectors cursor `4-0` → `2-0`, `entries-read` 4 → 2 ve lag 1 → 3. Her iki grupta `4-0` PEL kaydı yok. | İzole PG imzaları eşit. ACL LOG ve başlangıç kaydında AOF işlemi reddi var. API readiness 200. |
| Aynı 8.2.11 AOF arşivi → 8.4.8 | Eşit | Eşit | PG eşit. Named ACL ve health geçti. API 200. |
| 1. Checkpoint ve planlı duruş | Eşit | Eşit | PG eşit. ACL/health geçti. API 200. |
| 2. SIGTERM | Eşit | Eşit | PG eşit. ACL/health geçti. API 200. |
| 3. SIGKILL | Eşit | Eşit | PG eşit. ACL/health geçti. API 200. |
| 4. Incremental AOF cursor | Eşit | Cursor, entries-read ve lag eşit | PG eşit. ACL/health geçti. API 200. |
| 5. Pending ile restart | Eşit | İki PEL ID’si, sahip ve sayaç eşit | PG eşit. ACL/health geçti. API 200. |
| 6. AOF+RDB restore | Eşit | Eşit | Yeni restore volume’ü. PG eşit. ACL/health geçti. API 200. |
| 7. Yalnız RDB restore | Eşit | Eşit | Ayrı restore volume’ü. PG eşit. ACL/health geçti. API 200. |
| 8. Tekrar teslim | PCAP zincirinde bir kopya tanındı | İki grup drain | DB’ye sıfır yeni gözlem. |
| 9. Tam idempotent replay | Gerçek PCAP kuyruğu SIGKILL sonrası eşit. 1.331 kopya tanındı. | Lag/pending ve dead-letter sıfır | Beş PG tablosunun adet/hash’i eşit. ACL/health geçti. API 200. |
| 10. İkinci restart | Eşit | Eşit | PG eşit. ACL/health geçti. API 200. |

Senaryolar 3–5 aynı kontrollü ani duruştaki farklı kontrollerdir. Aday açılışlarında ACL transaction hatası veya AOF truncate bildirimi görülmedi. AOF manifesti, RESP komut sırası ve işlem sınırları repo dışında `redis-recovery-evidence.json` dosyasındadır. Yerel pytest, PCAP ve readiness kanıtları aynı dış konumdadır. [Faz 4C kararı](V1_PHASE_4C_REPORT.md)
