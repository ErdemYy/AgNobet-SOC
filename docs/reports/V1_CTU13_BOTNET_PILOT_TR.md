# AğNöbet — CTU-13-Extended Botnet Pilot Raporu

7 Aralık 2026. Bu rapor, kullanıcı onayıyla indirilen **CTU-13-Extended** (normal + botnet + arka plan, başlık-kesilmiş PCAPNG ve çift yönlü `.binetflow` etiketli) 4 farklı botnet ailesi senaryosu üzerinde `agnobet-pcap-flow-v1` çıkarım uyumluluğunu, kesin eşleşme oranlarını, veri sızıntısız senaryo-ayrımlı Botnet/Normal eğitimini, 4-aile Leave-One-Family-Out (LOFO) çapraz aile testlerini, kontrollü offline replay doğrulamasını ve kalan kabul koşullarını belgeler.

Mevcut AğNöbet modelleri, kaynak kodları, frontend dosyaları, Windows paketleri (`windows-showcase-20261207`, `windows-candidate-20261207-v2`), Docker, PostgreSQL/Redis ve AFET360 kaynakları korunmuştur. Bu aşamada yeni Windows ZIP paketi üretilmemiş, hiçbir model canlı Wi-Fi alarmına bağlanmamış ve hiçbir zararlı çalıştırılabilir dosya (`.exe`/`.zip`) indirilmemiştir.

---

## 1. İndirme Boyutları, Kaynaklar ve Veri Bütünlüğü · PASS

- **Resmî kaynaklar:** Stratosphere IPS CTU-13 (`https://www.stratosphereips.org/datasets-ctu13/`) ve CTU-13-Extended (`https://www.stratosphereips.org/blog/2015/7/17/new-dataset-ctu-13-extended-now-includes-pcap-files-of-normal-traffic`), doğrudan `https://mcfp.felk.cvut.cz/publicDatasets/CTU-Malware-Capture-Botnet-{42,49,51,54}/`.
- **Depolama yolu (Git deposu dışı):** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\ctu13-extended-pilot-20261207\`
- **Toplam indirme boyutu:** **`4.503.661.712` bayt (`4,504 GB`)** — 8 GB sınırının altında.
- **Disk bütçesi:** İndirme öncesi `109,22 GiB`, indirme sonrası **`103,84 GiB`** boş (≥ 40 GiB güvenli taban korundu). `.truncated.pcap.bz2` dosyaları diske açılmadan doğrudan `bz2` akışından okundu.
- **Atıf:** Sebastian Garcia, Martin Grill, Jan Stiborek, Alejandro Zunino, *An empirical comparison of botnet detection methods*, Computers & Security, Vol. 45, pp. 100–123, 2014 (DOI: `10.1016/j.cose.2014.05.011`).

| Senaryo | Klasör ID | Botnet Ailesi | Davranış / Protokol | `.binetflow` (bayt) | `.truncated.pcap.bz2` (bayt) | PCAP SHA-256 (ilk 16) |
| --- | --- | --- | --- | ---: | ---: | --- |
| **Senaryo 1** | Botnet-42 | **Neris** | IRC, HTTP, SMTP spam, tıklama | 386.629.271 | 1.252.138.402 | `0d3761fcc0e51303` |
| **Senaryo 8** | Botnet-49 | **Murlo** | HTTP/TCP C&C, tıklama | 403.955.463 | 510.214.012 | `2d15d99bbd106e20` |
| **Senaryo 10** | Botnet-51 | **Rbot** | IRC C&C + yoğun ICMP DDoS | 179.074.339 | 625.377.649 | `472625615345f3d0` |
| **Senaryo 13** | Botnet-54 | **Virut** | HTTP/IRC spam, dosya bulaşma | 262.668.288 | 883.604.288 | `f6b03fd8bcf2767b` |
| **Toplam** | — | **4 ayrı aile** | — | **1.232.327.361** | **3.271.334.351** | **`4,504 GB`** |

Tam manifest ve SHA-256 kayıtları: `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\ctu13-extended-pilot-20261207\download-manifest.json`

---

## 2. `agnobet-pcap-flow-v1` ve Başlık-Kesilme Uyumluluğu · PASS (Kritik Teknik Bulgu)

1. **Dosya biçimi ve zaman hizalaması:** CTU-13-Extended `.truncated.pcap.bz2` kayıtları **PCAPNG** (`magic: 0a0d0d0a`, Ethernet `EN10MB`) biçimindedir. Paket zaman damgaları `.binetflow` `StartTime` sütunuyla **CEST (UTC+02:00)** saat diliminde birebir hizalanmıştır.
2. **54 bayt TCP başlık kesilmesi bulgusu:** CTU-13-Extended, gizlilik amacıyla TCP çerçevelerini **`54` bayta** (`14` Ethernet + `20` IPv4 + `20` TCP temel başlık) keserek TCP seçeneklerini (`options`, örn. MSS/Timestamps/SACK) kaldırmıştır.
   - **Sıkı 128 bayt `capture.endpoints()` testi** (Senaryo 8 ilk 300.000 paket): `header_size > len(l4)` kontrolü nedeniyle `0` TCP akışı tamamlanabilmiş, `556` TCP akışı `missing_transport_or_ip_length` ile çekimser kalmış, yalnızca `1.528` UDP akışı tamamlanmıştır (`111` kesin eşleşme).
   - **20 bayt TCP temel başlık çözücüsü (`endpoints_ctu13_base_tcp`) testi:** `agnobet-pcap-flow-v1`'in 16 özelliğinin hiçbiri TCP seçeneklerini kullanmaz (`sport`, `dport`, `ip_bytes`, `tcp_flags` ve `header_size` 54 bayt içinde eksiksizdir; **hiçbir alan uydurulmadı**). Bu çözücüyle aynı 300.000 pakette `410` TCP FIN+ACK + `29` TCP RST kurtarıldı, `missing_transport_or_ip_length` `0`'a indi ve kesin eşleşme `167`'ye (+%50,5) çıktı.
3. **Etiket sınıflandırması (`Background`, `Normal`, `Botnet`, `C&C`):**
   - `Background` (`1,18M–2,87M` satır/senaryo): Doğrulanmamış kampüs arka plan trafiği; etiketlenmemiş gürültü barındırabileceği için **eğitim ve testten tamamen çıkarıldı**.
   - `Normal`: Doğrulanmış benign üniversite konakları (`y = 0`).
   - `Botnet`: `Botnet-CC` (C&C akışları) ve `Botnet-Other` (spam, tarama, tıklama, diğer botnet trafiği) alt etiketleriyle ayrı izlendi (`y = 1`).

---

## 3. Senaryo Bazında Kesin Eşleşme Oranları (`max_flows = 8192`)

Toplam **`204.246.096` paket** doğrudan `.bz2` akışından işlendi; **5-tuple + protokol + zaman (±2 s) + süre (±2 s) + toplam paket sayısı** kesin eşleştirmesiyle **`99.915` doğrulanmış akış** elde edildi (**`0` etiket çakışması**).

| Senaryo (Aile) | `.binetflow` Background | `.binetflow` Normal (TCP/UDP) | `.binetflow` Botnet (TCP/UDP / ICMP) | Kesin Eşleşen Normal | Kesin Eşleşen Botnet (`CC` / `Other`) | Toplam Yazılan |
| --- | ---: | ---: | --- | ---: | --- | ---: |
| **Sc 1 (Neris)** | 2.753.288 | 30.387 (`30.339`) | 40.961 (`40.959` / `2`) | **27.409** (%90,3) | **15.723** (`219` / `15.504`, %38,4) | **43.132** |
| **Sc 8 (Murlo)** | 2.875.281 | 72.822 (`72.625`) | 6.127 (`6.126` / `1`) | **4.983** (%6,9) | **553** (`3` / `550`, %9,0) | **5.536** |
| **Sc 10 (Rbot)** | 1.187.592 | 15.847 (`15.123`) | 106.352 (`375` / **`105.977`**) | **6.326** (%41,8) | **30** (`0` / `30`, TCP/UDP'de %8,0) | **6.356** |
| **Sc 13 (Virut)** | 1.853.207 | 31.939 (`31.861`) | 40.003 (`39.993` / `10`) | **30.291** (%95,1) | **14.600** (`398` / `14.202`, %36,5) | **44.891** |

- **Önemli bulgu (Senaryo 10 — Rbot):** Senaryo 10'daki botnet akışlarının **`%99,65`'i (`105.977` satır) ICMP DDoS selidir**. `agnobet-pcap-flow-v1` yalnızca TCP/UDP akışlarını çıkardığından bu senaryoda yalnızca `30` TCP/UDP botnet akışı eşleşmiştir (ICMP saldırıları için hedef penceresi gözlemcisi gerekir).

---

## 4. Senaryo-Ayrımlı Eğitim, Baseline ve 4-Aile Çapraz Doğrulama Sonuçları

Veri sızıntısını önlemek için her deneyde:
- Eğitim, validation ve test **bütünüyle farklı botnet senaryolarından (ve farklı günlerden)** oluşturuldu.
- Aynı `float32` 16-özellik vektörü ve önceki bölümlerde görülen yön-bağımsız 5-tuple hash'leri validation ve testten çıkarıldı.
- Model seçimi, Platt kalibrasyonu ve çalışma eşiği (`FPR ≤ %1` hedefiyle) **yalnızca Validation** üzerinde seçildi; Test tek kez puanlandı.
- Karşılaştırılan modeller: L2-regularize sınıf-dengeli **Logistic Regression** baseline ve **LightGBM** (`unweighted`, `sqrt_balanced`, `balanced`).

| Deney (Test Edilen Görülmemiş Aile) | Eğitim / Val Senaryoları | Tekil Test Desteği (`Normal` / `Botnet`) | Baseline LR (`AUC` / `F1` / `FPR`) | LightGBM (`Mod` / `AUC`) | LightGBM Test `Prec` / `Rec` / `F1` | LightGBM `Macro F1` / `FPR` | Karışıklık Matrisi `[[TN,FP],[FN,TP]]` | `Botnet-CC` Yakalama |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Birincil (Test: Rbot · Sc 10)** | Tr: `Neris+Virut`, Val: `Murlo` | `2.580` / `29` *(düşük destek)* | `0,9021` / `0,0000` / `%0,08` | `balanced` / **`0,9176`** | `0,7647` / `0,4483` / **`0,5652`** | `0,7807` / **`%0,16`** | `[[2576, 4], [16, 13]]` | `0/0` *(CC yok)* |
| **LOFO (Test: Neris · Sc 1)** | Tr: `Murlo+Virut`, Val: `Rbot` | `15.508` / **`7.998`** | `0,9634` / `0,8153` / `%0,92` | `balanced` / **`0,9670`** | **`0,9923`** / **`0,6799`** / **`0,8069`** | **`0,8647`** / **`%0,27`** | `[[15466, 42], [2560, 5438]]` | **`186/215` (%86,5)** |
| **LOFO (Test: Virut · Sc 13)** | Tr: `Neris+Murlo`, Val: `Rbot` | `8.780` / **`8.913`** | `0,9304` / `0,7065` / `%0,50` | `unweighted` / **`0,9317`** | **`0,9905`** / **`0,7286`** / **`0,8396`** | **`0,8575`** / **`%0,71`** | `[[8718, 62], [2419, 6494]]` | **`386/394` (%98,0)** |
| **LOFO (Test: Murlo · Sc 8)** | Tr: `Neris+Rbot`, Val: `Virut` | `2.614` / `227` | `0,8203` / `0,1389` / `%1,57` | `sqrt_balanced` / **`0,8309`** | `0,3649` / **`0,1189`** / **`0,1794`** | `0,5667` / `%1,80` | `[[2567, 47], [200, 27]]` | **`3/3` (%100,0)** |

### Aileler Arası Genelleme ve Dürüst Sınırlılık Analizi

- **Güçlü çapraz-aile başarımı (`Neris` ↔ `Virut` ve `Botnet-CC`):** Görülmemiş `Neris` üzerinde **`0,8069` F1 (`%0,27` FPR, `%86,5` C&C recall)** ve görülmemiş `Virut` üzerinde **`0,8396` F1 (`%0,71` FPR, `%98,0` C&C recall)** elde edildi. LightGBM tüm 4 deneyde Logistic Regression baseline'ı ROC-AUC'ta geçti ve `Rbot` ile `Virut`'ta F1 bakımından belirgin üstünlük sağladı.
- **Açık zayıflık (`Murlo` Botnet-Other kaçırma):** `Neris+Rbot` ile eğitilen model, görülmemiş `Murlo`'nun **`3/3` C&C akışını yakalamasına rağmen**, `Murlo`'nun C&C dışı HTTP/TCP botnet trafiğinin (`Botnet-Other`) `%89,3`'ünü kaçırmıştır (`24/224`, genel recall `%11,89`, FPR `%1,80`).
- **Destek sınırı (`Rbot`):** Birincil testteki `Rbot` (Senaryo 10) ağırlıklı ICMP olduğu için yalnızca `29` tekil TCP/UDP botnet akışıyla test edilmiştir; bu tek başına yüksek hacimli bir bağımsız test desteği değildir.

---

## 5. Kontrollü Offline Replay Doğrulaması · PASS

Birincil araştırma modeli diske kaydedildi, yeniden yüklendi ve ayrılmış `Rbot` test akışları üzerinde offline replay paritesi doğrulandı:
- **Artefakt:** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\ctu13-extended-pilot-20261207\models\primary_train_neris_virut_val_murlo_test_rbot.model.txt`
- **SHA-256:** `eaf89b53b7579f1f79c1c600ca2737502e0ca8420421f0542f9b180f7d02b22e`
- **Platt kalibrasyon:** `a = 0,225153`, `b = -1,657692`, çalışma eşiği `0,269558`
- **Offline replay marj farkı:** `0,0` (**`PASS`**)
- **Canlı Wi-Fi durumu:** **BLOCKED (bağlanmadı)** — gerçek Wi-Fi benign trafiğinde uzun süreli FPR ölçümü ve farklı ağ (CVUT dışı) doğrulaması yapılmadan canlı alarm sistemine bağlanamaz.

---

## 6. Eksik Kalan Kabul Koşulları ve Sonraki Veri İhtiyacı

1. **Botnet için kalan koşullar:**
   - `Murlo` benzeri farklı ailelerin non-C&C trafiğini kapsamak için CTU-13-Extended'den ek 2 aile (ör. Senaryo 6 `Menti` `0,68 GB` + Senaryo 12 `NSIS.ay` P2P `0,28 GB`) ve/veya farklı ağdan (`CSE-CIC-IDS2018` Bot günü) çapraz-domain doğrulaması.
   - Gerçek Windows Wi-Fi üzerinde uzun süreli benign trafikte kalibre FPR ≤ `%1` doğrulaması.
2. **DDoS, DoS, Brute Force ve Web saldırıları için sonraki veri ihtiyacı (yeni kullanıcı onayı gerektirir):**
   - **DDoS & Bot çapraz-ağ (Öncelik 1):** `CSE-CIC-IDS2018` (`s3://cse-cic-ids2018/`, `--no-sign-request`) içinden seçili 1 DDoS günü (`Wednesday-21-02-2018`) + 1 Bot günü (`Friday-02-03-2018`) kurban makine PCAP + CSV dosyaları (~`10–25 GB`, indirme öncesi kesin bayt envanteri çıkarılacaktır).
   - **DDoS çoklu gün / pencere dedektörü (Öncelik 2):** `CICDDoS2019` tek günlük alt küme (tam 179 GiB arşiv yerine seçili saldırı pencereleri + benign kontrol).
   - **ICMP DDoS kapsamı:** Senaryo 10 (`Rbot`) bulgusu, ICMP tabanlı DDoS/botnet selinin tek-akış TCP/UDP çıkarıcısı yerine mevcut 5 saniyelik hedef penceresi gözlemcisi (`TargetWindowStream`) üzerinden modellenmesi gerektiğini doğrulamıştır.
