# AğNöbet — PortScan Son Kabul Hazırlığı ve Güncel Alarm Zinciri Doğrulaması

- **Tarih:** 2026-12-09
- **Tür:** Yalnız hazırlık ve kod doğrulaması.
  - **Gerçek tarama, yakalama veya ağ trafiği yok.** Bu görevde hiçbir soket açılmadı, dumpcap başlatılmadı ve tarayıcı kullanılmadı.
  - Tüm High değerlendirmesi hesaplama ve sahte saat, sahte soket ve sahte `select` ile yapılan deterministik testlerle yapıldı.
- **Dayanak:** `AGNOBET_PORTSCAN_LAB_FINAL_ACCEPTANCE_TR.md`. O raporun 6.3 numaralı bulgusu (`on_merge` / `refresh_live_alert`) ve 4 regresyon testi incelendi.

## Kısa cevaplar

| Soru | Cevap |
|---|---|
| 1. Son alarm/olay düzeltmeleri doğrulandı mı? | **Evet, kod ve testlerle.** İncelemede bir kenar durum daha bulundu ve düzeltildi: birleştirme, analistin kapattığı olayı değiştiriyordu (bölüm 1.3). Canlı lab koşusuyla henüz doğrulanmadı. |
| 2. High mevcut sınırlarla mümkün mü? | **Evet, hesaplama ve deterministik modelde.** 100 kapalı port 20 deneme/sn hızla ~5 sn sürüyor ve tek pencereye sığıyor. Paket hızı en kötü varsayımda 80/sn, beklenen 40/sn. Sınırlar değişmedi. Gerçek ortamda doğrulanmadı. |
| 3. Hangi mekanizma? | `virtual_lab.paced_connect_probe`: zamanlanmış, paralel, eşzamanlılığı sınırlı TCP connect (bölüm 2.3) |
| 4. Tekrar testi için gereken izinler | Bölüm 4 |
| 5. Kabul edilmemiş özellikler | Bölüm 5 |

---

## 1. Alarm → sinyal → olay → kanıt doğrulaması

### 1.1 Zincir (kod incelemesi)

| Halka | Uygulayan | Bağlantı |
|---|---|---|
| Sinyal → uyarı | `live_alerts.AlertEngine.ingest` | `dedupKey` = dedektör \| kural \| maskeli kaynak \| maskeli hedef \| port. Aynı anahtar ve aynı kaynak türü 300 sn soğuma içinde gelirse `_merge` çalışır; aksi halde yeni uyarı açılır. |
| Uyarı → SOC sinyali (oluşturma) | `on_alert` → `LocalSocStore.ingest_live_alert` | Sinyal kimliği uyarı kimliğinden türetiliyor (`_det_uuid("live-signal:<alertId>")`). Her uyarı için tek sinyal var; tekrarlar uyarının `occurrences` alanında tutuluyor. |
| Uyarı → SOC sinyali (birleştirme) | **`on_merge` → `LocalSocStore.refresh_live_alert`** | Aynı kimlikle sinyal yeniden kuruluyor: pencere, önem, metrikler ve kanıt satırları. İnceleme durumu ve ilk tespit zamanı korunuyor. |
| Sinyal → olay | `ingest_live_alert` / `_refresh_live_member` | medium ve üstü uyarı olay açar. Aynı köken, aynı maskeli kaynak ve açık durumdaki olaya eklenir. |
| Olay → kanıt | `incident_evidence` | Lab zinciri: `virtual_lab_capture → packet_header → lab_live_signal → lab_live_alert → incident` |

### 1.2 Doğrulanan davranışlar (testler)

**Regresyon testleri** (`test_live_alert_merge_incident.py`, 4 test):

| Davranış | Doğrulama |
|---|---|
| Birleştirmede olay güncelleniyor | Son görülme = uyarının `lastSeen` değeri; ilk görülme korunuyor. Önem medium → high. Üye kaydı ve metrikler (120 port) güncelleniyor. Kanıt satırları yalnız güncel pencereden. Zaman çizelgesinde tek `merged` kaydı. Yeniden başlatmadan sonra kalıcı. |
| Daha zayıf sonraki pencere | Önem düşmüyor, yalnız son görülme uzuyor |
| Yazma hatası | Sinyal ve olay eski haline dönüyor; uyarıya `incidentError` yazılıyor |
| Geçersiz giriş | Desteklenmeyen kaynak reddediliyor; alınmamış uyarı için işlem yok |

**Yeni sözleşme testleri** (`test_portscan_readiness_contract.py`, 5 test):

| Gereksinim | Doğrulama |
|---|---|
| Zincir bağlantıları | Uyarının `incidentId` alanı, sinyalin `alert_id` alanı ve köken (`lab_live`) birbiriyle eşleşiyor. Sinyalin pencere aralığı = uyarının ilk/son görülmesi. Kanıt satırı sayısı = uyarı örneği sayısı = 8. Kanıt zinciri lab zinciri. |
| Analist müdahalesi korunuyor | Atama, `investigating` durumu, el ile önem (`low`) ve not birleştirmeden sonra yerinde. Hesaplanan önem `high` olarak güncelleniyor, ama gösterilen önem analistin `low` değeri kalıyor. Zaman çizelgesine yalnız ekleme yapılıyor. Birleştirme olay sürümünü artırmadığı için analistin elindeki sürümle sonraki işlem çakışmıyor. |
| Tekrarlar yeni olay açmıyor | Aynı kanıt (`duplicate_evidence`), iki birleştirme (tekrar 3) ve soğuma sonrası aynı aktörden gelen yeni uyarı sonunda yine tek olay var (`signal_count` 2) |
| Kapalı olay değişmiyor | **Yeni düzeltme, bölüm 1.3** |
| `lab_live` / `live` ayrımı | Aynı maskeli uçlar ve aynı zaman olsa bile iki ayrı olay açılıyor. Lab birleştirmesi canlı olayı değiştirmiyor. Uyarı ve olay sayaçları kökene göre ayrı: `lab_live` 1, `live` 1. |

### 1.3 Yeni bulgu ve düzeltme: kapalı olay birleştirmeyle değişiyordu

**Sorun:**

- `refresh_live_alert`, sinyali içeren olayı durumuna bakmadan güncelliyordu.
- Analist bir olayı `resolved` ya da `closed` yaptıktan sonra uyarı açık kalabilir. Uyarı ile olay durumları ayrı.
- Bu durumda sonraki birleştirme şunları değiştiriyordu:
  - olayın kanıt satırları (sinyal yerinde değişiyor),
  - gözlem aralığı,
  - hesaplanan önem,
  - zaman çizelgesi.
- Sonuç: analistin karar verdiği kayıt sessizce değişiyordu.

**Düzeltme** (`soc_engine.py`):

- İçeren olay açık durumda değilse (`new`, `triaged` ya da `investigating` dışındaysa) sinyale ve olaya dokunulmuyor.
- Sonraki etkinlik yalnız uyarıda görünüyor (`occurrences`, `lastSeen`).
- Test, olayın ve sinyalin JSON'unun birleştirmeden önce ve sonra bayt bayt aynı olduğunu doğruluyor.

**Not:** Kapalı bir olaydan sonraki etkinlik bu yüzden SOC olay ekranında görünmez. Bölüm 5'te kabul edilmemiş davranış olarak listelendi.

## 2. High PortScan yöntemi

### 2.1 Koşul (kod)

`live_ids.PortScan`:

- 10 sn'lik ardışık pencereler (paket zamanının 10'a bölümü) ve 5 sn grace süresi.
- Pencere, bitişinden en az 5 sn sonra gelen ilk paketle kapanıyor.
- Sinyal koşulları:
  - aynı kaynaktan aynı hedefe ≥20 farklı port yoklaması (SYN, ACK/RST yok),
  - veri taşıyan oran ≤0,2.
- **High** için aynı pencerede **≥100 farklı port** gerekiyor.

### 2.2 Neden şimdiye kadar olmadı (hesap ve ölçüm)

| Yöntem | Hesap | Sonuç |
|---|---|---|
| Seri `tcp_connect_probe`, kapalı port | Kapalı portta her deneme `CONNECT_WAIT` = 0,2 sn bekliyor → ~5 port/sn → 100 port ≈ 20 sn | Bir pencereye en çok **50 port**; high olmaz. Deterministik testle doğrulandı. |
| Seri, açık dinleyiciler (12-09 koşusu) | Açık bağlantı başına ~7 paket. 100 port ≤10 sn için ortalama ≥70 paket/sn, tepeler 100'e yakın. | Koşuda 60 portta durdu, ortalama ~78 paket/sn; high doğrulanmadı |

### 2.3 Önerilen mekanizma: `virtual_lab.paced_connect_probe` (yeni)

Mevcut `tcp_connect_probe` değiştirilmedi. Yeni işlev aynı sınırları uyguluyor.

**Nasıl çalışıyor:**

- Denemeler sabit bir takvimle başlıyor: her 1/hız saniyede bir. **Asla daha hızlı değil**; bir gecikmeden sonra kaybı telafi etmek için art arda deneme de yapılmıyor.
- Her soket cevap gelince ya da en geç 0,2 sn sonra kapanıyor.
- Aynı anda açık soket sayısı en çok `MAX_IN_FLIGHT = 8`.
- Bu sayede kapalı port beklemesi sırayı tıkamıyor.

**Sınırlar (hepsi kodda zorunlu; aşılırsa `LabSafetyError` ve hiçbir soket açılmıyor):**

| Sınır | Değer |
|---|---|
| Hedef | Yalnız `127.77.0.20`; soketler yalnız `127.77.0.10` adresine bağlanıyor |
| Port | ≤100 |
| Hız | ≤25 deneme/sn (deneme başına ≤4 paket → ≤100 paket/sn) |
| Süre | ≤60 sn |
| Eşzamanlılık | 1–8 soket |
| Bekleme | ≤0,2 sn |

**Önerilen High ayarı:** 22001–22100 (100 kapalı port, dinleyici yok), **20 deneme/sn**.

| Ölçüt | Değer |
|---|---|
| Süre | 100 deneme ≈ 4,95 sn; pencere başı + 0,3 sn ile başlarsa ~5,3 sn'de bitiyor (10 sn pencerede 4,7 sn pay) |
| Paket hızı (en kötü) | 4 paket/deneme (SYN, RST ve 0,2 sn içinde bir SYN yeniden iletimi) → **80 paket/sn** |
| Paket hızı (beklenen) | 2 paket/deneme → **40 paket/sn**. İki gerçek lab koşusunda kapalı port başına ~2,0–2,2 paket ölçüldü. |
| Eşzamanlı soket | 20 × 0,2 = 4 (+1) |
| Toplam test | Pencere kapanış bağlantısıyla ≈16 sn (≤60 sn) |

### 2.4 Deterministik değerlendirme

`test_virtual_lab_paced_probe.py`, 9 test. Gerçek soket yok.

| Test | Sonuç |
|---|---|
| Sınır dışı her istek reddediliyor: lab dışı veya tarayıcı adresi hedefi, 101 port, 26/sn, 61 sn, 0 veya 9 soket, 0,3 sn bekleme | Reddedildi; soket fabrikası hiç çağrılmadı |
| 100 port, 20/sn | Denemeler arası ≥0,05 sn; herhangi 1 sn içinde ≤20 deneme; son deneme <5 sn; eşzamanlı ≤5; tüm soketler kapandı |
| Eşzamanlılık sınırı devreye girince | Telafi patlaması yok; aralık ≥1/25 sn; en kötü paket hızı ≤100/sn |
| `max_seconds` | 1 sn'de duruyor, kalan soketler kapanıyor |
| Hemen gelen cevaplar (açık veya reddedildi) | Beklemeden sınıflanıyor; açık portlar doğru |
| **Takvimden üretilen paketler → gerçek `LiveIdsPipeline(lab_live)`** (beklenen ve en kötü paket modeli) | **Tek high sinyali**: `distinctProbedPorts = 100`, 10 sn pencere. Pencere canlı kapanıyor (bitiş + grace sonrası paketle, `finish()` olmadan). Kanıt örnekleri kendi penceresinde. 1 sn içinde ≤40 / ≤80 paket. |
| Seri takvim (0,2 sn aralık) → aynı pipeline | Yalnız medium, pencere başına en çok 50 port |

**Sınırlama:** Model, Windows loopback'in kapalı porta davranışını (SYN → RST, 0,2 sn içinde en çok bir yeniden iletim) varsayıyor. Bu varsayım iki gerçek koşunun paket sayılarıyla tutarlı, ama paralel yoklama gerçek ortamda henüz çalıştırılmadı.

### 2.5 Hazırlanan koşu sürücüsü (çalıştırılmadı)

`docs/evidence/portscan-lab-final/run_lab_final.py`:

- **High senaryosu:** `paced_connect_probe(TARGET, 22001–22100, per_second=20, max_seconds=9)`; dinleyici açılmıyor.
- **Paket hızı ölçümü:** Saniyelik paket hızı izleyicisi tepe değeri kaydetmeye devam ediyor.
- **Sonuç dosyası:** Bir önceki koşudaki dosya kaybına yol açan olay filtresi düzeltildi; sürücü artık yalnız `origin == "lab_live"` olayları topluyor.
- Diğer senaryolar ve ön kontroller değişmedi: her oturumdan önce izolasyon, dumpcap yalnız loopback, 3 güvenlik reddi.

## 3. Testler ve koruma

| Test | Sonuç |
|---|---|
| Hedefli Python (9 dosya): birleştirme regresyonu, hazırlık sözleşmesi, zamanlanmış yoklama, sanal lab, live IDS, SOC motoru ve API, kaynak sözleşmesi, ölçüm, hazırlık/RAM | **84 passed** |
| Tam backend pytest | **177 passed** (önceki 163 + 5 sözleşme + 9 yoklama). İlk koşuda 1 test başarısız oldu; art arda 3 tekrar koşuda 177/177 geçti. Başarısız test kaydedilemedi. Olası neden: o anda boş RAM 2.006 MiB idi ve gerçek paket replay testi Model Lab bellek kapısına (2.304 MiB) takılmış olabilir. Doğrulanmadı. |
| İlgili Vitest (windows-live, olaylar, tespitler, orbital) | **116 passed** (8 dosya). Frontend değiştirilmedi. |
| Veri kaynağı ayrımı | PASS (sözleşme testi + mevcut `test_virtual_lab` lab/live testleri) |
| Güvenli kapanış | dumpcap 0; 47631, 47632 ve `127.77.*` dinleyicisi 0. Bu görevde süreç başlatılmadı. |
| RAM ve kaynak bütçesi | Şu an boş RAM **2.006 MiB**, boş commit 2.079 MiB. **Lab kapısı şu an geçmez** (≥2.144 MiB gerekli). Kapı değiştirilmedi. Gerçek koşudan önce yeniden ölçülmeli. |
| `graphify update .` | güncellendi |

**Değişen dosyalar:**

| Dosya | Değişiklik |
|---|---|
| `deploy/professional-live/soc_engine.py` | Kapalı olay koruması (bölüm 1.3) |
| `deploy/professional-live/virtual_lab.py` | Yeni `paced_connect_probe` ve `_lab_socket`; `MAX_IN_FLIGHT = 8`. Mevcut sınır sabitleri ve `tcp_connect_probe` aynı. |
| `deploy/professional-live/test_portscan_readiness_contract.py` | Yeni |
| `deploy/professional-live/test_virtual_lab_paced_probe.py` | Yeni |
| `docs/evidence/portscan-lab-final/run_lab_final.py` | High senaryosu |

**Kapsam:** Frontend, modeller ve ZIP'ler değişmedi; önceki testler değişmedi. Commit/push yapılmadı. AFET360, Docker, WSL ve kafe ağına dokunulmadı.

## 4. Gerçek lab tekrar testi için gereken açık izinler

Aşağıdakiler kullanıcıdan **ayrıca ve açıkça** onaylanmalı. Bu rapor onay yerine geçmez.

1. **Aktif trafik:** `127.77.0.10 → 127.77.0.20` arasında TCP connect.
   - High: 22001–22100, 20 deneme/sn, paralel (≤8 soket), ~5 sn.
   - Medium: 60 kapalı port, seri.
   - 3 negatif kontrol: tek bağlantı, 5 yavaş port, 10 tekrarlı servis bağlantısı.
2. **Yakalama:** Yalnız Npcap Loopback, en çok 5 oturum, AğNöbet `virtual_lab_portscan` izniyle (30 dk / 6 oturum / 90 sn / 20.000 paket, ham PCAP yok).
3. **Sınırlar:** ≤100 port, ≤100 paket/sn, pozitif test başına ≤60 sn. Önceki koşudaki 95 paket/sn kesme kuralı paralel yoklamada **parça arası kontrol olarak yok**: hız takvimle sınırlanıyor ve tepe değer kayıt için ölçülüyor. Ek bir kesme istenirse belirtilmeli.
4. **Kaynak:**
   - Koşu başında boş RAM ≥2.144 MiB (kapı) ve tercihen ≥3 GiB olmalı.
   - Şu an 2.006 MiB; başka uygulamaların kullanıcı tarafından kapatılması gerekebilir. Ben hiçbir süreci kapatmam.
5. **Arayüz turu:** Arayüz doğrulaması için koşu profilinin yakalamasız bir API ile yeniden yüklenmesi. Bunun için yerel test parolası ve internetsiz derleme gerekiyor.
6. **Yasak kalanlar:** Fiziksel Wi-Fi yakalaması, kafe ağı, internet, DDoS/flood, eşik veya sınır değişikliği.

## 5. Kabul edilmemiş özellikler

| Özellik | Durum |
|---|---|
| High PortScan canlı alarmı (gerçek paket) | **NOT VERIFIED.** Yalnız model ve deterministik test PASS. |
| Paralel yoklamanın gerçek Windows loopback'te paket/sn davranışı | NOT VERIFIED (model varsayımı: ≤4 paket/deneme) |
| Birleştirme düzeltmesinin (`on_merge`) canlı lab koşusunda gözlenmesi | NOT VERIFIED (yalnız birim/entegrasyon testi) |
| Kapalı olaydan sonra gelen etkinliğin SOC olay ekranında görünmesi | Tasarım gereği yok; yalnız uyarıda görünüyor. Yeniden açma veya yeni olay politikası ürün kararı. |
| `horizontal_tcp_sweep` (çok hedefli tarama) canlı | Lab tek hedefli; doğrulanmadı |
| Fiziksel Wi-Fi'de PortScan (`live_verified`) | Kapsam dışı; `liveVerified: false` |
| Gerçek DDoS tespiti | Shadow modu yalnız araştırma (`lab_research_shadow`); alarm ve olay üretmez |
| Bağımsız yanlış pozitif oranı (FPR) | 3 küçük negatif kontrol; FPR çalışması değil |

## 6. PASS / FAIL / BLOCKED tablosu

| # | Madde | Durum |
|---|---|---|
| 1 | Alarm → sinyal → olay → kanıt bağlantıları | PASS |
| 2 | Birleştirme sonrası `lastSeen`, önem, metrik, kanıt, zaman çizelgesi | PASS |
| 3 | Analist müdahalelerinin korunması | PASS |
| 4 | Tekrarların yeni olay açmaması | PASS |
| 5 | Kapalı olayın birleştirmeyle değişmemesi | İncelemede FAIL → **düzeltildi**, PASS |
| 6 | Yazma hatasında atomik geri alma | PASS |
| 7 | `lab_live` / `live` ayrımı | PASS |
| 8 | High'ın mevcut sınırlarla karşılanabilirliği (hesap + deterministik) | PASS |
| 9 | High için test mekanizması (`paced_connect_probe`) ve sınır testleri | PASS |
| 10 | Güvenlik sınırlarının değişmemesi | PASS |
| 11 | Tam backend paketi | PASS (177/177; ilk koşuda 1 kararsız hata, nedeni doğrulanmadı) |
| 12 | İlgili frontend testleri | PASS (116) |
| 13 | Güvenli kapanış durumu | PASS |
| 14 | Şu anki RAM ile lab koşusu | **BLOCKED** (2.006 MiB < 2.144 MiB kapısı) |
| 15 | Gerçek High lab alarmı | **NOT VERIFIED** (ayrı izin gerekli; bu görevde tarama yok) |
