# AğNöbet — Phase 4C Checkpoint ve Canlı Kabul Ön Kontrolü

- **Tarih:** 2026-12-11
- **Dal:** `checkpoint/final-completion-phase1`
- **Önceki checkpoint:** `c4537bb`

Bu görevde aşağıdakiler yapılmadı:

- gerçek yakalama, ham PCAP yazımı veya tarama;
- Suricata, WSL veya Docker çalıştırma;
- lab_live anahtarlarını açma;
- BitLocker ayarlarını değiştirme;
- push veya ZIP.

---

## 1. Commit

| | |
|---|---|
| Hash | **`59fe4bd`** |
| Mesaj | `feat(ids): complete gated unified capture service phase 4C` |
| İçerik | 14 dosya: 9 değişen, 5 yeni. Kod, testler, SOC-03 sayım kanıtı ve 4C final raporu. |
| Push | Yapılmadı |
| Geçmiş | Yeniden yazılmadı |

**Sır ve gizlilik taraması (commit öncesi).** Taranan dosya tipleri ve içerikler:

- PCAP, ZIP, imaj, anahtar ve `.env` dosyaları: yok.
- Token, parola, API anahtarı, özel anahtar, kurtarma anahtarı biçimi, kullanıcı adı ve yerel yol kalıpları: eşleşme yok.
  - Tek eşleşme bir koddaki "Recovery" yorumuydu; gerçek bir sır değil.
- Fixture dışında IP adresi: yok.

Bu rapor ve `docs/evidence/phase4c-preflight/` dizini commit'ten **sonra** üretildi ve henüz commit edilmedi.

---

## 2. Güncel BitLocker durumu (C:)

Önceki rapordaki "Protection Off" sonucu güncel kabul edilmedi ve durum yeniden okundu.

| Yöntem | Sonuç |
|---|---|
| `manage-bde -status C:` (salt okunur) | **Erişim reddedildi.** Yönetici yetkisi gerekiyor; yükseltme yapılmadı. |
| `Win32_EncryptableVolume` (CIM, salt okunur) | **Erişim reddedildi.** |
| Kabuk özelliği `System.Volume.BitLockerProtection` (yönetici gerektirmez) | **3 = şifreleme sürüyor** |

| Alan | Durum |
|---|---|
| Conversion Status | **Şifreleme sürüyor** (kabuk özelliğine göre). Ayrıntı NOT VERIFIED. |
| Percentage Encrypted | **NOT VERIFIED** (yönetici gerekir) |
| Protection Status | **NOT VERIFIED.** Şifreleme bitmeden PASS kabul edilmez. |
| Key Protectors | **NOT VERIFIED** (yönetici gerekir) |

Kurtarma anahtarı veya anahtar kimliği okunmadı ve kaydedilmedi.

Kalan alanlar için kullanıcının **yönetici PowerShell**'de aşağıdaki komutu çalıştırıp **yalnızca** şu dört satırı paylaşması yeterlidir:

- Conversion Status
- Percentage Encrypted
- Protection Status
- Key Protectors başlığı altındaki koruyucu **türleri**

Kimlik numaraları ve kurtarma parolası paylaşılmamalıdır.

```powershell
manage-bde -status C:
```

---

## 3. İzolasyon ve kaynak kontrolleri

Tüm kontroller salt okunur yapıldı. Kanıtlar `docs/evidence/phase4c-preflight/` altındadır.

| Kontrol | Sonuç | Kaynak |
|---|---|---|
| Npcap servisi | Running (System) | `Get-Service npcap` |
| Npcap loopback desteği | `LoopbackSupport=1`. Uygulama `\Device\NPF_Loopback` kullanır. | Kayıt defteri (okuma) |
| Npcap `AdminOnly` | **0**: yönetici olmayan kullanıcılar da yakalayabilir | Kayıt defteri. **Uyarı:** Kabul öncesi değerlendirilmeli; değiştirilmedi. |
| Lab adresleri (127.77.0.0/24) adaptörlerde | **0** | `Get-NetIPAddress` |
| Lab yönlendirmesi | 127.0.0.0/8 yalnızca `Loopback Pseudo-Interface 1` üzerinden, ayrı rota yok → `routes_loopback_only=true` | `Get-NetRoute` |
| IP forwarding açık arayüz | **0** | `Get-NetIPInterface` |
| Etkin fiziksel ve sanal adaptörler | Wi-Fi, Tailscale, WSL Hyper-V vEthernet, WAN Miniport | `Get-NetAdapter` |
| Fiziksel adaptör koruması (kod) | Üç katmanda ret: servis (`physical_capture_not_accepted`), `CapturePipeline(lab_only=True)` ve motor/SOC `origin` kontrolü. Yakalama filtresi her iki ucu da 127.77.0.0/24 içinde ister. | Testler ve kod |
| Docker | Süreç ve servis yok (kapalı) | `Get-Process`, `Get-Service` |
| WSL süreçleri | Çalışmıyor | `Get-Process` |

**İzolasyon attestasyonu:**

- `lab-isolation-attestation.json` üretildi ve servisin okuyucusu bu şemayı kabul ediyor.
- 24 saat geçerlidir.
- **Yalnızca kanıt dizininde** tutuluyor; çalışma zamanı profiline kopyalanmadı.
- Kabul anında yeniden ölçülmelidir.
- `is_capture_permission: false`: yakalama izni **değildir**.

**Kaynak ayrımı ve izin testi attestasyonu: üretilmedi (NOT VERIFIED).** Kaynak ayrımının gerçek ortamda kanıtlanması, lab trafiğinin yakalanmasını ve fiziksel trafikten ayrıldığının gösterilmesini gerektirir. Sahte süreç testleri kodun mantığını doğrular, makinenin gerçek davranışını kanıtlamaz.

**RAM ve disk bütçesi** (eşikler değiştirilmedi):

| | Değer | Kapı |
|---|---|---|
| Toplam RAM | 15 611 MiB | |
| Boş fiziksel RAM | 4 966 MiB | Host rezervi 2 GiB → spool başlatma rezervi (96 + 512 MiB) karşılanır |
| Boş commit | 7 938 MiB | |
| Zeek kapısı | 5.5 GiB kullanılabilir bellek gerekir | **Şu an karşılanmıyor** (yaklaşık 4.85 GiB). Kabul anında bellek boşaltılmalı; kapı düşürülmemeli. |
| C: boş alan | 90.6 GiB | Spool için kota + 2 GiB taban fazlasıyla karşılanır |

---

## 4. API ve SOC yayın hazırlığı

Motor sağlığı, süreç başlatmayı engelleyen bir betikle okundu (`preflight_readonly.py`). Kaydedilen süreç başlatma denemesi sayısı: **0**.

| Madde | Durum |
|---|---|
| Suricata 8.0.8 | `ready`. İkili sha256 pin'i (`5afc463e…6672`) ve profil doğrulandı. Sürüm komutu çalıştırılmadı. |
| Zeek 9.0.2 | Yerel pin dosyaları mevcut (`sandbox.sh`, `wsl.conf`, `agnobet.zeek`); imaj özeti `sha256:72ce114e…f320`. WSL dağıtımının kurulu olduğu **WSL çalıştırılmadığı için doğrulanmadı.** |
| `LAB_LIVE_PUBLISH_ENABLED` | `false` (varsayılan, kapalı) |
| `LAB_LIVE_RUNS_ENABLED` | `false` (varsayılan, kapalı) |
| Admin spool API'si | `59fe4bd` içinde. Anahtarlar kapalıyken `/spool/start` token harcamadan ve dizin oluşturmadan 409 `lab_live_publish_blocked` döner (test edildi). |
| Otomatik başlatma | Yok. Sunucu açılışı yalnızca diskten kurtarma yapar ve motorları silahsız bırakır. |

---

## 5. Test sonuçları

Commit öncesinde aynı ağaçta çalıştırıldı:

| Paket | Sonuç |
|---|---|
| `deploy/professional-live` tam pytest | **406 passed, 13 skipped** (`real_engines_not_requested`) |
| Hedefli: capture_service, phase4c regresyon, single_capture, capture_pipeline | **48/48** |
| Vitest (sensors, detections, incidents, windows-live, i18n, lib) | **427/427** (27 dosya) |
| TypeScript `tsc --noEmit` | 0 hata |
| ESLint `src` | temiz |

Sahte süreç testlerinin kapsamı:

- tek capture ve spool;
- RBAC ve CSRF;
- audit (token sızmıyor);
- yeniden başlatmada silahsız kurtarma;
- motorsuz kapanış;
- SOC yayını, tekilleştirme ve kapalı olayın korunması.

Kök `conftest.py` dumpcap, tshark, Suricata, WSL, Docker ve manage-bde başlatmayı engeller. Geçmiş test sonuçları ve kabul kanıtları değiştirilmedi.

---

## 6. Gerçek laboratuvar kabulü için kalan koşullar

| # | Koşul | Durum |
|---|---|---|
| 1 | BitLocker: şifreleme %100, Protection On, en az bir anahtar koruyucu | **BLOCKED** (şifreleme sürüyor; ayrıntılar yönetici çıktısı bekliyor) |
| 2 | Npcap `AdminOnly=0` için karar: kabul edilecek mi, yoksa kullanıcı tarafından değiştirilecek mi | **Karar bekliyor** |
| 3 | İzolasyon attestasyonunun kabulden en fazla 24 saat önce yeniden ölçülüp çalışma profiline yazılması | Bugün PASS; profilde yok |
| 4 | Kaynak ayrımı ve izin testlerinin gerçek ortamda koşulup attestasyonunun yazılması | **NOT VERIFIED** (yakalama gerektirir) |
| 5 | Zeek için 5.5 GiB kullanılabilir bellek ve WSL dağıtımının kurulu olduğunun doğrulanması | **BLOCKED** (şu an yaklaşık 4.85 GiB) / NOT VERIFIED |
| 6 | İki lab_live anahtarının yalnızca kabul oturumu için açılması | Kapalı (bilinçli) |
| 7 | **Kullanıcının ayrı ve açık izni:** gerçek dumpcap yakalaması, ham PCAP yazımı, lab taraması, gerçek Suricata ve Zeek çalıştırma | **Alınmadı** |

Bu ön kontrolün tamamlanması ve attestasyonların üretilmesi **aktif yakalama izni değildir.** Gerçek yakalama, ham PCAP yazımı ve lab taraması ancak kullanıcının ayrıca vereceği açık izinle başlar.
