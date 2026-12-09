# AğNöbet — Canlı Saldırı Tespiti Doğrulama Planı

Tarih: 2026-12-08 · Önceki rapor: `AGNOBET_REALTIME_IDS_ACCEPTANCE_TR.md` · Kanıt: `docs/evidence/realtime-ids/offline-evaluation.json`

**Durum:** Hazırlık ve offline testler tamamlandı. **Fiziksel test başlatılmadı.**

Bu aşamada yapılmayanlar:
- yeni canlı Wi-Fi yakalaması
- port taraması
- flood/DDoS trafiği
- internet üzerinden test
- model eğitimi
- veri indirme
- ZIP veya model değişikliği
- commit/push

Bölüm 4'teki izinler verilmeden fiziksel teste geçilmeyecek.

## 0. Bu aşamada yapılan izin gerektirmeyen işler

| İş | Sonuç |
|---|---|
| Yakalama sistemi incelemesi (`capture.py`, `server.py`) | Fiziksel planı belirleyen kısıtlar bulundu (bölüm 2). DDoS için yapısal bir engel tespit edildi (bölüm 8). |
| `deploy/professional-live/live_validation.py` (yeni) | Kabul istatistikleri ve kapı kararı modülü. İçerik: Clopper-Pearson FPR aralığı, Garwood yanlış alarm/saat aralığı, lag-1 bağımlılık düzeltmesi (`n_eff`), 12 pencerelik ısınmayı dışlayan benign özet, `decide_gate`. Kapıyı **hiçbir zaman kendisi değiştirmez** (`appliesAutomatically: false`). |
| `test_live_validation.py` (yeni, 5 test) | Kapalı form değerlerine karşı aralık doğruluğu; bağımlılığın örneklemi şişirmemesi; onay ve laboratuvar olmadan `live_verified` verilmemesi. |
| `test_live_ids.py` içinde canlı PortScan provası (yeni test) | Planlanan laboratuvar testi sentetik baytlarla, ağsız prova edildi. Senaryo: güvenlik duvarı probları sessizce düşüren bir Windows host. Sonuçlar: (1) 100 portluk SYN yoklaması ≤20 sn içinde `high` canlı alarm verdi. (2) 15 portluk kısa yoklama ve normal oturumlar sessiz kaldı. (3) IP'ler maskelendi. (4) Zincir `live_capture → packet_header → live_signal → live_alert → incident` doğrulandı. (5) Tespitler özetinde `live` sayacı 1 oldu. |
| Hata düzeltmesi: `live_ids.py` | Prova bir kırılganlık ortaya çıkardı: `local` adres kümesi metin olarak verilirse paketler yerel değil sayılıp düşüyordu. Artık metin ve `ipaddress` girdileri normalleştiriliyor. Canlı yakalama zaten `ipaddress` verdiği için mevcut davranış değişmedi. |
| Beaconing başarısızlık analizi | Bölüm 9'da. |
| Testler | pytest **101/101 PASS**, Vitest **596/596 PASS**; tsc, ESLint ve `npm run build` PASS (bölüm 12). |

## 1. Canlı test için gereken cihazlar

| Cihaz | Rol | Gereksinim |
|---|---|---|
| **A: Windows SOC hostu** | Hem sensör hem hedef | AğNöbet v1.1, Npcap (Running), Wireshark `dumpcap`/`tshark`, fiziksel Wi-Fi adaptörü (EN10MB bağlantı tipi, "ready"). Windows Güvenlik Duvarı varsayılan açık kalır. Test sırasında AFET360 ve diğer projeler çalıştırılmaz. |
| **B: Laboratuvar tarayıcı cihazı** | Kontrollü yoklama kaynağı | Kullanıcıya ait bir dizüstü bilgisayar veya Raspberry Pi. Üzerinde `nmap` bulunur. Yalnız laboratuvar SSID'sine bağlanır; mobil veri ve ikinci ağ kapalıdır. |
| **C: İzole Wi-Fi erişim noktası** | Laboratuvar ağı | Kullanıcıya ait bir seyahat router'ı veya ayrı bir erişim noktası. WPA2/WPA3 ile korunur. Yalnız A ve B bağlanır. Saldırı adımında WAN/uplink kablosu **çıkarılır**. |
| (isteğe bağlı) **D: FTP test sunucusu** | Yalnız FTP `530` doğrulaması için | Kullanıcıya ait bir cihaz veya A üzerinde yalnız laboratuvar arayüzüne bağlı yerel bir FTP servisi. |

Ev ağı, okul, iş yeri ya da başkasına ait cihazlar ve ağlar kapsam dışıdır.

## 2. Ağ düzeni ve Windows Wi-Fi görünürlüğü

```
   [B tarayıcı 192.168.50.20] ──Wi-Fi──┐
                                       [C izole AP, SSID: agnobet-lab, uplink YOK]
   [A Windows SOC 192.168.50.10] ─Wi-Fi┘
```

Adresler örnektir. Test günü A ve B'nin gerçek laboratuvar IP'leri izin kaydına yazılır.

Yakalama sisteminin gerçek davranışı (koddan doğrulandı):

| Özellik | Değer | Teste etkisi |
|---|---|---|
| Mod | `dumpcap -p` (promiscuous değil), Wi-Fi monitor modu yok | Yalnız A'nın kendi trafiği görünür. |
| Filtre | `(ip or ip6) and (host <A'nın adresleri>)` | B'nin başka cihazları taraması **görünmez**. Test yalnız B → A yönündeki dikey yoklamadır. Yatay tarama (çok hosta tek port) bu yerleşimde doğrulanamaz. |
| Snaplen | 128 bayt | Başlıklar ve payload'ın ilk baytları görünür. DNS adları yaklaşık 70 karakterden sonra kesilir (bölüm 10). |
| Oturum sınırı | 60 sn / 100.000 paket; watchdog 65 sn | Her PortScan denemesi tek bir 60 sn oturumuna sığmalıdır. |
| Kayıt | `-w -`: stdout'tan bellekte işlenir | Ham PCAP diske yazılmaz. |
| Adaptör | Yalnız "Up" durumdaki fiziksel 802.11 adaptörleri; GUID ile seçilir | Başka adaptörde yakalama reddedilir (`interface_not_allowed`). |
| İzin | `POST /windows/live/start` gövdesi `{interface, authorized: true}` | Denetim kaydı: `capture.start`. |

## 3. Uygulanacak test senaryoları

### 3.1 PortScan canlı kabulü (izin sonrası)

**Süre:** toplam en fazla 90 dakika. Pozitif denemeler arasında **en az 6 dakika** bırakılır. Bu, 300 sn'lik cooldown'ın aynı kaynak/hedef alarmlarını birleştirmesini önler; birleştirme bilinçli olarak bir kez ayrıca test edilir.

**Yoklama sınırları (B cihazı):**
- yalnız tek hedef IP: A
- TCP SYN, `-Pn -n`
- servis/sürüm tespiti, NSE betikleri, işletim sistemi tespiti ve UDP yok
- en fazla 100 paket/sn
- yeniden deneme yok
- her deneme en fazla 200 port

Örnek komutlar (**yalnız izin sonrası**, tümü A'nın laboratuvar IP'sine):
- Pozitif, yüksek önem: `nmap -sS -Pn -n -p 1-120 --max-rate 100 --max-retries 0 <A_LAB_IP>`
- Pozitif, orta önem: `nmap -sS -Pn -n -p 2000-2040 --max-rate 100 --max-retries 0 <A_LAB_IP>`
- Negatif kontrol (eşiğin altında): `nmap -sS -Pn -n -p 3000-3009 --max-rate 50 --max-retries 0 <A_LAB_IP>`

| # | Adım | Beklenen davranış |
|---|---|---|
| P1–P10 | 10 pozitif deneme: 5 × 120 port (`high`), 5 × 41 port (`medium`). Her denemede A'da yakalama başlatılır, 5 sn beklenir, tarama yapılır, ≥20 sn beklenir (10 sn pencere + 5 sn grace + pay), yakalama durur. | Her denemede tek bir `portscan_behavior / vertical_tcp_probe` sinyali ve `source=live` alarmı oluşur. Gecikme ≤2 pencere (≤20 sn). Veri kalitesi `ok`. Olay `live_alert_escalation` (köken `live`). Kanıt zinciri `live_capture → packet_header → live_signal → live_alert → incident`. |
| M1 | Aynı denemenin 2 dk içinde tekrarı | Yeni alarm oluşmaz; mevcut alarmın `occurrences` değeri 2 olur (dedup/cooldown). |
| N1–N5 | 5 negatif kontrol: 10 portluk yoklama (×2); A'dan normal web gezintisi (×2); A'ya bağlı bir servise tekrarlı tam bağlantı (×1) | Alarm oluşmaz. Shadow listesinde de PortScan olmamalıdır. |
| F1 | Bir pozitif alarm analist tarafından "Yanlış pozitif" işaretlenip aynı deneme 5 dk içinde tekrarlanır | Alarm bastırılır (`suppressed_false_positive`), yeni olay açılmaz. |

### 3.2 Benign Wi-Fi ölçümü (DDoS ve diğer dedektörler için)

**Koşul (giderildi):** Önceden sistem yalnız 60 sn'lik oturumlarla çalışıyordu ve DDoS gözlemcisi her oturumda sıfırlanıyordu; hiçbir hedef 12 pencerelik ısınmayı geçemiyor, değerlendirilen pencere yapısal olarak 0 kalıyordu. Bölüm 8'deki 1–3 numaralı işlevler eklendi (bölüm 12). Artık izinli tek bir benign ölçüm oturumu en fazla 60 dk sürebiliyor; baseline oturum boyunca korunuyor. 8 saatlik hedef, her biri ayrı izin gerektiren en az 8 oturumla tamamlanır.

| Kalem | Plan |
|---|---|
| Hedef örneklem | ≥300 değerlendirilmiş 5 sn hedef penceresi; ısınma pencereleri (hedef başına 12) **ayrıca** sayılır ve dışlanır. Bağımlılık düzeltmesinden sonra da `n_eff` ≥300 olmalıdır. |
| Süre tahmini | Sürekli aktif tek hedef için `required_hours(300, 5, 12, ρ)`: ρ=0 için 0,43 sa, ρ=0,5 için 1,27 sa, ρ=0,8 için 3,77 sa. PortScan yanlış alarm/saat üst sınırının ≤0,5 olması için 0 alarmla **en az 8 saat** gerekir (3,69/8 = 0,46). Plan: **4 koşul × 2 gün × 60 dk = 8 saat.** |
| Koşullar | (1) web gezintisi, (2) dosya aktarımı (bulut senkronizasyonu veya büyük indirme), (3) medya akışı (video, ses, görüntülü görüşme), (4) boşta / arka plan (güncellemeler, senkronizasyon). Her koşul toplam pencerelerin en az %15'i olmalı. Farklı günler ve saatler kullanılır. |
| Bağımlılık | Her oturum içinde pencere aktivitesinin lag-1 otokorelasyonu (ρ) hesaplanır; oturumlar arası boşluk komşu sayılmaz. `n_eff = n(1−ρ)/(1+ρ)`; en kötü (en yüksek) ρ kullanılır. Oturum bazında ayrı döküm de raporlanır. |
| Raporlanan metrikler | FPR ve Clopper-Pearson %95 aralığı (`n_eff` ile); yanlış alarm/saat ve Garwood %95 aralığı; koşul bazında pencere sayısı; çekimser pencereler; kapasite olayları. |
| Veri minimizasyonu | Ham PCAP yazılmaz. Yalnız pencere başına agregat satır saklanır: dedektör, değerlendirildi mi, karar, koşul etiketi, aktivite sayısı. IP adresi tutulmaz; maskeler oturum anahtarıyla döner. |
| Bellek | Mevcut sınırlar korunur (120.000 durum öğesi, 2.048 paket halka tampon, 256 akış, 100.000 paket/oturum). Önerilen ledger sınırı 50.000 satır. |
| Adaptör güvencesi | İzin kaydındaki adaptör GUID'i ile yakalama adaptörü eşleşmelidir. Oturum sırasında IP veya adaptör değişirse oturum durur (bölüm 8, madde 6). |

Bu ölçümde saldırı trafiği yoktur. Kullanıcının kendi normal kullanımıdır; yalnız kullanıcının ağında ve cihazında yapılır.

### 3.3 Diğer kontrollü senaryolar (ayrı izinle, isteğe bağlı)

| Senaryo | Sınır | Amaç |
|---|---|---|
| FTP `530` | D'deki yerel FTP'ye B'den en fazla 20 yanlış parola denemesi | `ftp_login_failures_visible` kuralının canlı doğrulaması (açık metin kanıt). |
| SSH bağlantı oranı | B'den A'daki veya D'deki kendi SSH servisine en fazla 30 bağlantı | Yalnız `connection_rate_only`; sonuç gözlenemez ve parola hatası iddia edilmez. |
| DoS / DDoS | **Bu planda yok.** Gerçek flood üretilmez. | Bölüm 7. |

## 4. Kullanıcıdan gereken açık izinler

Fiziksel teste geçmeden önce kullanıcının yazılı olarak **her biri için ayrı ayrı** şunları onaylaması gerekir:

1. **Laboratuvar cihazları ve sahiplik:** A, B, C (ve D) cihazlarının kullanıcıya ait ya da açıkça yetkilendirilmiş olduğu; SSID adı; A ve B'nin laboratuvar IP'leri.
2. **PortScan testi:** B'den A'ya, bölüm 3.1'deki sınırlarla en fazla 16 yoklama denemesi (10 pozitif, 5 negatif, 1 FP). Tarih ve saat aralığı en fazla 90 dakika.
3. **Canlı yakalama izni:** adaptör adı ve GUID'i, toplam süre (en fazla 90 dk) ve yalnız laboratuvar SSID'si. Önceki 15 dakikalık izin **kullanılamaz**.
4. **Benign ölçüm izni (ayrı):** kendi normal ağ kullanımı sırasında toplam 8 saatlik agregat ölçüm, gün ve saat aralıkları, adaptör GUID'i. Ham PCAP saklanmayacağının teyidi.
5. **İsteğe bağlı FTP/SSH testleri:** cihaz, servis ve deneme sayısı.
6. **Kapı değişikliği onayı:** testler başarılı olursa hangi dedektörün `live_verified` durumuna alınacağının sonuçlar görüldükten **sonra** ayrıca onaylanması.
7. **DDoS ile ilgili her adım:** Shadow'dan çıkışın ve izole saldırı laboratuvarının ayrı, önceden bildirilmiş bir izin olduğunun kabulü.

## 5. Kabul metrikleri ve başarı koşulları

Kriterler `live_validation.CRITERIA` içinde kodlandı. `decide_gate` bütün koşullar ve kullanıcı onayı sağlanmadan `live_verified` önermez.

| Dedektör | Koşul | Eşik |
|---|---|---|
| portscan_behavior | Kontrollü pozitif denemeler | 10/10 tespit |
| | Tespit gecikmesi | ≤2 pencere (≤20 sn) |
| | Negatif kontroller | ≥5 deneme, 0 alarm |
| | Benign gözlem | ≥8 saat, ≥4 oturum, 4 koşulun tamamı |
| | Yanlış alarm/saat üst %95 sınırı | ≤0,5 |
| | Zincir | Alarm → Tespitler → Kanıt → Olay → analist işlemi doğrulandı |
| | Onay | Kullanıcı onayı |
| ddos_relative_window | Değerlendirilen pencere | ≥300 (12 ısınma hariç) |
| | `n_eff` | ≥300 |
| | FPR üst %95 sınırı | ≤0,01 |
| | Yanlış alarm/saat üst %95 sınırı | ≤0,5 |
| | Oturum ve koşul | ≥4 oturum, 4 koşul |
| | Saldırı tarafı | İzole saldırı laboratuvarı doğrulaması (ayrı izin) |
| | Onay | Kullanıcı onayı. **Benign başarı tek başına alarm moduna geçiş sağlamaz.** |

### PortScan zincir doğrulama prosedürü (her pozitif denemede)

1. `/live` → "Canlı IDS alarmları" → Canlı sekmesi: alarm kartında `portscan_behavior v1.0.0`, kapı "Canlı aday", önem, ilk ve son görülme, maskeli uç noktalar ve veri kalitesi `ok` görünür.
2. Kartın "Kanıt" alanında koşullar (`distinct_probed_ports ≥ 20`, `payload_answered_share ≤ 0.2`), pencere parmak izi ve 8 maskeli başlık örneği görünür.
3. `/detections`: köken filtresi "Canlı IDS" seçildiğinde sinyal listelenir; sinyal detayında kanıt örnekleri vardır.
4. Karttaki "Olayı aç" bağlantısı `/incidents/{id}` sayfasını açar. Kaynak `live`, kural `live_alert_escalation`. Kanıt zinciri `live_capture → packet_header → live_signal → live_alert → incident`.
5. Analist işlemleri: olaya not eklenir; alarm "İncelendi" yapılır (`expected_version` ile). Denetim kaydında `alert.status`, `capture.start` ve `capture.stop` görülür.
6. Kanıt dışa aktarımı: `GET /api/v1/windows/ids/alerts/{id}` ve olay kanıtının JSON çıktısı alınır, SHA-256 değerleri not edilir. PCAP alınmaz.
7. Sayaç ayrımı: canlı sayaç artar; offline replay ve laboratuvar sayaçları değişmez.

## 6. Güvenli durdurma planı

| Durum | İşlem |
|---|---|
| Normal bitiş | `/live` → Durdur (`POST /windows/live/stop`). Oturum 60 sn sonunda kendiliğinden biter; watchdog 65 sn'de durdurur. |
| Acil durdurma | B'de tarama Ctrl+C ile kesilir. A'da Durdur, ardından gerekirse "Kapat" (`/windows/shutdown`: IDS replay iptali ve sunucu durması). Son çare: C'nin gücü kesilir. |
| Durdurma ölçütleri | Laboratuvar dışı bir IP'nin alarm veya Shadow'da görünmesi; SSID'ye yabancı cihaz bağlanması; `capacityEvents > 0`; 503 `resource_pressure`; RAM bütçesi uyarısı; A'nın yanıt vermemesi; tarama sınırlarının aşılması. |
| Bitiş kontrolü | `Get-Process dumpcap` boş olmalı. AğNöbet sunucusu dışında artık Python süreci kalmamalı. C'nin uplink'i yalnız test bittikten sonra yeniden takılır. B'deki tarama geçmişi saklanır (yalnız laboratuvar IP'leri içerir). |
| Geri alma | Test alarmları silinmez; analist yaşam döngüsüyle kapatılır ve not eklenir. Kapı değişikliği yapılmaz. |

## 7. Başarılı test sonrası canlı alarma alınabilecek dedektörler

| Dedektör | Başarı sonrası en fazla | Not |
|---|---|---|
| portscan_behavior (dikey) | `live_verified` (kullanıcı onayıyla) | Yatay tarama bu yerleşimde görünmediği için "yalnız dikey doğrulandı" notu kalır. |
| auth_abuse_rate: `ftp_login_failures_visible` | `live_candidate` (FTP testi ve benign ölçüm sonrası) | Açık metin `530` kanıtı. SSH yalnız `connection_rate_only`; alarm üretmez. |
| ddos_relative_window | **Shadow kalır** | Benign başarı + izole saldırı doğrulaması + önceden bildirim + ayrı onay gerekir. Bu plan DDoS'u otomatik alarma açmaz. |
| single_source_flood (DoS) | Shadow | Gerçek flood üretilmeyecek; yalnız offline replay ve benign oran ölçümü. |
| dns_anomaly | Shadow | Snaplen ve DoH/DoT görünürlük sınırları (bölüm 10). |
| outbound_volume | Shadow | Benign oran ölçülebilir; ancak sızdırma hükmü verilmez. |
| beacon_periodicity | Shadow | Yeniden tasarım ve yeni veri gerekli (bölüm 9). |
| CTU-13 botnet, Suricata/Zeek | Blocked | Kota, Guest, izolasyon ve RAM engelleri korunur. |

## 8. Mevcut Windows uygulamasına eklenmesi gereken işlevler

| # | İşlev | Neden |
|---|---|---|
| 1 | ✅ **Eklendi.** **Kapsamlı izin kaydı**: adaptör GUID'i, süre, amaç (`portscan_lab` / `benign_measurement`), geçerlilik bitişi, tek kullanımlık belirteç, denetim kaydı | Şu an izin yalnız `authorized: true` boolean değeridir; süre ve kapsam kaydedilmiyor. |
| 2 | ✅ **Eklendi.** **Sınırlı uzun ölçüm oturumu** (izinle 60 dk'ya kadar) veya baseline sürekliliği olan zincirli oturumlar | `MAX_SECONDS=60` ve her oturumda `DdosShadowDetector` sıfırlanıyor; DDoS'ta değerlendirilen pencere yapısal olarak 0. |
| 3 | ✅ **Eklendi.** **Agregat benign ledger** (IP yok) ve `live_validation.benign_summary` ile bir dışa aktarım uç noktası; arayüzde ölçüm paneli | 300 pencere, FPR aralığı ve yanlış alarm/saat raporu için. |
| 4 | **Doğrulama koşusu etiketi** (`validationRunId`, senaryo: pozitif / negatif / benign) alarm ve olay kaydında | Laboratuvar canlı alarmlarının izlenebilirliği; üretim sayaçlarıyla karışmaması. |
| 5 | **Tespit gecikmesi alanı** (ilk paket → alarm) | Kabul ölçütü "≤2 pencere". |
| 6 | **Oturum ortasında adaptör veya IP değişikliği algılandığında otomatik durdurma** | Yalnız yetkili adaptör güvencesi. |
| 7 | **Kapı değişikliği iş akışı**: yönetici önerir, kanıt eklenir, kullanıcı onaylar, denetlenir | Kapılar şu an `live_ids.DETECTORS` içinde sabit; bu güvenli, ancak değişiklik izi yok. |
| 8 | **Kanıt paketi dışa aktarımı** (alarm, olay ve denetim JSON'u ile SHA-256) | Kabul arşivi. |
| 9 | DNS için ayrı snaplen seçeneği (araştırma) | Uzun DNS adları 128 baytta kesiliyor. |

## 9. Beaconing kuralı neden başarısız oldu (offline analiz)

Analiz yerel CSE-CIC-IDS2018 kayıtlarıyla yapıldı; yeni veri indirilmedi. Yalnız bağlantı başlangıcı (SYN) zamanları incelendi.

- **Ares C&C trafiği beacon tanımına uymuyor.** Üç bot da 18.219.211.138:8080'e yaklaşık 15.000 bağlantı başlatmış. Bağlantı aralığının ortalaması 1,25 sn, medyanı 0,53 sn; p10 0,5 sn, p90 2,02 sn (0,5 sn ve 2 sn'lik iki tepeli dağılım); CV 0,63–0,65. Kural "ortalama aralık ≥10 sn ve CV ≤0,1" ister. Bu trafik saniyeler mertebesinde **yüksek frekanslı HTTP yoklamasıdır**; 10 sn'lik alt sınır onu yapısal olarak dışarıda bırakıyor. Ayrıca SYN'ler ECN bayraklı (0xc2); kural bunları doğru sayıyor, yani sorun bayraklarda değil.
- **"Benign" periyodik sinyaller aslında dışarıdan gelen RDP denemeleri.** Örnek oranlar: 66.45.81.x → :3389 için her 13,7 sn (CV 0,0); 5.188.10.x → :3389 için 130 sn (CV 0,11); benzer başka kaynaklar. Bunlar internete açık AWS hostlarına yönelik dış RDP taramaları ve brute-force denemeleridir. Etiketli C&C değildir, ama gerçek periyodiklik taşırlar. Kural yön ayrımı yapmadığı için bunları beacon saydı.
- **Sonuç:** Kural Shadow'da kalıyor; eşikler **değiştirilmedi**. Aynı veride alt sınırı 1 sn'ye indirmek ya da yalnız dışa doğru (iç → dış) bağlantıları saymak bu kayıtlarda "başarı" gösterebilir. Ancak bu, test verisine göre ayar yapmak olur. Bu değişiklikler v2 hipotezi olarak kaydedildi ve ancak **yeni, bağımsız** C&C ve benign veriyle doğrulanabilir.

## 10. SSH/FTP, DNS ve DoS: gözlemlenebilir veri gereksinimleri ve eksik kanıtlar

| Saldırı | 128 bayt başlıkla gözlemlenebilen | Gözlemlenemeyen | Eksik kanıt |
|---|---|---|---|
| SSH brute force | Bağlantı sayısı ve oranı, SYN zamanlaması, kısa oturum bayt düzeni, ilk paketlerdeki sürüm banner'ı | Kimlik doğrulama sonucu (şifreli). **Parola hatası iddia edilmez.** | Yerelde etiketli SSH-Patator kaydı yok; benign SSH oranı ölçülmedi. |
| FTP brute force | Açık metin `530` yanıtı (payload'ın ilk ~60 baytı içinde) | FTPS/TLS üzerindeki sonuç | Yerelde etiketli FTP-Patator yok; yalnız sentetik laboratuvar kaydı var. |
| DNS tünel / DGA | Sorgu ve yanıt sayısı, rcode (NXDOMAIN), kısa adların etiket entropisi | Yaklaşık 70 karakteri aşan adlar (128 − 14 − 20 − 8 − 12 = 74 bayt); DoH/DoT; başka hostların DNS'i (host filtresi) | Gerçek etiketli tünel kaydı yok; benign DNS taban oranı ölçülmedi. |
| DoS (tek kaynak) | A'ya yönelik paket ve yeni bağlantı oranı | A dışındaki hedefler; NAT arkasındaki gerçek kaynak sayısı | Gerçek flood üretilmeyecek. Yalnız CICIDS2017 replay kanıtı var (2 Shadow sinyali). Benign oran, 3.2'deki ölçümle elde edilecek. |
| DDoS | Hedef başına 5 sn pencere oranları ve baseline-göreli skor | Ağ geneli; çok kaynaklı saldırının NAT arkasındaki dağılımı | Canlı ortamda değerlendirilmiş pencere 0 (bölüm 8, madde 2); izole saldırı laboratuvarı yok. |

## 11. PASS / FAIL / BLOCKED / NOT RUN

| Madde | Durum |
|---|---|
| Mevcut sistem incelemesi | PASS |
| PortScan canlı provası (sentetik, ağsız) | PASS |
| Kabul istatistikleri modülü ve testleri | PASS (5/5) |
| Backend test paketi | PASS (101/101) |
| Frontend (tsc, ESLint, Vitest 596/596, build) | PASS |
| Beacon başarısızlık analizi | PASS (neden bulundu; kural Shadow'da) |
| PortScan fiziksel laboratuvar testi | NOT RUN (bölüm 4 izinleri gerekli) |
| İzin kaydı, 60 dk'lık ölçüm oturumu, benign ledger (bölüm 8, madde 1–3) | PASS (sahte dumpcap akışıyla test edildi; gerçek yakalama yapılmadı) |
| Benign Wi-Fi ölçümü (≥300 pencere, 8 sa) | NOT RUN (yalnız kullanıcı izni bekleniyor) |
| DDoS canlı kabulü | BLOCKED (benign + izole saldırı laboratuvarı + onay) |
| `live_verified` kapısı (tüm dedektörler) | NOT RUN |
| Suricata / Zeek | BLOCKED |

## 12. Eklenen işlevler: izin kaydı, uzun ölçüm oturumu, benign ledger

### Backend (`deploy/professional-live`)

| Dosya | Değişiklik |
|---|---|
| `live_measurement.py` (yeni) | `ConsentStore`, `BenignLedger`, `ValidationStore` |
| `capture.py` | `start(interface, consent=…)`; izinli süre ve paket sınırları; ledger kancaları; oturum sonu geri çağrısı. `dumpcap` sınırları en fazla 3600 sn ve 5.000.000 paket; ayrıca doğrulanır (`capture_limit_invalid`). |
| `server.py` | Yeni uç noktalar (aşağıda) ve denetim kayıtları |
| `test_live_measurement.py` (yeni) | 11 test |

**İzin kaydı (`POST /api/v1/windows/live/consents`, yalnız yönetici, CSRF/Origin/Host denetimli)**

- **Gövde:** `{interface, purpose, durationMinutes, condition, scope, noRawPcap: true}`
- **Amaçlar:**
  - `portscan_lab`: en fazla 90 dk'lık pencere, en fazla 20 oturum, her oturum 60 sn.
  - `benign_measurement`: tek oturum, en fazla 60 dk; 15 dk içinde başlatılmalı; koşul zorunlu (`web`, `file_transfer`, `media`, `idle`, `mixed`).
- **Belirteç:** Yalnız oluşturma yanıtında bir kez döner. Diskte yalnız SHA-256 özeti tutulur; denetim kaydına yazılmaz.
- **Bağlılık ve kullanım sınırları:**
  - İzin tek bir adaptör GUID'ine bağlıdır.
  - Süresi dolar, kullanım hakkı tükenir ve iptal edilebilir: `POST …/consents/{id}/revoke`. Etkin oturum iptal edilirse yakalama durur.
- **Başlatma:** `POST /api/v1/windows/live/start` gövdesi `{interface, consent}`. Eski `{interface, authorized: true}` biçimi 60 sn sınırıyla aynen çalışır.
- **Oturum süresi:** İzin penceresini hiçbir zaman aşmaz. Başlatma başarısız olursa kullanım hakkı geri verilir.
- **Denetim kayıtları:** `capture.consent`, `capture.start` (izin kimliği ve verilen süreyle), `capture.session_end`, `capture.consent_revoke`.

**Uzun ölçüm oturumu**

- İzinli benign oturum tek ve kesintisiz bir yakalamadır (en fazla 60 dk).
- DDoS baseline'ı oturum boyunca sürer: hedef başına 12 ısınma penceresinden sonra pencereler değerlendirilir.
- Bellek sınırları değişmedi: 256 akış, 32 hedef, 120.000 IDS durum öğesi, 2.048 paket halka tampon.

**Benign ledger ve rapor**

- **Ne saklanır:** Pencere başına (dedektörün kendi pencere boyunda) yalnız `{evaluated, falseAlarm, activity}`. IP, port, payload veya maskeli uç nokta tutulmaz. Rapor `containsAddresses: false` ve `rawPcapStored: false` işaretlerini taşır; aksi hâlde saklama reddedilir.
- **DDoS ısınma pencereleri:** Ayrıca sayılır ve değerlendirmeye girmez.
- **Sınır:** En fazla 50.000 satır; aşılırsa `truncated: true`.
- **Konum:** Raporlar profil altında `validation/benign-<oturum>.json` olarak saklanır; en fazla 500 rapor.
- **API:**
  - `GET /api/v1/windows/validation` (analist ve yönetici): rapor listesi ve dedektör bazında toplu sonuç. Toplu sonuçta değerlendirilen ve etkin pencere, FPR %95 güven aralığı, yanlış alarm/saat %95 güven aralığı ve `decide_gate` kararı bulunur. Bu karar her zaman `appliesAutomatically: false` taşır.
  - `GET /api/v1/windows/validation/{id}`: tek bir raporun ayrıntısı.

### Frontend (`/live` sayfası, mevcut bileşenlerle)

`components/windows-live/measurement-panel.tsx`, `lib/live-measurement.ts` ve 5 Vitest testi eklendi.

- **Yönetici:**
  - Adaptör, amaç, süre, koşul ve kapsam alanları; "ham kayıt yok / yalnız yetkili cihazlar" onay kutusu.
  - İzin kaydı ve "İzinli oturumu başlat" düğmesi. Belirteç yalnız sayfa belleğinde tutulur; tek kullanımlık ölçüm belirteci başlatmadan sonra silinir.
  - İzin listesi ve iptal düğmesi.
- **Analist ve yönetici:** Benign ölçüm sonuçları tablosu. Kapının yalnız ayrı ve kullanıcı onaylı bir adımla değişeceği notu gösterilir.
- **Boş durum:** Ölçüm yoksa dürüst bir boş durum mesajı gösterilir; sahte sonuç yoktur.

### Doğrulama

| Kontrol | Sonuç |
|---|---|
| pytest (tam paket) | 101/101 PASS (+11 yeni) |
| Vitest (tam paket) | 596/596 PASS (+5 yeni) |
| tsc, ESLint, `npm run build` | PASS |
| Gerçek yakalama / tarama / flood | Yapılmadı (testlerde `dumpcap` yerine bellekteki PCAP akışı kullanıldı) |
