# AğNöbet Faz 4K — Profesyonel Gerçek Zamanlı Ağ İzleme

**Durum: ACCEPTED / CLOSED** — izole lab, arayüz, API sözleşmesi ve güvenlik kapıları kabul edildi. **Fiziksel canlı ağ izleme BLOCKED** (`PHYSICAL_LIVE_ACCEPTED = False`); ayrı kullanıcı onayı ve ayrı bir kabul adımı olmadan açılmaz.

- Dal: `checkpoint/final-completion-phase1`, başlangıç `fe4124c96a5ef03073e81c4cf0bd699106f84b74`.
- Sürüm değişmedi: 1.3.0-rc.3. Commit, push, ZIP, EXE, APK ve USB kit değişikliği yapılmadı.
- rc arşivleri dokunulmadı (SHA-256 bu fazda yeniden ölçüldü):
  - rc1 `554f921239fa612fdf178ac04eb471075117f39c3abb9d2c6ecce8a90bea44f2`
  - rc2 `6ab14b30b8093fed655bf31d6687115792a231d7d91d7eb635b2e328ca85bae7`
- Kanıtlar: `docs/evidence/phase4k-live-network/`. Ev dizini `<home>` olarak maskelendi. SSID, MAC, adaptör GUID'i ve fiziksel IP yazılmadı. Commit öncesi tarama (e-posta, ev dizini, kullanıcı adı, GUID, MAC, IPv6, lab dışı IPv4, token/parola alanları, SSID): bulgu yok.
- Kanıt saklama:
  - Tüm koşuların JSON kanıtları (başarısız olanlar dahil) ve nihai koşunun 19 ekran görüntüsü repoda.
  - Önceki koşuların tekrar eden tam sayfa ekran görüntüleri diskte korunuyor ve klasör `.gitignore` dosyasıyla repo dışında tutuluyor (~44 MiB). Taşmayı belgeleyen görüntü (`screens-20261213-003335/tr-1366x768-isolated-lab.png`) repoda.

## Sonuç özeti

| Alan | Durum | Dayanak |
|---|---|---|
| Fiziksel canlı ağ izleme | **BLOCKED** | `PHYSICAL_LIVE_ACCEPTED = False`. Gerçek fiziksel yakalama başlatılmadı. Ayrı kullanıcı onayı olmadan kabul edilmeyecek. |
| Live Network Studio arayüzü (TR/EN, 3 çözünürlük) | **ACCEPTED** | Nihai koşu: 15/15 UI denetimi, 19 ekran görüntüsü, yatay taşma 0 px, sayfa hatası 0, dış istek 0 |
| Güvenlik kapıları (fiziksel ret, RBAC, CSRF, Origin, Npcap) | **ACCEPTED** | pytest ve nihai yönetici yetkili koşu (bölüm 4 ve 6) |
| İzole loopback lab kabulü | **ACCEPTED** | Nihai koşu `acceptance-20261213-004544.json`: 12/12 API denetimi, çıkışta durma 0,02 sn, temiz kapanış, `dumpcap left running: 0` |
| **Faz 4K genel** | **ACCEPTED / CLOSED** (kapsam: arayüz, sözleşme, kapılar, izole lab) | Fiziksel canlı izleme bilerek **BLOCKED** kalır; ayrı onayla ayrı bir adımdır (bölüm 7). |

> Yetki: Nihai kabul yönetici yetkili oturumda koşturuldu (bütünlük düzeyi Yüksek, S-1-16-12288; `admin=True`). Daha önceki yetkisiz denemede (Orta, S-1-16-8192) sistem kapıyı kapalı tuttu: adaptör listelenmedi, yakalama başlamadı (`acceptance-run3-not-elevated.json`, `watch-run3-not-elevated.json`).
>
> Tarayıcı: Kullanıcının ilk yönetici koşusu, Playwright 1.65.0'ın beklediği `chromium-headless-shell` revizyon 1254 kurulu olmadığı için UI adımında durdu (`watch-20261213-001124-failed-ui.json`). Resmi araçla yalnız bu bileşen kuruldu: `pnpm exec playwright install --only-shell chromium` (Chrome 158.0.8127.18). Başka tarayıcı, global npm ya da Node ayarı değiştirilmedi. Kısa açılış testi geçti.

## 1. Arayüz ve ekran görüntüleri

`/live` sayfası artık **Ağ İzleme Stüdyosu / Network Monitoring Studio** ile açılıyor.

- **Görsel dil:**
  - Koyu lacivert ve antrasit yüzeyler (`#0d131c`, `#111a26`), ölçülü turkuaz vurgu (`#2aa7b2`).
  - Animasyon, neon ve sahte hareket yok. `prefers-reduced-motion` destekleniyor.
- **Bölümler:**
  1. Trafik özeti (6 KPI)
  2. Saniyedeki paket ve saniyedeki bayt. İki ayrı grafik, tek eksen, 2 px çizgi, artı imleç ve ipucu, klavye ile gezinme, tablo görünümü. Eksik saniyede çizgi kesilir, ara değer uydurulmaz.
  3. Etkin bağlantılar
  4. Protokol dağılımı
  5. Ağ cihazları (role göre)
  6. Kaynak → hedef bağlantıları
  7. Güvenlik olayları
  8. Olay zaman çizelgesi
  9. Suricata 8.0.8 / Zeek 9.0.2 durumu ve canlı alarm üretebilen dedektörler
  10. Yakalama oturumu denetimleri
- **Boş durumlar:** "İzleme başlatılmadı", "Arayüz seçilmedi", "Henüz trafik yok", "Gerçek bir saldırı yoksa alarm üretilmez". Sayı uydurulmaz; boştayken her değer 0'dır ve bu açıkça yazılır.
- **Mod bandı (üç mod hiç karışmaz):**
  - `İZLEME BAŞLATILMADI`
  - `İZOLE LAB` (gri)
  - `GERÇEK CANLI AĞ` (turkuaz)
  - `KAYITLI DEMO` (altın)
  - "Canlı / Live" sözcüğü yalnız `real_live` modunda kullanılır. Lab ve demo başlıkları test ile denetlenir.
- **Kayıtlı demo:**
  - `/api/v1/demo/recorded` verisinden gelir: 2 analiz, 861 olay, 7 olay kaydı, bütünlük doğrulanmış, kayıt anındaki motor sürümleri.
  - Kayıtta saniyelik seri olmadığı için grafik çizilmez ve bu açıklanır.
- **Eski paneller:** Gölge modu araştırma telemetrisi (DDoS shadow, CIC değerlendirmesi) katlanır bir "Araştırma telemetrisi · alarm üretmez" bölümüne taşındı. Yakalama hattı, canlı alarmlar ve ölçüm panelleri sayfada kaldı.

**Ekran görüntüleri** (nihai koşu, `screens-20261213-004544/`, Chrome 158.0.8127.18):

| Dosya | İçerik |
|---|---|
| `tr-/en-1366x768-idle.png`, `tr-/en-1920x1080-idle.png`, `tr-/en-2560x1440-idle.png` | Yakalama yokken stüdyo (yakalama başlamadan önce) |
| `tr-/en-1920x1080-recorded-demo.png` | Kayıtlı demo; stüdyo metninde "live/canlı" yok, grafik yok |
| `tr-/en-physical-gates-blocked.png` | Wi-Fi seçili: 3 kapı gerekçesi, BLOCKED uyarısı, Başlat ve fiziksel onay devre dışı |
| `tr-/en-1366x768-isolated-lab.png`, `tr-/en-1920x1080-isolated-lab.png`, `tr-/en-2560x1440-isolated-lab.png` | UI'den başlatılan izole lab, gerçek loopback telemetrisi |
| `tr-/en-chart-pps-tooltip.png` | Paket/s grafiği, artı imleç ve ipucu |
| `tr-1920x1080-analyst-lab.png` | Analist: toplam sayılar, cihaz listesi ve denetimler yok |
| `ui-proof.json` | 15 denetim, taşma ölçümü, konsol, 429 yolları, sayfa hataları, dış istekler |

- **Kabul sırasında bulunup düzeltilen arayüz kusurları:**
  - 1366×768'de lab verisiyle 38 px yatay taşma vardı: cihaz ve çift tabloları dar üç sütunlu ızgaraya sığmıyordu. Tablolar kendi kaydırma kabına alındı; üç sütun yalnız ≥1700 px'te kullanılıyor.
  - Zaman çizelgesi ve olaylarda ham ISO zaman damgası yerine yerel saat gösteriliyor.
  - `user_stopped`, `capture_limit`, `consent_revoked` ve `failed` gerekçeleri TR/EN çevrildi.
- **Yakalama sürerken bağdaştırıcı seçimi kilitli:** oturum ortasında adaptör değiştirilemez; iki dilde denetlendi.
- **SSE:** İki dilde de "Akış bağlı (SSE)".
- **Gözlem (429):** Nihai koşuda 9 adet `429` vardı, hepsi `/api/v1/live/stream` (`stream_limit`). Test 19 hızlı sayfa geçişi yapıyor. Kapatılan sayfanın SSE bağlantısı sunucuda ~1 sn açık kalıyor ve oturum başına 2 akış sınırı geçici ret veriyor. İstemci her seferinde yeniden bağlandı; veri kaybı yok. Sınır bilinçli bir kaynak korumasıdır. *Kapanış sonrası:* Kapanan bağlantı artık hemen algılanıyor ve sınır değiştirilmeden 429 sayısı 0'a indi (`acceptance-20261213-010456.json`); bkz. `AGNOBET_PHASE4K_CLOSURE_AND_READINESS_TR.md` §2.

## 2. Gerçek telemetri veri sözleşmesi — `agnobet.live.v1`

- **Genel:**
  - `schemaVersion: 1`, `/api/v1/live/*`.
  - Kaynak etiketleri `live` (fiziksel) ve `lab_live` (izole lab). `offline_replay` bu sözleşmede hiç görünmez.
  - İstemci ayrıştırıcısı (`lib/live-network.ts → parseSnapshot`) şu yanıtları reddeder:
    - mod ile kaynak uyuşmazlığı (lab verisini canlı göstermek);
    - negatif sayı;
    - `payloadRetention ≠ none`;
    - `autoStart ≠ false`;
    - live/lab_live dışı olay kaynağı.
- **Anlık görüntü alanları:**
  - `mode`
  - `session`: durum, gerekçe, kaynak, paket/bayt, süre, sınır, seçili adaptör, `payloadRetention:"none"`, `snaplenBytes:128`, `rawPcap:"not_recorded"`
  - `traffic`: pps/bps (son 5 sn), saniyelik seri, 120 sn pencere
  - `protocols`, `connections`, `devices`, `pairs`
  - `events`: alarm listesi, `liveDetectors`, sayaçlar
  - `timeline`, `engines`, `authorization`, `adapters`, `limits`
- **Veri kaynağı:** Tüm sayılar `dumpcap` çıktısından (stdout `-w -`, 128 bayt başlık) üretilir.
- **Uç noktalar:**
  - Profil anahtarlı HMAC ile maskelenir, örneğin `IPv4 local · ab12cd34`.
  - Yönetici etiketleri görür.
  - Analist yalnız "IPv4 local / IPv4 peer" sınıfını ve toplam sayıları görür; cihaz listesi kapalıdır.

## 3. CapturePipeline değişiklikleri (`capture.py`)

- **Adaptör keşfi:**
  - Yalnız okunur PowerShell ile bağlantı profili kategorisi, varsayılan ağ geçidi MAC'i (komşu önbelleği) ve önekler okunur.
  - Bunlar yalnız 32 hex HMAC parmak izine çevrilir (`network_identity`). Ham ağ adı ve MAC saklanmaz, döndürülmez.
  - Keşif yalnız açık "Bağdaştırıcıları yenile" isteğiyle çalışır.
- **Başlatma (TOCTOU kapatıldı):** `start(..., verify=)` kararı **taze** keşif verisiyle yeniden çalıştırır.
- **Kaynak sınırları:**
  - Paket hızı tavanı 15.000/sn; aşılırsa `packet_rate_limit` ile durur.
  - Cihaz tablosu en fazla 256 (LRU).
  - Seri 120 sn.
  - Mevcut süre ve paket sınırları korunur.
- **Yetim süreç önleme:**
  - Her dumpcap, kapanınca öldüren bir **iş nesnesine** bağlanır (256 MiB).
  - Bağlanamazsa süreç öldürülür, yakalama `capture_job_unavailable` ile başlatılmaz.
- **Yeni `telemetry(admin)`:** seri, protokol payları, bağlantılar, ilk 10 çift, cihazlar (role göre), limitler.

## 4. Fiziksel adaptör güvenlik kapıları

`live_network.physical_decision` tüm gerekçeleri birlikte döndürür. Hiçbir onay belirteci harcanmadan önce değerlendirilir.

| Sıra | Gerekçe | Anlamı |
|---|---|---|
| 1 | `adapter_not_selected` / `adapter_is_isolated_lab` / `adapter_not_ready` | Açıkça seçilmiş, hazır, fiziksel adaptör |
| 2 | `network_category_not_private` | Windows'ta **Özel** olmayan ağ (Genel, kurum/etki alanı) reddedilir |
| 3 | `network_identity_unknown` | Ağ kimliği okunamazsa reddedilir |
| 4 | `network_authorization_required` / `network_authorization_mismatch` | Bu adaptör **ve bu ağ** için etkin ağ yetkisi gerekir |
| 5 | `npcap_not_verified` | Npcap AdminOnly ön denetimi zorunlu |
| 6 | `physical_live_not_accepted` | Ürün anahtarı kapalı (ayrı onay olmadan açılmaz) |

- **Ağ yetkisi** (`POST /api/v1/live/authorizations`, yalnız yönetici, CSRF ve Origin denetimli):
  - Yetki türü: kendi ev ağım, kendi lab ağım veya yazılı izin.
  - Kapsam metni, iki beyan (`ownerAttestation`, `passiveOnly`), en fazla 480 dk.
  - Adaptör başına bir etkin yetki. Geri alınırsa eşleşen yakalama durur.
- **Ayrı tek kullanımlık onay:** Amaç `physical_live_monitoring`; en fazla 30 dk, 1 oturum, 2.000.000 paket. Ham PCAP yok.
- **Daha önce açık kalan yol kapatıldı:** Eski `/windows/live/start {"authorized":true}` yolu fiziksel adaptörde artık **409 `physical_live_blocked`** döner. Bu yolla Npcap denetimi ve onay olmadan Wi-Fi yakalaması başlatılabiliyordu.
- **Lab:** Lab adaptörü de Npcap ön denetimi ve lab onayı ister. Lab onayı fiziksel adaptörde reddedilir.
- **Kapsam dışı:** Monitör modu, aktif tarama ve başka cihazların trafiğini zorla toplama hiç yok; yalnız pasif dinleme.
- **Oturum bekçisi (1 sn):**
  - Yakalamayı başlatan yönetici oturumu kapanırsa yakalama `session_ended` ile durur.
  - Aynı kullanıcının yeni oturumu eskisini kapatır ve yakalamayı durdurur.
  - Sunucu kapanırken `server_shutdown` ile durur.

**Nihai yönetici yetkili koşuda ölçülen retler** (`acceptance-20261213-004544.json`; fiziksel adaptör 1 adet, bu makinede ağ kategorisi *Genel*):

| İstek | Sonuç |
|---|---|
| `POST /live/session/start` (fiziksel) | 409 `physical_live_blocked`, gerekçeler: `network_category_not_private`, `network_authorization_required`, `physical_live_not_accepted` |
| Eski `authorized:true` yolu | 409 `physical_live_blocked` (aynı gerekçeler) |
| Ağ yetkisi olmadan fiziksel onay | 409 `network_authorization_required` |
| Fiziksel adaptörde lab onayı | 409 `interface_not_allowed` |
| Beyansız ağ yetkisi | 422 `attestation_required` |
| Analist başlatma / CSRF'siz / yabancı Origin | 403 `forbidden` / `csrf_failed` / `csrf_origin` |
| Bu istekler boyunca dumpcap | 0 süreç (önce ve sonra) |

Gerçek bir ev ağı için ağ yetkisi **oluşturulmadı**; sizin adınıza beyan verilmedi.

## 5. Canlı SOC entegrasyonu

- **Motorlar:** Suricata 8.0.8 ve Zeek 9.0.2 hazırlık durumu motor paneline gelir. 30 sn önbelleklenir; hata olursa "Bilinmiyor" gösterilir.
- **Motorların canlı modu engelli:** Motorlar yalnız çevrimdışı PCAP analiz eder ve arayüz bunu söyler.
- **Canlı alarm:** Yalnız kabul edilmiş `portscan_behavior` dedektörü canlı alarm üretebilir.
  - rev2 aday imzası yükseltilmedi.
  - DDoS ve Botnet canlı alarm olarak açılmadı; gölge modunda kalır.
- **Olaylar:** `live` / `lab_live` etiketiyle olay kaydına bağlanır. `offline_replay` ayrı kalır.
- **Zaman çizelgesi:** Oturum başladı/durdu, alarm ve durma gerekçesi (`session_ended`, `packet_rate_limit`, `authorization_revoked`, `server_shutdown`).
- **Denetim kaydı:** `live.network_authorization`, `..._revoke`, reddedilen başlatmalar (`denied`).

## 6. Test sonuçları

| Paket | Sonuç |
|---|---|
| Backend pytest (`deploy/professional-live`, tam) | **664 geçti, 17 atlandı, 0 hata** |
| Yeni `test_live_network.py` | 22 test |
| Vitest (tam) | **47 dosya, 697 test geçti** |
| Yeni `live-network-studio.test.tsx` | 12 test |
| TypeScript `tsc --noEmit` | temiz |
| ESLint `--max-warnings=0` | temiz |
| Next üretim derlemesi | başarılı (`.next-phase5c-4c0000000001`) |
| `graphify update .` | güncellendi |

**`test_live_network.py` kapsamı:**
- Varsayılan kapalı.
- Ağ kimliği parmak izi ve gerekçe sırası.
- Yetki deposu, hız sınırlayıcı ve akış yuvaları.
- Rol görünümleri.
- Zararsız lab trafiğinde alarm olmaması.
- Paket hızı durdurması.
- **Gerçek iş nesnesi öldürme testi**, iş nesnesi hatasında kapalı kalma, taze keşifle doğrulama.
- Fiziksel başlatmanın belirteç harcanmadan reddi (3 yol).
- Yetki RBAC, CSRF ve Origin.
- Lab'ın Npcap ve onay istemesi.
- Sözleşme görünümleri ve "uydurma sayı yok".
- Hız sınırı; SSE akışı, çıkışta sonlanma ve üst sınır.
- Oturum kaybında bekçinin durdurması.
- Anahtar açıkken yetkili ağda `-w -` ve `-s 128` ile başlama; başka ağın reddi.
- `server_close` durdurması; motor önbelleği.

**Web testleri:**
- Ayrıştırıcının karışık veya uydurma veriyi reddi; SSE → yoklama geri dönüşü.
- Boşta doğru boş durumlar ve sıfır POST (otomatik başlatma yok).
- Gerçek lab telemetrisi: eksik saniyede kesilen çizgi, klavye ipucu, tablo görünümü.
- Lab ve demoda "canlı/live" olmaması; yalnız gerçek fiziksel modda "Live".
- Analistte toplam sayılar ve denetim yok.
- Fiziksel kapılar BLOCKED iken Başlat'ın devre dışı olması.
- Lab'ın yalnız tek kullanımlık onayla başlaması, belirtecin ekranda görünmemesi.

**İzole loopback lab kabulü** (`run_phase4k.py` + `phase4k_ui.cjs`, sarmalayıcı `run_acceptance.ps1`):
- Yeni test profili `%TEMP%` altında açıldı; mevcut profillere dokunulmadı.
- Trafik: 127.77.0.10 → 127.77.0.20:18080, tek port, HTTP/1.0, ≤2 istek/sn. Tarama yok.
- Her oturumdan önce yalıtım denetimi yapıldı (2/2 geçti). Lab hedefi 93 bağlantı kabul etti.

| Denetim | Nihai koşu `20261213-004544` | Kanıt |
|---|---|---|
| Başlangıçta otomatik yakalama yok, sayılar 0, adaptör listesi boş | PASS | `idle_no_autostart` |
| Keşif yalnız açık "Yenile" ile | PASS: lab adaptörü hazır, 1 fiziksel adaptör | `refresh_explicit` |
| Sözleşmede fiziksel BLOCKED | PASS: `network_category_not_private`, `network_authorization_required`, `physical_live_not_accepted` | `physical_blocked_in_contract` |
| Fiziksel ret yolları (8 istek) | PASS: bölüm 4 tablosu; öncesi ve sonrası dumpcap 0 | `physical_refused` |
| Yalnız loopback dumpcap | PASS: 1 süreç, `\Device\NPF_Loopback`, fiziksel yok, `-w -` (stdout), `-s 118` (NULL bağlantı tipi: 4 bayt başlık + 114 = Ethernet'teki 128 baytın karşılığı) | `lab_capture_loopback_only` |
| Gerçek telemetri | PASS: 229 paket, 13.506 bayt, 10 saniyelik seri, %100 TCP, 20 etkin bağlantı, 22,6 paket/s, 1,33 kB/s | `lab_real_telemetry` |
| Zararsız trafikte alarm yok | PASS: 0 olay. Canlı alarm üretebilen tek dedektör `portscan_behavior`. İçerik saklanmıyor (`payloadRetention: none`), ham PCAP yok. | `benign_no_alert` |
| SSE | PASS: 200, `text/event-stream`, 3 anlık görüntü (183 → 206 → 229 paket), hepsi `isolated_lab` | `sse_stream` |
| Rol görünümleri | PASS: 8 görünüm 200. Analistte cihaz listesi yok, uç nokta yalnız "IPv4 local/peer", `/live/authorizations` 403. | `role_views` |
| Durdurma ve temizlik | PASS: `stopped / user_stopped`, dumpcap 0 | `stop_cleanup` |
| Çıkışta yakalamanın durması | PASS: çıkıştan **0,02 sn** sonra `session_ended`; dumpcap 1 → 0 | `logout_stops_capture` |
| UI denetimleriyle lab başlatma | PASS: Yenile → lab → onay → Başlat; `isolated_lab`, tek loopback dumpcap | `ui_started_lab_only` |
| Çalışırken temiz kapanış | PASS: kapanıştan önce yakalama `running`, dumpcap 1 (loopback); kapanıştan sonra 0 | `dumpcapBefore/AfterShutdown` |
| Sarmalayıcı son denetimi | `dumpcap left running: 0` | konsol |
| UI kabulü | 15/15 PASS, 19 ekran görüntüsü, taşma 0 px | `screens-20261213-004544/ui-proof.json` |
| Süreç izleme (`Win32_ProcessStartTrace`) | 424 süreç başlangıcı. Yakalama komutlarından fiziksel olan: **0**. Okunabilen 2 yakalama komut satırının ikisi de loopback. | `watch-20261213-004544.json` |

**Koşu geçmişi** (hiçbiri başkasının üzerine yazılmadı):
- **`20261213-001124` (kullanıcı):** UI tarayıcısı eksikti. Tarayıcı açılışı `try` dışında kaldığı için API tarafı bekledi; düzeltildi.
- **`003335`:** API 12/12. UI, 1366'da 38 px taşma buldu; düzeltildi.
- **`003659`:** Taşma giderildi. Test, çalışan oturumda kilitli adaptörü seçmeye çalıştı (doğru davranış); test düzeltildi.
- **`003938`:** UI 15/15. Betiğin analist gözlemcisi tek-oturum kuralıyla kapandı, bu yüzden "çalışırken kapanış" bu koşuda doğrulanmadı; düzeltildi.
- **`004544`:** Nihai koşu, her şey PASS.

Bazı kısa ömürlü dumpcap/tshark süreçleri (keşif ve Npcap ön denetimi) komut satırı okunmadan bittiği için izleyicide "exited before lookup" olarak görünür. Yakalama süreçlerinin loopback olduğu, betiğin çalışma anı denetimiyle ayrıca doğrulandı.

## 7. Gerçek ağ kabulü için gereken izin ve kurulum (yapılmadı)

Fiziksel canlı kabul **ayrı ve açık onayınız** olmadan yapılmayacak. Önerilen güvenli plan:

1. **Ön koşullar:**
   - Yalnız **kendi ev ağınız** olacak. Okul, kampüs, işyeri ve misafir ağı olmayacak.
   - Windows'ta bu bağlantıyı siz **Özel ağ** yaparsınız. Bu makinede şu anki kategori *Genel* ve bu yüzden reddediliyor. BitLocker ve Npcap ayarlarına dokunulmaz.
2. **Yönetici oturumu:** AğNöbet'i yönetici yetkili açarsınız (Npcap AdminOnly).
3. **Ağ yetkisi:** Arayüzde "Bağdaştırıcıları yenile" → Wi-Fi adaptörü → Ağ yetkisi: "Kendi ev ağım", kapsam metni, iki beyan, kısa süre (ör. 60 dk). Beyanları **siz** işaretlersiniz.
4. **Kod değişikliği:** `PHYSICAL_LIVE_ACCEPTED` için incelenmiş, ayrı bir değişiklik yapılır; yalnız sizin yazılı onayınızla. Bu fazda yapılmadı.
5. **Gözetimli oturum:**
   - Tek kullanımlık fiziksel onay alınır, en fazla 30 dk ve 1 oturum.
   - 5 dakikalık oturum, süreç izleyici açıkken yapılır.
   - Yalnız kendi cihazınızın olağan trafiği (web gezintisi). Tarama ve saldırı trafiği yok.
6. **Beklenen kanıt:**
   - Tek dumpcap ve iş nesnesi; `-s 128`, `-w -`.
   - Ham PCAP yok.
   - Alarm yok (saldırı yoksa).
   - Çıkış ve kapanışta dumpcap 0.
   - Ağ yalnız maskeli etiketle görünür.
7. **Geri alma:** Yetkiyi geri almak yakalamayı anında durdurur.

## 8. Android API sözleşmesi (`agnobet.live.v1`)

- **Kimlik doğrulama:** Mevcut oturum çerezi, değiştirme isteklerinde `X-CSRF-Token` ve `Origin`.
- **Ağ:** Sunucu yalnız `127.0.0.1` dinler. Yerel ağ dışına otomatik açılım yok. Tablet erişimi için ayrıca tasarlanacak ve onaylanacak bir yerel ağ köprüsü gerekir; bu fazda **açılmadı**.

| Yöntem | Yol | Rol | Açıklama |
|---|---|---|---|
| GET | `/api/v1/live/snapshot` | analist+ | Tam anlık görüntü (role göre alanlar) |
| GET | `/api/v1/live/session` · `traffic` · `connections` · `protocols` · `events` · `engines` · `adapter` · `authorization` | analist+ | Alt kümeler |
| GET | `/api/v1/live/stream` | analist+ | SSE: `retry: 2000`, saniyede bir `event: snapshot`, `event: end` (`session_ended` / `stream_lifetime`) |
| GET | `/api/v1/live/authorizations` | yönetici | Ağ yetkileri (yalnız parmak izi etiketi) |
| POST | `/api/v1/live/authorizations` · `/{id}/revoke` | yönetici | Ağ yetkisi oluştur / geri al |
| POST | `/api/v1/live/adapters/refresh` | yönetici | Açık keşif |
| POST | `/api/v1/live/session/start` · `stop` | yönetici | `{interface, consent}` ile başlat; durdur |

- **Sınırlar:**
  - Oturum başına jeton kovası: 30 istek kapasite, 10/sn; aşılırsa 429 `rate_limited`.
  - SSE: toplam 4, oturum başına 2 akış, en fazla 300 sn; aşılırsa 429 `stream_limit`.
- **Neden WebSocket değil SSE:**
  - Mevcut `BaseHTTPRequestHandler` WebSocket yükseltmesi desteklemiyor.
  - Akış tek yönlü; SSE HTTP ve çerezle kimlik doğrulamayı aynen kullanır.
  - Kesilince otomatik yeniden bağlanır. Android'de OkHttp-SSE ile tüketilebilir.
- **Sürümleme:** Kırıcı değişiklikler `agnobet.live.v2` / `schemaVersion: 2` ile yeni yolda yapılır. İstemci tanımadığı sürümü reddeder.

## 9. Kalan engeller

1. **Fiziksel canlı kabul:** Bilerek BLOCKED. Ayrı onay, Özel ağ, ağ yetkisi ve incelenmiş anahtar değişikliği gerekir (bölüm 7).
2. **İzole lab kabulü:** Tamamlandı (ACCEPTED). Engel yok.
3. **Küçük iyileştirme (giderildi, commit bekliyor):** Kapanan SSE bağlantısının akış yuvasını ~1 sn tutması geçici 429'a yol açıyordu. Düzeltme ve doğrulaması: `AGNOBET_PHASE4K_CLOSURE_AND_READINESS_TR.md` §2.
4. **Etiketler:** Sayfa başlığı ve eski "Canlı IDS alarmları" paneli, kayıtlı demo sekmesindeyken de görünür. Bunlar canlı kaynağın kendi etiketleri; demo verisi göstermiyorlar.
5. **Android:** Sözleşme hazır. Tablete ağ erişimi ve sertifika/eşleştirme tasarımı ayrı bir fazdır.

## 10. Kullanıcının manuel test adımları

**A. Lab kabulünü yeniden üretme** (isteğe bağlı; fiziksel ağ yok, yalnız loopback):

1. Başlat → "Windows PowerShell" → sağ tık → **Yönetici olarak çalıştır**. Uygulamanın Terminal sekmesi yetkisizdir; o sekmeyi kullanmayın.
2. Çalıştırın:

   ```powershell
   cd <home>\Documents\AgNobet; powershell -NoProfile -ExecutionPolicy Bypass -File .\docs\evidence\phase4k-live-network\run_acceptance.ps1
   ```

3. Betik yaklaşık 2–3 dk sürer. Sonunda `dumpcap left running: 0` yazmalıdır.
4. Sonuç dosyaları `acceptance-<tarih>.json`, `screens-<tarih>\` ve `watch-<tarih>.jsonl` olarak yazılır. Tüm denetimler PASS ise lab kabulü ACCEPTED olur.

**B. Arayüzü elle deneme:**

1. AğNöbet'i açın → **Canlı Ağ İzleme**. Bant "İZLEME BAŞLATILMADI", tüm sayılar 0, "Arayüz seçilmedi" görünmeli. Hiçbir süreç başlamamalı.
2. "Kayıtlı demo" sekmesi: bant "KAYITLI DEMO", grafik yok, stüdyoda "Canlı" sözcüğü yok.
3. Yönetici olarak "Bağdaştırıcıları yenile":
   - Wi-Fi'ı seçin. Kapılar listelenmeli (Özel ağ değil, ağ yetkisi yok, fiziksel kabul tamamlanmadı) ve **Başlat** devre dışı kalmalı.
   - **Ağ yetkisi kaydetmeyin.**
4. "AğNöbet virtual lab" → "Lab yakalama onayı oluştur" → "Gözlemi başlat". Bant "İZOLE LAB" olur. Grafikler yalnız gerçek loopback trafiğiyle dolar; trafik yoksa "Henüz trafik yok" görünür.
5. "Çıkış yap": yakalama 1–2 sn içinde durmalı, Görev Yöneticisi'nde `dumpcap.exe` kalmamalı.
6. Analist hesabıyla girin: cihaz listesi yerine toplam sayılar görünmeli, yakalama düğmeleri görünmemeli.

## Değişen ve eklenen dosyalar

- **Backend:**
  - Yeni: `deploy/professional-live/live_network.py`, `test_live_network.py`.
  - Değişen: `capture.py`, `server.py`, `live_measurement.py` (yeni amaç), `build.py` (modül listesi), `test_live_measurement.py`.
- **Web:**
  - Yeni: `apps/web/src/lib/live-network.ts`, `i18n/live-network.ts`, `components/live-network/` (stüdyo, grafik, oturum denetimleri, testler).
  - Değişen: `app/live/page.tsx`, `app/soc.css` (`.lns-*`), `components/windows-live/live-network.tsx` (`research` görünümü).
- **Kanıt:** `docs/evidence/phase4k-live-network/` (`run_phase4k.py`, `phase4k_ui.cjs`, `run_acceptance.ps1`, sonuçlar, ekran görüntüleri).
- **Dokunulmayanlar:** Mevcut 50 profil, AFET360 ve S projeleri, USB Demo Kit, BitLocker ve Npcap ayarları.
