# AğNöbet Docker güvenli yeniden açılış hazırlığı

**V1 DOCKER RESTART BLOCKED — INSUFFICIENT SAFETY EVIDENCE**

4 Aralık 2026 TRT · `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5` · Kanıt dizini `%LOCALAPPDATA%/AgNobet/v1-docker-restart-audit/0dee15cf44ec4b529cc3a0307d0932b1`.

## Yerel gözlem

Yedi Windows örneğinde Docker Desktop, backend ve dockerd süreçleri görünmedi. Linux named pipe mevcut değildi. WSL hizmeti gözlendi, örneklerde `vmmemWSL` görülmedi. Kullanıcının kapanış çevresindeki 2 GB → 700 MB gözlemi ayrı bir zaman penceresine ait. WSL dağıtımına komut gönderilmedi ve guest sayaçları güncellenmedi.

İstemci dosyalarında kayıtlı context `desktop-linux`, hedef `npipe:////./pipe/dockerDesktopLinuxEngine`. Docker Desktop ayar dosyasında `AutoStart=False`, `EngineTypeWindows=wsl2` ve şema sürümü 48 kayıtlı. Bu dosya container restart ayarlarını içermez. %LOCALAPPDATA% altındaki Docker WSL data ve sistem VHDX dosyaları sırasıyla 39,27 GiB ve 96 MiB. Son yazım saatleri yaklaşık 18:23:21 TRT. Bu gözlem dosya düzeyindedir. Daemon kimliği, fiilî data root, disk içi boş alan, mevcut ağ ve volume kimlikleri taze doğrulanmadı.

## Kaynak ölçümü ve açılış senaryosu

| Sayaç | 4 Aralık 18:45 TRT, yedi örnek |
| --- | --- |
| Windows görünür toplam fiziksel RAM | 15,25 GiB |
| Kullanılabilir RAM | 7.766–7.788 MiB, yaklaşık 7,58–7,61 GiB |
| Commit / limit | Yaklaşık 10,99–11,01 / 21,54 GiB |
| Commit headroom | Yaklaşık 10,53–10,55 GiB |
| CPU | 16 mantıksal işlemci, %6–18 |
| C: boş | Yaklaşık 177,93 GiB |

3 Aralık eşlenik gözlemde Windows kullanılabilir RAM Desktop kapalıyken **6,28–6,39 GiB**, açılıştan sonra **3,37–3,57 GiB** idi. Bu, o pencerede yaklaşık **2,7–3,0 GiB** kullanılabilir RAM düşüşü gösteriyor. Aynı etki tekrarlanırsa bugünkü kapalı taban yaklaşık **4,6–4,9 GiB** bırakır. Bu koşullu senaryo için eşzamanlı container yükü, açılış tepesi, AFET360 davranışı ve güncel VM bütçesi bilinmiyor. Kullanıcının VmmemWSL farkı tek süreç gözlemi ve bu host farkına eklenemez. Kapalı host ölçümü kabul için bağımsız post-start örneği yerine geçmez. [3 Aralık kaynak kanıtı](V1_PHASE_4MR_RUNTIME_ACCEPTANCE.md)

| Kapı | Ayrı onay sonrası gerçek admission | Bugünkü karar |
| --- | --- | --- |
| Tek motor | Host başlangıç ≥4 GiB ve çalışma sırasında ≥3 GiB, commit headroom ≥1 GiB, CPU ≤%75 ve en az 4 mantıksal CPU. İmzalı guest ölçümünde VM toplamı ≥3 GiB, rezervasyon sonrası kullanılabilir ≥2 GiB, host/guest scratch rezervi ≥2 GiB. | BLOCKED · Taze guest, efektif cgroup v2, hard byte/inode kota, image digest/config ID, daemon/guest pin'i ve lease/sahiplik kanıtı açık. |
| Tam 4M | Başlangıçta host kullanılabilir ≥6 GiB. Controller'ın bağımsız üç örneğinde de eşik, CPU koşulları, Linux ve ≥4 daemon CPU, VM toplam ≥3 GiB, guest kullanılabilir ≥3 GiB ve disk ≥2 GiB. Ardından controller'ın bağımsız izolasyon ve kimlik kapıları. | BLOCKED · Tahmin bu eşiğin altında, taze controller kabulü yok. |

Pilotun tarihsel planı motor başına 512 MiB, 1 vCPU, 64 PID, 120 saniye ve swap kapalı. Bu değerler gerçek host tüketimi ölçümü sayılmaz. A3.1 Linux Unix socket taşıması ve Docker Desktop named pipe arasında güvenilir guest bağı eksik. A3.2 imzalı örnek, challenge, kısa geçerlilik ve namespace pin'leri ayrıca doğrulanmalı. [Pilot kararı](V1_PHASE_4MA32_REAL_PILOT_DECISION.md) · [Platform kanıtı](V1_PHASE_4MA32R_READONLY_ENVIRONMENT_AUDIT.md)

## Etki ve koruma

3 Aralık'ta Desktop açılışında AğNöbet PostgreSQL ve Redis'in otomatik başladığı gözlendi. 4 Aralık yerel logları her ikisi için stop istekleri ve ardından ayrı daemon yükleme ve kapanış zamanları içeriyor. Kalıcı manuel stop bayrağı doğrulanamadı. AFET360'ın beş tarihsel container'ında restart policy belirsiz. Taşınan risk diğer projenin veri volume'üne yazı, I/O ve bellek rekabeti, port çakışması veya kesintidir. Önceki 25 container, 24 ağ ve 48 volume güncel sayı sayılmadı. [Tam risk matrisi](V1_DOCKER_CONTAINER_RESTART_RISK_MATRIX.md)

Docker, WSL, container, canlı servis ve motor işlemi yürütülmedi. Başlangıç ve kapanışta HEAD ve boş index eşleşti. Başlangıçtaki 1.064 kaynak dosyası byte düzeyinde aynı kaldı. RC2, Golden PCAP, sekiz model ve iki şifreli yedek 12/12 SHA-256 eşleşmesi verdi. Repo değişikliği dört yeni raporla sınırlı. [Açılış karar kaydı](V1_DOCKER_START_APPROVAL_DECISION.md)
