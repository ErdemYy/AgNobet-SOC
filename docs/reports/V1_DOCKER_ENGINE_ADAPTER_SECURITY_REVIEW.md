# AğNöbet v1.0 — Docker motor adaptörü güvenlik incelemesi

3 Aralık 2026 · Sahiplik, sıralı yürütme ve fail-closed davranış mock kabulünde doğrulandı. Gerçek daemon ve kernel kabulü Phase 4M-A3 kapsamındadır. [Kabul matrisi](V1_DOCKER_ENGINE_ADAPTER_ACCEPTANCE_MATRIX.md)

## Sahiplik ve lifecycle

- Create öncesinde özel ortak lease ve fsync edilmiş girişim kaydı. Container adında sabit engine, run UUID ve aşama nonce değeri. Etiketler bunlara PCAP SHA’yı bağlar. Container ID için yalnız 64 karakter küçük harf hex kabul edilir. Docker inspect’te kimlik, ad, zorunlu etiketler, config image ID ve pin’li image referansı aynı anda eşleşmelidir.
- Sahiplik ve yapılandırma denetimi create ile start arasında çalışır. Start sonrası running durumu ve cgroup geri okuması gerekir. `wait` çıktısı, inspect’teki exit, PID, hata/OOM ve restart durumuyla karşılaştırılır. Çıkış kodu sıfır ise çıktı incelemeye gider.
- Kill ve rm yalnız bilinen tam ID’yi hedefler. Her mutasyon için yeni sahiplik kontrolü yapılır. Kill sonrası rm öncesinde yeniden `inspect` çağrısı yapılır. Sahiplik kanıtı kaybolursa kalan işlem durur. Silme `--force` kullanmaz. Kaynak serbestliği doğrulanmadan lease bırakılmaz.
- Create yanıtı eksik veya kısa kimlik dönerse, create sırasında iptal olursa ya da temizlik doğrulanamazsa lock kalır. Süreç aniden ölürse kalıcı lock ve eldeki girişim/ID kaydı sonraki koşumu engeller. Orphan taraması yalnız etiketli kaynakları arar. Otomatik sahiplenme, adla cleanup ve prune akışları mevcut değildir. Ortak lease kökü tüm işbirliği yapan yerel süreçler için aynı olmalıdır.
- `analyze_sequential` iki motor kabulünden sonra atomik teslim yayımlar. Adaptör, doğrudan kullanım yolunda da Suricata çıktısını Zeek öncesinde yeniden doğrular. Restore veya ayrı run altında aynı hash’e ait farklı run ID’leri normalizer’ın var olan UUID türetim sözleşmesini izler.

## Kaynak ve mount doğrulaması

| Kapı | Tasarım |
| --- | --- |
| CLI sınırı | Liste argv ve sabit fiiller. `shell=False`. Kontrol çağrısı başına en çok 10 sn, motor bütçesi 120 sn. Cevap bütçesi 128 KiB. Fake transport gözlenen çağrıları doğrular. Gerçek transport için timeout, stderr sınırı ve CLI child reaping zorunlu. |
| Docker HostConfig | `Memory=536870912`, `MemorySwap=536870912`, `CpuPeriod=100000`, `CpuQuota=100000`, `NanoCpus=0`, `PidsLimit=64`. `--memory-swap` değeri memory ile aynı olduğunda swap kapalıdır. CFS kota/dönem oranı CPU sınırıdır. |
| Cgroup v2 | Sahibi doğrulanan çalışan container için `memory.max`, `memory.swap.max`, `cpu.max` ve `pids.max` sayıları kodda beklenen değerlerle karşılaştırılır. HostConfig tek başına kernel kanıtı sağlamaz. |
| Daemon policy | `network=none`, read-only root, Suricata `998:998`, Zeek `65534:65534`, `cap-drop=ALL`, no-new-privileges, private IPC, restart yok, Docker log driver `none`, healthcheck devre dışı. İmaj `VOLUME` bildirimleri reddedilir. |
| Mount | Tam üç izole bind. `/input` ve `/agnobet` salt okunur. `/output` yazılabilir kota alanı. Non-recursive ve private propagation denetlenir. Beklenen kaynaklar, hem HostConfig hem gözlenen mount listesi ile eşleştirilir. |
| Dosya ve scratch | 32 MiB scratch bütçesi, ayrı /dev/shm ve tmpfs payları. Çıktı için 8 MiB/dosya ve 16 MiB/motor, 10.000 kayıt/motor. Yazarken byte/inode kotası ve daemon yol eşlemesi güvenilen platformun şartıdır. Yerel parser sonradan dosyayı ayrıca denetler. |

[Docker create bayrakları](https://docs.docker.com/reference/cli/docker/container/create/) · [Docker cgroup kaynak sınırları](https://docs.docker.com/engine/containers/resource_constraints/) · [Docker bind mount semantiği](https://docs.docker.com/engine/storage/bind-mounts/) · [Moby mount alanları](https://raw.githubusercontent.com/moby/moby/master/api/types/mount/mount.go)

## Açık riskler

- **P0** Ürün CLI’sına bağlanabilir yerel, pin’li daemon transport’u ve gerçek hard-limit/kota sağlayıcısı henüz yok. Fail-closed CLI kapısı bu fazın kabul şartıdır.
- **P0** Docker Desktop/WSL bind kaynak eşlemesi, gerçek inspect JSON alanları, cgroup, namespace ve daemon geri dönüşleri gerçek platformda kanıt bekliyor. Sınırlı dosya doğrulaması çalışma anı disk kotasının yerine geçmez.
- **P0** İşbirliği yapmayan daemon istemcilerine karşı daemon erişim yalıtımı gerekir. Süreç çökmesi sonrası kalıcı lease operatör incelemesi gerektirir. Gerçek orphan/recovery senaryoları test edilmelidir.
- **P1** Çok hızlı biten motor, running aşamasında cgroup kanıtı elde edilemezse reddedilir. A3, çok kısa çalışma ve cgroup gözlem yarışını kapsamalı.
- **P1** Gerçek NDJSON türleri, runtime imajlarının repository digest erişilebilirliği, sürüm doğrulaması ve Zeek’in seyrek/yok çıktı biçimleri açık.
- **P2** Ek hash kontrollerinin zaman ve disk okuma maliyeti gerçek iş yükünde ölçülmeli. Dizin kaydı ve kilit davranışının enerji kesintisindeki dayanıklılığı ayrı kanıt gerektirir.
