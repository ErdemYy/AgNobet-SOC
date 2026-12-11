# AğNöbet — Phase 4C Final Entegrasyon Raporu

**Tarih:** 2026-12-11
**Başlangıç noktası:** `c4537bb` (Phase 5B)
**Dal:** `checkpoint/final-completion-phase1`
**Durum:** Değişiklikler commit edilmedi. Push ve ZIP yapılmadı.

**Kapsam.** Tek dumpcap yakalama hattı, ham PCAP spool'u ve lab_live SOC yayın yolu Windows sunucusuna bağlandı. Doğrulamalar yalnızca sahte capture süreçleri ve kayıtlı motor çıktılarıyla yapıldı.

Bu görevde:

- gerçek yakalama yapılmadı;
- tarama yapılmadı;
- WSL, Docker, Suricata veya dumpcap çalıştırılmadı;
- BitLocker'a dokunulmadı.

---

## 1. Gerçekten eklenen API uçları

Tüm uçlar `/api/v1/windows/ids/...` altındadır. Her POST isteğinde şu kontroller yapılır:

- `Origin` başlığı web kökenine eşit olmalıdır;
- oturum çerezi geçerli olmalıdır;
- `X-CSRF-Token` başlığı oturumdaki CSRF değeriyle eşleşmelidir (`compare_digest` ile).

Admin olmayan kullanıcının spool isteği 403 alır ve **audit'e `capture.spool / denied` olarak yazılır.**

| Yöntem | Yol | Rol | İşlev |
|---|---|---|---|
| GET | `/spool` | admin, analist | Mevcut panel durumu. Artık gerçek pipeline durumunu gösterir. |
| GET | `/spool/health` | admin, analist | Kuyruk, ledger, şifreleme, yayın kararı, anahtarlar, geri tutulan koşular, tick hatası. |
| GET | `/spool/consents` | admin | Ham PCAP izinleri. Token döndürülmez, yalnızca sha256'sı saklanır. |
| POST | `/spool/consents` | admin | Süreli, tek kullanımlık ham PCAP izni verir (alanlar aşağıda). Token yalnızca bir kez döner. |
| POST | `/spool/consents/{id}/revoke` | admin | İzni iptal eder. Etkin oturum bu izne bağlıysa güvenli durdurma yapılır. |
| POST | `/spool/start` | admin | Gövde `{interface, consent, spoolConsent, requestId}`. Tek dumpcap başlatır; PortScan RAM'den, spool diskten beslenir. |
| POST | `/spool/stop` | admin | Güvenli durdurma: önce capture durur, sonra son chunk mühürlenir. Kuyruk boşalınca otomatik finalize edilir. |
| POST | `/spool/finalize` | admin | Silahsız (kurtarılmış veya durmuş) oturumu kapatır. İsteğe bağlı `discardUnanalysed` ile analiz edilmemiş chunk'lar güvenli silinir ve ledger'a yazılır. |
| GET | `/engines` (mevcut) | admin, analist | Motor sağlığı. Değişmedi. |

`POST /spool/consents` için zorunlu alanlar:

- `interface`
- `durationMinutes`
- `scope`
- `rawPcapToDisk`
- `quotaMiB`
- `retentionHours`
- `snaplen`
- `acknowledgement:"raw-pcap-to-disk"`

**Kod:**

- `deploy/professional-live/capture_service.py` (yeni, `SpoolService`)
- `server.py`: rotalar, tick iş parçacığı, `server_close` içinde shutdown, logout'ta durdurma.

---

## 2. Yetkilendirme ve izin kapıları

`/spool/start`, **hiçbir token harcamadan ve hiçbir bayt yazmadan önce** şu kontrolleri sırayla yapar:

1. **Girdi şeması:** Tam olarak 4 anahtar beklenir. `requestId` geçerli bir UUIDv4 olmalıdır. Aksi halde 422.
2. **Replay koruması:** Daha önce görülmüş `requestId` reddedilir (409 `request_replayed`). Son 256 kimlik tutulur.
3. **Meşguliyet:** Başka bir capture veya spool oturumu açıksa ya da önceki oturum finalize edilmemişse 409.
4. **Kaynak izolasyonu:**
   - Arayüz `AGNOBET-VIRTUAL-LAB-LOOPBACK` olmalıdır. Fiziksel adaptör 409 `physical_capture_not_accepted` alır.
   - `CapturePipeline` içindeki `lab_only=True` ve motorlardaki `origin` kontrolü aynı kuralı ayrıca uygular.
5. **lab_live yayın kararı** (`ids_engines.lab_live_publish_decision`). Tamamı geçmelidir:
   - motor anahtarı `LAB_LIVE_PUBLISH_ENABLED` ve SOC anahtarı `LAB_LIVE_RUNS_ENABLED` açık olmalıdır (ikisi de varsayılan olarak **kapalı**);
   - izole lab oturumu olmalıdır;
   - **disk şifreleme PASS** olmalıdır: BitLocker Protection On ve uygun şifreleme durumu; probe başlatma anında yapılır;
   - izolasyon attestasyonu geçerli olmalıdır: `routes_loopback_only=true`, `lab_addresses_on_adapters=0`, `forwarding_interfaces=0`;
   - kaynak ve izin testi attestasyonu geçerli olmalıdır: `source_separation=PASS`, `permissions=PASS`;
   - attestasyonlar 24 saatten uzun geçerli olamaz. Süresi dolmuş, bozuk veya 16 KiB'tan büyük dosya "yok" sayılır.
6. **RAM kapısı:** Mevcut `reserve()` (HOST/COMMIT reserve) çağrılır. Eşiklerde değişiklik yapılmadı.
7. **Token doğrulama:** Lab capture izni ve ham PCAP izni ayrı ayrı redeem edilir. İkisi de tek kullanımlık, süreli, arayüze bağlıdır ve sha256 ile doğrulanır.
8. **`CapturePipeline.attach` kapıları:**
   - ham izin;
   - arayüz eşleşmesi;
   - şifreleme (yeniden);
   - reparse point;
   - disk rezervi (kota + 2 GiB taban).

   Başarısız olursa capture slotu iade edilir ve oturum yazmadan kapatılır.

**Audit kapsamı.** Aşağıdaki olayların tümü yazılır. Audit içinde token **hiç** yer almaz (testle doğrulandı).

- izin verme ve reddi;
- iptal;
- başlatma ve reddi (gerekçeleriyle);
- durdurma;
- yayın;
- yayın reddi;
- motor kısmi hatası;
- finalize;
- kurtarma.

**Otomatik başlatma yok:**

- Sunucu açılırken yalnızca diskteki yarım oturum **okunur** (`recover`). Hiçbir süreç başlamaz.
- Motorlar "silahsız" kalır; kurtarılmış chunk'lar hiçbir zaman kendiliğinden analiz edilmez.
- Motorlar yalnızca admin başlatmasıyla silahlanır. Kuyruk boşalıp finalize edilince tekrar silahsız hale gelir.
- Şu durumlarda spool güvenli durdurulur: admin oturumunu kapattığında, spool izni iptal edildiğinde ve sunucu kapanırken. Kapanışta analiz yapılmaz, yalnızca mühürleme yapılır.

---

## 3. Tek dumpcap entegrasyonu

| Bileşen | Durum |
|---|---|
| Tek yakalama oturumu | `Capture.start(..., spool=writer)`. Test sahte `Popen` kullanır; `spawn.call_count == 1`. |
| PortScan RAM tüketicisi | Mevcut `FanoutReader` hattı. Davranışı değişmedi. |
| PCAP spool tüketicisi | Ayrı izinle bağlanan `ChunkWriter`. |
| Start/stop yaşam döngüsü | start → tick (mühürle, analiz et, yayınla) → tick (boşaldı, finalize, silahsız). |
| Açılışta kurtarma | `recover()`. Silahsız; `capture.spool_recovered_unarmed` audit'i yazılır. Admin `finalize` ile kapatır. |
| Kapanışta finalize | `LabServer.server_close` → `spool.shutdown()`. Durdurur ve mühürler, motor çalıştırmaz. |
| Motor kısmi hatası | Suricata sonucu yayınlanır. Zeek hatası manifestte `failed` olarak kalır ve `capture.spool_engine_partial` audit'i yazılır. Chunk `retained` içinde saklama süresi bitene kadar tutulur. |
| Disk, RAM ve saklama kapıları | Disk rezervi testi: 1 GiB boş alan → 409 `disk_reserve`, bayt yazılmaz, slot iade edilir. RAM: `reserve(96+512)`. Saklama: mevcut sweep. |
| Tick iş parçacığı | 5 saniyede bir çalışır. Hata yutulmaz, `/spool/health.tickError` alanında gösterilir. |

Gerçek dumpcap ile uçtan uca çalıştırma **yapılmadı**. Bu, ayrı açık izin gerektirir.

---

## 4. lab_live SOC yayın hazırlığı

Yol: chunk → `ids_engines.analyze_offline(origin="lab_live", classification="isolated_lab_capture", lab_live_decision=…)` → `profile/lab_live_runs/<run>` → `LocalSocStore.add_run(..., allow_lab_live=True)`.

| Gereksinim | Uygulama |
|---|---|
| Yalnızca yetkili lab kaynağı | Yayın kararı her analiz geçişinden önce yeniden değerlendirilir. Anahtar oturum sırasında kapatılırsa analiz durur (test edildi). |
| Fiziksel canlı kaynak reddi | `_analyze` içinde `origin != lab_live` reddedilir. SOC, `origin=live` manifestini her iki yoldan da reddeder. |
| Motor sürümü | Suricata `8.0.8` zorunludur. Zeek başarılı olduysa `9.0.2` zorunludur. Aksi halde `*_version_not_pinned`. |
| Kanıt bütünlüğü | Manifestteki `lab_live_publish.chunk_sha256` değeri, analiz edilen PCAP'in sha256'sına eşit olmalıdır (`evidence_hash_mismatch`). Ayrıca `decision.allowed=true` kaydı bulunmalıdır. |
| Köken rozetleri | SOC sinyal ve olaylarında `origin=lab_live` kullanılır; web rozeti "Sanal lab (izole)". Sentetik (`is_synthetic`) değildir. |
| Tekilleştirme ve korelasyon | Aynı koşu yeniden yüklenince `duplicate=true, added_events=0`. Pipeline ledger'ı da sha ile tekilleştirir. |
| Analist işlemleri | Mevcut olay iş akışı aynen geçerlidir: atama, not, kapatma. |
| Kapalı olayların korunması | Kapatılmış bir olay, yeni lab_live koşusu geldiğinde `closed` durumunu, `closure_reason` değerini ve `version` değerini korur (test edildi). |
| Açılışta yükleme | `lab_live_runs` dizini ayrıdır. Anahtar kapalıyken hepsi `lab_live_withheld` listesine alınır. Hatalı koşu açılışı kırmaz. |

**İki bağımsız anahtar** (`ids_engines.LAB_LIVE_PUBLISH_ENABLED`, `soc_engine.LAB_LIVE_RUNS_ENABLED`) varsayılan olarak `False`'tur. Regresyon testi bunu sabitler.

---

## 5. Disk şifreleme durumu

- Son gözlenen durum (Phase 4C blocker raporu): **Protection Off, anahtar koruyucu yok → BLOCKED**.
- Bu görevde `manage-bde` çalıştırılmadı.
  - Durum görünümleri yalnızca attestasyon dosyasını okur.
  - Gerçek probe yalnızca her iki anahtar açıkken başlatma anında ve her analiz geçişinde yapılır.
- Sonuç: Bugünkü yapılandırmada ham PCAP **yazılamaz**. Spool başlatma isteği, token harcamadan ve dizin oluşturmadan 409 ile reddedilir.

---

## 6. Testler

| Paket | Sonuç |
|---|---|
| `deploy/professional-live` tam pytest | **406 passed, 13 skipped** (`real_engines_not_requested`) |
| Yeni `test_capture_service.py` | 12/12. Kapsam: otomatik başlatma yok, varsayılan anahtarlar, şifreleme, izolasyon ve fiziksel adaptör kapıları, attestasyon süresi, tam yaşam döngüsü ve SOC yayını, replay ve harcanmış token, disk rezervi, motor kısmi hatası, ikinci anahtar, yeniden başlatmada silahsız kurtarma ve `discardUnanalysed`, kapanış, kapalı olay koruması, HTTP RBAC/CSRF/audit ve token sızmaması. |
| Yeni `test_phase4c_final_regression.py` | 2/2. 5B dedektör durumları ve SOC-03 sayı ayrımı. |
| 5A + 5B + live_ids | 50/50 |
| Vitest (sensors, detections, incidents, windows-live, i18n, lib) | **427/427** (27 dosya) |
| TypeScript `tsc --noEmit` | 0 hata |
| ESLint `src` | temiz |
| Ruff (yeni dosyalar) | temiz |

Mevcut testlerde yapılan güncellemeler (davranış değişikliği nedeniyle, gerekçeleriyle):

- `test_ids_engines.py`:
  - 4B'deki "spool rotası yok (404/405)" beklentisi, 4C sözleşmesiyle değiştirildi: bozuk gövde 422 alır, izin verilmez, başlatma olmaz.
  - Üretici durumu `not_started` yerine gerçek pipeline durumu olan `idle`.
- `test_capture_pipeline.py::test_zeek_completion_rehashes…`: **önceden var olan kararsız (flaky) test düzeltildi.**
  - Neden: sahte saat, testin başlangıç anına sabitlenmişti; dosya mtime'ı ise gerçek zamandan geliyordu.
  - Belirti: disk yavaşken (BitLocker şifrelemesi sürerken) test zaman zaman düşüyordu.
  - Düzeltme yalnızca testte yapıldı. Ardından test 6 kez art arda geçti.
- `build.py` `RUNTIME_MODULES` listesine `capture_service.py` eklendi. Paketleme testi bunu zorunlu kılıyor.
- Web `capture-spool.ts` içinde yalnızca eskimiş yorum güncellendi.

Hiçbir test gerçek WSL, Docker, Suricata, dumpcap veya manage-bde başlatmadı. Kök `conftest.py` bunu engeller; bir HTTP testi `manage-bde` denemesini bu sayede yakaladı ve kod düzeltildi.

**SOC-03 sayıları** (`docs/evidence/phase4c-final/soc03-current-vs-historical.json`):

| | Olay | Sinyal | Olay kaydı (incident) |
|---|---|---|---|
| Tarihsel kabul (paket ZIP, değiştirilmedi) | 861 | 8 | 8 |
| Güncel (5A + 5B dedektörleri, temiz profil) | 861 | 8 | **7** |

Sinyal toplamı aynı kaldı, ancak bileşimi değişti:

- 5A, yinelenen sinyalleri birleştirdi (8 → 7).
- 5B, yatay taramayı ekledi (7 → 8).
- Yatay tarama mevcut 10.30.0.66 olayına katıldığı için incident sayısı 7'de kaldı.

Kabul betiği eşik kullanır (`>= 6`), bu nedenle iki değer de geçer. Yeni paket kabulü 861/8/7 kaydetmelidir.

---

## 7. Gerçek lab kabulü için kalan izinler ve adımlar

Aşağıdakilerin her biri **kullanıcının ayrı ve açık izniyle** yapılmalıdır:

1. **BitLocker:**
   - şifreleme tamamlanmalı;
   - Protection On olmalı;
   - en az bir anahtar koruyucu eklenmeli.

   Bu adım kullanıcı tarafından yapılır; bu proje BitLocker ayarlarını değiştirmez.
2. **İzolasyon attestasyonu:**
   - loopback lab rotalarının yalnızca loopback olduğu ölçülmeli;
   - lab adreslerinin fiziksel adaptörlerde olmadığı ölçülmeli;
   - forwarding kapalı olmalı.

   Sonuç `lab-isolation-attestation.json` dosyasına yazılmalıdır (24 saat geçerli).
3. **Kaynak ayrımı ve izin testleri:** Gerçek ortamda koşulmalı ve sonuç `lab-source-tests-attestation.json` dosyasına yazılmalıdır.
4. **İki anahtarın açılması:** `LAB_LIVE_PUBLISH_ENABLED` ve `LAB_LIVE_RUNS_ENABLED`. Bu bir kod değişikliğidir; yalnızca kabul oturumu için yapılmalıdır.
5. **Admin işlemleri:**
   - lab capture izni ve ham PCAP izni verilmeli;
   - `/spool/start` ile **tek** dumpcap başlatılmalı (gerçek ham PCAP ilk kez burada yazılır);
   - loopback lab trafiği üretilmeli;
   - gerçek Suricata 8.0.8 ve Zeek 9.0.2 (WSL) motorları çalıştırılmalı.
6. Kabul kanıtı toplanmalı ve yeni paket kabulünde SOC-03 = 861/8/7 kaydedilmelidir.

---

## 8. Özet tablo

| Madde | Durum | Not |
|---|---|---|
| Admin spool API'si (izin, başlat, durdur, sağlık, finalize, iptal) | **PASS** | Sahte süreçle ve HTTP testiyle. |
| RBAC ve CSRF | **PASS** | Analist 403 alır ve audit'e yazılır. CSRF olmadan ya da yanlış CSRF ile 403. |
| Audit (token sızmaz) | **PASS** | |
| Süreli izin, tek kullanım, replay koruması | **PASS** | |
| Şifreleme kapısı (doğrulanmadan ham PCAP yazılmaz) | **PASS** | Kod ve test düzeyinde. |
| Fiziksel kaynak reddi | **PASS** | Üç katmanda. |
| Tek dumpcap + PortScan RAM + spool | **PASS** | Sahte `Popen` ile. |
| Açılışta silahsız kurtarma, kapanışta motorsuz finalize | **PASS** | |
| Motor kısmi hatası | **PASS** | Kayıtlı çıktı ve yapay Zeek hatasıyla. |
| Disk, RAM ve saklama kapıları | **PASS** | RAM eşikleri değişmedi. |
| lab_live SOC yayını (sürüm, hash, rozet, tekilleştirme, kapalı olay) | **PASS** | Yalnızca test anahtarlarıyla, veri içi senaryo. |
| Phase 5B regresyonu | **PASS** | ids_signature TR/EN, yatay PortScan, UDP/ICMP ve DDoS Shadow, Botnet blocked, PortScan live_candidate. |
| SOC-03 güncel ve tarihsel ayrımı | **PASS** | 861/8/7 ve 861/8/8. |
| Disk şifreleme (gerçek makine) | **BLOCKED** | Protection Off. Kullanıcı eylemi gerekir. |
| İzolasyon ve kaynak testi attestasyonları | **NOT VERIFIED** | Dosyalar yok. Gerçek ölçüm gerekir. |
| lab_live anahtarları | **BLOCKED** (bilinçli) | Varsayılan olarak kapalı. |
| Gerçek dumpcap ile uçtan uca canlı lab kabulü | **NOT VERIFIED** | Ayrı açık izin gerektirir. |
| Gerçek Suricata/Zeek lab_live koşusu | **NOT VERIFIED** | Motor çalıştırma yasaktı. |
| Web paneli üzerinden spool başlatma arayüzü | **NOT VERIFIED** | Bu fazda yalnızca API eklendi. Panel durumu okur ama başlatma düğmesi yoktur. |

**Sonuç.** Canlı lab kabulü için gereken kod altyapısı tamamlandı ve sahte süreçlerle doğrulandı. Aktif yakalama yalnızca şu koşullar sağlandığında başlar:

- BitLocker Protection On ve uygun şifreleme durumu;
- geçerli izolasyon ve kaynak testi attestasyonları;
- iki anahtarın açılması;
- kullanıcının ayrıca vereceği açık izin.
