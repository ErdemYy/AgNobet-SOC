# AğNöbet — İzinli 30 Dakikalık Gerçek Wi-Fi Benign Doğrulama Raporu

Tarih: 2026-12-08 · Tür: pasif benign Wi-Fi ölçümü (tek oturum) · Koşul: `mixed` (karışık normal kullanım)

**Sonuç özeti:**

- Ölçüm, izin kapsamında tek oturum olarak tamamlandı.
- DDoS baseline hazırlandı ve **348 pencere değerlendirildi** (≥300 hedefi ham sayıda karşılandı).
- Pencereler arası bağımlılık yüksek çıktı (ρ = 0,70). Düzeltme sonrası etkin örneklem **61 pencere** (<300).
- **4 araştırma adayı** (eşik üstü Shadow skoru) gözlendi. Alarm 0, olay 0.
- Saatte <0,5 yanlış alarm ölçütü **desteklenmiyor**.
- Hiçbir dedektör `live_verified` durumuna geçmedi; kapılar değişmedi.

> **Sınırlılık:** Trafik bağımsız biçimde etiketlenmedi. Kullanıcının olağan kullanımı benign **varsayıldı**. Bu yüzden "yanlış alarm" sayıları, bu varsayım altında eşik üstü sinyal veya aday sayısıdır.

## 1. İzin kapsamı ve kullanım durumu

| Kalem | Değer |
|---|---|
| İzin | Kullanıcının bu görev için verdiği tek seferlik, sınırlı pasif ölçüm izni. Önceki izinlerin devamı değil. |
| Kayıt yolu | AğNöbet `ConsentStore` (izin), `Capture.start(consent=…)` (yakalama), `ValidationStore` (rapor). İzin sistemini atlayan ayrı bir yakalama yolu kullanılmadı. HTTP dinleyicisi sunulmadı; aynı `LabServer` nesnesi süreç içinden çalıştırıldı. |
| İzin kimliği | `c8f2a577-e9f9-4f98-8588-391a0ebf2dac` |
| Amaç / koşul | `benign_measurement` / `mixed` |
| Süre / kullanım | `durationMinutes: 30` (izin verilen süre 1800 sn) / `maxSessions: 1` |
| `noRawPcap` | `true` |
| İzin anahtarı | Yalnız bellekte tutuldu. Konsola, loga ve rapora yazılmadı; diskte yalnız SHA-256 özeti var (`tokenSha256`). Dosyada düz `token` alanı yok (doğrulandı). |
| Kullanım sonucu | `sessionsUsed: 1/1`, durum `exhausted`. İzin yeniden kullanılamaz. |
| Denetim kaydı | `capture.consent` → `capture.start` (izin kimliği ve verilen süre 1800 ile) → `capture.session_end` (sebep, paket sayısı, rapor kimliği). Üçü de `success`. |
| İlk deneme | Ölçüm betiğinin ilk çalıştırması, izin kaydı oluşturulmadan ve yakalama başlamadan Python modül yolu hatasıyla durdu (`ModuleNotFoundError`). Çalışma klasörü oluşmadı, izin harcanmadı. Gerçek oturum yalnızca bir kez başlatıldı. |

## 2. Adaptör doğrulaması

| Kontrol | Sonuç |
|---|---|
| `Get-NetAdapter -Physical` | Tek Realtek 8852BE: "Realtek 8852BE Wireless LAN WiFi 6 PCI-E NIC". GUID `{…}`, durum Up, 802.11. Diğer fiziksel adaptör (Ethernet) bağlı değil. |
| AğNöbet `discover()` (`tshark -D`, `dumpcap -L`) | **1** hazır adaptör (EN10MB): aynı GUID ve açıklama. Birden fazla eşleşme ya da belirsizlik yok. |
| Npcap / Wireshark | `npcap` Running; `dumpcap.exe` ve `tshark.exe` mevcut. |
| Oturum içi izleme | Adaptör durumu, açıklaması ve tercih edilen adres kümesi her 30 sn'de karşılaştırıldı. Değişiklik olmadı. Adresler yalnız bellekte tutuldu. |

## 3. Zaman ve süre

| Kalem | Değer |
|---|---|
| Başlangıç (UTC) | 2026-12-08T10:45:41Z (yerel 13:45:41) |
| İlk paket | 10:45:44,34Z |
| Son paket | 11:15:44,02Z |
| **Gerçek ölçüm süresi (paket zaman aralığı)** | **1799,68 sn** |
| Yakalama nesnesi ömrü (`dumpcap` başlatma ve kapanış dahil) | 1800,16 sn |
| Bitiş (oturum kaydı) | 11:15:44Z |
| Durma sebebi | `hard_limit_1799s`: izleyicinin 1799 sn koruması, `dumpcap`'in kendi `-a duration:1800` sınırıyla aynı anda devreye girdi. Paket gözlemi 1800 sn'yi aşmadı. |
| İzleyici süreç toplam süresi | 1807,8 sn (kapanış, rapor yazımı ve doğrulamalar dahil; yakalama değil) |

## 4. İşlenen veri

| Ölçüm | Değer |
|---|---|
| İşlenen paket | 305.069 (TCP 291.150, UDP 13.919; IP dışı 0) |
| Toplam tel baytı | 287.790.891 |
| Tam akış / özellik vektörü | 1.354 (çekimser akış 1.725; `strict_complete_flows_only` politikası) |
| Eksik taşıma başlığı | 0 |
| Zaman damgası geri gidişi | 0 |
| IDS hattı hatası | 0 |

## 5. DDoS Shadow Mode sonucu

| Kalem | Değer |
|---|---|
| Mod / doğrulama durumu | Shadow, `research_shadow_only` (açık kaldı) |
| Eşik | **3,1596** (değişmedi) |
| Baseline | 1 hedef; **hazır** (`ready: 1/1`) |
| Isınma pencereleri | **12** (değerlendirmeden ayrı tutuldu; ledger'da da ayrı) |
| **Değerlendirilen 5 sn hedef penceresi** | **348** |
| Eşik üstü araştırma adayı | **4** (en yüksek skor 3,8624) |
| `alertsGenerated` / `incidentsGenerated` | **0 / 0** |
| Durum | `SHADOW_CANDIDATE_OBSERVED`. Benign varsayımı altında bu 4 aday yanlış alarm adayıdır. Alarm veya olay üretilmedi. |

## 6. Yanlış alarm ve aday ölçümleri

Kaynak: adres içermeyen benign ledger.

| Dedektör | Pencere | Değerlendirilen | Lag-1 ρ | Etkin (`n_eff`) | Sinyal/aday | Gözlenen oran | Oran %95 GA (`n_eff` ile) | Saatlik | Saatlik %95 GA |
|---|---|---|---|---|---|---|---|---|---|
| ddos_relative_window | 5 sn | 348 | 0,698 | 61 | 4 | 1,15% | 0,04% – 8,80% | 8,28 | 2,25 – 21,19 |
| portscan_behavior | 10 sn | 181 | 0,447 | 69 | 0 | 0 | 0 – 5,21% | 0 | 0 – 7,34 |
| single_source_flood | 10 sn | 181 | 0,447 | 69 | 0 | 0 | 0 – 5,21% | 0 | 0 – 7,34 |
| beacon_periodicity | 60 sn | 31 | 0,047 | 28 | 2 pencere | 6,45% | 0,88% – 23,5% | 3,87 | 0,47 – 13,98 |
| auth_abuse_rate | 60 sn | 31 | 0,047 | 28 | 0 | 0 | 0 – 12,3% | 0 | 0 – 7,14 |
| dns_anomaly | 60 sn | 31 | 0,047 | 28 | 0 | 0 | 0 – 12,3% | 0 | 0 – 7,14 |
| outbound_volume | 60 sn | 31 | 0,047 | 28 | 0 | 0 | 0 – 12,3% | 0 | 0 – 7,14 |

Notlar:

- **Pencere tanımı:** Değerlendirilen pencere = trafik taşıyan pencere. Bu, olabilecek en temkinli tanımdır.
- **Güven aralıkları:** FPR için Clopper-Pearson; alarm/adayı sayısı bağımlılık oranında küçültüldü (DDoS'ta 4 → 1 etkin olay). Saatlik oranlar için Garwood (Poisson) aralığı; gözlem süresi 0,4999 saat.
- **Bağımlılık düzeltmesi:** `n_eff = n(1−ρ)/(1+ρ)`. ρ, pencere aktivitesinin lag-1 otokorelasyonudur. DDoS pencerelerinde ρ = 0,70; ardışık 5 sn pencereler güçlü biçimde bağımlı. Bu yüzden 348 ham pencere istatistiksel olarak yaklaşık 61 bağımsız gözleme denk geliyor.
- **Beacon:** Shadow gözlemi 1 anahtar ve 3 tekrardan oluşuyor. HTTPS'e yaklaşık 61 sn aralıkla (CV 0,083) 16 bağlantı başlangıcı görüldü. Bu, olağan bir arka plan servisinin periyodik yoklamasıdır ve offline analizde bulunan sorunu (bağımsız periyodik trafiğe duyarlılık) doğruluyor. Alarm üretilmedi; kural Shadow'da kalıyor.
- **PortScan:** Bu görev bir tarama testi değildir. Olağan trafikte PortScan sinyali **oluşmadı**; canlı alarm sayısı 0.

## 7. İstatistiksel kabul değerlendirmesi

| Soru | Yanıt |
|---|---|
| DDoS baseline hazırlandı mı? | **Evet.** 12 ısınma penceresinden sonra hazır oldu ve oturum boyunca korundu. |
| Pencereler gerçekten değerlendirildi mi? | **Evet**, 348 pencere. Önceki 60 sn sınırında bu sayı yapısal olarak 0'dı. |
| ≥300 değerlendirilebilir pencere? | **Ham sayıda evet (348).** Bağımlılık düzeltmesi sonrası **hayır (61)**. Plan ölçütü (`n_eff ≥ 300`) karşılanmadı. Süre uzatılmadı. |
| Yanlış alarm veya aday oluştu mu? | DDoS'ta 4 Shadow adayı, beacon'da 2 pencere (Shadow). Canlı alarm ve olay 0. |
| Bağımlılık düzeltmeli belirsizlik | DDoS FPR %95 GA: %0,04 – %8,8. Üst sınır, plan ölçütü olan ≤%1'in çok üzerinde. |
| Saatlik oran | DDoS adayı 8,28/saat (GA 2,25 – 21,19). PortScan 0/saat (GA 0 – 7,34). |
| Saatte <0,5 yanlış alarm ölçütü | **DDoS için desteklenmiyor**; alt güven sınırı bile 2,25/saat. **PortScan için kanıtlanamaz**: 30 dk'da 0 sinyal üst sınırı 7,34/saat yapar. Sıfır sinyalle ≤0,5/saat üst sınırı için en az 7,4 saat gözlem gerekir. |
| Kapı değişikliği | Yok. `decide_gate`, DDoS için `shadow_ready` ve PortScan için `live_candidate` verdi. Hiçbir sonuç kendiliğinden uygulanmaz. |

**Yorum:**

- Gözlenen DDoS adayı oranı, eşiğin (benign q99 kalibrasyonu) bu kullanıcının karışık Wi-Fi trafiğinde beklenenden yüksek, yaklaşık %1,15 oranında aday ürettiğini gösteriyor.
- Bu tek oturum, DDoS dedektörünün alarm moduna alınmaması gerektiğini **destekleyen** bir kanıttır.
- Eşik **değiştirilmedi**. Yeni eşik veya kalibrasyon ancak bağımsız benign ve saldırı verisiyle, ayrı bir kararla ele alınabilir.

## 8. Kaynak, kapasite ve gecikme

| Ölçüm | AğNöbet süreci | dumpcap |
|---|---|---|
| RSS (en yüksek) | 34,7 MiB (tepe 34,8) | 11,1 MiB (tepe 11,2) |
| Özel bellek (en yüksek) | 24,2 MiB | 2,5 MiB |
| CPU ortalama / en yüksek (tüm çekirdeklerin yüzdesi, 5 sn örnekleme, 337 örnek) | %0,14 / %6,23 | %0,00 / %0,19 |

| Kapasite / gecikme | Değer |
|---|---|
| Kayıt başına işleme gecikmesi (IDS, akış, DDoS ve ledger dahil tüm `observe` yolu) | ortalama **0,118 ms**, en yüksek **10,57 ms** (305.069 kayıt) |
| Akış özelliği çıkarımı | ortalama 0,0146 ms, en yüksek 0,923 ms |
| Akış tablosundan çıkarma / kapasite kaybı / atlanan kayıt / bırakılan aktif akış | 0 / 0 / 0 / 0 |
| IDS durum bütçesi | 120.000 öğe; kapasite olayı 0 |
| Halka tampon | 2.048 / 2.048 (sınırlı ve döngüsel) |
| Ledger | 834 satır / 50.000 sınırı; `truncated: false` |
| Sınırlar | snaplen 128, 256 akış, 5.000.000 paket ve 1800 sn (izinden) |

## 9. Güvenli kapanış

| Kontrol | Sonuç |
|---|---|
| `dumpcap.exe` | Kapandı. Oturum PID'i artık yok; sistemde çalışan `dumpcap` sayısı 0. |
| 13:45'ten sonra başlayan python/dumpcap/tshark süreci | 0 (izleyici süreç dahil hepsi çıktı) |
| AğNöbet portları (47631/47632) | Dinleyen yok. Süreç içi sunucu soketi `server_close()` ile kapatıldı. |
| IDS iptali | `ids_cancel` ayarlandı. Capture worker katıldı (join). Durum `stopped`. |
| AFET360 ve diğer süreçler | Dokunulmadı. |

## 10. Ham veri saklanmadığına ilişkin kontrol

Çalışma klasörü: `%LOCALAPPDATA%\AgNobet\professional-soc-live\wifi-benign-30min-20261208\`

| Dosya | İçerik |
|---|---|
| `profile/validation/benign-5694d516-….json` (52 KB) | Pencere başına yalnız `{evaluated, falseAlarm, activity}` ve özetler. `containsAddresses: false`, `rawPcapStored: false`. |
| `profile/capture-consents.json` | İzin kapsamı, belirteç özeti ve oturum zamanları. Düz belirteç yok. |
| `profile/audit-log.json` | 3 denetim girdisi (anahtar ve adres yok). |
| `profile/live-alerts.json` | Alarm motoru durumu: 0 alarm, 1 Shadow gözlemi (bkz. aşağıdaki bulgu). |
| `profile/live-ids-replay.key` | Replay maskeleme anahtarı (32 bayt). Bu oturumda kullanılmadı. |
| `monitor.json` | Yalnız toplam sayılar: paket, akış, pencere, bellek, CPU, gecikme. |

- `dumpcap` stdout'a (`-w -`) yazdı ve kayıtlar bellekte işlendi. PCAP veya PCAPNG dosyası oluşturulmadı. Tarama sonucu:
  - Çalışma klasöründe yakalama dosyası imzası taşıyan dosya: 0.
  - Oturum başlangıcından (10:45 UTC) sonra `%LOCALAPPDATA%\AgNobet`, `%TEMP%` ve proje klasöründe oluşturulan `.pcap`/`.pcapng` dosyası: 0.
  - Adaptörün kendi IP adresleri, komşu IP ve MAC adresleri ile adaptör MAC'inden oluşan 117 hassas değer çalışma klasöründe arandı: **0 eşleşme**. Dosyalarda düz IPv4 metni: 0.
- **Bulgu (açıkça belirtilmeli):** `live-alerts.json` içindeki tek beacon Shadow gözlemi, standart alarm motoru alanları olan HMAC ile maskelenmiş uç noktaları (`IPv4 local · …`, `IPv4 peer · …`) ve **hedef portu (443)** içeriyor.
  - Maskeleme anahtarı yalnız oturum belleğindeydi ve atıldı; maskeli değerler geri çevrilemez.
  - Ölçüm kanıtı olan ledger ve monitor dosyalarında IP veya port yok.
  - Bu oturumun dosyası sonradan değiştirilmedi.
  - **Düzeltildi (ölçüm sonrası, kod değişikliği):** Benign ölçüm oturumlarında alarm motoruna giden sinyaller artık `redact_ports` ile portsuz iletiliyor (bölüm 13). Bu ölçüm tekrarlanmadı; düzeltme sentetik testlerle doğrulandı.

## 11. PASS / FAIL / BLOCKED / NOT RUN

| Madde | Durum |
|---|---|
| Adaptör doğrulaması (ad, GUID, tek eşleşme, Npcap, dumpcap) | PASS |
| İzin kaydı (tek kullanım, 1800 sn, `mixed`, anahtar gizli) ve denetim zinciri | PASS |
| Tek oturum, 1800 sn'yi aşmayan pasif yakalama, snaplen 128 | PASS (paket aralığı 1799,68 sn) |
| Ham PCAP ve payload'ın diske yazılmaması | PASS |
| Ölçüm kanıtında (ledger, monitor) gerçek IP ve port bulunmaması | PASS |
| SOC alarm deposunda maskeli uç nokta ve port 443 içeren Shadow gözlemi | Bulgu (bölüm 10); sonraki oturumlar için düzeltildi (bölüm 13) |
| DDoS baseline hazırlığı ve oturum boyunca korunması | PASS |
| İlk 12 pencerenin ayrı tutulması | PASS |
| DDoS Shadow açık, eşik 3,1596, alarm 0, olay 0 | PASS |
| ≥300 değerlendirilmiş pencere (ham) | PASS (348) |
| ≥300 etkin pencere (bağımlılık düzeltmeli) | FAIL (61) |
| DDoS benign FPR üst sınırı ≤%1 | FAIL (%8,8) |
| Saatte ≤0,5 yanlış alarm (DDoS) | FAIL (8,28/saat; GA 2,25 – 21,19) |
| Saatte ≤0,5 yanlış alarm (PortScan) | NOT RUN / yetersiz süre (0 sinyal; üst sınır 7,34/saat) |
| Kapasite kaybı yok, gecikme sınırlı, RAM ve CPU düşük | PASS |
| Güvenli kapanış, sıfır artık süreç, açık port yok | PASS |
| `live_verified` geçişi | Yapılmadı (beklenen) |
| PortScan tarama testi / canlı saldırı kabulü | NOT RUN (bu görevin kapsamı dışında) |

## 12. Sonraki canlı DDoS ve PortScan kabulü için eksikler

1. **DDoS:**
   - Tek oturumda ρ ≈ 0,70 olduğu için `n_eff ≥ 300` hedefine ulaşmak yaklaşık 2.700 değerlendirilmiş pencere (yaklaşık 3,8 saat aktif trafik) ve farklı koşullarda birden çok oturum gerektirir. Her oturum için ayrı izin gerekir.
   - Bu oturumdaki aday oranı (yaklaşık 8/saat) mevcut eşikte alarm modunun uygun **olmadığını** gösteriyor. Eşik veya kalibrasyon değişikliği yalnız bağımsız benign ve saldırı verisiyle, kullanıcı onaylı ayrı bir çalışmada ele alınmalı.
   - İzole saldırı laboratuvarı doğrulaması hâlâ yapılmadı.
2. **PortScan:**
   - Kontrollü laboratuvar tarama testi (planın 3.1 bölümü) için ayrı izin gerekir.
   - Saatte ≤0,5 yanlış alarm üst sınırı için sıfır sinyalle en az ~7,4 saatlik benign gözlem gerekir (bu oturum: 0,5 saat).
3. **Beacon:** Olağan HTTPS yoklamaları sinyal üretti; kural Shadow'da kalmalı. Yön ve servis farkındalıklı bir yeniden tasarım yeni bağımsız veri gerektirir.
4. **Uygulama iyileştirmeleri** (izinsiz yapılabilir):
   - ~~Benign ölçüm oturumlarında Shadow gözlemlerinden port alanını çıkarma.~~ Yapıldı (bölüm 13).
   - İzleyicideki adaptör ve adres değişikliği denetimini (bu çalışmada dış izleyicide yapıldı) uygulamanın kendisine taşıma.
   - Geliştirme ağacında CICIDS değerlendirme dosyası bulunmadığı için DDoS gözlemcisi izleyicide `flow_features=True` ile açıldı. Paketlenmiş uygulamada bu dosya mevcut olduğundan gözlemci zaten açıktır.

## 13. Ölçüm sonrası düzeltme: benign oturumlarda port bilgisinin saklanmaması

**Kod değişikliği:**

- `deploy/professional-live/live_measurement.py`: yeni `redact_ports(signal)` işlevi. Sinyalin bir kopyasını döndürür ve şunları yapar:
  - `destinationPort` alanını `null` yapar.
  - Kanıt örneklerindeki kaynak ve hedef portları `null` yapar.
  - Adında "port" geçen metrik anahtarlarını kaldırır.
  - Gerekçe metinlerindeki `TCP/<n>` ve `UDP/<n>` ifadelerini `TCP/<port>` biçimine çevirir.
  - Kanıta `portsRedacted: true` ekler.
- Değişmeyenler: Kaba servis etiketleri (ör. `ssh`) korunur. Pencere parmak izi ve dedup anahtarı zaten özet (hash) değerler olduğundan değişmez; tekrar önleme aynen çalışır.
- `deploy/professional-live/capture.py`: Yalnız izinli `benign_measurement` oturumunda, alarm motoruna giden her sinyal `redact_ports` üzerinden geçer. Ledger yalnız pencereyi sayar.
  - Normal SOC yakalamasında ve PortScan laboratuvar oturumlarında port kanıtı eskisi gibi tutulur. Analistin ihtiyaç duyduğu bağlam korunur.
- Frontend değişmedi; ayrıştırıcılar zaten `null` portları kabul ediyor.

**Testler** (sentetik bayt, ağ trafiği yok; `test_live_measurement.py` içinde 3 yeni test):

| Test | Doğrulanan |
|---|---|
| Redaksiyon birim testi | Alanlar, metinler ve örnekler portsuz; hash değerleri aynı; girdi sinyali değişmedi. |
| İzinli benign oturum | Beacon (Shadow) ve yatay tarama (alarm) depoya portsuz ve adressiz yazıldı. Yatay tarama alarmı yine üretildi. |
| Normal yakalama | Port kanıtı korunuyor (`destinationPort: 445`, `portsRedacted` yok). |

Backend test paketi: **104/104 PASS**.

**Kapsam:** Bu düzeltme bu ölçümün sonuçlarını değiştirmez ve yeni bir yakalama yapılmadı. 30 dakikalık oturumun `live-alerts.json` dosyası olduğu gibi bırakıldı.
