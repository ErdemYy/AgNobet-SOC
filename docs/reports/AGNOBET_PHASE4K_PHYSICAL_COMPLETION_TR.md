# AğNöbet — Faz 4K Fiziksel Canlı Ağ İzleme: Tamamlama ve Kabul Hazırlığı

| Durum | Değer | Kanıt |
|---|---|---|
| CODE_COMPLETE | **EVET** | Bu checkpoint commit'i |
| TESTS_PASS | **EVET** | Backend 689 / 17 atlandı, Vitest 707, tsc, ESLint, build (§8) |
| SECURITY_REVIEW_PASS | **EVET (kod düzeyinde)** | §7. Gerçek ağda doğrulanmadı. |
| USER_AUTHORIZATION | **VERİLDİ (kullanıcı, 2026-12-13)** | Ayar açıldı, 6 beyanlı 5 dk yetki, Başlat kullanıcı tarafından (§11) |
| PHYSICAL_LIVE_ACCEPTANCE | **PASS (ilk koşu)** | §11; GUID kalıcılığı koşu sonrası düzeltildi, sonraki koşuda gerçek profilde teyit edilecek |
| REAL_PHYSICAL_CAPTURE | **ÇALIŞTIRILDI** | 1 oturum, 3.263 paket, `authorization_revoked` ile durdu |

Başlangıç: `fa55a7a` (zincir `474e008 → aa1395b → fa55a7a`), dal `checkpoint/final-completion-phase1`. Push yapılmadı.

Terimler:
- **READY:** Bir bağdaştırıcının bütün başlatma kapıları geçti; API'de `decision.allowed: true` görünür.
- **BLOCKED:** En az bir kapı geçmedi.
- **ACCEPTED:** Yönetici, fiziksel canlı izleme ürün ayarını açtı. Bu tek başına READY demek değildir.
- **Kod testinin geçmesi fiziksel kabul değildir.**

## 1. Güncel fiziksel ön kontrol (salt okunur, 2026-12-13)

| Kontrol | Sonuç |
|---|---|
| İnternet taşıyan bağdaştırıcı | Realtek 802.11 Wi-Fi, `Up`, donanım, varsayılan rota → PASS |
| Windows kategorisi (uygulama keşfiyle) | Private → PASS |
| Sanal bağdaştırıcılar | Tailscale (Private, trafik yok) ve Hyper-V sanal; keşif listesinde yoklar → PASS |
| Npcap | 1.89, Running, AdminOnly 1, LoopbackSupport 1, WinPcapCompatible 0 → PASS |
| dumpcap GUID eşleşmesi | PASS; ağ kimliği iki okumada aynı |
| Yönetici oturumu | PASS |
| Kapı kararı | `network_authorization_required`, `physical_live_not_accepted` → **BLOCKED** |
| Çalışan dumpcap | 0 |

## 2. Mimari

```
Arayüz (Next.js, 127.0.0.1:47631)
  ├─ Ürün ayarı paneli ─────────► POST /api/v1/live/settings/physical   (admin + CSRF + Origin, denetim kaydı)
  ├─ Ağ yetkilendirme sihirbazı ─► POST /api/v1/live/authorizations      (6 beyan, 5 dk varsayılan, en çok 30 dk)
  ├─ Tek kullanımlık onay ───────► POST /api/v1/windows/live/consents    (physical_live_monitoring, en çok 30 dk)
  ├─ Başlatma özeti + Başlat ────► POST /api/v1/live/session/start
  ├─ Durdur / Yetkiyi iptal et ──► POST …/session/stop, …/authorizations/{id}/revoke
  └─ SSE /api/v1/live/stream (oturum, RBAC, slot ve hız sınırları)
API (127.0.0.1:47632, yalnız localhost)
  LabServer.verify_start ── physical_decision (bütün kapılar) → authorization.claim → dumpcap
  LabServer.live_guard (1 sn) ── physical_guard → gerekirse durdurma
  Capture ── dumpcap -p -s 128 -w - (stdout pipe) → bellek içi başlık ayrıştırma → HMAC etiketleri
```

Yeni bir yakalama motoru yazılmadı. Mevcut `Capture` ve dumpcap stdout hattı kullanılıyor.

## 3. Bu checkpoint'te tamamlananlar

### 3.1 Ağ yetkilendirme sihirbazı

Altı ayrı beyan var; her biri ayrı onay kutusu ve sunucuda ayrı denetim:
1. `networkOwnerOrAdministrator`
2. `ownTrustedPrivateNetwork`
3. `householdInformed`
4. `passiveMetadataOnly`
5. `noContentInspection`
6. `revocableAnyTime`

Biri eksikse yanıt `422 attestation_required` olur ve hangi beyanın eksik olduğunu adıyla belirtir. Eski iki alanlı gövde reddedilir.

Diğer kurallar:
- **Süre:** varsayılan 5 dk, üst sınır 30 dk. Önceki 480 dk sınırı kaldırıldı.
- **Bağlama:** Yetki seçili fiziksel bağdaştırıcının GUID'ine ve ağın HMAC parmak izine bağlıdır. Başka bağdaştırıcı, başka ağ, Public ya da etki alanı ağı reddedilir.
- **Tek oturum:** Yetki, dumpcap başlamadan hemen önce `claim` ile tüketilir ve bu diske yazılır. Başlatma başarısız olursa geri verilir.
- **Yeniden başlatma:** Uygulama yeniden açıldığında kullanılmış yetki canlanmaz.
- **Yeni yetki:** Yeni bir yetki, çalışan oturumu uzatmaz. Eskisini iptal eder ve çalışan oturum `authorization_revoked` ile durur.
- Yetkiyi yalnız kimliği doğrulanmış yönetici oturumu oluşturabilir; otomatik bir yol yoktur.

### 3.2 `PHYSICAL_LIVE_ACCEPTED` → ürün içi opt-in

- Koddaki sabit `False` olarak kaldı; varsayılan değer budur.
- Etkin değer `PhysicalLiveSetting`'den gelir.
- **Açmak için:** yönetici, CSRF, Origin ve üç ayrı onay (`passiveMetadataOnly`, `ownAuthorizedNetworksOnly`, `perSessionAuthorizationRequired`) gerekir.
- **Denetim kaydı:** `live.physical_setting_enable` / `live.physical_setting_disable` (başarılı ve reddedilen).
- **Kalıcılık:** Profilde `physical-live-setting.json` dosyasında, profil anahtarıyla HMAC'li tutulur.
  - Dosya yoksa, bozuksa veya değiştirilmişse ayar **kapalı** okunur.
  - Uygulama yeniden başlatıldığında doğru durum geri yüklenir.
- **Açmanın etkisi:** Yakalama başlatmaz. Ağ yetkisi, onay ve Başlat yine gerekir.
- **Kapatmanın etkisi:** Çalışan fiziksel oturum hemen `physical_live_not_accepted` ile durur.

### 3.3 Çalışırken sürekli denetim (fail-closed)

| Ne zaman | Denetim | Durdurma kodu |
|---|---|---|
| Her saniye | Ürün ayarı kapandı | `physical_live_not_accepted` |
| Her saniye | Oturumun kendi yetkisi doldu / iptal edildi | `authorization_expired` / `authorization_revoked` |
| Her 10 sn | Npcap ön denetimi PASS değil | `npcap_unavailable` |
| Her 10 sn | Süreç yükseltilmiş değil | `administrator_required` |
| Her 10 sn | Bağdaştırıcı yok veya `Up` değil | `adapter_unavailable` |
| Her 10 sn | Windows ağı Public veya etki alanı oldu | `network_category_not_private` |
| Her 10 sn | Ağ kimliği değişti veya okunamadı | `network_changed` |
| Her an | Denetimin kendisi hata verdi | `network_changed` (fail-closed) |
| Her an | Oturum kapandı / çıkış yapıldı | `session_ended` |
| Her an | dumpcap beklenmedik bitti | `capture_failed` |
| Her an | Süre veya paket sınırı | `capture_limit` |
| Her an | Saniyede 15.000 paket aşıldı | `packet_rate_limit` |
| Her an | Bekçi süresi aşıldı | `watchdog_timeout` |

Durdurma her durumda aynı yoldan geçer (`Capture.stop`):
1. Yeni paket kabulü durur.
2. dumpcap öldürülür.
3. Pipe kapatılır ve job object tanıtıcısı bırakılır.
4. IDS hattı kapatılır.
5. Oturum `stopped` olur.
6. Zaman çizelgesine ve denetim kaydına neden yazılır; arayüz nedeni gösterir.

SSE'nin kopması yakalamayı durdurmaz (test edildi). Çıkış yapmak durdurur.

### 3.4 Gizlilik düzeltmesi: DNS adları

- **Bulgu:** Fiziksel modda `dns_anomaly` gölge sinyali, alan adı sonekini (`metrics.suffix`) kalıcı `live-alerts.json` gölge listesine yazıyordu.
- **Düzeltme:** Fiziksel yakalamada en dıştaki sink, `redact_dns_content` ile soneki oturum anahtarlı bir etikete (`dns-suffix · xxxxxxxx`) çevirir. DNS adları yalnız dedektör belleğinde kısa süre işlenir. Hiçbir depoya, deftere veya arayüze çıkmaz.
- Lab (`lab_live`) davranışı değişmedi.

### 3.5 Arayüz (TR/EN)

- Ürün ayarı paneli: ne yapıldığı, yalnız pasif metaveri toplandığı ve "açmak yakalama başlatmaz" açıklaması; üç onay; Kapat düğmesi.
- Altı beyanlı sihirbaz ve süre seçimi (5, 10, 15, 20, 30 dk).
- Etkin yetkiler listesi: maskeli ağ etiketi, kullanıldı/kullanılmadı bilgisi, bitiş saati ve her zaman görünen **Yetkiyi iptal et** düğmesi. Oturum çalışırken de görünür.
- **Başlatmadan önce özet:** bağdaştırıcı, ağ (kategori ve maskeli etiket), süre, toplanan veri, sınırlar ve "Başlat'a basmadan paket toplanmaz" notu.
- **Veri kaynağı etiketi:** Hazırlık kontrolü / İzole laboratuvar / Kayıtlı demo / Gerçek fiziksel canlı izleme. Yalnız `real_live` "canlı" olarak işaretlenir.
- Bütün yeni durdurma kodlarının metinleri.
- Analist bu kontrollerin hiçbirini görmez.

## 4. Veri akışı ve minimizasyon (değişmeyen sınırlar)

- `dumpcap -i <yetkili GUID> -p -y EN10MB -s 128 -f "(ip or ip6) and (host …)" -a duration:N -c M -q -P -w -`
  - Promiscuous ve monitor modu yok (`-I` yok).
  - Dosyaya yazmaz.
  - Ham spool fiziksel bağdaştırıcıda reddedilir.
- Kayıtlar bellekte ayrıştırılır. Yalnız zaman, protokol, port, bayt ve paket sayıları ile HMAC uç nokta etiketleri tutulur. Etiket anahtarı her yakalamada yenilenir.
- Tablolar sınırlıdır: 256 akış, 256 cihaz (LRU), 120 sn seri, 64 zaman çizelgesi öğesi.
- Sınırlar gevşetilmedi:
  - `payloadRetention: none`, `rawPcap: not_recorded`, snaplen 128 bayt, HMAC etiketleri.
  - En çok 30 dk, tek oturum, en çok 2.000.000 paket.

## 5. Güvenlik

- **Ağ yüzeyi:** API yalnız `127.0.0.1`'e bağlanır; LAN'a açılan yeni bir uç yok. Debug ucu veya bypass yok.
- **Kimlik ve rol:** Yeni uçlar mevcut oturum, RBAC, CSRF ve Origin denetimlerinden geçer; testlerde 401 ve 403 durumları doğrulandı.
- **SSE:** Erişim aynı oturum denetimiyle yapılır; slot ve hız sınırları değişmedi.
- **Varsayılanlar:** Ayar kapalı, yetki yok, otomatik başlatma yok.
- **Kayıtlar:** Yeni log satırı yok. Denetim kaydında token, ağ adı veya MAC yok.
- **Sistem:** BitLocker, Npcap, güvenlik duvarı ve Windows ayarlarına dokunulmadı.

## 6. Bilinen sınırlamalar

1. **Gerçek fiziksel yakalama hiç çalıştırılmadı.** dumpcap'in gerçek Wi-Fi'de bağlantı kesilmesindeki çıkış davranışı ve dolaşımın (roaming) algılanma süresi sahada doğrulanmadı.
2. **Ağ değişimini algılama gecikmesi:** Ağ kimliği en çok 10 sn'de bir okunur. Wi-Fi başka bir ağa geçerse, durmadan önceki en çok ~10 sn boyunca yeni ağın başlık metaverisi bellekte işlenebilir (içerik değil).
3. **İşleme kapasitesi:** Bu makinede mock akışta, IDS hattı dahil ~14.400 paket/sn. Üstünde dumpcap tamponu (2 MiB) ve pipe geri basıncı devreye girer ve çekirdek düşürebilir. 15.000 pps sınırı oturumu durdurur.
4. **Ayar dosyasının HMAC'i:** Başka bir profil veya elle yapılan değişikliği yakalar. Profil anahtarına erişebilen aynı Windows kullanıcısına karşı tam koruma değildir; profil ACL'leri geçerlidir.
5. **Yönetici denetimi:** Süreç belirtecine dayanır. Yükseltme süreç içinde normalde kaybolmaz; bu denetim savunma amaçlıdır.
6. **Eski rapor:** `AGNOBET_PHASE4K_PHYSICAL_READINESS_TR.md`'deki "yetki ≤ 480 dk" bilgisi bu checkpoint ile 30 dk'ya indi.

## 7. Gizlilik taraması

Değişen kaynak, test ve rapor dosyaları tarandı. Gerçek SSID, MAC, gerçek IP, GUID, kullanıcı adı, ev dizini, token ve parola bulunmadı.

Testlerdeki adresler (`10.9.0.x`, `02-00-…`) ve `0000…F1A7` GUID'i belgelenmiş test değerleridir. Yeni sistem kanıtı dosyası eklenmedi.

## 8. Testler

| Kontrol | Önceki | Şimdi |
|---|---|---|
| Backend pytest | 676 geçti / 17 atlandı | **689 / 17** |
| Vitest | 700 | **707** |
| TypeScript, ESLint | temiz | temiz |
| Next üretim build'i | başarılı | başarılı |

Yeni ve güncellenen senaryolar (hepsi mock veya loopback):

- **Yetki ve beyanlar:** altı beyanın her biri tek tek eksikken red; boş, fazla veya tip dışı beyan; 31 dk; eski gövde; analist, CSRF, Origin ve oturumsuz istekler.
- **Ürün ayarı:**
  - varsayılan kapalı; üç onayın her biri gerekli
  - yeniden başlatmada geri yükleme; başka anahtar, değiştirilmiş veya bozuk dosya → kapalı
  - açmak dumpcap başlatmaz ve yalnız `network_authorization_required` kapısı kalır
- **Tek oturum:**
  - başarısız başlatmada yetki geri verilir, süreç kalmaz
  - başarılı oturumdan sonra yetki tükenir ve yeni onay reddedilir
  - yeniden başlatma kullanılmış yetkiyi canlandırmaz
- **Bağdaştırıcı ve yetki:** başka GUID kullanılamaz; yükseltilmemiş oturum `administrator_required` alır ve hiçbir süreç başlatılmaz.
- **Çalışırken durma:** süre dolumu, başka ağ, Public, bağlantı kopması, iptal, yeni yetkiyle iptal, ayarın kapatılması, Npcap, yükseltme ve denetim hatası. Her birinde dumpcap öldürülür, `proc` ve `job` bırakılır, neden zaman çizelgesine ve denetime yazılır.
- **SSE:** kopunca yakalama sürer, slot boşalır, yeniden bağlanılır; çıkış yapmak durdurur.
- **Veri minimizasyonu:**
  - payload'daki `password=…`, HTTP satırı, DNS alan adı ve gerçek adresler ne görünümlerde ne profil dosyalarında var
  - `.pcap` / `.pcapng` dosyası yok
  - dumpcap argümanları: 128, `-p`, `-I` yok, `-w -`, 2.000.000 paket, 1800 sn; ham spool reddedilir
- **Arayüz:**
  - ayar paneli: üç onay; tam POST gövdesi; kapatma
  - sihirbaz: 6 kutu; varsayılan 5; seçenekler 5–30; tam gövde
  - iptal düğmesi oturum çalışırken de görünür
  - başlatma özeti; Başlat'a basılmadan POST yok
  - veri kaynağı etiketi, durdurma metinleri, analistte kontrol yok
- Önceki SSE ve fiziksel kapı testleri aynen geçiyor.

## 9. Performans (mock, gerçek ağ yok)

| Ölçüm | 50.000 paket | 200.000 paket |
|---|---|---|
| İşleme hızı (IDS hattı dahil) | — | ~14.400 paket/sn |
| İzlenen bellek tepe değeri (tracemalloc) | 15,3 MiB | 17,1 MiB |
| Tutulan cihaz / seri | 256 / ≤120 | 256 / ≤120 |

Girdi 4 kat büyürken bellek %12 arttı; tablolar sınırlı. Mevcut 15.000 pps durdurma testi geçiyor. 2.000.000 paket ve 1800 sn sınırları dumpcap argümanlarında doğrulandı. 30 dakikalık gerçek süreli test yapılmadı.

## 10. Fiziksel canlı izlemeyi başlatma ve durdurma (kullanıcı adımları)

1. Uygulamayı yükseltilmiş (yönetici) oturumda açın. Wi-Fi'nin Windows'ta **Özel ağ** olduğunu doğrulayın.
2. **Ağ İzleme Stüdyosu → Yakalama oturumu → Fiziksel canlı izleme (ürün ayarı):** açıklamayı okuyun, üç onayı işaretleyin, **Etkinleştir**'e basın. Bu adım yakalama başlatmaz.
3. **Bağdaştırıcıları yenile** → gerçek Wi-Fi'yi seçin. Kategorinin "Özel ağ" olduğunu görün.
4. **Ağ yetkilendirme sihirbazı:** kapsam açıklamasını yazın, süreyi seçin (varsayılan 5 dk), altı beyanı tek tek işaretleyin, **Ağ yetkisini kaydet**.
5. "Bu oturumu başlatmayı ayrıca onaylıyorum" → **Fiziksel yakalama onayı oluştur**.
6. **Başlatmadan önce özet**'i okuyun (bağdaştırıcı, ağ, süre, veri, sınırlar) → **Gözlemi başlat**.
7. **Durdurmak için:** **Gözlemi durdur**, **Yetkiyi iptal et**, ayarı kapatmak veya çıkış yapmak. Her biri yakalamayı hemen sonlandırır.

İlk gerçek koşu, `AGNOBET_PHASE4K_CLOSURE_AND_READINESS_TR.md` §3.3'teki kabul senaryosuyla ve kullanıcının açık onayıyla yapılmalıdır.

## 11. İlk gerçek fiziksel koşu (2026-12-13)

Kanıt: `docs/evidence/phase4k-live-network/physical-live-acceptance-20261213.json`. Kanıt maskelidir; içinde SSID, MAC, IP, GUID ya da filtre metni yoktur.

**Paket:** Paket `2dbb9b6` kaynağından `build.py` ile repo dışına üretildi. Uygulama yönetici olarak başlatıldı.

**Kullanıcının yaptıkları (arayüzden):**
- Ürün ayarını açtı (3 onay).
- 6 beyanla 5 dakikalık ağ yetkisi verdi (Özel ağ).
- Tek kullanımlık onayı oluşturdu ve **Başlat**'a bastı.

**Çalışırken yapılan denetim (salt okunur, paket içeriğine bakılmadı):**
- 1 dumpcap süreci vardı; onu AğNöbet API'si başlatmıştı.
- dumpcap parametreleri:
  - 128 bayt snaplen; promiscuous kapalı (`-p`); monitor modu (`-I`) yok.
  - Çıktı yalnız stdout'a (`-w -`); dosya ya da halka tampon yok.
  - 2.000.000 paket ve 297 sn sınırı.
  - Arayüz GUID ile bağlı; BPF filtresi var.
- Kaynak kullanımı: dumpcap 11 MiB ve 66 sn'de 0,19 sn CPU; API 49 MiB.
- Kullanıcı, panoda paket ve bayt sayaçlarının arttığını ve "GERÇEK CANLI AĞ" etiketinin göründüğünü doğruladı.

**Durdurma:**
- Kullanıcı **Yetkiyi iptal et**'e bastı.
- Oturum `authorization_revoked` nedeniyle hemen durdu; 3.263 paket görüldü.
- Sonrasında dumpcap sayısı 0. API'nin tek alt süreci web arayüzü.
- Yetki `revoked` ve `used` durumunda.

**Profilin gizlilik taraması:**
- 0 PCAP dosyası, 0 MAC, 0 IPv4 adresi, 0 alan adı, 0 payload izi.

**Bulgu ve düzeltme:**
- Adaptör GUID'i profilde düz metin olarak kalıyordu: denetim kaydında 3 kez, yetki ve onay depolarında 1'er kez. Arayüzde ya da raporlarda görünmüyordu.
- Düzeltme: depolar ve denetim kaydı artık profil anahtarlı bir HMAC etiketi (`adapter-xxxxxxxxxxxxxxxx`) tutuyor. Eşleştirme bu etiketle yapılıyor.
- Eski dosyalar açılışta etiketle yeniden yazılıyor.
- Testler:
  - Fiziksel koşu sonrası profilde GUID olmadığı doğrulanıyor.
  - Eski dosyanın dönüştürüldüğü ve dönüşümden sonra bağlamanın sürdüğü doğrulanıyor.
  - Başka bir profil anahtarıyla eşleşmenin olmadığı doğrulanıyor.

**Gerçek profilde teyit (aynı gün, düzeltilmiş paket `cbcc41f` ile):**
- Uygulama açılırken yetki ve onay depoları etiketle yeniden yazıldı. Bu iki depoda adaptör GUID'i artık **0**.
- Yeni denetim kayıtları yalnız `interfaceTag` yazıyor.
- İlk koşudan kalan 3 eski denetim kaydı, kullanıcının onayıyla maskelendi (`df50f65`). Sunucu açılışta eski kayıtlardaki `details.interface` alanını aynı etiketle (`interfaceTag`) değiştiriyor; kaydın başka hiçbir alanı değişmiyor ve işlem tekrar çalıştırılsa da sonuç aynı kalıyor. Denetim kaydı hash zinciri kullanmadığı için bütünlük kaydı etkilenmiyor.
- Gerçek profilde sonuç: `details.interface` içeren kayıt **0**, `interfaceTag` içeren kayıt **3**; kayıt ve kullanıcı kimlikleri dışında GUID biçimli değer **0**.
- **Sonuç: ilk fiziksel koşunun bütün kabul maddeleri ve sonrasındaki gizlilik düzeltmesi gerçek ortamda doğrulandı.**


## 12. Durdurma yollarının gerçek ağda doğrulanması (2026-12-13)

Sahibin başlattığı üç kısa oturumda dört durdurma yolunun tamamı gerçek Wi-Fi üzerinde denendi (yetki iptali önceki koşuda):

| Yol | Neden | Paket | dumpcap sonra |
|---|---|---|---|
| Ürün ayarı kapatıldı | `physical_live_not_accepted` (anında) | 1.159 | 0 |
| Gözlemi durdur | `user_stopped` (anında) | 1.636 | 0 |
| Wi-Fi kapatıldı | `adapter_unavailable`, 8,5 sn sonra | 391 | 0 |

Durdur oturumunda arayüz TCP %89,7 / UDP %9,7, 24 akış, 17 uç nokta ve 0 güvenlik olayı gösterdi; uç noktalar ve ağ adı yalnız maskeli etiketlerle görüntülendi. Profil taraması: adaptör kimliği, MAC, IP ve PCAP 0. Kanıt: `docs/evidence/phase4k-live-network/physical-stop-paths-20261213.json`.
