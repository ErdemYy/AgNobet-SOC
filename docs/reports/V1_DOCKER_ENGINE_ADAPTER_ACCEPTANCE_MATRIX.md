# AğNöbet v1.0 — Docker motor adaptörü kabul matrisi

3 Aralık 2026 · **185 PASS, 0 FAIL, 0 SKIP**. Yeni adaptör için 51 mock koşum. Önceki Phase 4M-A’nın 134 testi tekrar geçti. Testlerin her parametre dalı, sonuçları ve kaynak örnekleri repo dışı JSON’da kayıtlı. [Pytest çıktısı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma2-90f818e1dc724fa1b61cefe977e76e1d/final-console.txt) · [Düğüm başına sonuç ve kaynak](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma2-90f818e1dc724fa1b61cefe977e76e1d/result.json) · [QA yürütücüsü](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma2-90f818e1dc724fa1b61cefe977e76e1d/run.py)

## ADAPT kapsamı

ADAPT-28 dışındaki ürün testleri `apps/ingest/tests/test_docker_sequential.py` içindedir. Paylaşılan veya parametrik testler birden fazla kabul maddesine kanıt sağlar. ADAPT-30, tüm pytest oturumundaki audit sayaçlarını da kapsar.

| Vaka | Test düğümü veya kanıt | Beklenen ve doğrulanan | Sonuç |
| --- | --- | --- | --- |
| ADAPT-01 | `test_adapt01_command_builder` | Sabit Docker fiilleri, token listesi, `shell=False`, 128 KiB cevap kotası, pull ve daemon log kapısı | PASS |
| ADAPT-02 | `test_adapt02_rejects_mount_argument_injection` | Virgülle argv mount alanına enjeksiyon ve iç içe bind kaynakları create öncesi reddedildi | PASS |
| ADAPT-03 | `test_adapt03_digest_validation` | Mutable tag, yanlış sürüm biçimi, digest yokluğu ve imaj `VOLUME` bildirimi create öncesi reddedildi | PASS |
| ADAPT-04 | `test_adapt04_to_11_policy_mismatch[network]` | Inspect `bridge` gösterince start üretilmedi | PASS |
| ADAPT-05 | `test_adapt04_to_11_policy_mismatch[root]` | Yazılabilir root filesystem start öncesi reddedildi | PASS |
| ADAPT-06 | `test_adapt04_to_11_policy_mismatch[user]` | UID/GID 0 start öncesi reddedildi | PASS |
| ADAPT-07 | `test_adapt04_to_11_policy_mismatch[caps]` | Eksik `CapDrop=ALL` start öncesi reddedildi | PASS |
| ADAPT-08 | `test_adapt04_to_11_policy_mismatch[memory]` | Sınırsız memory reddedildi. Mutlu yolda swap dahil üst sınır memory’ye eşitlendi | PASS |
| ADAPT-09 | `test_adapt09_cpu_period_and_quota`, `test_adapt04_to_11_policy_mismatch[cpu]` | 100.000 µs CFS dönemi, 1,00/0,29 çekirdek için 100.000/29.000 µs kota ve eşleşmeyen kota reddi | PASS |
| ADAPT-10 | `test_adapt04_to_11_policy_mismatch[pids]` | Inspect sıfır PID limiti gösterince start üretilmedi | PASS |
| ADAPT-11 | `test_adapt04_to_11_policy_mismatch[mount]` | Üç farklı bind kabul edildi. Yazılabilir PCAP bind’i reddedildi | PASS |
| ADAPT-12 | `test_adapt12_labels_tie_run_capture_and_engine` | Run, capture SHA, engine ve aşama başına farklı sahiplik nonce değeri doğrulandı | PASS |
| ADAPT-13 | `test_adapt13_14_deny_unowned_mutation[bad_id/id_swap]` | Kısa ID ve inspect ID farkı hiçbir mutasyon komutuna dönüşmedi | PASS |
| ADAPT-14 | `test_adapt13_14_deny_unowned_mutation[foreign/owner_at_cleanup]`, `test_adapt14_rechecks_owner_before_rm_after_kill` | Yabancı nonce ve temizlikte sahiplik kaybı engellendi. Kill sonrası tekrar doğrulamada rm üretilmedi | PASS |
| ADAPT-15 | `test_adapt15_16_require_stage_proofs[missing_inspect/post_start_inspect]` | Eksik HostConfig ve start sonrası erişilemeyen inspect doğrulanmış sonuç üretmedi | PASS |
| ADAPT-16 | `test_adapt15_16_require_stage_proofs` | Cgroup, disk kota, daemon, restart ve etkin çalışma kanıtı eksikliği reddedildi | PASS |
| ADAPT-17 | `test_adapt17_18_20_order_release_and_global_lease` | İkinci rezervasyon reddedildi. Fake daemon eşzamanlı container kabul etmedi | PASS |
| ADAPT-18 | `test_adapt17_18_20_order_release_and_global_lease` | Suricata exit → rm → kaynak teyidi → Zeek create sırası gözlendi | PASS |
| ADAPT-19 | `test_adapt19_cleanup_uncertain_or_no_verified_exit` | Kalıntı, rm hatası, kaynak teyidi eksikliği, kill sonrası running ve orphan karantinada kaldı. Wait ile çelişen running güvenli şekilde kapatıldı | PASS |
| ADAPT-20 | `test_adapt20_rechecks_first_output_before_zeek` | Suricata hash’i değişince doğrudan adapter çağrısında da Zeek create üretilmedi | PASS |
| ADAPT-21 | `test_adapt21_timeout` | Wait timeout’unda kimliği doğrulanmış kill/rm. Create cevabı kaybında karantina | PASS |
| ADAPT-22 | `test_adapt22_cancellation`, `test_adapt22_cancel_create_quarantines_unknown_id` | Bilinen ID’de iptal sonrası cleanup. Kimlik gelmeden iptalde karantina | PASS |
| ADAPT-23 | `test_adapt23_24_error_paths[cli_error/start_error]` | Docker CLI ve start hatasında güvenli ret ve sahipliği doğrulanmış cleanup | PASS |
| ADAPT-24 | `test_adapt23_24_error_paths[nonzero/exit_mismatch]` | Exit 7 ve wait/inspect farkı birleşik teslimi engelledi | PASS |
| ADAPT-25 | `test_adapt25_27_handoff_rejects_output_changes` | Kesik NDJSON ve Zeek çalışırken değişen Suricata kanıtı teslimi engelledi | PASS |
| ADAPT-26 | `test_adapt26_scope_mismatch` | İkinci aşamada farklı run reddedildi ve ikinci create üretilmedi | PASS |
| ADAPT-27 | `test_adapt27_atomic_manifest` | Tek `handoff.json`, iki beklenen sürüm ve ortak run/capture. Başarı sonunda `.pending` bulunmadı | PASS |
| ADAPT-28 | 4M-A `test_seq01_default_parallel` ve 16 runner koşusu | Varsayılan ve açık paralel argümanlar aynı komut yolunu kullandı. Runner regresyonları geçti | PASS |
| ADAPT-29 | `test_adapt29_30_cli_gate` | Açık sequential için tam JSON kodu `sequential_runner_unavailable`, çıkış 3 | PASS |
| ADAPT-30 | `test_adapt29_30_cli_gate` ve QA audit | Canlı ayar/istemci kurucuları çağrılmadı. Korunan test sürecinde üç ihlal sayacı sıfır | PASS |

## Regresyon ve kaynak

| Grup | PASS | Duvar sn | CPU sn | Süreç tepe working set MiB |
| --- | ---: | ---: | ---: | ---: |
| Yeni Docker adaptörü | 51 | 1,843 | 1,750 | 84,57 |
| 4M-A ardışık ve CLI | 40 | 1,531 | 1,531 | 84,60 |
| Paralel runner | 16 | 0,375 | 0,203 | 85,59 |
| PCAP/PCAPNG | 22 | 0,125 | 0,156 | 85,59 |
| Parser | 20 | 0,109 | 0,188 | 85,59 |
| Detector | 14 | 0,078 | 0,078 | 85,59 |
| Korelasyon | 9 | 0,000 | 0,016 | 85,59 |
| Idempotency | 7 | 0,031 | 0,047 | 85,59 |
| 4M-B güvenlik regresyonu | 6 | 0,032 | 0,063 | 85,59 |

- Ön kontrolde kullanılabilir Windows RAM **5,12–5,16 GiB**, CPU kullanım örnekleri **%15–23**, QA diski yaklaşık **184,14 GiB** boş. Host kabulü **2,5 GiB**, çalışma rezervi **1,5 GiB**. Ayrı Windows Job Object ön denetimi çalıştırmadan önce geçti. [Host ön denetimi](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma2-90f818e1dc724fa1b61cefe977e76e1d/host-preflight.json) · [Job ön denetimi](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma2-90f818e1dc724fa1b61cefe977e76e1d/job-preflight.json)
- Tek Python/pytest sürecinde tepe working set **85,59 MiB**, tepe private commit **70,65 MiB** ve süreç CPU sayacı **14,45 sn**. Pytest **12,07 sn**, harness **14,38 sn**. Harness açılış/kapanış boş RAM **4,75 / 4,71 GiB**.
- İşletim sisteminden geri okunan sınırlar **768 MiB** process ve Job commit, **1 etkin süreç**, host CPU **%6,25** hard cap. Watchdog **45 sn** ve **128 MiB** örneklemeli kanıt denetimi uyguladı. Son örnek **31,02 MiB** QA ağacı içeriyordu. Bu sayılar Windows test sürecine ait.
- Dış pytest plugin autoload ve paralel pytest kapalı. Test düğümü, işaret ve fixture bağımlılıklarının izin listesi doğrulandı. Socket, subprocess ve izin dışı dosya sayaçları **0 / 0 / 0**. Dört yapay audit olayı, gerçek bağlantı veya subprocess başlatmadan guard reddini sınadı. Gerçek engine, servis bağımlı entegrasyon ve Golden PCAP analizi **BLOCKED**.
- İlk denemede fake exit-code uyuşmazlığı vakası iki eşit kod üretmişti. Fake düzeltilerek wait ve inspect gerçekten ayrıştırıldı. Ayrı deneme, QA watchdog’undan çıkış kodu 70 ile sonlandı. Açık dosya listesi ile ikinci stat çağrısı arasındaki yarış giderildi ve watchdog hatası için tanı kaydı eklendi. Nihai koşum tamamlandı. [İlk test tanısı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma2-90f818e1dc724fa1b61cefe977e76e1d/exit-mismatch-fixture.txt) · [QA gözlemci denemesi](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma2-90f818e1dc724fa1b61cefe977e76e1d/watchdog-trial.txt)
