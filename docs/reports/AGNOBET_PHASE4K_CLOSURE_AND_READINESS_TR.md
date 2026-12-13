# AğNöbet — Faz 4K Kapanışı, Fiziksel Canlı Ağ Hazırlığı ve Android Ön Planı

| Alan | Durum |
|---|---|
| Faz 4K (arayüz, `agnobet.live.v1`, kapılar, izole lab) | **ACCEPTED / CLOSED** — checkpoint `474e008cf6646b2a6636c6566d2177f40a6985d6` |
| SSE `stream_limit` iyileştirmesi | Uygulandı ve doğrulandı, **commit edilmedi** (onay bekliyor) |
| Fiziksel canlı ağ izleme | **BLOCKED** (`PHYSICAL_LIVE_ACCEPTED = False`). Hazırlık tamam; kullanıcı onayı bekleniyor. |
| Android | Yalnız plan. APK üretilmedi. |

Başlangıç `fe4124c96a5ef03073e81c4cf0bd699106f84b74`, dal `checkpoint/final-completion-phase1`. Push yapılmadı. `.claude/launch.json` commit dışında.

---

## 1. Faz 4K kapanışı

- **Commit:** `474e008` — `feat(soc): complete live network studio and isolated lab acceptance`. 61 dosya, yalnız Faz 4K kodu, testleri, raporu ve kanıtı.
- **Commit içeriği:**
  - `deploy/professional-live`: `live_network.py`, `test_live_network.py`, `capture.py`, `server.py`, `live_measurement.py`, `build.py`, `test_live_measurement.py`.
  - `apps/web`: `components/live-network/*`, `lib/live-network.ts`, `i18n/live-network.ts`, `app/live/page.tsx`, `soc.css`, `windows-live/live-network.tsx`.
  - `docs/evidence/phase4k-live-network/` ve Faz 4K raporu.
- **Commit yazar bilgisi:** Bu yönetici oturumunda git kimliği tanımlı değildi. Global ayara dokunmadım; önceki checkpoint'in yazar bilgisi yalnız bu komut için (`git -c`) kullanıldı.
- **Kabul kanıtı:**
  - Nihai kanıt `acceptance-20261213-004544.json` doğrulandı: API 12/12, UI 15/15, çalışırken kapanışta dumpcap 1 → 0.
- **Tarihsel kanıt:**
  - Başarısız ve ara koşuların JSON kanıtları repoda: `001124`, `003335`, `003659`, `003938`, `004208`, yetkisiz koşu 3, UI-only.
  - Bu koşuların tekrar eden ekran görüntüleri diskte duruyor ve `.gitignore` ile repo dışında tutuluyor (~44 MiB).
  - 1366'daki taşmayı belgeleyen görüntü repoda.
- **Sızıntı taraması:** Commit öncesi tüm `.json/.py/.cjs/.ps1` kanıtları tarandı. Bulgu yok.
  - Taranan alanlar: e-posta, ev dizini, kullanıcı adı, GUID, MAC, IPv6, 127/8 dışı IPv4, token ve parola alanları, SSID.
  - Tek eşleşme `ProcessId` alanındaki "ssId" harf dizisiydi; yanlış pozitif.

## 2. SSE iyileştirmesi (Görev 2)

**Kök neden:** Sunucu, akış slotunu ancak bir sonraki anlık görüntüyü yazmaya çalışıp hata alınca bırakıyordu. Bu da `time.sleep(1 s)` sonrasında oluyordu.
- Hızlı sayfa geçişinde tarayıcı eski `EventSource`'u kapatıp hemen yenisini açıyor.
- Eski slot o anda hâlâ dolu olduğu için oturum başına 2 akış sınırı aşılıyor ve `429 stream_limit` dönüyordu.
- İstemci tarafında da sorun vardı: iki hatadan sonra yoklamaya (polling) düşüyor ve akışa hiç geri dönmüyordu.

**Düzeltme** (sınırlar değişmedi: toplam 4, oturum başına 2, 300 sn ömür, 10 istek/sn):

| Yer | Değişiklik |
|---|---|
| `server.py` `live_stream` | Aralık beklemesi `peer_closed()` ile yapılıyor. `select` ile soket izleniyor; istemci bağlantıyı kapatınca (EOF veya reset) döngü hemen bitiyor ve slot `finally` içinde bırakılıyor. Oturum denetimi, RBAC (rol bazlı görünüm), CSRF ve ömür sınırı aynen duruyor. |
| `lib/live-network.ts` `subscribeLive` | Yoklama, 15 sn sonra akışa **tek bir** yeniden bağlanma denemesi yapıyor. Akış gelince yoklama duruyor. Döngüsel deneme yok. |

**Testler:**
- `test_stream_slot_is_freed_as_soon_as_the_client_leaves`:
  - Aralık 5 sn iken istemci kapanınca slot 1 sn içinde boşalıyor.
  - İkinci eşzamanlı akış hâlâ 429 alıyor.
  - Sonraki sayfa bağlanabiliyor.
  - Oturumsuz istek 401 alıyor.
  - Eski sunucu koduna karşı test **başarısız** oluyor (slot dolu kaldı); yani hatayı gerçekten yakalıyor.
- Vitest: "hands polling back to the stream…" — bekleme süresi içinde deneme yok, sonra tek deneme, akış gelince yoklama duruyor.

**Regresyon:**

| Kontrol | Sonuç |
|---|---|
| Backend | 665 geçti, 17 atlandı (önce 664) |
| Vitest | 47 dosya, 698 test geçti (önce 697) |
| tsc, ESLint (tüm web) | temiz |
| Next build | başarılı |

**Doğrulama koşusu** `acceptance-20261213-010456.json` (yönetici, yalnız loopback):
- API 12/12, UI 15/15. Çıkışta yakalama 0,04 sn içinde durdu. Kapanışta dumpcap 1 → 0. `dumpcap left running: 0`.
- **429 sayısı: 9 → 0.** Önceki koşuda 9 adet vardı, hepsi `/api/v1/live/stream` adresindeydi.
- Akış durumu TR ve EN'de `stream`.
- Süreç izleyicide fiziksel yakalama komutu 0. Bu koşunun ekran görüntüleri yalnız diskte.

**Faz 4K kapanışına etkisi:** Yok. Kapanış `474e008` ile ve o commit'in kanıtıyla geçerli. Bu düzeltme ayrı bir iyileştirme ve kabul davranışını değiştirmiyor; yalnız geçici 429 yanıtlarını kaldırıyor. Henüz commit edilmedi.

## 3. Fiziksel canlı ağ kabulü — hazırlık (Görev 3)

### 3.1 Salt okunur ön kontrol (`physical-preflight-20261213.json`)

Hiçbir ayar değişmedi, adaptör açılmadı, yakalama başlamadı. SSID, MAC, IP ve profil adı okunmadı.

| Kontrol | Sonuç | Kabule engel mi? |
|---|---|---|
| Yönetici yetkisi | `elevated: true` | Hayır |
| Npcap | 1.89, AdminOnly 1, LoopbackSupport 1, WinPcapCompatible 0, servis çalışıyor → **PASS** | Hayır |
| dumpcap / tshark | 5.0.0, mevcut | Hayır |
| Wi-Fi (802.11, fiziksel) bağlantı kategorisi | **Public** (Genel) | **Evet** — kapı yalnız `Private` kabul ediyor |
| Diğer profil | Sanal adaptör, Private, trafiği yok | — |
| Ürün anahtarı | `PHYSICAL_LIVE_ACCEPTED = False` | **Evet** — bilinçli |
| Yetki kapsamı | `own_home_network`, `own_lab_network`, `written_permission`; en çok 480 dk | — |

Kapı davranışı Faz 4K kabulünde de doğrulandı. Fiziksel adaptör üç gerekçeyle reddediliyor: `network_category_not_private`, `network_authorization_required`, `physical_live_not_accepted`. Eski `authorized:true` yolu da 409 alıyor.

### 3.2 Eksiksiz ön koşul listesi

Hepsi sağlanmadan fiziksel yakalama başlamaz. Yıldızlı (★) maddeleri yalnız kullanıcı yapabilir; ben yapmam.

1. ★ **Yazılı sahiplik ve kapsam onayı (sohbette):** Ağın kullanıcının kendi ev ağı olduğu. Yalnız kendi bilgisayarındaki Wi-Fi adaptörü. Toplam en çok 5 dakika, yalnız pasif metadata, ham PCAP yok.
2. ★ **Hane bilgilendirmesi:** Aynı ağdaki diğer cihazların bağlantı metadatası (IP, port, protokol, bayt sayısı) görünür. İçerik görünmez. Hanedeki diğer kişilerin haberdar olması önerilir.
3. ★ **Windows ağ kategorisini Private yapmak** (Ayarlar → Ağ ve İnternet → Wi-Fi → ağ özellikleri → "Özel ağ"). Bunu otomatik yapmam. Test sonrası Genel'e geri döndürmek kullanıcının tercihidir.
4. **Okul, kampüs, kafe, iş veya misafir ağında olmamak.** Ağ parmak izi (HMAC) yetkiyi o ağa bağlar. Başka ağa geçilirse `network_authorization_mismatch` alınır ve yakalama başlamaz.
5. **Yönetici yetkili oturum ve Npcap PASS** (mevcut).
6. ★ **Ağ yetkisi beyanını kullanıcının kendisi oluşturur:** Fiziksel kapı panelindeki form; `own_home_network`, sahiplik beyanı, `passiveOnly`, kısa süre. Kullanıcı adına beyan oluşturmam.
7. ★ **Tek kullanımlık onay:** Amaç `physical_live_monitoring`, süre 5 dk.
8. **`PHYSICAL_LIVE_ACCEPTED` için ayrı onay:** Anahtar `False` iken yakalama hiçbir koşulda başlamaz.
   - Kabul için iki seçenek var: (a) yalnız kabul süresince açık olan, sürüm paketine girmeyen bir yapılandırma; (b) anahtarı açan ayrı bir commit.
   - Hangisinin seçileceği kullanıcının kararı. Ben anahtarı değiştirmedim.
9. **Temiz başlangıç:** dumpcap 0, 47631/47632 portları boş, süreç izleyici çalışıyor.
10. **Kanıt maskelemesi:** Kanıtta SSID, MAC, fiziksel IP ve GUID yer almaz. Yalnız toplamlar, oranlar, kategori ve gerekçe kodları yazılır.

### 3.3 Kabul test senaryosu (en çok 5 dakika toplam yakalama)

Ön koşullar tamamsa, kullanıcının "başla" onayıyla yürütülür. Toplam yakalama süresi 5 dakikayı geçmez; her adımın süresi kaydedilir.

| # | Adım | Beklenen | Süre |
|---|---|---|---|
| 0 | Salt okunur ön kontrol + süreç izleyici | Npcap PASS, kategori Private, dumpcap 0 | — |
| 1 | Yetkisiz başlatma denemesi (beyan yok) | 409 `network_authorization_required`, dumpcap 0 | 0 |
| 2 | Kullanıcı beyanı + onay → Başlat | `real_live`; tek dumpcap, fiziksel adaptör, `-w -`, snaplen 128, dosya yok | — |
| 3 | Pasif gözlem (kullanıcı normal gezinir; tarama/saldırı yok) | Paket/bayt/seri artıyor; SSE `stream`; `payloadRetention: none`; `rawPcap: not_recorded`; analistte cihaz listesi yok | ≤ 120 sn |
| 4 | UI'dan **Durdur** | `user_stopped`; dumpcap 0 (≤ 2 sn) | — |
| 5 | Yeni onay + başlat → **yetkiyi geri al** | `authorization_revoked`; dumpcap 0; aynı beyanla yeniden başlatma reddedilir | ≤ 60 sn |
| 6 | Yeni beyan + onay + başlat → **çıkış yap** | `session_ended`; dumpcap 0 | ≤ 60 sn |
| 7 | Yeni beyan + onay + başlat → **sunucuyu kapat** | `server_shutdown`; job object dumpcap'i sonlandırır; 0 | ≤ 60 sn |
| 8 | Saklama denetimi | Çalışma dizinlerinde `.pcap/.pcapng` yok; kanıtta SSID/MAC/fiziksel IP yok | — |
| 9 | Kapanış | dumpcap 0, portlar boş, onaylar tüketilmiş, beyanlar iptal | — |

**Hemen durdurma ölçütleri:**
- Beklenmeyen bir adaptörde dumpcap görülmesi.
- Dosyaya yazan bir dumpcap.
- Paket hızı sınırına (15.000/sn) ulaşılması.
- PortScan dışı bir dedektörün canlı alarm üretmesi.
- Kullanıcının durdurma isteği.

**Kanıt:** `acceptance-physical-<stamp>.json` (yalnız toplamlar) ve maskelenmiş ekran görüntüleri. Dosyalar asla üzerine yazılmaz.

## 4. Android entegrasyonu — ön plan (Görev 4)

### 4.1 Mevcut durumun incelemesi

| Konu | Bugün | Android için sonuç |
|---|---|---|
| Dinleme adresi | API `127.0.0.1:47632`, web `127.0.0.1:47631` | Doğru. API olduğu gibi kalır; **LAN'a açılmaz**. |
| Parolalar | Rol hesapları her açılışta rastgele (`token_urlsafe(24)`). Yönetici tarafından belirlenen parolalar bellekte **düz metin** tutuluyor ve kalıcı değil. | Kullanıcının kendi belirlediği parola için önce **scrypt/Argon2 özetli, kalıcı** bir kimlik deposu gerekir. Parola koda veya APK'ya gömülmez. |
| Parola kuralı | 12–128 karakter; kullanıcı adını içeremez | Korunur. Telefon için yeterli. |
| Oturum | Çerez `Secure; HttpOnly; SameSite=Strict`, 3600 sn, CSRF + `Origin` denetimi | Tarayıcıya göre tasarlanmış. Uygulama için çerez yerine **cihaza bağlı token** gerekir. |
| Tek oturum kuralı | Aynı kullanıcı yeniden giriş yapınca önceki oturum kapanır | Tablet analist olarak girerse masaüstündeki analist oturumu düşer. Cihaz başına **ayrı hesap veya ayrı oturum türü** gerekir. |
| Giriş hız sınırı | Dakikada 5 hatalı deneme (genel) | Korunur; cihaz başına sınır eklenir. |
| Sözleşme | `agnobet.live.v1`, `schemaVersion` 1, rol bazlı görünümler, SSE | Değişmeden kullanılabilir. Android tarafında OkHttp SSE yeterli. |

### 4.2 Gereksinimler (salt okunur analist)

- **Rol:** Yalnız `analyst`. Yakalama başlatma/durdurma, adaptör, yetki ve onay uçları tablete hiç açılmaz. Sunucu tarafında izin listesiyle uygulanır (yalnız `GET snapshot|views|stream`).
- **Veri:** Analist görünümü zaten cihaz listesi ve tam uç nokta göstermiyor; aynen kalır.
- **Ağ:** Yalnız kullanıcının kendi ev ağı (Private). Public kategoride geçit kapanır.
- **Gizlilik:** Telefonda kalıcı önbellek yok. Bildirimlerde IP yok. Ekran görüntüsü engeli (`FLAG_SECURE`) var.

### 4.3 Mimari plan

```
Tablet (analist, salt okunur)
   │  TLS 1.3 + sertifika sabitleme (eşleştirmede alınan parmak izi)
   ▼
AğNöbet Mobil Geçidi (yeni, ayrı süreç; varsayılan KAPALI)
   - yalnız Private ağ arayüzünün IP'sine bağlanır, asla 0.0.0.0
   - Public'e geçişte kendini kapatır
   - izin listesi: GET /api/v1/live/{snapshot,snapshot?view=…,stream}
   │  127.0.0.1
   ▼
Mevcut API 127.0.0.1:47632 (değişmez)
```

1. **Önerilen ilk adım: USB üzerinden (`adb reverse tcp:…`).** Ağa hiç açılmaz; TLS ve eşleştirme gerektirmez. Geliştirme ve ilk kabul için en güvenli yol.
2. **Eşleştirme:**
   - Masaüstünde yönetici "Cihaz eşleştir"e basar. 2 dk geçerli, tek kullanımlık bir kod ve QR gösterilir (sertifika parmak izi + kod).
   - Tablet bir anahtar çifti üretir (Android Keystore, dışa aktarılamaz) ve açık anahtarını gönderir.
   - Geçit, cihaza özel bir kimlik kaydeder.
3. **Kimlik doğrulama:**
   - Kullanıcı kendi parolasını ilk kurulumda masaüstünde belirler. Özetlenmiş olarak saklanır.
   - Tablet bir kez parola + cihaz imzasıyla giriş yapar.
   - Kısa ömürlü (15 dk) erişim token'ı ve cihaza bağlı yenileme token'ı alır (en çok 7 gün, kullanımda dönüşür).
   - Token'lar yalnız Keystore ile şifreli depoda tutulur.
4. **Oturum yönetimi:**
   - Masaüstünde "Bağlı cihazlar" listesi olur: son görülme zamanı ve tek tıkla iptal.
   - İptal, açık SSE akışını hemen keser (mevcut oturum denetimiyle aynı yol).
   - Yönetici çıkışı tablet oturumlarını kapatmaz; ama yakalamayı durdurur.
5. **TLS:**
   - Geçit, kurulumda kendinden imzalı bir ECDSA P-256 sertifika üretir. Özel anahtar profil ACL'li dizinde durur.
   - Tablet bu sertifikayı eşleştirmedeki parmak iziyle sabitler.
   - Genel bir CA veya internete açık uç kullanılmaz.
6. **Sınırlar:** Mevcut akış sınırları geçerli. Ayrıca cihaz başına 1 akış ve geçit başına en çok 2 cihaz.

### 4.4 Sonraki faz için iş listesi (APK yok)

- Özetli ve kalıcı kimlik deposu, ilk kurulumda parola belirleme.
- Mobil geçit; `select`-tabanlı istemci-kapanma algılama zaten hazır.
- Eşleştirme ve cihaz kaydı uçları, "Bağlı cihazlar" arayüzü.
- Tablet için sözleşme uyum testleri (`parseSnapshot` eşleniği).
- Ayrı kabul planı: USB → Private ağ.
