# AğNöbet — İzole Sanal PortScan Laboratuvarı ve Gerçek Canlı Alarm Kabulü

**Tarih:** 2026-12-08 (UTC 12:34–12:41 arası koşu)
**Kabul türü:** `virtual_lab_validation`
**Kaynak etiketi:** `lab_live` — izole laboratuvar canlı yakalaması
**Dedektör:** `portscan_behavior` v1.0.0 (gate `live_candidate`)
**Kapsam dışı:** fiziksel Wi-Fi `live_verified` kabulü. Bu rapor böyle bir iddia üretmez; `liveVerified` alanı `false` kalmıştır.

Ham sonuçlar: [`docs/evidence/virtual-lab-portscan/lab-run-results.json`](../evidence/virtual-lab-portscan/lab-run-results.json)
Sürücü: [`docs/evidence/virtual-lab-portscan/run_lab.py`](../evidence/virtual-lab-portscan/run_lab.py)
Ekran görüntüleri: [`docs/evidence/virtual-lab-portscan/screenshots/`](../evidence/virtual-lab-portscan/screenshots/)

---

## 1. Sanallaştırma yöntemi

**İki ayrı sanal makine kullanılmadı.** Bu bilgisayarda uygun bir VM altyapısı yoktu:

| Seçenek | Durum |
|---|---|
| Hyper-V | Windows 11 Home Single Language; Hyper-V cmdlet'leri yok |
| Windows Sandbox | Kurulu değil, Home sürümünde yok |
| VirtualBox / VMware | Kurulu değil; indirme ayrı onay gerektirir |
| WSL / Docker ağları | Başka projelere ait; görev gereği kullanılmadı |

**Seçilen yöntem:** Windows loopback yığını üzerinde iki mantıksal uç noktası olan izole bir alt ağ (`127.77.0.0/24`):

- tarayıcı: `127.77.0.10`
- hedef: `127.77.0.20`, yalnız bu görevde açılan dinleyicilerle (18022, 18080, 18443, 20080)

Paketler TCP/IP yığını içinde teslim edilir ve hiçbir ağ adaptörüne ulaşmaz. Npcap'in loopback adaptörü (`\Device\NPF_Loopback`, bağlantı türü `NULL`) bu paketleri **gerçek olarak** yakalar.

Hiçbir yazılım indirilmedi ve hiçbir Windows özelliği etkinleştirilmedi.

**Sınırlama:** İki uç aynı işletim sistemi yığınını paylaşır. Bu nedenle bu kurulum, ayrı çekirdekli VM'ler arası trafiğin veya bir Wi-Fi sürücüsünün davranışını temsil etmez. Ayrı VM'li bir laboratuvar istenirse, gerekli indirme ve özellik etkinleştirmesi için ayrıca onay gerekir.

## 2. Mimari

```
virtual_lab.py (tarayıcı 127.77.0.10)
      │ TCP connect (en çok 25 deneme/s, en çok 100 port, en çok 60 s)
      ▼
LabTarget (127.77.0.20 dinleyicileri)          ← Loopback Pseudo-Interface 1
      │
Npcap \Device\NPF_Loopback ── dumpcap -y NULL -f "ip and host 127.77.0.20 and src/dst net 127.77.0.0/24"
      │ (NULL → Ethernet yeniden çerçeveleme, snaplen 118)
      ▼
Capture (lab=True, captureScope=isolated_virtual_lab)
      ▼
LiveIdsPipeline(source="lab_live") → portscan_behavior (10 s pencere + 5 s grace)
      ▼
AlertEngine (lab_live ayrı sayaç) → LocalSocStore.ingest_live_alert → olay "İzole sanal laboratuvar: …"
      ▼
SOC arayüzü: Canlı Ağ İzleme › "Sanal lab" sekmesi, Olay ayrıntısı, Tespitler
```

**İzin bağlama kuralları (kodda zorunlu):**

- Sanal lab adaptörü (`AGNOBET-VIRTUAL-LAB-LOOPBACK`) yalnız `virtual_lab_portscan` amaçlı izinle başlar.
- Bu amaç fiziksel bir adaptöre bağlanamaz.
- Fiziksel amaçlar da lab adaptörüne bağlanamaz.
- Kontroller hem izin oluşturma (`ConsentStore.create`) hem yakalama başlatma (`Capture.start`) katmanında tekrarlanır.

İzin limitleri: 30 dk, en çok 6 oturum, oturum başına 90 s, en çok 20.000 paket, ham PCAP yok.

## 3. İzolasyon kanıtı

`verify_isolation()` başlangıçta ve her yakalama oturumundan önce yeniden çalıştı: **6/6 PASS**.

| Kontrol (her iki lab IP'si için) | Gözlenen |
|---|---|
| Rota arayüzü | `Loopback Pseudo-Interface 1` (ifIndex 1) |
| Önek | `127.0.0.0/8` (lab ağını kapsıyor) |
| Sonraki atlama | `0.0.0.0` (ağ geçidi yok) |
| Arayüzde forwarding | `Disabled` |
| Lab adresi taşıyan fiziksel adaptör | 0 |

**Uygulama düzeyindeki korumalar:**

- `virtual_lab.py`, `127.77.0.0/24` dışındaki veya hedef olmayan her adresi `LabSafetyError` ile reddeder.
- Tarayıcı soketleri yalnız `127.77.0.10` adresine bağlanır.
- dumpcap BPF filtresi yalnız lab alt ağını geçirir.

**Canlı güvenlik retleri (hiçbiri yakalama başlatmadı):**

| Deneme | Sonuç |
|---|---|
| Lab adaptörünü lab izni olmadan başlatma | 409 `lab_consent_required` |
| Fiziksel Wi-Fi adaptörüne lab izni oluşturma | 409 `interface_not_allowed` |
| Lab adaptörüne fiziksel amaçlı (`portscan_lab`) izin | 409 `interface_not_allowed` |

Hiçbir aşamada fiziksel adaptörde yakalama başlatılmadı. Her oturumda dumpcap komut satırında `\Device\NPF_Loopback` vardı ve hiçbir `NPF_{GUID}` aygıtı yoktu. Test sonrasında hiçbir adaptörde `127.77.*` adresi kalmadı. Wi-Fi bağlantısı ve ağ kategorisi değişmedi.

## 4. Yakalama sonucu (7 kontrol)

İlk oturum yalnız yakalamayı doğruladı: 18080'e 3 normal bağlantı yapıldı ve tarama yapılmadı.

| # | Kontrol | Sonuç |
|---|---|---|
| 1 | Lab adaptörü keşfedildi ve hazır (dumpcap `-L` → `NULL`) | PASS |
| 2 | dumpcap: `NPF_Loopback`, `-y NULL`, lab filtresi, fiziksel aygıt yok | PASS |
| 3 | Gerçek paket görüldü: 36 TCP paketi; ayrıştırılan 36, IP olmayan 0, eksik taşıma başlığı 0, zaman damgası geri gitmesi 0 | PASS |
| 4 | Uç noktalar oturuma özgü maskeli (`IPv4 local · …`, `IPv4 peer · …`), yerel/karşı uç ayrımı doğru, ham IP arayüzde yok | PASS |
| 5 | `captureScope = isolated_virtual_lab`, pipeline kaynağı `lab_live` | PASS |
| 6 | İzin limitleri uygulandı: `grantedSeconds` 90, `maxPackets` 20.000, amaç `virtual_lab_portscan` | PASS |
| 7 | Durdurma sonrası durum `stopped`, kalan dumpcap 0, `capture.session_end` denetim kaydı var | PASS |

Bu oturumda sinyal ve uyarı oluşmadı.

## 5. Pozitif ve negatif testler

Her senaryo aynı izin altında **ayrı bir oturumda** çalıştı; toplam 5 oturum (sınır 6).

| Senaryo | Trafik | Paket | Sinyal | Uyarı |
|---|---|---|---|---|
| **Pozitif** | 20001–20100 (100 port), TCP connect, 25 deneme/s hedefi; 1 açık port (20080) | 216 | 2 pencere | **1 uyarı** (2 pencere birleştirildi) |
| N1 tek normal bağlantı | 18080'e 1 bağlantı + HTTP isteği | 12 | 0 | 0 |
| N2 yavaş portlar | 5 port, 3 s aralık (3 açık, 2 kapalı) | 25 | 0 | 0 |
| N3 tekrarlı normal bağlantı | 18443'e 10 bağlantı, 1,5 s aralık | 116 | 0 | 0 |

**Pozitif testin zamanlaması:**

- Tarama 12:35:10.30'da başladı ve 12:35:30.59'da bitti.
- Plan ~4 s idi. Kapalı portlarda bağlantı denemesi 0,2 s bekleme süresine takıldığı için gerçek hız ~5 deneme/s oldu (ortalama ~10,7 paket/s). Paket hızı sınırı (100/s) aşılmadı; 60 s sınırının da altında kalındı.
- Bu nedenle portlar iki 10 saniyelik pencereye yayıldı: 12:35:10–20 aralığında 48 port, 12:35:20–30 aralığında 50 port.
- Pencere başına 100 port gerektiren **`high` önem yolu canlıda denenmiş olmadı**. Uyarı `medium` (güven 0,654) olarak oluştu.
- Pozitif test kuralı tek denemeye izin verdiği için yeniden koşulmadı.

Negatif kontroller küçük ve kontrollüdür. **Bağımsız bir yanlış pozitif oranı (FPR) değerlendirmesi değildir.**

## 6. Alarm ve olay sonucu

**Uyarı:**

| Alan | Değer |
|---|---|
| Kaynak | `lab_live` |
| Dedektör / sürüm | `portscan_behavior` 1.0.0 |
| Kural | `vertical_tcp_probe` |
| Önem / güven | medium / 0,654 |
| Durum | `liveVerified: false`, `isSynthetic: false` |
| Gate | `live_candidate` |
| MITRE | T1046 |
| Koşullar | `distinct_probed_ports 48 ≥ 20`, `payload_answered_share 0 ≤ 0,2` |
| Veri kalitesi | `ok`, bayrak yok |
| Kanıt etiketleri | `captureScope: isolated_virtual_lab`, `acceptanceKind: virtual_lab_validation`, `network: npcap_loopback_127.77.0.0/24`, `physicalNetwork: false` |
| Tekrar | 2 (ikinci pencere 300 s soğuma süresi içinde birleştirildi; `evidenceRefs` 2 pencere özeti içeriyor) |

**Gerçek zamanlılık:**

- İlk pencere 12:35:20'de kapandı.
- Uyarı ve olay 12:35:25.327'de oluştu: pencere sonu + 5 s grace + 0,33 s.
- Bu an taramanın başlangıcından ~15 s sonra ve **yakalama durdurulmadan önce**dir.
- `alertsBeforeStop.total = 1`.

**Olay:**

- Başlık: "İzole sanal laboratuvar: IPv4 peer · cefe5d5e kaynağından TCP port taraması".
- Kural `live_alert_escalation`, önem medium, risk 40, kanıt gücü 65.

**Kanıt zinciri:**

```
virtual_lab_capture → packet_header → lab_live_signal → lab_live_alert → incident
```

- `log_file`: `virtual-lab-ring-buffer`.
- 8 paket başlığı gözlemi var; her birinin `record_sha256` değeri kayıtlı.

**Kaynak ayrımı:**

| Kaynak | Uyarı sayısı |
|---|---|
| `live` | **0** |
| `lab_live` | 1 |
| `offline_replay` | 0 |

Önceki `offline_replay`, `lab_simulation` ve `is_synthetic` kayıtları değiştirilmedi.

**Analist işlemi:**

- Analist rolüyle arayüzden durum `acknowledged` yapıldı (sürüm 1 → 2).
- Geçmiş kaydı: `new/alert_engine → acknowledged/analyst`.
- Denetim kaydı `alert.status success`.

**Denetim günlüğü özeti:**

| Eylem | Sayı |
|---|---|
| `capture.consent` | 1 |
| `capture.start` | 5 |
| `capture.stop` | 5 |
| `capture.session_end` (hepsi `user_stopped`) | 5 |
| `auth.login` | 3 |
| `alert.status` | 1 |

### Bulunan kusurlar (saklanmadı)

1. **Kanıt örnekleri pencereye bağlı değil (FAIL, dedektör kanıt doğruluğu).**
   - `LiveIdsPipeline.samples()` ring buffer'daki son 8 eşleşen paketi alıyor ve pencere sınırı uygulamıyor.
   - Sonuç: 12:35:10–20 penceresinin (paket 1–95) uyarısı, sonraki pencereden 12:35:23–24 tarihli #129–#143 paketlerini örnek olarak taşıyor.
   - Pencere SHA-256 özeti doğru pencereyi gösteriyor; arayüzdeki "maskelenmiş başlık örnekleri" ise göstermiyor.
   - **Düzeltildi (koşu sonrası):** `LiveIdsPipeline.emit()` örnekleri artık sinyalin kendi zaman penceresi ve `packetIndexRange` aralığıyla sınırlayarak seçiyor. Kural yedi dedektörün hepsinde geçerli.
   - Regresyon testi: `test_evidence_samples_come_only_from_their_own_window`. Laboratuvar temposu (98 port, 0,2 s aralık, iki pencere) yeniden üretiliyor; test eski kodda başarısız, yenisinde geçiyor.
2. **Birleştirmede alanlar tutarsız (FAIL, küçük).**
   - `_merge` yalnız `metrics` alanını güncelliyor (50 port).
   - `conditions`, `reason` ve `window` ilk pencereyi (48 port) göstermeye devam ediyor.
   - **Düzeltildi (koşu sonrası):** Birleştirmede uyarı tek ve tutarlı bir pencere gösteriyor. Aynı veya daha yüksek önemli pencere geldiğinde önem, güven, pencere, metrikler, koşullar, açıklama, veri kalitesi ve kanıt birlikte güncelleniyor. Daha zayıf pencere yalnız tekrar sayısını, `lastSeen` ve `evidenceRefs` alanlarını artırıyor.
   - Regresyon testleri: `test_merged_alert_describes_one_coherent_window`, `test_weaker_later_window_does_not_overwrite_the_strongest_one`.
3. **DDoS shadow bu koşuda devre dışıydı (NOT RUN).**
   - Kaynak ağacında CICIDS değerlendirme dosyası olmadığı için `flow_features` kapalıydı, bu yüzden `ddosShadow = null`.
   - Risk: paketli sürümde `DdosShadowDetector(source="live")` sabit kodlu. Lab oturumlarında shadow pencereleri `live` olarak etiketlenebilir.
   - Shadow uyarı üretmez, ama kaynak etiketi düzeltilmeli.

## 7. SOC ekran görüntüleri

| Dosya | İçerik |
|---|---|
| `01-live-ids-sanal-lab-tab.jpg` | Canlı IDS sekmeleri: CANLI 0 · Sanal lab 1 · OFFLINE REPLAY 0; "Fiziksel ağ değildir; asla canlı sayılmaz" notu |
| `02-lab-alert-card.jpg` | Uyarı kartı: Orta · Canlı aday · Sanal lab · Yeni, tekrar 2, veri kalitesi ok |
| `03-lab-alert-evidence.jpg` | Koşullar, pencere parmak izi, örnek başlıklar (Bulgu 1 görünür) |
| `04-lab-alert-acknowledged.jpg` | Analistin durum değişikliğinden sonra "İncelendi" rozeti |
| `05-incident-detail.jpg` | Olay ayrıntısı: "İzole sanal laboratuvar: …", risk 40, kanıt gücü 65 |
| `06-incident-evidence-chain.jpg` | Kanıt zinciri: İzole sanal lab yakalaması → Paket başlığı → Sanal lab sinyali → Sanal lab alarmı → Olay |
| `07-orbital-incident-empty.jpg` | Yörünge: olay listede seçili ama 0 uç ve 0 ilişki |
| `08-detections-lab-signal.jpg` | Tespitler tablosu: "TCP port taraması (izole sanal laboratuvar alarm)" satırı |

**Arayüz bulguları:**

- **Yörünge (FAIL, önceden var olan sınırlama):** `visualization_observations` yalnız çevrimdışı motor olaylarını (`self.events`) kullanıyor. Canlı veya lab eskalasyonlarının gözlemleri bu görünümde hiçbir zaman görünmez. Lab'e özgü değil.
- **Tespitler (FAIL, küçük):** Lab sinyalinin satırında köken rozeti yok; sentetik kayıtlarda "Laboratuvar / sentetik" rozeti var. Özet kartı "8 Laboratuvar kaynaklı · 0 Gerçek kayıtlardan" diyor; lab sinyali gerçek kayıt sayılmıyor, ki bu doğru. Etiket yalnız başlıkta.
- **Canlı yakalama kartı (FAIL, küçük):** Sayfa açıklaması "Bu bilgisayarın Wi-Fi arayüzündeki IP trafiği" diyor. Durum kartında `captureScope` için bir lab rozeti yok. Ayrıca "stopped" durumu çevrilmemiş ve dar görünümde satırdan taşıyor.

Arayüz, production build yerine `next dev` ile sunuldu (bkz. Bölüm 12). Ayrı build dizini `.next-phase5c-1ab0712d2026` kullanıldı. Arka uç bağlantısı rozeti "Kısıtlı" gösterdi; bu kontrol edilmedi.

## 8. Dedektör kabul düzeyi

| Seviye | Durum |
|---|---|
| `offline_replay` kabulü | Önceden var (değişmedi) |
| **`virtual_lab_validation`** | **Kısmi PASS:** gerçek paketlerden canlı algılama, gerçek zamanlı uyarı, olay ve kanıt zinciri, kaynak ayrımı ve 3 negatif kontrol başarılı. `medium` yolu doğrulandı; `high` yolu doğrulanmadı. Koşuda görülen kanıt örneği ve birleştirme kusurları sonradan düzeltildi ve birim testiyle doğrulandı; canlı koşu tekrarlanmadı. |
| `live_verified` (fiziksel Wi-Fi) | **Verilmedi.** Gate `live_candidate` olarak kalıyor; `liveVerified: false`. |

Bu koşu otomatik olarak hiçbir gate'i yükseltmedi. Diğer dedektörlerin gate'leri değişmedi (birim testiyle doğrulandı).

## 9. Kaynak kullanımı

- **Başlangıç engeli:** İlk ölçümde boş RAM 1.801–1.827 MiB'ti. Yakalama için gereken pay `HOST_RESERVE` 2 GiB + 96 MiB olduğundan laboratuvar bekletildi; eşik atlanmadı. Belleği başka bir projenin `rustc` süreci (~1,6 GiB) tutuyordu ve o sürece dokunulmadı. Süreç bitince boş RAM 3,5 GiB'a çıktı ve koşu başladı.
- **Koşu sırasında:** Boş RAM 3.794 ile 2.636 MiB arasında, boş commit 4.4–5.5 GiB arasında kaldı. `resource_pressure` reddi olmadı.
- **Trafik:** Pozitif testte ortalama ~10,7 paket/s; 100 paket/s sınırının çok altında.
- **Ek süreçler:** Bir Python süreci (API ve lab), bir dumpcap süreci (oturum başına) ve yalnız UI aşamasında bir Next dev sunucusu. VM oluşturulmadı.

## 10. Temizlik

| Kaynak | İşlem | Doğrulama |
|---|---|---|
| Lab API (127.0.0.1:47632) | `POST /windows/shutdown` (204) | Port kapalı, sürücü `SERVER_STOPPED` |
| Lab hedef dinleyicileri (18022/18080/18443/20080) | Bağlam yöneticisi kapattı | Dinleyen yok |
| dumpcap | Her oturumda durduruldu | Kalan 0 |
| Next dev sunucusu (47631) | Görev ve alt node süreçleri durduruldu | Port boş; bu göreve ait node/python süreci kalmadı |
| Geçici profil `%LOCALAPPDATA%\AgNobet\professional-soc-live\virtual-lab-portscan-20261208` (UI test kimlik bilgileri dahil) | Silindi | Yok |
| Build dizini `apps/web/.next-phase5c-1ab0712d2026` | Silindi | Yok |
| Tarayıcı paneli sekmesi | Kapatıldı; görünüm boyutu sıfırlandı | — |

**Dokunulmayanlar:**

- Diğer profiller ve `.next-phase5c-*` dizinleri.
- Docker, WSL, AFET360 ve diğer projeler.
- Güvenlik duvarı ve antivirüs.
- Wi-Fi yapılandırması.
- Önceki 30 dakikalık ölçüm dosyaları.

Yeni Windows ZIP'i üretilmedi. Commit veya push yapılmadı.

## 11. Kalan fiziksel Wi-Fi kabulü

Bu laboratuvar aşağıdakileri **kanıtlamaz**:

- Wi-Fi sürücüsü ve Npcap'in fiziksel adaptörde aynı taramayı eksiksiz görmesi. Monitor modu yok; yalnız bu bilgisayarın kendi trafiği görülür.
- Gerçek ağ gecikmesi ve kayıp altında 10 s pencere ve 5 s grace davranışı.
- Gerçek ortam trafiğiyle karışık tarama altında yanlış pozitif ve yanlış negatif oranı.
- `high` önem yolu (pencere başına ≥100 port).

**`live_verified` için önerilen sonraki adım:**

- Kullanıcının sahibi olduğu, izole bir fiziksel ağ kullanılmalı: kendi yönlendiricisi ve kendi test cihazı. Kafe ağı uygun değil.
- Açık yazılı izinle, `portscan_lab` amaçlı tek bir oturum açılmalı.
- Bunun öncesinde DDoS shadow kaynak etiketi düzeltilmeli. Bulgu 1 ve 2'nin düzeltmeleri canlı koşuda da doğrulanmalı.
- Kapalı portlarda bekleme süresi kısaltılmalı (örneğin 0,05 s), böylece `high` yolu tek pencerede denenebilir.

## 12. PASS / FAIL / BLOCKED / NOT RUN tablosu

| # | Madde | Sonuç | Not |
|---|---|---|---|
| 1 | Salt-okunur ortam incelemesi | PASS | VM altyapısı yok, Docker kapalı, WSL çalışmıyor |
| 2 | İki ayrı VM ile laboratuvar | NOT RUN | Hyper-V/Sandbox yok; indirme ve özellik etkinleştirme için onay istenmedi |
| 3 | İzole loopback laboratuvarı kurulumu | PASS | `127.77.0.0/24`, Npcap loopback |
| 4 | İzolasyon doğrulaması (her taramadan önce) | PASS | 6/6 |
| 5 | Güvenlik retleri (izin ve adaptör bağlama) | PASS | 3/3 → 409 |
| 6 | Kaynak bütçesi | PASS | İlk denemede eşik altındaydı (BLOCKED); RAM serbest kalınca geçti, eşik atlanmadı |
| 7 | Yakalama doğrulaması (7 kontrol) | PASS | 7/7 |
| 8 | Pozitif tarama algılandı | PASS | 100 port, 2 pencere, 1 uyarı |
| 9 | `high` önem yolu canlıda | NOT RUN | Tarama 20 s'ye yayıldı, pencere başına ~50 port |
| 10 | Gerçek zamanlı uyarı (durdurmadan önce) | PASS | Pencere sonu + 5,33 s |
| 11 | N1 tek normal bağlantı | PASS | 0 sinyal |
| 12 | N2 yavaş portlar | PASS | 0 sinyal |
| 13 | N3 tekrarlı normal bağlantı | PASS | 0 sinyal |
| 14 | Kaynak etiketi `lab_live`, `live` = 0 | PASS | |
| 15 | Olay ve kanıt zinciri | PASS | 5 adımlı lab zinciri |
| 16 | Analist durum değişikliği | PASS | acknowledged, v2, denetim kaydı |
| 17 | Kanıt örneklerinin pencereye bağlılığı | FAIL → düzeltildi | Bulgu 1; birim testiyle doğrulandı, canlı lab koşusu tekrarlanmadı |
| 18 | Birleştirmede conditions/reason tutarlılığı | FAIL → düzeltildi | Bulgu 2; birim testiyle doğrulandı |
| 19 | DDoS shadow (lab oturumunda 0 uyarı) | NOT RUN | `flow_features` kapalı; kaynak etiketi riski |
| 20 | SOC: Sanal lab sekmesi, uyarı, olay | PASS | Görüntü 01–06 |
| 21 | SOC: Yörünge topolojisi | FAIL | Canlı/lab gözlemleri gösterilmiyor (önceden var) |
| 22 | SOC: Tespitler köken rozeti / Canlı kart lab rozeti | FAIL | Küçük arayüz eksikleri |
| 23 | Production frontend build | BLOCKED | Google Fonts'a erişilemedi (çevrimdışı ağ); `next dev` ile doğrulandı |
| 24 | Arka uç testleri | PASS | Koşu sırasında 119; düzeltmelerden sonra 122 passed (3 yeni regresyon testi) |
| 25 | Frontend testleri | PASS | Vitest 597/597, ESLint 0 uyarı, tsc temiz |
| 26 | Temizlik | PASS | Yalnız görev kaynakları silindi |
| 27 | Fiziksel Wi-Fi `live_verified` | NOT RUN | Kapsam dışı; Bölüm 11 |
