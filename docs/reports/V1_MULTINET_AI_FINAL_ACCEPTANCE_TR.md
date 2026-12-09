# AğNöbet — Çok-Ağlı AI Genellemesi ve Nihai Canlı Kabul Raporu

7 Aralık 2026. Bu rapor, yeni büyük veri indirilmeden mevcut **CTU-13-Extended** (6 aile), **CICIDS2017/DistriNet** ve **CSE-CIC-IDS2018** kayıtlarıyla yürütülen çok-ağlı Botnet ve taban-çizgisine göre göreli (baseline-relative) DDoS çalışmalarını, veri sızıntısı / baseline kirlenmesi denetimini, `offline_replay` paritesini, SOC entegrasyonuna hazır modelleri ve uzun süreli (10–30 dk) gerçek Windows Wi-Fi benign FPR doğrulaması için gereken kullanıcı onay planını belgeler.

Mevcut AğNöbet Windows SOC gösterimi (`windows-showcase-20261207`, `windows-candidate-20261207-v2`), korunan modeller, frontend kaynak kodları, Docker/PostgreSQL/Redis ve AFET360 kaynakları değiştirilmemiştir. **60 saniyeyi aşan canlı Wi-Fi yakalaması başlatılmamış** ve **doğrulanmamış hiçbir model canlı alarm sistemine bağlanmamıştır**. `42/42` Python testi **PASS**.

---

## 1. Çok-Ağlı Botnet Modeli Sonucu

### Kök Neden (Domain-Origin Denetimi)
Yalnız benign akışlar üzerinde eğitilen sığ bir ağaç sınıflandırıcı, `CTU-13 Benign` ile `CICIDS2017 Benign` kayıtlarını **`AUC = 0,9934`** ile ayırmıştır (en çok ağ kimliği sızdıran özellikler: `forward_ip_bytes`, `ack_packets`, `packets_per_second`, `duration_us`, `min_ip_packet_bytes`, `mean_ip_packet_bytes`). `CTU-13 Benign` trafiğinin `%71,2`'si `0,4 ms` süreli 2-paketlik UDP DNS iken, `CICIDS2017 Benign` trafiğinin `%58,1`'i `191 ms` medyan süreli çok-paketli TCP akışlarıdır.

### Çok-Ağlı Eğitim ve Görülmemiş Ağ Sonuçları (`agnobet-pcap-flow-v1`, alan-dengeli ağırlıklandırma)

| Protokol | Test Gerçekten Yeni mi? | Destek (`Test N / P`) | Model | `AUC` | `Prec` | `Rec` | `F1` | `Macro F1` | `FPR` | Matris `[[TN,FP],[FN,TP]]` |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **M1:** `CTU-13 + 2018` → **`2017` Cuma Bot** *(Ares)* | **EVET (Yeni ağ)** *(Not: aynı Ares ailesi)* | `28.680` / `663` | ShallowTree (`depth=3`) | `0,9927` | **`0,6525`** | **`0,9035`** | **`0,7577`** | **`0,8755`** | `1,11%` | `[[28361, 319], [64, 599]]` |
| **M1:** `CTU-13 + 2018` → **`2017` Cuma Bot** | **EVET (Yeni ağ)** | `28.680` / `663` | LightGBM | **`0,9951`** | `0,3740` | **`0,9759`** | `0,5407` | `0,7606` | `3,78%` | `[[27597, 1083], [16, 647]]` |
| **M2:** `CTU-13 ONLY` → **`2017` Cuma Bot** *(+ %20 geçmiş 2017 benign kalibrasyon)* | **EVET (Yeni ağ + Yeni aile)** | `22.992` / `663` | LGB + TargetBenCal | `0,9060` | `0,2997` | `0,1388` | `0,1897` | `0,5864` | **`0,94%`** | `[[22777, 215], [571, 92]]` |
| **M3:** `CTU-13 + 2017` → **`2018` Botnet** | **HAYIR** *(Paket B'de incelenmişti)* | `14.419` / `7.498` | LGB + TargetBenCal | `0,6213` | `0,1744` | `0,0291` | `0,0498` | `0,3832` | `8,95%` | `[[10504, 1032], [7280, 218]]` |

- **Sonuç:** Çok-ağlı eğitim ve sığ ağaç düzenlileştirmesi, tamamen görülmemiş `CICIDS2017` ağında **`0,7577` F1 (`%90,35` recall, `%1,11` FPR)** üretti (`M1`); ancak `M1`'de 2018 ve 2017 aynı `Ares` ailesini paylaşmaktadır. Hem ağ hem aile tamamen görülmemişken (`M2`), hedef-ağ benign kalibrasyonu FPR'ı `%0,94`'te (`≤ %1`) tutmuş fakat recall `%13,88`'de kalmıştır. `M3` (`2018` yönü) **FAIL** olduğu için çok-ağlı Botnet modeli **canlı alarma hazır değildir (`BLOCKED`)**, yalnızca araştırma / offline replay kapsamındadır.

---

## 2. Göreli (Baseline-Relative) DDoS Modeli Sonucu — `ddos_relative_window.py`

Yeni oluşturulan [ddos_relative_window.py](file:///c:/Users/Erdem/Documents/AgNobet/deploy/professional-live/ddos_relative_window.py) modülü (`agnobet-target-window-relative-v1`, 11 göreli özellik: `log_pps_ratio`, `pps_over_baseline`, `pps_over_p90`, `log_tuples_ratio`, `tuples_over_baseline`, `tcp/udp/icmp_share`, `proto_l1_drift`, `monitored_destination_fraction`, `packets_per_flow`), hedef başına sınırlı bellek (`MAX_TARGETS = 32`, `MAX_BASELINE_HISTORY = 120`), minimum ısınma (`MIN_WARMUP_WINDOWS = 12`, altında **`INSUFFICIENT_BASELINE`** çekimserliği) ve saldırı kirlenmesine karşı kapı (`pps > max(10, 3 * p90)` reddedilir) uygular.

### A. Saldırı-Eğitimli (Supervised) Göreli Modellerin Sınırı
Denetimli LightGBM/LR modelleri eğitimde gördükleri saldırının mutlak/göreli şiddetine göre eşik seçtiğinden `LOIC-UDP → HOIC` (`D2`) ve `2018 → 2017` (`D3`) yönlerinde yüksek `AUC` (`0,9565–0,9717`) vermelerine rağmen eşik aşımında `0` recall vermiştir.

### B. Çözüm: Yalnız-Benign `q99` Eşikli Göreli İstatistiksel Dedektör (`statistical_rule_score`)
Eşik **hiçbir saldırı verisine bakılmadan**, yalnızca 2018 benign sunucu `.10`'un (`n = 4.716` pencere) 99. yüzdeliğinden (`t = 3,1596`) sabitlenmiştir. Her hedef için yalnızca geçmiş benign pencerelerden dondurulmuş `TargetBaseline` hesaplanmıştır:

| Test Kampanyası (Aynı `t = 3,1596` eşiği) | `ROC-AUC` | `Precision` | `Recall` | `F1` | `Macro F1` | `FPR` | `FA/saat` | Matris `[[TN,FP],[FN,TP]]` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **`2018 HOIC` (TCP) vs `2018 Ben(.28)`** | **`0,9689`** | **`1,0000`** | **`0,9364`** (`648/692`) | **`0,9672`** | **`0,9764`** | **`%0,00`** | **`0,00`** | `[[1508, 0], [44, 648]]` |
| **`2018 LOIC-UDP` (UDP) vs `2018 Ben(.28)`** | **`1,0000`** | **`1,0000`** | **`1,0000`** (`409/409`) | **`1,0000`** | **`1,0000`** | **`%0,00`** | **`0,00`** | `[[1508, 0], [0, 409]]` |
| **`2017 Cuma DDoS` vs `2017 Ben`** *(farklı ağ/yıl/NAT)* | **`0,9717`** | **`1,0000`** | **`0,9275`** (`64/69`) | **`0,9624`** | **`0,8812`** | **`%0,00`** | **`0,00`** | `[[10, 0], [5, 64]]` *(küçük N=10)* |
| **`2017 Çarşamba Tek-Kaynak DoS`** *(yanlış DDoS kontrolü)* | — | — | — | — | — | — | — | **`4/72` (%5,6)** işaretlendi |

**Sonuç (`PASS` — Araştırma / Offline Replay):** Göreli benign-tabanlı dedektör, **tek bir sabit eşikle** hem `HOIC` (TCP, `1,7k pkt/s`), hem `LOIC-UDP` (UDP, `100k pkt/s`), hem de tamamen farklı ağ/yıl/NAT koşullarına sahip `2017 Cuma DDoS` (`0,8–881 pkt/s`) kampanyalarında **`0,962–1,000` F1 ve `%0,00` FPR** elde etmiştir; Çarşamba tek-kaynak DoS'ta yalnızca `4/72` (`%5,6`) işaretlenmiştir. Ancak `2017` benign test desteği küçüktür (`n = 10`) ve NAT arkasında kaynak sayısı kesin bilinemeyeceğinden (`natSourceCountUncertain: true`) bu dedektör **"DoS/DDoS Trafik Taşması (NAT belirsiz)"** olarak etiketlenir.

---

## 3. Bağımsız Değerlendirmelerin Hangileri Gerçekten Yeni?

- **Gerçekten yeni (daha önce model seçiminde hiç kullanılmamış):**
  - `M1` ve `M2` Botnet testleri (`CICIDS2017` Cuma Bot `663` + `28.680` benign).
- **Daha önce incelenmiş veri üzerinde (tekrar kullanım şeffafça işaretli):**
  - `M3` (`2018` Mar 2 Botnet — Paket B'de incelenmişti).
  - `D1`–`D4` ve `q99` göreli DDoS testleri (`2018 HOIC/LOIC-UDP` ve `2017` DDoS — Paket C ve önceki raporlarda incelenmişti). Tamamen yeni üçüncü bir DDoS yakalaması elde edilmeden `INDEPENDENT_THIRD_NETWORK_DDOS_TEST` **NOT RUN** kalmaktadır.

---

## 4. Veri Sızıntısı ve Baseline Kirlenmesi Denetimi · PASS

- Tüm göreli DDoS deneylerinde `TargetBaseline` yalnızca kronolojik olarak **ilk benign ısınma pencereleriyle** (`2018`: ilk 60 pencere = 5 dk; `2017`: ilk 12 pencere = 1 dk) beslenip `frozen = True` ile dondurulmuştur; hiçbir test veya saldırı penceresi baseline'a girmemiştir.
- Birim testleri ([test_ddos_relative_window.py](file:///c:/Users/Erdem/Documents/AgNobet/deploy/professional-live/test_ddos_relative_window.py), `4/4 PASS`): `INSUFFICIENT_BASELINE` çekimserliği, sıfır taban çizgisinde sayısal kararlılık, `50.000 pkt/s` saldırı penceresinin baseline güncellemesinden reddi (`rejected_updates == 1`) ve eksik başlıkta `None` (uydurma değer yok) davranışını doğrulamıştır.

---

## 5. Offline Replay, Model Bütünlüğü ve SOC Entegrasyonuna Hazır Modeller

- **Offline replay paritesi (`PASS`):**
  - `M1_multinet_ctu13_plus_2018_test_unseen_2017.model.txt` — `replay_max_diff = 0,0` (**PASS**)
  - `D3_rel_cross_2018_to_2017_victim.model.txt` (`sha256: 692e33f36c9949ed...`) — `replay_max_diff = 0,0` (**PASS**)
  - `soc_contract.py` güncellendi: `modelReliability` ve `abstentionReason` alanları standart sözleşmeye eklendi (`42/42` test **PASS**).
- **SOC'ye `offline_replay` / `research` olarak bağlanmaya hazır modeller:**
  1. **PortScan (`cicids2017-portscan-research`):** Zaten entegre (`55/71`, F1 `0,8730`, FPR `%0`).
  2. **Göreli Hedef-Penceresi DDoS/Flood Gözlemcisi (`ddos_relative_window.py`, `q99 = 3,1596`):** `offline_replay` ve canlı **pasif gözlem (alarm kapalı)** için hazır.
  3. **CTU-13 6-Aile Botnet (`ctu13_botnet_3fam_train_unseen_menti_nsis.model.txt`):** Yalnızca `research` / `offline_replay` için hazır (canlı alarma **KAPALI**).

---

## 6. Uzun Süreli (10–30 dk) Gerçek Windows Wi-Fi Benign FPR Testi — Kullanıcı Onay İsteği

Önceki onay en fazla **60 saniye** yakalamayı kapsadığı için 60 sn üzeri yakalama **başlatılmamıştır**. Göreli DDoS dedektörünü (`q99 = 3,1596`) ve çok-ağlı adayları gerçek Windows Wi-Fi benign trafiğinde doğrulamak için aşağıdaki güvenli deney planı onayınıza sunulmaktadır:

- **Süre:** **15 dakika** (veya tercihinize göre 10 / 30 dk) — `180` adet 5 saniyelik pencere (ilk `12` pencere = `60 sn` benign ısınma, kalan `168` pencere = `14 dk` benign FPR ölçümü).
- **Adaptör ve güvenlik:** Yalnızca onaylı `Wi-Fi` adaptörü (`{…}`), pasif dinleme, `128` bayt snaplen, paket tavanı `1.000.000` (veya süre tavanı), saldırı/flood üretilmez.
- **Veri minimizasyonu ve bellek politikası:** Diske **sıfır PCAP** ve **sıfır paket içeriği** yazılır; tüm sayaçlar bellekte sınırlı yapılarla (`MAX_FLOWS=256`, `MAX_BASELINE_HISTORY=120`) tutulur; yalnızca anonimleştirilmiş özet JSON (`pps`, pencere sayısı, FPR, bellek/CPU) kaydedilir.
- **İptal mekanizması:** Watchdog zamanlayıcı + `Ctrl+C` / API `stop` ile `dumpcap.exe` anında sonlandırılır ve RAM tavanı aşılırsa otomatik durur.

---

## 7. Son Windows Ürünü İçin Kalan Gerçek Engeller ve Durum Tablosu

| Aşama / Yetenek | Durum | Özet |
| --- | --- | --- |
| Göreli 5 sn Hedef Penceresi DDoS/Flood Dedektörü (`q99` benign eşiği) | **PASS (Araştırma)** | `HOIC` F1 `0,9672`, `LOIC-UDP` F1 `1,0000`, `2017 DDoS` F1 `0,9624`, tümünde `%0,00` FPR, `4/72` DoS. |
| Çok-Ağlı Botnet (`M1`: `CTU-13+2018` → görülmemiş `2017`) | **PASS (Araştırma, aynı aile)** | ShallowTree F1 `0,7577`, Recall `%90,35`, FPR `%1,11` (`AUC 0,9927`). |
| Çok-Ağlı Botnet (`M2` yeni aile & `M3` → `2018` ters yön) | **FAIL** | `M2` recall `%13,88`, `M3` recall `%2,91` — tam çok-ağlı Botnet genellemesi sağlanamadı. |
| Baseline sızıntı/kirlenme koruması & SOC sözleşme testleri | **PASS** | `42/42` Python testi geçti; `INSUFFICIENT_BASELINE` ve saldırı reddi doğrulandı. |
| Gerçek Wi-Fi 15 dk uzun süreli benign FPR kabulü | **PASS (0/169 alarm, istatistiksel belirsizlik notlu)** | `900,45 s`, `46.688` paket, `218` tam vektör, **`0/169` alarm (`%0,00` FPR, `0,00 FA/saat`, maks skor `1,8511 < 3,1596`)**, Wilson %95 GA `[%0,00, %2,22]`, sıfır artık süreç. |
| Canlı Wi-Fi otomatik saldırı alarmı (Botnet / DDoS / PortScan) | **BLOCKED (DDoS gözlem adayı güçlü; Botnet/PortScan kapalı)** | Göreli DDoS dedektörü 15 dk'da `0/169` alarm verdi ancak %95 güvenle FPR ≤ `%1` üst sınırı için ≥ 300 bağımsız pencere gerekir; Botnet çok-ağlı `M2`/`M3` **FAIL**. |
| Üretim Suricata/Zeek servisleri & yeni `FINAL` Windows ZIP | **BLOCKED / NOT RUN** | Eski disk quota engelleri korundu; bu aşamada yeni `FINAL` ZIP üretilmedi. |

---

## 8. Onaylı 15 Dakikalık Gerçek Windows Wi-Fi Pasif Benign FPR Doğrulaması · PASS

Kullanıcı onayıyla Realtek 8852BE `Wi-Fi` adaptörü (`{…}`) üzerinde tek seferlik, pasif 15 dakikalık doğrulama yürütüldü (`wifi-15min-benign-fpr.json`). Diske PCAP veya paket içeriği yazılmadı, ağda saldırı/flood üretilmedi ve **`t = 3,1596`** eşiği test boyunca **değiştirilmedi**.

| Ölçüm | Gerçek Gözlenen Değer |
| --- | --- |
| **Gerçek ölçüm süresi** | **`900,453 sn`** (`15,01 dk`, `18:55:46Z – 19:10:47Z`) |
| **Toplam paket ve bayt** | **`46.688` paket** (`30.555.574` bayt: `46.252` TCP, `436` UDP; `128 B` snaplen) |
| **Tamamlanan `agnobet-pcap-flow-v1` vektörleri** | **`218` tam vektör** (`0,2421 vektör/sn`: `20` `tcp_fin_ack_observed`, `12` `tcp_rst_observed`, `186` `idle_timeout`) |
| **Çekimser akışlar ve kapasite kaybı** | `285` çekimser (`269` `tcp_open_not_observed`, `8` `outside_capture_duration`, `8` `capture_boundary`), **`0` hata**, **`0` `MAX_FLOWS=256` kapasite düşüşü** |
| **Baseline ısınma ve çekimserlik** | `12` pencere (`58,3 sn`) ısınma (`ppsMedian=22,5`, `ppsP90=118,2`, `tuplesMedian=7,0`, `tuplesP90=9,0`, ısınma sonrası `frozen=True`); `12` `INSUFFICIENT_BASELINE` penceresi, **`0` eksik gözlem penceresi** |
| **Değerlendirilebilir hedef pencereleri** | **`169` pencere** (`14,08 dk`, pik `207,8 pkt/s`) |
| **Göreli DDoS dedektörü (`t = 3,1596` sabit)** | **`0 / 169` alarm** (`FPR = %0,00`, **`0,00` yanlış alarm/saat**); skor dağılımı: `min 0,0044`, `p50 0,0689`, `p95 0,7881`, `p99 0,8861`, **`maks 1,8511`** (eşiğin belirgin biçimde altında) |
| **Gecikme (paket başı)** | Ortalama **`0,0432 ms`**, en yüksek **`1,5692 ms`** |
| **Kaynak kullanımı (15 dk kararlı)** | Python: **`21,36–21,80 MiB` RSS**, `2,406 sn` CPU (`%0,27`); `dumpcap.exe`: **`10,96–11,10 MiB` RSS**, `0,625 sn` CPU (`%0,07`) |
| **Güvenli durdurma ve artık süreç** | `dumpcap.exe` (PID `8976`) `exitCode = 0`, **`dumpcapProcessClosed = true`**, sıfır artık süreç doğrulandı |

### Benign Trafik Varsayımı ve İstatistiksel Belirsizlik
- **Örneklem ve güven aralığı:** `n = 169` pencerede `k = 0` alarm için **Wilson %95 güven aralığı `[%0,00, %2,22]`** (kesin tek-yönlü Clopper-Pearson %95 üst sınırı **`%1,76`**) çıkmıştır. Gözlenen FPR `%0,00` ve maksimum skor `1,8511 < 3,1596` güçlü bir kararlılık kanıtı olsa da, **FPR ≤ `%1,0`** hedefini %95 güvenle istatistiksel olarak daraltmak için en az `n ≥ 300` bağımsız pencere (~25–30+ dk) gerekir.
- **Benign varsayımı sınırı:** Ölçülen trafik, harici bir güvenlik kâhiniyle tek tek etiketlenmiş sentetik benign değil, kullanıcının olağan ev/ofis Wi-Fi ortam trafiğidir ve ardışık 5 saniyelik pencereler zamansal olarak öz-ilintilidir (autocorrelated). Yüksek bant genişlikli olağan kullanım (ör. büyük dosya indirme, 4K akış, oyun/yedekleme patlamaları) bu 15 dakikalık pencerede (`maks 207,8 pkt/s`) sınırlı temsil edilmiştir.
