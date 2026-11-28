# Phase 5C-R continuation — 19 November 2026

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

---


## Continuation 2 — nihai durum

**PHASE 5C BLOCKED / production NO-GO.** Aşağıdaki eski oturum ve ara durum
kayıtları korunur; bu bölüm onları günceller. Aktif Zeek build'i yeniden
başlatılmadan tamamlandı; C++/install, runtime başlangıç ve image export PASS.
Build hatası yok; ancak güvenlik kapısı **FAIL**, aday terfi ettirilmedi.

| İmaj / aynı Trivy DB snapshot | CRITICAL | HIGH | MEDIUM | LOW | UNKNOWN |
|---|---:|---:|---:|---:|---:|
| Orijinal Zeek, önceki snapshot | 8 | 223 | 274 | 172 | 49 |
| Node'lu Zeek, yeni tarama | 5 | 150 | 169 | 98 | 10 |
| **Node-free Zeek, yeni tarama** | **0** | **104** | **121** | **86** | **10** |
| Yamalı API, yeni tarama | 0 | 0 | 0 | 0 | 0 |
| Yamalı PostgreSQL17.12, yeni tarama | 0 | 0 | 0 | 0 | 0 |
| Development PostgreSQL17.6, yeni tarama | 3 | 57 | 65 | 54 | 1 |

Node-free OCI index digest:
`sha256:26778a6c0f8d036597f65d9519ae75a06463ed2330aa59f804c437eed44448b0`.
Version **9.0.1**. Trivy **0.69.3**, aynı pinned scanner ve DB
**2026-11-19 07:06:49 UTC**. Tam JSON/CycloneDX SBOM üretildi; gerçek
`trivy convert --exit-code 1 --severity HIGH,CRITICAL` kapısı exit=**1**.
Paket/advisory eşleşmelerindeki 104 HIGH, **27 ayrı HIGH CVE** kimliğine
karşılık gelir. Ham severity korunur; ignore/VEX/suppression yoktur.

Node paket envanteri boş, JavaScript plugin yok; ldd'de libnode veya eksik
kütüphane yok. Gerçek offline PCAP: aynı SHA-256, 7 JSON log dosyası ve
**11 normalize olay/0 rejection**. UID65534, network-none/read-only/capsiz,
no-new-privileges, CPU/RAM/PID limitleri ve üç RO/RO/RW mount **PASS**.
11 olayın kaynak ham-satır SHA-256, zaman ve uid bağı ayrı ayrı doğrulandı.
Endpoint/protokol/community-id/schema/provenance/**attributes dahil** semantik
olay çokluk kümesi referansla birebir aynı; eksik/fazla olay yok.

İlk sıralı liste karşılaştırması başarısızdı: log olay sırası değişmişti.
Kayıtları semantik olarak birebir eşleyen ikinci karşılaştırmada alan farkı
bulunmadı. Koşular arası Zeek uid'si ve ham satır hash'lerinin aynı olması
beklenmedi; her source pointer kendi gerçek dosya/satır/hash'ine doğrulandı.
Bu sınırlama gizlenmedi, uygulama testi/sayısı veya scanner eşiği değiştirilmedi.
`continuation2/lineage-original-candidate.json`, `zeek-runtime.json` ve
`20261119/offline-verification/result-candidate.json` özel kanıtlardır.
Son hedefli regresyon: **58 passed**, `continuation2/targeted-final.xml`.
Upstream test binary'lerinin build edilmiş olması testlerinin çalıştırıldığı
anlamına gelmez; upstream test execution PASS iddiası yoktur.

Kalan HIGH: Kerberos paketlerinde56, util-linux ailesinde36, libpcap2, SQLite3,
acl1, systemd/udev2, ncurses3 ve perl1 gibi paket eşleşmeleri vardır;
kesin paket dağılımı ve **104 kaydın tamamı**
[nihai makine raporundadır](phase-5cr-continuation2.json). Bu 27 CVE'nin
FixedVersion alanları mevcut Debian snapshot taramasında boştur. Bu alanın
boşluğu hiçbir yerde düzeltme olmadığı anlamına gelmez. Uyumlu sonraki seçenek:
vendor-yamalı runtime paketlerini doğrulayıp aynı digest'i yeniden taramak veya
aynı Zeek9.0.1'i başka uygun runtime tabanında ABI/plugin/PCAP/lineage/izolasyon
regresyonlarıyla kanıtlamak. Bu alternatif henüz uygulanmadı. Zorunlu
kütüphaneler/paket DB'si gizlenmedi; risk istisnası eklenmedi.

API/PG imajları yeniden build edilmeden mevcut digest/SBOM'ları korundu;
envanterleri değişmedi, yeniden scan ve API gerçek mTLS PASS. PG17.6→17.12
mantıksal klon ve eski17.6 digest'ine mantıksal rollback PASS: 40 tablo,
6 rol/üyelik/grantor/parola hash'i, extension, public relation owner/ACL ve0011
eşit. Kaynak önce/sonra ve önceki snapshot aynı: **24 gözlem/2 analiz/27 audit**.
Fiziksel tam-cluster/volume rollback ve açık canlı upgrade yetkisi yoktur;
development instance ve volume değiştirilmedi.

Credential rotation OPEN; son bilinen-değer taraması 995 dosya/1171 Git blob/
123 özel log-XML üzerinde 0 eşleşme; bilinmeyen sırlar için tam garanti yoktur.
Geniş final regresyon kritik kapılar geçmediğinden yapılmadı. Acceptance commit,
push, deploy, Phase5D, public ingestion veya live capture yok. Git main/HEAD
79cc26c aynı; **35 modified /68 untracked** (yeni continuation2 JSON +1).

Decision remains **PHASE 5C STILL BLOCKED / production NO-GO**.

## Changes

Five database-backed visualization tests lacked the `integration` marker.
They were incorrectly selected by the unit-only command, then failed during
scratch-database creation with InsufficientPrivilegeError. Each now has the
marker; the five pure address-classification cases remain unit tests. Database
permissions were not broadened. Full integration results are not claimed.

`deploy/production-example/Dockerfile.zeek-offline` is a separate candidate,
not a replacement for the existing CI/runtime recipe. It builds the same
Zeek 9.0.1 release with optional JavaScript disabled, without installing Node
in the runtime. Source SHA-256 is pinned to the upstream release API digest
`fbee2eb5ee6ebd64ef0db830fbb9fa1d702d58807643c719e8338a59329197f2`.
This changes the compiled feature set: compatibility, plugin ABI and scanner
acceptance must be verified before promotion. No scan exemptions were added.

Sources: [upstream release metadata](https://api.github.com/repos/zeek/zeek/releases/tags/v9.0.1),
[official JavaScript documentation](https://docs.zeek.org/en/master/tutorial/scripting/javascript.html),
[official source build instructions](https://docs.zeek.org/en/current/building-from-source.html).

## Checks

- Ruff: full check and formatting passed before the marker fix; focused check passed afterward.
- Mypy: 166 source files passed.
- Reporting/database protection tests: 16 passed.
- Initial unit selection: 426 passed, 1 skipped, 269 deselected, 5 setup errors.
- Corrected unit selection: **426 passed, 1 skipped, 274 deselected**.
- Existing tracked diff whitespace check passed.

Private logs are under `data/phase5cr/20261119/resume-unit-tests*.log`.
Initial failure output was redacted using the existing known-secret reporter.

## Pending candidate evidence

The initial build encountered Debian index download timeouts and was stopped.
The retry requires `apt-get update --error-on=any`, with bounded index retries.
Build retry log: `data/phase5cr/20261119/zeek-offline-candidate-build-recheck.log`.
At this report's creation, dependency installation was still running; there is
**no successful candidate image, PCAP regression or vulnerability scan evidence**.
Do not promote the candidate or infer that removal of Node alone clears all
HIGH/CRITICAL findings. After build, verify ldd/plugins, run the unchanged real
engine suite against an isolated test database, and scan the final image digest.

Development PostgreSQL upgrade and credential rotation remain open as recorded
in the remediation report. No push, deployment or acceptance commit was made.

## Devam oturumu — doğrulanan güncel sonuçlar (19 Kasım 2026)

**PHASE 5C BLOCKED / production NO-GO.** Üstteki bölüm önceki oturumun
tarihsel kaydıdır. Bu oturum önce Git durumunu, Docker konteynerlerini,
çalışan build süreçlerini ve Phase 5C güvenlik raporlarını okudu.
Aktif Node-free Zeek derlemesi yeniden başlatılmadı. Son gözlemde C++ derlemesi
%47 düzeyinde ilerliyordu; Buildx durumu Running ve docker PID 20004 aktifti.
Bu aday henüz tamamlanmış, taranmış veya kabul edilmiş değildir; digest yoktur.
Kaynak indirme ve SHA-256 doğrulama adımları geçildi, derleme başladı.

### İmaj taramaları ve değişiklikler

Trivy 0.69.3 aynı pinned digest ve mevcut sabit 19 Kasım 07:06:49 UTC
veritabanıyla, ağsız scanner konteynerinde yeniden çalıştırıldı. SBOM'lar tam
paket envanterinden CycloneDX olarak üretildi. HIGH/CRITICAL kapısı tam JSON
üzerinde `trivy convert --exit-code 1 --severity HIGH,CRITICAL` ile ayrıca
çalıştırıldı; iki yamalı adayda exit=0. Suppression/VEX/ignore-unfixed veya
severity değişikliği yoktur. Bu sonuçlar belirtilen DB snapshot'ına aittir.

| İmaj | CRITICAL | HIGH | MEDIUM | LOW | UNKNOWN |
|---|---:|---:|---:|---:|---:|
| Orijinal Zeek 9.0.1 (önceki aynı snapshot kanıtı) | 8 | 223 | 274 | 172 | 49 |
| Mevcut minimal Node'lu Zeek (önceki kanıt) | 5 | 150 | 169 | 98 | 10 |
| Node-free Zeek adayı | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi |
| API yeniden tarama, yama öncesi | 0 | 0 | 16 | 1 | 0 |
| API yamalı aday | **0** | **0** | **0** | **0** | **0** |
| PostgreSQL 17.12 yeniden tarama, yama öncesi | 0 | 0 | 10 | 0 | 0 |
| PostgreSQL 17.12 yamalı aday | **0** | **0** | **0** | **0** | **0** |

Sayılar paket/advisory eşleşmeleridir. Orijinal Zeek'in ayrı CVE kimliği sayısı
CRITICAL/HIGH için 8/109, mevcut minimal Zeek'inki 5/64'tür. Yeni adayın
sonucu yokken bu sayıların azaldığı iddia edilmez.

Alpine paket deposu `libssl3/libcrypto3 3.5.9-r1` ve `zlib 1.4-r0`
yamalarının mevcut olduğunu doğruladı. API tarifine bu sürümler eklendi;
uygulama virtualenv'inin kullanmadığı base pip çalışma imajından normal pip
uninstall işlemiyle çıkarıldı. Paket veritabanı veya bulgular gizlenmedi.
PostgreSQL tarifine aynı OpenSSL revision yamaları eklendi. Python uv.lock,
PostgreSQL major, non-root kullanıcılar ve izolasyon politikası korundu.

OpenSSL yaması CVE-2026-107496, CVE-2026-88822, CVE-2026-88823,
CVE-2026-95691 ve CVE-2026-95692'nin iki paket üzerindeki 10 MEDIUM eşleşmesini
kaldırdı. API'de ayrıca zlib CVE-2026-4738 ve çıkarılan pip üzerindeki
CVE-2025-8869, CVE-2026-13346, CVE-2026-3219, CVE-2026-6357,
CVE-2026-8643 ve CVE-2026-1703 artık bulunmuyor.

| İmaj etiketi | OCI index digest |
|---|---|
| `agnobet-api:resume-candidate` | `sha256:c3cccf078e81809bcdfc927b5826c50844db1d446df3336e73ab46e6ea380358` |
| `agnobet-postgres:resume-candidate` | `sha256:b8536c4f3a0d2a4cb9342c99fdcc826b38d7ef3d17a8d3fc12fe3d2a710ae076` |
| `zeek/zeek:9.0.1` | `sha256:524cb0ce29f26a6a954fb9c357a8f92b95812476d8240f0ece26617ace249dd0` |
| `agnobet-zeek:9.0.1-runtime` (Node'lu) | `sha256:c3225841616bf2f6764c1b7fdeccf8cd639dcf133a3b88308d3c9580502317de` |

[Makine raporu](phase-5cr-continuation-images.json) tam eşleşme listelerini,
ayrı scanner artifact ID'lerini, rapor ve SBOM SHA-256 değerlerini içerir.
Önceki etiketler/digest'ler korunur; yeni API/PG adayları ayrı etiketlerdedir.
CI bu kaynak tariflerini mevcut etiket konvansiyonuyla build etmeye devam eder.
Zeek adayı güvenli/uyumlu olduğu kanıtlanmadığından CI veya ingest varsayılanına
entegre edilmedi.

### Hedefli doğrulamalar

- Motor adaptörü ve normalizasyon: **42 passed**.
- Orijinal Zeek üzerinde gerçek fixture PCAP: SHA-256
  `4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c`;
  conn=6, dns=2, files=1, http=1, packet_filter=1, ssh=1, ssl=1 JSON kayıtları;
  **11 normalize olay, 0 rejection**. Bu sonuç yeni adaya atfedilmez.
- Aynı gerçek konteynerin inspect kaydı: UID65534, network none, read-only root,
  cap-drop ALL, no-new-privileges, pids=256, CPU/RAM limitleri; input/config RO,
  output RW olmak üzere tam üç bind mount. **PASS**.
- Yamalı API: UID10001, sıfır effective capability, read-only root, native
  asyncpg/argon2/uvloop/cryptography importları; gerçek mTLS geçerli/eksik/rogue
  sertifika sonuçları **accepted/rejected/rejected — PASS**.
- Yamalı PG: ayrı network-none/read-only/capsiz UID70 tmpfs konteynerinde
  **17.12 startup PASS**. Yeni sentetik tabloya 120000 karakter yazıldı;
  `pg_dump -Fc -Z 6` ve ayrı scratch DB'ye `pg_restore --exit-on-error` PASS;
  sonuç `1|120000|743fbd4ec9f2673788931cb524244a4d`.
  Bu oturumun iki geçici PG konteyneri durdurulup kaldırıldı.

Özel kanıtlar: `data/phase5cr/20261119/resume-*-patched.{json,cdx.json}`,
`resume-patched-gates.json`, `resume-api-smoke.log`, `resume-postgres-smoke.json`,
`offline-verification/result-original.json` ve build logları.
Zeek adayı bitmediğinden geniş yeni regresyon veya tam ingestion/DB pipeline
kabulü çalıştırılmadı. Önceki 426 passed/1 skipped sonucu tarihsel olarak kalır.

### Kalan engeller ve Git

Node-free derleme tamamlanınca version/ldd/plugin envanteri, final digest,
SBOM/tarama ve aynı gerçek PCAP/normalizasyon/izolasyon kontrolleri gerekir.
Mevcut Zeek'te Node dışındaki Kerberos, libpcap ve sistem paketi HIGH
bulguları da vardır; yalnız JavaScript'i kaldırmak güvenlik kabulü değildir.
Mevcut dört açık CRITICAL, CVE-2026-109383, CVE-2026-109829,
CVE-2026-13697 ve CVE-2026-1525'tir. CVE-2026-84961 için önceki NOT AFFECTED
kanıtı korunsa da ham scanner kapısından düşürülmedi.

Development PostgreSQL 17.6'nın önceki **3 CRITICAL/57 HIGH** kaydı açıktır;
bu oturum yeniden taranmadı veya değiştirilmedi. Credential rotation ve
PKI/KMS/TLS/immutable audit/off-host DR/monitoring/kapasite önkoşulları açıktır.
Public ingestion, live capture, production deployment kapalı kalır.

Branch `main`, HEAD `79cc26c4262885b2e0171070c6e83d14624bcea8` değişmedi.
Git status: **35 modified tracked giriş, 67 untracked giriş** (untracked
dizinler tek giriş sayılır). Önceki commit edilmemiş çalışma korundu.
Bu oturum kaynak değişiklikleri iki API/PG Dockerfile yaması ve raporlardır.
Reset/clean, development DB değişikliği, ilgisiz konteyner müdahalesi,
commit/push/deploy veya Phase 5D başlangıcı yapılmadı.

## Continuation 2 — 19 Kasım 2026

**Phase 5C BLOCKED / production NO-GO.** Başlangıçtaki 35 modified ve
67 untracked giriş korundu. Git, Docker ve build süreçleri ilk işlemde
incelendi. Node-free Zeek'in aktif docker/buildx PID20004/20368 süreçleri
korundu; yeni build başlatılmadı. Kaynak hash kontrolü geçmiş olan C++
derlemesi son gözlemde %78 seviyesinde çalışıyordu. Bitmiş imaj/digest,
SBOM veya scan/uyumluluk başarısı henüz yoktur.

### Yeni taramalar, pinleme ve testler

API ve PostgreSQL yamalı adayları yeniden build edilmedi; önceki OCI index
digest'leriyle çalıştırılıp tarandı. API/mTLS tekrar PASS: geçerli/eksik/rogue
sertifikalar accepted/rejected/rejected; UID10001, effective capability=0,
read-only root ve native modüller çalışır. API ve PG'nin paket ad/sürüm
envanterleri önceki SBOM/tarama envanteriyle eşit.

Base digest, Python uv.lock, uv sürümü ve doğrudan OS düzeltme sürümleri pinned.
Ancak APT/APK transitif depoları ve build timestamp'leri hermetik snapshot'a
alınmadı. Temiz, bit düzeyinde tekrarlanabilir build testi yapılmadı; böyle bir
başarı iddia edilmez. Çalıştırılan doğrulamanın sabit referansı imaj digest'idir.
Dockerfile/uv.lock SHA-256'ları özel `continuation2/recipe-hashes.json` içindedir.

Trivy **0.69.3**, scanner digest
`sha256:bcc376de8d77cfe086a917230e818dc9f8528e3c852f7b1aff648949b6258d1c`,
DB Version2/UpdatedAt **2026-11-19 07:06:49 UTC** ve skip-db-update korundu.
Tam paket JSON ve CycloneDX SBOM üretildi. Tam JSON üzerinde aynı
HIGH/CRITICAL `convert --exit-code 1` kapıları çalıştı. Suppression yoktur.

| Yeni tarama | CRITICAL | HIGH | MEDIUM | LOW | UNKNOWN | Gate exit |
|---|---:|---:|---:|---:|---:|---:|
| API yamalı aday | 0 | 0 | 0 | 0 | 0 | 0 |
| PG17.12 yamalı aday | 0 | 0 | 0 | 0 | 0 | 0 |
| Development PG17.6 | 3 | 57 | 65 | 54 | 1 | 1 |
| Mevcut Node'lu Zeek | 5 | 150 | 169 | 98 | 10 | 1 |
| Node-free Zeek | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi | ölçülmedi | çalışmadı |

Sayılar paket/advisory eşleşmesidir. Önceki orijinal Zeek snapshot'ı
8 CRITICAL/223 HIGH/274 MEDIUM/172 LOW/49 UNKNOWN olarak korunur.

| İmaj | Doğrulanan OCI index digest |
|---|---|
| API yamalı | `sha256:c3cccf078e81809bcdfc927b5826c50844db1d446df3336e73ab46e6ea380358` |
| PG17.12 yamalı | `sha256:b8536c4f3a0d2a4cb9342c99fdcc826b38d7ef3d17a8d3fc12fe3d2a710ae076` |
| Development PG17.6 | `sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94` |
| Mevcut Node'lu Zeek | `sha256:c3225841616bf2f6764c1b7fdeccf8cd639dcf133a3b88308d3c9580502317de` |

[Tam kalan HIGH/CRITICAL CVE kayıtları, SBOM/rapor hash'leri ve veri kanıtı](phase-5cr-continuation2.json).
Development CRITICAL eşleşmeleri: CVE-2026-31789, libcrypto3 ve libssl3 üzerinde
iki kayıt; CVE-2025-68121, Go stdlib üzerinde bir kayıt. Önceki Node'lu Zeek
CRITICAL listesi değişmedi. Bu riskler güvenlik kapısından çıkarılmadı.

- Hedefli adaptör/normalizasyon/raporlama/DB-koruma testleri: **58 passed**.
  JUnit: `data/phase5cr/continuation2/targeted.xml`.
- Redis pinned digest ile ayrı network-none/read-only/UID999/capsiz tmpfs
  konteynerinde PING ve gerçek XADD/XRANGE/XLEN roundtrip **PASS**; development
  Redis'e yazılmadı. Bu üretim Redis TLS/ACL kabulü değildir.
- `test_sensor_connection.py -m 'not integration'`: 23 deselected, test yok.
  Bu çağrı başarı kanıtı sayılmadı; gerçek TLS kanıtı API mTLS smoke testidir.
- Referans orijinal Zeek fixture çıktısının 11 olayında raw-line SHA-256,
  source engine/version/PCAP bağı, uid ve olay zamanı **11/11 doğrulandı**.
  `continuation2/lineage-original.json`. Yeni aday karşılaştırması yapılmadı.
  Zeek uid'leri koşular arası değişebildiği için raw log hash'lerinin koşular
  arasında aynı olması beklenmez; her kayıt kendi gerçek kaynak satırına
  doğrulanır, PCAP hash'i ve olay semantiği/zamanları ayrıca karşılaştırılır.

### Development 17.6 → 17.12 klon provası ve rollback sınırı

Kaynak server_version doğrudan **17.6** olarak okundu; hedef **17.12**, major17.
[PostgreSQL belgesi](https://www.postgresql.org/docs/17/upgrading.html)
aynı major minor sürümlerinin storage format uyumunu açıklar. Bu genel uyum,
belirli deployment'ın tam rol/backup/rollback provası yerine geçmez.

Development yalnız read-only snapshot, metadata sorguları ve pg_dump/roles-only
okumasıyla incelendi. Yeni özel ACL'li dizinlerde full custom dump ve hassas
role backup tutuldu; parola veya hash değerleri terminale/Git'e yazılmadı.
Denemeler ayrı ağsız/tmpfs/UID70/capsiz klonlarda yapıldı ve kaldırıldı.

Doğrulanan kısmi sonuç: **40/40 tablo hash'i**, **6 rolün özellikleri ve parola
hash'leri**, rol üyeleri/admin/inherit/set seçenekleri, plpgsql1.0 extension,
nesne sahiplikleri/ACL'ler aynı; revision **0011**, invalid FK **0**.
Kaynak önce/sonra ve önceki development-after snapshot'ı birebir aynı:
**24 gözlem / 2 analiz / 27 audit**. Yeni migration, canlı role/grant/parola
değişikliği veya volume değişimi yapılmadı.

İlk full-role restore `GRANTED BY agnobet` replay'inde, grantor'un
agnobet_owner_v1 üzerinde ADMIN seçeneği eksikliğiyle durdu. Yalnız klonda
geçici superuser ve SET ROLE denemeleri aynı hatayı verdi; başarısız kanıtlar
silinmedi. GRANTED BY çıkarılarak klon yöneticisi grantor yapıldığında yukarıdaki
veri/rol özellikleri eşleşti, ancak **özgün grantor korunmadı**. Sonuç bu nedenle
`DATA_OWNER_ACL_PASS_ROLE_GRANTOR_BLOCKED`, tam restore PASS değildir.
`data/phase5cr/continuation2-verified/clone-result.json` bu kısmi kanıttır.

**Sonraki düzeltme ve sonuç:** Kaynak bootstrap yöneticisi `agnobet` iken
klon `agnobet_clone_admin` ile initialize edilmişti. Yeni ağsız/tmpfs klon
kaynakla aynı bootstrap rolüyle initialize edildi; role dump'ından yalnız zaten
var olan başlangıç rolünün CREATE satırı çıkarıldı. Özgün GRANTED BY, rol
özellikleri ve parola hash'leri değiştirilmeden restore edildi. Son kontrol
**PASS**: 40 tablo, 6 rol, parola hash'leri, rol üyeleri/seçenekleri ve **özgün
grantor**, extension, public tablo/sequence/view sahiplik ve ACL kayıtları,
0011 ve FK eşit. Kaynak önce/sonra eşit. Nihai kanıt
`data/phase5cr/continuation2-bootstrap/clone-result.json`; başarısız ve kısmi
provalar korunur. Böylece logical restore grantor engeli kapandı; fiziksel
tam-cluster rollback ve canlı geçiş yetkisi henüz sağlanmadı.

Ek mantıksal rollback provası eski pinned17.6 imajıyla ağsız/UID70/tmpfs
klonda **PASS**: 40 tablo hash'i, 6 rol/üyelik/grantor/parola hash'leri,
extension, public relation owner/ACL,0011 ve FK eşit. Kanıt
`data/phase5cr/continuation2-rollback/clone-result.json`. Bu, kaynak backup'ın
eski imajda restore edilebilirliğini kanıtlar; yerinde fiziksel volume rollback
ve bütün cluster/site kaybı provası yapılmış sayılmaz.

Canlı geçiş/rollback için henüz uygulanmamış plan:

1. Açık kullanıcı yetkisinden sonra ayrı bakım penceresi ve istemci durdurma
   planı hazırlanmalı; eski image digest/config ve orijinal volume korunmalı.
2. Rol grantor kimliklerini koruyan tam-cluster fiziksel backup/snapshot yöntemi
   seçilip ayrı kopyada kanıtlanmalı. Çalışan data dizininin sıradan dosya
   kopyası tutarlı backup sayılmaz; PostgreSQL'in
   [tam-cluster backup koşulları](https://www.postgresql.org/docs/17/backup-file.html)
   uygulanmalı. Bu oturum live checkpoint/stop/basebackup/snapshot yapmadı.
3. Yeni kopyada UID/extension/ACL, bütün DB'ler, 0011 ve tablo/audit hash'leri
   kontrol edilmeli. Kaynak backup'ın ayrı kopyası eski pinned17.6 ile
   kaldırılarak rollback gerçekten doğrulanmalı; tek kopya üzerine yazılmamalı.
4. Ancak başarılı prova ve açık kullanıcı yetkisiyle kontrollü minor geçiş
   değerlendirilmeli. Bu oturumda canlı upgrade için onay istenmedi/uygulanmadı.

### Credential redaksiyonu ve rotation

Etkilenen sır **PostgreSQL operator rolü agnobet'in bağlantı credential'ı**.
Değeri çıktı verilmeden `state().operator_url` kaynak eşlemesiyle belirlendi.
Bilinen 11 değerin UTF-8 ve UTF-16 LE/BE taraması: **994 çalışma dosyası**,
reachable/reflog **1171 blob**, **109 özel log/XML**, eşleşme **0**.
Bu sonuç bilinmeyen veya unreachable/pruned tarihsel sırlar için tam garanti
değildir. Korumalı backup/env/role dump'ları kasıtlı hassas kaynaklardır;
teslimat ağacına dahil edilmez. `continuation2/secret-review.json` kanıttır.

Rotation **OPEN**. Önceki remediation raporundaki altı adımlı plan geçerlidir:
aynı rolü kullanan secret-file/env/operator/lab kaynaklarını değer göstermeden
envanterle; ayrı yönetici bağlantısı ve doğrulanmış backup hazır tut; yeni sırrı
ACL'li kaynağa üret; yetkili bakımda rol credential'ını ve bağlı config'leri
atomik değiştir; yeni bağlantı/readiness ve eski credential negatif probunu
değer yazmadan doğrula; havuzları ve eski oturumları yönetip artifact/history
taramasını tekrarla. Bu oturum hiçbir çalışan credential'ı iptal etmedi.

### Kabul ve Git

Zeek build/tarama, live PG riski ve fiziksel rollback, rotation ve üretim
PKI/KMS/TLS/immutable audit/off-host DR/monitoring/kapasite engelleri açık.
Kritik kapılar geçmediği için geniş final regresyon ve kabul commit'i yok.
No push/deploy/Phase5D; public ingestion/live capture kapalı.
HEAD `79cc26c4262885b2e0171070c6e83d14624bcea8`, branch main aynı.
Status **35 modified / 68 untracked giriş**: yeni public continuation2 kanıtı
bir untracked giriş ekledi; önceki 67 giriş silinmedi. Bu oturum yalnız istenen
dört raporu güncelledi ve yeni kanıt üretti; kaynak recipe'ler değiştirilmedi.
