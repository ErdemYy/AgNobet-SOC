# Phase 5A — Güvenli sensör ve operasyon temeli

Tarih: 17 Kasım 2026. Başlangıç commit'i **`7dd9585`**; branch **main**;
başlangıç çalışma ağacı temiz. Phase 4C kabulü kullanıcının talebinde açıkça
verildi. Bu teslimin kullanıcı kabulü beklenmektedir; production readiness
veya Phase 5B başlangıcı ilan edilmez. Son commit kimliği kullanıcıya teslim
raporunda verilir; tek yerel Phase 5A commit'i oluşturulur.

## İnceleme ve yeniden kullanılan bileşenler

Registry, auth/session, CSRF/CSP/RBAC, sensor visibility, tüm mevcut migration
zinciri ve ADR'ler; normalizer, StreamConsumer retry/reclaim/DLQ/ack-after-commit;
test/snapshot kaynak korumaları incelendi. Graphify ile başlanıp kaynak
ilişkileri doğrulandı. Mevcut UI shell, API client, Dialog, MetricCard,
Distribution, useResource ve TR/EN sözlük sistemi kullanıldı. Yeni servis,
paket bağımlılığı veya genel frontend kabuğu eklenmedi.

## Güvenlik ve sensör modeli

[Güvenlik incelemesinde](phase-5a-security-review.md) **0 CRITICAL, 5 HIGH,
10 MEDIUM, 3 LOW** bulgu var. Sınıflandırma mevcut yerel kapsam içindir;
HIGH production önkoşulları çözülmüş sayılmaz. Başlıca engeller: TLS/CA ve
makine kimliği, runtime superuser DB hesabı, Redis yazma ayrıcalığı, atomik
remote admission/kota eksikliği, dış değişmez audit ve Docker daemon gücü.

Mevcut registry status anlamları ve endpoint'leri korundu. Yeni güven durumu
ayrı ve türetilmiştir: local_offline/unprepared/pending/approved/
credential_prepared/expired/revoked/disabled. Offline `active` yalnız yakın
zamanda DB'ye kalıcılaştırılmış tarihsel kayıt demektir. Heartbeat toplanmadığı
için null, connection_state `not_measured` döner. Sensör kaydı, onay ve
API bağlantısı hiçbir yerde authenticated/online sensor olarak sunulmaz.

## Enrollment ve credential güvenliği

[ADR-012](../adr/ADR-012-secure-sensor-foundation.md) gelecekte mTLS'yi seçer;
bearer JWT'nin çalınma/iptal sorunları ve PKI operasyon maliyeti açıkça tartışılır.
Standart `secrets` random256 bit ve SHA-256 kullanılır; özel crypto protokolü yok.

Uygulanan yerel ADMIN işlemleri: public sertifika SHA-256 metadata hazırlığı,
ayrı açık onay, bütün sensör ticket/kimlik bağlarını iptal. Bekleyen isteğin
ömrü10 dk, hazırlanacak bağın ömrü24 saattir. İç issue-ticket/redeem fonksiyonları
onay, kimlik, süre, tek kullanım ve yarışları DB kilidiyle denetler; rotation
eski bağı aynı transaction'da iptal eder. Yalnız token hash'i saklanır.
Başarı audit'i metadata değişimiyle atomiktir; audit başarısızsa rollback olur.

**Uygulanmayan:** güvenli token teslimi, gerçek sertifika zinciri/EKU/SAN ve
özel anahtar sahipliği doğrulaması, remote redeem, mTLS termination ve gerçek
uzak enrollment. Issue/redeem HTTP/UI/CLI üzerinden çağrılamaz. İç çekirdek
yalnız izole testlerde işletildi. Hazırlanan metadata erişim yetkisi vermez.
API yanıtları ve frontend storage token veya hash içermez. API fingerprint
hazırlığı sertifikanın doğrulandığı anlamına gelmez.

## Ingestion ve köken

`sensor-batch/1` + mevcut NetworkEvent1.1; schema JSON dosyası export edilir.
128 KiB/100 event/derinlik 16; duplicate key, NaN, bozuk UTF-8, unsupported version,
ek alan, sensör/motor/run/PCAP hash/origin/receive-time çatışması reddedilir.
Orijinal PCAP UUIDv5 ve source-log satır/hash referansları korunur. Batch içi
duplicate reddi ve deterministik content hash vardır. Bu hash bir durable
kabul makbuzu veya doğrulanmış gerçek trafik kanıtı değildir.

`observed_at` event-time; güvenilir yerel sunucu bağlamındaki `ingested_at`
receive-time; `persisted_at` processing-time olarak ayrı kalır. Lab gözlemi
real'e yükseltilemez. Pcap_replay operatörün offline sınıflandırmasıdır;
bağımsız kaynak gerçekliği garantisi değildir. Tanınmayan origin yeni kabul
yolunda reddedilir ve mevcut operations sayımında unverified olarak ayrılır.

**Hiçbir yeni ingestion listener veya HTTP endpoint'i yoktur.** Kontrollü
adaptör, TLS/deployment kimliği ve durable receipt/outbox eksikleri nedeniyle
bu fazda bağlanmadı. İki enable alanı Literal[False] olduğu için env true
ile remote alım veya destructive cleanup açılamaz; açık env `false` desteklenir.
Mevcut CLI normalizer/Redis/persister yolu, retry, backpressure ve ACK semantiği
değişmedi. Uzak kabulde per-sensor rate limit ve quota uygulanmış gibi bir
iddia yoktur. Canlı sniffing, root capture yetkisi, remote deployment yoktur.

## DB, saklama ve operasyon

0008 yalnız iki gerçek tüketicisi olan metadata tablosu ekler: yerel kontrol
düzlemi ve credential çekirdeği/okuma API'si. Eski tablolar, audit trigger'ı,
kanıt kimlikleri ve veri sınıfları değiştirilmez. Fresh install ve boş metadata
0007→0008→0007→0008 geçişi test edildi; dolu metadata downgrade'ı reddedilir.

**Geliştirme DB'si migrate edilmedi, revision 0007 kaldı.** Normal geliştirme
instance'ında yeni trust endpoint'lerinin kullanımı öncesinde operatörün
gözden geçirilmiş0008 migration'ını uygulaması gerekir. Bu fazın çalışır
görsel/entegrasyon ortamı ayrı `agnobet_phase5a_lab_test`, revision 0008'dir.
Kullanıcı verisine veya kalıcı env dosyasına dağıtım işlemi yapılmadı.
Yeni kod geliştirme DB'sine karşı başlatılırsa readiness, migration uygulanana
kadar `schema_outdated` bildirir. Kabul incelemesi için doğrulanan ortam izole
0008 laboratuvarıdır; geliştirme migration'ı otomatik uygulanmış sayılmaz.

[Saklama kategorileri ve deployment planı](../architecture/retention-and-deployment.md):
PCAP, motor logları, gözlemler, sinyaller, olaylar, kanıt, intel, ML, audit,
temporary ve DLQ için amaç/konum/erişim/bağımlılık/risk tanımlandı. Yeni politika
yalnız bounded deterministic dry-run:90 gün varsayılan persisted-at inceleme
eşiği,50 aday,2 s SQL sınırı, signal/intel/ML referansları; bütün adaylar
eligible_for_deletion=false. Eşik silme veya hukuki uyum garantisi değildir.
Audit purge yok; mevcut intel prune CLI'si değiştirilmedi/çalıştırılmadı.

Sağlık API'si gerçek persister lag/pending/DLQ ve PostgreSQL database_size
okur. Ölçülemeyen değer null/— olur; Redis kesintisi açık uyarıdır. DBbudget
10 GiB varsayılan soft planlama eşiğidir, hard quota veya fiziksel boş disk
ölçümü değildir. Heartbeat/acceptedremote/rejectedremote oranları üretilmez.

## UI ve yetkilendirme

Envanter sayıları, offline/remote kaynak ayrımı, korunmuş status nedeni;
detayda trust state, provenance distribution, süreler ve ADMIN yönetim audit'i.
ADMIN fingerprint hazırlama/onay/iptal gerçek API'yi çağırır ve açık Dialog
onayı ister. ANALYST yalnız görünür sensörü okur; fingerprint ve yönetim
audit'i almaz. Gizli veya bulunmayan sensor 404. POST Origin+sessionCSRF;
tüm yeni route'lar session+local+telemetry gate altında; operational health
ve retention ADMIN-only. Landing ve kabul edilen Orbital yeniden yazılmadı.

[Darkmoon](https://www.dark-moon.org/) referansı incelendi; mevcut AğNöbet SOC
tasarım dili ve yerel bileşenleri korundu, referans varlığı kopyalanmadı.
[Görsel QA](phase-5a-visual-qa.md) TR/EN ve altı genişlik matrisini içerir.

## Son kalite kapıları

| Kontrol | Sınıf | Sonuç |
|---|---|---|
| API'nin tamamı + ilgili ingest/schema/resourceguard regresyonu | PASS | **330/330**, 126,26 saniye |
| Son config/trust/threshold hedefli regresyonu | PASS | **47/47**, 9,43 saniye; bunun 5'i yeni, 42'si yukarıdakilerin tekrarı |
| Benzersiz backend test sayısı | PASS | **335** |
| Tam web Vitest | PASS | **33 dosya, 544/544**, 12,76 saniye |
| Son sözlük/parser kontrolü | PASS | **2 dosya, 19/19**, 3,80 saniye; yeni benzersiz test değil |
| Auth+SOC+Orbital+sensor operations Chrome E2E | PASS | **90/90**, 3,3 dakika |
| Kalıcı metadata'lı lab üzerinde tekrarlanabilir sensor E2E | PASS | **16/16**, 34,9 saniye; aynı testlerin tekrarı |
| Redis uyarısı / hata / boş UI son kontrolü | PASS | **1/1**, 11,9 saniye; aynı testin güçlendirilmiş kontrolü |
| Strict mypy | PASS | Tam konfigüre kapsam **150 kaynak dosyası**; ek hedefli 42 dosya kontrolü de geçti |
| Ruff lint/format, ESLint, TypeScript, Next production build | PASS | Değişen kaynaklar ve bağımlılıklar; üretim route'ları korundu |
| Secret/diff/link/data integrity kontrolleri | PASS | Son teslim taraması; kullanıcı raporunda kesin sonuç |

Toplam **335+544+90=969 benzersiz test**. Tekrar koşuları toplama eklenmez.
Geliştirme sırasında test fixture parmak izi çakışması, test SQL timestamp
cast'i ve eski route/env varsayımları düzeltildi; güvenlik assertion'ları
kaldırılmadı. Son durumda açık FAIL yoktur. Pahalı gerçek motor/ML eğitim
süitleri bu kaynak değişimlerinden etkilenmediği için tekrar çalıştırılmadı.

## Arıza ve kurtarma matrisi

| Senaryo | Sonuç / pratik sınır |
|---|---|
| İptal credential/ticket | PASS iççekirdek; gerçek remote transport BLOCKED |
| Süresi dolmuş enrollment | PASS, yeni kimlik yok |
| Yetkisiz/yanlış sensör | PASS, ADMIN/scope/kimlik reddi; gizli404 |
| Duplicate batch/event | PASS validator ve mevcut persistent redelivery idempotency |
| Replay/eşzamanlı redeem | PASS; bağımsız store instance'larından yalnız bir başarı |
| Malformed payload | PASS; sabit hata, sensitive input echo yok |
| Oversize batch | PASS; byte/adet sınırı, API64 KiB korunur |
| Unsupported schema | PASS açık ret |
| PostgreSQL down | PASS ticket üretimi başarısız; persister ACK vermeyip recovery |
| Redis down | PASS görünür unavailable/degraded; mevcut retry ve recovery |
| Slow consumer | PASS mevcut backpressure testi; remote atomic quota NOT IMPLEMENTED |
| Queue backpressure | PASS mevcut publish bekleme/timeout; sessiz remote başarı yok |
| Partial persistence failure | PASS mevcut poison/savepoint/DLQ izolasyonu; remote batch acceptance NOT IMPLEMENTED |
| Restart/crashedconsumer | PASS reclaim ve DB temelli one-use tekrar kontrolü; gerçek deployment restart tatbikatı NOT TESTED |
| Stale heartbeat | NOT TESTED/NOT IMPLEMENTED; heartbeat toplanmaz, null olarak gösterilir |
| Storage near/overbudget | PASS API threshold fixture testi; gerçek diskdolum/cleanup NOT TESTED |

## Ölçülen performans

[Tarayıcı/API ölçümü](phase-5a-performance.json): Windows 11 build 26300,
AMD Ryzen 7 7735HS / 16 mantıksal CPU, Chrome 157.0.8103.79, 1600×1000;
2.191 tarihsel sentetik gözlemli izole laboratuvar. Login HTTP 250 ms
(mTLS değil), envanter hazır 577 ms; 1 saniye boşta 21 ms ana iş parçacığı;
JS heap 5,42 MiB. Kimliği doğrulanmış 20 operations GET örneğinde üst medyan
34,35 ms, p95 37,33 ms. Bunlar laboratuvar ölçümleridir; üretim kapasitesi değildir.

[Validator ölçümü](phase-5a-validator-performance.json): Python 3.12.10,
mevcut Suricata golden logundan 13 event / 17.029 byte; 200 salt doğrulama,
tracemalloc açık. Medyan 3,987 ms, p95 5,714 ms, tepe 124,59 KiB;
100 büyük gövde reddinde medyan 0,0003 ms. Bu sayı kabul edilen olay/saniye
veya DB/Redis throughput değildir. Uzak authentication ve ingestion
uygulanmadığından bunların kapasitesi ölçülmemiştir.

## Veri bütünlüğü, Graphify ve kalan işler

[Önce](phase-5a-data-before.json) / [sonra](phase-5a-data-after.json): tüm
geliştirme tablo sayıları ve kritik tabloların kanonik SHA-256'ları eşit;
24 laboratuvar gözlemi,27 audit,revision 0007 ve append-only trigger aynıdır.
[Laboratuvar paritesi](phase-5a-lab-integrity.json):2.191 gözlem,3 run,33 sinyal,4 olay
ve incident-signal bağlarının tüm satır hash'leri kaynakla eşittir.
UI testlerinin yeni remote **envanter/iptalmetadata** kayıtları yalnız yeni
labda tutulur; audit/lineage silinmez. Geçici hesaplar temizlenir.

`graphify update .` tamamlandı: **5.059 düğüm,16.687 kenar,180 topluluk**.
TrustStore→SensorEnrollment, API/auth ve webparser ilişkileri incelendi.
Son güncellemede düğüm/kenar/topluluk sayıları aynı kaldı.17 TOML/metadata dosyasının
sembolsüz olması extraction uyarısıdır; runtime Redis/SQL/TLS/Docker sınırları
[ayrı belgelenmiştir](../architecture/sensor-trust.md#çalışma-zamanı-ilişkileri).
Graphify ayarları/dependency'leri değiştirilmedi, yeniden kurulmadı.

Kalan production riskleri HIGH olarak açıktır. Phase 5B için mTLS/CA ve
güvenli teslim, least-privilege DB/Redis, durable receipt/outbox ve atomik
sensör kotası, gerçekheartbeat, backup/restore ve kanıt-hold/retention planner
önerilir. Bunlar otomatik başlatılmadı. Public listener, sniffing, production
ML, push/deploy ve veri-destructive işlem yoktur. Fiziksel mobil, Safari/Firefox,
tam ekran okuyucu ve uzun süreli capacity/chaos testleri NOT TESTED.

**PHASE 5A READY FOR ACCEPTANCE**
