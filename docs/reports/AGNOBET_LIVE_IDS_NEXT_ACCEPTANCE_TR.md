# AğNöbet — Canlı IDS Kabulüne Hazırlık: Gizlilik, DDoS Açıklanabilirliği ve PortScan Ön Koşulları

**Tarih:** 8 Aralık 2026

**Önceki raporlar:**
- `AGNOBET_DDOS_FALSE_POSITIVE_ANALYSIS_TR.md`
- `AGNOBET_LIVE_IDS_VALIDATION_PLAN_TR.md`

**Kanıt klasörü:** `docs/evidence/live-ids-next-acceptance/`

**Yapılmayanlar:**
- Yeni canlı yakalama, tarama, saldırı veya trafik üretimi yok. Kafe ağındaki cihazlara hiçbir şey gönderilmedi.
- Model, DDoS eşiği (`t = 3,1596`), skor formülü, dedektör kodu (`ddos_relative_window.py`) ve Windows ZIP'leri değişmedi.
- Veri indirme yok.
- Commit/push yok.
- AFET360 ve diğer projelere dokunulmadı.
- 30 dakikalık ölçümün orijinal dosyaları **okunmak dışında hiçbir şekilde** kullanılmadı. İşlemlerden önce ve sonra alınan SHA-256 değerleri aynı.

Bu raporda gerçek IP, adaptör GUID'i, port, maskeli uç etiketi veya oturumlar arası bağlanabilir özet **yer almaz**.

---

## 0. Yedi sorunun kısa cevabı

| # | Soru | Cevap |
|---|---|---|
| 1 | Gizlilik açıkları kapandı mı? | **Yeni ölçümler için evet**; testlerle doğrulandı. **Eski kayıtlar için hayır.** Ayrıca yeni bir açık bulundu: gerçek adaptör GUID'i test fikstürlerine ve altı eski rapor/kanıt dosyasına yazılmıştı. Test fikstürleri düzeltildi; altı dosyada GUID kullanıcı onayıyla `{…}` olarak maskelendi (bölüm 1.4). |
| 2 | Hangi eski kayıtlar kullanıcı kararı bekliyor? | Oturum klasöründeki 6 dosyanın 5'i (bölüm 1.2 ve 1.5). GUID içeren 6 rapor/kanıt dosyası onayla maskelendi. |
| 3 | Yeni pencere özellikleri doğrulandı mı? | **Evet.** Gerçek `DdosShadowDetector` çıktısı ledger'a birebir aktarılıyor. İki ölçüm açığı da kapatıldı: baseline istatistikleri artık kaydediliyor ve epizod gruplaması sessiz aralıklarda bölünüyor (bölüm 2). |
| 4 | DDoS yanlış pozitifinde hangi kanıtlar eksik? | Pencere başına kaynak/tuple sayısı, protokol payları, baseline değerleri, yeni ağlarda tekrar, bağımsız benign veri, izole saldırı laboratuvarı (bölüm 4). |
| 5 | PortScan fiziksel kabulü için kesin gereksinimler? | İzole ağ (kafe ağı **olamaz**), telefonun tarayıcı yeteneğinin netleşmesi, 10 pozitif + 5 negatif + 1 FP + 1 birleştirme denemesi, ≥8 saat benign gözlem (bölüm 5). |
| 6 | Hangi dedektörler canlı alarm verebilir? | Yalnız `portscan_behavior` (live_candidate, dar kural). Geri kalan hepsi Shadow'da ya da kapalı kalmalı (bölüm 6). |
| 7 | Yeni fiziksel testten önce hangi izinler gerekli? | Her biri ayrı, yazılı yedi izin (bölüm 7). |

---

## 1. Gizlilik envanteri ve geçmiş kayıtlar

### 1.1 Yöntem

`privacy_inventory.py` adlı salt okuma tarayıcısı her JSON yolunu gezer ve yalnız **yol adı ile sayıyı** raporlar; değerlerin kendisini yazmaz. Aradığı alanlar:
- adaptör GUID'i,
- port alanları ve `TCP/<n>` metinleri,
- maskeli uç etiketleri,
- bağlanabilir özetler,
- IPv4/IPv6 metinleri,
- anahtar dosyaları.

Çıktısı `privacy-inventory-wifi-30min.json` dosyasındadır.

### 1.2 Oturum klasörü (`%LOCALAPPDATA%\AgNobet\professional-soc-live\wifi-benign-30min-20261208\`)

| Dosya | Adaptör GUID'i | Port | Maskeli uç | Bağlanabilir özet | Diğer | Ölçüm için gerekli mi? |
|---|---|---|---|---|---|---|
| `profile/validation/benign-5694d516-….json` (v1 ledger) | 1 (`adapter`) | 0 | 0 | 0 | Oturum ve izin kimlikleri. Bu kimlikler, GUID içeren izin kaydına bağlanabiliyor. | Satırlar gerekli; kimlikler değil. Anonim kopyası var. |
| `monitor.json` | 1 (`consents[].interface`) | 0 | 0 | 0 | Adaptör modeli, izin ve oturum kimlikleri, saat damgaları | Özetler gerekli; anonim kopyası var. |
| `profile/capture-consents.json` | 1 | 0 | 0 | 1 (`tokenSha256`) | Kullanıcı hesap kimliği (`createdBy`) | Hayır. İzin kanıtı olarak saklanması kullanıcı kararı. |
| `profile/audit-log.json` | 2 (`details.interface`) | 0 | 0 | 0 | Yönetici kimliği | Hayır. Denetim kanıtı olarak saklanması kullanıcı kararı. |
| `profile/live-alerts.json` | 0 | 1 (`destinationPort`) | 2 (kaynak/hedef) | 1 `dedupKey` + 3 `fingerprints` | Tek Shadow gözlemi (`beacon_periodicity`) | Hayır. |
| `profile/live-ids-replay.key` | — | — | — | — | 32 baytlık gizli anahtar | Hayır. Yalnız offline replay maskeleri içindir. |

IPv4/IPv6 metni: **hiçbir dosyada bulunmadı.**

**Önceki rapora düzeltme:** Canlı yakalamadaki maskeleme anahtarı her yakalama başlangıcında yeniden üretiliyor (`capture.py`, `reset()` → `secrets.token_bytes(32)`) ve diske yazılmıyor. Bu yüzden `live-alerts.json` içindeki uç etiketleri:
- yalnız o oturum içinde sabit,
- oturumlar arasında **sabit değil**,
- anahtar artık var olmadığından geri çözülemez.

Önceki raporun "oturumlar arası sabit takma ad" ifadesi bu kayıt için fazla güçlüydü. Yine de etiketler, port 443 ve zaman damgalarıyla birlikte, oturum içindeki tek bir uç ilişkisini tarif ediyor. Bu nedenle gereksiz veri olarak kalıyorlar.

### 1.3 Anonim analiz kopyaları (yeni, ayrı dosyalar)

| Kopya | İçerik | Çıkarılanlar |
|---|---|---|
| `wifi-30min-ledger.anonymised.json` | 834 pencere satırının tamamı (DDoS için 348) ve tüm özet istatistikler | Adaptör GUID'i, oturum/izin kimlikleri (`session-1`/`consent-1` ile değiştirildi), saat damgaları (yalnız tarih kaldı) |
| `wifi-30min-monitor.anonymised.json` | 337 kaynak örneği, oturum toplamları, protokol toplamları, dedektör özetleri | İzin listesi, adaptör modeli, kimlikler, saat damgaları |

**Doğrulama:**
- Tarayıcı iki kopyada da **0 bulgu** verdi.
- İstatistikler korundu: 348 DDoS penceresi, 4 aday, FPR %95 aralığı [0,000415; 0,087988].
- `anonymize_copy.py`:
  - kopyalardan biri GUID veya kimlik içerirse hiçbir dosya yazmaz,
  - mevcut bir dosyanın üzerine yazmayı reddeder,
  - orijinallerin hash'lerini önce ve sonra karşılaştırır. Sonuç: `originalsUnchanged: true`, 6 dosya.

`live-alerts.json`, `capture-consents.json`, `audit-log.json` ve anahtar dosyası kopyalanmadı. Ölçüm istatistiği için hiçbirine ihtiyaç yok.

### 1.4 Bu görevde bulunan yeni açık: gerçek GUID repo dosyalarında

Gerçek Wi-Fi adaptör GUID'i şu dosyalarda **birebir** geçiyordu:

| Dosya | Yapılan |
|---|---|
| `deploy/professional-live/test_live_measurement.py` (fikstür) | **Düzeltildi:** sentetik `00000000-0000-4000-8000-00000000F1A7` |
| `deploy/professional-live/test_local.py` (fikstür) | **Düzeltildi:** aynı sentetik değer |
| `docs/reports/AGNOBET_WIFI_30MIN_BENIGN_ACCEPTANCE_TR.md` (bölüm 2) | **Maskelendi** (`{…}`, kullanıcı onayıyla) |
| `docs/reports/V1_AGNOBET_FINAL_COMPLETION_TR.md` | **Maskelendi** (`{…}`, kullanıcı onayıyla) |
| `docs/reports/V1_LIVE_NETWORK_AI_MODEL_LAB_ACCEPTANCE.md` | **Maskelendi** (`{…}`, kullanıcı onayıyla) |
| `docs/reports/V1_MULTINET_AI_FINAL_ACCEPTANCE_TR.md` | **Maskelendi** (`{…}`, kullanıcı onayıyla) |
| `docs/reports/V1_WINDOWS_SOC_SHOWCASE_TR.md` | **Maskelendi** (`{…}`, kullanıcı onayıyla) |
| `docs/evidence/claude-full-completion/windows-acceptance.json` | **Maskelendi** (`{…}`, kullanıcı onayıyla) |

**Ek bilgiler:**
- Bu dosyaların hiçbiri git'te izlenmiyor.
- `git log -S` ile git geçmişinde de iz bulunmadı. Yani GUID henüz hiçbir uzak depoya gitmedi.
- Adaptörün şu anki IP ve MAC adresleri `docs/` ve `deploy/professional-live/` altında arandı (değerler yazdırılmadan): **0 eşleşme**.
- Kafe oturumu sırasındaki IP adresi hiçbir dosyada kayıtlı olmadığından aranamadı.

### 1.5 Orijinaller için öneriler (hiçbiri uygulanmadı)

1. **En az müdahale:** Oturum klasörünü olduğu gibi bırakın. Klasör zaten yalnız `SYSTEM` ve sizin hesabınıza açık. Paylaşımlı yedeklere ve OneDrive'a girmediğinden emin olun.
2. **Daraltma:** Ölçüm sonuçları anonim kopyalarda korunduğu için şunlar silinebilir veya şifreli bir arşive taşınabilir:
   - `live-alerts.json`
   - `live-ids-replay.key`
3. **İzin kanıtını koruma:** `capture-consents.json` ve `audit-log.json` izin ve denetim kanıtıdır. Silmek yerine şifreli arşive taşınmaları önerilir.
4. **Raporlar:** Bölüm 1.4'teki altı dosyada GUID kullanıcı onayıyla `{…}` olarak maskelendi. Başka hiçbir içerik değişmedi; JSON dosyası geçerliliğini koruyor. Depo, `graphify-out/` ve Python önbellekleri dahil hiçbir dosyada GUID kalmadı (eski bir pytest önbellek dosyası silindi; yeniden üretilebilir).

1–3 numaralı seçeneklerden hangisinin uygulanacağı sizin kararınız. Onayınız olmadan hiçbir dosya silinmeyecek veya taşınmayacak.

### 1.6 Yeni ölçümlerin gizlilik testleri

Önceki 4 gizlilik testi yerinde duruyor ve geçiyor. Bu görevde 3 test eklendi:

| Test | Doğrulanan |
|---|---|
| `test_ddos_ledger_records_real_shadow_detector_output_exactly` | Rapor metninde şunlar yok: `target-` etiketi, gerçek zaman damgası, IP biçimi, GUID, port içeren alan adı, `maskedEndpoints`, `evidenceRef`, `eventId`, `timestamp`, `startUtc`. |
| `test_benign_ledger_v2_never_writes_identifiers_even_if_events_carry_them` | Olay; olay kimliği, kanıt hash'i, hedef etiketi, maskeli etiket, port 443, IP, GUID ve saat damgası taşısa bile bunların hiçbiri ledger'a geçmiyor. |
| `test_ddos_episodes_end_at_silent_gaps_and_ignore_missing_offsets` | Bölüm 2.2. |

---

## 2. DDoS adayı açıklanabilirliği

### 2.1 Doğrulama

`test_ddos_ledger_records_real_shadow_detector_output_exactly` testi gerçek `DdosShadowDetector` ile çalışıyor. Test verisi:
- 12 ısınma penceresi,
- normal pencereler,
- tek akışlı 3 pencerelik bir indirme patlaması,
- eksik başlıklı bir pencere,
- 120 sn'lik sessiz bir aralık,
- aralıktan sonra tek pencerelik bir patlama.

Her satırda ölçülen alanlar ve test sonuçları:

| Alan | Doğrulama |
|---|---|
| Dedektör skoru | Olay skoruyla aynı; `falseAlarm` değeri `skor ≥ 3,1596` ile tutarlı |
| Baseline durumu | `warmup_minimal`; olayın `dataQuality` alanıyla aynı |
| Baseline istatistikleri (**yeni**) | count 12, frozen, pps medyan/p90, tuple medyan/p90, TCP/UDP/ICMP ortalaması |
| Paket hızı | Pencerenin `packets_per_second` değeriyle aynı |
| TCP/UDP payları | Paket sayılarından 4 basamakla aynı |
| Tuple ve kaynak sayısı | Aynı. Eksik başlıklı pencerede tuple sayısı uydurulmuyor (`None`) |
| Veri kalitesi | `incompleteObservation` doğru; `sourceCountUncertain` (**yeni**, NAT belirsizliği) doğru |
| Çekimserlik | 12 ısınma penceresi satıra girmiyor, `ddosWarmupWindows = 12` |
| Aday gruplaması | `[3, 1]`: sessiz aralığın iki yanındaki patlamalar ayrı epizod |
| Shadow / sıfır alarm | `alertsGenerated = 0`, `incidentsGenerated = 0`, `shadowMode = true` |

### 2.2 Düzeltilen iki ölçüm açığı (yalnız `live_measurement.py`; dedektör değişmedi)

1. **Baseline değerleri kaydedilmiyordu.** Önceki rapor bunu "bilinmeyen neden" olarak listelemişti; ledger yalnız güvenilirlik etiketini tutuyordu. Artık her satırda dedektörün kendi `baselineReadiness` özetinden şu agrega değerler yazılıyor:
   - pencere sayısı,
   - donma durumu,
   - medyanlar ve p90 değerleri,
   - protokol ortalamaları.
2. **Epizodlar satır sırasına bakıyordu.** DDoS penceresi yalnız hosta paket geldiğinde oluşur. Bu yüzden ardışık iki satır dakikalarca ayrı olabilir ve eski kod bunları tek epizod sayabilirdi.
   - Satırlara artık `offsetSeconds` ekleniyor: oturumun ilk DDoS penceresine göre saniye cinsinden konum. Gerçek saat yazılmıyor.
   - Bir pencereden uzun boşlukta epizod bölünüyor.
   - v1 satırlarında (offset yok) eski davranış korunuyor.

Bunlar alarm üretmez, eşiği ve kararı değiştirmez. Ledger şeması `agnobet-benign-ledger-v2` olarak kaldı; yeni alanlar yalnız ekleme.

---

## 3. Kafe Wi-Fi ortamı ve dört adayın değerlendirilmesi

### 3.1 Adaptör gerçekte neyi görüyordu? (koddan doğrulandı)

| Katman | Davranış | Sonuç |
|---|---|---|
| Wi-Fi sürücüsü | Yönetilen mod. Monitor modu yok. | Adaptör yalnız kendi MAC adresine ve grup adreslerine giden çerçeveleri iletir. WPA2/WPA3'te diğer istemcilerin unicast trafiği başka anahtarlarla şifrelidir. |
| `dumpcap -p` | Promiscuous mod kapalı | Ek görünürlük yok. |
| Yakalama filtresi | `(ip or ip6) and (host <kendi adresleri>)` | Diğer cihazlar arasındaki trafik ve grup yayınları (mDNS, SSDP vb.) filtrede düşer. |
| DDoS penceresi (`TargetWindowStream`) | Yalnız **hedef adresi kendi host olan** paketler sayılır | Pencere paket sayısı = laptopa **gelen** IP paketleri. |

**Sonuç:** Dört adayın paketleri laptopa gelen trafikten oluşuyor. Diğer kafe kullanıcılarının birbirleriyle olan trafiği ölçüme **girmedi**. Bu, varsayım değil, filtre ve kod yapısının sonucudur.

Ancak "kendi trafiği" ile "laptopa adreslenmiş trafik" aynı şey değildir. Aynı ağdaki başka bir cihaz laptopa doğrudan paket gönderseydi, bu paketler de sayılırdı.

Kayıtlarda bu yönde **hiçbir işaret yok**:
- Aynı oturumda PortScan ve `single_source_flood` hiç sinyal üretmedi.
- Tek Shadow gözlemi periyodik bağlantı (`beacon_periodicity`) türündeydi.

Bu durum, tek kaynaktan gelen bir SYN tabanlı flood veya taramayı zayıf olarak dışlar. Kurulu bağlantılar üzerinden gelen yoğun trafiği ise dışlamaz; çünkü bir indirme de bu kuralları tetiklemez. **Kaynak kesin olarak belirlenemez.**

### 3.2 Kalabalık ortamın etkisi

Kalabalık bir erişim noktasında hava zamanı paylaşılır. Bu durum şunlara yol açabilir:
- MAC katmanında yeniden iletim,
- toplu çerçeve (A-MPDU) teslimi,
- TCP hızında dalgalanma.

Bunların sonucu, gelen paket hızının daha "patlamalı" olmasıdır. Ancak:
- Bu etkiler 128 baytlık IP başlıklarında görünmez,
- kayıtlarda hava kanalı, sinyal gücü veya yeniden iletim bilgisi yok.

Bu nedenle kalabalığın adaylara katkısı **ölçülemez**.

Kayıtlarda görülen değişkenlik şu kadar büyük:
- Pencere başına gelen paket: medyan 48,5, p90 607, en yüksek 37.136.
- Medyan ile en yüksek değer arasındaki fark ≈ 766 kat.

### 3.3 NAT ve kaynak sayısı

- Kafe yönlendiricisi NAT yapar.
- Laptopa gelen paketlerin kaynağı genellikle internetteki sunuculardır (CDN, bulut).
- Tek bir indirme 1–3 görünür kaynak ve az sayıda tuple üretir. DDoS ise çok kaynak veya çok tuple üretir. Bu yüzden kaynak sayısı en ayırt edici işaret olurdu.
- Ancak 30 dk kaydında **pencere başına kaynak ve tuple sayısı yok** (v1 ledger).
- Dedektör her olayda `natSourceCountUncertain: true` diyor: NAT arkasındaki çok sayıda saldırgan tek kaynak gibi görünebilir. Yeni ledger bunu `sourceCountUncertain` olarak kaydediyor.

**Sonuç:** Bu kayıtla kaynak çeşitliliği **değerlendirilemez**.

### 3.4 İlk 60 saniyelik baseline yoğun dönemleri temsil ediyor muydu?

**Hayır, temsil etmesi de mümkün değildi.** Nedenleri:
- Baseline ilk 12 pencereden (≈60 sn) kuruldu ve **donduruldu**.
- 348 değerlendirmenin tamamı `warmup_minimal` güvenilirliğindeydi.
- Isınma dakikasında iki yön toplamı ≈62 paket/sn idi; gelen yönün payı kayıtlı değil.
- Oturumun pencere medyanı ≈9,7 gelen paket/sn, p90 değeri ≈121 paket/sn.

Hangi değeri alırsak alalım, 12 pencerelik bir başlangıç, oturumdaki 2.600–7.400 paket/sn'lik indirme benzeri patlamaları içeremez. Dolayısıyla her patlama baseline'a göre 20–700 kat yüksek görünür. Bu bir dedektör hatası değil, **tasarım sınırı**: göreli bir dedektör, ısınmada görmediği bir kullanım biçimini anomali sayar.

### 3.5 Dört aday yalnız paket hacmiyle açıklanabilir mi?

**Kısmen; tamamen değil.** `feature_effects.py`, bölüm C:

**Hacimle açıklanan kısım:**
- Dört aday, oturumun en yoğun dört penceresi. Sıralama kusursuz ayırıyor: 13.213 paket ve üstü aday oldu, 5.203 ve altı olmadı.
- Skorun iki hacim terimi var: `0,5·log pps oranı + 0,2·log(pps/p90)`.

**Hacmin tek başına yetmediği kısım:** Kayıtlı üç gerçek birlikte sağlanmalı:
- A4 eşiği geçti,
- 5.203 paketlik pencere geçmedi,
- oturumun en yüksek skoru 3,8624.

Gelen pps medyanı 0–500 ve p90/medyan oranı 1–10 aralığında taranan **hiçbir baseline** bu üçünü yalnız hacim terimleriyle sağlayamıyor. Nedeni:
- Hacim terimleri A2 ile A4 arasında en az ≈0,61 skor farkı yaratıyor.
- Kayıtlı en yüksek skor ise eşiğin yalnız 0,70 üstünde.

A4'ün **en az 0,018** puanı tuple artışı veya protokol kaymasından almış olması gerekiyor. Baseline medyanı ≈30 gelen pps ise bu ek katkı 0,18'e, 60 pps ise 0,65'e çıkıyor.

**Yorum:**
- Hacim baskın etken.
- A4'te tuple veya protokol bileşeni de katkı yapmış.
- Bu katkının büyüklüğü bilinmeyen baseline değerlerine bağlı; kayıttan çıkarılamaz.

Bu sonuç bir sınır hesabıdır; yeni bir kural veya eşik önermez.

---

## 4. Offline deney doğrulaması: hacim dışı özelliklerin etkisi

Önceki deneyler birebir yeniden üretildi: `experiments.py` çıktısı `experiments.json` ile **bit bit aynı**. E0 değerleri:

| Vaka | E0 sonucu |
|---|---|
| HOIC | %93,64 |
| LOIC-UDP | %100 |
| 2017 DDoS | %92,75 |
| 2017 DoS | %5,56 |
| 2018 Benign | %0 |
| Wi-Fi | 4 aday |

`feature_effects.py` aynı sabit eşik ve aynı 12 pencerelik ısınmayla çalışır. Her skoru üç terime ayırır ve ayrıştırmanın dedektörle aynı skoru verdiğini her pencerede `assert` ile doğrular.

### 4.1 Skor terimlerinin payı (aday pencerelerde ortalama)

| Vaka | Hacim | Tuple | Protokol | Yalnız hacimle eşiği geçen aday |
|---|---:|---:|---:|---|
| 2018 HOIC | %66 | %26 | %8 | 647 / 648 |
| 2018 LOIC-UDP | %84 | %12 | %4 | 409 / 409 |
| 2017 Cuma DDoS | %69 | %31 | %1 | 63 / 64 |
| 2017 Çarşamba DoS | %62 | %34 | %4 | 0 / 4 |

**Bulgu:** Kabul edilmiş saldırı tespitlerinin **%99,8'i yalnız hacim terimleriyle de eşiği geçiyor.** Mevcut skor pratikte bir hacim dedektörü; tuple ve protokol terimleri sonucu nadiren değiştiriyor. Bu durum, Wi-Fi'daki indirme benzeri patlamalarla aynı mekanizmayı paylaşıyor.

### 4.2 Özellik dağılımları (betimleyici; mevcut kabul vakalarında, yani örneklem içi)

Rank AUC değerleri her saldırı vakasının 2018 Benign'e karşı sonucudur. 0,5 ayrım olmadığı anlamına gelir.

| Özellik | HOIC | LOIC-UDP | 2017 DDoS | 2017 DoS | Yorum |
|---|---:|---:|---:|---:|---|
| Paket hızı | 0,97 | 1,00 | 0,99 | 1,00 | Offline'da güçlü; Wi-Fi'da benign patlamalar bundan daha yoğundu |
| Görünür kaynak sayısı | 0,96 | 1,00 | **0,61** | **0,59** | 2017 vakalarında medyan 2 kaynak. Yani bir indirmeyle aynı düzeyde. |
| Tuple sayısı | 0,96 | 1,00 | 0,98 | 1,00 | Tek akışlı indirmeyi ayırabilecek en umut verici işaret. Benign yoğun veriyle **test edilmedi**. |
| Akış başına paket | 0,89 | 1,00 | 0,90 | 0,81 | Yönü vakaya göre değişiyor: HOIC ≈5, LOIC ≈5.000. Tek yönlü bir kural iki saldırıdan birini kaçırır. |
| TCP payı | 0,85 | 0,37 | 0,91 | 0,90 | Saldırı türüne bağlı. İndirmeler de çoğunlukla TCP. |
| Hedef yoğunlaşması | 0,50 | 0,50 | 0,00 | 0,00 | Canlı Wi-Fi'da tek hedef görüldüğü için değer **yapısal olarak hep 1,0**. Bilgi taşımaz. |

**Zamansal süreklilik:**
- Kabul edilen üç saldırı vakası tek ve uzun epizod (64–648 pencere).
- 2017 DoS 4 adet tek pencerelik aday.
- Wi-Fi: 3 + 1 pencere.

Süreklilik, kısa benign patlamaları ayırabilir. Ancak:
- Eşik (k) mevcut Wi-Fi epizodlarına bakılarak seçilirse aşırı uyarlama olur (önceki rapordaki E2).
- Düşük ve aralıklı saldırılara karşı körlüğü artırır.

**Baseline güvenilirliği:** Tüm offline vakalarda ve Wi-Fi'da değer `warmup_minimal`. Yani bir güvenilirlik kapısı (önceki E3), bu verilerde her şeyi çekimser bırakır.

### 4.3 Sonuç

- Hacim dışı özelliklerin en umut verici olanları **tuple sayısı** ve **akış başına paket**.
- Ancak bunların benign yoğun indirmeye karşı etkisini ölçecek bağımsız veri **yok**:
  - 2018 Benign'de patlama yok (p90 değeri 1,4 pps),
  - Wi-Fi kaydında bu alanlar yok.
- Dört Wi-Fi adayı hiçbir eşik veya kural seçiminde kullanılmadı.

**Yeni kural önerilmedi.** Herhangi bir aday kural, ancak yeni v2 benign oturumlarında ve üçüncü bir offline veri kaynağında önceden kayda geçirilmiş bir hipotez olarak test edilebilir. O zamana kadar yalnız **araştırma adayı** sayılır.

### 4.4 Eksik kanıtlar (soru 4)

1. **Pencere başına kaynak, tuple ve protokol payı içeren benign yoğun trafik:** Yeni v2 ledger ile en az 4 oturum, 4 koşul, ≥7,4 saat.
2. **Benign kayıtlarda baseline değerleri:** Artık kaydediliyor; henüz hiç ölçülmedi.
3. **Üçüncü bağımsız offline DDoS kaynağı:** Benign yoğun indirme de içermeli.
4. **İzole laboratuvar saldırı doğrulaması:** Ayrı izin gerektirir; bu planda yok.
5. **Farklı ağlarda tekrar:** Tek oturum, tek koşul (`mixed`) ve tek ağ (kafe) var.
6. **Wi-Fi katmanı bağlamı:** Kalabalık, hava zamanı ve yeniden iletim bilgisi. Mevcut yakalama tasarımıyla ölçülemez; ancak ev ağı ile kafe ağı karşılaştırması dolaylı fikir verebilir.

---

## 5. PortScan fiziksel kabulü için kesin gereksinimler

`portscan_behavior` **live_candidate** olarak kalıyor; değişiklik yapılmadı.

### 5.1 Bu bilgisayarda salt okuma kontrolü (8 Aralık 2026)

| Ön koşul | Durum |
|---|---|
| Npcap servisi | Running (System) |
| `dumpcap.exe`, `tshark.exe` | Mevcut |
| Fiziksel Wi-Fi adaptörü | 1 adet, Up. 1 IPv4 ve 1 IPv6 adresi var (değerler kaydedilmedi). |
| Ağ profili | **Public** |
| Windows Güvenlik Duvarı | Domain/Private/Public açık, gelen trafik varsayılanı (engelle) |
| Loopback dışı dinleyen TCP soketi | 23 adet |
| Bilgisayarda nmap | Yok. Gerekli de değil: bu bilgisayar hedef ve sensör rolünde. |

### 5.2 Kesin gereksinimler

1. **Ağ izole olmalı; kafe veya başka paylaşımlı ağ olamaz.** Paylaşımlı ağda şu sorunlar var:
   - Yoklama başkalarının altyapısından geçer.
   - İstemci izolasyonu yoklamayı engelleyebilir.
   - Ağ sahibinin izni yoktur.

   Uygun seçenekler:
   - **(a)** Kullanıcıya ait, uplink'i çıkarılmış bir seyahat router'ı (plandaki C rolü).
   - **(b)** Telefonun hotspot'u, mobil veri **kapalı** olarak. Bu durumda telefon hem erişim noktası hem tarayıcı olur. Hotspot'un mobil veri kapalıyken çalışıp çalışmadığı test günü önce doğrulanmalıdır.
2. **Telefonun tarayıcı yeteneği netleşmeli** (telefonun işletim sistemi henüz bilinmiyor):
   - Planın `nmap -sS` komutları ham soket ister. Root'suz Android'de (ör. Termux) yalnız `-sT` (TCP connect) çalışır.
   - Güvenlik duvarı probları düşürdüğünde `-sT` de yalnız SYN paketleri üretir. Dedektör bunları aynı şekilde sayar: SYN var, ACK yok, ≥20 farklı port / 10 sn.
   - Ancak OS'un SYN yeniden denemeleri zamanlamayı değiştirir. Testten önce plan komutları `-sT` için uyarlanmalı ve ağsız bir prova testi eklenmelidir.
   - iOS'ta nmap yoktur. Kullanılacak uygulama ve davranışı ayrıca belirlenmelidir.
3. **Görünürlük sınırı kabul edilmeli:** Yalnız telefondan bu bilgisayara yapılan **dikey** yoklama görünür. Yatay tarama (çok hosta tek port) bu düzende doğrulanamaz; çünkü filtre yalnız kendi adresleri seçer ve diğer hostların trafiği görünmez.
4. **Yerleşim:** Test sırasında bilgisayar yalnız laboratuvar SSID'sine bağlı olmalı. Adaptör izin kaydındaki GUID ile eşleşmeli (mevcut kodda zorunlu). Güvenlik duvarı açık kalmalı.
5. **Deneme seti** (plan bölüm 3.1):
   - 10 pozitif: 5 × 120 port (yüksek), 5 × 41 port (orta). Denemeler arasında ≥6 dk.
   - 1 birleştirme denemesi.
   - 5 negatif kontrol.
   - 1 FP bastırma denemesi.
   - En fazla 100 paket/sn, tek hedef, servis/OS tespiti yok.
6. **Başarı ölçütleri** (`live_validation.CRITERIA`):
   - 10/10 tespit.
   - Gecikme ≤2 pencere (≤20 sn).
   - Negatif kontrollerde 0 alarm.
   - Zincir: alarm → tespit → kanıt → olay → analist işlemi.
   - ≥8 saat, ≥4 oturum, 4 koşulda benign gözlem.
   - Yanlış alarm/saat %95 üst sınırı ≤0,5.
7. **Kayıt minimizasyonu:**
   - Test cihazlarının laboratuvar IP'leri yalnız izin kaydına yazılır.
   - Raporlarda "A" ve "B" rolleri kullanılır.
   - Normal SOC yakalaması analist bağlamı için maskeli uç ve port tutar. Bu, laboratuvar kayıtları için kabul edilmeli veya test sonrası anonim kopya üretilmelidir (bölüm 1.3'teki betik bunun için uyarlanabilir).

### 5.3 İzin, iptal ve süre sınırları: mevcut testlerle doğrulandı

| Test | Kapsam |
|---|---|
| `test_consent_validation_token_hashing_and_scope` | Kapsam doğrulama; token'ın yalnız hash'i saklanıyor |
| `test_consent_redeem_binds_adapter_expires_and_is_single_use` | Adaptöre bağlılık, süre dolumu, tek kullanım |
| `test_lab_window_sessions_never_outlive_the_consent_and_revoke_blocks` | Oturum izin süresini aşamıyor; iptal sonrası başlatma engelleniyor |
| `test_capture_args_bound_consented_limits` | `dumpcap` süre ve paket sınırları |
| `test_live_portscan_rehearsal_against_a_firewalled_windows_host` | Planlanan testin ağsız provası: `high` alarm ≤20 sn, kısa yoklama sessiz, zincir doğru |
| `test_only_the_narrow_portscan_rule_may_alert` | Canlı alarm verebilen tek kural PortScan |
| `test_dedup_cooldown_duplicate_evidence_and_false_positive_suppression` | M1 ve F1 adımlarının beklenen davranışı |
| `test_shadow_detector_deduplicates_windows_and_never_emits_live_alarms` | DDoS Shadow'da sıfır alarm |

---

## 6. Hangi dedektör canlı alarm verebilir? (soru 6)

| Dedektör | Kapı | Canlı alarm | Karar |
|---|---|---|---|
| `portscan_behavior` (dikey/yatay TCP yoklama) | live_candidate | **Evet** (dar deterministik kural) | Aynen kalır. `live_verified` için bölüm 5'teki fiziksel kabul ve ayrı onay gerekir. |
| `ddos_relative_window` | shadow_ready | Hayır | **Shadow'da kalır.** Benign FPR üst sınırı %8,8 (gerekli ≤%1); etkin pencere ≈61 (gerekli ≥300); yanlış alarm/saat üst sınırı 21,2 (gerekli ≤0,5); laboratuvar doğrulaması yok. |
| `single_source_flood` | shadow_ready | Hayır | Shadow. Canlı benign ve saldırı kanıtı yok. |
| `auth_abuse_rate` | shadow_ready | Hayır | Shadow. Yalnız sentetik kanıt var. |
| `beacon_periodicity` | shadow_ready | Hayır | Shadow. 30 dk kaydında 1 benign Shadow gözlemi üretti. |
| `dns_anomaly` | shadow_ready | Hayır | Shadow |
| `outbound_volume` | shadow_ready | Hayır | Shadow. Yedekleme ve senkronizasyon yanlış pozitif riski var. |
| `cicids2017_portscan_model` | research_only | Hayır | Araştırma |
| `ctu13_botnet_model` | blocked | Hayır | Kapalı. Botnet modeli canlıya alınmadı. |
| `suricata_live_engine`, `zeek_live_engine` | blocked | Hayır | Kapalı |

Bu görevde hiçbir kapı değişmedi. `decide_gate` kapıyı kendisi değiştirmez (`appliesAutomatically: false`).

---

## 7. Yeni fiziksel testten önce gereken izinler (soru 7)

Her biri **ayrı ve yazılı** olarak alınmalıdır. Önceki 15 dk ve 30 dk izinleri geçersizdir.

1. **Cihaz ve ağ sahipliği:** Bilgisayar (A), telefon (B) ve erişim noktası (C; telefon hotspot'u ise B ile aynı cihaz) size ait mi? SSID adı ve uplink'in kapalı olduğunun teyidi. Kafe veya başkasına ait ağ **kapsam dışı**.
2. **Tarayıcı aracı:** Telefonun işletim sistemi, kullanılacak uygulama veya komut (`-sT` / `-sS`) ve deneme başına sınırlar (≤200 port, ≤100 paket/sn, tek hedef).
3. **PortScan denemeleri:** En fazla 17 deneme (10 pozitif, 1 birleştirme, 5 negatif, 1 FP), tarih ve en fazla 90 dakikalık zaman aralığı.
4. **Canlı yakalama izni (`portscan_lab`):** Adaptör (yalnız izin kaydında), toplam süre, yalnız laboratuvar SSID'si, ham PCAP'in saklanmayacağının teyidi.
5. **Laboratuvar kayıtlarının saklanması:** Maskeli uç ve port içeren normal SOC kayıtlarının test sonrası ne kadar tutulacağı ve anonim kopyaya indirgenip indirgenmeyeceği.
6. **Benign ölçüm izni (ayrı):** Yeni v2 ledger ile 4 koşulda en az 8 saat, gün ve saat aralıkları. Kafe gibi paylaşımlı ağlarda yapılıp yapılmayacağı açıkça belirtilmeli.
7. **Kapı değişikliği:** Sonuçlar görüldükten sonra `portscan_behavior` için `live_verified` onayı. DDoS için her adım (Shadow'dan çıkış, izole saldırı laboratuvarı) ayrı ve önceden bildirilmiş izin gerektirir.

**Eski kayıtlar için bekleyen kararlar** (fiziksel test izni değil):
- Bölüm 1.5'teki orijinal dosya seçenekleri (1–3).
- GUID maskelemesi tamamlandı (bölüm 1.4).

---

## 8. Testler

| Paket | Sonuç |
|---|---|
| `deploy/professional-live` backend (tümü, `PYTHONPATH=../professor-demo`, `.venv`) | **111/111 PASS** (önceki 108 + 3 yeni) |
| DDoS skor regresyonu (`experiments.py` → `experiments.json`) | Bit bit aynı |
| Skor ayrıştırması = dedektör skoru (`feature_effects.py`, tüm pencerelerde `assert`) | PASS |
| Anonim kopyaların taranması | 0 bulgu |
| Orijinal dosyaların SHA-256 değerleri (önce/sonra) | 6/6 değişmedi |

Frontend bu görevde değişmedi; bu yüzden Vitest çalıştırılmadı. Yeni ledger alanları yalnız ekleme ve frontend ayrıştırıcısı bunları kullanmıyor.

## 9. Değişen ve yeni dosyalar

| Dosya | Değişiklik |
|---|---|
| `deploy/professional-live/live_measurement.py` | `ddos_window_features`: baseline agregaları, `offsetSeconds`, `sourceCountUncertain`. `ddos_episodes`: sessiz aralıkta bölme. `BenignLedger`: göreli zaman başlangıcı. |
| `deploy/professional-live/test_live_measurement.py` | 3 yeni test; 1 test yeni alanlara güncellendi; gerçek GUID → sentetik |
| `deploy/professional-live/test_local.py` | Gerçek GUID → sentetik |
| `docs/evidence/live-ids-next-acceptance/` (yeni) | `privacy_inventory.py`, `privacy-inventory-wifi-30min.json`, `anonymize_copy.py`, iki anonim kopya, `feature_effects.py`, `feature-effects.json` |
| Bölüm 1.4'teki 5 rapor + 1 kanıt JSON'u | Yalnız adaptör GUID'i `{…}` ile maskelendi (kullanıcı onayıyla) |
| `graphify-out/` | `graphify update .` |

**Değişmeyenler:**
- `ddos_relative_window.py`, `live_ids.py`, `live_alerts.py`, `capture.py`
- Eşik, modeller, ZIP'ler
- 30 dk oturumunun orijinal dosyaları
- Eski raporların GUID dışındaki içeriği
- AFET360
