# AĞNÖBET — Full IDS Recovery Faz 3: Zeek Gerçek Motor Kurulumu ve Çevrimdışı Entegrasyon

**Tarih:** 2026-12-09
**Dal / HEAD:** `checkpoint/final-completion-phase1` / `4f1bfd5` (commit yapılmadı)
**Sonuç:** **BLOCKED — RAM kapısı.** Zeek motoru **çalıştırılmadı**, imaj **çekilmedi**. Bu raporda PASS yok.
**Kanıt klasörü:** `docs/evidence/zeek-phase3/`

## Özet

- **Kaynak doğrulaması tamam.** Resmî Zeek 9.0.2 imajı ve linux/amd64 digest'i kayıt defterinden doğrulandı (§1).
- **Docker açılışı:** Kullanıcı onayıyla Docker Desktop bir kez, normal yolla açıldı. Motor 11,5 saniyede hazır oldu.
- **Konteyner kontrolü geçti:**
  - AFET360'ın 5 konteynerinin hepsi durmuş ve `restart=no`; hiçbiri başlamadı.
  - Kendiliğinden başlayanlar yalnızca beklenen `agnobet-postgres-1` ve `agnobet-redis-1`.
- **RAM kapısı geçemedi:**
  - Docker açılmadan önce boş RAM 7,79 GiB'ydi.
  - Açıldıktan sonra 4,76–5,28 GiB'ye düştü ve bir dakika boyunca **5,5 GiB eşiğinin altında** sabit kaldı.
  - Kural gereği Zeek başlatılmadı.
- **Kapanış:**
  - Docker Desktop `docker desktop stop` ile kapatıldı. Hiçbir konteynere ayrıca komut gönderilmedi; AğNöbet'in postgres ve redis konteynerleri Docker'ın kendi kapanışıyla durdu.
  - Kapanıştan sonra Docker veya sanal makine süreci kalmadı; boş RAM 7,90 GiB'ye döndü.
  - Docker disk imajının boyutu, Docker ayarları, `.wslconfig` ve WSL durumu değişmedi.
- **Değişmeyenler:** Suricata Windows profili, Docker kabul kanıtları, v1.2.4 ZIP'i ve AFET360.
- **Testler:** Mevcut testler yeniden geçti (§7, §9).

---

## 1. Zeek sürümü ve imaj digest'i

Değerler sürüm numarasından tahmin edilmedi. Docker Hub API'si, `registry-1.docker.io` manifestleri ve GitHub sürüm API'si okunarak bulundu. Katman indirilmedi; yalnızca manifest ve config blob'u (~10 KB) okundu.

| Alan | Değer |
|---|---|
| Sürüm | **Zeek 9.0.2**: 9.0 LTS hattının yama sürümü. GitHub sürüm tarihi 2026-12-02 (prerelease/draft değil). `docs.zeek.org/en/lts/` sayfası 9.0.2 gösteriyor. |
| Resmî imaj | `zeek/zeek:9.0.2` (Docker Hub `zeek` ad alanı, "Zeek release images"). Aynı gün `9.0`, `lts` ve `latest` etiketleri de aynı imajı gösteriyor. |
| Çoklu platform digest'i | `sha256:3e411089767bdcb3c5e6c07c1326d8bbad95a7a5515c7fc345ca48373ca66366`. Kayıt defterinin `Docker-Content-Digest` başlığı ve indirilen index'in SHA-256'sı aynı. |
| **linux/amd64 manifest digest'i** | **`sha256:72ce114e08861889004732ca3f65744eb9b5b6ac69940e9633c58a496eb0f320`** |
| Image config (yerel Image ID) | `sha256:10906000a51fade29192fbf3be0d49458e77b375c6b997c945b921f4162d5115` |
| İndirme | 6 katman, 165.732.366 bayt (sıkıştırılmış) |
| Kaynak bağı | İmaj etiketlerinde `org.opencontainers.image.version=9.0.2` ve `revision=98e0626d6dd9cc2169adce66628d49f88e523cc5` var. GitHub'daki `v9.0.2` etiketi aynı commit'i gösteriyor. |
| Lisans | `org.opencontainers.image.licenses=BSD-3-Clause` |
| Bütünlük | İmaj digest ile adreslenir. Not: GitHub'daki `v9.0.2` etiketi imzasız (`verified: false`). Kaynak tarball'ı için `zeek-9.0.2.tar.gz.asc` (PGP) yayımlanıyor; tarball indirilmedi. |
| Windows/WSL uyumu | İmaj yalnızca `linux/amd64` ve `linux/arm64` için var. Docker Desktop'ın WSL2 Linux motoru amd64 (`6.18.58.1-microsoft-standard-WSL2`, cgroup v2), dolayısıyla uygun. |
| Yöntemin sağlaması | Aynı sorgu 9.0.1 için `sha256:524cb0ce…49dd0` verdi. Bu değer `deploy/production-example/Dockerfile.zeek` dosyasında zaten sabitli. |

**9.0.1 → 9.0.2 değişiklikleri** (sürüm notlarından):
- Güvenlik düzeltmeleri:
  - 2 kritik: tünellenmiş IP parçalarında ve SMTP BDAT'ta use-after-free.
  - 3 orta: DCE-RPC, broker.
  - 1 düşük: `from_json`.
- Davranış değişiklikleri:
  - `smb_mapping.log` yol regresyonu düzeltildi.
  - `DNS_unknown_opcode` weird'i artık bağlantı geçmişine `X` eklemiyor.
- Fikstürde SMB, SMTP, DCE-RPC ve bilinmeyen DNS opcode'u yok. Bu nedenle 14 Kasım (9.0.1) çıktısıyla **içerik farkı beklenmiyor**. Bu bir beklenti; gerçek koşuyla doğrulanmadı.

**Disk tahmini:** Yerel `zeek/zeek:9.0.1` imajı 699 MB. 9.0.2'nin sıkıştırılmış boyutu benzer (165,7 MB'a karşı 164,9 MB), bu yüzden açılmış hali ~0,7 GB *(tahmin)*. C: sürücüsünde 122 GiB boş.

## 2. Docker/WSL kaynak durumu

**Docker açılmadan önce** (salt okunur ölçüm):

| Kaynak | Değer |
|---|---|
| RAM | 15,25 GiB toplam, **7,79 GiB boş**; commit 14,72 GiB boş |
| Disk | C: 122,34 GiB boş. Windows kota sorgusu (`Win32_QuotaSetting`) bir ayar döndürmedi; kota tanımlı görünmüyor. |
| Docker Desktop | 4.100.1 kurulu ve kapalı (pipe ve süreç yok). `settings-store.json` içinde `AutoStart=False`, ama `HKCU\…\Run` altında "Docker Desktop" kaydı var. Bellek ve disk ayarı tanımlı değil (varsayılan). |
| Docker disk imajı | `docker_data.vhdx` 42.164.289.536 bayt (39,27 GiB). En son 5 Aralık 20:46'da yazılmış. |
| WSL | `wsl.exe` 3.0.5.0. Tek dağıtım `docker-desktop` (v2). `.wslconfig` yok; sanal makine belleği varsayılan sınırda (Docker'ın gördüğü toplam 7,38 GiB). |

**5 Aralık kaydı.** Docker 5 Aralık'ta düzgün kapanmıştı. Kapanış anında `agnobet-postgres-1` ve `agnobet-redis-1` çalışıyordu (backend log'undaki `exposer.Remove`, 17:46:41Z). AFET360'a ait port veya başlatma kaydı yoktu.

**Docker açıldıktan sonra** (kullanıcı onayıyla):

| Zaman | Olay | Boş RAM |
|---|---|---:|
| 22:10:05 | Docker Desktop, kurulu exe ile bir kez açıldı | — |
| 22:10:17 | Motor hazır (29.9.3, `desktop-linux`) | 4,90 GiB |
| 22:10:39 | `vmmemWSL` 2.134 MiB; Desktop süreçleri ~0,8 GiB | 4,76 GiB |
| 22:10:59–22:11:50 | 6 ölçüm, 10 saniye arayla | 4,87 → **5,28 → 5,27 GiB** |
| 22:12:15 | `docker desktop stop` (çıkış 0) | — |
| 22:13:23 | Docker/sanal makine süreci yok, pipe yok | 7,90 GiB |

**Ölçülen maliyet.** Docker Desktop ve sanal makine yaklaşık **2,5–3,0 GiB** RAM aldı (7,79 → 4,76–5,28 GiB). Faz 1'deki tahmin 1,2–2,4 GiB'ydi; ölçülen değer üst sınırın biraz üzerinde.

## 3. AFET360 izolasyonu

Docker açıldıktan hemen sonra envanter alındı (`inventory-after-start.json`):

| Durum | Konteyner |
|---|---|
| Çalışıyor (2) | `agnobet-postgres-1`, `agnobet-redis-1`: AğNöbet'in kendi konteynerleri, `unless-stopped`, 22:10:15'te başladı. Bu durum onayda kabul edilmişti. |
| AFET360 (5/5 durmuş) | `afet360-db-1`, `afet360-eq8a-closure-db-1`, `afet360-eq8c-quality-db-1`, `afet360-eq8d-quality-db-1`, `afet360-eq-runtime-postgis`. Hepsi `exited`, `restart=no`; `StartedAt` değerleri 4 Aralık veya öncesi. |
| Diğer (18) | AğNöbet'in eski deneme konteynerleri, hepsi `exited`. Bunlardan `unless-stopped` olanlar daha önce elle durdurulduğu için başlamadı. |

- AFET360 konteynerlerinin hiçbiri başlamadı. AFET360'a ve diğer konteynerlere hiçbir komut gönderilmedi (inspect hariç); hiçbiri durdurulmadı veya değiştirilmedi.
- Kapanış `docker desktop stop` ile yapıldı. AğNöbet'in postgres ve redis konteynerleri 5 Aralık'taki gibi Docker'ın kendi kapanışıyla durdu; restart politikaları değişmedi.
- **Kalan paylaşım riski:** Zeek çalışsaydı AFET360 ile aynı WSL2 sanal makinesini paylaşacaktı. Ağı kapalı olacağı için (`--network none`) AFET360'ın ağlarına ve volume'lerine erişemezdi. Etki yalnızca RAM ve CPU üzerinden olurdu.

## 4. Gerçek motor testi sonuçları

**Durum: BLOCKED. Motor çalıştırılmadı.**

| Kontrol | Sonuç |
|---|---|
| Konteyner kapısı (AFET360 çalışmıyor) | Geçti |
| RAM kapısı (boş RAM ≥ 5,5 GiB) | **Geçmedi**: en yüksek 5,28 GiB |
| İmaj çekme | Yapılmadı (`zeek/zeek:9.0.2` yerelde yok) |
| Sürüm doğrulaması (`zeek --version`) | Yapılmadı |
| Fikstür analizi | Yapılmadı |

**Hazırlanan ama çalıştırılmayan betik** (`scripts/zeek_run.py`):
- **İmaj kimliği:** İmaj yalnızca `zeek/zeek@sha256:72ce…` digest'iyle kullanılır. Image ID (`10906000…`), işletim sistemi ve mimari doğrulanır. `agnobet.zeek` dosyasının pin'i (`1ea7a1f5…`) kontrol edilir.
- **Önce sürüm yoklaması:** Aynı kısıtlarla ayrı bir konteynerde `zeek --version`, `tar` aracının varlığı, `id` ve cgroup `memory.max`/`cpu.max`/`pids.max` değerleri okunur.
- **Konteyner kısıtları:**
  - `--network none`, `--read-only`, `--cap-drop ALL`, `no-new-privileges`
  - `--user 65534:65534`
  - `--memory 512m --memory-swap 512m --cpus 1 --pids-limit 64`
  - `--restart no`, `--log-driver none`, `--pull never`
  - `org.agnobet.engine=zeek` ve `org.agnobet.phase=3` etiketleri
- **Bağlamalar:** PCAP ve betik dizini salt okunur bağlanır.
- **Log alanı:**
  - Loglar **16 MiB'lık tmpfs** üzerindeki `/output` dizinine yazılır; Docker bu boyutu zorlar.
  - Analiz bitince loglar konteynerin stdout'undan tar olarak aktarılır; host tarafında 16 MiB üst sınırı uygulanır.
  - Tar yalnızca düz `.log` dosyaları içerebilir; başka türde bir üye varsa betik reddeder.
- **Ölçüm ve kayıt:** cgroup `memory.peak` değeri okunur. Konteynerin `OOMKilled`, çıkış kodu ve sertleştirme ayarları `docker inspect` ile kaydedilir.
- **Temizlik:** Yalnızca betiğin başlattığı konteynerler silinir.

**Kısıtların uyumluluğu:**
- 14 Kasım'da Zeek 9.0.1, aynı resmî imaj ailesinde `--read-only --cap-drop ALL --no-new-privileges --network none` ve `65534:65534` kullanıcısıyla sorunsuz çalışmıştı (Faz 1, `phase-1-telemetry.md`).
- tmpfs ile log aktarma yöntemi yeni ve gerçek koşuda henüz denenmedi.

## 5. 14 Kasım referans karşılaştırması

**Yapılamadı**, çünkü motor çalışmadı.

**Referans** (`data/runs/596049a4…/zeek/`):
- Zeek 9.0.1, çıkış 0, 1,343 s.
- Loglar: `conn` 6, `dns` 2, `files` 1, `http` 1, `packet_filter` 1, `ssh` 1, `ssl` 1.
- Ingest: 13 kayıt → 11 normalize edilmiş; `zeek.files` ve `zeek.packet_filter` atlanmış.
- PCAP SHA `4ee8ebdd…6cf88c`.

**Planlanan karşılaştırma:**
- Log adı kümesi ve log başına kayıt sayısı karşılaştırılacak.
- Alanlar karşılaştırılırken koşuya özgü değerler çıkarılacak: `uid`, `fuid` ve bunlara yapılan referanslar, `packet_filter.ts`.
- Bağlantıların community-id değerleri eşit olmalı; zaman damgaları UTC epoch olarak eşit olmalı.
- 9.0.2'nin yeni alan veya log farkları ayrıca kaydedilecek.

## 6. Üretilen Zeek logları

**Yok.** Bu fazda Zeek logu üretilmedi; yeni bir koşu dizini veya kayıt oluşmadı.

## 7. AğNöbet ingest entegrasyonu

**Gerçek 9.0.2 çıktısıyla doğrulanamadı.** Mevcut Zeek ingest yolu kayıtlı 9.0.1 çıktısıyla yeniden test edildi:

| Test kümesi | Sonuç |
|---|---|
| Zeek'e özgü ingest testleri (`-k zeek`, entegrasyon dışı) | **11 geçti** |
| Ingest süiti (entegrasyon dışı) | 350 geçti, 1 atlandı |
| Windows çalışma zamanı (`professional-live`); Suricata gerçek motor, kaynak güveni, tekilleştirme, alarm/olay/kanıt dahil | **243 geçti** |
| API, şema, dedektör, korelasyon | 243 geçti |
| Zeek ingest **entegrasyon** testleri (`-m integration -k zeek`) | **4 hata**: PostgreSQL'e bağlanırken `TimeoutError`. Bu testler canlı PostgreSQL gerektiriyor; Docker kapalı. Kod regresyonu değil, ortam önkoşulu. |

**Faz 1'de doğrulanmış ve hâlâ geçen sözleşmeler:**
- Zeek 9 akışları sözleşme dışındaysa atlanıyor.
- Suricata ve Zeek aynı akışları ayrı kayıtlar olarak tutuyor.
- Çalışma zamanı ile ingest, 24/24 kayıtta aynı sonucu veriyor.
- Çevrimdışı normalleştirici canlı ve dış etiketleri reddediyor.

**Planlanan SOC zinciri** (motor çalıştığında): Aynı fikstür için yerel Suricata 8.0.8 (`native_suricata.analyze`) ve Zeek 9.0.2 loglarından birleşik bir koşu dizini kurulur. Manifestte şu bilgiler bulunur:
- `zeek.version = 9.0.2` ve `status = succeeded`; bu alan yalnızca gerçek koşudan sonra yazılır.
- `platform = docker-linux`
- imaj digest'i

`LocalSocStore` ile şunlar doğrulanır:
- `lab_simulation` etiketi
- `zeek-offline` producer
- tek bir SID sinyali
- `pcap → sensor → observation → signal → incident` kanıt zinciri

## 8. RAM ve disk ölçümleri

| Ölçüm | Değer |
|---|---|
| Docker açılmadan önce boş RAM | 7,79 GiB |
| Docker hazır olduğunda | 4,90 GiB |
| En düşük / sabit | 4,76 GiB / 5,27–5,28 GiB |
| `vmmemWSL` çalışma kümesi | 2.134 → 1.942 MiB |
| Docker Desktop süreçleri | ~0,8 GiB çalışma kümesi |
| Kendiliğinden başlayan konteynerler | redis 11,03 MiB, postgres 35,72 MiB (`docker stats`) |
| Kapandıktan sonra boş RAM | 7,90 GiB |
| Zeek konteyneri tepe belleği | **Ölçülmedi** (çalışmadı) |
| Disk: `docker_data.vhdx` | 42.164.289.536 bayt, açılış öncesi ve kapanış sonrası **aynı** |
| Depoya eklenen kanıt | 48 KiB |
| Depo dışı | `%LOCALAPPDATA%\AgNobet\zeek-phase3\` (yalnızca ölçüm dosyaları, <50 KiB) |

**5,5 GiB eşiğinin kökeni:** Faz 1'de belirlendi. 2 GiB host rezervi, ~2,4 GiB sanal makine, 512 MiB Zeek ve pay toplamından geliyor.

**Bu ölçüme göre gereken başlangıç RAM'i:** Docker açılmadan önce **en az ~8,5 GiB boş RAM** gerekiyor. Hesap: 5,5 GiB eşik + ~2,5–3,0 GiB Docker maliyeti.

## 9. Kalan engeller

1. **RAM (asıl engel).** Docker Desktop'un sanal makine yükü bu makinede ~2,5–3,0 GiB. Bugünkü 7,8 GiB boş RAM ile 5,5 GiB eşiği aşılamıyor. Seçenekler, her biri kullanıcı kararı gerektirir:
   - a) Docker açılmadan önce ≥8,5 GiB boş RAM sağlamak; örneğin başka uygulamaları kapatarak. Ayar değişikliği gerektirmez.
   - b) `.wslconfig` ile WSL bellek sınırı (ör. `memory=3GB`): sanal makineyi küçültür ama **AFET360'ı da etkiler** ve sistem ayarı değişikliğidir. Bu fazda yasaktı.
   - c) Eşiği düşürmek: kullanıcı onayı olmadan yapılamaz; önerilmiyor.
   - Not: postgres ve redis'i durdurmak yalnızca ~47 MiB kazandırır ve yasaktı. Engeli çözmez.
2. **Zeek'in yerel Windows sürümü yok.** Faz 1'de belirtildiği gibi resmî Windows ikilisi yok; kaynaktan derleme deneysel. Docker/WSL'siz bir yol şu an yok.
3. **Gerçek motor sonuçları eksik.** 9.0.2 çıktısı, 14 Kasım karşılaştırması, ingest ve SOC zinciri gerçek koşu yapılana kadar **doğrulanmamış** sayılır.
4. **Entegrasyon testleri** canlı PostgreSQL gerektiriyor; Docker kapalıyken koşamıyor.
5. **Docker Run kaydı.** `HKCU\…\Run` altında Docker Desktop kaydı var, ama `AutoStart=False`. Oturum açılışında Docker'ın kendiliğinden açılıp açılmadığı bu fazda gözlenmedi. Değiştirilmedi.
6. **Sabitlenmiş sürüm.** Proje Zeek'i 9.0.1'de tutuyor (`ZEEK_IMAGE`, `Dockerfile.zeek`). 9.0.2'ye geçiş ayrı bir karar: güvenlik düzeltmeleri var, ama kabul yeniden koşulmalı.

## 10. Sonraki birleşik IDS entegrasyon adımı

1. **Faz 3'ü yeniden denemek.** Kullanıcı ≥8,5 GiB boş RAM sağladığında aynı onaylı akış tekrarlanır:
   1. Docker'ı aç.
   2. Konteyner ve RAM kapısını kontrol et.
   3. İmajı yalnızca `zeek/zeek@sha256:72ce…` digest'iyle çek.
   4. `scripts/zeek_run.py` ile sürüm yoklamasını ve fikstür analizini yap.
   5. Docker'ı kapat.

   Ek kapı: Zeek çalışırken boş RAM ~4 GiB'nin (2 GiB rezerv + pay) altına inerse konteyner kendi sınırı içinde sonlandırılır.
2. **14 Kasım karşılaştırması ve ingest** (§5, §7). Sonuçlar `normalize_zeek` ve sözleşme testleriyle doğrulanır.
3. **Birleşik koşu manifesti.** Aynı PCAP için:
   - Suricata 8.0.8 yerel Windows'ta (`windows-native`, hash'i sabitli)
   - Zeek 9.0.2 Docker'da (`docker-linux`, digest'i sabitli)

   Manifestte iki motorun platformu ve kimliği ayrı tutulur. Bir motor çalışmadıysa `not_run` yazılır ve sürüm uydurulmaz.
4. **`native_zeek` adaptörü.** `native_suricata` ile aynı korumalar:
   - digest pin
   - 512 MiB, 1 CPU, zaman aşımı
   - tmpfs log alanı
   - yalnızca çevrimdışı kaynak etiketleri
   - atomik manifest; başarısız koşu manifest yayımlamaz
   - Docker kapalıysa `docker_unavailable`, RAM düşükse `insufficient_memory` hatası; Docker'ı **kendiliğinden açmaz**

   Gerçek motor testleri, Docker kapalıyken taklit edilmeden atlanmalı.
5. **SOC doğrulaması.** Community-id ile Suricata ve Zeek akışları eşleştirilir; ama kayıtlar ayrı kalır. Tek bir uyarı sinyali, iki motorun kanıtını taşır. Olay → kanıt zinciri `lab_simulation` etiketiyle doğrulanır.
6. **Ancak bunlardan sonra:** Zeek 9.0.2'ye yükseltme kararı (`ZEEK_IMAGE` ve `Dockerfile.zeek` pin'leri) ve Docker 4M kabulünün yeniden koşulması. Docker yapılandırmasındaki `vars` kusuru da o adımda düzeltilir.

---

### Kanıt dosyaları (`docs/evidence/zeek-phase3/`)

| Dosya | İçerik |
|---|---|
| `gate-timeline.txt` | Açılış, kapı ve kapanış zaman çizelgesi |
| `inventory-after-start.json` | Açılıştan hemen sonra 25 konteynerin adı, durumu, restart politikası, başlangıç zamanı ve Compose projesi |
| `ram-samples.txt` | Kapı sırasında 6 RAM ölçümü |
| `shutdown-check.txt` | Kapanış doğrulaması |
| `zeek-images-local.txt` | Yereldeki Zeek imajları (9.0.2 yok) |
| `docker-info.txt` | Sanal makinenin CPU, bellek, çekirdek ve cgroup bilgisi |
| `registry/` | 9.0.2 index, linux/amd64 manifesti ve image config'i (yalnızca metadata) |
| `scripts/zeek_run.py` | Hazırlanan, **çalıştırılmamış** sertleştirilmiş koşu betiği |

**Bu fazda yapılmayanlar:**
- Fiziksel yakalama, tarama veya saldırı.
- Docker/WSL ayar değişikliği, `.wslconfig`, `wsl --shutdown`.
- AFET360 veya diğer konteynerlere komut, durdurma veya değiştirme.
- İmaj çekme, Zeek koşusu.
- Suricata profilinin veya Docker kabul kanıtlarının değiştirilmesi.
- ZIP, commit veya push.
