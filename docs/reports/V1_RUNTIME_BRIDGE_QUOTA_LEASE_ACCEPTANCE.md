# AğNöbet v1.0 — A3.2-P köprü, kota ve lease kabulü

3 Aralık 2026 · **336 PASS, 0 FAIL, 0 SKIP**. 63 yeni hazırlık vakası ve 273 hedefli A3.1 regresyonu. Ayrı **TWO-PROCESS VERIFIED** koşumu pytest sayısına dahil değil. Test evresi, parametrik düğüm ve kaynak gözlemleri JSON kanıtında kayıtlı. [Hazırlık pytest](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/prep-result.json) · [Entegrasyon ve regresyon pytest](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/regression-result.json) · [İki proses kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/two-process-result.json)

## BRIDGE

| Senaryo | Test | Girdi | Gözlenen güvenlik koşulu | Sonuç |
| --- | --- | --- | --- | --- |
| BRIDGE-01 | `test_bridge_identity_mismatches` | Yanlış daemon, doğru Windows ve Linux alanları | Daemon sapması reddedildi | MOCK VERIFIED · PASS |
| BRIDGE-02 | `test_bridge_identity_mismatches` | Farklı yerel endpoint | Endpoint pini reddetti | MOCK VERIFIED · PASS |
| BRIDGE-03 | `test_bridge_identity_mismatches` | Farklı WSL instance UUID | İsimden bağımsız VM eşleşmesi reddetti | MOCK VERIFIED · PASS |
| BRIDGE-04 | `test_bridge_freshness_and_attestation` | Gecikmiş challenge ve yanlış nonce | Taze snapshot kapısı reddetti | MOCK VERIFIED · PASS |
| BRIDGE-05 | `test_bridge_identity_mismatches` | Farklı Docker context | Context sapması reddedildi | MOCK VERIFIED · PASS |
| BRIDGE-06 | `test_bridge_valid_resource_units_and_replay / freshness_and_attestation` | VM KiB ölçümü ve toplamı aşan kullanılabilir RAM | Bayt dönüşümü doğru; geçersiz örnek reddedildi | MOCK VERIFIED · PASS |
| BRIDGE-07 | `test_bridge_valid_resource_units_and_replay / admission_linkage` | Farklı host ve VM ölçümü, host RAM yetersiz | Host ve VM peş peşe kendi eşiğinde değerlendirildi | MOCK VERIFIED · PASS |
| BRIDGE-08 | `test_bridge_freshness_and_attestation` | Host dışında sample, ters guest saat sırası ve fazla guest süre | Saat bağlama kapısı üç dalı reddetti | MOCK VERIFIED · PASS |
| BRIDGE-09 | `test_bridge_identity_mismatches / freshness_and_attestation` | Yanlış cgroup namespace ve eksik pids controller | Cgroup kaynak kimliği ve controller reddi | MOCK VERIFIED · PASS |
| BRIDGE-10 | `test_bridge_identity_mismatches` | WSL veya host boot ID değişimi | Eski bağ reddedildi | MOCK VERIFIED · PASS |
| BRIDGE-11 | `test_bridge_freshness_and_attestation` | Eksik snapshot veya attester anahtarı | Doğrulanmamış bağ reddedildi | MOCK VERIFIED · PASS |
| BRIDGE-12 | `test_bridge_valid_resource_units_and_replay / admission_linkage` | İmzalı cevabın tekrar kullanımı veya kaynak kimliği sapması | İkinci değerlendirme reddedildi; runtime bayrağı false | MOCK VERIFIED · PASS |

## QUOTA

| Senaryo | Test | Girdi | Gözlenen güvenlik koşulu | Sonuç |
| --- | --- | --- | --- | --- |
| QUOTA-01 | `test_quota_rejects_unproven_writable_roots` | Ek RW mount ve yazılabilir/missing root overlay | Statik allowlist dışı writable kök reddi | MOCK VERIFIED · PASS |
| QUOTA-02 | `test_quota_rejects_unproven_writable_roots` | Farklı output filesystem kimliği | Filesystem eşliği zorunlu | MOCK VERIFIED · PASS |
| QUOTA-03 | `test_quota_rejects_unproven_writable_roots` | Azami byte üstünde limit ve scratch toplam taşması | Her iki bütçe reddedildi | MOCK VERIFIED · PASS |
| QUOTA-04 | `test_quota_rejects_unproven_writable_roots` | Inode limiti sıfır | Pozitif hard inode limiti zorunlu | MOCK VERIFIED · PASS |
| QUOTA-05 | `test_quota_rejects_unproven_writable_roots` | Yanlış mount kaynağı veya namespace | Inspect ve kernel scope farkı reddedildi | MOCK VERIFIED · PASS |
| QUOTA-06 | `test_quota_rejects_unproven_writable_roots` | Yazılabilir input | Salt okunur input şartı | MOCK VERIFIED · PASS |
| QUOTA-07 | `test_quota_reparse_and_traversal` | Üst dizin geçişi ve reparse metadata | Yol doğrulaması kota incelemesinden önce reddetti | MOCK VERIFIED · PASS |
| QUOTA-08 | `test_quota_rejects_unproven_writable_roots` | 9p output | Desteklenmeyen backing filesystem reddedildi | MOCK VERIFIED · PASS |
| QUOTA-09 | `test_quota_rejects_unproven_writable_roots` | Soft quota veya enforced=false | Hard quota olmadan kabul yok | MOCK VERIFIED · PASS |
| QUOTA-10 | `test_quota_rejects_unproven_writable_roots` | Ortak kota domain ve iç içe bind | Ayrık alan şartı doğrulandı | MOCK VERIFIED · PASS |
| QUOTA-11 | `test_quota_valid_mock_and_cleanup` | Kalan mount/cgroup/container, farklı scope veya kanıt koruma eksikliği | Serbest bırakma yalnız tam eşleşmede doğrulandı | MOCK VERIFIED · PASS |
| QUOTA-12 | `test_quota_valid_mock_and_cleanup / rejects_unproven_writable_roots` | Mock tam kanıt, eksik gözlem ve eksik quota | Mock kabulü var; gerçek kota bayrağı her durumda false | MOCK VERIFIED · PASS |

## LEASE

| Senaryo | Test | Girdi | Gözlenen güvenlik koşulu | Sonuç |
| --- | --- | --- | --- | --- |
| LEASE-01 | `test_lease_owner_continuity_and_release` | Tek sahip ve eşzamanlı aynı süreçte ikinci handle | İkinci edinim reddedildi | MOCK/yerel OS · PASS |
| LEASE-02 | `race.ps1` | İki ayrı Python PID, A sahibi ve B bekleyeni | A aldı, B busy, A bırakınca B aldı | TWO-PROCESS VERIFIED · PASS |
| LEASE-03 | `race.ps1` | İki worker ortak bariyerden aynı anda lock istedi | Bir başarılı, bir lease_busy | TWO-PROCESS VERIFIED · PASS |
| LEASE-04 | `owner_continuity_and_release / race.ps1` | PID, süreç başlangıç sayaçları ve nonce | Sahip kaydı gerçek PID ve başlangıca bağlandı | MOCK/yerel OS + TWO-PROCESS VERIFIED · PASS |
| LEASE-05 | `test_lease_scope_and_tampering` | Aynı PID ve değiştirilmiş başlangıç kimliği | PID reuse reddedildi | MOCK VERIFIED · PASS |
| LEASE-06 | `test_lease_owner_continuity_and_release` | Yanlış release nonce | Handoff reddedildi | MOCK VERIFIED · PASS |
| LEASE-07 | `test_lease_scope_and_tampering / pending_writer_is_busy_not_abandoned` | Değiştirilmiş imzalı journal, root reparse, aktif pending | Tamper reddedildi. Meşru pending sırasında yarışan busy | MOCK VERIFIED · PASS |
| LEASE-08 | `test_lease_stale_quarantine` | Kalıcı active journal ve kapalı OS handle | Stale durum otomatik devralınmadı | MOCK/yerel OS · PASS |
| LEASE-09 | `race.ps1` | A pending launch kaydı ardından os._exit(23) | B OS lock’ı elde edebildi ve journal’dan karantina döndürdü | TWO-PROCESS VERIFIED · PASS |
| LEASE-10 | `stale_quarantine / race.ps1` | B’nin crash sonrası rezervasyon isteği | Karantina gözlendi; motor çalışması yok | TWO-PROCESS VERIFIED · PASS |
| LEASE-11 | `test_lease_scope_and_tampering` | Farklı daemon ID | Kanonik kök/pin reddi | MOCK VERIFIED · PASS |
| LEASE-12 | `test_lease_scope_and_tampering` | Aynı daemon ve farklı VM namespace | Aynı slot; scope reddi | MOCK VERIFIED · PASS |
| LEASE-13 | `test_lease_timeout_and_cancellation` | Busy kayıt ve kısa timeout | lease_timeout, yetkili sahip korundu | MOCK/yerel OS · PASS |
| LEASE-14 | `test_lease_timeout_and_cancellation` | Acquisition öncesi iptal | lease_cancelled, yeni journal açılmadı | MOCK VERIFIED · PASS |
| LEASE-15 | `test_lease_owner_continuity_and_release` | Bekleyen ID ve eksik kaynak serbestliği | Release doğrulaması olmadan motor geçişi yok | MOCK VERIFIED · PASS |
| LEASE-16 | `test_lease_owner_continuity_and_release` | Suricata checksum ve release sonrası Zeek isteği | Aynı run/nonce/OS lock ve başka edinim yok | MOCK/yerel OS · PASS |

## INTEGRATION

| Senaryo | Test | Girdi | Gözlenen güvenlik koşulu | Sonuç |
| --- | --- | --- | --- | --- |
| INTEGRATION-01 | `test_admission_linkage[none]` | Geçerli bridge, kota, yerel lease ve policy mock’u | Hazırlık koşulları sağlandı; runtime false | MOCK VERIFIED · PASS |
| INTEGRATION-02 | `test_admission_linkage[host]` | Host RAM eksik, VM yeterli | host_memory | MOCK VERIFIED · PASS |
| INTEGRATION-03 | `test_admission_linkage[vm]` | Host yeterli, VM RAM eksik | vm_memory | MOCK VERIFIED · PASS |
| INTEGRATION-04 | `test_admission_linkage[stale]` | Bridge TTL sonrasında değerlendirme | bridge_unverified | MOCK VERIFIED · PASS |
| INTEGRATION-05 | `test_admission_linkage[quota]` | Eksik quota snapshot | quota_unverified | MOCK VERIFIED · PASS |
| INTEGRATION-06 | `linkage[lease] / race.ps1` | Lease yok veya aynı daemon slot’u dolu | lease_unverified veya lease_busy | MOCK VERIFIED · PASS |
| INTEGRATION-07 | `test_admission_linkage[orphan]` | Orphan yokluğu ispatlanmadı | container_orphan_unverified | MOCK VERIFIED · PASS |
| INTEGRATION-08 | `test_admission_product_cli_locked` | Açık sequential CLI, canlı kurucular yasak | Çıkış 3, sequential_runner_unavailable | MOCK VERIFIED · PASS |
| INTEGRATION-09 | `4M-A test_seq01_default_parallel ve 16 runner vakası` | Varsayılan/açık paralel seçenek ve var olan runner | Paralel regresyon geçti | MOCK VERIFIED · PASS |
| INTEGRATION-10 | `pytest/worker audit ve yapılandırma` | Ağ, subprocess, DB/Redis ve QA dışı yazma sınırı | Nihai çalışma sayaçları sıfır; gerçek motor çalıştırılmadı | MOCK VERIFIED · PASS |

İsimler `test_runtime_preparation.py` içindeki fonksiyon ve parametrik dallara işaret eder. Bazı test fonksiyonları aynı güvenlik sınırını farklı girdilerle doğrular. Ek admission dallarında imaj, container policy ve yabancı cgroup namespace/ID kapıları da geçti.

## Kaynak ve regresyon

| Grup | PASS | Duvar sn | CPU sn | Süreç tepe working set MiB |
| --- | ---: | ---: | ---: | ---: |
| Bridge | 21 | 0,016 | 0,016 | 80,48 |
| Quota | 20 | 0,172 | 0,250 | 80,61 |
| Lease birim | 10 | 0,703 | 0,781 | 80,64 |
| Admission ve CLI | 12 | 1,265 | 1,297 | 86,30 |
| A3.1 platform | 88 | 6,266 | 6,109 | 86,30 |
| A2 adapter | 51 | 3,641 | 3,766 | 88,11 |
| A ardışık ve CLI | 40 | 2,422 | 2,500 | 88,13 |
| Paralel runner | 16 | 0,500 | 0,484 | 89,14 |
| PCAP/PCAPNG | 22 | 0,203 | 0,266 | 89,14 |
| Parser | 20 | 0,172 | 0,250 | 89,44 |
| Detector | 14 | 0,156 | 0,141 | 89,54 |
| Korelasyon | 9 | 0,266 | 0,000 | 89,54 |
| Idempotency | 7 | 0,031 | 0,047 | 89,54 |
| 4M-B güvenlik regresyonu | 6 | 0,032 | 0,031 | 89,55 |

- İlk host ön kontrolü **15,25 GiB toplam RAM**, **3,11–3,19 GiB boş RAM**, **%12–23 CPU**, **19,61–19,67 GiB commit**, **21,54 GiB commit limiti**, yaklaşık **183,42 GiB boş disk**. Koruyuculu pytest başlangıcı en az **2,5 GiB**, devam rezervi **1,5 GiB**. [Windows ön kontrol](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/host-preflight.json)
- Hazırlık ve regresyon ayrı ve ardışık Job Object koşularıdır. Her koşuda **768 MiB** process/job commit, **1 etkin süreç**, **%6,25** CPU hard cap, **45 sn** ve **128 MiB** örneklemeli kanıt bütçesi. Hazırlık **2,93 sn** pytest, **5,41 sn** harness, **80,65 MiB** peak WS. Regresyon **33,28 sn** pytest, **36,00 sn** harness, **89,55 MiB** peak WS, **74,41 MiB** peak private commit ve toplam süreç CPU **36,45 sn**. [QA yürütücüsü](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/run.py)
- Test gruplarında fixture closure ve işaret allowlist’i, dış pytest plug-in autoload kapalı. Python audit ağ, subprocess ve QA dışı dosya girişimi sayaçları iki tamamlanan koşuda **0 / 0 / 0**.
- Yarış Job Object **96 MiB/süreç**, **192 MiB/job**, en fazla **2 proses**, **%6,25 CPU cap**. İki doğrulanmış PID **11436** ve **13576**. A normal release işlemini de yaptı ve son crash vakasında **23** ile çıktı. B karantinayı gözledi ve **0** ile çıktı. Job’da kapanışta **0 etkin proses**. Tepe process commit **12,72 MiB**, job commit **25,18 MiB**, toplam CPU **0,23 sn**, duvar **0,88 sn**. Worker audit sayaçları sıfır. [Job ve worker bildirimi](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/two-process-result.json) · [İzinli Windows yürütücü](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/race.ps1)
- İlk console-subsystem denemelerinde Job’da iki ek PID görüldü ve denemeler kabul edilmedi. GUI-subsystem CPython `pythonw.exe` ile son koşum Job giriş/çıkış bildirimleri ve accounting’de tam iki PID gösterdi. Ayrı yarış denemesi, aktif owner journal yazarken yarışanın erken karantina aldığını gösterdi. Pending journal değerlendirmesi kernel lock alındıktan sonraya taşındı ve regresyon vakası eklendi. [İlk Job bildirimi](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/race-console-notifications.json) · [Pending-yarış tanısı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32p-3a26e354853a4624ab7e8ebaba37e4e2/lease-race-pending-trial/A-4.json)

## Kanıt sınıfları

| Sınıf | Kapsam | Sonuç |
| --- | --- | --- |
| STATIC VERIFIED | Ruff, format, Windows/Linux hedefi mypy ve Git diff kontrolü | PASS |
| MOCK VERIFIED | Bridge, quota, admission, fake lifecycle, paket/normalizer ve eski pipeline regresyonları | 336 PASS |
| TWO-PROCESS VERIFIED | Windows lease, normal release, bariyer yarışı, crash ve karantina | PASS |
| READ-ONLY PLATFORM OBSERVED | Docker envanteri ve servis container metadata | Önce/sonra eşleşti |
| REAL CONTAINER VERIFIED | Gerçek container, kernel hard quota ve gerçek Docker/WSL bridge kabulü | NOT RUN |
| BLOCKED | Gerçek motor, gerçek datastore entegrasyonu ve tam 4M runtime | BLOCKED |
