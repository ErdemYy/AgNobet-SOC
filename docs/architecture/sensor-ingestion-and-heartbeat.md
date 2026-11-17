# Kontrollü kabul, kanıt kökeni ve heartbeat — Phase 5B

## Gerçek veri yolu

```mermaid
flowchart LR
  A[Onaylı sentetik fixture / mevcut normalizer] --> B[sensor-batch/1]
  B --> C[Doğrudan mTLS + sensör yetkisi]
  C --> D[Şema / run grant / köken / kota]
  D --> E[PostgreSQL inbox + makbuz + audit: tek commit]
  E --> F[202: kalıcı kabul, henüz persist tamamlandı demek değil]
  E --> G[Retry edilebilir relay]
  G --> H[Ayrılmış Redis stream: atomik kapasite, trimming yok]
  H --> I[Mevcut doğrulama / persister / DLQ]
  I --> J[PostgreSQL observations]
  J --> K[Tespit / korelasyon / incident / API / Orbital]
```

Sensör sözleşmesi normalize `NetworkEvent 1.1` taşır. Sunucu rastgele engine
objelerini deserialize etmez. Mevcut Suricata/Zeek normalizer'ları fixture
üretiminde yeniden kullanılır; alıcı şemayı doğrular ve trusted zaman/üretici
metadata'sını normalleştirir. Ham PCAP upload/capture endpoint'i yoktur.

## Sözleşme ve yetki

`schema_version=sensor-batch/1`, `sensor_id`, `run_id`, `engine`, `events`.
Batch en fazla 100 olay / 131072 byte; JSON derinliği 16. Duplicate key,
NaN/Infinity, bozuk UTF-8, unsupported version ve extra alan reddedilir.
HTTP compression kabul edilmez; kontrol gövdeleri ayrıca 4096 byte ile sınırlıdır.

Run grant'ini yalnız yerel ADMIN/operator oluşturur: yeni UUID, gerçek fixture
hash/boyut/packet bilgisi, sensör, süre ve olay bütçesi. Eski PCAP run'ına
kendiliğinden grant verilmez. Grant bir saat, en fazla 10.000 olaydır.
Kaynak `run/engine/pcap_sha256` ve event UUIDv5 formülü mevcut sözleşmeyle
eşleşmelidir. Registry'de network scope varsa en az bir uç o kapsamda olmalıdır.

Sunucu yalnız `lab_simulation` ve `lab_fixture` kabul eder. `pcap_replay`,
`live_capture`, unknown veya self-declared trusted real bu yoldan kabul edilmez.
TLS özel anahtar sahipliği, bildirilen trafiğin doğru olduğunun kanıtı değildir.
Kaynak log/line/record hash korunur; istemciye gerçek dünya doğruluğu verilmez.

## Zaman ve idempotency

Olay zamanı tarihsel olabilir; sunucu saatinden beş dakikadan ileri olamaz.
Receive time sunucuda kabul anıdır. Processing time observation persist ve
receipt reconciliation zamanıdır. İstemci receive/producer saatleri trusted
metadata olamaz; bu alanlar sunucuda değiştirilir.

Batch digest canonical içerikten türetilir; istemci receive/producer metadata'sı
digest'in otoritesi değildir. Tam replay aynı ID/accepted_at ve `duplicate=true`
döndürür. Aynı event ID içeren farklı/örtüşen batch 409; batch içi duplicate 422.
Olay kimlikleri mevcut PCAP UUIDv5 kuralıdır; accepted eski kayıtlar değişmez.

## Atomiklik ve arızalar

Sensör row lock + global PG advisory lock, kota/sayaç/receipt/event key/audit'i
birlikte commit eder. Durability ayarları güvenli değilse 503; statement/lock/
connection/pool beklemeleri sınırlıdır. PG commit öncesi başarı yoktur.

Varsayılan: sensör başına sabit 60 saniyelik pencerede 30 istek; 20 bekleyen
makbuz/sensör, 100 global; lab DB 256 MiB. Duplicate/invalid istekler de rate
kotası tüketir. Dead-letter kayıtları kapasite tüketmeye devam eder. Tekrarlayan
rate ihlalleri sayaçta toplanır; audit büyümesi sınırlanır.

Relay Redis'e atomik kapasite kontrolüyle yazar; otomatik trimming yoktur.
Slow consumer veya dolu stream yazımı durdurur, PG payload'ı kalır. Redis yanıtı
veya PG teslim metadata commit'i kaybolursa redelivery güvenlidir. PG event PK
duplicate'i önler; run ilerlemesi gerçek rows/receipt anahtarlarıyla hesaplanır.
Bilinmeyen yayın zamanı NULL kalır. Persist edilmiş içerik farklıysa otomatik
overwrite yapılmaz; `persisted_evidence_conflict` karantinası ve audit üretilir.

Beş teslim girişimi sonrası receipt dead-letter olabilir; payload silinmez.
Aktif ADMIN'in yerel `retry-dead-letter` işlemi audit'lenir. Legacy credential
lineage eksikse otomatik güven yükseltme yerine karantina uygulanır.

Başlıca yanıtlar: 201 enrollment; 200 heartbeat; 202 durable batch receipt;
403 kimlik/kapsam; 409 conflict/replay; 413 boyut; 415 encoding/content type;
422 şema/zaman/köken; 429 rate/quota; 503 dependency/storage/backpressure.
DB kapalıyken DB audit başarısı iddia edilmez. TLS/framing reddi per-sensor
batch sayacına eklenmez; bu sayaç bütün ağ saldırılarını ölçen bir metrik değildir.

## Heartbeat

`sensor_id`, strict integer `sequence`, aware `sent_at`; gerçek peer ile eşleşir.
Credential başına sequence artmalıdır; replay 409, bir saniyeden sık kabul 429,
±60 saniyeden uzak saat 422. `received_at` sunucudur ve audit ile birlikte commit
edilir. Rotation yeni credential için sequence bağını yeniler.

`not_measured`: hiç kanıt yok; `verified_recent`: son 90 saniyede doğrulanmış
kabul; `stale`: eski; `credential_unavailable`: iptal/expiry/disabled/rotation
nedeniyle eski kanıt güncel kimliğe dayanmıyor. `verified_recent` kesintisiz
TCP bağlantısı garantisi değildir. API bağlantısı ve geçmiş PCAP observed_at
bu hesabı etkilemez. Son başarılı batch kabulü heartbeat'ten ayrı gösterilir.

## Runtime ilişkileri

Statik Graphify grafiği SSL peer possession'ı, PG transaction/advisory lock,
WAL flush, Redis Lua/AOF, Docker volume ve loopback güven sınırını kanıtlamaz.
Bunlar gerçek socket/DB/Redis ve failure testleriyle ayrıca doğrulanır.
