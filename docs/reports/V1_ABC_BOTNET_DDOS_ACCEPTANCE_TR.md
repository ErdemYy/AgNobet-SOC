# AğNöbet — Paket A+B+C Botnet ve DDoS Bağımsız Doğrulama ve Kabul Raporu

7 Aralık 2026. Bu rapor, kullanıcı onayıyla indirilen **Paket A** (CTU-13-Extended Senaryo 6 `Menti` + Senaryo 12 `NSIS.ay`), **Paket B** (CSE-CIC-IDS2018 2 Mart Botnet-Ares) ve **Paket C** (CSE-CIC-IDS2018 21 Şubat DDoS `LOIC-UDP` + `HOIC` + benign kontrol) verileri üzerinde yürütülen veri bütünlüğü, senaryo-ayrımlı Botnet genellemesi, çapraz-domain aktarım (CTU-13 → 2018 AWS), 5 saniyelik hedef penceresi DDoS modellemesi (LOIC-UDP ↔ HOIC ve 2018 → 2017 çapraz-veri kümesi), `offline_replay` doğrulaması ve canlı kullanım engellerini belgeler.

Mevcut PortScan modeli, önceki CTU-13 araştırma modelleri, profesyonel Next.js SOC arayüzü, Windows paketleri (`windows-showcase-20261207`, `windows-candidate-20261207-v2`), Docker, PostgreSQL/Redis ve AFET360 kaynakları korunmuştur. Frontend kaynak dosyalarına dokunulmamış, yeni Windows ZIP üretilmemiş ve hiçbir yeni model canlı Wi-Fi alarmına bağlanmamıştır.

---

## 1. İndirme, HTTP Range ve Veri Bütünlüğü · PASS

- **Depolama (Git deposu dışı):** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\abc-botnet-ddos-20261207\`
- **Toplam indirilen veri:** **11 dosya**, **`3.452.336.127` bayt (`3,452 GB`)** — onaylı ~3,452 GB kapsamıyla birebir aynı.
- **Disk bütçesi:** İndirme öncesi `104,80 GiB`, indirme sonrası **`101,19 GiB`** boş (`≥ 40 GiB` güvenli taban korundu). 53,46 GB ve 44,79 GB'lık tam ZIP arşivleri **indirilmedi**; S3'ten yalnızca ZIP64 Central Directory ofsetleriyle `HTTP 206 Partial Content` çekildi ve her üyenin ZIP **`CRC-32`** + yerel **`SHA-256`** doğrulaması geçti (`download-manifest.json`).
- **Akış halinde işleme:** `18,28 GB` (`part 1`) ve `2,12 GB` (`part 2`) PCAP'ler diske açılmadan doğrudan `zlib` ham deflate akışından işlendi.

| Paket | Dosyalar | Sıkıştırılmış İndirme | Açılmış Eşdeğer | Doğrulama |
| --- | --- | ---: | ---: | --- |
| **Paket A** (`CTU-13` Sc 6 `Menti` + Sc 12 `NSIS.ay`) | 2 `.truncated.pcap.bz2` + 2 `.binetflow` | `954.019.835 B` (`0,954 GB`) | Akış (`bz2`) | `Content-Length` + SHA-256 **PASS** |
| **Paket B** (`2018` Mar 2 Botnet, `172.31.69.{26,26a,29,30}`) | 4 kurban PCAP (`HTTP 206`) | `136.290.724 B` (`0,136 GB`) | `216,7 MB` | `HTTP 206` + `CRC-32` + SHA-256 **PASS** |
| **Paket C** (`2018` Feb 21 DDoS, `.28` part 1–2 + `.10` benign) | 3 PCAP (`HTTP 206`) | `2.362.025.568 B` (`2,362 GB`) | `20,46 GB` *(akış)* | `HTTP 206` + `CRC-32` + SHA-256 **PASS** |
| **Toplam** | **11 dosya** | **`3,452 GB`** | — | **11/11 PASS** |

---

## 2. Paket A — Yeni Görülmemiş Botnet Aileleri (`Menti` ve `NSIS.ay`)

`ctu13_extended.py` (`agnobet-pcap-flow-v1`, 20 B TCP temel başlık) ile çıkarım sonuçları (`0` etiket çakışması):
- **Senaryo 6 (`Menti`):** `6.602 / 7.480` Normal (%88,3) ve **`4.616 / 4.630` Botnet (%99,7)** (`197` C&C + `4.419` diğer).
- **Senaryo 12 (`NSIS.ay`, P2P):** `6.772 / 7.619` Normal (%88,9) ve **`1.572 / 2.149` Botnet (%73,2)** (`22` C&C + `1.550` diğer).

Geçmiş test sonuçları değiştirilmeden ve `Menti`/`NSIS.ay` hiçbir geliştirme adımına sokulmadan iki model test edildi:
1. **Dondurulmuş birincil CTU-13 modeli** (`Train: Neris+Virut, Val: Murlo`, SHA-256 `eaf89b53...`)
2. **Genişletilmiş 3-aile LightGBM modeli** (`Train: Neris+Virut+Murlo, Val: Rbot`, `sqrt_balanced`, SHA-256 `a2fb42497443b68c...`, `offline_replay` marj farkı `0,0` — **PASS**) ve **Logistic Regression baseline**

| Model → Görülmemiş Test Ailesi | Tekil Destek (`N` / `B` / `CC`) | `ROC-AUC` | `Precision` | `Recall` | `Botnet F1` | `Macro F1` | `FPR` | Matris `[[TN,FP],[FN,TP]]` | `Botnet-CC` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| Dondurulmuş → **Menti (Sc 6)** | `3.045` / `2.059` / `195` | `0,9995` | `0,9980` | `0,9942` | **`0,9961`** | `0,9967` | `%0,13` | `[[3041, 4], [12, 2047]]` | **`194/195` (%99,5)** |
| Dondurulmuş → **NSIS.ay (Sc 12)** | `4.285` / `1.387` / `22` | `0,7812` | `0,9291` | `0,0851` | `0,1559` | `0,5129` | `%0,21` | `[[4276, 9], [1269, 118]]` | `0/22` (%0,0) |
| **3-Aile LGB → Menti (Sc 6)** | `2.987` / `2.059` / `195` | **`0,9995`** | **`0,9990`** | **`0,9942`** | **`0,9966`** | **`0,9971`** | **`%0,07`** | `[[2985, 2], [12, 2047]]` | **`194/195` (%99,5)** |
| **3-Aile LGB → NSIS.ay (Sc 12)** | `4.217` / `1.385` / `22` | **`0,9517`** | **`0,9802`** | `0,2505` | **`0,3991`** | `0,6443` | **`%0,17`** | `[[4210, 7], [1038, 347]]` | `0/22` (%0,0) |
| **3-Aile LGB → Birleşik (`Menti+NSIS.ay`)** | `7.134` / `3.444` / `217` | **`0,9824`** | **`0,9963`** | `0,6951` | **`0,8189`** | **`0,8749`** | **`%0,13`** | `[[7125, 9], [1050, 2394]]` | **`194/217` (%89,4)** |
| LR Baseline → Birleşik (`Menti+NSIS.ay`) | `7.134` / `3.444` / `217` | `0,9176` | — | — | `0,8276` | — | `%0,71` | *(5,5× yüksek FPR)* | — |

**Değerlendirme (Aynı Ağ / Farklı Aileler · PASS, P2P C&C Sınırlı):** `Murlo`'nun eğitime eklenmesi görülmemiş `Menti`'de **`0,9966` F1 (`%0,07` FPR)** korurken, P2P `NSIS.ay` üzerinde ROC-AUC'u **`0,7812` → `0,9517`**'ye ve F1'i **`0,1559` → `0,3991`**'e yükseltti; ancak P2P `Botnet-CC` (`0/22`) sıkı eşikte kaçırıldı.

---

## 3. Paket B — Farklı Ağ (Cross-Domain) Botnet Aktarımı (`CTU-13 → CSE-CIC-IDS2018`) · FAIL

- 4 kurban PCAP'inden (`172.31.69.{26,26a,29,30}`, `909.860` paket, `65.632` tam akış) UNB saldırı takvimine göre (C2 `18.219.211.138`, `10:11–11:34` ve `14:24–15:55` AST) `30.064` C2 akışı (`7.557` tekil vektör) ve saldırı dışı `16.026` benign akış (`14.436` tekil vektör) ayrıldı.
- **Belirsizlik notu:** Resmî 2018 ML CSV'leri 5-tuple içermediğinden etiketleme saldırı takvimine dayanır; C2 sunucusu `18.219.211.138` ile nominal pencere dışında da `15.609` akış gözlenmiştir (bunlar benign kümeden hariç tutuldu).
- **Dondurulmuş CTU-13 LightGBM (`eaf89b53...`) → 2018 AWS Botnet-Ares sonuçları:**
  - **ROC-AUC:** **`0,4707`** (rastgele `0,50`'nin altında)
  - **Precision / Recall / F1:** `0,0308` / **`0,0296`** (`224/7.557`) / **`0,0302`**
  - **Macro F1 / FPR:** `0,2688` / **`%48,75`** (`7.037/14.436`), Matris `[[7399, 7037], [7333, 224]]`
  - **Kök neden:** 2011 CVUT üniversite ağı (54 B kesilmiş TCP) ile 2018 AWS bulut ağı (Ares HTTP-8080 C2) arasındaki ağır **domain shift** (`pos` medyan skoru `0,190` < `neg` medyan skoru `0,245`).

---

## 4. Paket C — DDoS (`LOIC-UDP` & `HOIC`) Akış Kapasitesi ve 5 Saniyelik Hedef Penceresi Modelleri

Toplam **`214.075.081` paket** diske açılmadan işlendi:
- **2018 `LOIC-UDP` (`10:09–10:43` AST, `part 1`):** `203.041.910` paket (`203.018.692` UDP, `20.900` ICMP, `1.396` TCP), **`409` pencere**, `62.306–100.834 pkt/s` (medyan `99.993 pkt/s`), `100` tekil akış, `2–13` görünen kaynak; `256_evict = 0` (az sayıda sabit UDP 5-tuple).
- **2018 `HOIC` (`14:05–15:05` AST, `part 2`):** `10.839.758` paket (`10.835.676` TCP), **`692` pencere**, `0,2–2.006 pkt/s` (medyan `1.735 pkt/s`), **`1.743` medyan tekil akış** (en çok `2.027`), `1–14` görünen kaynak; **`256_evict = 2.348`** (`8.192_evict = 0` — canlı 256 akış sınırı yüksek-akışlı TCP DDoS'ta ağır kapasite kaybı yaşıyor!).
- **2018 Benign kontroller:** `.10` sunucusu (`4.776` pencere, medyan `1,4 pkt/s`, pik `454,8 pkt/s`, `1–66` kaynak, `256_evict = 235`); `.28` saldırı dışı (`1.568` pencere, medyan `0,2 pkt/s`, pik `7,4 pkt/s`, `1–4` kaynak).

### 5 Saniyelik Hedef Penceresi Modelleri (LightGBM vs Logistic Regression Baseline)

| Deney | Destek (`Test N / P`) | LR (`AUC` / `F1` / `FPR`) | LGB `AUC` | LGB `Prec` / `Rec` / `F1` | LGB `Macro F1` / `FPR` | Matris `[[TN,FP],[FN,TP]]` | Çarşamba Tek-Kaynak `DoS` Yanlış DDoS İşaretleme |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| **HOIC → görülmemiş LOIC-UDP** | `1.568` / `409` | `1,0000` / `0,9988` / `%0,06` | **`1,0000`** | **`1,0000` / `1,0000` / `1,0000`** | **`1,0000` / `%0,00`** | `[[1568, 0], [0, 409]]` | **`0/727` (%0,0)** |
| **LOIC-UDP → görülmemiş HOIC** | `1.568` / `692` | `0,9654` / `0,0000` / `%0,00` | `0,9673` | `0,0000` / **`0,0000`** / **`0,0000`** | `0,4096` / `%0,00` | `[[1568, 0], [692, 0]]` | `0/727` (%0,0) |
| **Çapraz-Veri (`2018 → 2017 DDoS`)** | `370` / `570` | `0,4994` / `0,2249` / `%3,78` | `0,5897` | `1,0000` / **`0,0175`** / **`0,0345`** | `0,3019` / `%0,00` | `[[370, 0], [560, 10]]` | **`0/727` (%0,0)** |

- **Kritik DDoS bulgusu 1 (Ölçek ve protokol asimetrisi):** Daha düşük hacimli TCP `HOIC` (`1.735 pkt/s`) üzerinde eğitilen model `LOIC-UDP`'yi (`99.993 pkt/s`) **`%100` (`409/409`, `0` FP)** yakalarken, yalnızca `100.000 pkt/s` UDP seli üzerinde eğitilen model `1.735 pkt/s` TCP `HOIC`'i eşik altında bıraktı (`0/692`, ancak `AUC = 0,9673`).
- **Kritik DDoS bulgusu 2 (Çapraz-ağ / ölçek kayması):** `2018 → 2017` çapraz-veri kümesi testinde `FPR %0,0` ve `0/727` DoS karışıklığı korunsa da recall **`%1,75` (`10/570`)** kaldı; çünkü 2017 DDoS pencereleri (`0,8–881,4 pkt/s`, NAT arkasında `1–4` kaynak) 2018'in benign zirvesiyle (`454,8 pkt/s`) örtüşmekte ve 2018 DDoS eğitim ölçeğinin (`1.735–100.000 pkt/s`) çok altında kalmaktadır.
- **Offline replay doğrulaması:** `win_cross_dataset_2018_to_2017.model.txt` (`sha256: 13359e6ca12cc62d39a1ecdeb4a2dca2622184467933abccc0d608f0d46b41dd`) yeniden yükleme paritesi `0,0` (**PASS**), ancak çapraz-ağ genellemesi **FAIL** olduğundan canlı alarma bağlanmadı.

---

## 5. Kabul Tablosu ve Canlı Kullanım Engelleri

| Yetenek / Deney | Durum | Özet |
| --- | --- | --- |
| A+B+C indirme, `HTTP 206` Range, `CRC-32` ve `SHA-256` bütünlüğü | **PASS** | 11/11 dosya (`3,452 GB`), `101,19 GiB` boş disk. |
| CTU-13 Botnet (Aynı ağ, 6 aile — `Menti` + `NSIS.ay` görülmemiş) | **PASS (Araştırma)** | `Menti` F1 `0,9966` (`%0,07` FPR), birleşik `Menti+NSIS.ay` F1 `0,8189` (`%0,13` FPR), `offline_replay` **PASS**. |
| Botnet Çapraz-Domain Aktarım (`CTU-13 → 2018 AWS`) | **FAIL** | `AUC 0,4707`, recall `%2,96`, FPR `%48,75` — ağır domain shift kanıtlandı. |
| DDoS 5 sn Pencere (`2018 HOIC → 2018 LOIC-UDP`, aynı ağ) | **PASS (Araştırma)** | F1 `1,0000`, FPR `%0,00`, `0/727` DoS karışıklığı. |
| DDoS 5 sn Pencere (`2018 LOIC-UDP → HOIC` & `2018 → 2017`) | **FAIL** | Ölçek ve ağ kayması nedeniyle recall `%0,0` / `%1,75`. |
| Canlı Wi-Fi otomatik Botnet / DDoS alarmı | **BLOCKED** | Çapraz-domain (farklı ağ) genellemesi başarısız ve yerel Wi-Fi benign adaptasyonu/kalibrasyonu henüz yapılmadı. |
| DoS / Brute Force / Web çok sınıflı modeller | **BLOCKED** | Bağımsız çoklu kampanya + 5-tuple etiketli PCAP desteği yok. |
| Frontend değişikliği / Yeni Windows ZIP | **NOT RUN** | Bu aşamada frontend değişikliği gerekmedi; yeni ZIP üretilmedi. |

---

## 6. AğNöbet'i Nihai Ürüne Ulaştırmak İçin Kalan Somut İşler

1. **Çok-ağlı (Multi-Domain) Eğitim + Yerel Benign Kalibrasyon:** Tek ağda eğitilen Botnet ve DDoS modelleri farklı ağda (`CTU-13 → 2018` ve `2018 → 2017`) çökmektedir. Çözüm:
   - **Botnet:** `CTU-13` (6 aile) + `CSE-CIC-IDS2018` (2 Mart) + `CICIDS2017` (Cuma Bot) **birleşik çok-ağlı eğitim** + **hedef ağa (yerel Wi-Fi) özgü benign kalibrasyon** (veya yerel ağ temel profiline göre normalize edilen özellikler).
   - **DDoS (5 sn pencere):** Mutlak `packets_per_second` yerine **yerel ağın benign taban çizgisine göre göreli oranlar** (`pps / baseline_pps`, `tuples / baseline_tuples`, protokol sapması, ICMP/UDP/SYN yoğunluğu) ile çok-ağlı pencere dedektörü eğitilmesi.
2. **Gerçek Windows Wi-Fi Uzun Süreli Benign FPR Kabulü:** Çok-ağlı aday modellerin gerçek Wi-Fi benign trafiğinde (en az 10–30 dk pasif oturumlar) `FPR ≤ %1` doğrulaması.
3. **Nihai `FINAL` Windows Paketi:** 1–2. adımlar **PASS** olduğunda yeni temiz çıkarım Windows ZIP'inin üretilip tam `acceptance.cjs` testinden geçirilmesi.
