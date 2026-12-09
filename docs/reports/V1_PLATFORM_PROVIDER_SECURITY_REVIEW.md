# AğNöbet v1.0 — Phase 4M-A3.1 platform sağlayıcısı güvenlik incelemesi

3 Aralık 2026 · Kapsam kaynak kodu, statik ve sentetik kabul. Gerçek motor pilotu için ayrı onay ve etkin platform kanıtı gerekiyor. [Pilot hazırlığı](V1_PHASE_4MA32_RUNTIME_PILOT_READINESS.md)

## Komut sınırı ve kimlik

- Gerçek taşıyıcı, mutlak `docker` binary yolu, SHA-256 pini, root sahipliği, link kontrolü, güvenilen üst dizinler ve yerel Unix socket kimliği ister. Binary ve socket stat kimliği işlem öncesi ve sonrasında kontrol edilir. Docker context dosyası veya ambient PATH üzerinden executable seçimi yapılmaz. `--host unix://…` ve özel, boş `--config` kullanılır. Alt süreç ortamı `LANG`, `LC_ALL` ve sabit `PATH` ile sınırlıdır. Docker, dinamik yükleyici ve seçili WSL/context override değişkenleri reddedilir.
- Liste argv, `shell=False`, `close_fds=True`, POSIX özel süreç oturumu ve kapalı stdin kullanılır. Stdout ve stderr birlikte **128 KiB** bütçeye tabidir. Stderr üst katmana aktarılmaz. Timeout, taşma ve iptalde CLI süreç grubu durdurulur ve ana CLI beklenir. Container cleanup, tam ID ve sahiplik doğrulamasından geçen ayrı bir daemon işlemidir.
- LocalDockerTransport için gerçek izin listesi `version`, `info`, digest ile `image inspect`, tam ID ile `container inspect` ve sabit filtreli `container ls` ile sınırlıdır. Create/start/wait/kill/rm geçişleri sentetik transport ile sınandı. Gerçek taşıma Windows hostta doğrudan çalışmaz. Docker Desktop için WSL/VM namespace ve host köprüsü ayrı kapıdır.
- Docker server sürümü, daemon ID, Linux modu, rootless işaretleri, varsayılan runtime, cgroup driver/sürüm, controller seti ve Docker HostConfig limit kabiliyeti denetlenir. Container politikası kendi inspect verisinden doğrulanır. Tam ID, run/capture etiketi, nonce, image config ID ve digest sahipliği bağlar. Start öncesi imaj tekrar okunur. A2’nin mount, network, cihaz, rootfs, kullanıcı, capability, restart ve CPU/RAM/PID kontrolleri aynı kod üzerinden çalışır.

[Taşıma kodu](../../apps/ingest/src/agnobet_ingest/docker_transport.py) · [Platform sağlayıcısı](../../apps/ingest/src/agnobet_ingest/docker_platform.py) · [A2 motor adaptörü](../../apps/ingest/src/agnobet_ingest/docker_sequential.py) · [Docker SystemInfo şeması](https://docs.docker.com/reference/api/engine/version/v1.57/schemas/SystemInfo/)

## Cgroup ve kaynak serbestliği

Native okuma, daemon host namespace’inde sabit `/proc`, `/sys/fs/cgroup` köklerine dayanır. `mountinfo` içindeki procfs ve unified cgroup2 mount’ları doğrulanır. Running inspect’ten alınan pozitif PID’nin `/proc/<pid>/cgroup` üyeliği tam ID’den türetilen `system.slice/docker-<id>.scope` veya `docker/<id>` yoluyla eşleşmeli. Cgroup `procs` üyeliği, süreç başlangıç tikleri, ikincil Docker inspect ve tekrar okunan üyelik PID tekrar kullanımına karşı bağlanır. Dizinler bileşen bazında dirfd ve `O_NOFOLLOW` ile açılır. Serbest path, link, üst dizin geçişi ve beklenmeyen cgroup biçimi kabul edilmez.

| Kanıt | Varsayılan beklenti |
| --- | --- |
| `memory.max` | **536.870.912 bayt** |
| `memory.swap.max` | **0 bayt**. Docker HostConfig `MemorySwap` toplamı `Memory` ile eşit. |
| `cpu.max` | **100.000 / 100.000 µs** ve A2’deki fractional kota dönüşümü. |
| `pids.max` | **64** |
| Kaynak serbestliği | Tam ID ile all-state listede yokluk, cgroup yolunun fiziksel yokluğu ve scratch/bind için güvenilen storage sağlayıcısının olumlu kanıtı. |

Eksik dosya, sınırsız `max`, PID sapması, yanlış limit, tanımsız mount/kota veya kalan kaynak başarılı run üretmez. Canlı native dosya sistemi ve gerçek storage kanıtı bu fazda yürütülmedi. [Docker cgroup çalışma metrikleri](https://docs.docker.com/engine/containers/runmetrics/) · [Linux cgroup v2 dokümantasyonu](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html)

## Rezervasyon, durum ve cleanup

Daemon’a özgü, önceden sağlanmış özel lease kökünde kalıcı `provider.lock` işletim sistemi kilidi ile açılır. Native yerel taşıma için kök daemon ID hash’ine bağlı kanonik Linux yolu olmak zorunda. A2 ayrı atomik run/engine lease’i ve fsync edilmiş girişim/ID kaydını kullanır. Lock inode’u, boyutu ve mtime ile A2 lease dizininin kimliği tekrar denetlenir. Değişiklikte `platform.quarantine` yazılır. Stale lease karantinasını yeni bir proses otomatik devralmaz. Test, tek Python sürecinde bağımsız iki Windows dosya tanıtıcısının aynı lease üzerinde çakışmasını gösterdi. İki ayrı Python prosesi ile gerçek host kabulü bekliyor.

| Geçiş | Kabul koşulu ve kayıt |
| --- | --- |
| CREATED → INSPECTED | Çok alanlı sahiplik, imaj ve oluşturulmuş state. Başarısız create yanıtında belirsiz ID karantinada kalır. |
| POLICY_VERIFIED → STARTED | Taze inspect/HostConfig, image readback, mount/kota ve host/VM admission. |
| RUNNING | İkinci inspect, cgroup gerçek değerleri ve çalışan PID; ölçüm penceresinde kaynak uygunluğu. |
| EXITED_OBSERVED | Inspect exit durumu gözlenir. A2, zero exit ile wait/inspect eşliğini ve OOM/error yokluğunu doğrular. |
| CLEANUP_PENDING → REMOVED | Taze sahiplik kanıtı ile tam ID’ye limitli işlem. Zorlamalı rm kullanılmaz. Kaynak kapısı cleanup’ı engellemez. |
| RESOURCE_RELEASED → EVIDENCE_VERIFIED | Cgroup ve scratch yokluğu, dosya hash/NDJSON doğrulaması. Sonra Zeek; birleşik teslimi A2/A hattı yayımlar. |

Lifecycle kayıtları sağlayıcıda run ID, engine, tam ID ve monotonik zamanla tutulur. Kalıcı crash kaydı A2 lease ve girişim dosyalarıdır. Etkin bir daemon için kalıcı ve dayanıklı lifecycle kayıt deposu A3.2 kabulüne dahildir. [Sentetik sonuçlar](V1_PLATFORM_PROVIDER_ACCEPTANCE_MATRIX.md)

## Açık riskler

- **P0** Docker Desktop/WSL için doğrulanmış yerel namespace taşıması, host/VM örneklerinin kimlik ve ortak saat bağı, daemon ACL ve gerçek çıktı byte/inode kota okuyucusu gerekir. `StorageVerifier` arayüzü bu kanıtı şart koşar ve varsayılan başarılı bir sağlayıcı sunmaz.
- **P0** Kernel uygulaması, gerçek Docker inspect şeması ve cgroup temizliği makine üzerinde kabul bekliyor. Gerçek mutasyon komutları kaynak ve kullanıcı onayı kapısından geçmeden taşıma katmanında açılmaz.
- **P0** Aynı kullanıcı ya da daemon yöneticisinin güvenilen kökü değiştirebildiği bir yerleşimde dosya kilidi yeterli sayılmaz. Ayrı ACL, ortak lease ve süreç ölümü/karantina davranışı gerçek platformda sınanmalı.
- **P1** Çok hızlı motor bitişi, PID ve cgroup kanıtı elde edilemezse run’ı durdurur. WSL mount eşlemesi ve kısa/boş Zeek çıktısı Pilot profili için doğrulanmalı.
- **P2** Uzun koşumda kabul edilmiş kota, disk kullanım ve log saklama süresi gerçek iş yükü altında ölçülmeli. OS PID group kapatma davranışı bu fazda fake süreçlerle doğrulandı.
