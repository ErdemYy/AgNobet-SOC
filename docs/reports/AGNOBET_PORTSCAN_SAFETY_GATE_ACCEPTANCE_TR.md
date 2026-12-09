# AğNöbet — High PortScan Lab Güvenlik Kapısı ve Son Hazırlık

**Tarih:** 2026-12-09
**Tür:** Yalnız kod ve deterministik test.

- **Ağ trafiği, tarama ve yakalama yok.** Bu görevde lab soketi açılmadı, dumpcap başlatılmadı.
- Testlerde yalnız mevcut test düzeninin kullandığı `127.0.0.1` HTTP sunucusu ve sahte dumpcap kullanıldı.

**Dayanak:**

- `AGNOBET_PORTSCAN_FINAL_READINESS_TR.md`
- `virtual_lab.paced_connect_probe`

## Kısa cevaplar

| Soru | Cevap |
|---|---|
| Paket hızı nasıl ölçülüyor? | Lab yakalamasının kendi paket sayacından (`Capture.packets`), her bağlantı denemesinden önce ve her döngüde okunan zaman–sayaç örnekleriyle. Bölüm 1.2. |
| Hangi koşulda test otomatik duruyor? | Aşağıdaki durumlardan biri olursa: 1 sn'lik pencerede 95 paketten fazlası sayıldığında; sayaç okunamazsa, geçersizse veya geri giderse; denemeler başladığı halde sayaç 1 sn boyunca artmazsa. Bunlara 60 sn sınırı ve lab dışı her hedef de eklenir. Kalibrasyon yapılmadan tarama hiç başlamaz. Bölüm 1.3. |
| High mevcut sınırlarla hâlâ mümkün mü? | **Evet, deterministik modelde.** 100 port 20 deneme/sn hızla ~5 sn sürüyor. Ölçülen tepe beklenen durumda ≤42, en kötü durumda ≤84 paket/sn; ikisi de 95 kesme eşiğinin altında. Koruma High'ı engellemiyor. Gerçek ortamda doğrulanmadı. |
| Testler kararlı mı? | **Evet, bu görevde.** Tam backend paketi temiz kodda 15/15, yük altında hedefli testler 10/10 geçti. Önceki adsız hata yeniden üretilemedi. "Düşük RAM" açıklaması kodla çürütüldü. Bölüm 3. |
| Gerçek lab için yeni izinler | Bölüm 6 |

---

## 1. Paket hızı koruması

### 1.1 95 paket/sn otomatik durdurma neden kalkmıştı?

**Nereden geliyordu:**

- Bu kural ürün kodunda değil, **lab koşu sürücüsünde** vardı (`docs/evidence/portscan-lab-final/run_lab_final.py`).
- 12-09 koşusunda High için açık dinleyici yöntemi kullanıldı ve tarama 10 portluk parçalara bölündü.
- Her parçadan önce API üzerinden son 1 saniyenin paket hızına bakılıyordu; 95/sn aşılırsa tarama kesiliyordu.

**Nasıl kalktı:**

- Bir önceki hazırlık görevinde High senaryosunu `paced_connect_probe` yöntemine geçirirken bu parça arası kesmeyi sürücüden ben kaldırdım.
- Gerekçem, hızın zaten takvimle (20/sn × en çok 4 paket = 80/sn) sınırlandığıydı.
- İzleyici yalnız tepe değeri **kaydetmek** için kaldı. Bunu hazırlık raporunda belirtmiştim.

**Bu bir zayıflıktı:**

- Takvim sınırı **bir varsayıma** dayanıyor: deneme başına en çok 4 paket.
- Gerçekte daha fazla paket oluşursa (yeniden iletimler, başka lab trafiği) hiçbir şey taramayı durdurmazdı.
- Bu görevde kesme kuralı geri getirildi ve güçlendirildi:
  - artık yoklama işlevinin içinde,
  - zorunlu,
  - her bağlantı denemesinden önce kontrol ediliyor.

### 1.2 Ölçüm

`virtual_lab.PacketRateGuard`:

| Konu | Uygulama |
|---|---|
| Kaynak | Lab yakalamasının kümülatif paket sayacı (`Capture.packets`). Bu sayaç, dumpcap'in `\Device\NPF_Loopback` üzerinden lab filtresiyle verdiği her paketi sayar. Gerçek ölçüm, varsayım değil. |
| Örnekleme | `check()` her bağlantı denemesinden hemen önce ve yoklama döngüsünün her turunda (≤5 ms) çağrılıyor. Her çağrıda (monotonik zaman, sayaç) örneği alınıyor. |
| Pencere | Son 1 sn. "Şimdiki sayaç − en az 1 sn önceki en yeni örnek" hesaplanıyor. Bu, son 1 saniyede sayılan paketlerin üst sınırı; daha uzun bir süreye yayılmış ortalama değil. |
| Kalibrasyon | Taramadan önce bilinen tek bir lab bağlantısı yapılıyor (18080, ~12 paket). Sayaç ≤1 sn içinde artmalı; gecikme kaydediliyor. Artmazsa ölçüm güvenilmez sayılıyor ve tarama başlamıyor. |

### 1.3 Durma koşulları

Tetiklenince koruma kalıcı olarak kapanır. O andan sonra **yeni bağlantı denemesi başlamaz** ve açık soketlerin hepsi kapatılır. Kapalı porta yapılmış ve henüz cevaplanmamış bir connect, kapatılınca ek paket üretmez.

| Neden | Koşul |
|---|---|
| `pps_limit` | 1 sn'lik pencerede **>95** paket (sert sınır 100/sn; 5 paketlik pay örnekleme aralığı için) |
| `measurement_error` | Sayaç okunamıyor |
| `measurement_invalid` | Sayaç tamsayı değil, negatif, ya da zaman geri gidiyor |
| `counter_regressed` | Sayaç azaldı (oturum yeniden başlamış veya başka bir yakalama) |
| `measurement_silent` | Bağlantı denemeleri başladı ama sayaç 1 sn boyunca hiç artmadı: yakalama taramayı görmüyor, hız bilinmiyor |
| `measurement_unverified` | Kalibrasyon yapılmamış veya başarısız. Tarama **hiç başlamaz**. |
| `max_seconds` | 60 sn (sürücüde High için 9 sn) |

**Bağlayıcı kurallar (kodda):**

- `paced_connect_probe` için koruma **zorunlu** (`guard` anahtar argümanı). `PacketRateGuard` dışında bir nesne kabul edilmiyor; benzer arayüzlü sahte bir nesne de reddediliyor.
- Koruma ancak kalibre edilmiş ve sağlıklıysa tarama başlıyor.
- Eşikler yalnız sıkılaştırılabiliyor; daha gevşek bir değer verilirse `LabSafetyError` oluşuyor:
  - kesme eşiği ≤95,
  - pencere 1–2 sn,
  - sessizlik süresi ≤1 sn,
  - kalibrasyon gecikmesi ≤1 sn.

### 1.4 Korunan ve sıkılaşan sınırlar

| Sınır | Durum |
|---|---|
| Zamanlanmış yoklama hızı | **20 deneme/sn** (`PACED_MAX_CONNECTS_PER_SECOND`). Önceki görevde 25'e izin veriliyordu; 20'ye sıkılaştırıldı. |
| Port / süre | ≤100 port, ≤60 sn (değişmedi) |
| Adresler | Hedef yalnız `127.77.0.20`. Soket yalnız `127.77.0.10` adresine bağlanıyor. **Yeni:** bağlantıdan sonra soketin gerçek adresi okunuyor; tarayıcı adresi değilse soket kapatılıyor ve `LabSafetyError` oluşuyor. |
| Yakalama | Yalnız Npcap Loopback, lab BPF filtresi. Sürücüde her oturumdan önce izolasyon kontrolü yapılıyor ve dumpcap'in yalnız loopback'te olduğu doğrulanıyor (değişmedi). |
| Seri `tcp_connect_probe` | Değişmedi (25 deneme/sn, mevcut testleri aynı) |

### 1.5 Koruma dedektörü engelliyor mu?

Hayır:

- Koruma paket düşürmüyor ve yakalamaya müdahale etmiyor; yalnız **yeni deneme başlatmayı** durduruyor.
- 20/sn hızda ölçülen tepe beklenen durumda ≤42, en kötü durumda ≤84 paket/sn; 95'in altında.
- Kalibrasyon trafiği pencere sınırı beklenmeden önce yapılıyor, tarama penceresine girmiyor.
- 100 portun hepsi denenip ~5 sn'de bitiyor.

Eşik gevşetilmedi.

## 2. Bellek koruması

| Gereksinim | Uygulama | Kanıt |
|---|---|---|
| RAM kapısı değişmedi | 2 GiB host + 1 GiB commit rezervi; yakalama için `reserve(96)` | Mevcut test + yeni test |
| RAM yetersizken lab başlamıyor | `POST /windows/live/start` önce `reserve(96)` çağırıyor, sonra yakalamayı başlatıyor | **Yeni HTTP testi:** RAM kapının 50 MiB üzerindeyken geçerli lab izniyle başlatma isteği → `resource_pressure`. `Capture.start` ve dumpcap hiç çağrılmıyor; izin oturumu harcanmıyor (`sessionsUsed` 0). |
| Başlatmadan hemen önce yeniden kontrol | Sunucu her başlatma isteğinde anlık ölçüm alıyor. Sürücü ayrıca her oturumdan önce `snapshot()` ile ölçüp kapı altındaysa `memory_gate` ile duruyor. | Test, ölçümün başlatma anında alındığını doğruluyor |
| Başka projelerin süreçleri | Hiçbir kod yolu başka süreçlere dokunmuyor. Bu görevde yalnız kendi test süreçlerim çalıştı. Yük testindeki 4 geçici CPU süreci benimdi ve kapatıldı (kalan 0). | — |

**Anlık RAM durumu:** Görev sırasında 5,4–5,6 GiB kullanılabilirdi; kapı (2.144 MiB) geçilirdi. Değer dalgalandığı için gerçek koşuda yeniden ölçülecek.

## 3. Test istikrarı

**Kanıt dosyaları:** `docs/evidence/test-stability/`

| Dosya | İçerik |
|---|---|
| `run_stability.sh` | Tekrarlı koşu betiği |
| `*/run-N.log` | Her koşunun çıktısı |
| `*/run-N.xml` | JUnit sonuçları |
| `*/summary.txt` | Koşu başına RAM ve sonuç özeti |

| Seri | Kod | Sonuç |
|---|---|---|
| `baseline` 1–5 | Bu görevden önceki kod (önceki hazırlık raporunun ilk koşudaki hatayı gördüğü kod) | **5/5 geçti** (177/177) |
| `baseline` 6–8 | **Kirli:** Ben `virtual_lab.py` dosyasını değiştirmiş ama testleri henüz uyarlamamıştım | 3 koşuda aynı 7 test başarısız; hepsi `test_virtual_lab_paced_probe.py` (eksik `guard` argümanı). Kararsızlık değil, düzenleme penceresi. |
| `final` 1–10 | Son kod | **10/10 geçti.** 1–3. koşular 192 test; 4–10. koşular 194 test (kapalı olay testi seri sırasında eklendi). |
| `stress` 1–10 | Son kod, kendi 4 CPU yükü sürecim altında (16 çekirdek). Zamana bağlı dosyalar: `test_local`, `test_client_disconnect`, `test_live_measurement`, `test_virtual_lab`, `test_source_integrity`, `test_readiness_and_showcase`, `test_worker_recovery`. | **10/10 geçti** (63/63) |

### Zamana veya rastlantıya bağlı testler (statik inceleme)

| Test | Bağımlılık | Pay |
|---|---|---|
| Yakalama testleri (`worker.join(5)`) | İş parçacığının 5 sn içinde bitmesi | Testlerin en uzunu 1,96 sn sürdü; pay ≥2,5× |
| `test_client_disconnect` | 5 sn içinde durumun görülmesini bekleme | En çok 0,23 sn |
| `test_local::test_ml_10_windows_job_memory_ceiling` | Alt süreç, 7 sn `communicate` zaman aşımı | Hızlı; ağır yükte risk teorik |
| `test_virtual_lab_paced_probe`, `test_virtual_lab_rate_guard` | Sahte saat | **Deterministik** |
| Rastgelelik | Test kodunda `random` yok. `secrets` maskeleme anahtarları üretiyor, ama testler maskeli değerin kendisine bakmıyor. | — |

### Önceki adsız hata hakkında

- **Yeniden üretilemedi:** 15 temiz ve 10 yük altı koşu.
- **"Düşük RAM" açıklamamı geri alıyorum.** Kod incelemesi bunu desteklemiyor:
  - Gerçek RAM kapısına bağlı tek yol `LabServer.reserve` / `model_runtime`; onu kullanan testler `snapshot` değerini sahte değerle değiştiriyor.
  - Gerçek paket replay testi kapıyı hiç çağırmıyor (`lambda _stage: None`).
  - `test_ml_10`, sistem RAM'ine değil Windows Job sınırına (256 MiB) bağlı.
- **Kalan olası neden (doğrulanmadı):** O anda makine yoğundu (başka projenin derlemesi, tarayıcı). Bu yüzden zamana bağlı bir test, özellikle alt süreç başlatan `test_ml_10` veya bir `join(5)`, zaman aşımına uğramış olabilir.
- Eski testlerin hiçbiri silinmedi veya devre dışı bırakılmadı.

## 4. SOC olay bütünlüğü

**Yeni test** `test_closed_incident_integrity.py` (2 test):

- **Kapalı olay değişmiyor:** Olay `closed` durumundayken iki birleştirme geliyor (biri high pencere). API'nin döndürdüğü ayrıntı, kanıt ve zaman çizelgesi birleştirmeden önceki halle **aynı**; yeniden başlatmadan sonra da aynı.
  - Uyarıda tekrar 3, önem high.
  - Yeni olay açılmıyor.
- **Mevcut yeniden açma davranışı (belgelendi, değiştirilmedi):** Analist olayı yeniden açtıktan sonra gelen birleştirme olaya yine yansıyor. Kapalıyken gelen birleştirme yansımıyor.

Mevcut `test_portscan_readiness_contract.py::test_closed_incident_is_not_rewritten_by_later_merges` da (`resolved` durumu) geçiyor.

### Politika önerisi (yalnız öneri; ürün davranışı değiştirilmedi)

1. **Kapalı olaya dokunmama** kuralı korunsun (şu anki davranış).
2. Kapalı olaydan sonra gelen etkinlik için **yeni bir "takip" olayı** açılsın:
   - Şimdiki yapıda bir uyarı yalnız bir sinyal üretiyor (sinyal kimliği uyarı kimliğinden türetiliyor). Bu yüzden takip olayı için uyarının kendisinin bölünmesi gerekir.
   - Yani kapalı olaya bağlı uyarı birleşmeyi bırakıp yeni bir uyarı açmalı (`dedupKey` aynı, yeni uyarı kimliği).
   - Yeni olay `related_incident_id` ile eskisine bağlanmalı.
3. **Otomatik yeniden açma önerilmez.** Analistin kararını sessizce geri alır.
4. Kısa vadede arayüzde, kapalı olaya bağlı uyarının "olay kapandıktan sonra N yeni tekrar" bilgisini göstermesi yeterli olabilir. Bu bilgi uyarıda zaten var (`occurrences`, `lastSeen`).

## 5. Testler

| Kapsam | Sonuç |
|---|---|
| Hedefli Python (9 dosya: hız koruması, zamanlanmış yoklama, kapalı olay, hazırlık sözleşmesi, birleştirme, sanal lab, hazırlık ve RAM, kaynak sözleşmesi, live IDS) | **75 passed** |
| Tam backend (son kod) | **194 passed**, 10/10 tekrar |
| İlgili Vitest | **123 passed** (9 dosya). Frontend değiştirilmedi. |
| Kaynak izolasyonu | PASS: lab/live sözleşme testleri, tarayıcı adresi bağlantı kontrolü, lab dışı hedef reddi |
| Hız sınırı | PASS: 15 koruma testi + 9 zamanlanmış yoklama testi |
| RAM güvenlik kapısı | PASS: yeni HTTP testi + mevcut düşük bellek testi |
| Alarm/olay birleşmesi | PASS: 4 regresyon + 5 sözleşme + 2 kapalı olay testi |
| Kapanış | dumpcap 0; 47631, 47632 ve `127.77.*` dinleyicisi 0; yük süreci 0 |

### Yeni hız koruması testlerinin ayrıntısı

`test_virtual_lab_rate_guard.py`, 15 test:

- Eşikler gevşetilemiyor.
- Koruma olmadan, sahte bir korumayla ya da kalibre edilmemiş korumayla tarama başlamıyor; hiç soket açılmıyor.
- Güvenilmez ölçüm (4 durum) taramayı başlatmıyor.
- **Deneme başına 6 paket (120 paket/sn)** gibi beklenmeyen bir yükte tarama `pps_limit` ile 20 denemeden önce duruyor; tepe ≤95+6.
- Başka bir lab trafiği patlamasında (+200 paket) 30. denemede duruyor.
- Ölçüm koşu sırasında güvenilmez hale gelirse (okuma hatası, sayacın geri gitmesi, sayacın sessiz kalması) tarama duruyor.
- Beklenen (2 paket/deneme) ve en kötü (4 paket/deneme) modelde 100 denemenin hepsi tamamlanıyor; tepe ≤42 / ≤84.
- Tarayıcı dışı bir adrese bağlanan soket reddediliyor.
- RAM kapısı (HTTP).

### Değişen dosyalar

| Dosya | Değişiklik |
|---|---|
| `deploy/professional-live/virtual_lab.py` | Yeni `PacketRateGuard`. `paced_connect_probe`: zorunlu koruma, 20/sn sınırı, durma nedeni alanları. `_lab_socket`: tarayıcı adresi bağlantı kontrolü. Yeni sabitler: `PPS_STOP`, `RATE_WINDOW`, `MAX_SILENCE`, `MAX_LATENCY`, `PACED_MAX_CONNECTS_PER_SECOND`. |
| `deploy/professional-live/test_virtual_lab_rate_guard.py` | Yeni |
| `deploy/professional-live/test_closed_incident_integrity.py` | Yeni |
| `deploy/professional-live/test_virtual_lab_paced_probe.py` | Bir önceki görevde yazdığım testler. Testlerin hiçbiri silinmedi veya kapatılmadı. Zorunlu koruma eklendi; 25/sn kullanan 2 test 20/sn'ye çekildi; sınır reddi testi 21/sn'yi kontrol ediyor. |
| `docs/evidence/portscan-lab-final/run_lab_final.py` | High için kalibre edilmiş koruma; her oturumdan önce bellek kontrolü. **Çalıştırılmadı.** |
| `docs/evidence/test-stability/` | Yeni |

**Kapsam:**

- Ürün davranışında başka değişiklik yok. Olay politikası değişmedi.
- Frontend, modeller ve ZIP'ler değişmedi.
- Commit/push yapılmadı. AFET360 ve diğer projelere dokunulmadı.

## 6. Gerçek lab için gereken izinler

Önceki hazırlık raporundaki izinlere ek olarak, kullanıcıdan ayrıca ve açıkça onaylanmalı:

1. **Kalibrasyon bağlantısı:** High oturumunda, taramadan önce `127.77.0.10 → 127.77.0.20:18080` adresine 1 normal bağlantı (~12 paket). Ölçümün güvenilir olduğunu kanıtlamak için.
2. **Otomatik durdurma politikası:** 1 sn'de >95 paket veya güvenilmez ölçümde tarama yarıda kalabilir. Bu durumda High sonucu "NOT VERIFIED" yazılır ve **ikinci deneme izinsiz yapılmaz**.
3. **Paralel yoklama:** En çok 8 eşzamanlı soket, 20 deneme/sn, 100 kapalı port (22001–22100), ~5 sn.
4. **Kaynak:** Her oturumdan hemen önce RAM ölçümü; kapı altındaysa koşu durur. Başka uygulamaları kapatmak kullanıcıya kalır.
5. **Değişmeyen yasaklar:** Fiziksel Wi-Fi yakalaması, kafe ağı, internet, flood/DDoS, eşik veya sınır gevşetme.

## 7. PASS / FAIL / BLOCKED / NOT VERIFIED

| # | Madde | Durum |
|---|---|---|
| 1 | 20 deneme/sn, ≤100 port, ≤60 sn sınırları | PASS (20/sn zorunlu; sıkılaştı) |
| 2 | Yalnız lab adresleri ve Npcap Loopback; Wi-Fi'ye paket yok | PASS (kod + test; tarayıcı adresi kontrolü yeni) |
| 3 | 95 paket/sn kesmesinin kaldırılma nedeni | Açıklandı (bölüm 1.1) |
| 4 | Ölçülen paket hızına göre otomatik durma | PASS (deterministik) |
| 5 | Sınır aşılınca yeni denemelerin hemen kesilmesi | PASS |
| 6 | Güvenilmez ölçümde başlamama veya durma | PASS |
| 7 | Korumanın High'ı engellememesi; eşiğin gevşetilmemesi | PASS (model: tepe ≤84 < 95) |
| 8 | RAM kapısı değişmedi; yetersiz RAM'de başlamıyor; anlık ölçüm | PASS |
| 9 | Test kararlılığı | PASS (15/15 temiz, 10/10 yük altı) |
| 10 | Önceki adsız hatanın nedeni | NOT VERIFIED (yeniden üretilemedi; RAM açıklaması geri alındı) |
| 11 | Kapalı olayın kanıt ve tarihçesinin korunması | PASS |
| 12 | Yeniden açma / yeni olay politikası | Yalnız öneri (bölüm 4) |
| 13 | Koruma ve paralel yoklamanın gerçek loopback davranışı | NOT VERIFIED (gerçek trafik yok) |
| 14 | Gerçek High lab alarmı | NOT VERIFIED (ayrı izin gerekli) |
