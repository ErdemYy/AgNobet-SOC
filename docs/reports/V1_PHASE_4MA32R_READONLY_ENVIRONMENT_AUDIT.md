# AğNöbet v1.0 — Phase 4M-A3.2-R salt okunur ortam denetimi

**V1 PHASE 4M-A3.2-R COMPLETED WITH UNVERIFIED PLATFORM GATES** · 3 Aralık 2026 (TRT, UTC+03:00)

**Admission FAIL.** `RUNTIME_PILOT_ALLOWED = FALSE` ve `REAL_QUOTA_ACCEPTED = FALSE`. Windows host ve yerel Docker Desktop daemon gözlemlendi. İmzalı guest kimliği, guest kaynakları ve gerçek byte/inode enforcement doğrulanamadı.

## Yetki ve başlangıç durumu

Kullanıcı, salt okunur yerel incelemeyi ve beş Türkçe rapor ile repo dışı kanıt dosyalarını açıkça onayladı. Komut kapsamı Windows sayaçları, WSL listelemesi, sabit Docker Linux named pipe üzerinden seçili metadata, kaynak kod, geçmiş QA ve SHA-256 ile sınırlı tutuldu. Docker ve WSL yaşam döngüsü, ayarlar, mount/kota yapılandırması, lease edinimi, canlı servis işlemleri, motor yürütme, paket yakalama/replay, ağ taraması, ingestion ve Git yayınlama kapsam dışında kaldı.

| Faz | Kayıtlı durum |
| --- | --- |
| 4M-B | ACCEPTED · 56 PASS |
| 4M-A | IMPLEMENTED · 134 PASS |
| 4M-A2 | IMPLEMENTED · 185 PASS |
| 4M-A3.1 | IMPLEMENTED · 273 PASS |
| 4M-A3.2-P | ACCEPTED · 336 PASS ve ayrı tarihsel TWO-PROCESS VERIFIED |
| 4M-A3.2-R | Salt okunur gözlem ve kapı kararı |
| 4M-A3.2 gerçek pilot | PENDING |
| Tam 4M, 4K-T, 4G, 5C | BLOCKED |
| 4N ve 4O | Başlatılmadı |
| Resmî yerel v1.0 ve production | NO-GO |

Dokuz istenen önceki rapor, `docker_platform.py`, `docker_transport.py`, `docker_sequential.py`, `sequential.py`, `runtime_bridge.py`, `runtime_quota.py`, `runtime_lease.py`, `cli.py` ve ilgili QA kayıtları incelendi. Geçmiş test sayıları bu fazda yeniden ölçülmedi. [A3.2-P hazırlığı](V1_PHASE_4MA32P_RUNTIME_PREPARATION.md) · [Kabul](V1_RUNTIME_BRIDGE_QUOTA_LEASE_ACCEPTANCE.md) · [Güvenlik incelemesi](V1_RUNTIME_PREPARATION_SECURITY_REVIEW.md)

## Windows kaynakları

| Kaynak ve saat | Fiziksel toplam | Kullanılabilir | Commit / limit | CPU | C: boş |
| --- | ---: | ---: | ---: | ---: | ---: |
| İlk Windows CIM · 18:42:57 | 15,25 GiB | 2,23 GiB | 21,48 / 25,60 GiB | %22 | 173,97 GiB |
| Açılış kanıtı, Windows CIM · 18:44:57 | 15,25 GiB | 2,34 GiB | 21,46 / 25,60 GiB | %13 | 173,94 GiB |
| Ürün `WindowsHostProbe` · 18:46:47 | 15,25 GiB | 1,94 GiB | 21,87 / 25,60 GiB | %15,09 | 173,65 GiB |
| Kapanış, Windows CIM · 18:50:31 | 15,25 GiB | 2,33 GiB | 21,35 / 25,53 GiB | %11 | 178,09 GiB |

Windows build 26300, 16 mantıksal CPU, gözlenen host boot zamanı 24 Kasım 2026 14:25:53 TRT. Host adı kanıta özetlenerek yazıldı. Açılış örneğinde `Docker Desktop` süreçleri yaklaşık 453 MiB, `com.docker.backend` süreçleri 247 MiB toplam working set gösterdi. Ayrı `vmmemWSL` working set yaklaşık 575 MiB ve süreç private bytes yaklaşık 2,41 GiB. Süreç working set toplamları ortak sayfaları içerebilir. `vmmemWSL` sayaçları guest `MemAvailable` ölçümü yerine kullanılamaz.

## Docker Desktop ve WSL

- Etkin bağlam `desktop-linux`. Belirli yerel endpoint `npipe:////./pipe/dockerDesktopLinuxEngine`. Docker istemci ve sunucu 29.9.3, işletim sistemi Docker Desktop/Linux, daemon ID `73b04161…7824`. Tam ID repo dışı kanıtta.
- WSL listelemesinde `docker-desktop` dağıtımı `Running` ve sürüm 2. Docker kernel `6.18.58.1-microsoft-standard-WSL2`. Daemon `cgroupfs` / v2, `runc`, seccomp ve cgroup namespace bildiriyor. `SecurityOptions` alanında rootless işareti görülmedi. Daemon bellek toplamı 7.927.095.296 B (7,38 GiB) ve 16 CPU. Bunlar daemon görünümündeki kapasite.
- Sınırlı `docker info` alanları A3.1 için memory, swap, CPU CFS ve PID limit kabiliyeti gösterdi. Guest `cpu/memory/pids` controller listesi, PID/cgroup/mount namespace inode kimlikleri, guest boot UUID, WSL instance UUID, writable scratch disk alanı, `/proc/meminfo` ve efektif CPU limitleri doğrulanamadı. `WSL_GUEST_UNVERIFIED`.
- Windows boot zamanı ve karma host adı canlı yerel gözlemdir. Köprü sözleşmesinin host boot UUID’si ve daemon–guest bağının karşılıklı pin’leri için ayrı kanıt gerekir. Çalışan dağıtımın listelemeden sonra durması halinde guest komutu tekrar başlatabileceğinden guest komutu yapılmadı. Güvenilir collector kaydı da bulunamadı. [Docker WSL 2 mimarisi](https://docs.docker.com/desktop/features/wsl/)
- `RuntimeBridge` eş kimlik pin’leri ve tek kullanımlık nonce, en az 32 bayt anahtarla HMAC, iki saniyelik challenge ve beş saniyelik geçerlilik kullanır. `assess_pilot` bağımsız ölçümlerin en fazla beş saniye yaşında ve iki saniye ayrık olmasını bekler. Windows ve Docker sorguları zaman damgalı olsa da ortak imzalı örnek bulunmadığından bu kapı geçilmedi. A3.1 yerel taşıması Linux Unix socket ister ve Windows named pipe’ı desteklemez. A3.1 doğrulaması Docker Desktop ile doğrudan native cgroup kaynağını reddeder. Gerçek `WindowsHostProbe` çalıştırıldı. Guest/lease/quota sağlayıcıları statik olarak gözlenen verilerle karşılaştırıldı. [Platform sağlayıcı](../../apps/ingest/src/agnobet_ingest/docker_platform.py) · [Transport](../../apps/ingest/src/agnobet_ingest/docker_transport.py) · [Köprü](../../apps/ingest/src/agnobet_ingest/runtime_bridge.py)

## Lease ve CLI

`LeaseScope.slot` daemon ID’nin SHA-256 değerinden hesaplanır. Ürün tarafında gerçek daemon’a pin’li kanonik root ve anahtar provizyonu doğrulanamadı. A3.2-P `lease-race/slots` altındaki QA slotu reparse point değildi ve sentetik daemon’a bağlıydı. Tarihsel journal aktif ve launch pending, container ID boş, owner PID 11436 artık görünmüyor. Süreç başlangıç alanı dolu, run UUID ve nonce biçimi geçerli, `lease.quarantine` var ve `*.pending` yok. Bu kontrollü crash kalıntısıdır. HMAC doğrulaması, OS lock alma ve release bu fazda yapılmadı. Tarihsel Job kaydı iki bağımsız worker’ı, iki çıkışı ve kapanışta sıfır etkin süreci doğruluyor. A/B dışlama, bariyer, normal release ve crash karantina sırası gözlendi. Bu kayıt gerçek pilot orphan’ı veya canlı release kanıtı sayılmaz. [Lease kodu](../../apps/ingest/src/agnobet_ingest/runtime_lease.py)

Gerçek CLI girişinde olmayan bir dosya adı ile `--engine-mode sequential` seçildi. Dosya yazımı, ağ ve alt süreç denetim kancasıyla korunan son koşu, sıfır engel kaydı ile çıkış 3 ve `sequential_runner_unavailable` verdi. İlk denetim kancası ayrıca yerel hostname okumasını engelledi. Son koşu sadece o yerel okumaya izin verdi. Ürün çalıştırma kapısı ve varsayılan paralel seçim kaynakta doğrulandı.

## Koruma ve izlenebilirlik

Açılış 18:44:56–18:45:12 TRT, kapanış 18:50:30–18:50:36 TRT. `main` ve HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`, boş index ve Git kapsamındaki 1.028 dosyanın SHA-256 özeti eşleşti. Bunların 83’ü daha önce değişmiş veya izlenmeyen dosyaydı. A3.2-P tarihsel çalışma ağacı tabanındaki 74 dosya da eşleşti. Yalnız beş rapor eklendi. 25 tam container ID’si, 24 ağ kimliği, 48 volume katalog kimliği, iki servis container metadata kaydı, iki rollback volume, sekiz model ve iki şifreli yedek eşleşti. [Önce/sonra karşılaştırması](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32r-readonly-20261203/comparison.json)

RC2 ZIP `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277` ve Golden PCAP `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa`. PCAP yalnız hash için okundu. PostgreSQL 17.6 / Alembic `0011` ve Redis 8.4.8 / R9C geçmiş servis kanıtıdır. Bu fazda PostgreSQL ve Redis için seçili Docker container metadata okundu.

Denetim komutları `Get-CimInstance`, `Get-Process`, `Get-FileHash`, `wsl --list --verbose`, `docker context show/inspect`, sabit named pipe üzerinden `docker version/info/ps`, `container/network/volume inspect`, `network/volume/image ls`, `image inspect` ve kapanmış bir zaman aralığıyla `docker events`. Geçmiş loglar allowlist alanlarıyla süzüldü. Git komutları `--no-optional-locks` ile `branch`, `rev-parse`, `diff` ve `ls-files`. İmaj ve container inspect çıktılarında gerekli alanlar seçildi. Tam inspect, credential ve secret kaydedilmedi.

[Repo dışı QA dizini](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32r-readonly-20261203) · [Gözlem matrisi](V1_REAL_PLATFORM_OBSERVATION_MATRIX.md) · [Kota](V1_QUOTA_CAPABILITY_AND_GAPS.md) · [Envanter](V1_DOCKER_INVENTORY_RECONCILIATION.md) · [Pilot kararı](V1_PHASE_4MA32_REAL_PILOT_DECISION.md)

