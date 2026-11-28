# Phase 5C-R — Güvenlik iyileştirme ve kabul incelemesi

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


## Continuation 2 — nihai Zeek sonucu

Node-free9.0.1 build yeniden başlatılmadan tamamlandı. OCI index
`sha256:26778a6c0f8d036597f65d9519ae75a06463ed2330aa59f804c437eed44448b0`.
Trivy0.69.3/aynı DB snapshot: **0 CRITICAL/104 HIGH/121 MEDIUM/86 LOW/10 UNKNOWN**,
gate exit=1. HIGH kayıtları 27 ayrı CVE; tam CVE/paket/sürüm/SBOM hash'leri
[nihai kanıtta](phase-5cr-continuation2.json). Node/JavaScript yok, version/ldd,
gerçek PCAP/JSON/11 olay, attribute/semantik/zaman/source hash ve izolasyon PASS.
İlk sıralı karşılaştırma farklı log sırası nedeniyle FAIL; olay çokluk kümesi
ve bütün karşılaştırılan alanlar eşit. Aday güvenlik kapısını geçmediği için
CI/ingest varsayılanına entegre edilmedi. Build hatası yok; kalan sorun
Debian Kerberos/util-linux/libpcap/SQLite ve diğer HIGH paketleridir.
Vendor-yamalı paket veya alternatif uygun runtime tabanı tam regresyonla
kanıtlanmadan kapanış yok; suppression uygulanmaz. Son hedefli test **58 passed**.
API/PG0-bulgu adayları ve mantıksal klon/rollback sonuçları korunur.
**Phase5C BLOCKED / production NO-GO; commit/push/deploy yok.**

## Continuation 2 — 19 Kasım 2026 güncellemesi

**BLOCKED / production NO-GO** sürer. Önceki kayıtlar aşağıda korunur.
[Yeni digest, paket/CVE listeleri, SBOM hash'leri ve klon veri kanıtı](phase-5cr-continuation2.json),
[ayrıntılı devam kaydı](phase-5cr-resume.md).

API `sha256:c3cccf078e81809bcdfc927b5826c50844db1d446df3336e73ab46e6ea380358`
ve PG17.12 `sha256:b8536c4f3a0d2a4cb9342c99fdcc826b38d7ef3d17a8d3fc12fe3d2a710ae076`
yeniden build edilmeden digest üzerinden tarandı: ikisinde bütün severity'lerde
0 bulgu. Trivy 0.69.3, pinned scanner `bcc376de…6258d1c`, aynı DB snapshot
2026-11-19 07:06:49 UTC. HIGH/CRITICAL convert kapıları exit=0; paket envanteri
önceki yamalı adaylarla eşit. Base ve doğrudan düzeltme sürümleri pinned;
transitif OS depoları/build timestamp'leri hermetik olmadığından bit düzeyinde
temiz yeniden build tekrarlanabilirliği kanıtlanmış değildir.

Development'ın gerçek image index'i
`sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`,
server_version 17.6. Yeni tarama 3 CRITICAL/57 HIGH/65 MEDIUM/54 LOW/1 UNKNOWN.
CRITICAL kayıtları CVE-2026-31789 (libcrypto3 ve libssl3, iki eşleşme) ve
CVE-2025-68121 (gosu içindeki Go stdlib). Yerinde upgrade yapılmadı.

Yamalı 17.12 ile ağsız/tmpfs klonda 40/40 tablo hash'i, 6 rolün özellikleri ve
parola hash'leri, üyelik/seçenekler, extension'lar ve nesne sahiplik/ACL'leri
eşit; migration0011/FK korunur. İlk GRANTED BY agnobet replay'i farklı bootstrap
yöneticisi nedeniyle ADMIN-option kontrolünde başarısız oldu. Kaynakla aynı
bootstrap yöneticisini kullanan son klonda özgün grantor dahil tam rol restore
başarılı; önceki başarısız kanıtlar korunur. Fiziksel rollback provası ve açık
kullanıcı yetkisi olmadan development yükseltmesi yapılmaz. Kaynak önce/sonra
eşit, bütün geçici klonlar kaldırıldı; canlı instance ve volume değişmedi.
Eski pinned17.6 ile ayrı klonda aynı veri/rol/grantor/ACL/0011 logical restore
rollback provası da PASS; fiziksel volume rollback kapsamı henüz doğrulanmadı.

Yeni hedefli testler 58 passed; API gerçek mTLS accepted/rejected/rejected ve
Redis ağsız sentetik Streams roundtrip PASS. Git/rapor sır taraması 995 dosya,
1171 Git blob ve 109 özel log/XML üzerinde bilinen değer eşleşmesi bulmadı.
Etkilenen credential PostgreSQL operator rolü agnobet; değeri yazılmadı,
rotation uygulanmadı ve OPEN. Bilinmeyen tarihsel sırlar için tam garanti yok.

Node-free Zeek build'i bu oturumda yeniden başlatılmadı; çalışırken kabul,
digest veya scan sonucu verilmez. Node'lu mevcut Zeek'in yeni taraması
5 CRITICAL/150 HIGH/169 MEDIUM/98 LOW/10 UNKNOWN, gate exit=1. Tam kalan
HIGH/CRITICAL listesi yeni makine raporunda. Kabul commit'i, push/deploy,
Phase 5D, public ingestion ve live capture yoktur.

19 Kasım 2026. **PHASE 5C STILL BLOCKED — production NO-GO.**
Kullanıcı kabulü verilmez; Phase 5D, push ve deploy kapsam dışıdır.

## Başlangıç ve koruma

Branch `main`, HEAD `79cc26c4262885b2e0171070c6e83d14624bcea8`.
Başlangıçta 28 tracked dosyada 309 ekleme/39 çıkarma ve yeni Phase 5C
dosyaları vardı. Önceki teknik rapordaki “başlangıç temizdi” ifadesi 5C'nin
başlangıcını anlatır; bu remediation turunun başlangıcı temiz değildir.
`git status`, `git diff`, `git diff --stat` incelendi. 159 değişmiş/yeni
dosyanın özel kopyası, SHA-256 manifest'i, diff ve status kaydı
Git dışındaki `data/phase5cr/20261119/` altında mevcut SID/SYSTEM ACL ile korundu.
Önceki raporlar, özel kanıtlar, DB/Redis volume'leri ve PCAP'ler korunur.
Reset/clean/restore, development migration veya volume değişimi yapılmadı.

Development PostgreSQL başlangıçta `unhealthy` idi. Container logları host
başlangıcından sonraki crash recovery/fsync işlemini gösterdi. Servis yeniden
başlatılmadı; kendiliğinden healthy olduktan sonra salt okunur REPEATABLE READ
snapshot alındı: **40 tablo, 24 gözlem, 2 analiz, 27 audit**. Önceki 5C
`after` snapshot'ındaki bütün tablo içerik hash'leriyle birebir aynı.

## Politika ve kapsam

Mevcut `.github/workflows/ci.yml`: Trivy **HIGH/CRITICAL** için exit=1;
`pnpm audit --audit-level moderate`; kilitli Python bağımlılıkları pip-audit.
Ignore-unfixed/VEX/ignore istisnası eklenmez; MITIGATED, FIXED sayılmaz.
Tarayıcı çalışmasıyla güvenlik kapısının PASS olması ayrı değerlendirilir.
Mevcut engine'ler network-none/readonly/non-root/cap-drop ALL çalışır.
Production örneği profille kapalıdır, host portu yayımlamaz. Frontend hostta
çalışır; projede frontend runtime container tanımlı değildir. Diğer projelerin
Docker image'leri AğNöbet envanterine veya test kapsamına dahil edilmez.

## Kaynak doğrulaması

[Zeek yayın sayfası](https://zeek.org/get-zeek/) 9.0.1'i güncel LTS olarak
bildirir. [Resmî kurulum belgesi](https://docs.zeek.org/en/lts/install.html)
`zeek/zeek` kaynağını doğrular. Bu tur Zeek major/schema yükseltmesi yapmaz.
Runtime `ldd` kanıtında `libnode.so.115` doğrudan bağımlıdır; Node paketlerini
zorla silmek veya binary bağımlılığını tarayıcıdan gizlemek kabul edilmez.

## Sır sızıntısı ve rotation prosedürü

S5C-07'de gerçek çalışan bağlantı credential'ının yerel pytest XML/private
log'a yazıldığı önceki kanıtla doğrulanmıştır. Redaksiyon gelecekteki yayılımı
sınırlar; mevcut credential'ı yenilemez. **Rotation gereklidir**. Çalışan
credential bu tur otomatik iptal/değiştirilmez. Etkilenen kapsam:
operator bağlantısı, aynı PostgreSQL rolünü kullanan development ve Phase 5B/5C
test/restore araçları, özel manifest ve yedek config kopyalarıdır. Ayrı runtime
ve Redis rollerinin aynı sırra sahip olduğu varsayılmaz; eşleşme değer
yazmadan yerelde kontrol edilmelidir. Dış paylaşım olduğuna dair kanıt yoktur.

Uygulanacak kontrollü işletim adımları:

1. Operatör, rol adını ve bu rolü kullanan config/secret-file kaynaklarını
   korumalı oturumda envanterler; URL veya parola terminal/issue/CI'ye yazılmaz.
2. Mevcut veri/hash snapshot'ı ve şifreli backup doğrulanır; bağımsız yönetici
   bağlantısı açık tutulur. Yeni yüksek entropili değer ayrı ACL'li secret
   dosyasına üretilir; shell argümanı, environment dump veya komut geçmişine
   konmaz. İlgili PostgreSQL statement/parameter logging ayarları incelenir.
3. Planlı kısa bakımda yalnız etkilenen istemciler durdurulur. Yetkili DBA,
   güvenilir secret aracı üzerinden ilgili rolün parolasını değiştirir; aynı
   major/aynı rol/grant korunur. PG volume veya DB yeniden oluşturulmaz.
4. `.env`/`.env.local` içindeki ilgili bağlantı kaynakları, mount secret'ları
   ve aktif özel lab manifest'leri yeni değere atomik geçirilir. Eski şifreli
   kanıt değiştirilmez; erişimi kısıtlı ve credential'ı geçersiz kalmış tutulur.
5. Yeni değerle bağlantı/least-privilege, API readiness, receipt/recovery ve
   migration read-only head kontrol edilir. Eski değerle yeni bağlantının
   reddedildiği, sırları yazmayan bir negatif probla doğrulanır. Havuzlar
   yeniden açılır; aktif eski oturumların kontrollü kapatılması değerlendirilir.
6. Bilinen eski/yeni değerler için çalışma ağacı/artifact taraması yeniden
   yapılır; yalnız durum ve dosya/nesne kimliği kaydedilir. İptal ve doğrulama
   zamanı audit edilir. Operatör uygulamadıkça rotation **OPEN** kalır.

## Açık üretim önkoşulları

Production **NO-GO**: gerçek PKI/CA ve cihaz keystore/CSR işletimi, KMS/escrow,
PG/Redis network TLS ve gerçek deployment rol/ACL doğrulaması, dış immutable
audit anchor, off-host şifreli backup, WAL/PITR, power-loss/HA, monitoring ve
alarm/on-call, RPO/RTO ve capacity/soak kanıtları yoktur. Bunlar image taraması
başarılı olsa da tamamlanmış sayılmaz. Genel uzak ingestion, canlı capture,
üretim ML, otomatik müdahale ve destructive retention kapalı kalır.

## Image envanteri ve önce/sonra

**Nihai karar: PHASE 5C STILL BLOCKED.** Sayılar paket/advisory eşleşmeleridir;
benzersiz CVE veya gerçek exploit sayısı değildir. Trivy 0.69.3 sabit digest
`bcc376de…6258d1c`, DB Version 2, UpdatedAt **2026-11-19 07:06:49 UTC**,
DownloadedAt **11:54:57 UTC**. Başlangıç ve son taramalar aynı snapshot ile
`--skip-db-update --scanners vuln --list-all-pkgs` kullanılarak yapıldı. Scanner
JSON başarıyla üretildi; HIGH/CRITICAL bulunan Zeek için güvenlik kapısı FAIL.
İgnore/VEX/ignore-unfixed yoktur. İkinci container scanner kullanılmadı; eski
Docker Scout auth başarısızlığı bu turun PASS kanıtı değildir.

| Image / runtime | OS (scanner) | Önce CRITICAL/HIGH | Son CRITICAL/HIGH | Son MEDIUM/LOW/UNKNOWN | Karar |
|---|---|---:|---:|---:|---|
| API / Python 3.12.16 | Alpine 3.24.4 | 0 / 47 | **0 / 0** | 16 / 1 / 0 | HIGH/CRITICAL PASS; alt seviyeler OPEN |
| PG production/CI adayı / 17.12 | Alpine 3.24.4 | 1 / 25 | **0 / 0** | 10 / 0 / 0 | PASS; development'a uygulanmadı |
| Zeek / 9.0.1 LTS | Debian 13.7 | 8 / 223 | **5 / 150** | 169 / 98 / 10 | FAIL; dört CRITICAL OPEN |
| Suricata / 8.0.8 | AlmaLinux 9.8; güncel vendor RPM'leri | 0 / 33 | **0 / 0** | 0 / 0 / 0 | PASS |
| Redis / 8.2.11 | Alpine 3.22.8 | 0 / 0 | **0 / 0** | 1 / 0 / 0 | PASS; image aynı |
| Development PG / 17.6 | Alpine 3.22.2 | 3 / 57 | **3 / 57** | 65 / 54 / 1 | OPEN; servis/volume değiştirilmedi |

Frontend, ingest worker, detector/correlator/intel/ML host workspace'inde çalışır;
ayrı frontend/worker runtime image'i mevcut değildir. Bunlar için uydurma
container taraması raporlanmadı. Frontend lock/audit/build testi ayrı yapıldı.
CI PostgreSQL servisi artık eski 17.6 image'ini kullanmak yerine aynı 17.12
non-root recipe'den ayrı tmpfs DB hazırlar. Redis CI referansı digest ile sabit.
CI hem örnek Compose image'lerini hem iki gerçek engine runtime'ını tarar;
test job'u da aynı engine recipe/etiketlerini build eder. GitHub koşusu yapılmadı.

### Nihai manifest digest'leri

| Yerel etiket | Immutable manifest/index digest |
|---|---|
| `agnobet-api:prepared` | `sha256:77d11c6dd18547ae98ee76dffde372a125462a76557434b5a8ce58f7afbe39e8` |
| `agnobet-postgres:17.12-runtime` | `sha256:2af5cbbecb295d35d83389153ac320c513a76aee7a6eab13f48fee90dd3adc30` |
| `agnobet-zeek:9.0.1-runtime` | `sha256:c3225841616bf2f6764c1b7fdeccf8cd639dcf133a3b88308d3c9580502317de` |
| `agnobet-suricata:8.0.8-runtime` | `sha256:35e50cebbb3c03f3d8120f6663936a6fb090d9d7f35c0432e3715ad4e927ef4e` |
| `redis:8.2-alpine` | `sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95` |

Başlangıç/base digest'leri, scanner artifact/config ID'leri, 84 API / 45 PG /
106 Zeek / 193 Suricata / 22 Redis package kaydı, bütün sürümler, CVSS,
fixed-version, vendor advisory ve hash'ler
[makine envanterinde](phase-5cr-image-findings.json). Direct Python/JS bağımlılık
beyanları `pyproject.toml`/`package.json`, transitif çözüm `uv.lock`/`pnpm-lock.yaml`
ve CycloneDX SBOM'lardadır. Ham JSON, CycloneDX ve build logları yalnız
SID/SYSTEM korumalı `data/phase5cr/20261119/` altında tutulur; kamuya açık
rapor yalnız secret içermeyen özet ve hash'leri taşır. Paket mevcudiyetiyle
fonksiyon seviyesinde erişilebilirlik aynı şey değildir; kanıtlanmayan yol OPEN.

### Uygulanan düzeltmeler

API build/runtime ayrımı ve non-root/read-only/capsiz profil korundu. Python
3.12 ailesi ve **uv.lock değişmedi**. Debian runtime Alpine digest'ine taşındı;
ilk adayda krb5-libs 1.22.2-r1 üzerinde 16 HIGH görüldü. Yalnız vendor fixed
1.22.3-r0 paketi güncellendi; son tarama 0/0, native testler PASS. Build araçları
runtime'a taşınmaz; `.dockerignore` env/data/kanıt/private key'leri build context'e
almaz. Runtime secret'lar API build'inde kullanılmadı.

PG major 17 korundu. 17.12 base içindeki Go/gosu helper yalnız upstream root
başlangıcında kullanılır; UID70 profile bu dalı çalıştırmaz. Helper dosyası
kaldırıldı, USER70 zorunlu oldu; **CVE-2025-68121** dahil 1 CRITICAL/25 HIGH
eşleşmesi yeniden taramada yok. Role/grant doğrulamaları gevşetilmedi; logical
restore `--no-owner/--no-acl` olduğu için production rol provisioning'i ayrıca
gereklidir. Kullanıcının çalışan development image'i veya volume'ü değişmedi.

Zeek aynı pinned upstream binary/scripts/plugins kaynağından minimal Debian
runtime'a multi-stage kopyalanır. Python/Git, zkg/zeekctl ve yardımcı build/test
binary'leri runtime'dan çıkarıldı; ldd ile gerekli kütüphaneler belirlendi.
node-undici, **libnode115'in zorunlu bağımlılığı**, libnode da Zeek'in doğrudan
bağlı kütüphanesidir. Paket DB'si veya dosyalar zorla gizlenmedi. Python-Git
CRITICAL'leri kaldırıldı; Node/undici riski aşağıda açık kalır. Conn/DNS/HTTP/TLS
log sayıları, NetworkEvent, deterministik PCAP/replay ve kaynak bütünlüğü gerçek
engine testlerinde aynı sözleşmeyle geçti. Adapter izinleri/network-none aynı.

Suricata'nın pinned 8.0.8 binary/config ABI'si korundu; signed vendor repository
RPM güncellemeleri dpdk/expat/util-linux/libxml2 ve ilgili paketleri yamaladı.
Önce 33 HIGH, sonra 0/0. Stock config UID998 erişimi ve canary alert/PCAP çıktısı
doğrulandı. Redis image'i aynı digest'te kaldı.

## Kalan CRITICAL ve sınıflandırma gerekçeleri

`node-undici` Debian paketi `7.3.0+dfsg1+~cs24.12.11-1`; gerçek package.json
**7.3.0**. Trivy bu dağıtım için FixedVersion vermez; upstream fix'in bulunması
Debian paketinin yamalanmış olduğu anlamına gelmez.

| CVE | Vendor 7.x affected / upstream fix | Durum ve kanıt |
|---|---|---|
| CVE-2026-109383 | >=7.0.0,<7.30.1 / 7.30.1 | OPEN; Agent TLS callback aktarımı, [vendor](https://github.com/nodejs/undici/security/advisories/GHSA-2m5v-pch6-74hx) |
| CVE-2026-109829 | >=7.0.0,<7.30.1 / 7.30.1 | OPEN; redirect/shared-cache origin bağı, [vendor](https://github.com/nodejs/undici/security/advisories/GHSA-4w7w-5xrc-9h26) |
| CVE-2026-13697 | >=7.0.0,<7.29.0 / 7.29.0 | OPEN; private cache directive işleme, [vendor](https://github.com/nodejs/undici/security/advisories/GHSA-4cwx-7wf7-3272) |
| CVE-2026-1525 | 7.0.0–7.24.0 öncesi / 7.24.0 | OPEN; duplicate Content-Length, [vendor](https://github.com/nodejs/undici/security/advisories/GHSA-2mjp-6q6p-2qxm) |
| CVE-2026-84961 | >=7.24.1,<7.29.1 / 7.29.1 | NOT AFFECTED; 7.3.0 aralık dışında, incelenen BalancedPool'da etkilenen JSON clone yok; [vendor](https://github.com/nodejs/undici/security/advisories/GHSA-w293-vg96-wgc3) |

Ham **5 CRITICAL** değeri düşürülmedi. Vendor GHSA severity'si ile scanner/NVD
CVSS seçimi farklıdır; original scanner severity ve her CVSS kaynağı JSON'da
korunur. Örneğin CVE-2026-84961 vendor 7.4, NVD 9.1; bu fark keyfî downgrade
yapmak için kullanılmadı. Dört diğer kayıt için offline engine'de etkilenen HTTP
client yolunun gerçekten çağrıldığı kanıtlanmadı; bu belirsizlik FIXED sayılmaz.
150 HIGH'ın tamamı aynı JSON'da ayrı paket/CVE olarak OPEN tutuldu.

Ledger image-group/package/CVE anahtarlarıyla, tüm severity'lerde **704 FIXED,
639 OPEN, 1 NOT AFFECTED** içerir; development PG ve ara API adayı da dahildir.
FIXED, paketin çıkarılması/vendor güncellemesi/yerine güvenli runtime bağımlılığı
konulması ve aynı DB ile final taramada yokluğudur. Bu bir exploit denemesi
değildir. MITIGATED kayıtlar FIXED toplamına eklenmedi; blanket waiver yoktur.

JavaScript MODERATE gate artık PASS. Minimatch 10.2.6 → 11.0.1 override yalnız
etkilenen typescript-eslint dalındadır; etkilenmeyen 3.1.5 yolları korunur.
Picomatch advisory'si [geri çekilmiştir](https://github.com/advisories/GHSA-fc5q-39xc-vjpf):
bu advisory kaydı için NOT AFFECTED, patch uygulanmış veya tüm glob kullanımı
güvenli sayılmaz. Python pip-audit 2.10.1, 66 kilitli pakette 0 bilinen açık.

### Somut kalan çözüm seçenekleri

1. Debian node-undici/libnode ve diğer HIGH kütüphaneleri için doğrulanmış vendor
   backport/package build sağla; upstream patch aralıklarını ve imzalı kaynağı
   doğrula; bütün final runtime'ı yeniden SBOM/scan/PCAP testinden geçir.
2. Alternatif olarak Zeek 9.0.1'i bakımı süren, yamalı minimal base üzerinde
   kaynak checksum/signature doğrulamasıyla yeniden derle. JS/Spicy/Node ABI ve
   feature değişimini sessizce yapma; gerekli protokoller ve PCAP corpus'u için
   compatibility kanıtı üret. Bu tur kaynak derlemesi veya JS özelliği kapatma
   doğrulanmadı; öneri uygulanmış düzeltme gibi sunulmaz.
3. Development PG 17.6 için ayrı restore kanıtından sonra kontrollü **aynı-major**
   upgrade planı uygula; mevcut servis/volume'e otomatik geçiş yok. Rootless UID,
   owner/migrator/runtime grants, backup ve rollback operatörce doğrulanmalı.
4. S5C-07 ve geniş eski env ACL maruziyeti için yukarıdaki credential rotation
   prosedürü uygulanıp eski credential ret probu kaydedilmeli.

## Gerçek test sonuçları

[Makine özeti](phase-5cr-test-results.json), [ilk seçili backend koşusu](phase-5cr-regression.xml),
[hedefli düzeltme tekrarı](phase-5cr-targeted.xml), [gerçek engines](phase-5cr-engines.xml).

| Kontrol | Nihai durum | Kanıt / sınır |
|---|---|---|
| API/PG/Zeek/Suricata build | PASS | Yeni yerel image'ler; runtime alias'ları taranan immutable digest'lerle eşit |
| API non-root/readonly/capsiz + native import + mTLS | PASS | Final image UID10001, CapEff=0; valid kabul, missing/rogue CA ret; OpenSSL 3.5.9 |
| API PG/Redis/live/ready | PASS | Internal test ağı, port yayımlamayan API, 0400 UID10001 secret volume; test profili, production rol onayı değildir |
| Fresh 0011 migration | PASS tekrar | İlk connection TimeoutError FAIL korundu; aynı timeout'la sonraki koşu PASS; kök neden kesin kanıtlanmadı |
| Seçili backend / authorization / receipt / TLS / recovery | 153 PASS nihai | İlk 151 PASS/2 FAIL; iki hedefli tekrar 2 PASS. Beklentiler/timeout gevşetilmedi |
| Gerçek Suricata/Zeek / PCAP / normalizasyon / persistence | 7 PASS | 173.60 s; engine sürümleri 8.0.8/9.0.1, event sayıları ve provenance korunur |
| Reporting/secret/owned DB tool guard | 16 PASS | UTF-16 failure XML/redaksiyon, wide credential/PEM, yanlış hedef/label/port/DB retleri dahil |
| Frontend unit | 555 benzersiz PASS | İlk 282 PASS, 15 worker startup error; yalnız çalışamayan 15 dosyada 273 PASS, maxWorkers=1; timeout/assertion aynı |
| Frontend typecheck/lint/production build | PASS | Yeni `.next-phase5c-5c2026111901`; eski `.next` korunur |
| Ruff format/lint + strict mypy | PASS değişen Python kapsamı | Helper/reporting/scanner/tests/config; eski tüm backend paketi tekrar çalıştırılmadı |
| Python / JS audit | PASS / PASS | Python 66 paket; JS MODERATE ve üstü sıfır; lockfile frozen |
| Compose config | PASS | Profil/secret path yapılandırması; production up/deploy yok |
| Container HIGH/CRITICAL gate | **FAIL** | Zeek 5/150; scanner erişimi başarılı olması gate PASS değildir |
| Yeni Playwright / cross-browser / görsel kabul | NOT TESTED | Bu tur UI runtime kaynağı değişmedi; eski 177 E2E sonucu yeni koşu sayılmaz |
| Yeni OS Redis/worker crash, power-loss/HA/PITR/soak | NOT TESTED | Redis image'i aynı; önceki bounded lab kanıtları korundu; dış üretim altyapısı yok |
| GitHub Actions | NOT TESTED uzak ortam | Workflow ve yerel image/config/test eşdeğerleri incelendi; push yok |

İlk encrypted-backup testi yeni PG URL'sine rağmen development container'ında
`pg_dump` çağıran sabit helper yüzünden FAIL idi. Helper şimdi alternate endpoint
için explicit `AGNOBET_PG_TOOLS_CONTAINER`, sahiplik label'ı, port ve test DB
adı doğrular; default port farklıysa development'a sessizce yönelmez. Yeni guard
testleri ve AES-GCM restore testi PASS. Diğer ilk failure populated downgrade
beklentisi yerine connection TimeoutError döndü; aynı test değiştirilmeden PASS.

Diğer korunan başarısız denemeler: ilk isolated restore genel RuntimeError ile
durdu; loglarda PG init devam ediyordu. Unix-socket readiness nihai sunucuyu
ayıramadığından TCP readiness kontrolüne geçildi; boş hedefte restore PASS.
İlk hatanın bütün stderr ayrıntıları korunmadığından kesin kök neden iddiası yok.
İlk API
smoke çıktı işaretindeki shell quoting hatası düzeltildi, dosya tabanlı final
prob PASS. İlk native HTTP probe startup bitmeden connection refused aldı;
sonraki live/ready ve DB/Redis probu PASS. İlk frontend build çıktı dizini regex
guard'ı tarafından reddedildi; izin verilen benzersiz dizin seçilerek PASS oldu.
Bu kayıtlar silinmedi veya ürün hatası olmamasına rağmen başarılı sayılmadı.

## Veri, audit ve dosya bütünlüğü

[Önce/sonra bütün tablo hash'leri](phase-5cr-data-integrity.json): **40/40 eşit**,
**24 gözlem / 2 analysis run / 27 audit** değişmedi; duplicate/veri kaybı yok.
Salt okunur snapshot ve checkpoint kullanıldı; migration `0011`, doğrulanmamış
foreign key 0. Audit SHA-256:
`a9bb44bcc22327d73f5db956648b2325cae9cf5063ab633cece964be97a2845b`.
Bu audit snapshot'ıdır; dış hash chain/WORM kanıtı uydurulmaz.
İki orijinal PCAP da kayıtlı
`4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c`
SHA-256 değerine eşit. Başlangıç referansından kullanıcı değişikliği bulunmadı.

Development custom-format dump'ı ayrı UID70 PostgreSQL 17.12 container/volume'e
restore edildi: 40 tablo hash'i birebir, audit/head/FK korunur. Ayrıca yeni
AuthKit sentetik DB'sinin AES-GCM arşiv/evidence restore'u ayrı DB'de PASS.
Kaynak development'ta reset/downgrade/destructive migration yapılmadı.
Restored logical backup owner/grant'leri restore etmedi; üretim rolleri için PASS
verilmez. Testlerin kendi yeni scratch DB lifecycle'ı development DB'den ayrıdır.

Başlangıçtaki **159 dosyanın hiçbiri kaybolmadı**; 148'i byte düzeyinde aynı,
11'i yalnız bu tur incelenen CI/deploy/doc/reporting/scanner değişiklikleridir.
Başlangıç Phase 5C uygulama/UI kodu korunur. `.env` ve `.env.local` içerikleri
ayrıca hash karşılaştırmasıyla aynı. Eski ACL/private kopyalar korumalı dizinde.
İlk ACL uygulamasında SID string'i kural oluşturamadı ve geçici boş DACL oluştu;
owner üzerinden icacls ile yalnız SID/SYSTEM kuralları geri kondu. Son okumalar,
Settings, DB/Redis sağlık ve veri hash doğrulamaları PASS; credential değişmedi.

## Rapor ve kaynak güvenliği

UTF-8/UTF-16 LE/BE bilinen credential taraması, UTF-16 BOM'lu rapor redaksiyonu
ve PEM marker taraması eklenmiştir. XML failure sayıları korunur; gerçek ilk
2 failure redakte XML'de hâlâ 2'dir. Reachable/reflog **1.171 Git blob** ve bu
turun **71 özel log/XML** dosyasında bilinen runtime secret eşleşmesi yoktur.
Son working-tree taraması [ayrı kanıtta](phase-5cr-secret-scan.json).
Bilinmeyen tarihsel parolalar veya unreachable/pruned Git nesneleri için
eksiksiz garanti verilmez. CI artifact upload/deploy yapılmadı; image build
context'ine env veya secret kaynağı konmadı. Özel DB dump/config/key/ham rapor
Git dışında kalır. Rotation tamamlanmadıkça S5C-07'nin işletim aksiyonu OPEN'dır.

## Kabul, Git ve sonraki adım

Başlangıç ve bitiş HEAD `79cc26c4262885b2e0171070c6e83d14624bcea8`, branch main.
Mevcut Phase 5C + remediation unstaged incelemeye bırakılır; **kabul commit'i
oluşturulmaz**. Push/deploy ve Phase 5D yok. Image güvenliği başarısızken kullanıcı
veya görsel kabul verilmedi. Graphify yalnız backup routing/reporting ilişkileri
değiştiği için AST-only güncellendi; semantik LLM/harici paylaşım yapılmadı.

Phase 5C kapanışı için Zeek gate'ini policy değiştirmeden geçir, development
PG'nin kalan riskini kontrollü aynı-major geçişle çöz ve credential rotation'ı
doğrula. Ardından ilgili final digest'lerde hedefli test/scan ve toplam diff
incelemesi yap; ancak kapılar PASS olduğunda istenen tek yerel kabul commit'ini
oluştur. Production PKI/KMS/anchor/off-host DR/monitoring/kapasite gereksinimleri
ayrıca kapanmadan production NO-GO sürer. Bunlar Phase 5D için kalan işletim
önkoşullarıdır; bu çalışma Phase 5D'yi başlatmaz.
