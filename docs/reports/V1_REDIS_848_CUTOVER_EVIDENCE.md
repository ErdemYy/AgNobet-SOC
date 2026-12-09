# AğNöbet — Redis 8.4.8 kesim kanıtı

30 Kasım 2026 · **LIVE REDIS 8.4.8 MAINTENANCE ACCEPTED**

Korunan kanıt dizini `%LOCALAPPDATA%/AgNobet/v1-phase4i-20261130`. Şifreli arşiv, SHA-256 manifesti ve uygulama kanıtları bu dizindedir. Anahtar ayrı Windows DPAPI CurrentUser korumasındadır.

| Kapı | Sonuç | Kanıt |
| --- | --- | --- |
| Onay, kaynak ve roller | PASS | `preflight-execute.json`. Repo/index, Docker bağlamı, 8.2.11 kaynağı ve 8.4.8 hedefi, mount ve loopback, mevcut named roller, P0 disk ve anahtar açma deneyi. |
| Tahliye ve baseline | PASS | `pre-stop-baseline.json`. İki ardışık son örnekte 16 DB boş, stream ve DLQ yok, açıklanamayan istemci/yazıcı yok. 17.6/`0011` salt okunur beş tablo imzası. |
| Duruş | PASS | `progress.jsonl`. 10:16:21 +03:00, SIGTERM, exit 0, son RDB ve AOF flush doğrulandı. |
| Manifest duraklaması | ÇÖZÜLDÜ | `manifest-resume-proof.json`. Geçerli `endoffset 0` alanı desteklendi. Üye kümesi ve hash’ler ile iki yerleşik parser geçti. Kaynak durmuş kaldı. |
| AES-256-GCM soğuk yedek | PASS | `backup-manifest.json`. SHA-256 `b8f2af8f21133fb1b685f84980e46ee03d871565a09bce9f3cbb806eed77ebe5`. 114 bayt manifest, 89 bayt base, boş incremental, 89 bayt dump. Dört ayrı dosya hash’i kayıtlı. |
| Ayrı 8.2.11 RDB-only restore | PASS | `restore-rdb.json`. İki başlangıç, ACL ve 16 DB eşliği. |
| Ayrı 8.2.11 AOF açık rollback | PASS | `restore-rollback.json`, `rollback-derived-members.json`. Yedekteki pre-upgrade RDB türeviyle iki başlangıç, AOF ve R9C eşliği. |
| Ayrı 8.4.8 aday restore | PASS | `restore-candidate.json`. İki başlangıç, AOF yükleme, ACL ve baseline eşliği. |
| Kesim kararı | PASS | `cutover-gate.json`. `CUTOVER_ALLOWED = TRUE`, 10:19:38 +03:00. |
| Canlı ilk başlangıç | PASS | `first-start.json`. Yeni 8.4.8 container ve aday volume, AOF yükleme, R9C ve PostgreSQL eşliği. |
| Canlı ikinci başlangıç | PASS | `second-start.json`. Aynı 8.4.8 container ve aday volume, yeni start zamanı, AOF ve 16 DB eşliği. |
| ACL ve credential | PASS | Named API/worker gerçek TCP yetkilendirme, yetki dry-run, Docker health, default OFF, sıfır verifier ve aynı salt okunur credential/config. |
| Redis stream/cursor/PEL | PASS · boş baseline | Önce/sonra 16 DB, 0 key, ana stream ve iki DLQ mevcut değil, kaydedilmiş consumer group/PEL yok. |
| PostgreSQL read-only | PASS | 17.6/`0011`. Observation/detection/incident/membership 0, audit 10. Beş tablo SHA-256 ve container/imaj/volume/start zamanı aynı. |
| Readiness | PASS | `acceptance.json`. Redis `healthy`, geçici API ve BFF HTTP 200. Başlangıçtaki yazıcı durumu korundu. |
| Canlı canary ve replay/idempotency | NOT TESTED — EMPTY LIVE STREAM | Sahte olay eklenmedi. Faz 4H izole replay ve canary kanıtı ayrı. |
| Eski volume, yedek ve kaynak | PASS | Kaynak `agnobet_redis-data` ve eski 8.2.11 imajı korundu. Aday ve rollback volume’leri ayrı. Git HEAD/index, RC2 ve model hash’leri aynı. |
| Nihai audit | PASS | `progress.jsonl` ve `acceptance.json`. 10:20:16 +03:00. Canlı Redis 8.4.8 kabul edildi. Rollback uygulanmadı. |

[Faz 4I teslim raporu](V1_PHASE_4I_LIVE_REDIS_REPORT.md) · [Faz 4H sentetik kabulü](V1_REDIS_BACKUP_RESTORE_ACCEPTANCE.md)
