# AğNöbet v1.0 — Gerçek platform gözlem matrisi

3 Aralık 2026, TRT. Saatler gözlemin veya belirtilen tarihsel kanıtın zamanını gösterir. **UNVERIFIED** bir kanıt açığıdır. Bir satırın PASS olması ilgili alt gözlemle sınırlıdır. Gerçek admission **FAIL**.

| Kontrol | Beklenen | Gözlenen | Kaynak | Saat TRT | Kanıt tipi | Sonuç | Açıklama |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OBS-01 | Zaman damgalı Windows snapshot | Build, host özeti, boot zamanı, CPU/commit/disk ve süreç ölçümü kayıtlı | before.json, windows-provider.json | 18:44:57, 18:46:47 | Canlı salt okunur | PASS | Windows host sayaçları ve ürün probe’u çalıştı. |
| OBS-02 | Yerel bağlam ve endpoint | desktop-linux ve Linux named pipe, Docker override değişkeni yok | context show/inspect ve pipe listesi | 18:43, 18:44:57 | Canlı metadata | PASS | Docker sorguları explicit yerel endpoint ile sınırlandı. |
| OBS-03 | Docker daemon kimliği | Sabit daemon ID; Engine 29.9.3, Docker Desktop/Linux | before.json, after.json | 18:44:57, 18:50:32 | Canlı metadata | PASS | Yerel daemon bağı ve tekrar ölçümü. |
| OBS-04 | Docker Desktop backend | Microsoft WSL2 kernel ve çalışan v2 dağıtımı | docker info, WSL listesi | 18:44:57 | Canlı metadata | PASS | Backend gözlemi. |
| OBS-05 | WSL dağıtım durumu | docker-desktop Running, v2 | wsl --list --verbose | 18:44:57 | Canlı metadata | PASS | Dağıtım durumu listelendi. |
| OBS-06 | Guest boot ve instance UUID | Guest boot ve instance pin’i elde edilemedi | WSL metadata, runtime_bridge.py | 18:44:57 | Canlı + statik | UNVERIFIED | WSL_GUEST_UNVERIFIED. |
| OBS-07 | VM ile PID/mount/cgroup namespace bağı | Sabit daemon, imzalı guest bağ ve namespace pin’leri eksik | docker info, runtime_bridge.py | 18:44:57 | Canlı + statik | UNVERIFIED | Nonce ve HMAC yalnız önceki mock kabulde değerlendirildi. |
| OBS-08 | cgroup v2 ve gerekli controller’lar | Daemon cgroupfs/v2, CFS, mem/swap/PID flags; gerçek guest controller tablosu eksik | before.json, events-and-provider.json | 18:44:57, 18:45:43 | Canlı Docker metadata | UNVERIFIED | Daemon v2 gözlemi var. cpu/memory/pids guest readback açık. |
| OBS-09 | Host RAM eşikleri | 1,94–2,34 GiB gözlendi; 4 GiB pilot ve 6 GiB lab eşiği altında | CIM, WindowsHostProbe | 18:42:57–18:46:47 | Canlı ölçüm | FAIL | Commit payı ayrı ölçüldü. Kullanılabilir RAM kapısı başarısız. |
| OBS-10 | Guest RAM ve CPU kaynakları | Daemon 7,38 GiB ve 16 CPU bildiriyor; guest MemAvailable ve efektif limit eksik | docker info | 18:44:57 | Canlı dolaylı ölçüm | UNVERIFIED | Taze imzalı guest ölçümüne ihtiyaç var. |
| OBS-11 | Backing filesystem ve mount kimliği | overlayfs, containerd snapshotter ve Windows’ta VHDX adları | docker info, Windows dosya metadata | 18:44:57–18:46 | Canlı metadata | UNVERIFIED | Guest filesystem UUID, mount ID/seçenekleri ve scratch disk alanı eksik. |
| OBS-12 | Hard byte/inode kota kabiliyeti | Kernel/daemon adı gözlendi; quota feature ve domain okunamadı | docker info, kota raporu | 18:44:57 | Canlı + statik | UNVERIFIED | Kernel kota desteği bağlanamadı. |
| OBS-13 | Hard quota ayarı | Hedef motor mount ve pozitif hard byte/inode kanıtı yok | runtime_quota.py, kota raporu | 18:44:57 sonrası | Statik ve kanıt incelemesi | UNVERIFIED | Gelecekteki mount scope ve ayrı domain doğrulanmalı. |
| OBS-14 | Hard quota enforcement | Gerçek byte/inode yazma reddi kanıtı yok | Kota raporu | 3 Aralık | Kanıt incelemesi | UNVERIFIED | Salt okunur gözlem enforcement ispatı sağlamaz. |
| OBS-15 | Gerçek lease ve orphan durumu | QA journal crash karantinası mevcut; gerçek daemon slot kökü doğrulanamadı | lease-observation.json, before.json | 18:46:13 | Salt okunur dosya + canlı metadata | UNVERIFIED | Sentetik daemon root, PID/start, UUID, nonce ve marker incelendi. Managed etiketinde sıfır. |
| OBS-16 | İki bağımsız proses geçmiş kabulü | İki doğrulanmış PID, normal release ve bariyer, crash ve karantina | two-process-result.json ve lease-observation.json | 18:33 tarihsel, 18:46:13 inceleme | Tarihsel Windows QA | PASS | 11436 ve 13576; çıkış 23/0, sıfır etkin proses. Yeni yarış yok. |
| OBS-17 | Geçmiş envanter farkının çözümü | AFET360 start ve güncel `StartedAt` eşleşiyor; eski satırlar yok | Geçmiş manifestler, proxy logu, before/after | 18:14–18:22 tarihsel, 18:47 inceleme | Geçmiş + güncel metadata | UNVERIFIED | INVENTORY_DELTA_UNRESOLVED. Güncel pencere ayrı karşılaştırıldı. |
| OBS-18 | Güncel container sahiplik tabanı | 25 tam ID, ad ve etiketler; sıfır `org.agnobet.sequential=v1` | before.json, after.json | 18:44:57, 18:50:32 | Canlı metadata | PASS | Katalog ve etiket tabanı. Etiketsiz kaynak için mülkiyet garantisi vermez. |
| OBS-19 | İmaj digest tabanı ve pilot pin’leri | Aday ID/RepoDigests kayıtlı; varsayılan iki runtime ref yok | docker image ls/inspect, config.py | 18:44:57, 18:50:32 | Canlı metadata + statik | UNVERIFIED | Pilot digest/config ID/binary sürüm eşliği açık. |
| OBS-20 | Ürün CLI kapısı | Çıkış 3, sequential_runner_unavailable, ağ/alt süreç/yazma denetimi temiz | cli-observation.json, cli.py | 18:47:51 | Yerel kontrollü CLI | PASS | Dosya girdisi olmayan kapı testi. |
| OBS-21 | RC2, Golden, modeller ve yedekler | İki beklenen SHA-256, sekiz model ve iki şifreli yedek eşleşti | before.json, after.json, comparison.json | 18:44:56–18:50:36 | SHA-256 | PASS | Tam hash ve model/yedek referans karşılaştırması. |
| OBS-22 | Denetim süresince canlı yan etki | Git ve çalışma ağacı, tam Docker kimlik tabanı, PostgreSQL/Redis container ve rollback metadata eşleşti | Komut kapsamı ve comparison.json | Açılış–kapanış | Salt okunur + önce/sonra | PASS | İki anlık gözlem ve yürütülen komutlarla sınırlı. |

