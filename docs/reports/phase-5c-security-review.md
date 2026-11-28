# Phase 5C — Güvenlik incelemesi

## Phase 5C-R4 — 19 Kasım 2026, güncel karar

**Development BLOCKED / production NO-GO. CREDENTIAL ROTATION PENDING.** [R4 sonuçları](phase-5cr-r4-results.md), [makine kanıtı](phase-5cr-r4-results.json), [çalıştırılabilir staged rotation ve tam-cluster cutover planı](phase-5cr-r4-operations.md). Aşağıdaki R3/R2 bölümleri tarihsel kanıt olarak korunur.

Etkilenen `agnobet` operator rolü SUPERUSER/CREATEROLE/CREATEDB/REPLICATION/BYPASSRLS yetkilidir. Gerçek exposure’daki parola hâlen aktif config ile eşleşir. Üç config kaynağı ve ayrı API runtime rolü envanterlendi. Gerçek plan yalnız PREPARED, approval=false; canlı parola/config/restart değişikliği yok. CLI33 hedefli test ve ayrı sentetik PostgreSQL’de gerçek new-accept/old-reject/config/data/audit provasıyla doğrulandı. Bu canlı rotation veya HTTP servis recovery kabulü değildir.

Tek gerekçeli Zeek adayı: dört Kerberos runtime paketi1.21.3-5+deb13u1 → **1.22.3+agnobet1**, verified MIT source ve pinned Alpine vendor SHA512 ile yerel build. İmzalı Debian main/security hâlâ eski sürüm; updates/backports alternatifi yok. MIT PGP self-certification SHA1 nedeniyle reddedildi, politika gevşetilmedi; imza PASS denmez. Debian APT imzaları/hash’leri ve tam offline indeks doğrulaması PASS; metadata gizleme yok. Zeek engine yeniden derlenmedi;3243 engine dosyası aynı, gerçek PCAP7 JSON/11 olay ve lineage/attributes/time/determinism/izolasyon PASS. Kerberos keytab decrypt/exploit fixture’ı yok;14 MIT CVE için source geçişi27 CVE’nin kapanması değildir.

Trivy0.69.3/07:06:49 UTC eski DB’de R3 baseline ve R4 adayının her biri **0C/100H/120M/85L/10U**. Ayrı güncel13:02:29 UTC snapshot’ında ikisi de **0C/100H/120M/85L/12U**. Her iki snapshot’ta27 ayrı HIGH CVE ve unchanged gate exit1; source patch scanner’da kapanmış sayılmaz. Suppression/VEX/risk istisnası yok; aday promote edilmedi. Digest `sha256:60d9e26cbb9d0a1a240b76e06566c53d90108d8d7a4f78c68e49074cf3cbf128`; eski image/SBOM’lar korunur. API/PG0-bulgu R3 sonuçları tarihsel; bu tur o image’ler yeniden taranmadı.

PostgreSQL’de önceki subset sınırı giderildi: tüm20 DB’nin WAL dahil tam backup’ı, iki ayrı volume’de17.12 restore ve untouched backup’tan17.6 rollback PASS.19 connectable DB/654 tablo,20 DB catalog/ACL/locale,6 rol/member/grantor/verifier, extensions ve ana0011 eşit; template0 fiziksel kapsamdadır. Source volume başka project’te kullanılmıyor. Canlı PG17.6 değiştirilmedi; inaktif UID70 cutover config doğrulandı. Rotation sonrası fresh complete backup ve ayrı canlı cutover onayı gerekir.

Development40 tablo/24 gözlem/2 analiz/27 audit/2 PCAP hash’i aynı. Geniş final regresyon security FAIL nedeniyle yapılmadı. Commit/push/deploy/Phase5D yok; üretim PKI/KMS/immutable audit/off-host backup/PITR/HA/power-loss/soak açık. Son Git ve secret/integrity kontrolleri R4 makine raporunda.

---


## Phase 5C-R3 ? 19 Kas?m 2026, g?ncel karar

**Development Acceptance: BLOCKED. Production Readiness: NO-GO.** Bu b?l?m eski oturumlar?n durumlar?n? g?nceller; a?a??daki tarihsel kay?tlar korunur. [27 CVE k?k neden tablosu](phase-5cr-zeek-cve-analysis.md), [tam image/CVE/build/test envanteri](phase-5cr-r3-results.json), [PostgreSQL ve rotation runbook](phase-5cr-r3-operations-runbook.md).

Trivy0.69.3, pinned scanner `sha256:bcc376de8d77cfe086a917230e818dc9f8528e3c852f7b1aff648949b6258d1c`, ayn? DB Version2 / UpdatedAt2026-11-19 07:06:49 UTC ile **bu tur b?t?n a?a??daki image?ler yeniden tarand?**. Say?lar paket/advisory e?le?meleridir; Unique s?tunu yaln?z CVE-* kimliklerini b?t?n severity / HIGH+CRITICAL olarak sayar; CVE olmayan TEMP-* kay?tlar? hari?tir. HIGH/CRITICAL convert kap?s? de?i?medi; ignore/VEX/risk istisnas? yok.

| Image | Critical | High | Medium | Low | Unknown | Unique CVE (all / H+C) | Security gate |
|---|---:|---:|---:|---:|---:|---:|---|
| original | 8 | 223 | 274 | 172 | 49 | 359 / 117 | FAIL |
| node | 5 | 150 | 169 | 98 | 10 | 216 / 69 | FAIL |
| node-free | 0 | 104 | 121 | 86 | 10 | 131 / 27 | FAIL |
| candidate | 0 | 100 | 120 | 85 | 10 | 131 / 27 | FAIL |
| api | 0 | 0 | 0 | 0 | 0 | 0 / 0 | PASS |
| postgres | 0 | 0 | 0 | 0 | 0 | 0 / 0 | PASS |
| development-postgres | 3 | 57 | 65 | 54 | 1 | 129 / 49 | FAIL |

R3 aday digest?i `sha256:53991d813ebc7543481dab337c04bca22c496f85983b597497460ce13a54e1ff`. Parent Node-free digest?i `sha256:26778a6c0f8d036597f65d9519ae75a06463ed2330aa59f804c437eed44448b0` korunur. A?s?z, ayr? `Dockerfile.zeek-r3` yaln?z kullan?lmayan **mount** paketini normal APT purge ile ??kar?r. Paket DB?si/library metadata?s? gizlenmedi; essential ncurses-bin/util-linux/perl-base k?rlemesine kald?r?lmad?. 104?100 HIGH, **27?27 benzersiz HIGH CVE**: d?rt paket e?le?mesi ??kt?, hi?bir CVE b?t?n?yle kapanmad?. Yeni aday g?venlik kap?s? exit=1; CI/ingest varsay?lan?na terfi edilmedi. Runtime?da paket y?neticisi ve essential base ara?lar? kal?r; tam dependency minimizasyonu tamamland? denmez.

MIT?nin 1.22.3 duyurusu kalan14 Kerberos CVE?ye fix sa?lar; Debian trixie 1.21.3 paketi h?l? vulnerable. RHEL9 vendor backport build?i1.21.1-10.el9_9.2, kurulu Debian paketini d?zeltmez. Libpcap1.10.7 ve di?er upstream yamalar tabloland?; hi?bir upstream fix varl??? uygulanm?? Debian backport diye sunulmad?. Vendor no-dsa/minor etiketi yerel HIGH kap?s?n? d???rmez. G?ncel APT probe security-index timeout/404 nedeniyle exit100 ile ba?ar?s?z; eksik indeksle upgrade yap?lmad?. Ba?lang?? ~2.28GiB bo? disk ile yeni tam Zeek/vendor-base derlemesi ba?lat?lmad?; yaln?z k???k, a?s?z aday build edildi. Rastgele rebuild d?ng?s? yok.

Zeek9.0.1 payload?unun3243 dosyas? parent?la ayn? hash; resm? release API source digest?i do?ruland?. Startup, plugin/Node yoklu?u, t?m Zeek .so ldd ??z?mlemesi PASS. Ger?ek PCAP:7 JSON/11 normalize olay/0 rejection; semantik alanlar ve attributes e?it,11 source-line hash/zaman/uid ba?? PASS, missing/extra0, deterministik yeniden normalizasyon11/11 PASS. Olay s?ras? farkl? olabilir; cross-run uid/raw-line hash e?itli?i iddia edilmez. UID65534/network-none/readonly/capsiz/no-new-privileges/resource limitleri ve3 RO/RO/RW mount PASS. Eski PCAP/lineage kan?tlar? de?i?tirilmedi.

API `sha256:c3cccf078e81809bcdfc927b5826c50844db1d446df3336e73ab46e6ea380358` ve PG17.12 `sha256:b8536c4f3a0d2a4cb9342c99fdcc826b38d7ef3d17a8d3fc12fe3d2a710ae076` bu tur b?t?n seviyelerde0 bulgu/gate0. Image?ler yeniden build edilmedi. Development17.6 h?l?3 CRITICAL/57 HIGH; canl? upgrade uygulanmad?.

Yeni **fiziksel cold-cluster recovery**: logical development DB+6 rol restore edilen ayr?17.6 clone graceful stop edildi, tam PGDATA ar?ivi iki yeni volume?e a??ld?.17.12 upgrade ve eski17.6 rollback startup?lar?40 tablo/rol/parola hash/?yelik/grantor/owner/ACL/extension/0011/FK e?itli?iyle PASS. ?lk UID hatal? attempt korundu; d?zeltilen non-root ko?u PASS. Bu izole cluster recovery kan?t?d?r; ger?ek development??n20 DB?sinin tamam?n?n restore?u, power-loss veya PITR de?ildir.377 ayar, HBA, database/locale/config ve Docker host config redakte ?zel envantere al?nd?. Canl? ge?i?/rollback runbook?u haz?r; canl? servis de?i?tirme ad?m? a??k kullan?c? onay? gerektirir.

**S5C-07 rotation OPEN:** ?ifreli karantinadaki iki ?zg?n artifact yaln?z bellekte AES-GCM do?ruland?. ??lerinde h?len yap?land?r?lm?? operator parolas? bulundu; mevcut parola ile TCP/SCRAM ba?lant?s? ba?ar?l?, yanl?? parola InvalidPasswordError ile reddedildi. S?r de?eri yazd?r?lmad?. Redaksiyon eski credential?? iptal etmez. Rotation, ba??ml? secret-source g?ncellemesi, pool recycle ve eski-parolayla negatif TCP probu runbook?ta; i?lem yap?lmad?. Local trust socket testi iptal kan?t? say?lmaz.

Development ba?lang??/sonu? **40 tablo hash?i /24 g?zlem /2 analiz /27 audit /2 PCAP hash?i /migration0011 ayn?**. Kullan?c? DB/volume?i yeniden olu?turulmad?; testler yeni label?l? izole volume?lerde, container?lar durdurulmu? ve kan?t/volume?ler korunmu? durumda. ?lgisiz projelere m?dahale yok.16 reporting/DB-boundary testi PASS; ?nceki ba?ar?lar yeni benzersiz say?ya eklenmedi. G?venlik kap?lar? ba?ar?s?z oldu?undan geni? final backend/frontend/E2E/engine regresyonu tekrarlanmad?. ?nceki Suricata/Redis/mTLS/frontend ba?ar?lar? tarihsel kan?tt?r, bu turun yeni testleri de?ildir.

Git ba?lang?? main/79cc26c4262885b2e0171070c6e83d14624bcea8,35 modified/68 untracked, staging bo?. ?nceki ?al??ma korundu. Kabul commit?i, push/deploy, canl? rotation/upgrade veya Phase5D yok. Son Git say?lar? ve secret/integrity kontrolleri [makine raporunda](phase-5cr-r3-results.json).

### Phase 5C kapsam?n?n yeniden kabul de?erlendirmesi

| Ba?l?k | Karar / kalan ko?ul |
|---|---|
| PKI lifecycle | Lab kan?t? korunur; d?? CA/CSR/cihaz keystore ve ger?ek lifecycle i?letimi BLOCKED |
| Secret management | Redaksiyon/ACL yerel kan?tlar? korunur; ger?ek aktif exposure rotation OPEN, KMS/escrow yok |
| Audit integrity | Yerel append-only/checkpoint; d?? immutable anchor ve DB-owner g?ven s?n?r? OPEN |
| Backup/restore | Logical ve yeni izole fiziksel restore PASS; all-DB live backup, off-host encryption, WAL/PITR OPEN |
| Redis/PostgreSQL recovery | Eski bounded Redis recovery korunur; R3 PG physical PASS; Redis TLS/ACL deployment, HA/power-loss OPEN |
| Retention | Bounded dry-run korunur; tam legal-hold/transitive kaynak katalo?u yok, destructive deletion a??lmad? |
| Observability | Yerel ?l??mler korunur; production alarm/on-call/disk/lease izleme eksik |
| SOC frontend | ?nceki555 unit/177 E2E ve Chrome QA tarihsel; frontend bu tur de?i?medi, pahal? tekrar yok |
| Docker hardening | Yeni Zeek aday izolasyonu PASS; development PG eski profil/17.6 ve ba??ml?l?k kap?s? OPEN |
| Dependency security | API/PG17.12 yeni scan PASS; R3 Zeek0C/100H/27HIGH-CVE FAIL; devPG3C/57H FAIL |
| Capacity/performance | ?nceki bounded lab ?l??mleri korunur; uzun s?reli soak, production RPO/RTO/HA/power-loss yok |

??z?mlenmemi? HIGH?lar ve aktif credential exposure kabul edilmedi. Development **BLOCKED**, production **NO-GO**; PKI, immutable audit, harici ?ifreli backup, WAL/PITR, HA/power-loss ve uzun kapasite ?nko?ullar? tamamlanmadan production GO verilemez. G?venlik kriterleri sonradan gev?etilmedi.

---


## Continuation 2 — nihai karar

**BLOCKED / production NO-GO.** Node-free9.0.1 build tamamlandı; digest
`sha256:26778a6c0f8d036597f65d9519ae75a06463ed2330aa59f804c437eed44448b0`.
Node/JavaScript ve eksik shared library yok; gerçek PCAP, JSON/normalizasyon,
11 kaynak hash/zaman ve container izolasyonu PASS. Ancak yeni tarama
**0 CRITICAL/104 HIGH/121 MEDIUM/86 LOW/10 UNKNOWN**, gate exit=1.
104 HIGH/27 ayrı CVE açık; aday terfi ettirilmedi. İlk olay sırası farkı
incelemede yalnız sıralama olarak doğrulandı; semantik/attributes çokluk kümesi
eşit. [Tam CVE/SBOM/digest kanıtları](phase-5cr-continuation2.json),
[ayrıntılı kapsam ve seçenekler](phase-5cr-resume.md).
API/PG adayları0 bulgu, development PG3 CRITICAL/57 HIGH; rotation/fiziksel
rollback ve üretim işletim engelleri açık. Eşik/suppression değişikliği yok.

## Continuation 2 — 19 Kasım 2026

**BLOCKED / production NO-GO.** [Yeni kanıt ve tam CVE listesi](phase-5cr-continuation2.json).
API/PG yamalı adayları yeniden build edilmedi; digest üzerinden yeni Trivy
0.69.3 + aynı DB snapshot taraması bütün severity'lerde 0 bulgu ve kapı exit=0.
API/mTLS, PG klon veri/owner/ACL ve Redis ağsız smoke kontrolleri başarılı.
İlk PG clone role-grantor replay'i başarısızdı; kaynakla aynı bootstrap yöneticisi
ile son provada özgün grantor dahil rol restore PASS. Fiziksel rollback ve açık
kullanıcı yetkisi henüz yok; canlı upgrade kabulü verilmez.
Eski17.6 digest'i ile ayrı klonda mantıksal backup restore/rollback PASS;
bu fiziksel volume veya tam-cluster rollback testi değildir.

Development PG17.6: 3 CRITICAL/57 HIGH; CRITICAL CVE-2026-31789 iki OpenSSL
paketinde, CVE-2025-68121 Go stdlib'de. Mevcut Node'lu Zeek: 5 CRITICAL/150 HIGH.
Node-free build devam ederken sonucu bilinmiyor; kabul/entegrasyon yapılmadı.
Hiçbir suppression veya gate gevşetmesi uygulanmadı. Bilinen credential için
994 çalışma dosyası, 1171 Git blob ve 109 özel log/XML taraması temiz;
bu bilinmeyen sırların tümünü kapsayan garanti değildir. agnobet operator
credential rotation'ı OPEN, canlı credential değiştirilmedi.
[Digest'ler, kapsam, yeniden üretilebilirlik sınırları ve testler](phase-5cr-resume.md).

## 19 Kasım 2026 — Güncel remediation kararı

**BLOCKED / production NO-GO**. Aşağıdaki 18 Kasım bulguları tarihsel olarak
korunur. [Paket/CVE bazında güncel sınıflandırma, CVSS, vendor linkleri ve SBOM
hash'leri](phase-5cr-image-findings.json), [düzeltme ve test raporu](phase-5c-remediation.md).
HIGH/CRITICAL politikası, severity ve scanner ignore ayarları gevşetilmedi.

| Bulgu | Güncel durum |
|---|---|
| S5C-01 picomatch | NOT AFFECTED, bu advisory kaydı için: [GHSA geri çekildi](https://github.com/advisories/GHSA-fc5q-39xc-vjpf); paket yaması uygulanmış sayılmaz; untrusted glob güvenliği için genel muafiyet değildir |
| S5C-02 minimatch | FIXED: yalnız 10.2.6 dalına 11.0.1 override; frozen lockfile, lint/typecheck/build ve 555 test PASS; MODERATE audit PASS |
| S5C-03 / API | FIXED eski HIGH image eşleşmeleri: Python 3.12 Alpine + vendor krb5 1.22.3-r0, aynı Python lockfile; son 0 CRITICAL/0 HIGH; 16 MEDIUM/1 LOW OPEN |
| S5C-04 PostgreSQL | FIXED production adayında: 17.12, UID70, root-only gosu kaldırıldı; 1/25 → 0/0; development 17.6'nın 3/57 bulgusu OPEN, otomatik yükseltilmedi |
| S5C-05 Zeek | PARTIAL: 8/223 → 5/150; Python/Git/build araçları çıkarıldı, parser 9.0.1 kaldı. Dört CRITICAL OPEN, CVE-2026-84961 NOT AFFECTED; ham scanner 5 sayısı ve FAIL kapısı korunur |
| S5C-06 Suricata | FIXED: signed vendor paket güncellemesi, engine 8.0.8; 0/33 → 0/0; gerçek PCAP PASS |
| S5C-07 raporlama | Redaksiyon kontrolleri PASS; UTF-16 credential/PEM algılama eklendi. Gerçek credential rotation OPEN; değer otomatik değiştirilmedi |
| S5CR-01 yerel env ACL | FIXED bu hostta: iki dosyanın geniş inherited izinleri kaldırıldı; yalnız mevcut SID/SYSTEM, byte içeriği aynı. İlk ACL uygulama hatası düzeltilip erişim/hash doğrulandı; genel Windows secret-manager enforcement tamamlanmış değildir |

Zeek `node-undici` gerçek kaynak sürümü 7.3.0. [Vendor](https://github.com/nodejs/undici/security/advisories/GHSA-w293-vg96-wgc3)
CVE-2026-84961 için 7.24.1–7.29.1 öncesi / 8.0–8.10.2 öncesi aralıklarını
bildirir; source inspection etkilenen BalancedPool JSON-clone yolunun olmadığını
doğrular. Bu kayıt scanner'dan gizlenmedi. Diğer dört CRITICAL ve 150 HIGH
FIXED/MITIGATED diye kapatılmadı. Offline network-none/capsiz izolasyon exploit
kanıtı veya güvenlik kabulü değildir. Tam kalan liste yukarıdaki JSON'dadır.

---

18 Kasım 2026. Başlangıç `79cc26c`. Önceki 5 HIGH / 10 MEDIUM / 3 LOW
bulgunun kimlikleri korunur. Aşağıdaki yeniden eşleme güncel kod incelemesidir;
eski test PASS'leri yeni test sayısına eklenmez. Laboratuvar kontrolünün PASS
olması üretim bulgusunun bütünüyle kapandığı anlamına gelmez.

| ID / önem | Güncel kanıt ve durum | Etki / kapatma koşulu |
|---|---|---|
| S5-01 HIGH | `sensor_tls`, `sensor_connection`, `sensor_trust`; doğrudan SSL peer, CA/EKU/SAN/fingerprint; TLS ret/rotation testleri. PASS lab / BLOCKED üretim | Sensör taklidi; cihaz CSR/keystore, gerçek PKI onboarding ve dış doğrulama gerekir |
| S5-02 HIGH | `server_context` CERT_REQUIRED, TLS >=1.2, başlık kimliği yok; gerçek socket ret testleri. PASS lab / BLOCKED üretim | Ağ kimliği/şifreleme; TLS edge, CA işletimi, handshake flood testi gerekir |
| S5-03 HIGH | `db._runtime_identity`, ayrı owner/migrator/runtime scriptleri; mevcut least-privilege kontrolü korunur. PASS kod / NOT TESTED bu fazda development grant probe | Runtime superuser istismarı; dağıtımda ayrı servis kimlikleri ve grant probe gerekir; test operatörü production rolü değildir |
| S5-04 HIGH | Redis ACL hazırlığı, PG canonical receipt ve persisted conflict karantinası; inbox/stream testleri. PASS lab / BLOCKED dış işletim | Queue yazarı taklidi; worker/host izolasyonu, production Redis TLS ve gerçek ACL provision gerekir |
| S5-05 HIGH | PG atomik kota/idempotency, 30/dk, pending/storage limit, atomic publish/no eviction; sınır testleri. PASS lab / BLOCKED üretim kapasitesi | Flood/storage tükenmesi; edge rate-limit, HA, soak ve gerçek kapasite alarmı gerekir |
| S5-06 MEDIUM | Token SHA-256/one-use/TTL, SecretStr; yeni fail-closed file-source ve redakte hata testleri. PASS lab / BLOCKED secret işletimi | Credential çalınması; cihaz keystore, KMS/escrow/OS hesap ayrımı; Windows ACL doğrulaması gerekir |
| S5-07 MEDIUM | Row lock ve atomik rotation/revoke; eşzamanlı replay ve eski TLS kimliği ret testleri. PASS lab | Replay/race; yeni dağıtımda aynı transaction/lock sırası korunmalı; kullanıcı yetkisini aşan test bypass'ı eklenmedi |
| S5-08 MEDIUM | UTC/aware datetime, heartbeat ±60s ve server receive-time; yeni expiry eşik/UTC sınır testleri. PASS lab / BLOCKED dış saat izleme | Sahte zaman; NTP/clock drift alarmı ve bağımsız event-time doğrulaması gerekir |
| S5-09 MEDIUM | Strict schema, 100 kayıt/128 KiB/depth ve compression ret; mevcut admission testleri. PASS lab / NOT TESTED production edge flood | Malicious payload; handshake/header/edge bütçeleri gerekir |
| S5-10 MEDIUM | Sensor/run/grant/engine/hash/scope binding, ANALYST object scope korunur. PASS lab / BLOCKED bağımsız kaynak doğruluğu | Ele geçirilmiş yetkili sensör kendi kapsamında yalan söyleyebilir; ham kaynak doğrulaması ve cihaz güveni gerekir |
| S5-11 MEDIUM | Receipt/event-key unique, conflicting payload 409, persisted conflict karantinası; recovery/idempotency testleri. PASS lab | Birden fazla teslim olabilir; overwrite yok, DB'de tek mantıksal kayıt. Exactly-once delivery garantisi yok |
| S5-12 MEDIUM | Append-only trigger korunur; checkpoint REPEATABLE READ + audit fail-closed + concurrency testleri. PASS yerel / BLOCKED harici | DB owner zinciri/özetleri yeniden yazabilir; off-host immutable anchor, DB yokken kalıcı audit ve bütün kritik aksiyonlar için standart before/after gerekir |
| S5-13 MEDIUM | Yeni API image non-root/readonly/capsiz; socket mount yok. PASS smoke / BLOCKED host izolasyonu | Docker operatörü host güven sınırıdır; rootless/dedicated host ve image CVE kapısı gerekir; scanner operatörü socket erişimlidir |
| S5-14 MEDIUM | AES-GCM sentetik restore, manifest/hash/migration; retention dry-run receipt bağı raporda. PASS lab / BLOCKED off-host/legal hold | Veri kaybı/gizlilik; gerçek key escrow, off-host immutable backup, WAL/PITR ve hukuki politika gerekir |
| S5-15 MEDIUM | Mevcut Argon2/session/RBAC/CSRF; yeni checkpoint/recovery ADMIN/local. PASS lab / BLOCKED MFA/IdP | İnsan/yerel ayrıcalık yükseltme; ayrı OS hesapları ve kimlik sağlayıcı gerekir |
| S5-16 LOW | Sertifika, heartbeat, son kabul ve API ayrıdır; unknown/null korunur; worker/backup not_measured. PASS kod ve hedefli QA | Yanlış güven yorumu; yeni ölçüm olmadan online/sıfır gösterilemez; saha alarm izleme eksik |
| S5-17 LOW | Yeni migration yok; zincir 0001–0011, fresh/roundtrip/populated guard mevcut testte. PASS | Destructive rollback yapılmadı; canlı verili downgrade yasak, code rollback operatör incelemeli |
| S5-18 LOW | Yeni Phase 5C DB'leri, 17380 Redis, 15432 fault PG, 13000/18000 browser; sahiplik label/manifest. PASS izolasyon / NOT TESTED fiziksel cihazlar | Test contamination; eski kaynaklar korunur, pytest yalnız explicit wrapper ile çalıştırılır |

## Yeni bulgular

**S5C-01 HIGH — picomatch ReDoS:** `pnpm audit`,
[GHSA-fc5q-39xc-vjpf](https://github.com/advisories/GHSA-fc5q-39xc-vjpf).
Kurulu 2.3.2/4.0.7 geliştirme araçları yollarında; 18 Kasım sorgusunda yayımlanmış
patch yok. Saldırgan kontrollü glob gerektirir. Uygulama API'sinden bu araca glob
aktarımı bulunmadı; runtime istismar edilebilirliği doğrulanmış değildir.
Bulgu açık tutulur; tarama kapısı devre dışı bırakılmaz. Düzeltme ve ilgili
lint/test/build doğrulaması olmadan supply-chain kapısı PASS sayılamaz.

**S5C-02 MEDIUM — minimatch glob amplification:** `pnpm audit`,
[GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249).
10.2.6 dev araç zinciri etkilenir; yayımlanmış patch 11.0.1. Major override,
TypeScript/ESLint uyumluluğu kanıtlanmadan zorlanmadı. Açık; izole geliştirme
aracında kullanıcı kontrollü glob sınırı gerekir. Bu risk muafiyet değildir.

**S5C-03 — image bağımlılıkları:** ilk bookworm image taramasında 2 CRITICAL,
99 HIGH, 147 MEDIUM, 109 LOW, 11 UNKNOWN paket-bulgu eşleşmesi görüldü. Kritik
örnekler SQLite CVE-2025-7458 ve zlib CVE-2023-45853'tür. Bunlar otomatik olarak
uygulamada exploit doğrulaması sayılmaz. Daha yeni trixie digest'iyle image
yeniden oluşturuldu; son tarama sonucu ayrı dependency raporunda tutulur.
İlk açıkları saklamak veya taramayı gevşetmek için ignore kaydı eklenmedi.

Python pip-audit kilitli bağımlılıklarda bilinen açık bulmadı. Secret taraması
tracked tree + yeni dosyalarda bilinen runtime secret'larını ve belirli key/token
pattern'lerini kontrol eder; bilinmeyen keyfi parolalar/Git geçmişi için eksiksiz
garanti değildir. Raporlar hiçbir eşleşme değerini yazmaz.

## Üretim sınırı

Public ingress, canlı capture, production inference, aktif müdahale, production
CA, gerçek deploy/push yok. Dış immutable audit **BLOCKED**. Production PKI,
secret/KMS/escrow, Redis TLS, off-host backup, WAL/PITR, on-call monitoring,
RPO/RTO ve host power-loss onayı yok. Bu inceleme üretim izni vermez.

## Son tarama ve kabul kararı

[Bağımlılık kanıtı](phase-5c-dependency-audit.json) tüm seviyeleri sayar;
sayılar paket-bulgu eşleşmeleridir, benzersiz CVE sayısı değildir.

| Image | CRITICAL | HIGH | MEDIUM | LOW | UNKNOWN |
|---|---:|---:|---:|---:|---:|
| Son API (trixie + vendor zlib düzeltmesi) | 0 | 47 | 97 | 66 | 14 |
| Mevcut development PostgreSQL 17.6 | 3 | 57 | 65 | 54 | 1 |
| Production örneği PostgreSQL 17, yeni digest | 1 | 25 | 32 | 3 | 1 |
| Redis 8.2 | 0 | 0 | 1 | 0 | 0 |
| Mevcut Suricata 8.0.8 | 0 | 33 | 67 | 0 | 0 |
| Mevcut Zeek 9.0.1 | 8 | 223 | 263 | 170 | 53 |

API HIGH sayısı 11 benzersiz advisory'ye karşılık gelir. Vendor düzeltmesi
bulunan zlib CVE-2026-85091, yalnız örnek API image'inde hedefli güncellendi;
ilk trixie 48 HIGH → son 47 HIGH. Scanner veritabanı bu karşılaştırmada aynı
gün indirilen snapshot'tır; ignore/VEX muafiyeti veya `ignore-unfixed` yoktur.
Tarayıcının çalışıp JSON üretmesi PASS; HIGH/CRITICAL kalite kapısı **FAIL**.

**S5C-04 CRITICAL — PostgreSQL image helper bağımlılığı:** yeni önerilen
image'de CVE-2025-68121 Go stdlib bulgusu sürer; mevcut development image'inde
iki ek OpenSSL paket eşleşmesi vardır. OpenSSL bulgusunun 32-bit koşulu ve
Go helper'ın gerçek kullanım yolu ayrıca triage gerektirir. 64-bit/non-root
ortamda aynı etki otomatik varsayılmadı; paket mevcudiyeti de sessizce kapatılmadı.

**S5C-05 CRITICAL — mevcut Zeek image bağımlılıkları:** node-undici ve
python3-git üzerinde 8 CRITICAL paket eşleşmesi. Node HTTP client ile offline
Zeek PCAP parser'ı aynı çalışma yolu değildir. Bu faz gerçek exploit
çalıştırmadı; erişilebilirlik/VEX veya doğrulanmış güvenli image henüz yok.
Mevcut Zeek davranışını korumak için image/adaptör sessizce değiştirilmedi.

**S5C-06 HIGH — Suricata/diğer OS bağımlılıkları:** Suricata 33 HIGH; son API
47 HIGH. Non-root/readonly/capsiz/offline koşulları etkiyi sınırlayabilir;
bütün bulguların istismar edilemez olduğu iddia edilmez. Paket ve koşul bazında
tam triage, uygun vendor image/düzeltme ve yeniden doğrulama açık gereksinimdir.

Development Compose/çalışan PG image'i değiştirilmedi. Yeni PG digest'i yalnız
kapalı production örneğindedir, deploy edilmedi. Docker Scout auth eksikliği
Trivy ile aşıldı; bir Trivy koşusu DB indirme sonrası timeout verdi ve kanıt
sayılmadı. Son taramalar başarılı çalıştı; bulgular açık kaldı.

Güvenli dağıtım hedefindeki çözümlenmemiş CRITICAL bulgular nedeniyle Phase 5C
kabulü **BLOCKED**. Bu, laboratuvarda exploit gösterildiği anlamına gelmez;
bu belirsizliği kabul edilmiş güvenlik gibi sunmama kararıdır. Production
**NO-GO**. Başarılı kabul commit'i, push veya deploy yapılmaz.

## S5C-07 HIGH — test raporunda bağlantı sırrı (düzeltildi)

Son secret taraması, başarısız migration testinin uzun pytest traceback'inde
operatör bağlantı değerinin XML raporuna ve aynı koşunun özel log'una yazıldığını
buldu. Ham XML'i redaksiyondan önce rapor dizinine yazmak hataydı. Değer bu
belgede/araç çıktısında gösterilmedi; dosya stage/commit/push edilmedi. Dışarıya
paylaşıldığına dair kanıt yoktur; bu, yerel dosyaya hiç yazılmadığı anlamına gelmez.

İki ham artifact, SHA-256 manifest'iyle AES-256-GCM şifreli özel karantinada
korundu; geri açma eşitliği doğrulandı. Anahtar ayrı dosyada, Phase 5C SID/SYSTEM
ACL dizinindedir; KMS/harici escrow değildir. Rapor ve log kopyaları redakte edildi.
İlk başarısız secret taraması ayrıca korunur:
[ilk FAIL](phase-5c-secret-scan-initial-failure.json),
[redaksiyon kaydı](phase-5c-report-redaction.json),
[son tarama](phase-5c-secret-scan.json).

Harness artık JUnit'i önce özel koşu dizinine yönlendirir; bilinen secret ve URL
credential redaksiyonundan sonra yalnız yeni bir rapor hedefine yazar. Var olan
kanıtı overwrite etmez. Failure sayısı ve test sonucu değiştirilmez. İki yeni
raporlama güvenlik testi PASS: XML geçerliliği/failure korunması ve public hedef
izolasyonu/overwrite reddi. Mevcut servis credential'ları otomatik değiştirilmedi;
olası yerel erişim değerlendirmesi ve rotation işletim kararı ayrı konudur.
Ek uçtan uca negatif probda sentetik credential içeren bir pytest failure
bilerek üretildi: harness exit=1 ve XML failures=1 korundu, credential public
rapora geçmedi. Bu beklenen negatif prob uygulama regresyonu değildir:
[raporlama sınırı](phase-5c-reporting-boundary.json).
