# AğNöbet — Faz 4C: BitLocker Sonrası Gerçek Lab Kabulü Hazırlık Raporu

- **Tarih:** 2026-12-12
- **Dal:** `checkpoint/final-completion-phase1`
- **Commit:** `5411364` (değişmedi)
- **Kanıt dizini:** `docs/evidence/phase4c-post-bitlocker/`

Bu görevde aşağıdakiler **yapılmadı**:

- gerçek yakalama (dumpcap/tshark), ham PCAP yazımı, PortScan veya lab taraması;
- WSL, Zeek, Suricata veya Docker başlatma;
- `LAB_LIVE_PUBLISH_ENABLED` / `LAB_LIVE_RUNS_ENABLED` anahtarlarını açma;
- BitLocker, Npcap veya ağ ayarlarını değiştirme; yetki yükseltme;
- çalışma profiline (`%LOCALAPPDATA%\AgNobet\ProfessionalLive`) herhangi bir attestasyon yazma;
- AFET360, S veya başka bir projeye dokunma;
- commit, push veya ZIP.

---

## 1. Özet tablo

| # | Güvenlik kapısı | Durum |
|---|---|---|
| 1 | BitLocker (ham PCAP spool birimi C:) | **NOT VERIFIED (kabul kaydı bekliyor).** Kullanıcı çıktısı ve kabuk özelliği tutarlı; makine üzerinde yükseltilmiş doğrulama yapılamadı. |
| 2 | Npcap loopback desteği | **PASS** (`LoopbackSupport=1`, servis Running) |
| 3 | Lab ağ izolasyonu (rota, adres, forwarding) | **PASS** (bugün ölçüldü; attestasyon yalnızca kanıt dizininde) |
| 4 | Kaynak ayrımı ve izin testi attestasyonu | **NOT VERIFIED** (gerçek yakalama gerektirir; sahte PASS üretilmedi) |
| 5 | Zeek 5,5 GiB kullanılabilir RAM | **Şu an PASS (WSL VM kapalıyken 7,14 GiB).** VM açıkken ölçüm **NOT VERIFIED.** |
| 6 | Npcap `AdminOnly` | **0 — uyarı, karar bekliyor** (değiştirilmedi) |
| 7 | Suricata 8.0.8 | **Hazır** (ikili sha256 ve profil doğrulandı; çalıştırılmadı) |
| 8 | Zeek 9.0.2 | **Hazır görünüyor** (pin dosyaları var, WSL dağıtımı kayıtlı; WSL çalıştırılmadı) |
| 9 | lab_live anahtarları | **Kapalı** (bilinçli) |
| 10 | Demo Studio ve Faz 5B kapıları | **Korunuyor** (testler geçti, kod değişmedi) |
| 11 | Gerçek yakalama / ham PCAP / tarama / motor çalıştırma izni | **Alınmadı** |

---

## 2. `disk_encryption.py` doğrulama sözleşmesi

`deploy/professional-live/disk_encryption.py` şu kuralları uygular:

- PASS için hepsi gerekir: `Protection On`; dönüşüm `Fully Encrypted` veya `Used Space Only Encrypted`; `%100`; en az bir anahtar koruyucu; spool dizininin birimi doğrulanan birim olmalı.
- `probe_readonly()` yükseltme yapmadan `manage-bde -status` çalıştırır. Erişim reddi **BLOCKED** (`access_denied_needs_elevated_check`) sayılır, asla PASS değildir.
- Yükseltilmiş doğrulama yoksa tek yol `accept` prosedürüdür: kişi **ham** yükseltilmiş `manage-bde -status C:` çıktısını stdin'den verir, modül yalnızca izinli alanları (koruyucu türleri dâhil, kimlik/kurtarma parolası hariç) ve girdinin sha256'sını saklar. Kayıt 24 saat geçerlidir.
- `raw_pcap_gate()` önce canlı ölçüme, sonra profildeki `disk-encryption-attestation.json` dosyasına bakar; birim uyuşmazlığı veya süre dolumu BLOCKED'dir. "Atla" seçeneği yoktur.

---

## 3. BitLocker yeniden ölçümü

| Yöntem | Sonuç |
|---|---|
| Oturum yetkisi | **Yönetici değil** (`IsInRole(Administrator)=False`). Yükseltme denenmedi. |
| `manage-bde -status C:` (salt okunur) | **Erişim reddedildi** (çıkış kodu `0x80041003`). |
| Kabuk özelliği `System.Volume.BitLockerProtection` | **1 = BitLocker açık / korumalı.** Önceki raporda 3 (şifreleme sürüyor) idi. |

**Kullanıcının yönetici PowerShell çıktısı (kanıt olarak değerlendirildi):**

| Alan | Değer | Sözleşmeye göre |
|---|---|---|
| Conversion Status | Used Space Only Encrypted | Kabul edilir (`COMPLETE`) |
| Percentage Encrypted | 100.0% | Kabul edilir |
| Protection Status | Protection On | Kabul edilir |
| Encryption Method | XTS-AES 128 | Bilgi amaçlı |
| Key Protectors | Numerical Password, TPM | En az bir koruyucu: kabul edilir |

Bu değerler bellekte `verdict()` fonksiyonuna verildiğinde sonuç `PASS` olur. **Ancak kabul kaydı oluşturulmadı:**

- Elimizdeki veri ham `manage-bde` çıktısı değil, kullanıcının özetidir. Özetten sahte bir `manage-bde` metni kurup `accept` prosedürüne vermek, sözleşmenin "kullanıcının sağladığı yükseltilmiş çıktı" (`user_supplied_elevated_manage_bde`) ve `input_sha256` güvencesini boşa çıkarır. Bu, kontrolü atlatmak olurdu.
- Kayıt 24 saat geçerli olduğundan, kabul oturumundan önce zaten yenilenmesi gerekir.

**Sonuç:** BitLocker kapısı **NOT VERIFIED (kabul kaydı bekliyor)**. Bağımsız kabuk özelliği ve kullanıcı çıktısı korumalı durumla tutarlı; kalan tek adım gerçek kabul kaydıdır.

Kabul kaydını, kabul oturumundan en fazla 24 saat önce, kullanıcının **yönetici PowerShell**'de kendisi oluşturması gerekir. Ham çıktı doğrudan modüle borulanır; ekrana veya dosyaya kurtarma parolası yazılmaz:

```powershell
cd <repo>\deploy\professional-live; manage-bde -status C: | ..\..\.venv\Scripts\python.exe disk_encryption.py accept C: "$env:LOCALAPPDATA\AgNobet\ProfessionalLive\disk-encryption-attestation.json"
```

Beklenen çıktı: `{"state": "PASS", "reasons": [], "volume": "C:"}`. Farklı bir sonuç gelirse kabul durur.

---

## 4. Npcap ve loopback izolasyonu

| Kontrol | Sonuç |
|---|---|
| Npcap servisi | Running, StartType System |
| `LoopbackSupport` | **1** (uygulama `\Device\NPF_Loopback` kullanır) |
| `AdminOnly` | **0** — yönetici olmayan kullanıcılar da yakalama yapabilir. **Değiştirilmedi.** |
| `WinPcapCompatible` | 0 |
| 127.77.0.0/24 adresi taşıyan adaptör | **0** |
| 127.0.0.0/8 rotaları | Yalnızca `Loopback Pseudo-Interface 1` → `routes_loopback_only=true` |
| Forwarding açık arayüz | **0** |
| Açık adaptörler | Wi-Fi, Tailscale, vEthernet (WSL Hyper-V firewall). Kod üç katmanda fiziksel adaptörü reddeder. |

**İzolasyon attestasyonu yenilendi** (`docs/evidence/phase4c-post-bitlocker/lab-isolation-attestation.json`):

- Bugünkü salt okunur ölçümden (`isolation-measured.json`, `preflight-result.json`) türetildi; `isolation_ok=true`.
- Servis okuyucusunun şemasına uyar, 24 saat geçerlidir, `is_capture_permission: false`.
- Önceki uygulamayla aynı şekilde **çalışma profiline kopyalanmadı**. Kabul anında yeniden ölçülüp profile yazılmalıdır.

**`AdminOnly=0` hakkında:** Lab yakalaması yalnızca loopback ve 127.77.0.0/24 ile sınırlı olsa da, bu ayar makinedeki herhangi bir yerel kullanıcı sürecinin Npcap ile Wi-Fi dâhil tüm adaptörleri dinleyebilmesine izin verir. Kabulden önce kullanıcı ya bu riski açıkça kabul etmeli ya da Npcap'i "yalnızca yöneticiler" seçeneğiyle kendisi yeniden yapılandırmalıdır. Bu rapor ayarı değiştirmez.

---

## 5. Kaynak ayrımı attestasyonu

**Üretilmedi — NOT VERIFIED.** Kaynak ayrımı (`source_separation`) ve izin testleri (`permissions`), lab trafiğinin gerçekten yakalanıp fiziksel trafikten ayrıldığının gözlenmesini gerektirir. Bu da gerçek yakalama demektir ve izin verilmedi. Sahte süreç testleri kod mantığını doğrular, makine davranışını kanıtlamaz. Bu nedenle `lab-source-tests-attestation.json` hiçbir yerde oluşturulmadı ve `lab_live_publish_decision` bu kapıda BLOCKED kalır.

---

## 6. Bellek ve disk

Ölçüm projenin kendi `windows_budget.snapshot()` fonksiyonuyla (Windows `GetPerformanceInfo`, süreç başlatmadan) yapıldı.

| | Değer | Kapı / not |
|---|---|---|
| Toplam RAM | 15 611 MiB | |
| Kullanılabilir RAM | **7,14 GiB** | Zeek kapısı 5,50 GiB (`ZEEK_GATE = 5 905 580 032` bayt) → **şu an karşılanıyor** |
| Boş commit | 13,64 GiB | |
| Host rezervi | 2 GiB | Spool başlatma (96 + 512 MiB) rezervi karşılanır |
| C: boş alan | 82,1 GiB | Spool kotası + 2 GiB taban fazlasıyla karşılanır |

**Uyarı:** `wsl_zeek.py` kapıyı **WSL VM açıldıktan sonra** ve çalışma boyunca yeniden ölçer. `.wslconfig` yok; VM bellek sınırı varsayılandır. VM açılışının belleği 5,5 GiB'ın altına düşürüp düşürmeyeceği WSL başlatılmadan bilinemez → **NOT VERIFIED.** Kapı düşürülmedi; düşerse modül Zeek'i `insufficient_memory` ile reddeder.

---

## 7. Motor hazırlığı (başlatılmadı)

`preflight_readonly.py` süreç başlatmayı engelleyerek yeniden koşuldu; engellenen süreç başlatma denemesi: **0**.

| Madde | Durum |
|---|---|
| Suricata 8.0.8 | `ready`; `binary_verified=true`, `profile_verified=true`; sha256 `5afc463e…6672` |
| Zeek 9.0.2 | Pin dosyaları mevcut (`sandbox.sh`, `wsl.conf`, `agnobet.zeek`); imaj özeti `sha256:72ce114e…f320` |
| WSL dağıtımı | `agnobet-zeek-9.0.2` kayıt defterinde kayıtlı (WSL 2). `wsl.exe` çalıştırılmadı. Ayrıca `docker-desktop` dağıtımı kayıtlı; Docker süreci yok. |
| Çalışan süreçler | Yalnızca `wslservice` (Windows hizmeti). WSL VM, Zeek, Suricata, dumpcap, tshark, Docker: çalışmıyor. |
| `LAB_LIVE_PUBLISH_ENABLED` / `LAB_LIVE_RUNS_ENABLED` | `false` / `false` |

---

## 8. Demo Studio ve Faz 5B kapılarının korunması

Kod değişmedi. Kök `conftest.py` dumpcap, tshark, Suricata, WSL, Docker ve manage-bde başlatmayı engeller.

| Test seti | Sonuç |
|---|---|
| `test_disk_encryption`, `test_capture_service`, `test_phase4c_final_regression`, `test_demo_studio`, `test_threat_detection_phase5b`, `test_real_engine_guard`, `test_source_gate` | **103 passed** |

---

## 9. İlk gerçek izole loopback kabulü için gereken açık izinler

Aşağıdakilerin **her biri ayrı ve açık kullanıcı izni** gerektirir. Bu raporun hiçbir bölümü bu izinlerin yerine geçmez.

1. **BitLocker kabul kaydı:** Kullanıcının, kabulden en fazla 24 saat önce, bölüm 3'teki komutu yönetici PowerShell'de kendisi çalıştırması ve `PASS` görmesi.
2. **Npcap `AdminOnly=0` kararı:** Riskin yazılı kabulü veya kullanıcının ayarı kendisinin değiştirmesi.
3. **İzolasyon attestasyonunun çalışma profiline yazılması:** Kabul anında yeniden ölçüm ve profile yazma izni.
4. **lab_live anahtarlarının yalnızca kabul oturumu için açılması** (`LAB_LIVE_PUBLISH_ENABLED`, `LAB_LIVE_RUNS_ENABLED`), oturum sonunda kapatılması.
5. **Gerçek loopback yakalaması** (tek dumpcap, yalnızca `\Device\NPF_Loopback`, filtre her iki uçta 127.77.0.0/24).
6. **Ham PCAP yazımı** (spool onayı: süre, kota, saklama süresi, snaplen).
7. **Lab kaynaklı PortScan / test trafiği** (yalnızca 127.77.0.0/24 içinde).
8. **Kaynak ayrımı ve izin testlerinin gerçek ortamda koşulması** ve sonucuna göre `lab-source-tests-attestation.json` yazılması (yalnızca gerçek sonuç PASS ise).
9. **Gerçek Suricata 8.0.8 çalıştırma.**
10. **WSL VM'i ve Zeek 9.0.2'yi başlatma** (VM açıkken 5,5 GiB kapısı yeniden ölçülür; altında kalırsa Zeek çalışmaz).

---

## 10. Kanıt dosyaları

`docs/evidence/phase4c-post-bitlocker/` (commit edilmedi):

- `isolation-measured.json` — salt okunur ağ ölçümü
- `preflight-result.json` — süreç başlatmayı engelleyen ön kontrol çıktısı
- `lab-isolation-attestation.json` — yenilenmiş izolasyon attestasyonu (yalnızca kanıt; yakalama izni değildir)

BitLocker için hiçbir kurtarma anahtarı, anahtar kimliği veya ham `manage-bde` metni kaydedilmedi.

**Durum:** Gerçek laboratuvar testi başlatılmadı. Kullanıcı kabulü bekleniyor.
