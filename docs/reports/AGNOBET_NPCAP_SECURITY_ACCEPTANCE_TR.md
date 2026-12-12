# AğNöbet — Npcap Güvenlik Kabulü ve Faz 4C Lab Hazırlığı

- **Tarih:** 2026-12-12 (ölçümler 09:21 UTC)
- **Dal:** `checkpoint/final-completion-phase1`
- **Commit:** `5411364` (değişmedi)
- **Önceki raporlar:**
  - `AGNOBET_PHASE4C_POST_BITLOCKER_READINESS_TR.md`
  - `AGNOBET_NPCAP_ADMINONLY_MIGRATION_TR.md`
- **Kanıt dizini:** `docs/evidence/npcap-security-acceptance/`

Bu görevde aşağıdakiler **yapılmadı**:

- gerçek yakalama, ham PCAP yazımı veya adaptör açma (`dumpcap`/`tshark` çalıştırılmadı);
- PortScan veya saldırı trafiği;
- Suricata, Zeek, WSL veya Docker başlatma;
- `LAB_LIVE_PUBLISH_ENABLED` / `LAB_LIVE_RUNS_ENABLED` açma;
- kaynak ayrımı attestasyonu üretme;
- çalışma profiline attestasyon yazma;
- AFET360, S veya başka projeye dokunma;
- commit, push veya ZIP.

---

## 1. Npcap güvenlik geçişi

Geçişi kullanıcı, önerilen resmî yöntemle kendisi yaptı: imzalı yerel yükleyici `/admin_only=yes /winpcap_mode=no` ile çalıştırıldı.

| Kontrol | Ajanın salt okunur doğrulaması | Kullanıcının terminal sonucu | Durum |
|---|---|---|---|
| Kurulum komut satırı (`install.log`, 2026-12-12) | `/admin_only=yes /winpcap_mode=no`. Yükleyici önceki kurulumu kaldırıp yeniden kurmuş. | — | Belgelendi |
| `Services\npcap\Parameters\AdminOnly` | **1** | AdminOnly=1 | **PASS** |
| `SOFTWARE\WOW6432Node\Npcap\AdminOnly` | **1** | — | **PASS** |
| `LoopbackSupport` | **1** | 1 | **PASS** |
| `WinPcapCompatible` | **0** (iki anahtarda) | 0 | **PASS** |
| Npcap servisi | **Running**, StartMode System | Running | **PASS** |
| Sürüm / sürücü imzası | 1.89 / `npcap.sys` imzası **Valid** | — | **PASS** |
| **Yönetici erişimi:** yönetici `dumpcap -i \Device\NPF_Loopback -L` | Ajan tarafından yeniden çalıştırılmadı | `NULL (BSD loopback)` | **PASS** (ayrı kayıt) |
| **Normal kullanıcı reddi:** yönetici olmayan `dumpcap -i \Device\NPF_Loopback -L` | Ajan tarafından yeniden çalıştırılmadı | Admin-only helper izni reddedildi | **PASS** (ayrı kayıt) |

**Not:** Kurulumdan sonra 64-bit `HKLM\SOFTWARE\Npcap` ve `...\Uninstall\NpcapInst` görünümleri yok. Yükleyici 32-bit olduğu için bu değerler `WOW6432Node` altında tutuluyor ve orada doğrulandı.

Son iki satırdaki adaptör açma testleri ajan tarafından tekrarlanmadı, çünkü:

- adaptörü açarlar;
- normal kullanıcı testi ekranda UAC istemi doğurur;
- görev adaptör açmayı ve yakalamayı kapsam dışı bırakıyor.

Bu iki sonuç, **kullanıcının gerçek terminal çıktısı** temel alınarak kaydedildi. Kayıt defteri ve servis bulguları ise ajan ölçümüyle bağımsız olarak doğrulandı ve kullanıcı sonucuyla birebir tutarlı.

**Güvenlik kabul kaydı:** `docs/evidence/npcap-security-acceptance/npcap-security-acceptance.json`

- Altı ayrı kontrol içerir; `admin_loopback_open` ve `non_admin_loopback_denied` ayrı PASS kayıtlarıdır.
- Her kontrolün dayanağı (`basis`) ayrı yazılıdır.
- `packets_captured: 0` ve `is_capture_permission: false`: bu kayıt yalnızca bir yapılandırma kabulüdür.
- Kayıt servis tarafından okunan bir kapı dosyası değildir; çalışma profiline kopyalanmadı.

**Sonuç:** Önceki raporlardaki **"AdminOnly=0 — karar bekliyor"** maddesi kapandı. Yönetici olmayan yerel süreçler artık Npcap ile adaptör dinleyemez.

---

## 2. Attestasyonların geçerliliği (salt okunur)

| Dosya | Konum | Durum | Bitiş (UTC) | Kalan |
|---|---|---|---|---|
| `disk-encryption-attestation.json` | Çalışma profili | **PASS**, TTL ≤ 24 saat | 2026-12-13 09:08 | ≈ 23,8 saat |
| `lab-isolation-attestation.json` | Yalnızca kanıt dizini (`phase4c-post-bitlocker`) | İzolasyon `ok`, TTL ≤ 24 saat | 2026-12-13 09:05 | ≈ 23,7 saat |
| `lab-isolation-attestation.json` | Çalışma profili | **Yok** (bilinçli) | — | — |
| `lab-source-tests-attestation.json` | Hiçbir yerde | **Yok — NOT VERIFIED** (bilinçli) | — | — |

BitLocker kaydının alan değerleri bu rapora yazılmadı.

---

## 3. Bellek ve disk (WSL kapalı)

Ölçüm projenin `windows_budget.snapshot()` fonksiyonuyla (`GetPerformanceInfo`) yapıldı; süreç başlatılmadı. Ölçüm anında WSL VM, Zeek, Suricata, dumpcap, tshark, Wireshark ve Docker süreçleri **çalışmıyordu**.

| | Değer | Kapı | Durum |
|---|---|---|---|
| Kullanılabilir RAM | **7,83 GiB** | Zeek 5,50 GiB | **PASS (VM kapalı)** |
| Boş commit | 13,68 GiB | — | — |
| Spool başlatma rezervi | 2 GiB host + 96 + 512 MiB | Karşılanıyor | **PASS** |
| C: boş alan | **81,9 GiB** | Kota + 2 GiB taban | **PASS** |

`wsl_zeek.py` 5,5 GiB kapısını **VM açıldıktan sonra** ve çalışma boyunca yeniden ölçer. VM açıkken değer **NOT VERIFIED**; kapı düşürülmedi.

---

## 4. Motor hazırlığı (başlatılmadı)

`preflight_readonly.py` süreç başlatmayı engelleyerek koşuldu (`refused_process_starts: []`, 2026-12-12T09:21:50Z).

| Motor | Pin doğrulaması | Durum |
|---|---|---|
| Suricata 8.0.8 | İkili sha256 `5afc463e…6672` → `binary_verified=true`; `profile_verified=true` | **Hazır** |
| Zeek 9.0.2 | İmaj özeti `sha256:72ce114e…f320`. Pin dosyaları (`sandbox.sh`, `wsl.conf`, `agnobet.zeek`) mevcut. `agnobet-zeek-9.0.2` WSL dağıtımı kayıtlı. | **Hazır görünüyor.** Çalışma zamanı sürüm kontrolü WSL başlatılmadığı için NOT VERIFIED. |
| lab_live anahtarları | `LAB_LIVE_PUBLISH_ENABLED=false`, `LAB_LIVE_RUNS_ENABLED=false` | Kapalı |

**AdminOnly=1 etkisi motorlara:** Suricata ve Zeek yalnızca mühürlenmiş PCAP dosyalarını okur; etkilenmez.

---

## 5. Güvenlik kapıları özeti

| Kapı | Durum |
|---|---|
| BitLocker (C:) | **PASS** (kabul kaydı geçerli) |
| Npcap AdminOnly=1 | **PASS** |
| Npcap yönetici loopback erişimi | **PASS** |
| Npcap normal kullanıcı reddi | **PASS** |
| Npcap loopback desteği / WinPcap kapalı / servis | **PASS** |
| Lab ağ izolasyonu | **PASS** (kanıt dizininde; profile yazılmadı) |
| RAM (VM kapalı) ve disk | **PASS** |
| Zeek RAM (VM açık) | **NOT VERIFIED** |
| Suricata 8.0.8 pinleri | **PASS** |
| Zeek 9.0.2 pinleri | **PASS** (çalışma zamanı NOT VERIFIED) |
| Kaynak ayrımı ve izin testleri | **NOT VERIFIED / BLOCKED** (gerçek yakalama gerektirir) |
| lab_live anahtarları | Kapalı (bilinçli) |
| Gerçek yakalama izni | **Alınmadı** |

---

## 6. Gerçek Faz 4C loopback lab kabulü için kalan koşullar

1. **Zaman penceresi:** BitLocker kaydı 2026-12-13 09:08 UTC'de, kanıttaki izolasyon kaydı 09:05 UTC'de sona erer. Kabul bu saatten sonraya kalırsa BitLocker `accept` adımı kullanıcı tarafından yenilenmeli, izolasyon yeniden ölçülmelidir.
2. **İzolasyonun kabul anında yeniden ölçülüp çalışma profiline yazılması:** Servisin `lab_live_publish_decision` kapısı bunu profilde arar.
3. **AğNöbet'in kabul oturumu için yönetici PowerShell'den başlatılması.** AdminOnly=1 nedeniyle normal oturumda lab adaptörü listelenmez. Oturum sonunda sunucu kapatılıp normal kullanıcıyla açılmalıdır.
4. **Kaynak ayrımı ve izin testlerinin gerçek ortamda koşulması.** `lab-source-tests-attestation.json` yalnızca gerçek sonuç PASS ise yazılır.
5. **WSL VM açıkken 5,5 GiB RAM kapısının sağlanması.** Altında kalırsa Zeek çalışmaz; kapı düşürülmez.
6. **İki lab_live anahtarının** yalnızca kabul oturumu için açılması ve sonunda kapatılması.

---

## 7. Gerekli açık kullanıcı izinleri

Her biri **ayrı ve açık** izin gerektirir. Bu rapor ve Npcap kabul kaydı bunların hiçbirinin yerine geçmez.

| # | İzin | Kapsam |
|---|---|---|
| 1 | Çalışma profiline izolasyon attestasyonu yazma | Kabul anında salt okunur yeniden ölçümden türetilir |
| 2 | AğNöbet'i yönetici olarak başlatma | Yalnızca kabul oturumu süresince |
| 3 | `LAB_LIVE_PUBLISH_ENABLED` ve `LAB_LIVE_RUNS_ENABLED` anahtarlarını açma | Yalnızca kabul oturumu; sonunda kapatılır |
| 4 | Gerçek loopback yakalaması | Tek dumpcap, yalnızca `\Device\NPF_Loopback`; filtre her iki uçta 127.77.0.0/24 |
| 5 | Ham PCAP yazımı | Spool onayı: süre, kota, saklama, snaplen |
| 6 | Lab test trafiği / PortScan | Yalnızca 127.77.0.0/24 içinde, hız sınırlı |
| 7 | Kaynak ayrımı ve izin testleri ile attestasyon yazımı | Yalnızca gerçek PASS sonucunda |
| 8 | Gerçek Suricata 8.0.8 çalıştırma | Mühürlenmiş lab PCAP'i üzerinde |
| 9 | WSL VM ve Zeek 9.0.2 başlatma | VM açıkken RAM kapısı yeniden ölçülür |
| 10 | (Gerekirse) BitLocker `accept` yenilemesi | Kullanıcının yönetici PowerShell'inde |

---

## 8. Kanıt dosyaları

`docs/evidence/npcap-security-acceptance/` (commit edilmedi):

- `npcap-security-acceptance.json` — Npcap güvenlik kabul kaydı (yakalama izni değildir)
- `preflight-result.json` — süreç başlatmayı engelleyen pin ve anahtar ön kontrolü
- `memory-disk.json` — WSL kapalıyken RAM, commit ve disk ölçümü

**Durum:** Yalnızca güvenli ön kontrol ve raporlama yapıldı. Gerçek lab kabulü başlatılmadı; kullanıcı izni bekleniyor.
