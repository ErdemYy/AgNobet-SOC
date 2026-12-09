# AğNöbet — Botnet Genelleme Denetimi ve DDoS / Ek Aile Veri Kabul Raporu

7 Aralık 2026. Bu rapor, CTU-13-Extended Botnet pilotunun yeniden üretilebilirlik denetimini, `Murlo` düşük duyarlılığının teknik kök neden analizini, `Menti` (Senaryo 6) ve `NSIS.ay` (Senaryo 12) ile `CSE-CIC-IDS2018` (21 Şubat DDoS ve 2 Mart Botnet) için salt-okunur kesin dosya envanterlerini ve kullanıcı onayı bekleyen küçük, disk/RAM güvenli indirme kapsamını sunar.

Bu aşamada **yeni veri indirilmemiş**, **yeni Windows ZIP üretilmemiş**, **frontend dosyalarına dokunulmamış** ve mevcut test verisi yeni model seçiminde kullanılmamıştır. Korunan modeller, Windows paketleri (`windows-showcase-20261207`, `windows-candidate-20261207-v2`), Docker, PostgreSQL/Redis ve AFET360 kaynakları değiştirilmemiştir.

---

## 1. Mevcut Botnet Modelinin Doğrulanmış Başarıları ve Sınırlamaları

Mevcut CTU-13-Extended 4-aile pilotunun veri manifesti (`download-manifest.json`), değerlendirme kanıtı (`evaluation-results.json`) ve kaydedilen birincil LightGBM model artefaktı (`primary_train_neris_virut_val_murlo_test_rbot.model.txt`, SHA-256 `eaf89b53b7579f1f79c1c600ca2737502e0ca8420421f0542f9b180f7d02b22e`) yeniden doğrulandı (**PASS**).

- **Doğrulanmış başarılar (senaryo-ayrımlı, `float32` vektör ve 5-tuple tekilleştirilmiş):**
  - **Neris (Sc 1, görülmemiş):** F1 **`0,8069`**, Precision `0,9923`, Recall `0,6799` (`5.438/7.998`), Macro F1 `0,8647`, FPR **`%0,27`**, `Botnet-CC` yakalama **`186/215` (%86,5)**.
  - **Virut (Sc 13, görülmemiş):** F1 **`0,8396`**, Precision `0,9905`, Recall `0,7286` (`6.494/8.913`), Macro F1 `0,8575`, FPR **`%0,71`**, `Botnet-CC` yakalama **`386/394` (%98,0)**.
  - **Rbot (Sc 10, görülmemiş):** F1 **`0,5652`**, Precision `0,7647`, Recall `0,4483` (`13/29`), Macro F1 `0,7807`, FPR **`%0,16`**, ROC-AUC `0,9176` (Logistic Regression baseline F1 `0,0000`).
- **Doğrulanmış sınırlamalar:**
  - **Murlo (Sc 8, görülmemiş):** F1 **`0,1794`** (Recall `0,1189` — `27/227`, FPR `%1,80`), ancak `Botnet-CC` yakalama **`3/3` (%100,0)**.
  - **Rbot ICMP kapsama sınırı:** Senaryo 10 (`Rbot`) `.binetflow` botnet satırlarının **`%99,65`'i (`105.977/106.352`) `ICMP` DDoS selidir**. Mevcut `agnobet-pcap-flow-v1` çıkarıcısı yalnızca TCP/UDP akışlarını modellediğinden `Rbot` yalnızca `29` tekil TCP/UDP botnet akışıyla test edilebilmiştir.
  - **Canlı Wi-Fi kabulü eksik:** Gerçek Windows Wi-Fi benign trafiğinde uzun süreli FPR ve CVUT dışı ağ (domain shift) genellemesi henüz ölçülmemiştir.

---

## 2. Murlo Başarısızlığının Teknik Kök Neden Analizi

Tekilleştirilmiş `agnobet-pcap-flow-v1` özellik dağılımları (`murlo-root-cause-audit.json`) üzerinde yapılan salt-okunur denetim, `Murlo`'daki `%11,89` duyarlılığın 6 somut nedenini ortaya koymuştur:

| Aile / Alt Sınıf | Tekil Vektör | TCP / UDP | Medyan Süre (µs) | Medyan Paket (`fwd`,`rev`) | `rev_pkt==0` Oranı | Medyan Bayt (`fwd`,`rev`) | Port Sınıfı (`0`/`1`/`2`) |
| --- | ---: | --- | ---: | --- | ---: | --- | --- |
| **Neris `Botnet-Other`** | 11.712 | 10.546 / 4.958 | 7.078.136 | `(3, 1)` | **`0,49`** | `(144, 61)` | 13.778 / 1.600 / 126 |
| **Virut `Botnet-Other`** | 10.974 | 10.114 / 4.088 | 8.866.616 | `(3, 1)` | **`0,44`** | `(144, 136)` | 12.834 / 837 / 531 |
| **Murlo `Botnet-Other`** | 229 | 344 / 206 | **806.525** | **`(2, 1)`** | **`0,03`** | **`(128, 140)`** | **347 / 203 / 0** |
| **Murlo `Botnet-CC`** | 3 | 3 / 0 | 1.989.096 | `(6, 4)` | `0,00` | `(468, 442)` | 3 / 0 / 0 |
| **Murlo `Normal`** | 4.116 | 1.536 / 3.447 | 2.007 | `(1, 1)` | `0,01` | `(67, 164)` | 4.958 / 11 / 14 |

1. **Eğitim ailelerinin davranış farklılığı:** `Neris` ve `Virut` botnet akışlarının neredeyse yarısı (`%49` ve `%44`) cevapsız giden bağlantılardır (`reverse_packets == 0`, spam/tarama denemeleri) ve medyan süreleri `7,1–8,9 s` arasındadır. Buna karşın `Murlo` `Botnet-Other` akışlarının `%97`'si yanıt alır (`zero_rev = 0,03`) ve medyan süresi `0,81 s` ile 10 kat daha kısadır.
2. **C&C ile Botnet-Other ayrımı:** `Murlo` `Botnet-CC` (`(6, 4)` paket, `(468, 442)` bayt, `1,99 s`) profili `Neris`/`Virut` C&C akışlarına çok benzediği için **`3/3` (%100)** yakalanmıştır; kaçırılan `200` akışın tamamı `Botnet-Other` alt sınıfındadır (`24/224` = `%10,7`).
3. **Normal trafikle örtüşme:** `Murlo` `Botnet-Other` medyan paket/bayt profili (`(2, 1)` paket, `(128, 140)` bayt), `Murlo` `Normal` trafiğine (`(1, 1)` paket, `(67, 164)` bayt) çok yakındır; tek-akış istatistiğiyle ayrım sınırı dardır.
4. **Sınıf dengesizliği ve düşük eşleşme kapsamı:** `Murlo`'da `5.758` akış 60 sn oturum sınırını aştığı (`outside_capture_duration`) ve `49.909` TCP akışı `tcp_open_not_observed` olduğu için `6.126` TCP/UDP botnet akışından yalnızca `553` (`%9,0`, tekilleştirme sonrası `227`) eşleşmiştir.
5. **Eşik/kalibrasyon kayması:** `lofo_test_murlo` deneyinde modelin sıralama gücü yüksek kalmasına rağmen (**Test ROC-AUC = `0,8309`**), `Virut` validation kümesinde `FPR ≤ %1` için seçilen yüksek karar eşiği `Murlo`'da `FPR %1,80`'e kaymış ve `Murlo` `Botnet-Other` skorlarının çoğunu eşiğin altında bırakmıştır.
6. **TCP/UDP kapsama sınırı:** `Murlo` `Botnet-Other` akışlarının `%96,5`'i (`531/550`) `idle_timeout` ile kapanmıştır; uzun süreli TCP bağlantıları 60 sn sınırında elenmektedir.

---

## 3. CTU-13-Extended Ek Aileler — Kesin Dosya Listesi ve Boyutu (İndirilmedi)

Resmî `mcfp.felk.cvut.cz` sunucusundan `HEAD` sorgusuyla doğrulandı. İki senaryo da yerel pilotta **bulunmamaktadır** (`local=False`). Zararlı çalıştırılabilir `.exe`/`.zip` arşivleri listeye **alınmamıştır**.

| Senaryo / Aile | Dosya Adı | Resmî Bağlantı | Sıkıştırılmış / İndirme Boyutu | Açılmış Boyut Tahmini | Bütünlük Doğrulaması |
| --- | --- | --- | ---: | ---: | --- |
| **Sc 6 · Menti** (Botnet-47) | `capture20110816.truncated.pcap.bz2` | `https://mcfp.felk.cvut.cz/publicDatasets/CTU-Malware-Capture-Botnet-47/capture20110816.truncated.pcap.bz2` | **602.748.112 B** (`602,7 MB`) | `0 B` *(diske açılmadan `bz2` akışı; bellek içi ~2,5–3 GB)* | `Content-Length`, `ETag="23ed34d0-51b4d27ef9e00"`, indirme sonrası yerel SHA-256 |
| **Sc 6 · Menti** (Botnet-47) | `detailed-bidirectional-flow-labels/capture20110816.binetflow` | `https://mcfp.felk.cvut.cz/publicDatasets/CTU-Malware-Capture-Botnet-47/detailed-bidirectional-flow-labels/capture20110816.binetflow` | **76.780.048 B** (`76,8 MB`) | `76,8 MB` *(düz metin)* | `Content-Length`, `ETag="4939210-50de1021fe280"`, yerel SHA-256 |
| **Sc 12 · NSIS.ay** (Botnet-53, P2P) | `capture20110819.truncated.pcap.bz2` | `https://mcfp.felk.cvut.cz/publicDatasets/CTU-Malware-Capture-Botnet-53/capture20110819.truncated.pcap.bz2` | **229.772.717 B** (`229,8 MB`) | `0 B` *(diske açılmadan `bz2` akışı; bellek içi ~1,0–1,2 GB)* | `Content-Length`, `ETag="db20dad-51b5d869e8f00"`, yerel SHA-256 |
| **Sc 12 · NSIS.ay** (Botnet-53, P2P) | `detailed-bidirectional-flow-labels/capture20110819.binetflow` | `https://mcfp.felk.cvut.cz/publicDatasets/CTU-Malware-Capture-Botnet-53/detailed-bidirectional-flow-labels/capture20110819.binetflow` | **44.718.958 B** (`44,7 MB`) | `44,7 MB` *(düz metin)* | `Content-Length`, `ETag="2aa5b6e-5327e1418f000"`, yerel SHA-256 |
| **TOPLAM (Paket A)** | **4 dosya** | — | **`954.019.835 B` (`0,954 GB`)** | **`~121,5 MB` düz metin + `0` açılmış PCAP** | — |

---

## 4. CSE-CIC-IDS2018 (`s3://cse-cic-ids2018/`) Seçili Gün Envanteri (İndirilmedi)

Resmî AWS S3 kovası (`ca-central-1`, anonim `--no-sign-request`) ve ZIP64 Central Directory salt-okunur HTTP Range (`HTTP 206`) ile denetlendi.

### Kritik Bulgu 1 — Dev Tek Parça `pcap.zip` ve HTTP Range Çözümü
- `Original Network Traffic and Log data/Wednesday-21-02-2018/pcap.zip`: **`53,46 GB`** sıkıştırılmış (`80,60 GB` açılmış, 447 dosya).
- `Original Network Traffic and Log data/Friday-02-03-2018/pcap.zip`: **`44,79 GB`** sıkıştırılmış (`54,81 GB` açılmış, 443 dosya).
- Tam günlük `pcap.zip` indirmek bu makinenin **`103,84 GiB`** boş disk bütçesini aşmaktadır. Ancak S3 `HTTP 206 Range` desteklediği için ZIP64 Central Directory ofsetleriyle **yalnızca ilgili kurban makinelerin PCAP üyeleri** doğrudan çekilebilir.

### Kritik Bulgu 2 — Resmî ML CSV'lerinde 5-Tuple Eksikliği
- `Wednesday-21-02-2018_TrafficForML_CICFlowMeter.csv` (`328,9 MB`) ve `Friday-02-03-2018_TrafficForML_CICFlowMeter.csv` (`352,4 MB`) başlıkları HTTP Range (`0–1500 B`) ile doğrulandı: **`Flow ID`, `Src IP`, `Dst IP` ve `Src Port` sütunları bu CSV'lerde YOKTUR** (`Dst Port,Protocol,Timestamp,Flow Duration,...`).
- **Sonuç:** Bu CSV'ler PCAP ile 5-tuple üzerinden kesin eşleştirilemez! Ancak resmî UNB saldırı takvimi (saldırgan IP'ler, kurban IP'ler ve kesin zaman aralıkları) kullanılarak kurban makine PCAP'leri üzerinde doğrudan **(saldırgan IP ↔ kurban IP, zaman aralığı)** eşleştirmesi ve saldırı dışı saatlerde benign kontrol ayrımı yapılabilir.

### Seçili Kurban Makine PCAP Listesi (UNB Takvimine Göre)

| Gün / Saldırı Takvimi | ZIP İçi PCAP Üyesi | Sıkıştırılmış Boyut (İndirme) | Açılmış Boyut | Rol / Not |
| --- | --- | ---: | ---: | --- |
| **21 Şubat 2018 · DDoS-LOIC-UDP (`10:09–10:43`) & DDoS-HOIC (`14:05–15:05`)** | `pcap/UCAP172.31.69.28 part 1` | **2.051,1 MB** | 18.275,1 MB *(akışla işlenir)* | Ana DDoS kurbanı (`172.31.69.28`) |
| 21 Şubat 2018 · DDoS | `pcap/UCAP172.31.69.28 part 2` | **265,1 MB** | 2.124,0 MB *(akışla işlenir)* | Ana DDoS kurbanı (bölüm 2) |
| 21 Şubat 2018 · Benign kontrol | `pcap/capEC2AMAZ-O4EL3NG-172.31.69.10` | **45,7 MB** | 63,4 MB | Aynı gün saldırı almayan sunucu |
| **2 Mart 2018 · Botnet-Ares (`10:11–11:34`, `14:24–15:55`)** | `pcap/capEC2AMAZ-O4EL3NG-172.31.69.26` | **28,3 MB** | 48,4 MB | Botnet kurbanı (`172.31.69.26`) |
| 2 Mart 2018 · Botnet-Ares | `pcap/capEC2AMAZ-O4EL3NG-172.31.69.26a` | **9,8 MB** | 13,1 MB | Botnet kurbanı (`172.31.69.26` devam) |
| 2 Mart 2018 · Botnet-Ares | `pcap/capEC2AMAZ-O4EL3NG-172.31.69.29` | **48,9 MB** | 76,9 MB | Botnet kurbanı (`172.31.69.29`) |
| 2 Mart 2018 · Botnet-Ares | `pcap/capEC2AMAZ-O4EL3NG-172.31.69.30` | **49,3 MB** | 78,3 MB | Botnet kurbanı (`172.31.69.30`) |

*(Not: 2 Mart kurbanlarından `172.31.69.24`, S3 `pcap.zip` içinde yalnızca `0 B` bozuk `.lnk` kısayoludur; geçerli PCAP değildir.)*

---

## 5. Yeni Veri İndirilmeden Yapılabilen İyileştirmeler

1. **C&C ve Botnet-Other ayrıştırılmış raporlama:** Mevcut `ctu13_train_evaluate.py` zaten `Botnet-CC` ve `Botnet-Other` recall değerlerini ayrı üretmektedir; C&C yakalamanın 3 ailede `%86,5–%100` olduğu kanıtlanmıştır.
2. **ICMP için 5 saniyelik hedef penceresi tasarımı:** Mevcut `TargetWindowStream` (`cicids2017_target_windows.py`) zaten `ICMP` paketlerini `protocol_packets["ICMP"]` altında saymaktadır; Senaryo 10 (`Rbot`) ICMP seli üzerinde ek indirme yapmadan çevrimdışı hedef-pencere gözlemi (etiketsiz/araştırma tanısı) çıkarılabilir.
3. **Sızıntı koruması:** Mevcut `Neris`, `Virut`, `Rbot`, `Murlo` test sonuçları sabit geçmiş kanıt olarak dondurulmuştur; yeni model seçimi için bu test kümeleri tekrar kullanılmayacaktır.

---

## 6. DDoS ve Diğer Saldırı Modelleri İçin Gerçek Engeller

- **DDoS:** Çoklu bağımsız DDoS olayı ve benign pencereler olmadan tek akış veya pencere modeli genelleme kanıtı veremez (`CSE-CIC-IDS2018` 21 Şubat iki ayrı DDoS aracı — LOIC-UDP ve HOIC — ile + CICIDS2017 Cuma DDoS birlikte çapraz-ağ/çapraz-gün testine imkan verir). DoS ile DDoS ayrımı yalnızca paket hızıyla yapılmamalı, NAT belirsizliği (`natSourceCountUncertain: true`) korunmalıdır.
- **DoS / Brute Force / Web saldırıları:** Bağımsız ikinci kampanya/yakalama PCAP + güvenilir etiket desteği olmadan **BLOCKED**.
- **Canlı Wi-Fi alarmı:** Farklı ağ (domain shift) testi ve gerçek Wi-Fi üzerinde uzun süreli benign FPR ≤ `%1` doğrulaması tamamlanmadan **BLOCKED**.

---

## 7. Kullanıcıdan Onay Bekleyen Kesin İndirme Kapsamı

Mevcut boş disk alanı **`103,84 GiB`**, serbest RAM **`~5 GiB`**. Aşağıdaki 3 küçük paketin tamamı toplam **`3,45 GB`** indirme gerektirir ve diskte **`>99 GiB`** boş alan bırakır (hiçbir büyük PCAP diske açılmaz, akış halinde işlenir):

| Onay Paketi | Kapsam | Dosya Sayısı | Kesin İndirme Boyutu | Amaç |
| --- | --- | ---: | ---: | --- |
| **Paket A** | CTU-13-Extended Sc 6 (`Menti`) + Sc 12 (`NSIS.ay`) | 4 | **`0,954 GB`** | Botnet'te 2 yeni görülmemiş aile (`Murlo` boşluğunu ve P2P kapsamını test etmek) |
| **Paket B** | CSE-CIC-IDS2018 2 Mart Botnet (`172.31.69.{26,26a,29,30}`, HTTP Range) | 4 | **`0,136 GB`** | CTU-13 → CSE-CIC-IDS2018 **farklı ağ (cross-domain) Botnet testi** |
| **Paket C** | CSE-CIC-IDS2018 21 Şubat DDoS (`172.31.69.28` part 1–2 + `.10` benign, HTTP Range) | 3 | **`2,362 GB`** | **DDoS tek-akış + 5 sn hedef penceresi** (LOIC-UDP & HOIC) geliştirme ve çapraz-ağ testi |
| **Toplam (A+B+C)** | **Hepsi birlikte** | **11** | **`3,452 GB`** | **Disk sınırı (≤ 8 GB) ve ≥ 40 GiB tabanıyla tam uyumlu** |

---

## 8. Kabul Tablosu (PASS / FAIL / BLOCKED / NOT RUN)

| Kalem | Durum | Özet |
| --- | --- | --- |
| Mevcut CTU-13 4-aile sonuçlarının ve model SHA-256'sının denetimi | **PASS** | `Neris 0,8069`, `Virut 0,8396`, `Rbot 0,5652`, `Murlo 0,1794` ve model özeti doğrulandı. |
| Murlo düşük recall kök neden analizi | **PASS** | `zero_rev` (`0,03` vs `0,44–0,49`), süre (`0,81 s` vs `7–9 s`), `Normal` örtüşmesi, `Virut` eşik kayması ve `%9` eşleşme kapsamı nicel olarak kanıtlandı. |
| Rbot ICMP kapsam eksikliği raporu | **PASS** | `%99,65` ICMP oranı (`105.977` satır) belgelendi. |
| CTU-13 Sc 6 (`Menti`) + Sc 12 (`NSIS.ay`) salt-okunur envanteri | **PASS** | 4 dosya, toplam `0,954 GB`, yerelde yok, zararlı ikili hariç. |
| CSE-CIC-IDS2018 S3 salt-okunur envanteri & ZIP64 Range analizi | **PASS** | 53,46 GB / 44,79 GB tek parça ZIP tuzağı ve ML CSV 5-tuple eksikliği saptandı; HTTP Range ile `2,50 GB` kurban pilotu çıkarıldı. |
| Yeni ailelerle (`Menti`, `NSIS.ay`, 2018 Botnet) model eğitimi ve çapraz-domain testi | **BLOCKED** | Kullanıcıdan Paket A / B indirme onayı bekleniyor. |
| DDoS (2018 LOIC-UDP / HOIC) tek-akış ve 5 sn pencere modeli | **BLOCKED** | Kullanıcıdan Paket C indirme onayı bekleniyor. |
| Canlı Wi-Fi alarm entegrasyonu ve yeni Windows ZIP | **NOT RUN** | Bağımsız çapraz-domain kabulü ve uzun benign Wi-Fi FPR ölçümü sonrası açılacak. |
