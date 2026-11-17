# Sensör güveni, enrollment ve ingestion sınırı — Phase 5A

Bu bölüm Phase 5A kararının tarihsel kaydıdır. Kullanıcı `47cc540` ile 5A'yı
kapatmıştır. Phase 5B'nin güncel uygulaması: [kimlik/enrollment](sensor-connectivity-and-enrollment.md),
[kalıcı kabul/heartbeat](sensor-ingestion-and-heartbeat.md), [ADR-013](../adr/ADR-013-controlled-mtls-sensor-ingestion.md).

Normatif karar: [ADR-012](../adr/ADR-012-secure-sensor-foundation.md).
Bu belge dağıtılmış veya üretime hazır bir sensör sistemi tarif etmez.

## Mevcut ve türetilmiş durumlar

| Alan | Saklanan gerçek | Okumada türetilen anlam |
|---|---|---|
| Registry | `enabled`, `mode`, motor, kayıt zamanı, görünürlük | Eski `status` sözleşmesi aynen korunur |
| `active` / `inactive` | `network_observations.persisted_at` | Yakın/eski DB yazımı; canlı bağlantı değil |
| Enrollment | Oluşturma, 10 dk son kullanım, onaylayan, iptal, tek kullanım | pending / approved / expired / revoked |
| Credential | Sensöre bağlı sertifika SHA-256, hazırlama/son kullanım/iptal | credential_prepared / expired / revoked |
| Heartbeat | Toplanmıyor | null, `connection_state=not_measured` |
| Son trafik | `observed_at` | Tarihsel olay zamanı; sensör saatinin bağımsız doğrulaması değil |

Offline motorlar `local_offline` olur; `remote` kaydı tek başına `unprepared`.
`enabled=false` diğer güven göstergelerinin önüne geçer. Kayıt → pending →
approved geçişleri ADMIN tarafından açıkça başlatılır. API yalnız hazırlama,
onay ve iptal sağlar. `approved` **enrolled/online** değildir. Credential
metadata'sı ancak test edilen iç redeem çekirdeğiyle hazırlanabilir. Hazırlama
önceki bekleyen isteği iptal eder; başarılı yeni redeem eski kimlik bağlarını
aynı transaction'da iptal eder. İptal edilmiş bağ yeniden etkinleştirilemez;
yeni parmak izi ve yeni açık onay gerekir. Registry enable/disable bundan
ayrıdır ve tarihsel kanıtı silmez.

`DEGRADED/OFFLINE/UNREACHABLE/STALE_HEARTBEAT` uydurulmaz. Kimliği doğrulanmış
heartbeat protokolü ve gerçek alım kanıtı gelince ayrı türetilmiş operasyon
durumu olarak eklenmelidir; eski status alanı sessizce yeniden anlamlandırılamaz.

## Kimlik ve güvenli teslim

Gelecek kimlik mTLS istemci sertifikasıdır. CA güven zinciri, clientAuth EKU,
SAN'da sensör UUID bağlama, sertifika süresi, özel anahtar sahipliği ve iptal
doğrulaması TLS adaptörünün görevidir. Header veya JSON parmak izi bu kontrolleri
karşılamaz. Phase 5A yalnız yöneticinin sunduğu fingerprint metadata'sını saklar.
Özel anahtar sunucuya veya tarayıcıya aktarılmaz.

İç `TrustStore.issue_ticket`: mevcut aktif ADMIN, onay, sensör etkinliği,
10 dk süre ve tek üretim kontrolü; 32 random byte; sadece SHA-256 saklama.
SecretStr süreç içi sonuçtur. Ağ route'u, CLI çıktısı veya frontend teslimi
**yoktur**. `redeem` ticket hash, sensör, fingerprint, iptal, süre ve tek
kullanımı kilitli DB kaydında doğrular. Aynı isteğin iki eşzamanlı denemesinde
yalnız biri credential metadata'sı üretir. Bu fonksiyon bir TLS doğrulayıcı
değildir ve ingestion yetkisi vermez. Üretimdeki güvenli teslim bağlantısı
henüz mevcut değildir; test başarısı bu eksikliği kapatmış sayılmaz.

Başarılı yönetim/çekirdek işlemleri ve audit aynı transaction'dadır. HTTP
TrustError reddi ayrı audit transaction'ında kaydedilir. DB/audit kullanılamazsa
başarı verilmez; DB kapalıyken audit kaydı garanti edilemez. Reddedilen iç
fonksiyon çağrılarına ağ servisi gibi audit/ratelimit iddiası yoktur.

## Yeni yerel API sözleşmesi

Tüm route'lar mevcut session, Host allow-list, loopback ve telemetry erişim
politikası altındadır. POST ayrıca Origin ve session-bound CSRF ister.

| Route | ANALYST | ADMIN | Gerçek davranış |
|---|---|---|---|
| GET `/api/v1/sensors/{sensor_id}/operations` | Görünür sensör; gizli/yok 404 | Tümü | Güven metadata'sı ve köken sayıları |
| POST `/api/v1/admin/sensors/{sensor_id}/enrollments` | 403 | Etkin remote kayıt | `{certificate_sha256}` → yalnız `{enrollment_id}` |
| POST `…/enrollments/approve` | 403 | Açık onay | `{enrollment_id}`; 204 |
| POST `…/credentials/revoke` | 403 | Devre dışı kayıt dahil | Ticket ve kimlik bağlarını iptal; 204 |
| GET `/api/v1/admin/operations` | 403 | Evet | Gerçek DB boyutu ve mevcut persister sağlık bilgisi |
| POST `…/operations/retention/preview` | 403 | Evet | Bounded dry-run, audit, sıfır silme |

Analist fingerprint veya yönetim audit geçmişi almaz. Hiçbir yanıtta token,
token hash, özel anahtar veya kullanıcı session hash'i bulunmaz. Sabit hata
kodları: `enrollment_refused` 409; `not_found` 404; `forbidden`/local/CSRF 403;
`operations_unavailable` 503; bozuk payload 422, API gövdesi >64 KiB 413.

## Batch sözleşmesi: `sensor-batch/1`

Kaynak: `agnobet_schema.ingestion.SensorBatch`; JSON Schema:
`packages/schema/json/SensorBatch.schema.json`. Alanlar: schema_version,
sensor_id, engine, run_id, 1–100 adet mevcut NetworkEvent 1.1. Event kind,
observed_at, provenance, SourceRecord/log satırı/SHA-256 ve PCAP SHA-256 mevcut
sözleşmeden gelir. PCAP kanıt UUIDv5 formülü değiştirilmez.

`validate_offline_batch` yalnız güvenilir yerel normalizer bağlamı içindir:
128 KiB, 16 JSON derinliği, UTF-8, duplicate key/NaN reddi, şema sürümü açık
ret; motor/sensör/run/PCAP/origin eşleşmesi, sunucu receive-time ve deterministik
event kimliği kontrolü. Tek batch'te yinelenen event reddedilir. Tekrar gönderilen
aynı içerik aynı batch hash'ini üretir; bu hash kalıcı kabul makbuzu değildir.
Receive-time içeren zarf değişirse içerik hash'i değişebilir; PCAP event id'si
bundan etkilenmez. Fonksiyon DB/Redis'e yazmaz ve kabul/ACK üretmez.

Event-time `observed_at`, receive-time `ingested_at`, processing-time
`persisted_at` olarak ayrıdır. İstemci sunucu receive-time'ını veya trusted
origin'i belirleyemez. `lab_simulation` sentetik kalır; `pcap_replay` yetkili
operatörün offline kaynak sınıflandırmasıdır, tek başına bağımsız gerçeklik
ispatı değildir. Tanınmayan kayıtlar operations görünümünde unverified sayılır;
bu zarf doğrulayıcısı bilinmeyen/live kaynağı offline kanala yükseltmez.

Gelecek gerçek sensör kaynağı için canlı SourceRecord ve run/capture tanımı,
sunucu tarafından verilen kimlik, durable receipt/outbox, per-sensor kota/rate
limit ve saat/replay politikası ayrıca gerekir. Sahte PCAP SHA-256 ile mevcut
offline sözleşmeye canlı veri sokulmayacaktır.

## Çalışma zamanı ilişkileri

Graphify Python/TS import ve çağrılarını gösterir; Redis stream/grup üyeliğini,
SQL satır kilitlerini, FK/trigger etkilerini, Docker socket ayrıcalığını veya
gelecekteki TLS peer kimliğini tam modellemez. Bunların gerçek sınırı:
local CLI → normalizer → mevcut Redis stream → persister → PG commit → XACK;
ayrı detector grubu → sinyal → correlator → olay. Sensor trust tablosundan
bu zincire yetkilendirilmiş uzak giriş bağlantısı **yoktur**.
