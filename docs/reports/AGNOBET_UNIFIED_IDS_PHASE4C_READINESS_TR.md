# AğNöbet — Faz 4C: Gerçek Loopback Yakalama ve Çift Motor Kabul Hazırlığı

10 Aralık 2026 · Dal `checkpoint/final-completion-phase1` · Başlangıç `45e300735a747a9ba690b992ca816cb63d3580a0` · Commit yapılmadı

## Özet

Bu fazda yakalama başlatılmadı, ağ taraması veya lab trafiği üretilmedi, Docker Desktop başlatılmadı, ZIP üretilmedi.

**Ana karar:** Ham PCAP'in diske yazılması **BLOCKED**.

- Disk şifrelemesi yönetici yetkisi olmadan doğrulanamadı (bölüm 3).
- Talimat gereği bu durumda ham PCAP spool'u başlatılamaz.
- Yalnız bellekte çalışan alternatif araştırıldı. Zeek için mümkün; sabitlenmiş Suricata için named pipe ile mümkün değil.

**Bu fazda kodda yapılanlar:**

1. **Kısmi başarısızlıktan güvenli kurtarma:** Suricata başarılı, Zeek başarısız olan bir parçaya Zeek aynı koşuya, yerinde eklenir. Suricata yeniden çalışmaz, kayıt/sinyal/olay çiftlenmez.
2. **Önceden var olan bir çiftlenme hatası kapatıldı:** Zeek sonradan hazır olduğunda `analyze_offline` aynı PCAP için yeni bir Suricata koşusu üretiyordu.
3. **Yalnız-lab kapısı:** Ham spool hattı, canlı kabule kadar yalnız Npcap Loopback lab bağdaştırıcısından başlatılabilir.
4. **Testlerin WSL başlatmasını engelleyen koruma eklendi.** Bölüm 0'daki olay nedeniyle.

## 0. Bu fazda yaşanan izinsiz WSL başlatması (açık bildirim)

Zeek tamamlama özelliğinin ilk sürümünde hattın varsayılan ayarı gerçek `ids_engines.complete_zeek` ve gerçek `zeek_health` idi. Bu varsayılanla çalışan iki deterministik test koşusu, sahte motor yerine **gerçek WSL Zeek'i 3 kez başlattı**.

| Ayrıntı | Değer |
|---|---|
| Etkilenen testler | `test_zeek_failure…` (2 kez), `test_docker_or_missing_zeek…` (1 kez) |
| İşlenen veri | Yalnız doğrulanmış lab fikstürü (`4ee8ebdd…`); ağ yakalaması yok |
| Bellek kapısı | Geçti: VM öncesi ~6,3 GiB boş, 5,5 GiB kapısının üzerinde |
| Docker Desktop | Kapalıydı |
| Zeek tepe bellek | ~98,9 MiB (cgroup sınırı 512 MiB), `oom_kill` 0 |
| Kapanış | `wsl_zeek` dağıtımı her koşudan sonra sonlandırdı; kontrol anında çalışan dağıtım yoktu |

Bu, talimattaki "WSL Zeek başlatılması için açık onay" koşulunun ihlalidir. Düzeltmeler:

- Hattın Zeek tamamlama ayarı artık **varsayılan olarak kapalı** (`complete=None`, `zeek_ready=False`). Sunucu tarafında açıkça bağlanmadıkça hiçbir motora ulaşmaz.
- `conftest.py` içine otomatik bir koruma eklendi: `AGNOBET_REAL_ENGINES=1` verilmedikçe testlerde `wsl_zeek.wsl_exe()` hata verir (`test_tests_cannot_start_wsl_by_accident`).
- **Önceden var olan bir sorun da bulundu:** `test_wsl_zeek.py::test_real_engine_distribution_matches_the_pins`, Zeek dağıtımı yüklü olduğu sürece her tam test koşusunda WSL'yi başlatıyordu. Önceki fazlardaki tam test koşuları da bu yüzden WSL'yi kısa süreliğine başlatmış olmalı. Bu test artık aynı `AGNOBET_REAL_ENGINES=1` koşuluna bağlı.

## 1. Başlangıç ve korunan sürümler

| Kontrol | Sonuç |
|---|---|
| HEAD | `45e3007` (Faz 4B `55058de`, gizlilik `45e3007`); başlangıçta çalışma ağacı temiz |
| `sensors/` (Suricata/Zeek profilleri, kurallar, `sandbox.sh`, `wsl.conf`, `agnobet.zeek`) | Değişmedi |
| Suricata 8.0.8 | `ready`; ikili `5afc463e…` ve profil doğrulandı; Job Object 512 MiB / 120 sn |
| Zeek 9.0.2 | `ready`; `agnobet-zeek-9.0.2` yüklü, imaj `sha256:72ce114e…`. Durum kayıt defterinden okundu, WSL başlatılmadı. |
| Bellek kapıları | Değişmedi: host 2 GiB, commit 1 GiB, Zeek 5,5 GiB, disk tabanı kota + 2 GiB |
| PortScan lab sınırları | Değişmedi: 100 port, 20/sn, 8 soket, 95 paket/sn durdurma, ≤ 60 sn, tek deneme |
| Paket ve eski kanıtlar | Değişmedi; yeni ZIP yok |

## 2. Gerçek yakalama öncesi güvenlik (salt okunur)

Kanıt: [`docs/evidence/capture-phase4c/preflight-readonly.json`](../evidence/capture-phase4c/preflight-readonly.json)

| Kontrol | Sonuç |
|---|---|
| `127.77.0.10` ve `127.77.0.20` | Loopback Pseudo-Interface 1, `127.0.0.0/8`, sonraki atlama yok. **PASS** |
| Lab adresi atanmış bağdaştırıcı | 0. **PASS** |
| IP yönlendirme açık arabirim | 0. **PASS** |
| Fiziksel bağdaştırıcılar | Wi-Fi (bağlı) ve Ethernet (bağlı değil). Hiçbiri kullanılmadı. Hat artık fiziksel bağdaştırıcıdan ham spool'u reddediyor (`physical_capture_not_accepted`). **PASS** |
| Npcap | Hizmet çalışıyor; dumpcap 5.0.0; `\Device\NPF_Loopback` listelendi. **PASS** |
| Lab BPF süzgeci (koddan) | `ip and host 127.77.0.20 and src net 127.77.0.0/24 and dst net 127.77.0.0/24`; bağlantı türü NULL. **PASS** |
| Açık süreç ve dinleyiciler | dumpcap/tshark 0; Docker Desktop 0; 127.77.* / 47631 / 47632 dinleyicisi 0; 127.77.* bağlantısı 0. **PASS** |
| BitLocker / cihaz şifreleme | **NOT VERIFIED**. Bölüm 3. |
| RAM | 7.450 MiB boş / 15.611 MiB; boş commit 15.096 MiB. **PASS** |
| Disk | C: 119,8 GiB boş; önerilen kota 256 MiB + 2 GiB taban. **PASS** |
| Docker Desktop kapalı | **PASS** |
| Zeek WSL izolasyonu (koddan ve pinlerden) | Boş ağ ad alanı, Windows sürücüleri bağlı değil, interop kapalı, 65534 kullanıcısı, salt okunur kök, cgroup 512 MiB / 1 CPU / 64 görev, swap yok. **PASS** (çalışırken yeniden doğrulanmadı) |
| Spool dizini izinleri | Profil `%LOCALAPPDATA%\AgNobet\ProfessionalLive`: yalnız SYSTEM ve geçerli kullanıcı (devralınan); başka kimlik 0. `pcap-spool` henüz yok, oluşturulmadı. **PASS** |
| Kota, saklama, parça sınırları (koddan) | Kota 64–2048 MiB, saklama 1–72 sa, parça 60 sn / 16 MiB, `-b files:` yok (üzerine yazma yok), `-a files:N` tavanı. **PASS** (deterministik testler) |
| Dosya kapanışı, atomik mühürleme, SHA-256 | En yeni dosya üretici çalışırken okunmuyor; kopuk kuyruk yalnız üretici durunca kesiliyor; `.done` işaretçisi, salt okunur parça, sahiplenmede yeniden hash, motor hash'i mühürle aynı olmalı. **PASS** (deterministik) / gerçek dumpcap ile **NOT VERIFIED** |

## 3. BitLocker ve PCAP gizlilik durumu

| Kaynak | Sonuç |
|---|---|
| İşletim sistemi | Windows 11 Home Single Language. BitLocker yönetimi yok; yalnız donanım destekliyorsa "Cihaz şifreleme" olabilir. |
| `manage-bde -status C:` | Yönetici yetkisi gerekiyor; erişim reddedildi |
| WMI `Win32_EncryptableVolume` | Erişim reddedildi |
| Kabuk özelliği `System.Volume.BitLockerProtection` (C:) | `7`. Belgelenmiş "açık" değeri `1` değil; anlamı yönetici denetimi olmadan doğrulanamaz. |

**Karar: NOT VERIFIED, ham PCAP'in diske yazılması BLOCKED.** Hiçbir spool dizini oluşturulmadı.

Kullanıcının yapabileceği doğrulama (yönetici PowerShell):

```powershell
manage-bde -status C:
```

`Protection Status: Protection On` ve `Percentage Encrypted: 100%` görülürse bu engel kalkar. Alternatif: Ayarlar → Gizlilik ve güvenlik → Cihaz şifreleme ekranında "Açık".

**Yalnız bellekte işleme araştırması:**

| Yol | Sonuç |
|---|---|
| Zeek | Zaten bellekte: PCAP base64 olarak stdin'den sandbox'taki 8 MiB tmpfs'e gidiyor; Windows diskine ham PCAP yazmıyor. `.wslconfig` yok, yani WSL VM'inin bellek ve swap ayarları varsayılan. VM belleğinin ana makinedeki swap dosyasına yazılmayacağı garanti değil; cgroup içinde swap kapalı. |
| Suricata, named pipe ile (`-r \\.\pipe\…`) | **Mümkün değil.** Sabitlenmiş 8.0.8 `pcap: Invalid argument` verdi ve okuyucu başlamadı; süreç kendiliğinden çıkmadı, deneme zaman aşımıyla sonlandırıldı. Yalnız lab fikstürü kullanıldı; ağ ve WSL yok. Kanıt: [`suricata-pipe-probe-result.json`](../evidence/capture-phase4c/suricata-pipe-probe-result.json), betik: [`suricata_pipe_probe.py`](../evidence/capture-phase4c/suricata_pipe_probe.py). |
| Suricata stdin | `--help` içinde belgelenmiş bir stdin modu yok (`-r <path>` yalnız dosya/dizin) |
| Suricata'nın kendi Npcap canlı modu (`-i`/`--pcap`) | Teknik olarak dosyasız olurdu, ama ikinci bir yakalama oturumu açar ve sabitlenmiş çevrimdışı profilin yasakladığı canlı bayrakları gerektirir. Kapı değişikliği olduğu için yapılmadı ve önerilmiyor. |
| `FILE_FLAG_DELETE_ON_CLOSE` / geçici dosya özniteliği | Önbellekte tutmayı kolaylaştırır, diske yazılmamayı garanti etmez. Şifrelemenin eşdeğeri sayılmaz. |
| EFS | Windows Home'da yok |

**Öneri:** Disk şifrelemesini yönetici olarak doğrulayın. Doğrulanamazsa, kalan risk ancak yazılı kabulle (ayrı karar) taşınabilir.

## 4. Gerçek motorların hazır olma durumu ve kaynak bütçesi

| Motor | Durum | Sınır | Ölçülen tepe (önceki ve bugünkü fikstür koşuları) |
|---|---|---|---|
| Suricata 8.0.8 (Windows) | ready | Job Object 512 MiB, 120 sn | 45,1 MiB, 0,31 sn (Faz 4B) |
| Zeek 9.0.2 (WSL2) | ready | cgroup 512 MiB, 1 CPU, 64 görev, 120 sn | 99,4 MiB (4B); ~98,9 MiB (bugün, bölüm 0); 22 pid; `oom_kill` 0 |
| WSL VM ek yükü | — | VM açılmadan ≥ 5,5 GiB boş | VM açıkken 0,7–1,1 GiB; kapanıştan ~40 sn sonra geri veriliyor (4B) |
| Spool diski | — | kota + 2 GiB taban | Öneri: 256 MiB kota, 1 sa saklama, snaplen 512 |

**Uçtan uca zincirin durumu:**

| Halka | Durum |
|---|---|
| Npcap Loopback → tek izinli dumpcap oturumu | Kod hazır, gerçek dumpcap ile **NOT VERIFIED**. Disk şifrelemesi nedeniyle **BLOCKED**. |
| Sınırlı geçici PCAP → tamamlanma ve hash | Deterministik **PASS** |
| Windows Suricata | Gerçek motor fikstürle **PASS** (4B). Canlı kaynaklı parça için **BLOCKED** (bölüm 6, eksik 3). |
| WSL Zeek | Gerçek motor fikstürle **PASS** (4B). Canlı kaynaklı parça için **BLOCKED**. |
| Normalizasyon, korelasyon, SOC sinyali, alarm, olay, kanıt | Fikstürle **PASS**. `lab_live` kaynaklı motor koşusu için **BLOCKED**. |

## 5. Kısmi başarısızlık kontrolleri (deterministik)

Yeni testler: `test_capture_pipeline.py` içinde 6, `test_ids_engines.py` içinde 2.

| Durum | Davranış | Test | Sonuç |
|---|---|---|---|
| Suricata başarılı, Zeek başarısız | Suricata sonucu yayımlanır ve kaybolmaz (13 kayıt). Parça `partial`, `retained` dizininde tutulur. | `test_zeek_failure…` (4B) | PASS |
| Zeek sonradan hazır | Zeek **aynı koşuya** eklenir (aynı `run_id`); Suricata 1 kez çalışmış olarak kalır. Defter `analysis/analysed/engine=zeek`; parça güvenli silinir. | `test_zeek_completion_adds_zeek_to_the_same_run…` | PASS |
| Çift kayıt/sinyal/olay yok | Tamamlanan koşunun kayıt (24 = 13 + 11), sinyal ve olay sayıları, tek geçişte iki motorla işlenmiş referansla birebir aynı. `duplicate_event_ids` 0. SOC yeniden başlatılınca da aynı. | aynı test | PASS |
| Zeek hazır değil (bellek kapısı, Docker) | Deneme harcanmaz, defter kaydı yazılmaz | `test_zeek_completion_failures_are_bounded…` | PASS |
| Zeek sürekli başarısız | En fazla 3 deneme (`analysis_attempt_failed`, `engine=zeek`), sonra audit `capture.spool_zeek_retry_exhausted`. Suricata sonucu ve manifest korunur; `zeek/` çıktısı oluşmaz; parça saklanır. | aynı test | PASS |
| Saklanan parça değişmiş | Yeniden hash → karantina (`integrity_mismatch`); motor çağrılmaz | `test_zeek_completion_rehashes…` | PASS |
| Tamamlanamayan parçanın saklama süresi dolar | Defter kaydıyla silinir (`retention_expired_retained`) | aynı test | PASS |
| Tamamlama bağlanmamışsa | Hiçbir motora ulaşılmaz | `test_zeek_completion_is_off_unless_wired` | PASS |
| `analyze_offline` aynı PCAP'i yeniden görür | Suricata-yalnız koşu yerinde tamamlanır; ikinci Suricata koşusu yok; üçüncü çağrı `duplicate` | `test_analyze_offline_completes_a_suricata_only_run…` | PASS |
| `complete_zeek` güvenliği | Farklı bayt → `pcap_hash_mismatch`; `lab_live` köken → reddedilir; Zeek hazır değil → neden kodu | `test_complete_zeek_refuses…` | PASS |
| Ham spool yalnız lab | Fiziksel bağdaştırıcı izni kaydedilebilir, ama hat başlamaz; sahte `lab` bayrağı tek başına yetmez | `test_raw_spool_is_lab_loopback_only…` | PASS |

**Başarılı ve başarısız motor sonuçları ayrı gösteriliyor:**
- Defterde her analiz satırı `engines.suricata` ve `engines.zeek` için ayrı `status`/`version`/`error_code` taşır.
- `ledger_summary` artık `analysed`, açık `partial` ve `zeek_completed` sayaçlarını ayrı veriyor; tamamlanan parça iki kez sayılmıyor.
- Manifestte `engines.zeek.completion_attempts` ve `unified.zeek_completion.suricata_rerun: false` var.

## 6. Kaynak ve kanıt doğruluğu

| Gereksinim | Durum |
|---|---|
| `lab_live` / `virtual_lab_validation` ayrımı | Lab yakalaması `lab_live` kökenini ve `acceptanceKind: virtual_lab_validation`, `physicalNetwork: false` alanlarını taşır (PortScan lab, mevcut). Hat, lab bağdaştırıcısında kökeni `lab_live` yapar. |
| Sensör kimliği, motor sürümü, kanıt hash'i, zaman damgası | Manifest ve olaylarda var; Zeek 9.0.2 yalnız WSL koşusunda 9.0.2 sensörüne atanır |
| Tekrar işleme durumu | Defterde `duplicate`, `duplicate_of`, `engine=zeek`, `attempt` |
| Gerçek tespit ile ham telemetri ayrımı | `unified_summary`: `records` (telemetri) ≠ `signals` (dedektör çıktısı) ≠ `incidents` |
| PortScan dedektörü ve motor telemetrisi ayrı | PortScan, `capture.py`'nin bellek içi metadata akışından (`live_ids`) çalışır. Suricata/Zeek kayıtları ayrı motor koşusudur; motor çıktısı tek başına PortScan alarmı üretmek zorunda değildir ve öyle sayılmaz. |
| Lab paketleri fiziksel canlı veri gibi gösterilmez | `live` kökeni yalnız fiziksel bağdaştırıcıda oluşur ve bu fazda hat fiziksel bağdaştırıcıyı reddeder |

## 7. Eksik entegrasyonlar

| # | Eksik | Neden önemli | Gerekli karar |
|---|---|---|---|
| 1 | **Tek dumpcap oturumu iki tüketiciyi beslemiyor.** PortScan dedektörü `capture.py`'nin `-w -` akışını kullanıyor; spool hattı ayrı bir dumpcap halkası açıyor. | Aynı anda ikisi çalışırsa iki yakalama oturumu olur; "tek izinli oturum" koşulu sağlanmaz. | Önerilen tasarım: tek `dumpcap -w -` → AğNöbet kayıtları bellekte okur → (a) PortScan dedektörü, (b) 60 sn / 16 MiB parça yazıcı ve mühür. Uygulanmadı. |
| 2 | Sunucuda spool yaşam döngüsü yok: `POST /ids/spool/consents`, `/start`, `/stop` (admin + CSRF + audit), tek `CapturePipeline`, `tick` döngüsü, açılışta `recover`, kapanışta `finalize` | Hat yalnız testlerden çalıştırılabiliyor | Kod değişikliği; ayrı onay |
| 3 | **`lab_live` kaynaklı motor koşuları reddediliyor** (`analyze_offline`, `native_suricata.analyze`, `soc_engine._parse_run_events`) | Gerçek loopback parçası bugün `failed / live_origin_not_accepted` olarak saklanır, SOC'ye ulaşmaz | Güvenlik kapısı değişikliği; açık onay gerekir (yalnız `lab_live`, `liveCounted` ve kaynak ayrımı korunarak) |
| 4 | Zeek tamamlama sunucuda bağlı değil (`complete=ie.complete_zeek`, `zeek_ready=zeek_health`) | Varsayılan bilerek kapalı | 2 ile birlikte |
| 5 | Disk şifrelemesi doğrulanmadı | Ham PCAP BLOCKED | Kullanıcının yönetici doğrulaması |
| 6 | Gerçek dumpcap halkası doğrulanmadı (kapanış, `-a files:N`, `truncated_tail_bytes`) | Yalnız sahte süreçlerle test edildi | Aktif kabulde |
| 7 | 30–60 dk kaynak testi | Yapılmadı | Aktif kabulde |

## 8. Aktif laboratuvar için gereken kesin izin kapsamı

Bu bölümdeki hiçbir işlem yapılmadı. Her madde ayrı ve açık onay ister. **Önkoşul:** Bölüm 7'deki 1–3 numaralı eksikler ayrı onayla tamamlanmalı ve 5 numaralı disk şifrelemesi doğrulanmalı.

1. **Npcap Loopback yakalaması:**
   - Cihaz `\Device\NPF_Loopback`, bağlantı türü NULL.
   - BPF süzgeci `ip and host 127.77.0.20 and src net 127.77.0.0/24 and dst net 127.77.0.0/24`.
   - Tek dumpcap oturumu, en fazla 5 dk, snaplen 512. Fiziksel bağdaştırıcı yok.
2. **Geçici ham PCAP'in diske yazılması:**
   - Yalnız disk şifrelemesi doğrulandıktan sonra.
   - Konum: `%LOCALAPPDATA%\AgNobet\ProfessionalLive\pcap-spool\<oturum>` (yalnız kullanıcı ACL'si).
   - Kota 256 MiB, parça 60 sn / 16 MiB, saklama 1 sa.
3. **Kontrollü lab bağlantıları:**
   - Yalnız `127.77.0.10 → 127.77.0.20`.
   - ≤ 100 TCP portu, ≤ 20 deneme/sn, ≤ 8 eşzamanlı soket, ≤ 60 sn.
   - 95 paket/sn ölçümle otomatik durdurma; durdurulursa tekrar yok.
   - DDoS/flood yok.
4. **WSL Zeek başlatma:**
   - Yalnız `agnobet-zeek-9.0.2`.
   - VM açılmadan önce ≥ 5,5 GiB kullanılabilir RAM, Docker Desktop kapalı.
   - Sonunda yalnız bu dağıtım sonlandırılır; `--unregister` yok.
5. **Disk/RAM sınırları:**
   - Host rezervi 2 GiB, commit rezervi 1 GiB.
   - Suricata 512 MiB Job Object, Zeek 512 MiB cgroup.
   - Disk kota + 2 GiB taban.
   - Kaynak baskısında üretici durur, analiz bekler.
6. **Temizlik:**
   - Analiz edilen parça hemen sıfırlarla üzerine yazılıp silinir.
   - `partial` / `failed` / karantina parçaları en geç 1 sa sonra defter kaydıyla silinir.
   - Oturum sonunda `finalize` doğrulaması; kalan dosya listesi raporlanır.

## 9. Testler

| Paket | Sonuç |
|---|---|
| professional-live pytest (backend, capture/spool, motor adaptörleri, kaynak etiketleri, RBAC/CSRF, RAM/disk/hata toleransı, güvenli kapanış) | 324 geçti, 2 atlandı (gerçek motor testleri; `AGNOBET_REAL_ENGINES=1` gerekir) |
| `test_capture_pipeline.py` | 27 geçti (6 yeni) |
| `test_ids_engines.py` + `test_wsl_zeek.py` | geçti (2 yeni) |
| Ingest (`-m "not integration"`) | 350 geçti, 1 atlandı (4B ile aynı) |
| API / dedektör / korelatör (`-m "not integration"`) | 87 + 65 + 46 = 198 geçti (4B ile aynı) |
| Entegrasyon testleri (`integration` işaretli; PostgreSQL + Redis ister) | Çalıştırılmadı: Docker kapalı kalmalı. Seçim olmadan denendiğinde bağlantı reddiyle hata verdiler. Bu uygulamalar değişen modüllerin hiçbirini içe aktarmıyor. |
| Vitest | 42 dosya, 635 test geçti |
| TypeScript (`tsc --noEmit`), ESLint (`--max-warnings=0`) | Çıkış kodu 0 |
| Ruff | Yeni kural ihlali yok. Bu dosyalar depo ayarındaki 100 karakter sınırını zaten aşıyor; eklenen satırlar dosyaların mevcut 120 karakter düzeninde. |

## 10. PASS / FAIL / BLOCKED / NOT VERIFIED

| # | Kalem | Sonuç |
|---|---|---|
| 1 | Git durumu ve korunan sürümler | PASS |
| 2 | Loopback hedefleri ve yönlendirme izolasyonu | PASS |
| 3 | Fiziksel bağdaştırıcı izolasyonu (hat düzeyinde kapı) | PASS |
| 4 | Npcap Loopback cihazı | PASS |
| 5 | BitLocker / cihaz şifreleme | NOT VERIFIED |
| 6 | Ham PCAP'in diske yazılması | BLOCKED |
| 7 | Yalnız bellekte işleme | Zeek: mümkün (mevcut). Suricata: FAIL (named pipe desteklenmiyor). |
| 8 | RAM ve disk bütçesi | PASS |
| 9 | Docker Desktop kapalı | PASS |
| 10 | Zeek WSL izolasyonu (yapılandırma ve pinler) | PASS |
| 11 | Spool izinleri, kota, saklama | PASS |
| 12 | Dosya kapanışı, atomik mühür, SHA-256 | PASS (deterministik) / NOT VERIFIED (gerçek dumpcap) |
| 13 | Gerçek motorların hazır olması | PASS |
| 14 | İki motorun aynı parça üzerinde çalışması | PASS (fikstür, 4B) / BLOCKED (canlı parça) |
| 15 | Kısmi başarısızlık, yalnız Zeek yeniden işleme, çiftlenme yok | PASS (deterministik) |
| 16 | Karantina ve saklama kuralları | PASS (deterministik) |
| 17 | Tek dumpcap oturumunun PortScan ve spool'u birlikte beslemesi | NOT VERIFIED (uygulanmadı) |
| 18 | `lab_live` motor sonuçlarının SOC'ye yayımlanması | BLOCKED (kapı değişikliği onayı gerekir) |
| 19 | Aktif lab yakalaması ve tarama | Yapılmadı (onay bekliyor) |
| 20 | Testlerin gerçek WSL'yi başlatmaması | PASS (yeni koruma); bu fazda 3 izinsiz fikstür koşusu oldu (bölüm 0) |

## Değişen ve eklenen dosyalar (commit edilmedi)

| Dosya | Değişiklik |
|---|---|
| `deploy/professional-live/ids_engines.py` | `complete_zeek`, `find_suricata_only`, `run_dir_for`; `analyze_offline` Suricata-yalnız koşuyu yerinde tamamlar |
| `deploy/professional-live/capture_pipeline.py` | `_complete_partials`, yalnız-lab kapısı, `engine` defter alanı, ayrı `zeek_completed` sayacı; tamamlama varsayılan olarak kapalı |
| `deploy/professional-live/soc_engine.py` | `add_run`, yüklü bir koşuya eklenen yeni motor kayıtlarını (yalnız yenilerini) alır |
| `deploy/professional-live/conftest.py` | Testlerde WSL başlatma koruması |
| `deploy/professional-live/test_capture_pipeline.py`, `test_ids_engines.py`, `test_wsl_zeek.py` | 8 yeni test; gerçek pin testi `AGNOBET_REAL_ENGINES=1` koşuluna bağlandı |
| `docs/evidence/capture-phase4c/` | `preflight-readonly.json`, `suricata-pipe-probe-result.json`, `suricata_pipe_probe.py` |
| `docs/reports/AGNOBET_UNIFIED_IDS_PHASE4C_READINESS_TR.md` | Bu rapor |
