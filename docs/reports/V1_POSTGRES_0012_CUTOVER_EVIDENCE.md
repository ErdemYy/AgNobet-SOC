# AğNöbet — PostgreSQL 0012 bakım kanıtı

1 Aralık 2026 · **V1 PHASE 4K BLOCKED — SAFETY OR DATA INTEGRITY GATE**

Kanıt dizini `%LOCALAPPDATA%/AgNobet/v1-phase4k-20261201`. Güncel şifreli arşiv ve SHA-256 manifesti burada. DPAPI CurrentUser anahtarı ayrı erişim kontrollü dizinde. Canlı satır içeriği, bağlantı sırları ve anahtarlar rapora alınmadı. [Faz 4K raporu](V1_PHASE_4K_LIVE_POSTGRES_REPORT.md)

| Kapı | Sonuç | Kanıt |
| --- | --- | --- |
| İlk salt okunur envanter | PASS | `initial-readonly.json`. Faz 4J ile aynı PostgreSQL/Redis container, image ve volume. Başlangıç saati değişimi bakım öncesinde tekrar incelendi. Kaynak Alembic `0011`. |
| İlk bakım kapısı ve tahliye | PASS | `pre-maintenance-safety-gate.json`, `pre-maintenance.json`. Başlatıcı mutex’i, iki sıfır bağlantı/lock örneği, DML sayaç eşliği, disk, key roundtrip ve boş restore hedefi. Bu kayıt ilk fiziksel ve yedek güvenliği kontrollerini içerir. |
| Baseline | PASS | `pre-maintenance.json`. 40 tablo SHA-256 ve adetleri, 40 PK, 41 FK, sıfır yetim, 114 indeks, dört sequence, constraint/trigger/RLS ve owner/ACL. Kaynak Faz 4J ile eşleşti. |
| Güncel şifreli backup | PASS | `backup-manifest.json`, `pre-maintenance.0011.agb`. 17.6 custom dump ve aynı dışa aktarılan snapshot. AES-256-GCM, ayrı DPAPI anahtarı, iç/dış manifest ve değiştirilmiş arşiv reddi. |
| Ayrı restore ve geri dönüş hedefi | PASS | `rollback-restore.json`. İki başlangıçta `0011`, tüm içerik imzaları, 41 FK, dört sequence, 114 indeks ve owner/ACL eşliği. Tam olarak Faz 4J’de kabul edilen 43 CHECK ifade yeniden gösterimi. Kısıtlı runtime readiness. |
| Ayrı doğrulama kopyası | PASS | `isolated-application.json`. Güncel yedekle ayrı volume üzerinde Alembic `0012`, yalnız beklenen GIN farkı, 41 FK, 115 indeks, dört sequence. Incident liste ve özet 200, yokluk detail/evidence 404, Orbital/Overview/Telemetry ve gözlem filtresi 200, RBAC 401/403. |
| Canlı migrator kimliği | **FAIL · P0** | `blocked.json`, `effective-safety-gate.json`, `migrator-auth-event.json`. Canlı PostgreSQL, `agnobet_migrator_v1` parola kimlik doğrulamasını reddetti (`28P01`). Rol/izin doğrulamasına ve `SET ROLE` adımına gelinmedi. |
| Son migration kapısı | **FALSE** | `migration-allowed.json`. Canlı Alembic başlatılmadı. Transaction rollback gerekmemiştir. |
| Canlı GIN, şema ve restart | **NOT RUN** | `after-block.json` canlı `0011`, GIN yokluğu, katalog, DML, ACL ve tablo eşliğini gösterir. PostgreSQL çalışma zamanı ve kaynak volume korundu. |
| Canlı API ve BFF | **NOT RUN** | Cutover sonrası testler engelde kaldı. Başlangıçta çalışmayan API, BFF veya veri yazıcısı açılmadı. |
| Canlı veri canary | **NOT TESTED — EMPTY LIVE DATASET** | Güncel canlı gözlem/tespit/vaka kayıtları 0. Pozitif sentetik referans Faz 4J raporunda. |
| Redis ve Git/RC2 | PASS | `pre-maintenance.json` ile `after-block.json`: Redis 8.4.8/R9C health, container/start/mount ve stream/ACL/AOF eşliği. Git HEAD/index, izlenen ağaç, RC2 ZIP ve 951 üye ile sekiz model eşliği. |
| Zaman çizelgesi | PASS | `progress.jsonl`. 17:56:32 ilk güvenlik kontrolleri, 17:56:33 şifreli yedek, 17:56:41 ikinci rollback açılışı ve eşlik, 17:58:50 son kapıda duruş. Saatler +03:00. |

## Arşiv ve korunan hedef

| Öğe | Bayt | SHA-256 |
| --- | ---: | --- |
| `pre-maintenance.0011.agb` | 335.845 | `e595e14407094c62b85d385f48aef2aa55c197445154410d30db9f74d6ba2d3c` |
| `pg.dump` | 129.452 | `0274fe0664ef0744ba96e60de42fcd4e4bca12d96ea14a46b4261801c4b067ab` |
| `acl.json` | 57.175 | `91c38a8df7c02d1c4161cc9d7bb76bf7b2012f0eb526da8204d7b8fc980a116c` |
| `baseline.json` | 147.213 | `8d8b63f7e69b7d18f75e16ebea6a5ff22cbaec2592373e89849f4922a01327ef` |

Ayrı rollback container’ı `agnobet-phase4k-20261201-rollback-1`, ID `dbaa557a7b7e7fca8c91653e7831cde5f6354e83818b34977c645e79d0bbd0d2`. Ayrı `agnobet-phase4k-20261201_rollback` volume’ü korunuyor. İkinci, izole uygulama doğrulama container’ı da durduruldu. Arşiv ve manifest salt okunur. PostgreSQL bağlantı yönlendirmesi yapılmadı.

**Canlı durum · 17.6 / `0011` · migration başlatılmadı.**
