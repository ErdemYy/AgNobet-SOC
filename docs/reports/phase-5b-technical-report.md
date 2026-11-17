# Phase 5B — Kontrollü sensör bağlantısı teknik raporu

17 Kasım 2026. Başlangıç `47cc540`, branch `main`, başlangıç çalışma ağacı
temizdi. Phase 5A ACCEPTED/CLOSED tabanı korundu. Bu raporun bulunduğu tek
yerel Phase 5B commit'i teslim commit'idir; kesin hash son kullanıcı raporunda
verilir (`git log -1`). Bu belge kendi fazını ACCEPTED/CLOSED ilan etmez.

## Sonuç ve kapsam

Gerçek TLS sınırında sensör kimliği, tek kullanımlık enrollment, atomik
rotation/revoke, kalıcı PostgreSQL inbox, Redis relay/recovery, doğrulanmış
heartbeat ve SOC operasyon görünümü uygulanmıştır. Varsayılan uygulama yeni
dinleyici açmaz. Ayrı laboratuvar CLI'si yalnız açık işletmen seçimiyle
loopback + ayrı test DB + sınırlı sentetik fixture kabul eder. Gerçek uzak
trafik, public ingress, canlı capture, otomatik müdahale ve operasyonel ML
kapalıdır. Phase 5C başlatılmamıştır.

Önce README, ADR-012, sensor-trust, retention-and-deployment, Phase 5A
security review, mevcut mimari, registry/auth/session, ingest/Redis,
0001–0008 migration ve test izolasyonu incelendi. Mevcut TrustStore,
NetworkEvent, normalizer, deterministik kaynak UUID'si, StreamConsumer,
persistence, retry/DLQ ve ADMIN/ANALYST kontrolleri tekrar kullanıldı.
Yeni mimari kararı: [ADR-013](../adr/ADR-013-controlled-mtls-sensor-ingestion.md).

## Güvenlik mimarisi

[18 bulgunun tek tek kod eşleştirmesi](phase-5b-security-review.md) önceki
5 HIGH / 10 MEDIUM / 3 LOW sınıflarını korur. HIGH kontrolleri sınırlı lab
kapsamında doğrulandı; bu sınıflandırma bütün üretim risklerinin kapandığı
anlamına gelmez. Dış PKI/TLS edge, production flood/HA, Redis dış TLS ve
host/worker izolasyonu **BLOCKED** kalır. Bu nedenle genel remote kapalıdır.

PostgreSQL runtime superuser kaldırıldı. NOLOGIN owner, NOSUPER migrator ve
ayrı runtime tanımlandı; migration explicit owner rolüyle çalışır. API rolü
DDL, audit UPDATE/DELETE/TRUNCATE, alembic write, observation overwrite,
heartbeat ve credential authentication kanıtı üretme yetkisine sahip değildir.
Gerçek development rolünde 13/13 read/rollback probe geçti. API engine
`test` dışındaki bağlantılarda aşırı ayrıcalıklı kimliği fail-closed reddeder.

API ve worker Redis kullanıcıları ayrıldı; key/command ACL'leri uygulandı.
API XADD/EVAL/admin yetkisi almaz. Yalnız bu projenin 6380 Redis'i yeniden
başlatıldı: 16 DB'nin key sayıları korundu, 10/10 ACL kontrolü geçti.
6379 ve başka projelerin container'larına dokunulmadı. Fault Redis'i yeni
16380 portu/ayrı volume/nonroot readonly container'dır. Runtime ayarları özel
`.env.local` profiline eklendi, önceki dosya korumalı dizine yedeklendi;
`.env` ve kullanıcının eski değerleri silinmedi.

## Kimlik, enrollment ve heartbeat

[Kimlik/sertifika mimarisi](../architecture/sensor-connectivity-and-enrollment.md).
Doğrudan SSL socket CA doğrulaması, clientAuth EKU, tek canonical UUID SAN ve
fingerprint binding kullanılır. Başlıkla sertifika iddiası kabul edilmez.
Token 256 bit rastgele, 10 dakika, DB'de yalnız SHA-256; kısa ömürlü korumalı
yerel teslim dosyası başarılı kullanımda tüketilir. HTTP/UI sırrı göstermez.
Consume/credential/rotation/audit tek transaction, yarış row lock ile korunur.
Eski kimlik yeni mTLS enrollment tamamlandığında atomik iptal edilir;
revoke açık eski TLS bağlantısındaki sonraki isteği de reddeder.

`not_measured`, `verified_recent`, `stale`, `credential_unavailable` gerçek
sunucu kanıtından türetilir. Son heartbeat, son kalıcı kabul, son persistence
ve tarihsel olay saati farklıdır. Heartbeat ±60 saniye, credential başına
artan sequence, en fazla saniyede bir kabul ve 90 saniye freshness kullanır.
Registry active veya API connected sensörün canlı olduğuna kanıt sayılmaz.

## Kalıcı kabul ve provenance

[Ingestion/heartbeat sözleşmesi](../architecture/sensor-ingestion-and-heartbeat.md).
`sensor-batch/1`, 100 olay, 128 KiB, 16 derinlik, strict JSON tipleri; duplicate
key/NaN/unsupported version/extra field/compressed body reddedilir. Server
grant sensor/engine/run/PCAP hash/origin/CIDR bağlarını kontrol eder. Yalnız
`lab_fixture` / `lab_simulation` kabul edilir; ağdan gelen iddia trusted real
olamaz. Olay zamanı ve kaynak kayıt referansı korunur; receive/process zamanı
sunucu tarafından atanır. Tarihsel kayıtlar yeniden sınıflandırılmadı;
private/lab IP'lere coğrafya eklenmedi, Orbital değiştirilmedi.

202 yalnız receipt + canonical olaylar + event-key + kota + audit PostgreSQL
commit'inden sonra döner. Redis ACK otoritesi değildir. PG yoksa 503; Redis
yoksa commit edilmiş inbox verisi korunur ve relay yeniden dener. Sensör
başına 30/dk, 20 pending; global 100 pending, grant 10.000 olay/1 saat ve
256 MiB lab DB sınırı vardır. Pending/DLQ kayıtlar kapasiteye dahildir.
Fixed-window sınırında kısa burst mümkündür; production flood garantisi yoktur.

Canonical receipt ve unique event key tam replay'i idempotent yapar;
overlap/farklı içerik 409'dur. Redis publish trim yapmaz, batch'i atomik
gönderir. Tekrarlar DB unique persistence ile tekilleşir. İçerik çatışması
kanıtı overwrite etmek yerine karantinaya alır. 5 retry sonrası retained
dead-letter; yalnız yerel yetkili ADMIN kontrollü retry yapar. Başarı ve
ilgili audit aynı transaction'dadır; audit hatası kabulü geri alır.

## Migration, yedek ve veri bütünlüğü

Development başlangıç head `0007` idi. `0008` gerçek içeriği incelendi:
metadata enrollment/credential çekirdeği, uzaktan alım açmıyordu. Additive
`0009` heartbeat/authentication, `0010` dört inbox/grant/counter/event-key
tablosu, `0011` actual certificate expiry ve receipt credential lineage ekler.
Legacy prepared credential enrolled yapılmaz; eski lineage belirsizse relay
karantinaya alır. Dolmuş kimlik/inbox tablolarında destructive downgrade reddedilir.

Her development upgrade öncesi pg_dump + canonical satır hash snapshot
alındı, ayrı restore/rehearsal yapıldı. Son head `0011`; toplam 40 tablo.
0007 → 0011 → 0007 → 0011 round-trip ayrı yeni scratch DB'de geçti;
fresh-install/migration testleri de backend içinde geçti. Development DB
resetlenmedi/downgrade edilmedi. Mevcut 32 veri tablosu, 24 observation,
2 analysis run, 27 audit kaydı ve eski kimlikler/hash'ler birebir korundu.

SOC E2E için ayrıca Phase 5A'nın sentetik lab verisi read-only kaynak alınarak
yeni `agnobet_phase5b_soc_518c829a_test` oluşturuldu. [Manifest](phase-5b-lab-manifest.json)
2.191 sentetik gözlem, 33 signal ve 4 incident dahil kopyalanan sayıları verir;
eski kullanıcı/session/audit/notlar kopyalanmaz. Bu fixture, development'ın
24 kayıtlık integrity snapshot'ından ayrıdır. Eski seed helper tekrar kullanıldı;
integer PK sequence eşitlemesi ve type variable gölgelemesi düzeltildi.

[6/6 bütünlük kontrolü ve tablo hash'leri](phase-5b-data-integrity.json): son
dump'ın 40 tablosu ayrı restore DB ile eşit; tüm FK'ler validated; restore'da
audit trigger UPDATE'i reddediyor ve kayıtlar değişmiyor. İki orijinal PCAP
hash'i kayıtla aynı. Fiziksel evidence yedeği ayrıca 24 dosya / 29.700 byte
ile yeni klasöre restore edildi. SQL dump tek başına dosya yedeği sayılmadı.
Özel dump/arşiv/config/anahtarlar `data/phase5b` ACL altında, Git dışında.

[Backup/restore ve retention](../architecture/backup-restore-and-retention.md):
dry-run ve dependency hold genişletildi. Receipt, signal/incident bağlantısı,
audit ve araştırma kanıtı korunur. Hiçbir otomatik/destructive cleanup açılmadı;
gerçek geliştirme kaydı silinmedi. Yedekler yerel ACL ile korunur, şifreli
off-host production backup/WORM ve hukuki hold işletimi **BLOCKED**.

## UI ve API

Mevcut sensör operasyon bileşeni TR/EN genişletildi: enrolled/sertifika
expiry, son doğrulanmış heartbeat, kabul/red sayaçları, pending/DLQ/oldest,
sentetik kaynak ve gerçek audit geçmişi. Metadata hazırlığı ile doğrulanmış
sertifika ayrıdır. Mevcut ADMIN prepare/approve/revoke gerçek davranışları
korunur; token browser'a verilmez. ANALYST kapsamı ve object-level 404,
session/RBAC/CSRF/CSP korunur. API bağlantısı sensör bağlantısından ayrıdır.
[23 ekran görüntüsü ve QA](phase-5b-visual-qa.md).

## Doğrulama kayıtları

| Kapı | Nihai sonuç |
|---|---|
| Backend, engines/live hariç | PASS 660; SKIP 1; deselected 9; 264,40 s |
| Onaylı yerel Suricata/Zeek engine grubu | PASS 7; 57,96 s |
| Frontend Vitest | PASS 553 / 33 dosya; 55,53 s |
| Son geniş gerçek Chrome E2E | PASS 171 / FAIL 0 / SKIP 0; 214,308 s |
| TypeScript / ESLint / Next production build | PASS; 0 lint warning; 15 static page |
| Ruff lint/format; strict mypy | PASS; 161 backend source/test; 11 Phase 5B script ve ayrı seed wrapper kontrolü |
| Gerçek development SQL rolü | PASS 13/13 |
| Gerçek Redis ACL/restart | PASS 10/10; eski key sayıları korundu |
| Restore/hash/FK/audit | PASS 6/6 |
| Sınırlı gerçek mTLS/kalıcı kabul/AOF koşusu | PASS 9/9; 220/220 olay |
| Chrome görsel QA | PASS 12 viewport / 23 screenshot; 0 overflow/error/CSP |

Test komutları developer DB'yi otomatik seçmeyen wrapper ile çalıştırıldı:

```powershell
uv run python -m scripts.phase5b_validate pytest -m 'not engines and not live' -q -ra
uv run python -m scripts.phase5b_validate pytest -m engines -q -ra
uv run python -m scripts.phase5b_validate e2e --reporter=json
uv run python -m scripts.phase5b_data_integrity
uv run python -m scripts.phase5b_role_checks
uv run python -m scripts.phase5b_browser_run
uv run python -m scripts.phase5b_secret_scan
```

İlk backend geniş koşusunda 647 PASS / 3 FAIL / 1 SKIP vardı: eski migration
head 0008 assertion'ları 0011'e güncellendi. Strict JSON geçişindeki 11
hedefli hata native strict UTC parsing düzeltilerek kapandı; testler
gevşetilmedi. İlk frontend koşusunda 543 PASS / 1 FAIL: değişmeyen incident
zamanlama testi hedefli 66/66 ve son geniş 553/553 koşusunda geçti. Mevcut
bazı React act uyarıları sürer; test hatası olarak saklanmadı. İlk E2E
başlangıçları QA reloader port artığı nedeniyle testlerden önce durdu;
yalnız kendi süreci temizlendi ve runner reload'suz yapıldı.

İlk geniş E2E, eksik SOC fixture'ı seçimiyle 155 PASS / 11 FAIL / 5 SKIP verdi.
Doğru sentetik snapshot ile ikinci koşu 169 PASS / 1 FAIL / 1 SKIP idi.
Incident mutation 503'ü hedefli tekrarda da oluştu; transient sayılmadı:
snapshot helper kopyaladığı history PK'lerinden sonra sequence'i ilerletmiyordu.
Yalnız yeni SOC test DB'sinde sequence 2 → 26 eşitlendi, tüm satır hash'leri
korundu. Helper yeni snapshot'larda bunu yapacak şekilde düzeltildi. Son
hedefli mutation koşusu 2 PASS / 0 FAIL / 0 SKIP (18,257 s) verdi. Bu ilk
hataların özel JSON sonuçları korundu; test assertion'ları değişmedi.
Playwright'ın varsayılan `artifacts` dizini koşular arasında yeniden yazıldığı
için önceki trace ZIP'leri ayrı arşivlenmiş değildir. Wrapper sonraki koşulara
her seferinde yeni `data/phase5b/playwright-artifacts-<id>` dizini verir;
sonuçların birbirinin üzerine yazılması önlenir. Eski kabul raporları ve
rapor/screenshot klasörleri korunmuştur.

Son migration biçim/import/SQLAlchemy ifade düzenlemesinden sonra migration/TLS
grubu 22/22 (25,29 s), yeni scratch DB round-trip yeniden PASS verdi.

Windows symlink yetkisi gerektiren bir ingest testi SKIP. İki live harici
provider testi NOT TESTED; rastgele dış ağa bağlantı kurulmadı. Backend
unique başarılı test sayısı engine dahil 667'dir; hedefli tekrarlar eklenmez.
PG server crash/power-loss ve production soak NOT TESTED. Gerçek TCP refusal,
rollback/retry/restore, izole Redis process restart test edilmiştir.

### Hata ve toparlanma matrisi

| Senaryo | Kanıt / sonuç |
|---|---|
| Valid/expired/replayed enrollment, concurrent redemption | Gerçek TLS connection testleri; PASS |
| Yanlış CA/expiry/EKU/SAN/fingerprint, başka sensor | TLS handshake ve DB authorization; PASS |
| Revoked/rotated eski açık TLS bağlantısı | Her istekte DB doğrulama; PASS |
| Batch replay/overlap/concurrent duplicate | Receipt ve event-key testleri; PASS |
| Malformed/version/type/size/depth/100 kayıt | Strict decoder ve HTTP byte-boundary; PASS |
| Kota/backpressure/storage hardcap | Atomik counter/pending ve durability gates; PASS |
| PG yok / audit failure / partial write | 503 veya rollback, sahte ACK yok; PASS |
| Redis yok / restart / metadata öncesi consumer | Inbox retained, AOF recovery, unique persist; PASS |
| Persisted evidence conflict / DLQ retry | Overwrite yok, authorized recovery; PASS |
| Heartbeat replay/clock/timeout/recovery | Gerçek TLS server times; PASS |
| Auth/RBAC/CSRF/CSP/sensor scope | Backend, frontend ve browser regression; PASS |
| Backup/restore/retention dry-run | Ayrı DB/dizin; dependency hold; PASS |

## Performans ve Graphify

[Ölçüm raporu](phase-5b-performance.md): batch validation p50/p95
1,326/1,944 ms; kalıcı mTLS kabul 53,478/66,689 ms; heartbeat
30,572/34,361 ms. Kuyruk + PostgreSQL 54,59 olay/s; AOF restart 979,327 ms.
70,988 saniyelik lab koşusu üretim kapasitesi veya uzun soak değildir.

`graphify update .` AST-only çalıştı: başlangıç 5.059 düğüm / 16.687 kenar /
180 community; ilk güncelleme 5.347 / 17.758 / 167. `sensor_connection.py` →
`sensor_trust.py` import bağı doğrulandı; sensor operations, heartbeat,
credential, receipt ve relay komşulukları incelendi. Inbox → persistence
doğrudan directed path bulunmadı: aradaki PostgreSQL inbox → relay → Redis
→ consumer ilişkisi runtime sınırıdır, statik graph bunu tek başına
kanıtlamaz. Bu runtime bağlar architecture belgelerinde yazıldı. Graphify
ayarları korunur; yeniden kurulmadı, LLM labeling gerekmedi. Mevcut ignored
`graphify-out` çıktıları yerelde güncellendi.

Source/helper değişiklikleri tamamlandıktan sonraki son `graphify update .`:
**5.367 düğüm / 17.790 kenar / 198 community**. Toplam değişim +308 düğüm,
+1.103 kenardır; community sayısı extraction/cluster sonucudur, güvenlik
veya coverage metriği değildir.

## Kalan riskler ve sonraki faza öneri

Genel/üretim uzak alım **BLOCKED**: harici PKI/CSR/keystore, CA rotation ve
revocation işletimi, ayrı OS servis hesapları, MFA/IdP, off-host immutable
audit, şifreli/off-host restore tatbikatı, flood/HA ve gerçek kapasite planı
gerekir. Sensörün authenticated olması gözlemin doğruluğunu ispatlamaz.
Başarısız TLS/framing/auth girişimleri per-sensor batch sayacına dahil
değildir; DB outage sırasında kalıcı DB failure audit iddiası yoktur.
CRL/OCSP servisi uygulanmadı; revocation uygulama request sınırında yapılır.

Bir sonraki faz için öneri: önce bu dış kontrollerin ayrı threat review'ı,
operatör runbook/keystore/CSR, ayrı host restore ve uzun süreli bounded
failure-load tatbikatı. Sonra yalnız ayrıca yetkilendirilmiş deployment
kararı. Bunlar Phase 5C başlangıcı veya üretim açılışı değildir. Son kabul
kararı kullanıcıya aittir.

## Teslim kapısı

Son geniş E2E **171 PASS / 0 FAIL / 0 SKIP** verdi (214,308 s). Backend ve
frontend ile birlikte alan bazında 1.391 başarılı test vardır; hedefli tekrar
ve operator probe'ları bu toplama eklenmez. [Sayısal sonuçlar](phase-5b-test-results.json).
Snapshot helper sequence düzeltmesi ayrıca tamamen yeni bir DB'de gerçek
fresh migration + copy ile doğrulandı: max history ID = sequence = 26, PASS.
Wrapper'ın yeni/özel artifact output yolu `--list` ile doğrulandı, PASS.

[Son secret taraması](phase-5b-secret-scan.json): HEAD diff + yeni nonignored
dosyalar, screenshot'lar dahil **99 dosya / 15 bilinen gizli değer / 0 bulgu**.
Özel anahtar PEM imzaları ayrıca aranır. Bu statik tarama evrensel sırsızlık
garantisi değildir; gerçek credential dosyaları/yedekler Git dışında kaldı.

Yeni 16380 fault-test Redis'i iş bitiminde durduruldu; volume ve test DB'leri
korunur. Geliştirme PostgreSQL 5432 ve Redis 6380 çalışır durumda bırakıldı.
QA/E2E'nin 8000/3000 süreçleri kapandı. Genel uzak alım, destructive retention
ve canlı capture açılmadı. Push/deploy yapılmadı. Laboratuvar kapsamı için
Phase 5B kabul incelemesine hazırdır; production rollout BLOCKED kalır.
