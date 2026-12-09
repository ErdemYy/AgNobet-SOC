# AğNöbet — DDoS Yanlış Pozitif Analizi ve Shadow Sertleştirme

**Tarih:** 8 Aralık 2026

**Kapsam:**
- 30 dakikalık izinli Wi-Fi benign ölçümünün mevcut kayıtları.
- Daha önce kabul edilmiş offline DDoS replay pencereleri.

**Yapılmayanlar:**
- Yeni canlı yakalama, tarama, saldırı veya flood trafiği yok.
- Model, eşik (`t = 3,1596`) ve skor formülü değişmedi.
- Eski ZIP'lere, modellere ve önceki ölçüm dosyalarına dokunulmadı.
- Commit/push yok.

## 0. Kısa sonuç

1. **Dört adayın ortak özelliği hacim.** Doğrulanabilen tek ortak özellik şu: dört aday, oturumun **en yoğun dört 5 saniyelik penceresi** (paket sayısına göre sıra 1–4).
   - Bu pencereler şöyle iki olaya karşılık geliyor:
     - 3 ardışık pencerelik bir patlama (≈6.700–7.400 paket/sn).
     - Tek pencerelik bir sıçrama (≈2.640 paket/sn).
   - Pencere bazında skor, protokol karışımı, tuple ve kaynak sayısı **kaydedilmemişti**. Bu yüzden adayların *neden* bu kadar yüksek skor aldığı tam olarak bilinemiyor.
2. **Hiçbir iyileştirme canlıya alınmaya yetecek kanıt üretmedi.**
   - Mutlak hacim tabanı HOIC ve 2017 DDoS tespitini tamamen yok ediyor; reddedildi.
   - Süreklilik kuralı bu kayıtta yalnız tek pencerelik adayı eliyor. Saldırıların 3 pencerelik bölümüne karşı koruma sağlamıyor.
   - Diğer deneyler (veri kalitesi kapısı, uyarlanır baseline) canlı kayıt üzerinde test edilemedi, çünkü gerekli alanlar kaydedilmemişti.
3. **Uygulanan güvenli iyileştirmeler:**
   - Gizlilik açıklarını kapatan redaksiyon genişletmesi.
   - Bir sonraki izinli benign oturumda "bilinmeyen nedenleri" ölçülebilir kılan adressiz DDoS pencere alanları.
   - Yalnız raporlama amaçlı epizod özeti.
   - Hiçbiri alarm üretmez ve eşiği değiştirmez.
4. **DDoS Shadow Mode'da kalıyor.** Canlı alarm koşulları karşılanmadı (bölüm 7).

## 1. Gizlilik doğrulaması ve düzeltme

### 1.1 Önceki düzeltmenin durumu

Son onaylanan düzeltme (`redact_ports`) benign oturumlarda port alanlarını gerçekten kaldırıyordu (önceki raporun 13. bölümü, testler PASS).

Bu görevde yapılan inceleme, port dışında **hâlâ yazılan yeniden tanımlamaya elverişli alanlar** buldu:

| Alan | Nerede | Sorun |
|---|---|---|
| `sourceEndpoint` / `destinationEndpoint` = `IPv4 local · 8 hex` | Shadow/alarm deposu | Anahtarlı HMAC etiketi. Aynı cihaz için oturumlar arasında sabit bir takma ad. |
| Kanıt örneklerinde `source` / `destination` | Alarm kanıtı | Aynı takma ad etiketleri. |
| `dedupKey`, `evidence.windowSha256` | Shadow/alarm deposu | Uç etiketlerinden ve porttan türetilmiş, oturumlar arası sabit özet. Kayıtları birbirine bağlamaya yarar. |
| `adapter` (adaptör GUID'i) | Ölçüm raporu (`benign-*.json`) | Cihaz/adaptör kimliği. |

### 1.2 Yapılan düzeltme

- **`live_measurement.redact_for_measurement(signal, salt)` (yeni):**
  - Önce `redact_ports` uygular.
  - Uç etiketlerini yalnız role indirir (`IPv4 local`, `IPv4 peer`). Kanıt örneklerindeki uçlar da aynı şekilde.
  - `dedupKey` ve `windowSha256` değerlerini **oturuma özel gizli anahtarla** yeniden özetler. Aynı oturum içinde tekrar önleme çalışır; değerler başka oturumlara veya normal SOC kayıtlarına bağlanamaz.
  - Kanıta `endpointsRedacted: true` ekler.
- **`capture.py`:** Benign ölçüm oturumunda her oturum için `secrets.token_bytes(32)` üretir. Alarm motoruna giden her sinyal bu işlevden geçer. Anahtar diske yazılmaz.
- **Ölçüm raporu (`agnobet-benign-ledger-v2`):**
  - `adapter` alanı kaldırıldı; yerine `adapterBoundByConsent: true` geldi. Adaptör yalnız izin kaydında durur, çünkü iznin uygulanması için gereklidir.
  - `containsPorts: false` ve `containsEndpointTags: false` işaretleri eklendi.
  - v1 raporlar okunmaya devam eder ve **yeniden yazılmaz**.
- **Normal SOC yakalaması değişmedi:** analist bağlamı için port ve maskeli uçlar korunur.

### 1.3 Önceden oluşmuş kayıtlar

30 dakikalık oturumun dosyalarına (`live-alerts.json`, `benign-5694d516-….json`, `capture-consents.json`, `audit-log.json`) **dokunulmadı**. Bu dosyalarda şunlar duruyor:
- Ölçüm raporunda adaptör GUID'i.
- Bir Shadow gözleminde maskeli uç etiketleri ve port 443.

Silme veya değiştirme kullanıcı kararıdır.

### 1.4 Gizlilik testleri (`test_live_measurement.py`, 4 yeni test)

| Test | Doğrulanan |
|---|---|
| `test_redact_for_measurement_drops_endpoint_tags_and_rekeys_hashes_per_session` | Etiket ve port yok. Aynı oturumda hash'ler aynı, farklı oturumda farklı, orijinalden farklı. Girdi değişmiyor. |
| `test_benign_session_stores_no_endpoint_tags_or_device_identifier` | Uçtan uca izinli oturum. Alarm/Shadow deposunda ve kaydedilen raporda IP, `· hex` etiketi ve adaptör GUID'i yok. PortScan alarmı yine üretiliyor. |
| `test_ddos_ledger_rows_keep_address_free_context_and_episodes` | DDoS satırlarında hedef etiketi (`target-1`) ve GUID yok. Epizod özeti pencere sayımını değiştirmiyor. |
| `test_existing_v1_reports_stay_readable` | Eski v1 rapor okunuyor ve bayt bayt değişmeden kalıyor. |

Backend test paketi: **108/108 PASS**.

## 2. Dört aday hakkında doğrulanabilen gerçekler

**Kaynaklar:**
- Ölçüm raporu (`detectors.ddos_relative_window.rows`): 348 satır, her biri `evaluated`, `falseAlarm` ve `activity` (pencere paket sayısı) alanlarından oluşuyor.
- `monitor.json` içindeki dedektör özeti: `maxScore`, eşik, ısınma.
- Oturum toplamları.

**Kayıtlı olmayanlar:**
- Pencere başına skor.
- Protokol dağılımı.
- `distinct_inbound_tuples` ve `visibly_distinct_sources`.
- Baseline medyan ve p90 değerleri.
- Pencere başlangıç zamanı.

| Aday | Değerlendirme sırası | Yaklaşık zaman (UTC)¹ | Paket / 5 sn | ≈ Paket/sn | Paket sırası (348 içinde) | Komşu pencereler (önce → sonra) |
|---|---:|---|---:|---:|---:|---|
| A1 | 54 | ≈10:51:06 | 33.365 | 6.673 | 3 | 2.982, 4.101 → **A2** |
| A2 | 55 | ≈10:51:11 | 37.136 | 7.427 | 1 | A1 → A3 |
| A3 | 56 | ≈10:51:16 | 35.282 | 7.056 | 2 | A2 → 2.784, 173 |
| A4 | 219 | ≈11:04:51 | 13.213 | 2.643 | 4 | 32, 133 → 1.048, 110 |

¹ Satırlarda zaman damgası yok. Zaman şöyle tahmin edildi: başlangıç 10:45:41Z + 12 ısınma penceresi + sıra × 5 sn. İzleme örnekleri de yaklaşık her 5 sn'de bir değerlendirme gösteriyor (ör. t = 324,8 sn'de 53 değerlendirme). Bu nedenle zamanlar ±5–10 sn yaklaşıktır.

**Zaman dağılımı ve süreklilik:**
- A1–A3 **ardışık**: tek bir yaklaşık 15 saniyelik olay. Öncesinde 10 saniyelik bir yükselme, sonrasında hızlı bir düşüş var.
- A4, yaklaşık 13,5 dakika sonra görülen **tek pencerelik** bir sıçrama.
- Yani 4 aday pencere = **2 epizod**.

**Paket yoğunluğu:**
- Oturum genelinde pencere paket sayısı: medyan 48,5, p90 607, p99 13.213, en yüksek 37.136.
- **Dört aday tam olarak en yoğun dört pencere.** 13.213 ve üstündeki her pencere aday oldu, altındakilerin hiçbiri olmadı.
- Aday olmayan en yoğun pencere 5.203 paket (≈1.041 paket/sn).

**Baseline durumu:**
- 12 pencerelik ısınma (oturumun ilk ≈60 sn'si) sonrasında baseline **donduruluyor** (`freeze_after_warmup=True`).
- Değerlendirilen 348 pencerenin hepsi `warmup_minimal` güvenilirlik düzeyindeki bu baseline ile skorlandı; baseline 24 pencereye hiç ulaşmadı.
- Isınma dakikasındaki trafik yaklaşık şöyleydi: tüm yönler toplamı ≈62 paket/sn (`monitor.json`: 57 sn'de 3.558 paket). Hedefe gelen payı kayıtlı değil.

**Veri kalitesi:**
- Kapasite kaybı yok: `flowTableEvicted: 0`, `featureCapacityDrops: 0`, `skippedRecords: 0`.
- Snaplen 128.
- Oturum genelinde paketlerin %95,4'ü TCP, %4,6'sı UDP. Pencere bazında dağılım bilinmiyor.
- Eksik başlık (`incompleteObservation`) bilgisi pencere bazında kaydedilmedi.

**Skor ve eşik:**
- Bilinen tek skor, oturumun en yüksek skoru: 3,8624. Bu değer eşiğin %22 üstünde (+0,70).
- Hangi pencereye ait olduğu kaydedilmemiş; dört adayın skoru ≥3,1596.
- Skor, ham pps'e logaritmik olarak bağlı. Bu yüzden 1.000 pps üstünde skor farkları küçülüyor. Bu durum, 5.203 paketlik pencerenin eşiği geçmemesiyle tutarlı, ancak kanıt değil.

**Oranlar:**

| Ölçü | Değer | Açıklama |
|---|---|---|
| Ham aday oranı | 4 / 0,4999 sa = **8,0 aday/saat** | |
| Önceki raporun oranı | 8,28/saat | Pencere oranından ölçeklenmiş. Fark tanım farkından kaynaklanıyor. |
| Epizod oranı | 2 / 0,4999 sa = **4,0 epizod/saat** | |
| Pencere bağımlılığı | ρ = 0,70; ≈61 etkin gözlem | A1–A3'ün ardışık olması bağımlılığı doğrudan gösteriyor. |

## 3. Bilinemeyen nedenler (veri yetersiz)

Aşağıdakiler mevcut kayıtlardan **belirlenemez**; uydurulmadı:

1. **Patlamaları hangi trafik üretti?** Bir indirme, güncelleme, video tamponu vb. olabilir. Pencere başına protokol, uygulama, akış veya yön bilgisi yok. Oturum ortalaması (≈943 bayt/paket) pencere bazında geçerli sayılamaz.
2. **Skoru hangi terimler taşıdı?** Göreli pps, tuple artışı, p90 oranı veya protokol kayması olabilir. Pencere başına özellikler kaydedilmedi.
3. **Baseline değerleri:** Medyan ve p90 pps, tuple ve protokol payları canlı durum özetinde yer almıyordu.
4. **Isınma dakikası temsili miydi?** İlk 60 sn'nin oturumun geri kalanına göre ne kadar sakin veya yoğun olduğu hedef pencereleri için bilinmiyor.
5. **Kaynak ve tuple sayısı:** Bir DDoS'u bir indirmeden ayırabilecek en önemli işaret bu (çok kaynak/çok tuple ile tek akış). Hiç kaydedilmedi.
6. **Tek oturum ve tek koşul (`mixed`):** Adayların tekrarlanabilirliği bilinmiyor.

## 4. Denenen iyileştirmeler (ayrı deneyler)

**Yöntem:**
- Eşik ve skor formülü sabit tutuldu.
- Her deney, offline beş vakada ve (mümkünse) Wi-Fi kaydındaki aday dizisinde ayrı ayrı ölçüldü.
- Önce önceki kabul sonuçları **birebir yeniden üretildi** (E0).
- Kod ve tam çıktı: `docs/evidence/ddos-false-positive/` (`cases.py`, `experiments.py`, `experiments.json`).

| Deney | Wi-Fi (4 aday, 2 epizod) | Offline etki | Sonuç |
|---|---|---|---|
| **E1 Aday birleştirme** (ardışık adaylar = 1 epizod; ≤1–2 pencere boşluk) | 2 epizod (4,0/sa); boşluk 1–2 değişiklik yapmıyor | Saldırılar tek epizod; 2017 DoS 3–4 epizod | Alarm yükünü sayım olarak azaltır, **yanlış pozitif kaynağını azaltmaz**. Yalnız raporlama özeti olarak eklendi. |
| **E2 Asgari süreklilik k=2** | 1 epizod (A4 elenir) | HOIC %93,5, LOIC %99,8, 2017 DDoS %91,3; +5 sn gecikme; 2017 DoS 4 → 0 | Kısmi. A1–A3 epizodu kalıyor. |
| **E2 Asgari süreklilik k=3** | 1 epizod (2,0/sa) | HOIC %93,4, LOIC %99,5, 2017 DDoS %89,9; +10 sn gecikme | Kısmi. A1–A3 tam 3 pencere olduğu için kalıyor. |
| **E2 Asgari süreklilik k=4** | 0 epizod | HOIC %93,2, LOIC %99,3, 2017 DDoS %88,4; +15 sn gecikme | **Kabul edilmedi.** k=4, bu kayıttaki 3 pencerelik olaya bakılarak seçilmiş olur (aynı kayda göre optimizasyon). 15 sn'den uzun süren benign bir indirmeye karşı koruma da sağlamaz. |
| **E3 Veri kalitesi kapısı** (`established` değilse çekimser kal) | Test edilemez: tüm pencereler `warmup_minimal` | 12 pencerelik ısınmada **tüm vakalarda %100 çekimserlik**; tespit sıfır | **Başarısız.** Mevcut ısınma süresiyle kullanılamaz. |
| **E3b 24 pencerelik ısınma** | Test edilemez: özellikler kayıtlı değil | HOIC %93,6, LOIC %100, Benign %0 (değişmedi); 2017 vakaları test edilemez (yalnız 22 benign ısınma penceresi var) | Zarar görülmedi, fayda kanıtlanamadı. |
| **E4 Uyarlanır baseline** (ısınmadan sonra kirlenme kapılı güncelleme) | Test edilemez: özellikler kayıtlı değil | Tespit oranları aynı (HOIC %93,6, LOIC %100, 2017 DDoS %92,8); Benign %0 | Zarar görülmedi. Kapı 3×p90 üstünü baseline'a almadığı için yoğun indirme patlamalarını azaltacağı da gösterilemedi. |
| **E5 Mutlak hız tabanı** (≥2.643 paket/sn) | 4 aday kalıyor (taban zaten bu kayıttan türetildi) | **HOIC %100 kayıp, 2017 DDoS %100 kayıp**, DoS %100 kayıp; yalnız LOIC-UDP korunuyor | **Reddedildi.** Benign patlamalar, medyan HOIC (1.738 pps) ve 2017 DDoS (652 pps) pencerelerinden daha yoğundu. Hacim tek başına ayırt edici değil. |

**Bulgu:** E5 sonucu bu analizin en önemli bulgusu. Bu kayıtta DDoS ile benign bir patlamayı hacim ayıramıyor. Ayırt edici olması beklenen işaretler şunlar:
- kaynak ve tuple çeşitliliği,
- akış başına paket,
- protokol kayması.

Ancak bu işaretler canlı ölçümde kaydedilmemişti. Bu yüzden bir sonraki adım eşik ayarı değil, **bu alanların ölçülmesi**.

## 5. Offline DDoS başarı oranlarının karşılaştırılması

Değerler pencere düzeyinde eşik üstü oranlardır (`t = 3,1596`). E0 sütunu önceki kabulle birebir aynıdır.

| Vaka | Pencere | E0 (mevcut) | E2 k=2 | E2 k=3 | E3b ısınma 24 | E4 uyarlanır | E5 hız tabanı |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2018 HOIC | 692 | **%93,64** (648) | %93,50 | %93,35 | %93,64 | %93,64 | %0 |
| 2018 LOIC-UDP | 409 | **%100** (409) | %99,76 | %99,51 | %100 | %100 | %100 |
| 2017 Cuma DDoS | 69 | **%92,75** (64) | %91,30 | %89,86 | test edilemez | %92,75 | %0 |
| 2017 Çarşamba DoS (karşılaştırma) | 72 | %5,56 (4) | %0 | %0 | test edilemez | %5,56 | %0 |
| 2018 Benign (.28) | 1.508 | **%0** (0) | %0 | %0 | %0 | %0 | %0 |

**İlk tespit gecikmesi:** Süreklilik k pencere için +5×(k−1) sn. HOIC'in ilk aday penceresi (44.) değişmiyor; yalnız alarm k−1 pencere sonra veriliyor.

**2017 Çarşamba DoS:** Bu vaka dedektörün hedef sınıfı değil. Düşük hacimli/yavaş DoS zaten yalnız 4 tek pencerelik adayla görülüyor ve süreklilik kuralı bu adayların tamamını siliyor. Süreklilik, **düşük ve aralıklı saldırılara karşı körlüğü artırır**.

## 6. Benign yanlış alarm davranışı

| Kaynak | Değerlendirme | Aday | Not |
|---|---:|---:|---|
| 2018 Benign (.28) offline | 1.508 | 0 | En yüksek skor 2,2254 |
| 15 dk Wi-Fi (tarihsel) | 169 pencere | 0 | Önceki rapor |
| **30 dk Wi-Fi (izinli)** | 348 | **4** (2 epizod) | FPR %1,15 (%95 aralık %0,04–%8,8); 8,0 aday/sa; 4,0 epizod/sa |

**Çıkarımlar:**
- Offline benign kayıtta yanlış alarm görülmedi.
- Gerçek ev Wi-Fi'ındaki karışık kullanımda ise kısa süreli yüksek hacimli patlamalar eşiği geçti.
- Bu fark, offline benign kaydın gerçek kullanımı temsil etmediğini ve **canlı yanlış alarm oranının offline sonuçlardan çıkarılamayacağını** gösteriyor.
- Kabul ölçütü olan ≤0,5 alarm/saat (%95 üst sınır) için gereken süre:
  - 0 alarmla en az **7,4 saat** benign gözlem,
  - 1 alarmla 11,1 saat.
- Mevcut gözlenen oran (8/sa veya 4 epizod/sa) bu ölçütün çok üstünde.

## 7. Yeni bağımsız doğrulama ihtiyaçları

Bu kayıt üzerinde seçilen hiçbir değer (k, ısınma süresi vb.) aynı kayıtla kabul edilemez. Sonraki adımlar:

1. **Önceden kaydedilmiş hipotez.** Bir sonraki ölçümden **önce**, test edilecek yapılandırma yazılı olarak sabitlenmeli:
   - k=2 veya 3 süreklilik,
   - 24 pencerelik ısınma,
   - uyarlanır baseline.

   Ardından aynı yapılandırma yeni verilerde değerlendirilmeli.
2. **Yeni izinli benign oturumlar** (kullanıcının yeni, açık izniyle):
   - `web`, `file_transfer`, `media`, `idle` koşullarının her biri.
   - En az 4 oturum.
   - Toplam ≥7,4 saat.
   - ρ ≈ 0,70 ile 300 etkin pencere için tek hedefte ≈2,4 saat sürekli gözlem gerekiyor.
   - Yeni v2 ledger bu oturumlarda pencere başına skor, baseline durumu, protokol payları, tuple ve kaynak sayısını adressiz olarak kaydedecek. Böylece 3. bölümdeki bilinmeyenler cevaplanabilecek.
3. **Üçüncü bağımsız ağdan offline DDoS verisi.** 2017 ve 2018 dışında, özellikle benign yoğun indirme içeren bir kayıt.
4. **İzole laboratuvar saldırı testi.** `attackLabRequired: true`. Kullanıcının sahip olduğu cihazlarla, açık izinle ve kamu ağına çıkmadan. Bu görevde yapılmadı.
5. **Bağımlılık düzeltmeli değerlendirme.** Epizod sayısı ve pencere sayısı ayrı raporlanmalı.

## 8. DDoS canlı alarm durumuna geçebilir mi?

**Hayır.** DDoS **Shadow Mode'da kalıyor**: alarm 0, incident 0, `appliesAutomatically: false`.

Eksik koşullar (`live_validation.CRITERIA["ddos_relative_window"]`):

| Koşul | Gerekli | Mevcut |
|---|---|---|
| Benign oturum | ≥4 | 1 |
| Koşullar | web, file_transfer, media, idle | yalnız `mixed` |
| Etkin pencere | ≥300 | ≈61 |
| FPR %95 üst sınırı | ≤%1 | %8,8 |
| Yanlış alarm/saat üst sınırı | ≤0,5 | 21,19 |
| İzole laboratuvar saldırı testi | gerekli | yok |

Bu çalışmadaki iyileştirmeler yalnız ölçümü ve gizliliği güçlendiriyor; dedektörün kararını veya eşiği değiştirmiyor. Botnet modeli canlıya alınmadı.

## 9. Değişen dosyalar

| Dosya | Değişiklik |
|---|---|
| `deploy/professional-live/live_measurement.py` | `redact_for_measurement`, `ddos_window_features`, `ddos_episodes`; ledger şeması v2 (adaptör GUID'i yok, DDoS pencere bağlamı, epizod özeti); v1 okuma desteği. |
| `deploy/professional-live/capture.py` | Benign oturum sinyalleri oturuma özel anahtarla `redact_for_measurement` üzerinden alarm motoruna gider. |
| `deploy/professional-live/test_live_measurement.py` | 4 yeni gizlilik/ledger testi. |
| `docs/evidence/ddos-false-positive/` | Deney kodu ve sonuçları (adressiz). |

**Değişmeyenler:**
- `ddos_relative_window.py`, eşik, modeller, ZIP'ler.
- Frontend: ayrıştırıcı yeni alanlara gerek duymuyor.
- AFET360, Docker, PostgreSQL, Redis ve WSL kaynakları.
