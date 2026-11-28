# Phase 5C-R4 — hedefli güvenlik sonuçları

**Development Acceptance BLOCKED / Production NO-GO. CREDENTIAL ROTATION PENDING.** Canlı credential, PostgreSQL container veya veri volume’ü değiştirilmedi. [Tam kanıt envanteri](phase-5cr-r4-results.json), [çalıştırılabilir rotation ve cutover runbook’u](phase-5cr-r4-operations.md).

## Credential olayı

`agnobet` LOGIN/SUPERUSER/CREATEROLE/CREATEDB/REPLICATION/BYPASSRLS yetkili development operator rolüdür; tüm cluster kapsamındadır. Eski pytest exposure’ındaki credential hâlen aktif config ile eşleşir. Özgün iki şifreli artifact yalnız bellekte doğrulandı. Aynı credential `.env`, Phase5B operator profili ve Phase5C aktif profilinde; etkin API runtime ayrı `agnobet_runtime_v1` rolündedir. Değer veya password verifier raporlanmadı. Rotation planı ACL korumalı staging’de hazır; authorization örneği **approved=false**. Bu tur yalnız prepare çalıştırıldı.

CLI’nin sentetik PostgreSQL’de uçtan uca provası PASS: gerçek yeni-parola kabul, eski-parola InvalidPasswordError ret, üç dosya publish, profil bağlantıları, iki sentinel kaydının korunması, beş secure audit aşaması, server log’unda secret yokluğu. Canlı uygulama HTTP/pool recovery testi değildir. Script canlı hedefte apply/verify edilmedi; servis restart/oturum sonlandırma yetkisi içermez.

## Kerberos düzeltmesinin kapsamı

MIT1.22.3, kalan27 CVE’nin **yalnız14** Kerberos CVE’sini kapsar. Dört paket: libkrb5-3/libk5crypto3/libkrb5support0/libgssapi-krb5-2. Önce1.21.3-5+deb13u1, ayrı adayda **1.22.3+agnobet1**. Bunlar yerel kaynak build paketleridir; Debian vendor backport’u değildir.

Kerberos14: CVE-2026-107364, CVE-2026-112315, CVE-2026-112316, CVE-2026-112317, CVE-2026-112318, CVE-2026-112319, CVE-2026-112320, CVE-2026-112321, CVE-2026-112322, CVE-2026-112323, CVE-2026-118380, CVE-2026-119079, CVE-2026-71199, CVE-2026-71200.

Diğer13, değiştirilmedi: CVE-2025-69720, CVE-2026-0799, CVE-2026-119373, CVE-2026-119374, CVE-2026-119379, CVE-2026-16742, CVE-2026-54369, CVE-2026-6554, CVE-2026-76642, CVE-2026-78408, CVE-2026-78409, CVE-2026-78410, CVE-2026-9538.

27 CVE source ailesine göre: krb5/MIT14 (56 HIGH eşleşmesi), util-linux4 (32), libpcap2 (2), SQLite3 (3), ncurses1 (3), systemd1 (2), acl1 (1), perl Archive::Tar1 (1). Binary paket → source advisory yayılımı gerçek fonksiyon erişilebilirliğiyle aynı şey değildir.

Zeek9.0.1 KRB.cc libkrb5 API’lerini doğrudan çağırır; keytab tanımlıysa krb5_server_decrypt_ticket_keytab yolu vardır. libgssapi ayrıca libzmq zincirindedir. Bu kütüphaneler körü körüne kaldırılamaz. Varsayılan keytab boş ve mevcut PCAP policy’si keytab ayarlamıyor; KDC/kadmind/GSS-RPC daemon yolu yok. Bu sınırlamalar blanket NOT AFFECTED değildir. Kullanılan fixture Kerberos ticket decrypt/CVE exploit testi içermiyor.

## Güvenilir paket/kaynak yolu

Resmî Debian HTTPS metadata ve DNS erişimi doğrulandı. main/security/updates/backports InRelease imzaları mevcut Debian archive keyring ile sqv doğrulamasını geçti. Paket indekslerinin SHA-256/size kontrolleri ve security by-hash/direct-xz karşılaştırması PASS. Tam signed offline repository’de APT update --error-on=any ve dependency planı PASS; paket imza/hash kontrolü kapatılmadı. İmzalı main/security hâlâ1.21.3-5+deb13u1; updates/backports’ta alternatif krb5 paketi bulunmadı. R3 HTTP timeout/404, HTTPS/by-hash/complete-index yolu ile aşıldı; bunun kesin tek ağ kök nedeni kanıtlandı denmez.

MIT release arşivi resmî kaynaktan alındı. sqv, MIT anahtarındaki eski SHA1 self-certification nedeniyle PGP doğrulamasını reddetti; bu politika gevşetilmedi. Alternatif güvenilir bütünlük yolu: [resmî Alpine aports sabit commit](https://github.com/alpinelinux/aports/blob/24f3be722639c1361bc59a3bbb23b21bab92e216/main/krb5/APKBUILD) içindeki SHA-512 arşivle birebir aynı. MIT PGP PASS iddiası yok. Signed Debian indekslerinden SHA-256 doğrulanmış build dependency’leri kullanıldı.

Multi-stage, ağsız build yalnız Kerberos’u derledi; Zeek C++ yeniden derlenmedi. Runtime’da dört eski paket dpkg ile gerçek1.22.3 dosyalarıyla değiştirildi; source/package version ve lisanslar görünür. KDC/build araçları runtime’a taşınmadı. İlk package-checksum yol hatası korunup düzeltildi; compile cache tekrar kullanıldı. Bu, başka tabanları deneyen rastgele image döngüsü değildir.

## Tarama kapıları — iki snapshot ayrı

Trivy **0.69.3**, aynı pinned scanner. Baseline DB UpdatedAt **2026-11-19 07:06:49 UTC**; yeni DB **2026-11-19 13:02:29 UTC**, ayrı cache. Her JSON’dan CycloneDX ve gerçek unchanged HIGH/CRITICAL convert gate üretildi.

| DB snapshot / image | Critical | High | Medium | Low | Unknown | Unique CVE all / H+C | Gate |
|---|---:|---:|---:|---:|---:|---:|---|
| baseline | 0 | 100 | 120 | 85 | 10 | 131 / 27 | FAIL / exit1 |
| candidate | 0 | 100 | 120 | 85 | 10 | 131 / 27 | FAIL / exit1 |
| fresh-baseline | 0 | 100 | 120 | 85 | 12 | 132 / 27 | FAIL / exit1 |
| fresh-candidate | 0 | 100 | 120 | 85 | 12 | 132 / 27 | FAIL / exit1 |

Sayılar paket/advisory eşleşmesi; Unique sütunu yalnız CVE-* kimlikleri, TEMP-* hariç. Yeni snapshot’ta UNKNOWN10→12 farkı candidate değişimi değildir: iki image’de de aynıdır. Adayda dört paketin yeni installed/source sürümü Trivy envanterinde görünür; Debian advisory modeli14 CVE’yi hâlâ bildirir. Kaynak patch’i scanner tarafından kapanmış kabul edilmez. **100 HIGH/27 HIGH CVE/gate1**, ignore/VEX/severity/risk istisnası yok. Aday default yapılmadı.

R3 baseline index `sha256:53991d813ebc7543481dab337c04bca22c496f85983b597497460ce13a54e1ff`.
R4 aday index **`sha256:60d9e26cbb9d0a1a240b76e06566c53d90108d8d7a4f78c68e49074cf3cbf128`**.
Orijinal Node-free `sha256:26778a6c0f8d036597f65d9519ae75a06463ed2330aa59f804c437eed44448b0` korunur.

## Runtime / PCAP

Zeek9.0.1 version/startup, Node/JavaScript yokluğu, bütün Zeek shared-library ldd ve yeni spake plugin çözümlemesi PASS. Engine payload3243 dosya parent’la aynı; yalnız dört OS paketi sürümü değişti, paket sayısı90. Bilinmeyen yeni runtime dependency yok.

Aynı fixture PCAP ile7 JSON,11 normalize olay,0 rejection,0 missing/extra. Attributes/timestamp/source engine+version+PCAP bağı ve her raw source-line SHA-256/uid bağı11/11 doğrulandı. Aynı source/context tekrarında tam olay kimlikleri eşit. Cross-run UID/raw hash veya log sıra eşitliği iddia edilmez. UID65534/network-none/readonly/cap-drop ALL/no-new-privileges/CPU-RAM-PID ve3 RO/RO/RW mount PASS. Eski kanıtlar değiştirilmedi.

## PostgreSQL ve veri

Tüm20 development DB,6 rol ve bağımlılıklar envanterlendi. Başka project’in source volume’ünü kullanımı veya proje ağı üyeliği bulunmadı; gelecekteki/kapalı external client garantisi değildir. WAL dahil tam online cluster yedeği iki yeni volume’e restore edildi:17.12 ve untouched backup’tan eski17.6 rollback PASS.20 DB catalog/owner/ACL/locale,19 bağlanılabilir DB’de654 tablo hash’i, relation/schema ACL/owner, sequences/constraints/extensions, rol/member/grantor/password verifier eşitliği PASS. template0 kapalı kaldı ve physical backup’a dahildir. Canlı development upgrade uygulanmadı.

Ana development40 tablo hash’i /24 gözlem /2 analiz /27 audit /2 PCAP hash’i /0011 başlangıçla aynı. Yeni inaktif cutover Compose config PASS; up/recreate yapılmadı. Canlı geçişten önce rotation sonrası yeni tam backup gerekir; eski backup credential’ı tekrar aktifleştirebilir. Power-loss/PITR/HA ve post-cutover yeni yazı uzlaştırması ayrı önkoşuldur.

## Testler, onaylar ve karar

33 benzersiz targeted pytest PASS (17 rotation +16 reporting/DB-boundary);17’lik tekrar toplama eklenmedi. Sentetik gerçek rotation senaryosu ayrıca1 PASS. Ruff ve yeni CLI scoped mypy PASS. PCAP/runtime/restore/scan sonuçları yukarıda; geniş backend/frontend/E2E finali security FAIL nedeniyle tekrarlanmadı. İlk repo verifier CLI syntax hataları, builder cache miss, checksum-path hatası, fresh DB indirme/client timeout’ları ve ilk sentetik start timeout’u korunur; bunlar gizlenmedi veya test PASS sayılmadı. Yeni DB konteyneri daha sonra exit0 ile tamamlandı ve metadata/fresh scan başarıları ayrıca doğrulandı.

Bekleyen iki ayrı yetki: (1) canlı superuser parola + üç config rotation, (2) canlı PostgreSQL bakım/cutover/istemci recovery/rollback aralığı. Onay template’i otomatik true yapılmadı. Harici PKI/KMS, immutable audit, off-host encrypted backup, WAL/PITR, HA/power-loss ve uzun capacity gereksinimleri yokken production NO-GO. Çözümlenmemiş HIGH’lara risk kabulü verilmedi.

Git başlangıç35 modified/71 untracked, main/79cc26c. Son Git, secret scan, rapor/SBOM hash’leri ve eski dosya koruma denetimi makine raporunda tamamlanır. Kabul commit’i, push, deploy veya Phase5D yok.

**PHASE 5C BLOCKED — REMAINING SECURITY FINDINGS**
