# AğNöbet — PortScan Gerçek Zamanlı Lab Son Kabulü

**Tarih:** 2026-12-09 · aktif koşu 12:46:24–12:48:26 UTC
**Kabul türü:** izole Windows loopback laboratuvarı (`lab_live`)
**Kapsam dışı:** fiziksel Wi-Fi saldırı tespiti. Bu rapor `live_verified` iddiası üretmez; uyarılarda `liveVerified: false` kaldı.

**Kanıt dosyaları:**

| Dosya | İçerik |
|---|---|
| [`docs/evidence/portscan-lab-final/lab-final-results.json`](../evidence/portscan-lab-final/lab-final-results.json) | Oturumlar, uyarılar, karar sayaçları, lab olayları ve kanıt zinciri. Gizlilik denetiminden geçti. |
| [`docs/evidence/portscan-lab-final/run_lab_final.py`](../evidence/portscan-lab-final/run_lab_final.py) | Sürücü |
| [`docs/evidence/portscan-lab-final/screenshots/`](../evidence/portscan-lab-final/screenshots/) | 8 ekran görüntüsü |

**Önceki raporlarla bağlantı:**

- `AGNOBET_VIRTUAL_LAB_PORTSCAN_ACCEPTANCE_TR.md`: yöntem ve izin bağlama kuralları burada; aynen kullanıldı.
- `AGNOBET_VIRTUAL_LAB_HARDENING_TR.md`
- `AGNOBET_MODEL_LAB_MEMORY_ACCEPTANCE_TR.md`: RAM kapısı.

## Özet

| Soru | Sonuç |
|---|---|
| Gerçek paketlerden canlı PortScan alarmı, güncel kodla | **PASS.** Uyarılar yakalama sürerken oluştu; sinyal → uyarı → olay zinciri bağlı. |
| Medium | **PASS.** 60 port; iki pencere tek uyarıda birleşti (tekrar 2). |
| High | **NOT VERIFIED.** 100 portu tek 10 sn pencereye, 100 paket/sn sınırı altında sığdırmak mümkün olmadı (bölüm 4). |
| Negatif kontroller (3) | **PASS.** Hiçbirinde sinyal veya uyarı oluşmadı. |
| Fiziksel `live` sayacı | **PASS.** 0, değişmedi. |
| DDoS Shadow | **PASS.** Lab kaynağı `lab_research_shadow`; 0 alarm, 0 olay. |
| SOC arayüzü | **PASS.** Canlı Ağ İzleme, Tespitler, Olaylar, Kanıt ve Yörünge ekranları gerçek API verisini gösteriyor. |
| Bulgu | Uyarı birleşince bağlı olayın zaman aralığı güncellenmiyordu. Koşudan sonra düzeltildi ve test eklendi (bölüm 6.3). |
| Güvenli kapanış | **PASS.** dumpcap 0, dinleyici 0. Wi-Fi ve diğer projeler etkilenmedi. |

## 1. İzin ve sınırlar

**İzin:** Aktif tarama ve yakalama, yazılı plan gösterildikten sonra kullanıcının ayrı açık onayıyla ("Evet, başlat") başlatıldı.

**Uygulanan sınırlar:**

| Sınır | Değer |
|---|---|
| Uç noktalar | Tarayıcı `127.77.0.10` → hedef `127.77.0.20`. Yalnız Npcap Loopback (`\Device\NPF_Loopback`), yalnız TCP connect. |
| Senaryo sayısı | 2 pozitif (medium, high) + 3 negatif |
| Oturum | Her senaryo ayrı bir yakalama oturumunda; toplam 5 (izin sınırı 6) |
| Port | Senaryo başına en çok 100 |
| Süre | Pozitif test başına en çok 60 sn. Gerçekte medium ~26 sn, high ~16 sn (pencere kapanışı dahil). |
| Paket hızı | Medium ortalama ~4 paket/sn. High ortalama ~78 paket/sn; canlı izleyici 95/sn'de taramayı keser (bölüm 4). |
| İzin kaydı | `virtual_lab_portscan` amaçlı; 30 dk, 6 oturum, oturum başına 90 sn, 20.000 paket, ham PCAP yok |

**Değiştirilmeyenler:** Algılama eşikleri (`MIN_PORTS 20`, `HIGH 100`, pencere 10 sn + 5 sn grace) ve lab güvenlik sınırları (`MAX_PORTS 100`, `MAX_SECONDS 60`, 25 deneme/sn).

**Yapılmayanlar:**

- DDoS veya flood üretilmedi.
- İnternete, kafe ağına, yönlendiriciye veya başka cihazlara trafik gönderilmedi.
- Fiziksel adaptörde yakalama başlatılmadı.

## 2. Ön kontrol (salt-okunur) — PASS

| Kontrol | Gözlenen |
|---|---|
| Rota (her iki lab IP'si) | `Loopback Pseudo-Interface 1`, önek `127.0.0.0/8`, sonraki atlama `0.0.0.0`, forwarding `Disabled` |
| Fiziksel adaptörde `127.77.*` | 0 |
| Wi-Fi | Up, ağ kategorisi Public. Güvenlik duvarı profilleri (Domain/Private/Public) açık. |
| Npcap / dumpcap | Npcap servisi Running. dumpcap 5.0.0, `\Device\NPF_Loopback` bağlantı türü `NULL`. Ön kontrolde çalışan dumpcap 0. |
| Dedektör | `portscan_behavior` 1.0.0, gate `live_candidate`, MITRE T1046 |
| RAM | 4.142 MiB kullanılabilir, koşu öncesi 3.800 MiB. Lab kapısı ≥2.144 MiB, tercih ≥3 GiB. Kapı değiştirilmedi. |
| Diğer projeler | AFET360 (2 süreç) ve `C:\Proje` (Tauri/cargo) çalışıyordu; dokunulmadı. |
| İzin mekanizması | Kodda, izin oluşturma ve yakalama başlatma katmanlarında uygulanıyor. |

**Sürücüde koşu sırasında zorunlu tutulan koşullar:** Biri başarısız olsaydı koşu dururdu. 5 oturumun hepsi çalıştığı için her oturumda sağlanmış oldukları kesin.

- `verify_isolation()` her oturumdan önce PASS.
- dumpcap komut satırında `\Device\NPF_Loopback` var ve hiçbir `NPF_{GUID}` fiziksel aygıtı yok.
- Üç güvenlik reddi (hepsi 409; hiçbiri yakalama başlatmaz):
  - lab izni olmadan lab adaptörü,
  - fiziksel adaptöre lab izni,
  - lab adaptörüne fiziksel amaçlı izin.

## 3. Senaryolar ve sonuçlar

| # | Senaryo | Trafik | Oturum paketi | Sinyal / uyarı |
|---|---|---|---|---|
| 1 | **Medium** | 21001–21060 (60 kapalı port). Pencere başının 5 sn sonrasında başladı, ~12 sn sürdü. | 132 | 2 pencere → **1 uyarı (medium, tekrar 2)** |
| 2 | **High denemesi** | 22001–22100 için hedefte geçici dinleyici açıldı; 11 deneme/sn, 10'arlı parçalar halinde. | 432 | 1 pencere, 60 port → **1 uyarı (medium)** |
| 3 | N1 tek normal bağlantı | 18080'e 1 bağlantı + HTTP isteği | 12 | 0 / 0 |
| 4 | N2 yavaş portlar | 5 port, 3 sn aralık | 25 | 0 / 0 |
| 5 | N3 tekrarlı servis | 18443'e 10 bağlantı, 1,5 sn aralık | 113 | 0 / 0 |

**Karar sayaçları:**

| Kaynak | Sayaçlar |
|---|---|
| `lab_live` | alerted 1 · merged 1 · shadow 0 · abstained 0 · rate_limited 0 · suppressed 0 |
| `live` | tümü 0 |
| `offline_replay` | tümü 0 |

Negatif kontroller küçük ve kontrollü; bağımsız bir yanlış pozitif oranı (FPR) çalışması değildir.

### 3.1 Medium — PASS

| Alan | Değer |
|---|---|
| Uyarı | `2ca2b24d…` · `vertical_tcp_probe` · medium · güven 0,629 |
| Kaynak / gate | `lab_live` · `live_candidate` |
| İlk görülme | 12:46:45.001Z. Birinci penceredeki (12:46:40–50) ilk yoklama; tarama pencere başından 5 sn sonra başladı. |
| Son görülme | 12:47:00Z (ikinci pencerenin sonu) |
| Tekrar | 2. İkinci pencere 300 sn soğuma süresi içinde birleşti; `evidenceRefs` 2 pencere parmak izi içeriyor. |
| Gösterilen pencere | 12:46:50–12:47:00, **35 port**. Birleştirme kuralı: aynı önemde son pencere. |
| Koşullar | `distinct_probed_ports 35 ≥ 20 ✓` · `payload_answered_share 0 ≤ 0,2 ✓` |
| Kanıt örnekleri | 8 örnek, 12:46:55.73–12:46:57.18. Hepsi gösterilen pencerenin içinde. Bayrak SYN (`0x2`), hedef portlar 21053… |
| Olay | `37adc09f…` · "İzole sanal laboratuvar: … TCP port taraması" · origin `lab_live` |

**Pencere dağılımı:** Birinci pencerede 25 port, ikincide 35 port (toplam 60). Bu dağılım tasarlandığı gibi. Tekilleştirme ve soğuma gerçek paketlerle çalıştı: iki ayrı pencere ikinci bir uyarı açmadı.

### 3.2 Medium–high arası tekilleştirme

High denemesi ayrı bir oturumdu. Uç nokta maskeleri oturuma özgü olduğu için `dedupKey` değişti ve ayrı bir uyarı açıldı (`bebf96f9…`). Bu doğru davranış.

## 4. High — NOT VERIFIED

**Koşul:** Aynı 10 sn pencerede 100 farklı hedef port (`HIGH = 100`).

**Neden sağlanamadı:**

1. **Kapalı portla olmuyor.** Kapalı portta her bağlantı denemesi `CONNECT_WAIT` (0,2 sn) bekliyor. Bu yüzden lab tarayıcısı seri çalışırken en çok ~5 deneme/sn yapabiliyor. 100 port ≈ 20 sn sürer, yani tek pencereye sığmaz. Önceki kabulde de bu yüzden iki pencereye yayılmıştı.
2. **Açık dinleyiciyle sınıra dayanıyor.** Bu koşuda 100 port için hedefte geçici dinleyici açıldı. Bağlantı hemen kuruldu, ama her açık bağlantı el sıkışma ve kapanışla ~7 paket üretiyor.
   - 100 portu ≤10 sn'ye sığdırmak, ortalama ≥70 paket/sn ve anlık tepelerle 100 paket/sn sınırına dayanmak demek.
   - Sürücü, 10 portluk her parçadan önce son 1 saniyenin paket hızını ölçüp 95/sn'yi aşarsa taramayı kesecek şekilde yazılmıştı.
   - Uyarı penceresinde **60 port** görüldü. Pencere 12:47:20–30; örnekler 12:47:25.10–25.29, son port 22060.
   - Sonuç: tarama 6. parçadan sonra durdu. Pencerede 414 paket vardı, yaklaşık 5,3 sn'de, ortalama ~78 paket/sn.
3. **Durma nedeni çıkarım.** Sürücünün kesme nedeni ve ölçülen tepe hızı, koşunun kendi sonuç dosyasında olacaktı. O dosya yazılamadı (bölüm 9). Durma nedeni şuradan çıkarılıyor: tek diğer kesme koşulu (pencere taşması, 9,5 sn) 60 portta (~5,5 sn) oluşamaz.
4. **Sonuç:** Uyarı doğru biçimde **medium** kaldı. Güven 0,678; koşullar `60 ≥ 20` ve `0 ≤ 0,2`; reason "10 sn içinde tek hedefte 60 farklı TCP portu yoklandı".

**Eşik ve sınırlar değiştirilmedi; ikinci bir high denemesi yapılmadı.**

**High'ı sınırlar içinde doğrulamak için seçenekler (karar kullanıcının):**

| Seçenek | Nasıl | Tahmini paket hızı | Gerektirdiği |
|---|---|---|---|
| a | Kapalı portlara eşzamanlı (paralel, SYN→RST) yoklama. 100 port ~4 sn'de. | ~2 paket/port → ~50 paket/sn | Lab tarayıcısına yeni, sınırlı bir paralel yoklama işlevi ve onun testleri |
| b | Paket hızı sınırını açık bağlantılar için yükseltmek | — | Kullanıcı onayı; tercih edilmez |

## 5. Alarm ve olay zinciri — PASS

**Kanıt zinciri (API, her iki lab olayı için):**
`virtual_lab_capture → packet_header → lab_live_signal → lab_live_alert → incident`

| Kontrol | Sonuç |
|---|---|
| Uyarının oluştuğu an | Yakalama sürerken. Örnek: high uyarısı ve olayı 12:47:35 UTC; oturum 12:47:38'de durdu. |
| Olay | `77be7aec…`, origin `lab_live`, `is_synthetic: false`, kural `live_alert_escalation` 1.0.0 |
| Sinyal | `portscan_behavior.vertical_tcp_probe`, MITRE T1046, 8 kanıt kaydı |
| Olay zaman aralığı (high denemesi) | 12:47:20.304 → 12:47:30Z; uyarıyla aynı |
| Kanıt örnekleri | Kendi pencerelerinden geliyor; sınırlar dışında örnek yok. Uç noktalar oturuma özgü maskeli (`IPv4 peer · d84cde8c → IPv4 local · de6d74be`); ham IP yok. |
| Pencere parmak izi | `windowSha256` uyarıda ve arayüzde aynı |

## 6. SOC arayüzü — PASS (1 bulgu)

Arayüz: güncel kaynaktan internetsiz derlenmiş Windows-live production sunucusu, `127.0.0.1:47631`.

- Arayüz turu, koşunun kalıcı profilini **yakalama başlatmadan** yeniden yükleyen API (`127.0.0.1:47632`) üzerinde yapıldı.
- Ekrandaki tüm değerler gerçek API yanıtlarıyla karşılaştırıldı. Sahte ekran verisi üretilmedi.

### 6.1 Ekranlar

| Ekran | Görülen | Görüntü |
|---|---|---|
| Canlı Ağ İzleme › Sanal lab | Sekmeler: Canlı **0**, Sanal lab **2**, Offline replay **0**. Not: "İzole sanal laboratuvardan (Npcap loopback, 127.77.0.0/24) gerçek paketler. Fiziksel ağ değildir; asla canlı sayılmaz." | `01-live-sanal-lab-tab.jpg` |
| Uyarı kartı | Rozetler: Orta · reconnaissance · Canlı aday · Sanal lab · Yeni. Gösterilen: dedektör v1.0.0, ilk/son görülme (yerel saat), tekrar, maskeli uçlar, veri kalitesi. | `02-lab-alert-card.jpg` |
| Kanıt | Koşullar ✓, pencere parmak izi, maskeli başlık örnekleri #402–#414 | `03-lab-alert-evidence.jpg` |
| Analist işlemi | "İncelendi olarak işaretle", gerekçeyle. API: `acknowledged`, sürüm 2, geçmişte gerekçe kayıtlı. | `04-lab-alert-acknowledged.jpg` |
| Olay ayrıntısı | Rozetler: Yeni · Orta · Sanal lab (izole). Risk 40,0, kanıt gücü 68,00, gözlem aralığı 12:47:20–12:47:30 UTC, analist işlemleri. | `05-incident-detail.jpg` |
| Kanıt ve köken | Zaman çizelgesi ve zincir: Sanal lab yakalaması → Paket başlığı → Sanal lab sinyali → Sanal lab alarmı → Olay. 8/8 gözlem. | `06-incident-evidence-chain.jpg` |
| Tespitler | Toplam 10 sinyal: 8 laboratuvar kaynaklı sentetik seed + **2 Sanal lab (izole)**. Lab sinyalleri "Sanal lab (izole)", Orta, 0,68 / 0,61. | `07-detections-lab-signals.jpg` |
| Yörünge › Olay incelemesi | Lab olayı seçili. Uyarı: "Sanal lab (izole, fiziksel değil) — … uçlar oturuma özgü maskelidir; gerçek adres veya konum gösterilmez." | `08-orbital-lab-incident.jpg` |

### 6.2 Kaynak ayrımı

- Hiçbir ekranda lab uyarısı "canlı" olarak sayılmadı.
- API alarm toplamları: `live` 0, `lab_live` 2, `offline_replay` 0.

### 6.3 Bulgu: birleşen uyarı olaya yansımıyordu — FAIL → **düzeltildi**

**Koşuda gözlenen:** Medium uyarısı ikinci pencereyle birleşti; uyarıda `lastSeen` 12:47:00, tekrar 2. Bağlı olay `37adc09f…` ise `last_observed_at` alanında 12:46:50'de kaldı (birinci pencerenin son paketi).

`signal_count` 1 doğruydu: bir uyarı bir sinyale karşılık geliyor; tekrarlar uyarının `occurrences` alanında tutuluyor.

**Neden:** `AlertEngine` olay kancasını (`on_alert` → `LocalSocStore.ingest_live_alert`) yalnız uyarı ilk oluşturulduğunda çağırıyordu; `_merge` olayı hiç güncellemiyordu. Bu yüzden birleştirmeden sonra şunlar olaya taşınmıyordu:

- yeni pencere, `lastSeen`,
- daha yüksek önem (örneğin medium → high),
- metrikler ve kanıt örnekleri.

**Düzeltme (koşu sonrası):**

1. **`live_alerts.AlertEngine`** — yeni `on_merge` kancası. Birleştirmede çağrılıyor. Hata olursa uyarıya `incidentError` yazılıyor; mevcut `on_alert` davranışı aynen korunuyor.
2. **`soc_engine.LocalSocStore.refresh_live_alert`** — birleşen uyarıdan sinyali yeniden kuruyor:
   - Sinyal kimliği aynı kalıyor; analist inceleme durumu ve ilk tespit zamanı korunuyor.
   - Olaydaki üye kaydı, gözlem aralığı (ilk görülme en erken, son görülme en geç), puan ve önem güncelleniyor. Analistin el ile koyduğu önem korunuyor.
   - Zaman çizelgesine `merged: true` ve tekrar sayısı taşıyan bir `signal_observed` kaydı ekleniyor.
   - Önemi olay eşiğine yeni ulaşan bir uyarı olay açıyor.
   - Yazma hatasında sinyal ve olay eski haline döndürülüyor.
3. **`server.py`** — kanca `LabServer` içinde bağlandı.

**Yeni testler** (`test_live_alert_merge_incident.py`, 4 test):

- **Birleştirme olayı güncelliyor:**
  - Olayın son görülmesi uyarının `lastSeen` değerine eşit, ilk görülmesi değişmiyor.
  - Önem medium → high oluyor, üye kaydı ve metrikler (120 port) güncelleniyor.
  - Kanıt satırları yalnız uyarının güncel penceresinden geliyor.
  - Analist inceleme durumu korunuyor; zaman çizelgesinde tek bir birleştirme kaydı var.
  - Yeniden başlatmadan sonra da kalıcı.
- **Daha zayıf sonraki pencere** önemi düşürmüyor, yalnız son görülmeyi uzatıyor.
- **Yazma hatasında** geri alınıyor ve `incidentError` kaydediliyor.
- **Desteklenmeyen kaynak** reddediliyor; hiç alınmamış uyarı için işlem yapılmıyor.

**Kapsam:**

- Önceki testler değiştirilmedi.
- Tam backend paketi: **163 passed** (159 + 4).
- Canlı lab koşusu bu düzeltmeden sonra tekrarlanmadı. Düzeltme birim ve entegrasyon testleriyle doğrulandı.

## 7. DDoS Shadow kaynak ayrımı — PASS

| Kontrol | Sonuç |
|---|---|
| Lab kaynağı için shadow yeteneği | `lab_research_shadow` (`ddos_relative_window.SHADOW_CAPABILITY["lab_live"]`, `soc_contract`) |
| Shadow uyarısı / olayı | 0 (`shadow` listesi boş, `offline_replay` ve `live` sayaçları 0) |
| DDoS kaynaklı olay | Yok; lab olaylarının ikisi de PortScan |

**Sınırlama:** Koşu sırasındaki `ddosShadow` durum özeti (pencere sayıları), kaybolan sonuç dosyasındaydı. Bu ayrım bu yüzden kalıcı kayıtlardan, koddan ve hedefli testlerden doğrulandı (`test_soc_contract_and_live_windows.py`, `ddos-shadow.test.tsx`).

## 8. Kaynak tüketimi

| Ölçüm | Değer |
|---|---|
| Kullanılabilir RAM | ön kontrol 4.142 MiB · koşu öncesi 3.800 MiB (boş commit 3.227 MiB) |
| Lab kapısı | ≥2.144 MiB. Koşu kapıdan geçti; kapı değiştirilmedi. |
| Yakalama toplamı | 5 oturum, 714 paket (izin sınırı oturum başına 20.000) |
| Test süreçleri | Bir önceki ölçüm: API ~33 MiB, web sunucusu tepe ~121 MiB |

## 9. Sonuç dosyası kaybı ve kurtarma

**Ne oldu:**

- Sürücü, sonuçları yazarken bir gizlilik denetimi uyguluyor: lab dışı IPv4, adaptör GUID'i veya parola içeren bir çıktıyı reddediyor.
- Bu sürücü yalnız lab olaylarını değil, tüm olayları topladı. Profildeki sentetik seed verisi örnek adresler (`10.20.0.0/16`, `10.30.0.0/16`) içeriyordu.
- Denetim bu yüzden yazmayı **doğru biçimde reddetti**.
- Hiçbir veri dışarı yazılmadı; trafik ve yakalama bundan etkilenmedi.

**Kaybolan alanlar:** Oturum başına ölçülen tepe paket hızı, high'ın kesme nedeni ve koşu anındaki `ddosShadow` özeti.

**Kurtarma:**

- Sonuçlar profilin kalıcı kayıtlarından (izin oturumları, uyarılar, karar sayaçları, denetim kaydı) ve API'den yeniden çıkarıldı.
- Aynı denetimden geçirilerek `lab-final-results.json` dosyasına yazıldı.
- Sürücü düzeltildi: olaylar artık `origin == "lab_live"` ile filtreleniyor.
- Koşu tekrarlanmadı.

## 10. Güvenli kapanış — PASS

**Durdurulanlar:** Yalnız bu görevde başlatılan süreçler, PID ve komut satırı yeniden kontrol edilerek:

- lab sürücüsü (kendi sunucusu koşu sonunda kapandı)
- inceleme API'si (`review_api.py`)
- web sunucusu (`node server.js`)
- `timeout` sarmalayıcıları
- tarayıcı sekmesi

| Kontrol | Sonuç |
|---|---|
| `dumpcap` / `tshark` | 0 |
| 47631 / 47632 dinleyicisi | 0 |
| `127.77.*` dinleyicisi | 0 |
| Fiziksel adaptörde `127.77.*` | 0 |
| Wi-Fi | Up, 866,7 Mbps, ağ kategorisi Public (değişmedi) |
| AFET360 Python (2) ve `C:\Proje` süreçleri | Çalışmaya devam ediyor; dokunulmadı |
| Geçici derleme klasörü `.next-phase5c-300ac04ad2c3` | Silindi |
| Geçici profil ve tek kullanımlık test parolası | Silindi |

## 11. Testler

| Test | Sonuç |
|---|---|
| Hedefli Python: `test_virtual_lab`, `test_live_measurement`, `test_soc_contract_and_live_windows`, `test_readiness_and_showcase` | **39 passed** |
| Tam backend pytest | **163 passed** (159 + bulgu 6.3 için 4 yeni test) |
| İlgili Vitest: tespitler, olaylar, windows-live (canlı uyarılar, ddos-shadow, replay), orbital, health | **123 passed** (9 dosya) |
| Gerçek laboratuvar API zinciri | PASS (bölüm 3, 5) |
| SOC görsel kabulü | PASS (bölüm 6), 8 ekran görüntüsü |
| İzolasyon ve kaynak ayrımı | PASS |
| RAM sınırları | PASS |
| Güvenli kapanış | PASS |
| `graphify update .` | güncellendi |

**Kapsam:**

- Eşikler, güvenlik sınırları, ZIP'ler ve modeller değiştirilmedi.
- Ürün kodunda yalnız bulgu 6.3 düzeltildi: `live_alerts.py`, `soc_engine.py`, `server.py`.
- Yeni ZIP üretilmedi; commit/push yapılmadı.
- Yeni dosyalar: `docs/evidence/portscan-lab-final/`, `test_live_alert_merge_incident.py` ve bu rapor.

## 12. PASS / FAIL / BLOCKED / NOT VERIFIED

| # | Madde | Durum |
|---|---|---|
| 1 | Loopback izolasyon kanıtı (ön kontrol + her oturum öncesi) | PASS |
| 2 | Fiziksel Wi-Fi korumaları ve güvenlik retleri (3 × 409) | PASS |
| 3 | Npcap/dumpcap yalnız loopback | PASS |
| 4 | RAM kapısı (değiştirilmeden) | PASS |
| 5 | Medium canlı alarm (gerçek paket, yakalama sürerken) | PASS |
| 6 | High canlı alarm (100 port / 10 sn, ≤100 paket/sn) | **NOT VERIFIED** |
| 7 | Negatif kontroller N1, N2, N3 | PASS |
| 8 | Sinyal → uyarı → olay → kanıt zinciri | PASS |
| 9 | Kanıt örneklerinin kendi penceresinden gelmesi; `firstSeen` / `lastSeen` / koşullar / metrikler / açıklama tutarlılığı (uyarı düzeyinde) | PASS |
| 10 | Tekilleştirme ve soğuma (2 pencere → 1 uyarı) | PASS |
| 11 | Birleşen uyarının olay zaman aralığına yansıması | Koşuda **FAIL** → **düzeltildi** (4 test; canlı koşu tekrarlanmadı) |
| 12 | `lab_live` kökeni ve fiziksel `live` sayacının 0 kalması | PASS |
| 13 | DDoS lab Shadow = `lab_research_shadow`, 0 alarm / 0 olay | PASS (koşu anı özeti kayıp; kalıcı kayıt + test) |
| 14 | SOC arayüzü: Canlı Ağ İzleme, Tespitler, Olaylar, Kanıt, Yörünge, analist işlemi | PASS |
| 15 | Koşu sonuç dosyasının sürücü tarafından yazılması | FAIL → kurtarıldı (bölüm 9) |
| 16 | Güvenli kapanış | PASS |

**Sonuç:** AğNöbet, güncel kodla, izole loopback laboratuvarında gerçek paketlerden gerçek zamanlı PortScan alarmı (medium) üretiyor ve SOC zincirine doğru kaynakla (`lab_live`) bağlıyor.

- High önem yolu mevcut paket hızı sınırı içinde canlıda doğrulanamadı.
- Bu sonuç fiziksel Wi-Fi saldırı tespiti anlamına gelmez.
