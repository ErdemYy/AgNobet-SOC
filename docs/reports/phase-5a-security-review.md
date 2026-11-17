# Phase 5A — Güvenlik incelemesi

Başlangıç `7dd9585`, tarih 17 Kasım 2026. Kapsam: yerel araştırma sistemi ve
gelecek sensör güven sınırı. Bu belge üretim onayı değildir.

## Yöntem ve kanıt

CLAUDE/AGENTS, ADR-001–012, roadmap, threat model, bütün mevcut Alembic
migration'ları, registry/auth/session/CSRF, normalizer/Redis/persister,
analist sensör scope'u ve test kaynak korumaları incelendi. Geliştirme DB'si
salt okunur snapshot ile kaydedildi: revision 0007,24sentetik gözlem,27 audit;
runtime hesabı superuser/createdb/createrole. Hiçbir production ağ testi,
aktif tarama veya paket yakalama yapılmadı.

## Bulgular

| ID / sınıf | Mevcut koruma | Eksik / gerçek etki | Mitigasyon ve faz |
|---|---|---|---|
| S5-01 HIGH — sensör taklidi | Uzak giriş route'u yok; registration admin-only | Gerçek makine kimlik/TLS/CA yok; inventory authentication sayılırsa sahte telemetri | 5A metadata/onay/tek kullanım çekirdeği; remote kapalı. 5B mTLS ve güvenilir peer bağlama |
| S5-02 HIGH — TLS yok | Loopback listener, Host allow-list, production telemetry disabled | Shared/non-loopback erişimde credential/telemetri gizliliği sağlanmaz | TLS/rediss/PG verify-full deployment önkoşulu; 5A yeni listener açmaz |
| S5-03 HIGH — aşırı DB yetkisi | Parametreli SQL, audit append-only trigger | Gözlenen runtime superuser trigger/schema/data bütünlüğünü aşabilir | Ayrı owner/migrator/runtime rol matrisi ve GRANT testleri 5B; bu tur role değiştirilmedi |
| S5-04 HIGH — ayrıcalıklı yerel Redis yazarı | Redis password, loopback, event schema | Redis credential/shell kontrolü olan kişi pipeline payload'ını taklit edebilir; idempotency tek başına doğruluk değildir | Runtime ACL ve authenticated admission/outbox 5B; 5A zarf validator'ı uzak admission olarak bağlanmadı |
| S5-05 HIGH — kuyruk/DB tüketimi | Bounded batch, MAXLEN, slowest-group backpressure, login throttle | Çok üreticili atomik kota/per-sensor rate limit ve durable remote receipt yok | Uzak adapter BLOCKED; admission kota ve kapasite/fault-injection 5B |
| S5-06 MEDIUM — credential theft | Yeni core256 bit random, SHA-256, SecretStr; API'de token/hash yok | Güvenli token teslimi ve özel anahtar deposu yok | HTTP issue/redeem sunulmaz; 5B güvenli teslim/keystore |
| S5-07 MEDIUM — replay / yarış | DB kilidi, issued/consumed/revoked/expiry; tek redeem; rotation atomic | Ağ replay penceresi ve transport replay counter yok | İç çekirdek PASS; remote replay tasarımı5B; remote kapalı |
| S5-08 MEDIUM — forged timestamps | receive-time sunucu bağlamı; mevcut UTC/skew validasyonu; zamanlar ayrı | Sensör event-time doğruluğu bağımsız kanıtlanmaz; geçmiş PCAP zamanı eski olabilir | UI ayrımı ve offline validator5A; authenticated sensor clock monitoring5B |
| S5-09 MEDIUM — kötü payload | API64 KiB önparse, zarf128 KiB/100 event/derinlik 16, duplicate-key/NaN/schema/extra-field reddi | Remote decompression/framing uygulanmadı | İç validator5A; network adapter ve reverse-proxy limits5B |
| S5-10 MEDIUM — cross-sensor karışma | Mevcut analyst scope ve404; zarf motor/sensör/run/hash eşleşmesi | Compromised authorizedsensor kendi kapsamındaki gözlemi yalanlayabilir | Authentication truth garantisi değildir; sensör izolasyonu/attestation/analist incelemesi5B |
| S5-11 MEDIUM — duplicate/conflicting event | PCAP UUIDv5, unique source, idempotent INSERT, commit-beforeACK | Ayrı payload'ın aynı id ile sunulmasında conflict-ignore bütünlüğü doğrulamaz | Trusted offline boundary korunur; remote content-conflict receipt politikası5B |
| S5-12 MEDIUM — audit bütünlüğü | DB trigger; yeni başarılı trust değişimi+audit aynıtransaction, failrollback | Superuser/WAL/host compromise karşısında değişmez dış audit yok; DBdown audit yazılamaz | Dış append-only archive, leastprivilege ve alarm5B |
| S5-13 MEDIUM — Docker daemon ayrıcalığı | Enginecontainer nonroot/no caps/networknone/readonly/limits | Docker CLI operatörü host daemon ayrıcalığı taşır | API'ye socket verilmez; dedicatedoperator/rootless değerlendirmesi5B |
| S5-14 MEDIUM — saklama/mahremiyet | PCAP/log gitignored; yeni dryrun sıfır silme, bounded+dependencyreason | Diskte ACL, legalhold, kapsamlı kanıt bağı ve otomatik accounting yok | Policy matrix5A; yetkilendirilmiş cleanup/hold ve storage alarm5B |
| S5-15 MEDIUM — yerel yükseltme / humanidentity | Argon2id, sessions, CSRF/RBAC, auditedCLI | Shell+DB secret sahipliği admin recovery gücü; MFA/SSO yok | İşletim hesabı/secretmanager ve IdP5B; mevcutCLI gücü değiştirilmedi |
| S5-16 LOW — sağlık yanlış yorumlama | Heartbeat null/not_measured; remote disabled; offline timestamps açık | Uygulama bağlı göstergesi sensör bağlı sanılabilir | Sensör ve API metinleri ayrıldı5A; gerçekheartbeat5B |
| S5-17 LOW — schema rollback | Additive0008, eski tablo/trigger değişmez | Dolu yeni tabloları drop etmek kimlik lineage kaybettirir | Migration otomatik populateddowngrade reddeder; boşscratch roundtrip PASS |
| S5-18 LOW — testkontaminasyonu | Explicit *_test+Redisindex guards, read-only source/newdest | Yanlış env ile eski ingestpytest dev DB'sini seçebilir | Reproducibleexplicit env zorunlu; bu tur izolelab/scratch; dev hashparitesi |

Mevcut loopback/kapalı remote kapsamda doğrulanmış **CRITICAL** bulgu yoktur.
Bu, HIGH bulguların çözülmüş olduğu anlamına gelmez. Kimliksiz/TLS'siz public
alımı açmak kabul edilemez; bu deployment yapılmadı ve bir bayrakla açılamaz.

## Gizlilik ve köken

Fingerprint yalnız public sertifika kimliğidir; özel anahtar/token tutulmaz.
API, audit ve görsel raporlar enrollment token'ı içermez. Credential hash'i
yalnız DB'dedir. Audit payload veya not metni kopyalamaz. Synthetic hiçbir
aşamada real olarak yükseltilmez. `pcap_replay` offline sınıflandırmadır;
operatörün yetki/kaynak kanıtını tek başına kriptografik olarak doğrulamaz.
Gelecek mTLS sensörü bile bildirilen trafiğin doğru olduğuna garanti vermez.

## Kabul sınırı

Phase 5A için güvenli iç temel ve yerel kontrol düzlemi incelenebilir durumdadır.
Gerçek remote onboarding, live-ingest, sensor heartbeat, uçtan uca TLS,
least-privilege rollout, üretim kapasitesi ve destructivecleanup uygulanmadı.
Bu başlıklar Phase 5B/deployment önkoşullarıdır; başarı gibi gösterilmez.
Son gate sayıları ve arıza matrisi [operasyon raporunda](phase-5a-operational-foundation.md).
