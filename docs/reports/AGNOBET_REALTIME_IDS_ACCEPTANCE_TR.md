# AğNöbet — Gerçek Zamanlı IDS ve Canlı SOC Alarm Motoru: Kabul Raporu

Tarih: 2026-12-08 · Kapsam: v1.1 Windows SOC üzerine canlı IDS hattı · Paket: **yeni paket üretilmedi**, mevcut Windows ZIP'leri değiştirilmedi · Git: commit/push yapılmadı.

## 1. Özet

- Pasif yakalamadan başlayıp SOC'a kadar giden hat kuruldu: başlık özellikleri → TCP/UDP akış durumu → zaman pencereleri → dedektör → sinyal → alarm motoru → olay (incident) → SOC arayüzü.
- **Otomatik canlı alarm üretebilen tek dedektör `portscan_behavior` kuralıdır.** Kapısı `live_candidate`. Araştırma modelinden ayrıdır.
- Diğer bütün davranış kuralları `shadow_ready` kapısında kalıyor; alarm veya olay üretmiyorlar:
  - SSH/FTP kimlik doğrulama kötüye kullanımı
  - beaconing
  - DNS
  - dışa veri hacmi
  - tek kaynaklı flood
  - DDoS göreli pencere
- CTU-13 botnet modeli ile Suricata/Zeek canlı motorları `blocked` durumda.
- Hiçbir dedektör `live_verified` değil. Yetkili canlı yakalama, izole saldırı laboratuvarı ve bağımsız benign örnekler olmadan bu kapı açılamaz (bölüm 9).
- Yeni gerçek Wi-Fi yakalaması **başlatılmadı**. Fiziksel ağda saldırı veya flood trafiği **üretilmedi**. Önceki 15 dakikalık izin yeniden kullanılmadı.

## 2. Kod değişiklikleri

| Dosya | Durum | İçerik |
|---|---|---|
| `deploy/professional-live/live_ids.py` | yeni | Yalnız başlık okuyan davranış hattı ve 6 kural dedektörü. Ayrıca: 11 girdili yetenek/kapı matrisi (import anında tutarlılık denetimi), veri kalitesi bayrakları, durum bütçesi, halka tampon, iptal, HMAC maskeleme, replay yardımcıları. |
| `deploy/professional-live/live_alerts.py` | yeni | `AlertEngine`: kapı denetimi, kanıt parmak izi tekrarı, dedup/cooldown, oran sınırı, yaşam döngüsü (new → acknowledged / false_positive / closed), sürüm çakışması, atomik kalıcılık ve geri alma, Shadow halkası. |
| `deploy/professional-live/soc_engine.py` | yamalı | `live` ve `offline_replay` kökenleri, `ingest_live_alert` (orta ve üstü alarm → olay), canlı kanıt zinciri, dinamik sinyal/olay/koşu kalıcılığı, laboratuvar sayaçlarından ayrım. |
| `deploy/professional-live/capture.py` | yamalı | Canlı yakalama her paketi `LiveIdsPipeline(source="live")` hattına verir. Hata sayacı tutar, durum çıktısında `liveIds` alanı vardır. |
| `deploy/professional-live/server.py` | yamalı | `/windows/ids` uç noktaları (aşağıda), replay maske anahtarı, kapanışta iptal. |
| `deploy/professional-live/ids_testkit.py` | yeni | Deterministik paket ve PCAP üreticisi. Yalnız bayt yazar, ağa paket göndermez. |
| `deploy/professional-live/test_live_ids.py` | yeni | 18 test (bölüm 7). |
| `deploy/professional-live/evaluate_live_ids.py` | yeni | Etiketli yerel külliyat üzerinde offline değerlendirme CLI'ı. |
| `docs/evidence/realtime-ids/offline-evaluation.json` | yeni | Değerlendirme kanıtı (offline_replay / lab_simulation). |
| `apps/web/src/lib/live-ids.ts` | yeni | Doğrulayıcı ayrıştırıcılar ve istekler. Sentetik, Shadow, kapısı uygun olmayan ve `live_verified` ile kapısı çelişen alarmları reddeder. |
| `apps/web/src/components/windows-live/live-alerts.tsx` | yeni | Mevcut `/live` sayfasındaki alarm akışı. Yeni dashboard eklenmedi; mevcut `MetricCard`, `Chip`, `SeverityMarker`, `Notice` ve `Button` bileşenleri kullanıldı. |
| `apps/web/src/components/windows-live/live-alerts.test.tsx` | yeni | 10 Vitest testi. |
| `apps/web/src/app/live/page.tsx` | yamalı | `LiveAlerts` bileşeni sayfaya eklendi. |
| `apps/web/src/lib/detections.ts`, `incidents.ts` | yamalı | `SIGNAL_ORIGINS` listesine `live` ve `offline_replay` eklendi. Eski API yanıtlarında bu sayaçlar yoksa 0 sayılır (geriye uyumlu). |
| `apps/web/src/i18n/dictionaries/{detect,incident,intel}-{en,tr}.ts` | yamalı | Yeni köken etiketleri. |

Mevcut modeller, eşikler, kabul kanıtları ve Windows ZIP'leri değiştirilmedi. DDoS ayarları korundu: eşik 3,1596, en az 12 baseline penceresi, `INSUFFICIENT_BASELINE`, kirlenme koruması.

### API

- `GET /api/v1/windows/ids`: kapı matrisi, motor sayaçları (canlı ve replay ayrı), Shadow gözlemleri, politika, canlı hat durumu, son replay, Suricata/Zeek durumu.
- `GET /api/v1/windows/ids/alerts?source=live|offline_replay&status=…&limit=…`
- `GET /api/v1/windows/ids/alerts/{id}`
- `POST /api/v1/windows/ids/alerts/{id}/status`:
  - gövde: `{status, expected_version, reason?}`
  - yetki: analist veya yönetici
  - CSRF, Origin ve Host denetlenir
  - denetim kaydı: `alert.status`
- `POST /api/v1/windows/ids/replay`:
  - gövde: `{case: portscan|dos|ddos}`
  - yalnız yönetici
  - SHA-256 katalogla doğrulanır; 4 MiB ve 50.000 paket sınırı vardır
  - denetim kaydı: `ids.replay`

## 3. Hat tasarımı ve güvenlik özellikleri

| Gereksinim | Uygulama |
|---|---|
| Sınırlı bellek | Tüm dedektörler için ortak 120.000 öğelik durum bütçesi (`reserve`/`release`). Ek sınırlar: 65.536 kurulu oturum (LRU), 4.096 beacon anahtarı, 2.048 paketlik halka tampon, alarm başına 8 kanıt örneği. |
| Kapasite kaybı | Bütçe dolunca `capacityEvents` artar. O penceredeki sinyal `capacity_exceeded` bayrağıyla `degraded` olur ve motor çekimser kalır (`abstained`). |
| Eksik paket/başlık | 128 baytlık snaplen'de eksik taşıma başlığı oranı %20'yi aşarsa `incomplete_transport_headers` bayrağı konur. DNS'te kesik ad oranı %50'yi aşarsa pencere `degraded` olur. |
| Zaman damgası tutarlılığı | 1 sn'den büyük geri gidiş `timestamp_regression` sayılır ve pencere `degraded` olur. |
| Kaynak/hedef ilişkisi | Pencere başına kaynak→hedef→port anahtarları kullanılır. Kanıt örneklerinde uç noktalar HMAC ile maskelenir. |
| İptal / güvenli durma | `cancelled` olayı `observe` sırasında `InterruptedError` fırlatır. Sunucu kapanışı replay'i iptal eder. Yakalama bitişinde `finish()` çağrılır. |
| Tekrar önleme | Üç katman var: (1) kanıt parmak izi (`windowSha256`; replay kimliği hariç tutulur), (2) `dedupKey` ile 300 sn cooldown birleştirmesi, (3) yanlış pozitif olarak kapatılmış anahtarın cooldown içinde bastırılması. Oran sınırı: dedektör başına 10/dk, genel 30/dk. |
| Kaynak ayrımı | Motor yalnız `live` ve `offline_replay` kaynaklarını kabul eder; `lab_simulation` reddedilir (`rejected_source`). SOC deposu `live` dışındaki kaynaklardan olay açmaz; `offline_replay` olayı ayrı kökenle ve ayrı sayaçla tutulur. `is_synthetic` alarmlar arayüz ayrıştırıcısında reddedilir. |

### `live_alert` alanları

Alarm kaydındaki alanlar:

- `source`
- `detector` ve `detectorVersion`
- `gate` ve `liveVerified`
- `category` ve `attackType`
- `rule`
- `severity`
- `confidence`
- `firstSeen` ve `lastSeen`
- `window`
- maskelenmiş `sourceEndpoint` ve `destinationEndpoint`
- `destinationPort`
- `metrics`
- `conditions` (eşik / gözlenen / sağlandı)
- `reason` (en ve tr)
- `dataQuality`
- `evidence`: `windowSha256`, örnekler, girdi SHA-256 veya yakalama oturumu
- `evidenceRefs`
- `dedupKey`
- `occurrences`
- `status`
- `version`
- `history`
- `incidentId`
- `isSynthetic: false` ve `shadowMode: false`

## 4. Desteklenen canlı dedektörler ve kapı matrisi

| Dedektör | Kapı | Canlı alarm | Gerekçe / kalan koşul |
|---|---|---|---|
| `portscan_behavior` (dikey ve yatay TCP yoklama) | live_candidate | **Evet** (dar, deterministik kural) | 10 sn pencerede ≥20 farklı port veya ≥20 farklı host. Payload ile yanıtlanan pay ≤0,2 olmalı. ≥100 olursa `high`. Offline'da 3/3 bölüm bulundu, 35,1 saat gerçek negatifte 0 yanlış alarm. Canlı doğrulama yapılmadı. |
| `auth_abuse_rate` (SSH/FTP/Telnet/RDP) | shadow_ready | Hayır | Şifreli SSH'te parola hatası **uydurulmaz**; yalnız `connection_rate_only` ve "sonuç gözlenemez" gerekçesi verilir. FTP'de açık metin `530` yanıtı görünürse `ftp_login_failures_visible` üretilir. Yerelde bağımsız etiketli brute-force kaydı yok. |
| `beacon_periodicity` | shadow_ready | Hayır | Offline'da başarısız (bölüm 6). Botnet kimliği iddia edilmez. |
| `dns_anomaly` | shadow_ready | Hayır | Genel anomali olarak tutulur; tünel veya DGA atfı yapılmaz. |
| `outbound_volume` | shadow_ready | Hayır | Hacim anomalisidir; sızdırma hükmü değildir. |
| `single_source_flood` (DoS) | shadow_ready | Hayır | DDoS'tan ayrıdır. NAT belirsizliği bayrağı taşır. |
| `ddos_relative_window` | shadow_ready | Hayır | Bağımsız benign ve saldırı doğrulaması bekliyor. Eşik 3,1596 korundu. |
| `cicids2017_portscan_model` | research_only | Hayır | Aynı laboratuvar içinde değerlendirildi. |
| `ctu13_botnet_model` | blocked | Hayır | Ağlar arası testte başarısız oldu; bu başarısızlık gizlenmedi. |
| `suricata_live_engine`, `zeek_live_engine` | **BLOCKED** | Hayır | Şu engeller kaldırılmadı: gerçek hard byte/inode kotası, Guest kimliği, izolasyon, RAM bütçesi. |

## 5. Alarm ve olay zinciri

```
dumpcap (snaplen 128, yetkili oturum) → capture.observe → LiveIdsPipeline(source=live)
  → dedektör penceresi kapanır → emit(signal + kanıt + veri kalitesi)
  → AlertEngine.ingest:
       kaynak denetimi → parmak izi tekrarı → kapı (liveAlert değilse Shadow)
       → kalite (degraded ise çekimser) → dedup/cooldown → oran sınırı → alarm
  → on_alert = LocalSocStore.ingest_live_alert:
       sinyal (köken live) + olay (önem ≥ orta; aynı anchor/köken/kural varsa ekleme)
  → kanıt zinciri: live_capture → packet_header → live_signal → live_alert → incident
  → arayüz: /live alarm akışı → /incidents/{id} → analist kararı (expected_version ile)
```

Olay oluşturma başarısız olursa alarm yine kaydedilir ve `incidentError` alanı yazılır; SOC deposu geri alınır. Durum geçişlerinin kalıcı yazımı başarısız olursa geçiş geri alınır ve 503 döner.

### SOC arayüzü (`/live`)

- Canlı ve offline replay sekmeleri ayrı, açık alarm sayaçları ayrı.
- Alarm kartında şunlar var:
  - önem rozeti, kategori, dedektör ve sürüm
  - kapı rozeti ve kaynak rozeti
  - ilk ve son görülme, tekrar sayısı
  - maskeli kaynak → hedef
  - veri kalitesi ve snaplen
  - kanıt açılır alanı: koşullar, pencere parmak izi, maskeli başlık örnekleri
  - olay bağlantısı
  - inceleme, yanlış pozitif ve kapatma işlemleri (isteğe bağlı gerekçeyle)
- Kapı matrisinde her dedektörün kapısı ve "Alarm üretir" ya da "Yalnız Shadow" ayrımı görünür.
- "Shadow gözlemleri (alarm değil)" bölümü alarm listesinden ayrı tutulur.
- Alarm yoksa sahte kart gösterilmez; dürüst bir boş durum mesajı gösterilir.
- Tarayıcı bildirimi yalnız kullanıcı onay kutusunu işaretleyip izin verirse açılır, yalnız yeni canlı alarmlar için çalışır ve replay alarmları için bildirim gönderilmez.
- Yönetici offline replay düğmeleri sonucu "Canlı sayılmaz" diye etiketler.

## 6. Doğrulanan senaryolar ve offline metrikler

Kaynak: `docs/evidence/realtime-ids/offline-evaluation.json`. Tüm girdiler yerel kayıtlardır; yeni veri indirilmedi. 128 bayt snaplen ile canlı hattın aynısı kullanıldı. **Bu kanıt offline_replay ve lab_simulation kanıtıdır; canlı kabul değildir.**

| Kayıt | Tür | Paket | Saat | Hat hızı (paket/sn) | Sinyaller |
|---|---|---|---|---|---|
| CICIDS2017 PortScan kesiti | gerçek | 2.028 | 0,0004 | 22.288 | portscan 1 (dikey, TP) |
| CICIDS2017 DoS kesiti | gerçek | 335 | 0,0041 | 21.087 | yok |
| CICIDS2017 DDoS kesiti | gerçek | 17.033 | 0,0041 | 25.403 | single_source_flood 2 (Shadow) |
| AğNöbet laboratuvar senaryoları | sentetik | 35.551 | 0,45 | 19.025 | 5 pozitif kuralın hepsi bulundu, negatiflerde 0 |
| CSE-CIC-IDS2018 172.31.69.26 / .26a / .29 / .30 (Ares bot) | gerçek | 909.860 | 26,1 | 13.720–14.180 | beacon 522 (Shadow), auth 1 (Shadow) |
| CSE-CIC-IDS2018 172.31.69.10 (kurban olmayan host) | gerçek | 193.413 | 9,0 | 14.553 | beacon 108 (Shadow) |

Kapasite olayı, zaman geri gidişi ve bütçe aşımı hiçbir kayıtta görülmedi.

### Dedektör bazında metrikler (örneklem boyutuyla)

| Dedektör | Precision | Recall | FPR | Alarm/saat (gerçek negatif) | Örneklem |
|---|---|---|---|---|---|
| portscan_behavior | 1,00 (3/3) | 1,00 (3/3 bölüm) | 0,00 (0/7 negatif kayıt) | 0,00 (35,1 saat) | 3 tarama bölümü (1 gerçek, 2 sentetik) + 7 negatif kayıt |
| beacon_periodicity | 0,00 (0/630) | 0,00 (0/3 bot) | — | 17,9 sinyal/host-saat | 35,1 host-saat; 3 Ares botu |
| auth_abuse_rate | ölçülemedi | lab 1/1 | — | 0,028 | gerçek etiketli brute-force yok |
| dns_anomaly | ölçülemedi | lab 2/2 | — | 0,00 | yalnız sentetik pozitif |
| outbound_volume | ölçülemedi | lab 1/1 | — | 0,00 | yalnız sentetik pozitif |
| single_source_flood | — | — | — | 0,057 | 2 sinyal (DDoS kesitinde LOIC kaynağı) |

**Yorum ve sınırlar:**

- PortScan için yalnız 1 gerçek tarama bölümü var. 3/3 sonucu evrensel başarı iddiası değildir. Dar, deterministik kural olduğu için `live_candidate` kapısında sınırlı canlı alarma izin verildi; `live_verified` değildir.
- Beacon kuralı Ares C&C trafiğini yakalayamadı (botRecall 0). Benign periyodik hizmetlerde saatte yaklaşık 18 sinyal üretti. Bu yüzden Shadow'da kalıyor ve alarm üretmesi kesinlikle önerilmiyor.
- DoS ve DDoS kesitlerinde PortScan alarmı oluşmadı. DDoS kesitindeki flood sinyali Shadow'a düştü: alarm 0, olay 0.

### Zorunlu test senaryoları

| # | Senaryo | Sonuç | Dayanak |
|---|---|---|---|
| 1 | Benign trafikte gereksiz kritik alarm olmaması | PASS | Web oturumu testi; 35,1 saat gerçek negatifte 0 PortScan alarmı; `critical` hiç üretilmedi. |
| 2 | PortScan → sinyal ve alarm | PASS | Dikey tarama testi; CICIDS PortScan replay'i (HTTP); laboratuvar dikey ve yatay taramaları. |
| 3 | DDoS offline → Shadow, sıfır canlı alarm | PASS | DDoS replay: yalnız `shadow` kararı; canlı sayaç 0. |
| 4 | Botnet → canlı olay yok | PASS | CTU-13 `blocked`; beacon Shadow; 2018 bot kayıtlarında alarm ve olay 0. |
| 5 | Kural sinyali → kanıt zinciri | PASS | SOC olay kanıtı testi: zincir `pcap/live_capture → packet_header → live_signal → live_alert → incident`. |
| 6 | Alarm → SOC → olay → analist işlemi | PASS | HTTP testi (geçiş, sürüm çakışması, denetim kaydı) ve Vitest analist kararı testi. |
| 7 | Replay dedup | PASS | Aynı kaydın iki replay'i: ikincisi `duplicate_evidence`, yeni alarm yok. |
| 8 | Kapasite → kalite bayrağı ve çekimserlik | PASS | Kapasite testi: `capacity_exceeded` → `abstained`. Zaman geri gidişi ve eksik başlık da test edildi. |
| 9 | RBAC / CSRF / Origin / Host | PASS | `test_http_ids_routes_rbac_csrf_replay_and_dedup` ve mevcut SOC HTTP testi: viewer 403, analist replay 403, CSRF/Origin/Host reddi. |
| 10 | Worker kurtarma, güvenli kapanış, sıfır artık süreç | PASS | `test_worker_recovery.py`, `test_net_08_failure_cleans_process`, iptal testi. Test sonrası süreç listesinde AğNöbet sunucusu veya dumpcap kalmadı. |

## 7. Testler ve araçlar

| Kontrol | Sonuç |
|---|---|
| pytest (`deploy/professional-live`, tam paket) | **84/84 PASS** (önceki 66 + 18 yeni) |
| Vitest (tam paket) | **591/591 PASS** (36 dosya; önceki 581 + 10 yeni) |
| TypeScript `tsc --noEmit` | PASS |
| ESLint | PASS (0 hata) |
| Next.js üretim derlemesi (`npm run build`) | PASS |
| Yeni frontend testleri (`live-alerts.test.tsx`) | 10/10 PASS |

## 8. Performans ve güvenlik metrikleri

- **Hat hızı:** tek iş parçacığında Python ile 13.700–25.400 paket/sn (offline, 128 bayt snaplen). Canlı Wi-Fi'de bu oranın üstündeki tepe yükler kapasite bayrağıyla görünür olur; sessizce kaybolmaz.
- **Bellek sınırları:**
  - 120.000 durum öğesi
  - 65.536 oturum
  - 2.048 paket halka tampon
  - 500 alarm
  - 200 Shadow gözlemi
  - 4.096 parmak izi
  - Replay için 4 MiB / 50.000 paket
- **Gizlilik:**
  - Uç noktalar HMAC ile maskelenir (canlıda oturum anahtarı, replay'de profil anahtarı).
  - Payload saklanmaz; yalnız 128 bayt başlık okunur.
  - Parolalar yazdırılmadı ve saklanmadı.
- **Erişim:**
  - Alarm kararı yalnız analist ve yönetici; replay yalnız yönetici.
  - CSRF, Origin ve Host denetimi var; her işlem denetim kaydına yazılır.
- **Korunan üretim engelleri:** hard byte/inode kotası, Guest kimliği, izolasyon, AFET360 kaynakları ve RAM bütçesi. Hiçbiri atlanmadı. AFET360 süreçlerine dokunulmadı.

## 9. Shadow'da kalanlar ve canlı kabul için gerekenler

Shadow, research veya blocked durumda kalanlar:

- DDoS göreli pencere ve tek kaynaklı flood
- beaconing
- auth abuse
- DNS
- dışa veri hacmi
- CICIDS PortScan modeli
- CTU-13 botnet
- Suricata/Zeek

**Kullanıcıya önceden bildirilmeden hiçbiri alarm moduna alınmayacak.**

`live_verified` için gereken izin ve testler (henüz **yapılmadı**):

1. **Kullanıcının açık yazılı izniyle yeni canlı Wi-Fi yakalaması.** Önceki 15 dakikalık izin yeniden kullanılamaz.
2. **İzole saldırı laboratuvarı.** Ayrı ağ veya VLAN ile, yalnız kullanıcıya ait cihazlar arasında kontrollü nmap taraması, SSH/FTP deneme ve DDoS benzetimi. Fiziksel ağda saldırı trafiği üretmeden önce açık yetki gerekir.
3. **Bağımsız benign örneklem.** En az 300 canlı pencere (ve birden çok gün) ile gerçek yanlış alarm oranı ve alarm/saat ölçümü.
4. **DDoS için bağımsız benign ve saldırı doğrulaması.** Ardından bölüm 4'teki koşullarla Shadow'dan çıkış kararı; kullanıcı onayıyla.
5. **Suricata/Zeek.** Engeller (kota, Guest, izolasyon, RAM) giderilmeden açılmaz.

## 10. PASS / FAIL / BLOCKED / NOT RUN tablosu

| Madde | Durum |
|---|---|
| Yakalama denetimi ve yetenek matrisi | PASS |
| PortScan kural dedektörü (offline + lab) | PASS |
| Alarm/korelasyon motoru (dedup, cooldown, oran sınırı, yaşam döngüsü, kalıcılık) | PASS |
| API ve SOC arayüzü entegrasyonu | PASS |
| SSH/FTP, DNS, dışa veri, flood kuralları (lab) | PASS (yalnız Shadow) |
| Beacon kuralının 2018 botnet doğrulaması | **FAIL** (recall 0, yüksek benign periyodiklik) → Shadow |
| DDoS Shadow davranışı (offline'da sıfır canlı alarm) | PASS |
| CTU-13 botnet canlı kullanımı | BLOCKED |
| Suricata / Zeek canlı motorları | BLOCKED |
| Güvenlik testleri (RBAC/CSRF/Origin/Host) | PASS |
| Worker kurtarma / güvenli kapanış / artık süreç | PASS |
| Canlı Wi-Fi kabul testi | NOT RUN (kullanıcı izni gerekli) |
| İzole laboratuvarda gerçek saldırı testi | NOT RUN (kullanıcı izni ve laboratuvar gerekli) |
| `live_verified` kapısı | NOT RUN |
| Yeni FINAL paket | NOT RUN (bu aşamada yasak) |
