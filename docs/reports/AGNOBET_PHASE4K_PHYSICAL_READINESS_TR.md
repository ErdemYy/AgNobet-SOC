# AğNöbet — Faz 4K Fiziksel Canlı Ağ Hazırlığı: İnceleme ve Düzeltmeler

| Alan | Durum |
|---|---|
| Başlangıç | `aa1395ba0b862e9801c616b7cd48f89fb4ee4823` (SSE düzeltmesi), dal `checkpoint/final-completion-phase1` |
| Fiziksel canlı izleme | **BLOCKED**. Gerçek fiziksel yakalama yapılmadı. |
| Ürün kodu | 3 hata düzeltildi (aşağıda). Güvenlik sınırlarının hiçbiri gevşetilmedi. |
| Kullanıcı adımı | Windows ağ profili **Public**. Private yapılması kullanıcıya bırakıldı. |
| Kanıt | `docs/evidence/phase4k-live-network/physical-preflight-20261213-readiness.json` (salt okunur, maskeli) |

Önceki kanıt `physical-preflight-20261213.json` değiştirilmedi. Yeni kanıt ayrı dosyadır.

## 1. Salt okunur ön kontrol (2026-12-13)

Hiçbir sistem ayarı değiştirilmedi. Yakalama başlatılmadı. Kullanılanlar: `Get-NetConnectionProfile`, `Get-NetAdapter`, `Get-NetRoute`, `Get-NetIPAddress`, `Get-NetNeighbor`, `Get-Service npcap`, Npcap kayıt değerleri ve `dumpcap -D`.

| Kontrol | Mevcut değer | Beklenen | Sonuç |
|---|---|---|---|
| İnternet taşıyan adaptör | Fiziksel 802.11 Wi-Fi, `Up`, varsayılan rota bu adaptörde | Fiziksel, Up | PASS |
| Diğer `Up` adaptörler | Tailscale tüneli (sanal, Private, trafik yok), Hyper-V vEthernet (sanal) | Seçilmemeli | PASS (keşif `Get-NetAdapter -Physical` ile yalnız fiziksel Wi-Fi/Ethernet'i listeler) |
| Wi-Fi ağ kategorisi | **Public** | Private | **BLOCKED** (Windows ayarı) |
| Yönetici yetkisi | Yükseltilmiş | Yükseltilmiş | PASS |
| Npcap | 1.89, servis `Running`, AdminOnly 1, LoopbackSupport 1, WinPcapCompatible 0 | Aynı | PASS |
| dumpcap / tshark | 5.0.0 | Mevcut | PASS |
| `dumpcap -D` eşleşmesi | 14 arayüz; Wi-Fi, `\Device\NPF_{GUID}` ile GUID üzerinden eşleşiyor; loopback lab listede | GUID eşleşmesi | PASS |
| Ağ kimliği | Okunabilir; iki ardışık okumada aynı | Kararlı | PASS (düzeltmeden sonra; bkz. §2.1) |
| Ürün anahtarı | `PHYSICAL_LIVE_ACCEPTED = False` | Ayrı kabul kararı | **BLOCKED** (bilinçli) |

Yetkisiz karar (gerçek adaptör): `network_category_not_private`, `network_authorization_required`, `physical_live_not_accepted`.

### İstenen kapıların koddaki karşılıkları

| İstenen kontrol | Kaynak | Mevcut / beklenen | Sınıf |
|---|---|---|---|
| `network_category_private` | `physical_decision` → `network_category_not_private` | Public / Private | Windows ayarı |
| `network_authorization_required` | `NetworkAuthorizationStore.active` | yok / kullanıcının yazılı beyanı | Kullanıcı onayı |
| `physical_live_accepted` | `live_network.PHYSICAL_LIVE_ACCEPTED` | False / ayrı kabul kararı | Ürün kararı (bilinçli kapalı) |
| `selected_adapter_ready` | `capture.discover` (`dumpcap -L` EN10MB) → `adapter_not_ready` | hazır | PASS |
| `npcap_admin_only_verified` | `npcap_preflight.check` → `npcap_not_verified` | PASS | PASS |
| `administrator_privileges` | Npcap AdminOnly; artık `capture.is_elevated` → `administrator_required` | yükseltilmiş | PASS (sınıflandırma düzeltildi, §2.2) |
| Ağ kimliği | `network_identity` (HMAC) → `network_identity_unknown` / `mismatch` | okunabilir, kararlı | Ürün hatası düzeltildi (§2.1) |
| Adaptör kimliği eşleştirme | Interface GUID ↔ `NPF_{GUID}` | eşleşiyor | PASS |
| İzin süresi, tek oturum | Yetki ≤ 480 dk; `physical_live_monitoring` onayı ≤ 30 dk, 1 oturum, 2.000.000 paket | değişmedi | Süre dolumu çalışırken denetlenmiyordu (§2.3) |

## 2. Düzeltilen ürün kodu hataları

### 2.1 Ağ parmak izi aynı ağda kendiliğinden değişiyordu

- **Kök neden:** Parmak izi, adaptörün *host adreslerini* içeriyordu (`IP/uzunluk`). Windows, IPv6 geçici (gizlilik) adresini `/128` olarak verir ve bu adres periyodik olarak döner. DHCP yenilemesi de IPv4 adresini değiştirebilir. Bu cihazda Wi-Fi'de bir geçici IPv6 adresi `/128` olarak doğrulandı.
- **Etkisi:** Ev ağında verilen yetki, aynı ağda bir süre sonra `network_authorization_mismatch` ile reddedilirdi. Güvenli yönde bir hata, ama sistemi kullanılamaz kılıyordu.
- **Düzeltme:** `live_network.network_prefixes`: yalnız *ağ önekleri* kullanılır. IPv6 `/64`'ten uzunsa `/64`'e indirgenir; link-local, loopback ve belirtilmemiş adresler atılır. Ayrıca tamamı sıfır ya da yayın (broadcast) olan ağ geçidi MAC'i "kimlik yok" sayılır (çözülmemiş komşu kaydı).
- **Gerçek sistemde:** 4 adres → 2 ağ öneki. İki okumada kimlik aynı.

### 2.2 Yönetici olmayan oturum "Wi-Fi bulunamadı" olarak gösteriliyordu

- **Kök neden:** AdminOnly=1 iken yükseltilmemiş süreç hiçbir adaptör göremez. Keşif boş liste döndürüyor ve durumu `wifi_unavailable` olarak bildiriyordu. Npcap ön denetimi ise PASS görünüyordu. Önceki kanıt `acceptance-run3-not-elevated.json` (`physicalCount: 0`) bunu gösteriyor.
- **Düzeltme:** `capture.is_elevated()` (salt okunur `IsUserAnAdmin`). Yükseltilmemişse keşif hiçbir şey çalıştırmadan `administrator_required` döndürür. Arayüz, adaptör listesi boşken gerçek nedeni gösterir.

### 2.3 Çalışan fiziksel yakalama yetki süresi dolunca veya ağ değişince durmuyordu

- **Kök neden:** `live_guard` yalnız yönetici oturumunu denetliyordu. Kapılar yalnız başlatma anında denetleniyordu. Ağ yetkisi 5 dk, onay 30 dk olabilir. Wi-Fi, dumpcap çalışırken başka bir ağa (örneğin açık bir kafe ağına) geçebilir.
- **Düzeltme:** `server.physical_guard` ve `live_network.running_physical_check`. Yalnız `captureSource == "live"` için çalışır:
  - Her saniye: etkin yetki yoksa durdurur. Neden `authorization_expired` veya `authorization_revoked` olur.
  - Her 10 saniyede: `Capture.current_network` adaptörü salt okunur yeniden okur. Adaptör yok veya `Up` değilse → `adapter_unavailable`. Private değil, kimlik okunamıyor ya da parmak izi yetkiyle eşleşmiyorsa → `network_changed`. Okuma hatası "kimlik yok" sayılır (fail-closed).
  - Durdurma; zaman çizelgesi, denetim kaydı ve arayüz mesajıyla raporlanır.
  - Lab oturumu bu denetimi tetiklemez; modlar karışmaz.
- PowerShell sorgusuna yalnız doğrulanmış GUID (hex ve tire) girer.

### Değişmeyenler

`PHYSICAL_LIVE_ACCEPTED = False` · 30 dk / 1 oturum / 2.000.000 paket · `payloadRetention: none` · `rawPcap: not_recorded` · 128 bayt snaplen · HMAC uç nokta etiketleri · job object ile dumpcap temizliği · SSE sınırları.

## 3. Kullanıcının manuel yapması gereken Windows adımı

Bunu yalnız ağ kullanıcının kendi güvendiği ev ağıysa yapın. Ben değiştirmedim.

1. **Ayarlar** → **Ağ ve İnternet** → **Wi-Fi**.
2. Bağlı ağın adına tıklayın (ağ özellikleri).
3. **Ağ profili türü** altında **Özel ağ**'ı seçin.

Salt okunur doğrulama (değiştirmez):

```powershell
Get-NetConnectionProfile | Select-Object NetworkCategory, IPv4Connectivity
```

Test sonrası Genel'e geri dönmek kullanıcının tercihidir. Kategori Private olmadıkça yetki formu `network_category_not_private` ile reddeder.

## 4. Testler

| Kontrol | Önceki | Şimdi |
|---|---|---|
| Backend pytest (`deploy/professional-live`) | 665 geçti, 17 atlandı | **676 geçti, 17 atlandı** (+11 yeni) |
| Vitest | 698 | **700** (+2 yeni) |
| TypeScript, ESLint | temiz | temiz |
| Next üretim build'i | başarılı | başarılı |

Yeni testler gerçek ağdan paket yakalamaz; dumpcap ve ağ okuması test ikizleridir:

- Adres dönüşünde parmak izi kararlılığı (`/128` geçici IPv6, DHCP).
- Farklı alt ağ, sıfır MAC ve yalnız link-local adresler.
- Çalışırken duruş:
  - yetki süresi dolması → `authorization_expired`
  - başka ağa geçiş → `network_changed`
  - Public'e dönüş → `network_changed`
  - bağlantı kesilmesi → `adapter_unavailable`
  - yetkinin geri alınması → `authorization_revoked`
- Ağ sorgusunun 10 sn hız sınırı ve lab oturumunda hiç çalışmaması.
- GUID dışı girdinin PowerShell'e hiç ulaşmaması.
- Yükseltilmemiş oturumda `administrator_required` (hiçbir süreç çalıştırılmaz).
- Arayüzde gerçek neden metni.

Mevcut testler aynen geçiyor: Public → BLOCKED, yetkisiz → BLOCKED, yanlış ağ → BLOCKED, Npcap FAIL → açık hata, anahtar kapalıyken jeton harcanmaz, SSE slot testleri.

## 5. Fiziksel canlı izleme için kalan koşullar

1. ★ Wi-Fi profilini **Private** yapmak (§3).
2. ★ Ağın kullanıcıya ait ev ağı olduğunun yazılı beyanı ve hanedeki kişilerin bilgilendirilmesi.
3. ★ Arayüzde, gerçek Wi-Fi adaptörü için ağ yetkisi beyanını kullanıcının kendisinin oluşturması.
4. ★ Tek kullanımlık `physical_live_monitoring` onayı (≤ 30 dk).
5. ★ `PHYSICAL_LIVE_ACCEPTED` için ayrı karar. Bu bir kod değişikliğidir; bu çalışmada yapılmadı.
6. Kabul koşusu, kapanış raporundaki §3.3 senaryosuyla ve kullanıcının açık "başla" onayıyla yürütülür.

★ = Yalnız kullanıcı yapabilir.
