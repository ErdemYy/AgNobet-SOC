# Phase 5B — Güvenlik incelemesi

Başlangıç `47cc540`; 17 Kasım 2026. Kapsam güvenilir sunucu/yerel işletmen ve
izole loopback laboratuvardır. Bu, production/public remote onayı değildir.
Phase 5A'daki gerçek 5 HIGH / 10 MEDIUM / 3 LOW bulgu aşağıda korunur.
`PASS` laboratuvarda doğrulanan kontrolü; `BLOCKED` çözülmemiş dış işletim
gereksinimini belirtir. Authentication, gözlemin doğru/gerçek olduğuna veya
güvenlik incident'i bulunduğuna garanti vermez.

| ID / sınıf | Kod ve gerçek kontrol | Sonuç / kalan risk |
|---|---|---|
| S5-01 HIGH — sensör taklidi | `sensor_tls.py`, `sensor_connection.py`; gerçek SSL peer, CA/EKU/SAN/fingerprint, sensör ve credential scope | PASS lab: yanlış/unknown/başka sensör/iptal edilmiş kimlik reddi. BLOCKED dış sensör onboarding/production PKI; genel remote kapalı |
| S5-02 HIGH — TLS yokluğu | `server_context`, doğrudan mTLS, minimum TLS 1.2, client server-chain/hostname doğrulaması; forwarded header yok | PASS gerçek socket testleri; BLOCKED public TLS edge/CA işletimi |
| S5-03 HIGH — runtime PG superuser | NOLOGIN owner, ayrı NOSUPER migrator/runtime; `db._runtime_identity`; API machine-auth/heartbeat/observation overwrite yetkisi yok | PASS gerçek development role probe'ları, migration rolüyle upgrade ve operator runtime reddi. OS identity ayrımı ayrıca gerekir |
| S5-04 HIGH — Redis yazarı taklidi | API stream yazamaz; auth counter yetkisi ayrıdır. Worker key/command ACL; lab stream namespace, PG canonical receipt kontrolü | PASS yerel ACL/restart/namespace ve persist edilmiş içerik çatışması karantinası. Compromised trusted worker/host, dış Redis TLS/OS izolasyonu BLOCKED |
| S5-05 HIGH — queue/DB exhaustion | PG transaction/advisory lock, atomik kota/idempotency, 30/dk, 20/100 pending, 256 MiB lab sınırı; trim etmeyen atomik Redis publish; WAL ayarı kontrolü | PASS bounded lab, outage/replay/partial-write/restart/recovery. Üretim flood/HA/capacity BLOCKED; public alım yok |
| S5-06 MEDIUM — credential theft | SHA-256 token DB'si, 10 dk one-use, protected delivery file, SecretStr, şifreli CA ve ACL'li yaprak anahtarları | PASS yerel teslim/binding. BLOCKED harici cihaz keystore/CSR/secret-manager; aynı OS hesabındaki sırlar host RCE'den korunmuş sayılmaz |
| S5-07 MEDIUM — replay/race | Enrollment row lock/consume, atomic rotation, receipt digest + event-key PK; heartbeat sequence/credential/time | PASS concurrency, replay, expiration ve açık eski TLS bağlantısı reddi |
| S5-08 MEDIUM — forged clocks | Receive/process sunucu; heartbeat ±60 sn, geleceğe >5 dk olay reddi; tarihsel PCAP ayrı | PASS sınırlar. BLOCKED event-time doğruluğunu bağımsız ispat/NTP izleme; eski olay zamanı canlılık değildir |
| S5-09 MEDIUM — malicious payload | 100/128 KiB/16 depth, duplicate-key/NaN/UTF-8/version/extra/type sınırları; compression kapalı; kontrol body 4096 | PASS schema/HTTP exact byte boundary. Production edge flood/header/handshake yük koruması NOT TESTED/BLOCKED |
| S5-10 MEDIUM — cross-sensor / compromised sensor | Cert UUID + registry + grant + engine + PCAP hash + varsa CIDR scope; mevcut ANALYST görünürlüğü | PASS sensör izolasyonu. BLOCKED yetkili sensörün kendi kapsamındaki yalanını/ham kaynağı bağımsız doğrulama; lab verisi real'a yükseltilmez |
| S5-11 MEDIUM — duplicate/conflicting content | Canonical receipt, global event key, 409 overlap, persisted row karşılaştırması; overwrite yerine karantina | PASS duplicate, farklı payload, kısmi Redis yazımı ve metadata öncesi consumer recovery |
| S5-12 MEDIUM — audit integrity | Trigger korunur; runtime UPDATE/DELETE/TRUNCATE reddi; başarı + audit tek commit; audit hatasında rollback | PASS yerel bütünlük. BLOCKED off-host immutable archive ve DB yokken kalıcı failure audit. TLS/framing ve authorization denial sayacı bütün ağ saldırılarını ölçmez |
| S5-13 MEDIUM — Docker daemon ayrıcalığı | API/sensöre Docker socket verilmez; gerçek engine fixture'ları mevcut kısıtlarla; fault Redis ayrı nonroot/readonly/capsiz container | BLOCKED dedicated/rootless operator/host izolasyonu; Docker yetkisi host güven sınırıdır |
| S5-14 MEDIUM — retention/privacy | Dry-run, dependency hold, receipt referansı, sıfır otomatik silme; DB + fiziksel evidence restore; özel yedek ACL | PASS veri koruma. BLOCKED şifreli/off-host backup, hukuki hold süreci ve yetkili destructive policy; bunlar etkinleştirilmedi |
| S5-15 MEDIUM — local escalation/human identity | Argon2/session/RBAC/CSRF korunur; SQL runtime ayrılır, operator dosyaları özel | BLOCKED MFA/IdP/ayrı OS servis hesapları; shell+operator secret hâlâ recovery yetkisidir |
| S5-16 LOW — health yanlış yorumu | `not_measured/verified_recent/stale/credential_unavailable`; heartbeat/batch/PCAP/API ayrı; TR/EN | PASS grounded state/timeout/recovery/UI; recently verified kesintisiz TCP demek değildir |
| S5-17 LOW — rollback veri kaybı | 0008 incelendi; 0009–0011 additive; populated downgrade guard; fresh/roundtrip/restore hash'leri | PASS. Kimlik/inbox verisi varken destructive downgrade yapılmaz |
| S5-18 LOW — test contamination | Yeni scratch DB, ayrı 16380 Redis/volume, explicit resource guard, ayrı namespace; development hash paritesi | PASS; diğer projelerin 6379'u/container'ları değiştirilmedi. Windows symlink testi izin nedeniyle NOT TESTED |

S5-18 için PASS bu teslimin izole çalıştırmasına aittir. Eski pytest girişleri
kendiliğinden güvenli bir DB seçmez; explicit environment/wrapper kullanılmalıdır.

## Sırların korunması ve düzeltilen hatalar

Frontend yalnız fingerprint/expiry/operasyon metadata'sı alır; token/hash veya
özel anahtar almaz. Enrollment HTTP yanıtı yalnız status'tür. Token DB'de
hash'tir; yerel teslim dosyası başarılı redemption sonrasında tüketilir.
Kullanılmamış kısa ömürlü teslim dosyasının fiziksel secure-erase garantisi yoktur.
Laboratuvar yaprak anahtarları at-rest şifreli değildir; SID/SYSTEM ACL ve kısa
süre ile sınırlıdır. Üretim keystore'u uygulanmış sayılmaz.

İlk role provisioning denemesinde SQL parametre tip hatası nedeniyle exception
parametrelerinde yeni üretilmiş, **hiç etkinleşmemiş** geçici bir değer göründü.
Transaction geri alındı; farklı yeni değerlerle devam edildi. `hide_parameters`,
server-side quoting/cast ve sır içeren CLI'lerde hata detayını bastıran çıkış
eklendi. Etkin credential değeri rapora/repoya yazılmaz; son diff/known-secret
taraması teknik raporda kaydedilir. Bu ilk hata saklanmaz veya başarılı sayılmaz.

Strict JSON geçişinde, mevcut computed provenance flag validator'ı altında
UTC string round-trip'i 11 hedefli testi bozdu. Testler gevşetilmedi: yalnız
yeni controlled context için native strict datetime parsing korundu; offline
varsayılan sözleşme değişmedi. Son ilgili schema/adapter grubu 109 PASS verdi.

## Açık sınırlar

PG crash/power-loss/HA doğrulaması ortak developer PG'sini durdurarak yapılmadı.
Gerçek bağlantı reddi, rollback, tekrar deneme, tam restore ve izole Redis
process restart test edilir. PostgreSQL fsync/full_page_writes/synchronous_commit
koşulları kabul önkoşuludur; bunlar donanım/host güvenliği garantisi değildir.

Lokal CA ve TLS sertifikası gerçek production cihaz doğruluğunu ispatlamaz.
Uzak gerçek origin, live capture, public listener, ML operasyonel inference,
otomatik müdahale ve Phase 5C başlatılmadı. Çözülmemiş platform kontrolleri
nedeniyle production remote rollout **BLOCKED** kalır.
