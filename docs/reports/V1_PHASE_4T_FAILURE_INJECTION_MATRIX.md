# Phase 4T — Hata enjeksiyonu ve gerçek servis matrisi

4 Aralık 2026 TRT · QA `agnobet-v1-g4qa-e23af67e-41c2-4e2e-a837-8f635cb2b2e4` · Redis 8.4.8 ve PostgreSQL 17.6. Testlerde paket dosyası yerine açıkça oluşturulan sentetik JSON olayları, UUID’ler ve sabit Redis ID’leri kullanıldı. Kaynak aday `899eb486c876b1bef73df699e1fc4a7079c294c5` ve Phase 4R çalışma ağacı. `streams.py` SHA-256 `3cbcd5012e23f80068597c9f0cdd1c6653c86d01d5d3c815d9c919627053ccf5`, `persistence.py` SHA-256 `143d9d75e4786e22fad611df9fe84786eb6135138891304a540cfa21afc3bc2b`.

| Test | Fixture ve beklenen sınır | Bağımsız gözlem | Sonuç |
| --- | --- | --- | --- |
| `R01` | Sabit yerel imajlar ve doğal QA kimlikleri | Redis 8.4.8; PostgreSQL 17.6; benzersiz veritabanı ve QA login; AOF açık. | PASS |
| `R02` | QA health, API, worker ve default | PONG/XLEN izinli. Default, API XADD, health XLEN, worker CONFIG/ACL ve başka namespace reddedildi. | PASS |
| `PG12` | 0011 / 0012 / downgrade / upgrade ve API sorgusu | GIN valid/ready; 41 FK; 0 yetim; observation ve sinyal korundu; sorgu 1/0/0. | PASS |
| `R03-R05` | Lua + kısıtlanmış roller + aynı PEL yarışı | XACK/XADD reddinde PEL 1 ve DLQ 0. İki çağrı 0/1, final PEL 0 ve DLQ 1. Ayrı Lua fixture’ında runtime hatası önceki yazıyı geri almadı. | PASS |
| `R08-R09` | İki stream’de aynı explicit ID ve iki eski teslim | A’nın ACK’i B’yi etkilemedi. İki kaynak SHA, 2 hata, 2 DLQ, 2 ACK, yeniden işleme sonrası ek DLQ 0. | PASS |
| `R10` | UUID tekrar, farklı payload, farklı UUID ve iki kapsam | Kanonik tekrar 1 observation. Gerçek conflict audit 1. Yanlış tipte DLQ varken PEL 1, retry sonrası PEL 0. Aynı ham lineage’a sahip farklı UUID ayrı constraint hatası. | PASS |
| `R04` | Worker INSERT iznini QA’da geçici kaldır | Ret sonrası hata/DLQ 0, PEL 1. İzin geri gelince tek hata/DLQ ve PEL 0. | PASS |
| `R04-AUDIT` | Conflict sırasında audit INSERT reddi | İlk ret hem audit hem hata satırını geri aldı, PEL 1. Retry ile audit/hata/DLQ birer, PEL 0. | PASS |
| `R07-R11` | İlk ayrı worker alt süreci | QA taşıyıcısında OCI exec başlangıç hatası. R07-R11-RETRY ile taze fixture’da yeniden denendi. | FAIL · test taşıyıcısı |
| `R06` | EVAL uygulandıktan sonra yanıt kayıp / Redis’e ulaşmadan kesinti | İlkinde PEL 0 ve DLQ 1. İkincisinde PEL 1 ve DLQ 0. Her iki DB hatası kalıcı çıktı. Retry sonrası her scope’da DLQ 1, PEL 0. | PASS |
| `R14` | Ertelenmiş commit reddi, gerçek commit sonrası belirsiz yanıt | Commit reddi DB hata/DLQ 0, PEL 1. Yanıtı kayıp gerçek commit DB hata 1, PEL 1. Retry DB hata/DLQ 1, PEL 0. | PASS |
| `R12-TRIM` | Trim edilmiş gerçek pending ve yanlış DLQ tipi | Ret sırasında eksik payload’a ait PEL korundu, hata 1. Retry ile DLQ 1, PEL 0. | PASS |
| `R13` | İki grup ve yanlış envelope run UUID | A karantinaya girdi. B’nin PEL’i aynı kaldı ve ayrı fixture ACK’iyle kapatıldı. Yanlış observation 0. | PASS |
| `QA-CGROUP` | Üç QA container’ın etkin cgroup ve route readback’i | Memory/pids/cpu gerçek limitleri eşleşti, swap 0 ve default route yok. | PASS |
| `R07-R11-RETRY` | Alt sürecin gerçek teslimden hemen sonra çıkması | Exit 42, PEL 1, yeni worker reclaim 1, observation 1, DLQ 0. Eski fixture da mutabık kapatıldı. | PASS |
| `R05-DB` | İki ürün worker’ı, aynı DB failure ve Lua teslimi | Tek DB hata ve tek DLQ, final PEL 0. Retained source ile stale replay sonrası exact DLQ ve hata aynı. | PASS |
| `R07-ACK` | Geçerli observation, gerçek commit ve XACK yanıt kaybı | Rollback’te DB 0 ve PEL 1. Başarılı belirsiz commit’te DB 1 ve PEL 1. Gerçek ACK ve stale replay ile DB 1, PEL/DLQ 0. | PASS |
| `R04-MIX` | Aynı batch’te geçerli, FK yetimi ve hatalı envelope | Geçerli observation 1, yetim 0, hata/DLQ 2, ACK 3 ve PEL 0. | PASS |
| `R12-BP` | Kuyruk lag 2 ve sınır 2 | Publish reddi sırasında uzunluk 2 kaldı. Drain sonrası geçerli observation işlendi. İki poison DLQ, final PEL 0. | PASS |
| `R12-AOF` | Fsync bariyeri, AOF kopyası, ayrı Redis process restore/restart | WAITAOF [1,0]. İki grup, exact mesaj/DLQ kimliği ve cursor eşleşti. Kaynak grupların iki ACK’i sonrasında PEL 0. | PASS |

## Ham kanıt ve ölçüm

Ham dosyalar `%LOCALAPPDATA%\AgNobet\v1-real-service-qa\agnobet-v1-g4qa-e23af67e-41c2-4e2e-a837-8f635cb2b2e4` altında. Ana testler `test-results.json`, ilave testler `extra-test-results.json`, AOF `recovery-test-results.json` ve `redis-aof-restore-redacted.log`. Her test satırında fixture/beklenti, gözlenen DB/Redis durumları ve kaynak örneği var. `test-results-attempt1.json` fixture doğrulama hatasını, `initial-worker-recovery-console.log` ilk OCI exec hatasının konsol çıktısını koruyor. `reconciliation.json` exact son veriyi ve log boyutlarını içeriyor. `final-data.json` ve iki ek final dosyasında ara ve son Redis/PostgreSQL depolama sayaçları var.

Testler Redis PEL’i, DLQ ve PostgreSQL transaction sonucunu ayrı bağlantılarla okudu. Yanıt kaybı testleri istemci katmanında yapıldı. Gerçek sunucu komutu çalıştırıldıktan sonra yanıtın üst katmana ulaşmaması ve komutun sunucuya hiç gitmemesi ayrı ayrı uygulandı. DB retleri QA rol izinleri, FK ve ertelenmiş QA constraint trigger üzerinden gerçek PostgreSQL’de oluştu. Fixture izinleri ve trigger değişiklikleri test sonunda geri alındı.

Finalde **8 observation, 17 ingestion failure, 2 append-only conflict audit, 19 DLQ, 20 stream, 22 grup, 0 PEL, 0 FK yetimi**. Bir kayıt yalnız doğrudan Lua fixture’ına aittir. 18 uygulama DLQ kaydı 17 DB hata anahtarını kapsar. Aynı kaynak AOF senaryosunda iki grubun DLQ kaydında bulunur. Uygulama DLQ’su olmayan hata satırı, DB anahtarı olmayan uygulama DLQ’su ve tekrarlanan `(source_stream, source_group, original_id)` sıfır.

Docker/host güç kaybı, ayrı PostgreSQL instance restore, canlı ACL veya veri geçişi, yönetimli DLQ replay, SOC incident/evidence ve tam regresyon **NOT RUN**. [Ana kabul](V1_PHASE_4T_REAL_REDIS_POSTGRES_ACCEPTANCE.md) · [Kaynak ölçümleri](V1_PHASE_4T_QA_RESOURCE_AND_PROTECTION.md)
