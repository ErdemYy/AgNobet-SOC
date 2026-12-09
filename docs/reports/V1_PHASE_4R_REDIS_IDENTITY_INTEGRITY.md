# Phase 4R Redis kaynak kimliği ve observation bütünlüğü

**V1 PHASE 4R REDIS IDENTITY & INTEGRITY FIX ACCEPTED — REAL REDIS ACCEPTANCE PENDING**

4 Aralık 2026 TRT · `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5` + Phase 4R çalışma ağacı. Kabul kapsamı persister kaynak kimliği ve observation yazma sınırıdır. Gerçek servis kabulü ayrı.

## Kusur ve değişiklik

1. PostgreSQL hata tablosundaki `(stream_message_id, stage)` kısıtı, farklı stream'lerdeki aynı ham ID'yi aynı kayıt sayıyordu. Mevcut SQL parametreleriyle çalışan fake test iki kaynaktan tek hata satırı elde etti.
2. Observation insert'i tüm unique çakışmalarını sessizce yok sayıyordu. Aynı UUID ve farklı attributes ikinci teslimde hata vermedi. Gerçek insert yolu kullanılan fake test kusuru yeniden üretti.
3. Persister artık kaynak anahtarını ve observation içeriğini ayrı sözleşmelerle değerlendiriyor. İçerik uyuşmazlığında önceki kayıt korunuyor. PostgreSQL hata satırı ve idempotent append-only audit olayı aynı transaction'da yazılıyor. Audit olayı kaynak anahtarı, event ID ve beklenen/gelen SHA-256 özetlerini içeriyor. Ham payload alınmıyor. [Kalıcılık kodu](../../apps/ingest/src/agnobet_ingest/persistence.py) · [Persister](../../apps/ingest/src/agnobet_ingest/streams.py)

## Kaynak mesaj kimliği

- SHA-256 girdisi JSON dizisi olarak `["agnobet:redis-source-message:v1", namespace, stream, message_id]`. Stream, Redis'e gönderilen ve okuma yanıtında exact olarak doğrulanan anahtardır. Ayarlarda küçük ASCII harf/rakam ve `:_-.` kabul edilir. Casefold, trim, alias ve ayraç birleştirme uygulanmaz. Mesaj ID'si Redis'in döndürdüğü biçimle kullanılır. Payload, consumer adı ve teslim sayısı kaynak kimliğine girmez.
- `AGNOBET_STREAM_NAMESPACE` doğrudan güvenilen dağıtım ayarıdır. Tek Redis keyspace için varsayılan `local`. Bir PostgreSQL veritabanını paylaşan bağımsız Redis ortamı veya logical DB, kendine ait sabit değere ihtiyaç duyar. Aynı fiziksel keyspace'i kullanan worker'lar aynı değeri korur. Değer bağlantı adresi, parola, payload veya geçici instance kimliğinden türetilmez.
- Consumer group kaynak kimliğine girmez. Aynı kaynağın iki gruptan teslimi aynı PostgreSQL failure key'ine bağlanır. Redis teslim kimliği `(stream, group, message_id)` olarak korunur. DLQ'da mevcut `source_stream`, `source_group` ve `original_id` alanlarına `source_namespace` ve `source_message_key` eklenir. Gerçek PEL ve ACK her grubun kendi bağlamında işlenir.

## İçerik ve transaction

- Parmak izi, ayrı `agnobet:observation-content:v1` domain'i, şema sürümü dahil DB observation izdüşümü ve ilgili analysis run'ın yetkili PCAP SHA-256 değeri üzerinden hesaplanır. Exact run/record/line lineage, kind, sensor, IP/port, transport, normalize alanlar, üretici ve attributes karşılaştırılır. Event ve iç source şeması uyuşmalıdır.
- UTC event zamanı, UUID ve IP yazımı kanonikleştirilir. JSON anahtar sırası sabit, optional alanların doğrulanmış varsayılanları kullanılır. JSONB sayılarında eşdeğer ondalık biçimler eşleşir, boolean ve metin sayıyla birleşmez. Teslim zamanı `ingested_at` ve kalıcı observation sözleşmesinde tutulmayan `produced_at` kimliğe girmez.
- PostgreSQL'de yalnız observation UUID çakışması idempotent tekrar adayıdır. Insert'ten sonra `READ COMMITTED` üzerindeki yeni sorgu aynı UUID'nin kalıcı içeriğini ve PCAP bağını okur. Eşleşmeyen batch rollback edilir, mevcut savepoint akışıyla kayıtlar ayrıştırılır. Aynı UUID ve farklı içerik `persist/observation_content_conflict` olarak karantinaya gider. Farklı UUID ile aynı raw source unique kısıtının ihlali de sessiz kabul yerine constraint yoluna girer.
- Karantina ACK'i ancak failure ve audit commit'i ardından DLQ yazısı sunucuda tamamlanırsa uygulanır. Audit yazısı veya DLQ yazısı başarısızsa PEL kalır ve mevcut recovery akışı devreye girer. Aynı teslimin tekrarı observation/audit çoğaltmaz. Açık PEL'in silinip yeniden yaratıldığı yönetimli replay ve AOF restore ayrı kabul gerektirir. PostgreSQL ve Redis ortak transaction kullanmıyor.

## Uyumluluk ve Redis Lua

64 hex karakter yeni anahtar mevcut `VARCHAR(64)` sütununa sığar. Legacy `ms-seq` biçimiyle aynı değer olamaz. Eski hata ve DLQ satırları korunur. Yeni DLQ alanları eklemeli. Ürün okuma yollarında ham failure ID bağımlılığı bulunmadı. Entegrasyon fixture'larının sorgu ve cleanup anahtarı yeni üretim işlevine bağlandı. Şema değişikliği veya migration yok. Legacy pending yeniden teslimi yeni biçimde ayrıca bir failure satırı bırakabilir. Eski DLQ kayıtları yeniden yazılmaz. Namespace değişimi veya eski/yeni worker'ların aynı PEL üzerinde eşzamanlı kullanımı için geçiş ve rollback provası açık.

Lua'nın iki Redis key'i ve XACK izni kontrolü aynı kaldı. Kaynak anahtarı yeni Redis key'i olarak kullanılmıyor. XADD hatası XACK öncesinde kesiyor. Lua hata sonrası daha önce yürütülen komutları kendiliğinden geri almaz. Kayıp yanıt sonrası PEL tabanlı tekrar mock ile sınandı. Hedef standalone Redis 8.4.8/R9C. Redis Cluster'da iki key'in aynı slotta olması ayrıca gerekir. Cluster uyumluluğu ve gerçek Redis ACL, Lua, AOF ve depolar arası crash kabulü **UNVERIFIED**. Detector'ın bağımsız canlı ingestion/checkpoint/DLQ akışı değişmedi. Offline replay için özgün observation ve event ID korundu, gerçek incident/evidence mutabakatı bekliyor.

## Sonraki en küçük kabul

Ayrı yetki ve izolasyonla Redis 8.4.8/R9C ve PostgreSQL 17.6 QA ortamında aynı mesaj ID'sini iki stream'e, aynı event UUID'sinin iki farklı içeriğini tek stream'e gönder. Önce baseline failure/audit/observation sayıları ve PEL ID'lerini al. Bir DLQ yazı reddi ve bir kayıp ACK yanıtı ile exact DB, PEL, DLQ ve audit mutabakatını tekrar ölç. Ardından iki consumer grubu ve offline detector/correlator ile gerçek replay kanıtını tamamla.

G1–G8 ve resmî yerel v1.0/production NO-GO önceki kararda. Docker PostgreSQL ve Redis PENDING, Suricata/Zeek, tam lab ve bağımsız Windows BLOCKED, 4N NOT STARTED. [Hedefli kanıt](V1_REDIS_IDENTITY_REGRESSION_EVIDENCE.md)
