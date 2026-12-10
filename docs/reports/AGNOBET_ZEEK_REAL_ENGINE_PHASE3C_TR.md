# AĞNÖBET — Zeek Faz 3C: Gerçek Zeek 9.0.2 Motoru (Docker'sız, ayrı WSL2 dağıtımı)

**Tarih:** 2026-12-09
**Dal / HEAD:** `checkpoint/final-completion-phase1` / `4f1bfd5` (commit yapılmadı)
**Sonuç:** **PASS (lab/çevrimdışı).**

Gerçek Zeek 9.0.2 motoru, fikstür PCAP'ini `agnobet-zeek-9.0.2` WSL2 dağıtımında, Docker Desktop açılmadan işledi.
- **İzolasyon:** ağ, Windows sürücüleri ve interop gerçek denemelerle engelli bulundu.
- **Sınırlar:** 512 MiB bellek, 1 CPU, 64 görev ve 16 MiB log sınırı ölçülerek doğrulandı.
- **Referans karşılaştırması:** Çıktı, 14 Kasım Zeek 9.0.1 referansıyla kayıt kayıt aynı. Tek fark `packet_filter.log`'daki duvar saati.
- **SOC:** ingest, olay, sinyal ve kanıt zinciri tamam.
- **RAM:** Faz 3 kapısı 5,5 GiB idi ve değişmedi. Bu kapı her ölçümde aşıldı; en düşük değer 6,54 GiB.

Bu koşu sırasında iki sandbox hatası bulundu ve düzeltildi (§3, §8). Kalan engeller §9'da.

---

## 1. Ön koşullar (kurulumdan önce)

| Kontrol | Sonuç |
|---|---|
| `agnobet-zeek-9.0.2` adında dağıtım | Yok. Tek dağıtım `docker-desktop`. |
| Docker Desktop | Kapalı: pipe yok, süreç yok, `vmmemWSL` yok. |
| Boş RAM / commit / C: | 7,83 GiB / 14,73 GiB / 122,07 GiB |
| `.wslconfig` | Yok. Değiştirilmedi. |
| Varsayılan dağıtım | `{9606048f-…}` (`docker-desktop`); kurulumdan sonra da aynı. |
| Docker `docker_data.vhdx` / `settings-store.json` | 42.164.289.536 bayt, `0F1C1265BB40F2A2…`; koşudan sonra ikisi de aynı. |

## 2. İmaj bütünlüğü

**İndirme.** Docker Hub'dan yalnızca sabit manifest, config ve 6 katman indirildi (165,7 MB, 21,6 s). Hepsi digest ile istendi.
- Her blob indirilirken boyut ve SHA-256 kontrolünden geçti.
- Ayrıca Git Bash `sha256sum` ile ikinci kez, bağımsız olarak doğrulandı: 7/7 OK, manifest `72ce114e…f320`.
- Hash'ler: `docs/evidence/zeek-phase3c/blob-sha256.txt`.

**İmaj kimliği** (config etiketleri):
- linux/amd64, `org.opencontainers.image.version=9.0.2`
- revision `98e0626d6dd9cc2169adce66628d49f88e523cc5` (GitHub `v9.0.2` tag'i)
- lisans BSD-3-Clause

**Katman içerikleri.** Config'teki 6 `diff_id`, sıkıştırılmamış katman SHA-256'larıyla eşleşti. Bu, gzip içeriğinin de bütünlüğünü doğrular.

**OCI birleştirme ve bağımsız doğrulama** (`flatten-independent-check.json`, `verify_flatten.py`):
- **İki ayrı algoritma.** `build_rootfs.py` katmanları ters sırada, "ilk görülen kazanır" mantığıyla işler. Doğrulama betiği ise ileri sırada, katmanları silme kurallarıyla tek tek uygular. İkisi birbirinden bağımsız.
- **Karşılaştırma.** 11.963 girdi; tür, mod (izinler dahil), uid, gid, boyut, içerik SHA-256'sı ve link hedefi alan alan karşılaştırıldı.
  - **Fark: 0.**
  - Yalnızca modelde olan: `.` (kök girdisi; `wsl --import` kendisi oluşturur).
  - Yalnızca rootfs'te olan: 0.
  - Silinip geri gelen: 0.
  - Çıktıda kalan `.wh.*` dosyası: 0.
  - Herkese yazılabilir (sticky biti olmayan) dosya: 0.
- **Önemli not: Bu imajda hiç whiteout (`.wh.`) ya da opak dizin işareti yok** (sayım 0/0). Silme ve opak kurallarının doğru işlendiği bu imajla değil, sentetik katmanlı birim testleriyle kanıtlandı: silme, opak dizin, dosyaya dönüşen dizin, silinen dosyaya sert bağlantı.
- **setuid dosyaları.** İmajda Debian'ın standart 11 setuid dosyası var (`su`, `mount`, `passwd` …). Zeek `no_new_privs` ve boş bounding set ile çalıştığı için bunlar ayrıcalık kazandıramaz (§4).
- **Ekler.** `etc/wsl.conf` (0644, `073ea61a…`), `opt/agnobet/sandbox.sh` (0755) ve `opt/agnobet/agnobet.zeek` (0644, `1ea7a1f5…`); hepsinin sahibi root.
- **Zeek ikilisi.** `usr/local/zeek/bin/zeek` (0755, `f0069e0b…5e7c`).
- **rootfs.tar.** İlk sürüm `1b9517a6…` (507 MB). Sandbox düzeltmelerinden sonra yeniden üretilen kayıt `f9183d25…` (`rootfs-manifest.json`). Geçici tar silindi.

## 3. WSL2 dağıtımı

- **Kurulum.** `wsl --import agnobet-zeek-9.0.2 %LOCALAPPDATA%\AgNobet\zeek-wsl\distro rootfs.tar --version 2` → çıkış 0, 8,8 s.
  - Yönetici izni gerekmedi.
  - Varsayılan dağıtım, `.wslconfig` ve Docker ayarları değişmedi.
- **Disk.** `ext4.vhdx` 616,6 MB; testlerden sonra 650,1 MB. Saklanan blob önbelleği 165,7 MB. Toplam 778 MiB.
- **İçeride görülenler.**
  - Çekirdek `6.18.58.1-microsoft-standard-WSL2` (Docker'ın kullandığıyla aynı).
  - cgroup v2; `memory`, `cpu` ve `pids` denetleyicileri mevcut.
  - `zeek --version` → `zeek version 9.0.2`.
- **Ayrı dağıtım = ayrı VM değil.** Bu dağıtım, diğer WSL dağıtımlarıyla aynı WSL2 sanal makinesini ve çekirdeği paylaşır. Kullanıcının uyarısı doğru. Ayrım şöyle sağlanıyor:
  - (a) Adaptör, Docker Desktop çalışırken koşmayı reddeder; böylece AFET360 konteynerleri aynı anda aynı VM'de olmaz.
  - (b) Zeek, VM içinde ayrıca ad alanı, cgroup ve yetki sınırlarıyla kapatılır.
  - Çekirdek açığına karşı VM düzeyinde bir ayrım **yok**; bu kalan bir risk (§9).
- **Kurulumdan sonra bulunan ve düzeltilen iki sorun:**
  1. **WSLg bağlaması.** WSL, her dağıtıma `/mnt/wslg` (WSLg) ve `/usr/lib/wsl/drivers` (Windows sürücü deposu, 9p, salt okunur) bağlıyor. İlk sandbox yalnızca `/mnt/wsl` ve `/usr/lib/wsl`'yi söküyordu. Artık `/mnt/**` ve `/usr/lib/wsl/**` altındaki tüm bağlamalar en derinden başlayarak sökülüyor; biri kalırsa sandbox **kod 76 ile durur**.
  2. **Temizlik hatası.** cgroup temizliği, kendisini köke taşıyamadığı için kendi sürecini `kill -9` ile sonlandırıyordu (çıkış 137). Şimdi önce süreci kendi özgün cgroup'una geri taşıyor ve kendisini öldürmüyor. Ayrıca `cpu.stat` raporlanıyor.
  - Güncel `sandbox.sh`: `6296ed20…279b`. Dağıtımdaki kopya ve repo kopyası aynı; adaptör her koşuda bunu doğrular.

## 4. İzolasyon kanıtı (gerçek denemeler)

Denemeler, sandbox'ın birebir kopyasıyla yapıldı. Kopyadaki tek fark, `zeek` satırı yerine deneme betiğinin çalışması (`diff` çıktısı tek satır; `probes/sandbox-probe.sh`). Denemeler 65534 kullanıcısıyla çalıştı. Ham çıktılar: `probes/sandbox-probe-results.txt`.

| Konu | Deneme | Sonuç |
|---|---|---|
| Kimlik ve yetkiler | `id`, `/proc/self/status` | `uid=65534 gid=65534`; CapInh, CapPrm, CapEff, CapBnd ve CapAmb hepsi `0`; `NoNewPrivs: 1` |
| **Ağ** | Python `connect()`: 1.1.1.1:53, 8.8.8.8:443, WSL ağ geçidi 172.27.80.1:53 ve 127.0.0.1:9; DNS `example.com` | Hepsi **ENETUNREACH**; DNS çözülemedi. Ad alanındaki tek arayüz `lo` (kapalı). Karşılaştırma: dağıtım düzeyinde `eth0` var. |
| **Windows sürücüleri** | `/mnt`, `/proc/self/mounts` | Dağıtım düzeyinde `/mnt/c` yok, drvfs bağlaması 0 (`automount=false`). Sandbox içinde 9p/drvfs/`/mnt`/`/usr/lib/wsl` bağlaması **0**; `/usr/lib/wsl/drivers` erişilemez. |
| **Windows interop** | Gerçek bir Windows programı (`clinfo.exe`, sürücü deposundan kopya) çalıştırma denemesi | Dağıtım düzeyinde, root olarak: **çıkış 1**, 10 s sonra `UtilAcceptVsock … accept4 failed 110`, program çıktısı yok. Sandbox içinde, 65534 olarak: aynı sonuç. `WSL_INTEROP` tanımsız, PATH'te `cmd.exe` yok. |
| Salt okunur | `/`'e ve girdi tmpfs'ine yazma | `Read-only file system`. PCAP okunabilir (3.136 bayt). |
| PID ve hostname | `/proc` | Yalnızca 6 süreç görünüyor (yeni PID ad alanı). |

**Not:** Kernel'deki `WSLInterop` binfmt kaydı VM genelinde "enabled" görünüyor. Engelleme, dağıtımın `interop=false` ayarıyla WSL `/init` tarafında gerçekleşiyor ve yukarıdaki gerçek denemeyle doğrulandı.

## 5. Kaynak sınırları (ölçüldü)

| Sınır | Deneme | Ölçüm |
|---|---|---|
| **Bellek 512 MiB, swap 0** | Önce 300 MB tutuldu (pozitif kontrol), sonra 700 MB denendi | 300 MB: başarılı. 700 MB: **Killed**. `memory.peak=536870912` (tam sınır), `oom_kill 1`, `max 41`. |
| **CPU 1** | 4 meşgul döngü, 6 s | `usage_usec 6.105.436`, duvar saati 6.004 ms → **1,02 CPU**; `nr_throttled 60/61` |
| **Görev 64** | 100 arka plan süreci başlatma | `pids.peak=64`, `Cannot fork` |
| **Log 16 MiB** | Çıktı tmpfs'ine 20 MB yazma | Yazma tam **16.777.216 baytta** durdu (ENOSPC) |
| Süre | `timeout -k 5 120` | Gerçek koşu 5,1 s |

cgroup alt dizini `umask 077` nedeniyle 0700 izinli. 65534 kullanıcısı kendi sınırlarını okuyamıyor ve değiştiremiyor (denemede `Permission denied`).

## 6. Gerçek Zeek 9.0.2 koşusu ve RAM

Adaptör (`wsl_zeek.analyze`) gerçek yerel Suricata 8.0.8 ile birlikte çalıştı. Kaynak etiketi `lab_simulation`, sınıflandırma `lab_fixture`; PCAP `4ee8ebdd…6cf88c`.

**RAM ölçümleri** (Faz 3 kapısı 5,5 GiB, değişmedi):

| An | Boş RAM |
|---|---:|
| WSL VM tamamen kapalıyken (VM 39,9 s'de kapandı) | **7,84 GiB** |
| Dağıtım açık, Zeek başlamadan | **6,96 GiB** |
| Zeek çalışırken en düşük (0,5 s örnekleme) | **6,54 GiB** |
| Koşudan hemen sonra | 6,66 GiB |
| Dağıtım durdurulduktan sonra (VM boşta kapanmayı bekliyor) | 6,71 GiB |

WSL VM'nin maliyeti ~0,9 GiB. Docker Desktop yolunda bu ~2,9 GiB'ti. Koşudan sonra `vmmemWSL` çalışma kümesi 719 MiB.

**Zeek'in kendi ölçümleri:**
- çıkış 0; süre 5,08 s (toplam analiz 6,57 s)
- `memory.peak` **99,9 MiB** (sınır 512 MiB); `oom_kill 0`
- `pids.peak 22`
- CPU 0,84 s; `nr_throttled 1`
- log çıktısı 4.963 bayt

Manifestteki Zeek kaydı:

```json
{
  "version": "9.0.2",
  "platform": "wsl2-linux",
  "distribution": "agnobet-zeek-9.0.2",
  "image_manifest_digest": "sha256:72ce114e…f320",
  "pins": "{sandbox, wsl.conf, agnobet.zeek}"
}
```

## 7. 14 Kasım Zeek 9.0.1 referansıyla karşılaştırma

`uid`, `fuid` ve `conn_uids` koşuya özgü olduğu için karşılaştırmadan çıkarıldı. Geri kalan bütün alanlar birebir karşılaştırıldı.

| Log | 9.0.1 | 9.0.2 | Aynı kayıt | Alan farkı |
|---|---:|---:|---:|---|
| conn | 6 | 6 | **6** | yok |
| dns | 2 | 2 | **2** | yok |
| http | 1 | 1 | **1** | yok |
| ssh | 1 | 1 | **1** | yok |
| ssl | 1 | 1 | **1** | yok |
| files | 1 | 1 | **1** | yok |
| packet_filter | 1 | 1 | 0 | yalnızca `ts` (Zeek'in başlangıç anı; beklenen) |

**Gerçek kayıtlar:**
- **conn:** 6 akış (IPv4/IPv6 DNS, ICMP, SSH, TLS, HTTP), hepsinde community-id var.
- **dns:** `fixture.agnobet.test A → 10.20.0.80` ve `v6.agnobet.test AAAA → fd00:20::53`.
- **http:** `GET fixture.agnobet.test/agnobet-fixture-canary 200`.
- **ssh:** `SSH-2.0-AgNobetFixture_1.0` → `SSH-2.0-OpenSSH_9.6`, v2.
- **ssl:** `tls.agnobet.test`, TLSv12, established=false.

## 8. AğNöbet ingest, telemetri, olay ve kanıt zinciri

`LocalSocStore`, yayımlanan koşu üzerinde çalıştırıldı:
- **Olaylar:** **24** (Zeek **11** + Suricata **13**). Zeek olay türleri: flow, dns, http, ssh, tls.
- **Kaynak etiketi:** tüm kaynaklar `lab_simulation`; canlı kaynak **yok**. Fiziksel veya canlı alarm oluşmadı.
- **Sensör:** Zeek sensör kimliği doğru (`SENSOR_ZEEK_ID`).
- **Suricata ile çapraz kontrol (çevrimdışı):** 6 Zeek akışının 6'sı aynı community-id ile Suricata'da da var. Kayıtlar ayrı tutuluyor.
- **Koşu kaydı:** `zeek_version 9.0.2`, `zeek_status succeeded`, durum `published`.
- **Sinyal ve olay:** sinyal `suricata_sid_9000001` → 1 incident. Kanıt zinciri **pcap → sensor → observation → signal → incident**.

**Testler:**

| Süit | Sonuç |
|---|---|
| `test_wsl_zeek.py` | **25 geçti**. Gerçek motor testi artık atlanmıyor: dağıtımdaki pin'ler eşleşti. Yeni kontroller: `/mnt` ve `/usr/lib/wsl` sökme, kod 76, `cpu.stat`, kendini öldürmeme. |
| `professional-live` | **268 geçti** |
| ingest | 350 geçti, 1 atlandı |
| API, şema, dedektör, korelasyon | 243 geçti |
| ruff (`F`, `I`, `B`) | temiz |
| Değişmeyen pin'ler | Suricata Windows `42689462…`, Docker `a3afd2a8…`, `agnobet.zeek` `1ea7a1f5…`. Geçmiş kabul kanıtlarına dokunulmadı. |

## 9. Kalan engeller ve riskler

1. **Ortak çekirdek.** Dağıtım, AFET360'ın kullandığı Docker VM'siyle aynı çekirdeği paylaşıyor. Aynı anda çalışmayı adaptör engelliyor, ama çekirdek açığına karşı VM düzeyinde ayrım yok. Gerekirse Hyper-V ile ayrı bir VM sonraki seçenek; daha ağır.
2. **cgroup ayarı.** Sandbox, VM'nin kök cgroup'unda `memory`, `cpu` ve `pids` denetleyicilerini alt gruplara açıyor. Kalıcı değil (VM kapanınca sıfırlanıyor). Docker Desktop açıkken çalışılmadığı için başka bir iş yükünü etkilemiyor.
3. **Whiteout işleme.** Bu imajda whiteout yok. Whiteout işleme yalnızca birim testleriyle kanıtlı; ileride whiteout içeren bir imaj kullanılırsa bağımsız doğrulama betiği yeniden çalıştırılmalı.
4. **Sensör etiketi.** `soc_engine` Zeek sensör adı hâlâ `offline-zeek-9.0.1`; koşu kaydında sürüm doğru (9.0.2). Ad ve `ZEEK_IMAGE` pin'i ayrı bir kararla güncellenmeli.
5. **Entegrasyon eksik.** `wsl_zeek` henüz Windows çalışma zamanına (`build.py` dosya listesi, arayüz akışı) bağlı değil. v1.2.4 paketi etkilenmedi; ZIP üretilmedi.
6. **Interop gecikmesi.** Interop engeli bir zaman aşımıyla gerçekleşiyor (~10 s). Zeek, Windows programı çağırmadığı için bu analizi etkilemiyor.

## 10. Temizlik ve korunan kaynaklar

**Temizlenenler:**
- Dağıtımdaki `/opt/agnobet-test` deneme dosyaları, `clinfo.exe` kopyası dahil (dağıtımda artık yalnızca `/opt/agnobet`).
- Koşuya ait cgroup'lar (artık `agnobet-zeek-*` yok).
- Geçici `rootfs.tar`.
- `wsl --terminate agnobet-zeek-9.0.2` çalıştırıldı.
- Hiçbir zaman `wsl --shutdown` veya `--unregister` çalıştırılmadı.

**Korunanlar:**
- **Dağıtım** `agnobet-zeek-9.0.2` (Stopped), sonraki entegrasyon için.
- **Doğrulanmış blob önbelleği** `%LOCALAPPDATA%\AgNobet\zeek-wsl\blobs` (165,7 MB). Sandbox değişirse rootfs çevrimdışı yeniden üretilebilsin diye tutuldu; istenirse silinebilir.

**Geri alma** (gerektiğinde, kullanıcı kararıyla):

```powershell
wsl.exe --unregister agnobet-zeek-9.0.2
```

```powershell
Remove-Item -Recurse -Force "$env:LOCALAPPDATA\AgNobet\zeek-wsl"
```

**Dokunulmayanlar:**
- Docker Desktop (açılmadı), AFET360, S, diğer uygulamalar
- `.wslconfig`, varsayılan dağıtım, Suricata profili, geçmiş kanıtlar
- Fiziksel yakalama ve tarama yapılmadı
- Commit, push ve ZIP yapılmadı

### Dosyalar (commit edilmedi)

**Faz 3C'de güncellenen** (Faz 3B'nin commit edilmemiş dosyaları):
- `sensors/zeek-wsl/sandbox.sh`
- `sensors/zeek-wsl/build_rootfs.py` (gerekli araçlar listesine `awk` ve `sort` eklendi)
- `sensors/zeek-wsl/README.md`
- `deploy/professional-live/wsl_zeek.py` (`cpu.stat` ayrıştırma)
- `deploy/professional-live/test_wsl_zeek.py`

**Yeni:**
- `docs/evidence/zeek-phase3c/` (86 KB; PCAP yok, yerel kullanıcı yolu yok)
- bu rapor
