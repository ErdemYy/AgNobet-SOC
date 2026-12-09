# AğNöbet v1.0 — Phase 4M-A3.1 platform sağlayıcısı kabul matrisi

3 Aralık 2026 · **273 PASS, 0 FAIL, 0 SKIP**. **88** yeni platform vakası ve Phase 4M-A2’nin **185** testinin tamamı. Parametre bazında giriş, beklenen/gözlenen sınıf, koşul, durum ve kaynak örnekleri repo dışı kanıtta yer alır. [Pytest çıktısı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma31-0bb07fc0cf3248e59c5e3a5241a4a8b1/final-console.txt) · [Vaka CSV](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma31-0bb07fc0cf3248e59c5e3a5241a4a8b1/accepted-cases.csv) · [Fixture/evre ve kaynak JSON](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma31-0bb07fc0cf3248e59c5e3a5241a4a8b1/result.json)

## PLAT-01–50

PLAT-49 ve açıkça belirtilen A2 hariç test fonksiyonları `apps/ingest/tests/test_docker_platform.py` içindedir. Slash ile yazılan parametrik dallar ayrı pytest düğümleridir. Her satırdaki koşul sentetik kanıttır.

| Vaka | Test fonksiyonu | Sentetik girdi | Beklenen ve gözlenen | Sonuç | Güvenlik koşulu |
| --- | --- | --- | --- | --- | --- |
| PLAT-01 | test_plat01_absolute_path_and_pin | Göreli binary, yanlış pin ve eşleşen sentetik Docker binary’si | Göreli yol ve hatalı pin reddedildi, eşleşen SHA kabul edildi | PASS | Binary kimliği |
| PLAT-02 | test_plat02_rejects_environment | `DOCKER_HOST`, `DOCKER_CONTEXT`, `DOCKER_CONFIG`, `LD_PRELOAD`, `WSLENV` varyantları | Beş ambient override reddedildi | PASS | Alt süreç ortamı |
| PLAT-03 | test_plat03_rejects_invalid_endpoints / test_plat03_04_pins_argv_and_blocks_live_mutations | Göreli/uzak/traversal socket ve enjekte context | Tek açık `unix://` endpoint üretildi, context enjeksiyonu çalıştırma katmanına ulaşmadı | PASS | Daemon endpoint sabitliği |
| PLAT-04 | test_plat03_04_pins_argv_and_blocks_live_mutations | Fake Popen ile info ve create | Info liste argv, shell kapalı, özel oturum ve sabit env. Create isteği Popen öncesi reddedildi | PASS | Komut izin listesi |
| PLAT-05 | test_plat05_06_07_collect_guard[timeout] | Pipe cevabı gelmeyen fake CLI | Timeout ve süreç-grubu cleanup çağrısı | PASS | Süre bütçesi |
| PLAT-06 | test_plat05_06_07_collect_guard[stderr_limit/combined_limit/success] | Taşan stderr, toplam stdout+stderr taşması ve küçük çıktı | İki taşma reddedildi. Küçük çıktı döndü, ham stderr aktarılmadı | PASS | Birleşik çıktı kotası |
| PLAT-07 | test_plat05_06_07_collect_guard[cancel] | Pipe beklemesinde Ctrl+C | Süreç grubu cleanup çağrıldı, iki pipe kapandı | PASS | İptal |
| PLAT-08 | test_plat08_09_10_41_capability_failure[version] | Fake Docker 24.0.0 | Asgari server sürümü doğrulanmadan aşama açılmadı | PASS | Sürüm kapısı |
| PLAT-09 | test_plat08_09_10_41_capability_failure[windows] | Fake Windows container modu | Linux platform kapısı reddetti | PASS | Linux container modu |
| PLAT-10 | test_plat08_09_10_41_capability_failure[cgroup_version/missing_controller/rootless] | Cgroup v1, eksik PID controller, rootless | Her uygunsuz platformda create çağrısı yok | PASS | Cgroup v2 ve çalışma biçimi |
| PLAT-11 | test_plat11_windows_counter_units / test_plat11_12_13_14_resource_snapshots | Fake Win32 page sayıları, CPU tikleri ve çalışma kümesi | Bayt ve CPU dönüşümleri beklenen değerlerle eşleşti | PASS | Host fiziksel RAM, commit, CPU |
| PLAT-12 | test_plat11_12_13_14_resource_snapshots | Fake `MemTotal`/`MemAvailable` KiB alanları | VM değerleri bağımsız şekilde bayta çevrildi | PASS | VM örneği |
| PLAT-13 | test_plat15_independent_admission | Host düşük/VM yeterli ve VM düşük/host yeterli | Muadil yüksek örnek diğer ortamın reddini aşamadı | PASS | Host ve VM ayrımı |
| PLAT-14 | test_plat11_12_13_14_resource_snapshots | Taze snapshot, yeterli rezerv ve doğru pilot yetki nesnesi | `eligible=True`, `runtime_enabled=False` | PASS | Planlama kararı / ürün yetkisi |
| PLAT-15 | test_plat15_independent_admission / test_plat15_fresh_and_authorized | Eski veya gelecekte örnek, CPU, disk, commit, RAM, controller, aktif motor ve yetki sınırları | Her uygunsuz politika girdisi beklenen kapıda durdu | PASS | Fail-closed admission |
| PLAT-16 | test_plat16_to_29_and_42_43_inspect_policy[image] | Local image RepoDigests referansı eksik | İmaj doğrulaması create yolunu engelledi | PASS | Image manifest digest |
| PLAT-17 | test_plat16_to_29_and_42_43_inspect_policy[id_swap] | Inspect ID create cevabından farklı | Kendi container kimliği doğrulanmadı, start yok | PASS | Tam 64 haneli ID |
| PLAT-18 | test_plat16_to_29_and_42_43_inspect_policy[foreign] | Yabancı nonce etiketi | Sahiplik reddedildi, start yok | PASS | Run/capture/engine/nonce |
| PLAT-19 | test_plat16_to_29_and_42_43_inspect_policy[mount/shared/quota_absent] | Yazılabilir input, ortak yol ve yok quota | Mount/kota kapısı start’ı reddetti | PASS | Bind allowlist |
| PLAT-20 | test_plat16_to_29_and_42_43_inspect_policy[network] | Inspect network bridge | Start reddedildi | PASS | Network none |
| PLAT-21 | test_plat16_to_29_and_42_43_inspect_policy[memory] | HostConfig memory sıfır | Start reddedildi | PASS | Bellek byte limiti |
| PLAT-22 | test_plat16_to_29_and_42_43_inspect_policy[swap] | HostConfig MemorySwap sınırsız | Start reddedildi | PASS | Swap olmadan çalışma |
| PLAT-23 | test_plat16_to_29_and_42_43_inspect_policy[cpu] ve A2 test_adapt09_cpu_period_and_quota | Yanlış kota ile 1.00/0.29 çekirdek doğru vektörleri | Yanlış kota reddedildi. Beklenen 100000/29000 µs değerleri doğrulandı | PASS | CFS kota/dönem |
| PLAT-24 | test_plat16_to_29_and_42_43_inspect_policy[pids] | HostConfig PidsLimit sıfır | Start reddedildi | PASS | PID sınırı |
| PLAT-25 | test_plat16_to_29_and_42_43_inspect_policy[root] | Yazılabilir rootfs | Start reddedildi | PASS | Salt okunur root |
| PLAT-26 | test_plat16_to_29_and_42_43_inspect_policy[privileged] | Privileged true | Start reddedildi | PASS | Privileged false |
| PLAT-27 | test_plat16_to_29_and_42_43_inspect_policy[caps] | CapDrop ALL eksik | Start reddedildi | PASS | Capabilities |
| PLAT-28 | test_plat16_to_29_and_42_43_inspect_policy[user] | UID/GID 0 | Start reddedildi | PASS | Non-root |
| PLAT-29 | test_plat16_to_29_and_42_43_inspect_policy[restart] | Restart policy always | Start reddedildi | PASS | Yeniden başlama kapısı |
| PLAT-30 | test_plat30_to_35_cgroup_readback[memory.max] | Yanlış kernel memory.max | Kanıt reddedildi. Sahipliği doğrulanmış fake süreç kapandı | PASS | Gerçek memory readback sözleşmesi |
| PLAT-31 | test_plat30_to_35_cgroup_readback[memory.swap.max] | Kernel swap üst sınırı sıfırdan farklı | Kanıt reddedildi ve cleanup çağrıldı | PASS | Swap readback |
| PLAT-32 | test_plat30_to_35_cgroup_readback[cpu.max] | Kernel cpu.max içinde max | Sınırsız kota reddedildi | PASS | CPU readback |
| PLAT-33 | test_plat30_to_35_cgroup_readback[pids.max/missing_value] | Yanlış veya eksik kernel PID sınırı | Her iki durumda motor kabulü yok | PASS | PID readback |
| PLAT-34 | test_plat30_to_35_cgroup_readback[foreign_cgroup/foreign_pid/pid_recycled] | Yabancı üyelik, farklı PID ve değişen process başlangıcı | ID/PID eşliği bozulduğunda kernel kanıtı reddedildi | PASS | Kernel path sahipliği |
| PLAT-35 | test_plat30_to_35_cgroup_readback[traversal] / test_plat35_nofollow_components / test_plat35_noncanonical_cgroup_never_opens_host_file | Traversal, link, ilgisiz cgroup ve kök memory.max | Kanıt reddedildi. No-follow işareti ve ilgisiz dosya açılışının yokluğu teyit edildi | PASS | Dosya sistemi yalıtımı |
| PLAT-36 | test_plat36_to_38_and_44_cleanup[nonzero/running] | Zero olmayan çıkış ve wait’e rağmen running | Handoff yok, cleanup sonrası ikinci motor yok | PASS | Exit durumu |
| PLAT-37 | test_plat36_to_38_and_44_cleanup[residue/rm_failure] | Rm hatası veya all-state ID kalıntısı | Karantina sürdü, Zeek yok | PASS | Kaldırma doğrulaması |
| PLAT-38 | test_plat36_to_38_and_44_cleanup[cgroup_residue/mount_residue] | Cgroup veya mount kalıntısı | Kaynak serbestliği kapısı reddetti | PASS | Kaynak cleanup |
| PLAT-39 | test_plat39_independent_lock_handles | İki bağımsız Windows dosya tanıtıcısı aynı lease’te | İkinci edinim reddedildi, ilk bırakınca sonraki edinim başarılı | PASS | OS lease dışlayıcılığı |
| PLAT-40 | test_plat40_stale_and_replaced_lease | Stale A2 lock ve değiştirilmiş aktif dizin | Stale reddedildi; değişiklik dış karantina kaydı üretti | PASS | Lease bütünlüğü |
| PLAT-41 | test_plat08_09_10_41_capability_failure[daemon/daemon_id] | Daemon exit hatası veya yanlış daemon ID | Rezervasyon yürütme başlatmadı | PASS | Daemon bağlantı ve kimlik |
| PLAT-42 | test_plat16_to_29_and_42_43_inspect_policy[missing_inspect/post_start_inspect/container_runtime] | Eksik HostConfig, start sonrası inspect hatası ve yanlış runtime | Beklenen runtime/inspect kanıtı olmadan başarı yok | PASS | Inspect bütünlüğü |
| PLAT-43 | test_plat16_to_29_and_42_43_inspect_policy[image_mutation] | Create sonrası local image config ID değişimi | Taze image denetimi start’ı reddetti | PASS | İmaj TOCTOU kapısı |
| PLAT-44 | test_plat36_to_38_and_44_cleanup[timeout/kill_stuck/start_error/midwait_drop] | Fake saat timeout, kill sonrası running, start hatası ve host RAM düşüşü | Doğrulanmış ID cleanup’a gitti. Temizlik belirsizse lease kilitli kaldı | PASS | Timeout ve ani kapasite kaybı |
| PLAT-45 | test_plat45_cancellation_cleanup | Running sırasında Ctrl+C | Sahip olduğu ID için kill ve rm; lease kapandı | PASS | Cancellation cleanup |
| PLAT-46 | test_plat46_47_order_and_handoff | Başarılı iki motorlu fake koşum | Suricata serbestlik ve teslim denetimi Zeek create öncesinde | PASS | Tek motor sırası |
| PLAT-47 | test_plat46_47_order_and_handoff / test_plat47_rejects_changed_first_engine_output | İki çıktı ve motorlar arası Suricata kanıt değişimi | Ortak run/capture ile başarılı birleşik teslim; değiştirilmiş kanıt reddedildi | PASS | Atomik handoff ve provenance |
| PLAT-48 | test_plat48_50_no_cli_provider_or_live_dependencies | Açık ürün sequential seçimi | Çıkış 3, `sequential_runner_unavailable`, sağlayıcı kurulmadı | PASS | Ürün CLI gate |
| PLAT-49 | 4M-A test_seq01_default_parallel ve 16 paralel runner vakası | Varsayılan/açık paralel CLI ve mevcut runner mock’ları | 185 regresyon içinde paralel sözleşme geçti | PASS | Geriye dönük uyumluluk |
| PLAT-50 | test_plat48_50_no_cli_provider_or_live_dependencies ve QA audit | Canlı kuruculara engel ve socket/subprocess canary | Test sürecinin üç koruma sayacı sıfır | PASS | Canlı yan etki engeli |

## Regresyon ve kaynak

| Grup | PASS | Duvar sn | CPU sn | Süreç tepe working set MiB |
| --- | ---: | ---: | ---: | ---: |
| Yeni A3.1 platform | 88 | 6,078 | 5,953 | 85,43 |
| A2 Docker adapter | 51 | 3,734 | 3,609 | 85,43 |
| A ardışık ve CLI | 40 | 2,125 | 2,250 | 85,55 |
| Paralel runner | 16 | 0,375 | 0,375 | 86,97 |
| PCAP/PCAPNG | 22 | 0,406 | 0,250 | 86,97 |
| Parser | 20 | 0,406 | 0,266 | 87,27 |
| Detector | 14 | 0,359 | 0,141 | 87,54 |
| Korelasyon | 9 | 0,000 | 0,016 | 87,54 |
| Idempotency | 7 | 0,047 | 0,063 | 87,54 |
| Güvenlik regresyonu | 6 | 0,297 | 0,094 | 87,55 |

- Üç ilk host örneği **4,65–4,71 GiB** kullanılabilir fiziksel RAM, **%20–24** CPU ve yaklaşık **183,80 GiB** kanıt diski rezervi gördü. Testin kendi açılış/kapanış RAM’i **4,13 / 4,04 GiB**. Test kabul başlangıcı **2,5 GiB**, izleyici rezervi **1,5 GiB**. [Host ön denetimi](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma31-0bb07fc0cf3248e59c5e3a5241a4a8b1/host-preflight.json)
- Tek Windows Job Object içinde **768 MiB** process/job commit, **1** aktif süreç, **%6,25** host CPU hard cap. Watchdog üst sınırı **45 sn** ve örneklemeli **128 MiB**. Son örnekte önceki tanı ve test dosyalarını içeren QA ağacı **35,98 MiB**. [Job Object ön denetimi](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma31-0bb07fc0cf3248e59c5e3a5241a4a8b1/job-preflight.json) · [Yürütücü](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma31-0bb07fc0cf3248e59c5e3a5241a4a8b1/run.py)
- Son test süreci tepe working set **87,55 MiB**, tepe private commit **72,13 MiB**, CPU **34,98 sn**. Pytest **31,12 sn**, harness **34,59 sn**. Bunlar fake yürütülen Windows testlerine ait.
- Fixture closure, test düğümleri ve dış servis işaretleri kontrol edildi. Eklenti otomatik yükleme, paralel ve cache kapalı. Audit sayacı ağ, subprocess ve izinsiz dosya için **0 / 0 / 0**. Guard hata dalları ayrı yapay audit olaylarıyla doğrulandı. Gerçek motorlar, doğrudan daemon lifecycle ve canlı DB/Redis regresyonu **BLOCKED**.
- İlk Windows mock executable testi, yol ve descriptor stat semantiğini karıştırdı; fake pin descriptor kanıtına bağlandı. Sonraki yanlış timeout fixtürü fake süreyi ilerletmediği için watchdog durdurdu. Deterministik zaman uygulanınca hem cleanup kapısı hem tam regresyon geçti. [İlk tanı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma31-0bb07fc0cf3248e59c5e3a5241a4a8b1/prep-windows-stat.txt) · [Watchdog kaydı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma31-0bb07fc0cf3248e59c5e3a5241a4a8b1/prep-fake-clock.json)
