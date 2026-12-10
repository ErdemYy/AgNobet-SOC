# AĞNÖBET — Zeek Faz 3B: Docker/WSL Bellek Optimizasyonu ve Gerçek Zeek Motoru Kurtarma

**Tarih:** 2026-12-09
**Dal / HEAD:** `checkpoint/final-completion-phase1` / `4f1bfd5` (commit yapılmadı)
**Durum:** **HAZIR, ONAY BEKLİYOR.** Çözüm, kodu ve testleri hazır. Zeek gerçek motoru henüz **çalıştırılmadı**; bu raporda PASS yok.

## Özet

**Sorunun kaynağı Zeek değil, Docker Desktop altyapısı.**
- Faz 3'te ölçülen ~2,9 GiB'lık RAM düşüşünün ~0,85 GiB'i Docker Desktop'un Windows süreçlerinden, ~2,1 GiB'i WSL sanal makinesinden geliyor.
- Sanal makinedeki konteynerlerin payı yalnızca 47 MiB.

**Çözüm:** Docker Desktop hiç açılmadan, resmî `zeek/zeek:9.0.2` imajının digest'le doğrulanmış katmanlarından **ayrı ve küçük bir WSL2 dağıtımı** (`agnobet-zeek-9.0.2`) kurmak.
- Zeek bu dağıtımda ağsız, yetkisiz, salt okunur kök dosya sistemli bir sandbox'ta çalışır.
- Sınırlar: 512 MiB bellek, 1 CPU, 64 görev; loglar 16 MiB'lık tmpfs'e yazılır.
- `.wslconfig`, Docker ayarı, AFET360 veya başka bir uygulamaya dokunmak gerekmiyor.
- Güvenlik eşikleri değişmedi: 5,5 GiB Zeek kapısı, 2 GiB host rezervi, 1 GiB commit rezervi.

**Hazır olanlar:**
- Kök dosya sistemi oluşturucu, sandbox ve dağıtım ayarı: `sensors/zeek-wsl/`.
- Çalışma zamanı adaptörü: `deploy/professional-live/wsl_zeek.py`.
- 25 test: 24 geçti; 1 gerçek motor testi, dağıtım kurulu olmadığı için atlandı.
- Mevcut süitlerin tamamı geçti.

**Kurulum ve gerçek Zeek koşusu senin onayını bekliyor** (§9).

---

## 1. Gerçek bellek tüketim kaynakları

Kaynak: Faz 3 ölçümü, 9 Aralık 22:09–22:13. Üç ölçüm katmanı ayrı tutuldu ve iki kez sayılmadı.

| Katman | Ölçüm | Değer |
|---|---|---:|
| Windows: Docker Desktop süreçleri | 8 süreç (`com.docker.backend` ×2, `com.docker.build`, `Docker Desktop` ×5); çalışma kümesi toplamı | **~852 MiB** (özel bellek ~769 MiB) |
| WSL2 sanal makinesi (`vmmemWSL`) | Sanal makinenin host'taki çalışma kümesi: çekirdek, Docker'ın kendi servisleri (dockerd, containerd, Desktop iç servisleri) ve sayfa önbelleği. Konteynerler de bunun içinde. | **2.134 MiB**; 1 dakikada 1.942 MiB'ye geriledi |
| …bunun içindeki konteynerler | `docker stats`: redis 11,03 MiB + postgres 35,72 MiB | **47 MiB** (yukarıdaki satırın içinde, ayrıca sayılmadı) |
| Toplam | 852 + 2.134 | **~2,92 GiB** |
| Ölçülen düşüş | 7,79 → 4,90 GiB | **2,89 GiB** (toplamla örtüşüyor) |

**Diğer bulgular:**
- **Sanal makinenin belleği geri vermesi** yavaş ve sınırlı. İlk dakikada ~190 MiB geri döndü, boş RAM 5,28 GiB'de durdu. Gerisi Docker'ın sürekli çalışan servisleri ve çekirdek.
- **Resource Saver bu durumda işe yaramaz.** Yalnızca hiç konteyner çalışmıyorsa devreye giriyor. AğNöbet'in `unless-stopped` olan postgres ve redis konteynerleri Docker açılınca başlıyor; onları durdurmak yasaktı ve yalnızca ~47 MiB kazandırırdı.
- **Docker ayarları:** `settings-store.json` içinde yalnızca `AutoStart=False` var. Bellek, swap ve Resource Saver ayarları varsayılan. `.wslconfig` yok; sanal makine belleği varsayılan sınırda (Docker'ın gördüğü toplam 7,38 GiB).
- **Windows kapasitesi:** RAM 15,25 GiB, şu an 7,87 GiB boş. Commit sınırı 26,25 GiB, 14,76 GiB boş. Sayfa dosyası 11 GiB, 92 MiB kullanımda.
- **AFET360'ın ihtiyacı:** `compose.yaml` içinde `cpus: 2` ve `mem_limit: 768m`. AFET360 Docker Desktop'un sanal makinesinde çalışıyor ve şu an kapalı.

**Sonuç.** Zeek'in kendi ihtiyacı en fazla 512 MiB. Eşiği aşamamamızın nedeni Docker Desktop'un Windows süreçleri ve sanal makinesi. Bu yükü hafifletmek yerine **ortadan kaldırmak** gerekiyor.

## 2. Karşılaştırılan mimariler

| | A) Docker Desktop optimizasyonu | B) `.wslconfig` sınırları | C) Hafif WSL dağıtımı + OBS paketleri | **D) Resmî imajdan ayrı WSL dağıtımı + sandbox** |
|---|---|---|---|---|
| Yapılabilirlik | Düşük. Resource Saver konteyner çalışırken devreye girmiyor; Desktop süreçleri (~0,85 GiB) kalıyor. | Sınırlı. Sanal makineyi küçültür ama Desktop süreçleri kalır; tahmini boş RAM ~5,3–5,6 GiB, eşik sınırında. | Yapılabilir. OBS'de `zeek-9.0` 9.0.2 paketi Debian 13 ve Ubuntu 24.04 için var. | **Yapılabilir.** Gereken araçlar imajda var (`setpriv`, `unshare`, `timeout`, `base64`, `tar`, `mount`). |
| RAM | ~2,5–3,0 GiB | ~2,0–2,5 GiB | Sanal makine ~0,3–0,6 GiB *(tahmin)* + Zeek ≤0,5 GiB | Sanal makine ~0,3–0,6 GiB *(tahmin)* + Zeek ≤0,5 GiB |
| Disk | +0,7 GB imaj | +0,7 GB imaj | Ubuntu imajı ~0,35 GB + paketler ~0,3 GB *(tahmin)* | İndirme 165,7 MB; dağıtım ~0,8 GB *(tahmin)*; geçici tar ~0,7 GB |
| AFET360'a etkisi | Sanal makineyi paylaşır | **Sistem genelinde** sınır; AFET360'ı da kısıtlar | Docker kapalıyken paylaşım yok | Docker kapalıyken paylaşım yok; adaptör Docker çalışıyorsa reddeder |
| Kurulum | Yok | `.wslconfig` + WSL yeniden başlatma | Ubuntu indirme + OBS GPG anahtarı + apt (dağıtım içinde ağ gerekir) | Digest'le blob indirme + `wsl --import` (yönetici izni gerekmez) |
| Güvenlik / bütünlük | Digest pin | Digest pin | OBS GPG imzası; apt bağımlılık zinciri | **6 katmanın her biri SHA-256 ve boyutla doğrulanır.** Faz 3'te doğrulanan digest'in aynısı; çalışırken ağ yok. |
| Geri alma | Desktop'u kapatmak | `.wslconfig`'i geri yüklemek + WSL yeniden başlatma (AFET360'ı etkiler) | `wsl --unregister` | **`wsl --unregister agnobet-zeek-9.0.2`** (tek komut) |
| AğNöbet entegrasyonu | Mevcut Docker adaptörü | Mevcut Docker adaptörü | Yeni adaptör gerekir | Yeni adaptör yazıldı ve test edildi (`wsl_zeek.py`) |

**Lisans ve resmî destek:**
- Zeek BSD-3-Clause. İmajın kendi etiketlerinde (`org.opencontainers.image.licenses`) de bu yazıyor.
- Resmî kurulum belgesi (`docs.zeek.org/en/lts/install.html`) iki yol öneriyor: "official Docker images" ve "Linux binary packages" (OBS).
- D yolu resmî imajın kendisini kullanıyor; yalnızca çalıştırıcı Docker yerine WSL.
- İmaj Debian trixie tabanlı. `setpriv`, `unshare` ve `runuser` zorunlu `util-linux` paketinde; `timeout`, `base64` ve `sha256sum` `coreutils`'te (packages.debian.org dosya listeleri).

## 3. Seçilen yöntem: D (C'nin daha güvenli bir türevi)

**Neden D:**
- Docker Desktop olmadan en düşük RAM yükü.
- Sistem genelinde ayar değişikliği yok.
- Faz 3'te doğrulanan **aynı digest**: 9.0.2 imajı katman katman SHA-256 ile doğrulanır.
- Çalışırken ağ, apt ve üçüncü taraf anahtar gerekmiyor.

**Dağıtımı kurmak** (`sensors/zeek-wsl/build_rootfs.py`):
1. **İndirme:** Docker Hub'dan yalnızca sabit manifest digest'i (`72ce114e…`), config (`10906000…`) ve 6 katman indirilir. Boyut veya SHA-256 tutmazsa dosya silinir ve işlem durur.
2. **Birleştirme:** Katmanlar OCI kurallarıyla birleştirilir. Silme işaretleri (`.wh.`), opak dizinler, üst katmanda dosyaya dönüşen dizinler ve sert bağlantılar doğru işlenir. Mutlak yol, `..` ve eksik sert bağlantı reddedilir.
3. **Ekler:** Üstüne `etc/wsl.conf`, `opt/agnobet/sandbox.sh` ve sabitli `opt/agnobet/agnobet.zeek` eklenir. CR satır sonu veya pin farkı varsa reddedilir.
4. **Araç kontrolü:** Sandbox için gereken 19 araç ve `zeek` dosyası yoksa sonuç reddedilir. `bin → usr/bin` gibi sembolik bağlantılar izlenir.
5. **Kayıt:** Oluşan tar'ın SHA-256'sı ve eklerin hash'leri bir JSON dosyasına yazılır.

**Zeek'i çalıştırmak** (`deploy/professional-live/wsl_zeek.py`):

Adaptör kurulum yapmaz, Docker'ı açmaz. Sırayla şu kapıları uygular:
1. Kaynak etiketi yalnızca çevrimdışı olabilir (`lab_simulation`, `pcap_replay`).
2. Dağıtım kurulu değilse `zeek_wsl_not_installed`.
3. **Docker Desktop çalışıyorsa reddeder** (`docker_desktop_running`); sanal makine AFET360 ile paylaşılmasın diye.
4. **Sanal makine açılmadan önce boş RAM ≥ 5,5 GiB** olmalı.
5. Dağıtımdaki `sandbox.sh`, `wsl.conf` ve `agnobet.zeek` dosyalarının SHA-256 değerleri depodakilerle karşılaştırılır. Bu kontrol sanal makineyi açar.
6. **Sanal makine açıkken boş RAM yine ≥ 5,5 GiB** olmalı.
7. **Çalışma sırasında** 0,5 saniyede bir bellek izlenir. Boş RAM 2 GiB'nin veya commit 1 GiB'nin altına inerse yalnızca bu dağıtım kapatılır (`wsl --terminate`).
8. PCAP stdin'den base64 olarak gönderilir. Loglar stdout'tan base64 tar olarak alınır; yalnızca düz `*.log` dosyalarına izin verilir, toplam 16 MiB sınırı var ve `conn.log` zorunlu.
9. Çıkış kodu, OOM durumu, `memory.peak` ve `pids.peak` kaydedilir. Sonunda yalnızca bu dağıtım kapatılır; `wsl --shutdown` asla çalıştırılmaz.
10. **Yayımlama:** Önce Zeek çalışır; başarısız olursa hiçbir şey yayımlanmaz. Sonra yerel Suricata 8.0.8 çalışır. Zeek logları koşu dizinine taşınır ve manifest atomik olarak güncellenir. Manifest kaydı: `version 9.0.2`, `platform wsl2-linux`, imaj digest'i, pin'ler ve bellek ölçümleri.

**Sandbox'ın içi** (`sensors/zeek-wsl/sandbox.sh`):
- **Ön kontroller:** `agnobet.zeek` pin'i ve sürümün `zeek version 9.0.2` olması. Ardından cgroup v2'de `memory`, `cpu` ve `pids` denetleyicileri yoklanır; gerekirse alt gruplar için etkinleştirilir. Bu ayar kalıcı değildir, sanal makine kapanınca sıfırlanır.
- **cgroup:** `agnobet-zeek-<pid>` grubunda `memory.max=512 MiB`, `memory.swap.max=0`, `cpu.max=1 CPU`, `pids.max=64`. Uygulandığı doğrulanır.
- **İzolasyon:** `unshare --mount --net --ipc --uts --pid` ile yeni ve boş bir ağ ad alanı açılır; ağ arayüzü yok. `/mnt/wsl` ve `/usr/lib/wsl` sökülür.
- **Dosya sistemleri:** Girdi 8 MiB'lık, salt okunura çevrilmiş bir tmpfs'te. Çıktı 16 MiB'lık tmpfs'e yazılır (sahibi 65534, `0700`). `/tmp` 16 MiB'lık tmpfs. **Kök dosya sistemi salt okunur.**
- **Zeek'in çalışması:** `setpriv --reuid=65534 --regid=65534 --clear-groups`; inherited, ambient ve bounding yetkileri tümüyle kaldırılır, `--no-new-privs` uygulanır. `timeout 120` ile `zeek -C -r capture.pcap agnobet.zeek`.
- **Kapanış:** Sonuçta cgroup `memory.peak`, `memory.events` (`oom_kill`) ve `pids.peak` raporlanır. cgroup silinir, içinde süreç kalırsa öldürülür.

## 4. Önerilen WSL/Docker ayarları

- **Sistem genelinde değişiklik önerilmiyor.**
  - `.wslconfig` oluşturulmayacak.
  - Docker Desktop ayarları, Run kaydı ve Resource Saver değişmeyecek.
  - Varsayılan WSL dağıtımı `docker-desktop` olarak kalacak.
- **Dağıtıma özgü ayar** (`/etc/wsl.conf`, yalnızca `agnobet-zeek-9.0.2` içinde):
  - Windows sürücüleri bağlanmaz: `automount enabled=false`, `mountFsTab=false`.
  - Dağıtımın içinden Windows programı çalıştırılamaz: `interop enabled=false`, `appendWindowsPath=false`.
  - Host dosyası üretilmez: `generateHosts=false`, `generateResolvConf=false`.
  - `systemd=false`.
- **İşletme kuralı:** Zeek analizi sırasında Docker Desktop kapalı olmalı; adaptör bunu zorunlu tutuyor. Docker Desktop'un açılışta kendiliğinden başlayıp başlamadığı bu fazda da gözlenmedi (Run kaydı var, `AutoStart=False`). Açıksa adaptör reddeder; açık bir Docker'ı kapatmaz.

## 5. Geri alma yöntemi

**Tek komut:**

```powershell
wsl.exe --unregister agnobet-zeek-9.0.2
```

Bu komut yalnızca bu dağıtımı ve onun `ext4.vhdx` dosyasını siler. `docker-desktop` dağıtımına, AFET360 verisine ve diğer WSL ayarlarına dokunmaz.

**Kalan dosyaları da silmek için:**

```powershell
Remove-Item -Recurse -Force "$env:LOCALAPPDATA\AgNobet\zeek-wsl"
```

**Diğer notlar:**
- Kaldırılacak sistem genelinde bir ayar olmadığı için başka bir geri alma adımı gerekmez.
- Yalnızca dağıtımı durdurmak için `wsl.exe --terminate agnobet-zeek-9.0.2` yeter; adaptör bunu her koşudan sonra kendisi yapar.
- Komutlar `sensors/zeek-wsl/README.md` dosyasında da var.

## 6. AFET360 izolasyon kanıtı

- **Faz 3 envanteri** (`docs/evidence/zeek-phase3/inventory-after-start.json`): AFET360'ın 5 konteynerinin hepsi `exited` ve `restart=no`. Docker açıldığında hiçbiri başlamadı. Docker Desktop şu an kapalı: pipe ve süreç yok.
- **D yolunda AFET360 tarafı hiç çalışmıyor:**
  - AFET360'ın verisi Docker Desktop'un `docker_data.vhdx` dosyasında (42.164.289.536 bayt; açılıştan önce ve sonra aynı).
  - Yeni dağıtım kendi ayrı `ext4.vhdx` dosyasını `%LOCALAPPDATA%\AgNobet\zeek-wsl\distro` altında kullanır.
  - Docker Desktop çalışıyorsa adaptör reddettiği için sanal makine AFET360 ile **paylaşılmaz**.
- **Sistem ayarı değişmediği için** AFET360'ın 768 MiB / 2 CPU ayarları ve WSL bellek davranışı etkilenmez.
- **Dağıtımın kendi izolasyonu:** Windows sürücülerine erişemez ve Windows programı çalıştıramaz. Zeek ayrıca ağsız bir ad alanında, `/mnt/wsl` sökülmüş halde çalışır.

## 7. Zeek gerçek motor durumu

**Çalıştırılmadı.** Bu fazda indirme yapılmadı; Docker, WSL dağıtımı ve sanal makine başlatılmadı.

| Kontrol | Durum |
|---|---|
| İmaj kimliği ve digest | Doğrulandı (Faz 3); pin'ler kayıtlı metadata ile test ediliyor |
| Kök dosya sistemi oluşturma | Kod hazır, sentetik katmanlarla test edildi; **gerçek blob indirilmedi** |
| Dağıtımı içe aktarma | **Onay bekliyor** |
| `zeek --version`, fikstür analizi, 14 Kasım karşılaştırması | **Onay bekliyor** |
| conn/dns/http/ssh/ssl doğrulaması | Kayıtlı 9.0.1 logları ile yayımlama ve SOC zinciri test edildi (`test_recorded_*`); gerçek 9.0.2 çıktısı **yok** |

**Önceden doğrulanamayanlar.** Şunlar ancak gerçek koşuda görülebilir; sandbox her birinde **kapalı başarısız olur**, yani kontrolü geçmeyen koşu sonuç üretmez:
- WSL çekirdeğinde cgroup denetleyicilerinin alt gruplara açılabilmesi
- `memory.peak` dosyasının varlığı
- `--mount-proc` ile PID ad alanı
- kök dosya sisteminin bind ile salt okunur yapılabilmesi

## 8. Test sonuçları

| Süit | Sonuç |
|---|---|
| `test_wsl_zeek.py` (yeni) | **24 geçti, 1 atlandı.** Atlanan gerçek motor testi `agnobet-zeek-9.0.2` dağıtımı kurulu olmadığı için atlandı; taklit edilmedi. |
| …kök dosya sistemi oluşturucu | Silme işaretleri, opak dizinler, dosyaya dönüşen dizinler, sert bağlantılar, usr-merge sembolik bağlantısı; eksik araçta red (`setpriv`, `unshare`, `timeout`, `base64`); güvensiz yollarda red (`../`, `/abs`, `a/../../x`); kayıtlı registry metadata'sı ile pin eşleşmesi |
| …sandbox ve wsl.conf | 512 MiB, 1 CPU, 64 görev, 16 MiB, `--net`, 65534, bounding-set, `no_new_privs`, salt okunur kök; `agnobet.zeek` pin eşitliği; CR yok; automount ve interop kapalı |
| …adaptör kapıları | Canlı ve dış kaynak etiketinde red; dağıtım yoksa red; **Docker çalışıyorsa red**; **5,5 GiB kapısı** (ve `HOST_RESERVE = 2 GiB` değişmemiş); büyük girdide red. Hepsinde WSL'nin başlamadığı doğrulandı. |
| …çıktı ayrıştırma | Yalnızca düz `.log` dosyaları; `../`, alt dizin ve `.sh` reddedildi; base64 olmayan çıktı ve eksik `conn.log` reddedildi; cgroup tanılama satırları ayrıştırıldı |
| …yayımlama zinciri (kayıtlı loglarla) | Gerçek yerel Suricata 8.0.8 + kayıtlı Zeek 9.0.1 logları: manifest atomik birleşti; platform `recorded-2026-11-14` olarak işaretli, yeni koşu gibi gösterilmiyor. 24 olay (11 Zeek + 13 Suricata) hepsi `lab_simulation`. 6 ortak community-id, ayrı kayıtlar. Zeek sensör kimliği doğru. pcap → incident kanıt zinciri tamam. Zeek başarısız olursa Suricata çalışmıyor ve **hiçbir şey yayımlanmıyor**. |
| `professional-live` (tümü) | **267 geçti, 1 atlandı** (önceki 243 + yeni 24) |
| ingest (entegrasyon dışı) | 350 geçti, 1 atlandı |
| API, şema, dedektör, korelasyon | 243 geçti |
| Statik kontroller | `sandbox.sh` ve içteki ad alanı betiği POSIX sözdizimi kontrolünden geçti; bash'e özgü yapı yok. Yeni dosyalarda ruff `F`, `I`, `B` kuralları temiz. E501 ve S101 bulguları mevcut `deploy` dosyalarıyla aynı düzeyde. |
| Pin'ler | Suricata Windows profili `42689462…`, Docker `a3afd2a8…`, `agnobet.zeek` `1ea7a1f5…` değişmedi. Yeni: `sandbox.sh` `93b04c3f…c5c6`, `wsl.conf` `073ea61a…8b61`. |
| Paket | `deploy/professional-live/build.py` açık bir dosya listesi kullanıyor; yeni dosyalar v1.2.4 paketine **girmez**. ZIP üretilmedi ve değiştirilmedi. |

## 9. Kullanıcı onayı gereken işlemler

| # | İşlem | Maliyet | Geri alma |
|---|---|---|---|
| 1 | **İndirme:** Docker Hub'dan `zeek/zeek` 9.0.2 linux/amd64 manifesti, config'i ve 6 katmanı, yalnızca digest ile | 165,7 MB ağ; `%LOCALAPPDATA%\AgNobet\zeek-wsl\blobs` | Klasörü silmek |
| 2 | **Çevrimdışı birleştirme:** `rootfs.tar` oluşturma | ~0,7 GB geçici disk *(tahmin)*; içe aktarmadan sonra silinebilir | Dosyayı silmek |
| 3 | **Yeni WSL dağıtımı:** `wsl --import agnobet-zeek-9.0.2 … --version 2`. Yönetici gerekmez; varsayılan dağıtım değişmez. İçe aktarma sırasında WSL sanal makinesi kısa süre açılabilir. | ~0,8 GB `ext4.vhdx` *(tahmin)* | `wsl --unregister agnobet-zeek-9.0.2` |
| 4 | **Dağıtımı çalıştırma:** WSL sanal makinesini Docker'sız başlatıp fikstürü işlemek; cgroup denetleyicilerinin geçici olarak alt gruplara açılması | Sanal makine ~0,3–0,6 GiB *(tahmin, ölçülecek)* + Zeek ≤512 MiB | `wsl --terminate agnobet-zeek-9.0.2` (adaptör kendisi yapar) |

**Gerekmeyenler:** `.wslconfig`, WSL'yi yeniden başlatma (`--shutdown`), Docker Desktop'u açma, sistem genelinde kaynak sınırı değişikliği, yönetici izni, uygulama kapatma.

**Kapılar aynen kalır.** Boş RAM, sanal makine açılmadan önce veya açıldıktan sonra 5,5 GiB'nin altındaysa Zeek başlatılmaz ve sonuç BLOCKED kalır. Bugünkü 7,87 GiB ile beklenen değer ~7,2–7,5 GiB *(tahmin)*.

## 10. Bir sonraki uygulama adımı

Onay verilirse, aynı oturumda şu sırayla:

1. **İndirme ve doğrulama:** `build_rootfs.py fetch` (digest, boyut, config etiketi). Sonra `build` ile birleştirme ve araç kontrolü; tar'ın SHA-256'sı kaydedilir.
2. **İçe aktarma:** `wsl --import`. Ardından `wsl_zeek.verify_pins()` ve `zeek --version`; WSL sanal makinesinin RAM maliyeti ölçülür.
3. **Fikstür analizi:** `wsl_zeek.analyze` ile gerçek yerel Suricata 8.0.8 ve gerçek Zeek 9.0.2 birlikte. Kayıt edilenler: `memory.peak`, `oom_kill`, `pids.peak`, çalışma sırasındaki en düşük boş RAM.
4. **Karşılaştırma ve doğrulama:**
   - 14 Kasım (9.0.1) referansıyla karşılaştırma: log kümesi, kayıt sayıları, alanlar. `uid` ve `fuid` gibi koşuya özgü değerler çıkarılır; zaman damgaları UTC olarak karşılaştırılır.
   - `conn`, `dns`, `http`, `ssh`, `ssl` logları doğrulanır.
   - Ingest (`normalize_zeek`) ve SOC zinciri (`LocalSocStore`) çalıştırılır.
   - Etiket `lab_simulation` kalır.
5. **Temizlik:** `wsl --terminate`, geçici `rootfs.tar` silinir.
   - Dağıtım varsayılan olarak tekrar kullanım için kalır.
   - İstersen `wsl --unregister` ile tamamen kaldırılır.
6. **Kalan iş:** Rapor güncellenir. `soc_engine` Zeek sensörünü `offline-zeek-9.0.1` adıyla sabit tanımlıyor. 9.0.2'ye geçişte bu sensör adı ve `ZEEK_IMAGE` pin'i ayrı bir kararla güncellenmeli; bu fazda değiştirilmedi.

---

### Bu fazda eklenen dosyalar (commit edilmedi)

- `sensors/zeek-wsl/build_rootfs.py`
- `sensors/zeek-wsl/sandbox.sh`
- `sensors/zeek-wsl/wsl.conf`
- `sensors/zeek-wsl/README.md`
- `deploy/professional-live/wsl_zeek.py`
- `deploy/professional-live/test_wsl_zeek.py`
- bu rapor

**Yapılmayanlar:**
- indirme, WSL veya Docker başlatma, `.wslconfig`
- uygulama kapatma, AFET360 veya S'e müdahale
- fiziksel yakalama, tarama
- Suricata profili veya Docker kabul kanıtında değişiklik
- ZIP, commit, push
