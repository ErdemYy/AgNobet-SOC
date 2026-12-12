# AğNöbet — Npcap AdminOnly=1 Geçiş Değerlendirmesi

- **Tarih:** 2026-12-12
- **Dal:** `checkpoint/final-completion-phase1` (commit `5411364`, değişmedi)
- **Önceki rapor:** `AGNOBET_PHASE4C_POST_BITLOCKER_READINESS_TR.md`

Bu görevde aşağıdakiler **yapılmadı**:

- Npcap'i kaldırma, yeniden kurma veya kayıt defterini değiştirme;
- yükleyiciyi çalıştırma veya bir şey indirme;
- gerçek yakalama, `dumpcap`/`tshark` çalıştırma, PortScan;
- Suricata, Zeek, WSL veya Docker başlatma;
- AFET360, S veya başka bir projeye dokunma;
- commit, push veya ZIP.

Tüm ölçümler salt okunur PowerShell okumalarıyla yapıldı. Kayıt defteri, dosya sürümü, kurulum günlüğü ve imza okundu.

---

## 1. Mevcut durum (salt okunur)

| Madde | Değer |
|---|---|
| Npcap sürümü | **1.89** (`npcap.sys` FileVersion 1.89; Kaldır kaydı 1.89) |
| Kurulum yöntemi | Wireshark 5.0.0 paketindeki yükleyici: `C:\Program Files\Wireshark\npcap-1.89.exe`. Tarih 2026-12-05. GUI kurulum, **silent değil**. |
| Kurulum komut satırı (`install.log`) | `/winpcap_mode=no /loopback_support=no` |
| Yükleyici imzası | **Valid**, imzalayan `Nmap Software LLC` |
| Sürücü servisi `npcap` | **Running**, StartMode System |
| `HKLM\SYSTEM\...\Services\npcap\Parameters` | `AdminOnly=0`, `LoopbackSupport=1`, `WinPcapCompatible=0`, `Dot11Support=0`, `VlanSupport=0`, `DltNull=1` |
| `HKLM\SOFTWARE\Npcap` | `AdminOnly=0`, `WinPcapCompatible=0` |
| Wireshark | 5.0.0 x64 (`dumpcap.exe`, `tshark.exe`, `Wireshark.exe`) |

**Not:** Yükleyici `/loopback_support=no` ile çalışmış, buna karşın `LoopbackSupport=1` yazılmış. Resmî kılavuza göre bu bayrak yalnızca eski ("legacy") loopback **adaptörünü** yönetir; Nmap 7.80 ve öncesi için gereklidir, Wireshark için gerekmez. Güncel sürümlerde `\Device\NPF_Loopback` WFP üzerinden sağlanır. Önceki ön kontrollerde AğNöbet'in kullandığı loopback aygıtı mevcuttu.

---

## 2. BitLocker kabul dosyası

| Kontrol | Sonuç |
|---|---|
| Dosya | `%LOCALAPPDATA%\AgNobet\ProfessionalLive\disk-encryption-attestation.json` **mevcut** |
| `state` / `reasons` | **PASS** / boş |
| `volume` | C: |
| `source` | `user_supplied_elevated_manage_bde` |
| Kabul / bitiş (UTC) | 2026-12-12 09:08 → **2026-12-13 09:08** |
| Kalan süre (ölçüm anında) | ≈ 24 saat. **Süresi geçmemiş.** |
| TTL ≤ 24 saat | Evet |
| Saklanan alanlar | Yalnızca izinli alan adları var. Ham çıktı, kimlik veya kurtarma parolası yok. |

Dosyanın alan değerleri bu rapora kopyalanmadı. Kayıt 24 saat geçerli olduğundan, gerçek lab kabulü 2026-12-13 09:08 UTC'den sonraya kalırsa `accept` adımı yeniden yapılmalıdır.

---

## 3. Resmî yöntem ve uygulanabilir seçenekler

Kaynak: Npcap Users' Guide (npcap.com/guide) ve Npcap changelog.

- Resmî yol **kurulum seçeneğidir**: GUI'de *"Restrict Npcap driver's access to Administrators only"* kutusu, komut satırında `/admin_only=yes`. Kılavuz bu seçeneği özellikle çok kullanıcılı sistemlerde önerir.
- `/S` (sessiz kurulum) yalnızca **Npcap OEM** sürümünde vardır. Ücretsiz sürümde yükleyici GUI ile ilerler.
- Kayıt defterindeki `AdminOnly` değerinin elle değiştirilmesi kullanıcı kılavuzunda **belgelenmemiştir**. Kısıtlama yükleyicinin aygıt erişim ayarları ve `NpcapHelper.exe` üzerinden uygulanır.
- Changelog 1.86: `/admin_only` ile açılışta yaşanan kilitlenme düzeltildi (1.84–1.85 etkileniyordu). Mevcut 1.89 bu düzeltmeyi içerir.
- 1.90 yalnızca Windows 7/8/8.1 sürücü kurulum hatasını düzeltir; bu makine (Windows 11) için gerekli değildir.

| Seçenek | Değerlendirme |
|---|---|
| **A. Yerel imzalı 1.89 yükleyicisini kısıtlama seçeneğiyle yeniden çalıştırmak** | **Önerilen.** Belgelenmiş yöntemdir. İndirme gerekmez, aynı sürüm kalır, imza geçerlidir. |
| B. npcap.com'dan güncel sürümü (1.90) indirmek | Ek fayda yok; ayrıca indirme onayı gerektirir. Gereksiz. |
| C. Kayıt defterinde `AdminOnly=1` yapıp sürücüyü yeniden başlatmak | **Önerilmez.** Belgelenmemiştir; aygıt erişim listesi ve yardımcı akışı tutarsız kalabilir. Değerin 1 görünmesi gerçek kısıtlamayı kanıtlamaz. |
| D. AdminOnly=0 riskini kabul edip değiştirmemek | Mümkün, ancak yazılı risk kabulü gerekir. Herhangi bir yerel süreç Wi-Fi dâhil tüm adaptörleri dinleyebilir. |

**Uygulanacak yöntem (önerilen, A):** Kullanıcının kendisi yönetici olarak şu komutu çalıştırır. Yükleyici GUI'si açılır; kullanıcı ekrandaki seçenekleri doğrular.

```powershell
& "C:\Program Files\Wireshark\npcap-1.89.exe" /admin_only=yes /winpcap_mode=no
```

- `/loopback_support` verilmez: eski adaptör gerekmez; mevcut kurulumla aynı kalır.
- GUI'de **"Restrict Npcap driver's access to Administrators only"** işaretli, WinPcap uyumluluğu işaretsiz olmalıdır.
- Aynı sürüm kuruluyken yükleyici, seçenekler değiştiği için yeniden kurulum yapar. Belgede açık değil; kurulum sonrasında doğrulama zorunludur.
- Çıkış kodu 3010 gelirse yeniden başlatma gerekir.

---

## 4. Etki değerlendirmesi

### Wireshark ve dumpcap

- Yönetici olmayan bir Wireshark/dumpcap/tshark süreci yakalama tanıtıcısı açtığında `NpcapHelper.exe` **her süreç için** UAC yükseltmesi ister. Reddedilirse arayüz açılamaz veya listelenemez.
- Yönetici olarak açılan süreçler UAC sormadan erişir (changelog 1.71 bu durumu düzeltmiştir).
- PCAP **dosyası okuma** (çevrimdışı analiz) sürücüye dokunmaz; etkilenmez.

### AğNöbet

| Bileşen | Etki |
|---|---|
| Adaptör keşfi (`capture.py: discover`, `lab_adapter`) | `tshark -D` ve `dumpcap -i \Device\NPF_Loopback -L` komutlarını `CREATE_NO_WINDOW`, stdin kapalı ve **8 sn zaman aşımı** ile çağırır. Yönetici olmayan sunucuda her çağrı bir UAC istemi doğurur. Zaman aşımı veya ret durumunda lab adaptörü **listelenmez** (`None`). Kapı güvenli tarafta kapanır. |
| Tek dumpcap yakalaması (`Capture.start`) | Yönetici olmayan sunucuda UAC istemi bekler veya başarısız olur. Arka plan süreci için uygun değil. |
| Spool / CapturePipeline | Yakalama başlamazsa ham PCAP yazılmaz. Değişiklik gerekmez. |
| Suricata 8.0.8 | `analyze_offline` ile yalnızca mühürlenmiş PCAP dosyalarını okur; canlı tanıtıcı açmaz. `wpcap.dll` yüklense de **etkilenmez**. |
| Zeek 9.0.2 (WSL) | Dosyadan okur, Windows Npcap'ini kullanmaz. **Etkilenmez.** |
| Demo Studio, Faz 5B, SOC | Yakalama yapmaz. **Etkilenmez.** |
| Testler | Kök `conftest.py` dumpcap/tshark başlatmayı engeller. **Etkilenmez.** |
| BitLocker | Sürücü yeniden kurulumu şifrelemeyi değiştirmez. Yeniden başlatmada TPM koruyucu yeterlidir. Yine de kurtarma anahtarının (Numerical Password) erişilebilir yerde olduğundan emin olunmalıdır. |

**Sonuç:** AdminOnly=1 sonrasında gerçek lab kabulü, AğNöbet'in **yönetici PowerShell'den başlatılmasını** gerektirir. Tek UAC başlangıçta verilir ve alt süreçler yetkiyi devralır.

- Bu durumda HTTP sunucusu da yönetici yetkisiyle çalışır. Sunucu yalnızca loopback'e bağlanır, CSRF/RBAC ve tek kullanımlık tokenlar korunur. Yine de saldırı yüzeyi büyür.
- Bu nedenle yönetici başlatma **yalnızca kabul oturumu süresince** yapılmalı, oturum bitince sunucu kapatılıp normal kullanıcıyla açılmalıdır.
- Kod değişikliği gerekmez; bu rapor kodu değiştirmez.

---

## 5. Değişiklik öncesi doğrulama (kullanıcı, yönetici PowerShell)

1. **Kapanması gerekenler:** Wireshark, dumpcap, tshark, Nmap, AğNöbet sunucusu ve yakalama yapan başka araçlar kapalı olmalı:
   ```powershell
   Get-Process Wireshark, dumpcap, tshark, nmap -ErrorAction SilentlyContinue
   ```
2. **Ayarların yedeği** (yalnızca okur, dosyaya yazar):
   ```powershell
   reg export "HKLM\SYSTEM\CurrentControlSet\Services\npcap\Parameters" "$env:USERPROFILE\Desktop\npcap-params-before.reg" /y
   ```
3. **İmza ve sürüm:** `Get-AuthenticodeSignature "C:\Program Files\Wireshark\npcap-1.89.exe"` sonucu `Valid` ve imzalayan `Nmap Software LLC` olmalı.
4. **Geri yükleme noktası (isteğe bağlı):** Kullanıcı Sistem Koruması'ndan bir geri yükleme noktası oluşturabilir.
5. **BitLocker kurtarma anahtarı:** Yeniden başlatma ihtimaline karşı kurtarma anahtarının erişilebilir olduğu doğrulanmalı. Anahtar bu rapora veya projeye yazılmaz.
6. **Mevcut değerler beklenenle aynı olmalı:** `AdminOnly=0`, `LoopbackSupport=1`, `WinPcapCompatible=0`, servis Running.

---

## 6. Geri dönüş planı

| Durum | Adım |
|---|---|
| Yükleyici hata verir veya iptal edilir | Mevcut kurulum değişmemiş olmalı. `AdminOnly` değeri ve servis durumu yeniden okunur. |
| Kısıtlamadan vazgeçilir | Aynı imzalı yükleyici, yönetici olarak: `& "C:\Program Files\Wireshark\npcap-1.89.exe" /admin_only=no /winpcap_mode=no`. Ardından değerler 0'a döner mi doğrulanır. |
| Npcap bozulur (servis başlamaz, aygıt yok) | Önce `C:\Program Files\Npcap\FixInstall.bat` (Npcap'in kendi onarım aracı). Gerekirse `Uninstall.exe` ile kaldırıp aynı yükleyiciyle önceki seçeneklerle (`/winpcap_mode=no`) yeniden kurulum. |
| Kayıt yedeği | `npcap-params-before.reg` yalnızca karşılaştırma içindir. Npcap'i geri almak için **içe aktarılmaz**; resmî yol yükleyicidir. |
| Teşhis | `C:\Program Files\Npcap\DiagReport.bat` çıktısı. Paylaşılmadan önce kişisel veri yönünden gözden geçirilir. |

---

## 7. Değişiklik sonrası test planı

Bu testler kullanıcı onayıyla ve sırayla yapılır. T1–T4 paket yakalamaz; yalnızca kayıt okur veya adaptörü açıp bağlantı katmanını listeler (`-L`). T5 gerçek lab kabulünün parçasıdır ve **ayrı izin** gerektirir.

| # | Oturum | Komut / adım | Beklenen |
|---|---|---|---|
| T1 | Herhangi | `Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\npcap\Parameters' \| Select AdminOnly, LoopbackSupport, WinPcapCompatible`; `Get-ItemProperty HKLM:\SOFTWARE\Npcap \| Select AdminOnly`; `Get-Service npcap` | `AdminOnly=1` (iki anahtarda), `LoopbackSupport=1`, `WinPcapCompatible=0`, servis Running, sürüm 1.89 |
| T2 | **Yönetici olmayan** PowerShell | `& "C:\Program Files\Wireshark\dumpcap.exe" -i '\Device\NPF_Loopback' -L` → UAC istemi gelince **Hayır** | UAC istemi görünür. Ret sonrası komut hata ile biter, `NULL` satırı **yoktur**. Yakalama reddedilmiştir. |
| T3 | **Yönetici olmayan** PowerShell | `& "C:\Program Files\Wireshark\dumpcap.exe" -D` → UAC istemine **Hayır** | Npcap arayüzleri listelenmez veya erişim hatası alınır |
| T4 | **Yönetici** PowerShell | `& "C:\Program Files\Wireshark\dumpcap.exe" -i '\Device\NPF_Loopback' -L` | UAC istemi olmadan `NULL` (DLT_NULL) satırı görünür |
| T5 | **Yönetici** PowerShell, AğNöbet yönetici olarak başlatılmış | Lab kabul oturumu: `/adapters` lab adaptörünü `ready: true` gösterir, tek dumpcap loopback yakalaması 127.77.0.0/24 ile sınırlı çalışır | **Ayrı izin gerektirir** (gerçek yakalama, ham PCAP, lab trafiği). Bu raporun kapsamı dışında. |
| T6 | Normal kullanıcı, AğNöbet normal başlatılmış (isteğe bağlı) | `/adapters` çağrısında çıkan UAC istemlerine **Hayır** | Lab adaptörü listelenmez veya `ready: false` görünür. Yakalama başlatılamaz. |

**Başarı ölçütü:** T1 ve T4 başarılı, T2 ve T3'te ret gözleniyor. Biri tutmazsa geçiş başarısız sayılır ve 6. bölümdeki geri dönüş uygulanır.

---

## 8. Riskler

| Risk | Olasılık / etki | Azaltma |
|---|---|---|
| Yeniden kurulum sırasında ağ yakalama sürücüsü kısa süre devre dışı | Kesin / düşük | Yakalayan araçlar önceden kapatılır |
| Yeniden başlatma gerekmesi (3010) | Orta / düşük | Kurtarma anahtarı hazır; TPM koruyucu mevcut |
| Yükleyici aynı sürümde seçenek değişikliğini uygulamaz | Düşük / orta | T1 ile doğrulanır; gerekirse kaldır ve yeniden kur |
| Wireshark'ı normal kullanıcıyla kullanırken her yakalamada UAC | Kesin / düşük | Beklenen davranış; güvenlik kazancının bedeli |
| AğNöbet sunucusunun kabul süresince yönetici yetkisiyle çalışması | Kesin / orta | Yalnızca kabul oturumunda; loopback bağlama, CSRF/RBAC; sonrasında normal kullanıcıyla yeniden başlatma |
| Kayıt defterini elle değiştirme cazibesi | — | Belgelenmemiş; bu planda kullanılmaz |

---

## 9. Kullanıcı onayı gerektiren adımlar

Her biri ayrı açık izin gerektirir. Bu raporun hiçbir adımı uygulanmadı.

1. **Npcap yapılandırma değişikliği:** Yükleyiciyi `/admin_only=yes /winpcap_mode=no` ile yönetici olarak çalıştırmak (kullanıcı kendisi yapar; GUI'de seçenekleri doğrular).
2. **Olası yeniden başlatma.**
3. **Ön doğrulama ve yedek:** 5. bölümdeki süreç kontrolü ve `reg export`.
4. **T1–T4 doğrulama testleri** (paket yakalamaz; adaptör açma ve listeleme içerir).
5. **AğNöbet'in kabul oturumu için yönetici olarak başlatılması.**
6. **Gerçek lab kabulü (T5):** lab_live anahtarları, loopback yakalaması, ham PCAP, lab trafiği, Suricata ve WSL/Zeek. Önceki raporun 9. bölümündeki izinlerin tamamı hâlâ geçerlidir.
7. Kabul 2026-12-13 09:08 UTC'den sonraya kalırsa **BitLocker `accept` adımının yenilenmesi.**

**Durum:** Hiçbir değişiklik yapılmadı. Kullanıcı kararı bekleniyor.
