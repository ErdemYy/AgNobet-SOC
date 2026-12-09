# AğNöbet — Gerçek AI Tehdit Tespiti ve Windows Ürün Kabul Raporu

7 Aralık 2026. Bu rapor, AğNöbet'in gerçek Windows Wi-Fi pasif yakalama zinciri, akış ve hedef penceresi telemetrisi, standart SOC olay sözleşmesi, bağımsız çoklu kampanya veri kümesi değerlendirmesi ve yeni temiz çıkarım Windows teslim adayının (`windows-candidate-20261207-v2`) doğrulanmış sonuçlarını özetler. Mevcut başarılı gösterim paketi (`windows-showcase-20261207`), sekiz korunan model dosyası, üç önceki Windows ZIP arşivi, PortScan araştırma modeli, PostgreSQL/Redis, Docker ve AFET360 kaynakları değiştirilmeden korunmuştur.

---

## 1. Gerçek Wi-Fi'de kaç tam akış ve model vektörü oluştu?

İki ayrı yetkili pasif Wi-Fi yakalama ölçümü yapıldı (adaptör: `Wi-Fi` — `Realtek 8852BE Wireless LAN WiFi 6 PCI-E NIC`, GUID `{…}`; sınırlar: ≤ 60 s, ≤ 100.000 paket, `128` bayt snaplen; diske PCAP yazılmadı, yük/içerik kaydedilmedi):

1. **36 saniyelik pasif akış kapanışı ve vektör doğrulaması** (`live-wifi-flow-verification.json`, izinli yerel benign HTTPS/DNS bağlantılarıyla):
   - **Gözlenen trafik:** `5.054` paket, `4.315.789` bayt, `36,484 s` süre.
   - **Tamamlanmış `agnobet-pcap-flow-v1` (16 özellik) model vektörü:** **9 tam akış vektörü** (`0,2467 vektör/s`).
     - **4 TCP** (`tcp_rst_observed`)
     - **5 UDP** (`idle_timeout`, 30 s `FLOW_TTL`)
   - **Çekimser bırakılan (kısmi) akışlar:** **22 akış** — tamamı `tcp_open_not_observed` (yakalama başlamadan önce açılmış uzun yaşayan TCP bağlantıları; kısmi akışlar hiçbir zaman tamamlanmış akış gibi sunulmadı).
   - **Performans ve hata:** `featureError: null`, ortalama işlem gecikmesi `0,02827 ms`, en yüksek `1,444 ms`, `0` kapasite düşüşü.
   - **Canlı 5 saniyelik hedef pencereleri:** **8 pencere** (`3,4–70,4 pkt/s`, `4–13` tekil gelen akış, `4–10` görünen kaynak, `0` eksik taşıma başlığı, `source_limit_hit: false`, `flow_limit_hit: false`).
2. **Kabul testi içindeki kısa pasif yakalama** (`windows-candidate-20261207-v2/qa/windows-acceptance.json`, `1,938 s`):
   - `31` paket (`29` TCP, `2` UDP), `8.817` bayt, `15 pkt/s`, **1 tam akış vektörü**, **2 çekimser akış**, `0` hata, ortalama `0,01537 ms`, `processClosed: true`, `detections: 0` (**`NO ATTACK OBSERVED`**).

Önceki 4,1 saniyelik kısa testte `0` tam vektör görülmesinin nedeni çıkarıcı hatası değil, yakalamanın herhangi bir TCP FIN+ACK/RST veya 30 saniyelik UDP zaman aşımı tamamlanmadan durdurulmuş olmasıdır. 36 saniyelik pasif doğrulama, `agnobet-pcap-flow-v1` çıkarıcısının gerçek Wi-Fi üzerinde `128` bayt snaplen paritesiyle gerçek tam akış vektörleri ürettiğini kanıtlamıştır.

---

## 2. Canlı AI çıkarımı doğrulandı mı?

- **Canlı özellik çıkarımı ve hedef penceresi gözlemi:** **PASS** (gerçek Wi-Fi'de 9 tam 16-özellikli vektör ve 8 beş saniyelik hedef penceresi üretildi).
- **Canlı Wi-Fi saldırı sınıflandırması / canlı alarm:** **BLOCKED (kasıtlı olarak kapalı)**.
  - Sebep: Mevcut `flow-bro-2026.11.1` ve `flow-csv-2026.11.1` modelleri `agnobet-flow-v1` (UNSW-NB15 / Bro şeması) ile eğitilmiştir ve canlı `agnobet-pcap-flow-v1` şemasıyla uyumsuzdur (`BLOCKED_FEATURE_SCHEMA_MISMATCH`).
  - `cicids2017-portscan-research` modeli aynı laboratuvar içi araştırma artefaktıdır (`live_eligible: false`); farklı ağda / gerçek Wi-Fi benign trafiğinde kalibre yanlış alarm oranı (FPR) ve bağımsız saldırı kampanyası doğrulaması yapılmadan canlı alarm olarak bağlanmamıştır.

---

## 3. PortScan hangi koşullarda çalışıyor?

- **Çalıştığı ortam:** `Model Laboratuvarı → OFFLINE REPLAY → PortScan` (paket içindeki sabit CICIDS2017 başlık kesiti, `source: offline_replay`, `alerts: 0`).
- **Model ve şema:** `cicids2017-portscan-research` (LightGBM, 120 ağaç, `agnobet-pcap-flow-v1`, SHA-256 `94e6a3c87bcec00709cd0c3d4c5935100f2b214a024aaaa6956876e59d4bcca1`, Platt kalibre eşik `0,316972`, ham marj eşiği `-4,595120`).
- **Bağımsız aynı-laboratuvar kampanya sonucu (korunan bilimsel ölçüm):** **55/71** tespit (`precision 1,0000`, `recall 0,7746`, `F1 0,8730`, `Macro F1 0,9258`, `FPR %0,0` — `0/365`, karışıklık matrisi `[[365, 0], [16, 55]]`).
- **Paket içi 5 saniyelik gösterim kesiti:** `997` tam akışın `995`'i PortScan-benzeri skor aldı (`day-7.jsonl` ile tam eşleşen `994/994` akış `PortScan` etiketli, `3` akışın hizalanmış etiket satırı yok). Bu kesit kalibrasyon zaman penceresinde (`1499450700`–`1499452800`) yer aldığı için yeni bağımsız başarı oranı olarak **sunulmaz**.
- **Çalışmadığı koşullar:** Farklı ağ/domain genellemesi ve canlı Wi-Fi alarmı doğrulanmamıştır.

---

## 4. Bot, DoS ve DDoS için gerçekten eğitilmiş ve test edilmiş modeller var mı?

**Hayır — bağımsız çoklu kampanya testini geçen Bot, DoS veya DDoS modeli yoktur (`BLOCKED`).**

- **Bot:** CICIDS2017 DistriNet ile `663` kesin akış kurtarıldı ancak tümü Cuma günkü tek ARES kampanyasına aittir. Günler arası açık-domain testte eğitilen 3 LightGBM adayı `0/663` recall ile **FAIL** verdi; yeni model yayımlanmadı.
- **DDoS:** 8.192 akış araştırma profilinde `22.728` kesin akış eşleşti ancak tümü Cuma günkü tek DDoS olayına aittir. Sabit ikili model `0/22.657` recall ile **FAIL** verdi. Beş saniyelik hedef penceresi gözlemcisi (`target-window-observer-v1`) hem offline replay'de (`665,2–686,0 pkt/s`, `657–963` akış, `1–2` görünen kaynak) hem canlı Wi-Fi'de çalışmaktadır; ancak bu **trafik gözlemidir**, kanıtlanmış AI DDoS tespiti değildir. NAT arkasındaki gerçek kaynak sayısı bilinmediğinden `natSourceCountUncertain: true` işaretlidir.
- **DoS:** 8.192 akış araştırma profilinde `959` GoldenEye ve `1` Slowhttptest akışı eşleşti; canlı 256 akış sınırında GoldenEye/Hulk/Slowhttptest kapasite kaybı nedeniyle `0` eşleşmede kaldı. Bağımsız ikinci kampanya olmadığından eğitim **BLOCKED**.
- **Brute Force / SSH / FTP / Web saldırıları:** Mevcut iki PCAP gününde (Çarşamba/Cuma) bağımsız çoklu kampanya ve PCAP-etiket desteği bulunmadığından **BLOCKED**.

---

## 5. Eksik sınıflar için hangi bağımsız veri gerekiyor?

Resmî kaynaklar doğrulandı (yeni büyük veri indirmesi **yapılmadı**; kullanıcı onayı bekleniyor). Bu bilgisayarda `C:` sürücüsünde **112,21 GiB** (`120.482.271.232` bayt) boş alan bulunmaktadır.

| Veri Kümesi | Resmî Kaynak | Gerçek Boyut | PCAP & Etiket Eşleştirme | Bağımsız Kampanya & Benign | Saldırı Türleri | Lisans / Atıf | `agnobet-pcap-flow-v1` Uyumu & Disk/RAM |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **A. CICDDoS2019** | `https://www.unb.ca/cic/datasets/ddos-2019.html` | Ham PCAP ~`179,44 GiB` (965 dosya); sıkıştırılmış arşiv ~`24,4–30 GB` | Ham PCAP + `CICFlowMeter-V3` CSV (`Flow ID`, IP/port/protokol, zaman, süre, paket sayıları, `Label`). UNB indirmesi form/kayıt gerektirir. | 2 ayrı gün (eğitim/test günleri ayrı) + yayımlanan benign kullanıcı profili | 12+ DDoS türü (NTP, DNS, LDAP, MSSQL, NetBIOS, SNMP, SSDP, UDP, SYN, TFTP, WebDDoS) | Yeniden dağıtım serbest; Sharafaldin vd. (ICCST 2019) atfı zorunlu | **Yüksek** (DDoS + 5 sn hedef penceresi için uygun). Tam arşiv **220+ GiB** disk gerektirir (mevcut 112 GiB `C:` sığmaz); **tek gün/alt küme** gerekir. |
| **B. CTU-13 Botnet** | `https://www.stratosphereips.org/datasets-ctu13/` (Stratosphere Lab / MEGA aynası) | Tam ham yakalamalar senaryo başına onlarca GB (örn. Senaryo 1 ~52 GB); **botnet-only PCAP** MB ölçeğinde; **CTU-13-Extended** başlık-kesilmiş (truncated) PCAP; `.binetflow` senaryo başına ~100 MB–1 GB | Ham/kesilmiş PCAP + Argus `.binetflow` (`botnet`, `legitimate`, `background`). Akış eşleşmesi 5-tuple + zaman + paket sayısıyla yapılır (Argus vs `agnobet-pcap-flow-v1` kapanış farkı küçük pilotta doğrulanmalı). | **13 ayrı senaryo**, farklı zararlı aileleri (Neris, Rbot, Virut, Murlo, NSIS.ay, Menti, Soguse) + normal & arka plan trafiği | Botnet C&C, spam, tıklama dolandırıcılığı, tarama, DDoS | Akademik araştırma için serbest; Garcia vd. (*Computers & Security*, 2014) atfı zorunlu | **Yüksek (Bot için en uygun pilot)**. Seçili 3–4 senaryo (`CTU-13-Extended` başlık PCAP + `.binetflow`) birkaç GB ile `112 GiB` diske rahatlıkla sığar. |
| **C. CSE-CIC-IDS2018** | `https://www.unb.ca/cic/datasets/ids-2018.html` · AWS Open Data `s3://cse-cic-ids2018/` (`--no-sign-request`, kayıt gerekmez) | Toplam ~`450 GB`; günlük ham `pcap.zip` ~`30–40+ GB` | Ham PCAP + `CICFlowMeter-V3` CSV (`Flow ID`, IP/port/protokol, zaman, süre, paket sayıları, `Label`). | Çoklu gün (farklı gün ve AWS makinelerinde ayrı saldırı senaryoları + benign profil) | Bot, DDoS, DoS (GoldenEye/Slowloris/Hulk/SlowHTTPTest), Brute Force (SSH/FTP), Web, Infiltration | Yeniden dağıtım serbest; Sharafaldin vd. (ICISSP 2018) + AWS Open Data atfı zorunlu | **Yüksek** (CICIDS2017 ile aynı aile, farklı ağ/gün). Tam arşiv sığmaz; AWS S3'ten **tekil gün/makine seçili pilot** indirilebilir. |

### Önerilen İlk Pilot (Kullanıcı İndirme Onayı Bekleyen)

`112 GiB` boş alan ve akademik bağımsızlık göz önüne alınarak **iki küçük, güvenilir pilot** önerilmektedir:

1. **Bot Pilotu (Öncelik 1):** `CTU-13` / `CTU-13-Extended` içinden **3–4 farklı botnet ailesi senaryosu** (ör. Senaryo 1 Neris, Senaryo 3 Rbot, Senaryo 5 Virut, Senaryo 6 Murlo) — başlık-kesilmiş PCAP + `.binetflow` etiketleri (~`2–8 GB` tahmini).
2. **DDoS / Bot Çapraz-Ağ Pilotu (Öncelik 2):** `CSE-CIC-IDS2018` (`s3://cse-cic-ids2018/`, `--no-sign-request`) içinden yalnızca **1 Bot günü** (`Friday-02-03-2018`) ve **1 DDoS günü** (`Wednesday-21-02-2018`) için seçili kurban makine PCAP + CSV dosyaları (~`10–25 GB` tahmini; indirme öncesi `aws s3 ls --no-sign-request` ile kesin bayt envanteri çıkarılacaktır).

---

## 6. Model sonuçları hangi kampanya ve yakalamalarda doğrulandı?

- **`flow-bro-2026.11.1` & `flow-csv-2026.11.1` (`agnobet-flow-v1`):** UNSW-NB15 Ocak ayrılmış test kümesi (4 etiketli replay + 2 sentetik regresyon fixture'ı; 8/8 doğrulandı). Canlı Wi-Fi'ye bağlanmaz (`BLOCKED_FEATURE_SCHEMA_MISMATCH`).
- **`cicids2017-portscan-research` (`agnobet-pcap-flow-v1`):** CICIDS2017 Cuma PCAP içinde 60 sn ambargolu, 5-tuple ve float32 vektör tekilleştirilmiş ayrılmış tarama kampanyaları (**55/71**, `F1 0,8730`, `FPR %0`).
- **CICIDS2017 açık-domain ikili adaylar:** Çarşamba → Cuma (Bot/PortScan/DDoS) testinde **FAIL** (`0` recall) — reddedildi.

---

## 7. Profesyonel SOC ekranlarının durumu nedir?

**PASS.** Mevcut profesyonel Next.js 16.4.6 SOC arayüzü (`/overview`, `/live`, `/model-lab`, `/orbital`, `/detections`, `/incidents`, `/telemetry`) korunmuştur:
- `tsc --noEmit` ve `next build` (standalone) sıfır hatayla geçti.
- `1366×768`, `1280×800` (tablet) ve `375×812` (mobil) görünümlerde yatay taşma yok, `pageErrors: []`, `external: []`.
- TR/EN dil geçişi, WebGL illüstratif küre (`DEMO`), offline replay paneli (`OFFLINE REPLAY` + `RESEARCH` karışıklık matrisi), Model Laboratuvarı ve Canlı Ağ İzleme (`LIVE`) doğrulandı.
- Backend'e eklenen yeni `socEvent`, `featureBreakdown`, `capacityTelemetry` ve `targetWindows` alanlarının arayüzde opsiyonel olarak gösterilmesi için [FRONTEND_CODEX_HANDOFF.md](FRONTEND_CODEX_HANDOFF.md) hazırlandı.

---

## 8. Son Windows paketinin yolu ve SHA-256 değeri nedir?

Yeni sürüm, mevcut başarılı gösterim (`windows-showcase-20261207`) bozulmadan ayrı klasörde üretildi. Bağımsız Bot/DoS/DDoS AI modelleri hâlâ `BLOCKED` olduğu için paket **`FINAL` olarak değil**, doğrulanmış Windows adayı (`windows-candidate-20261207-v2`) olarak etiketlenmiştir:

- **Yeni Windows ZIP yolu:** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\windows-candidate-20261207-v2\delivery\Agnobet-Professional-SOC-Showcase-v1-Windows.zip`
- **Boyut / Dosya sayısı:** `116.320.292` bayt (`3.787` dosya, açılmış `315.691.567` bayt)
- **SHA-256:** `a7e2b123f2d85514be92e3387ad98a886d355ab0ab72737ee3bf6ae2ca53aea5`
- **Temiz çıkarım klasörü:** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\windows-candidate-20261207-v2\extracted`
- **QA kanıtları:** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\windows-candidate-20261207-v2\qa\windows-acceptance.json` ve `worker-recovery.json`
- **Korunan referans ZIP (`windows-showcase-20261207`):** SHA-256 `2111eebc8ea921cd5bd5200dab3d1ff23de743807735c8d555f4a26ea506ca9b` (dokunulmadı).

---

## 9. Güvenlik ve performans kabulünün sonucu nedir?

**PASS.**
- **Python birim ve entegrasyon testleri:** **38/38 PASS** (`7,15 s`, yeni `soc_contract.py` çelişki/tekrar kontrolü ve canlı 5 sn pencere + kapasite telemetrisi testleri dahil).
- **Model işçisi dayanıklılığı (`test_worker_recovery.py`):** **PASS** — zorunlu zaman aşımı (`model_timeout`), süreç sonlandırma, soğuk kurtarma (`1.781 ms`) ve sıcak önbellek (`16 ms`) doğrulandı.
- **Kabul testi (`acceptance.cjs --capture --adapter=Wi-Fi`):** **35/35 PASS** — kimlik doğrulama, `admin`/`analyst` RBAC, CSRF + `Origin` doğrulaması, 422/409/403 sınırları, tek örnek çalışma (`launch.lock`), yeniden başlatma ve oturum kalıcılığı, sıfır artık süreç (`python.exe`, `node.exe`, `dumpcap.exe` kapalı), diske PCAP yazılmaması (`profileFiles: [launch.lock, model-evidence.json]`).
- **Kaynak kullanımı:** `node.exe` ~`157–160 MiB` RSS, Python sunucu ~`32 MiB`, model işçisi ~`57 MiB` (256 MiB Windows Job tavanı içinde), `dumpcap.exe` ~`11 MiB` RSS.

---

## 10. Yetenek Matrisi (PASS / FAIL / BLOCKED / NOT RUN)

| Yetenek | Durum | Açıklama |
| --- | --- | --- |
| Gerçek Wi-Fi pasif yakalama (`128 B` snaplen, ≤ 60 s, ≤ 100k paket) | **PASS** | `5.054` paket / `9` tam vektör (36 s) ve `31` paket / `1` tam vektör (1,9 s); diske PCAP yazılmadı. |
| Canlı 5 saniyelik hedef penceresi ve kapasite kaybı telemetrisi | **PASS** | `TargetWindowStream` + `flowTableEvicted` + `featureBreakdown` + `capacityTelemetry` canlıya bağlandı ve test edildi. |
| Standart SOC olay sözleşmesi (`socEvent`) ve çelişki/tekrar denetimi | **PASS** | `soc_contract.py` ile `replay` ve `models/infer` + `models/evidence` yanıtlarına eklendi. |
| PortScan çevrimdışı replay ve aynı-lab kampanya kanıtı (`55/71`) | **PASS** | `source: offline_replay`, `alerts: 0`, kalibre eşik ve kanıt SHA-256 doğrulandı. |
| DoS / DDoS hedef penceresi çevrimdışı gözlemi | **PASS** | `source: offline_replay`, `alerts: 0`, `method: target_window_observation`. |
| Profesyonel Next.js SOC ekranları, güvenlik, RBAC ve WebGL | **PASS** | `35/35` kabul kontrolü + `tsc` + `next build` geçti. |
| Windows paketleme, manifest SHA-256, temiz çıkarım ve kurtarma | **PASS** | `windows-candidate-20261207-v2` (3.787 dosya) ve `worker-recovery.json` geçti. |
| Bot / Botnet bağımsız çoklu kampanya modeli | **BLOCKED** | Çoklu kampanyalı PCAP + etiketli veri (öneri: `CTU-13` seçili senaryolar) için indirme onayı bekleniyor. |
| DDoS bağımsız çoklu kampanya / pencere AI dedektörü | **BLOCKED** | Farklı saldırı günleri ve benign pencereler (öneri: `CSE-CIC-IDS2018` seçili günler / `CICDDoS2019` alt kümesi) için indirme onayı bekleniyor. |
| DoS / Brute Force / Web saldırı modelleri | **BLOCKED** | Bağımsız PCAP + güvenilir akış etiketi desteği yok. |
| Canlı Wi-Fi otomatik saldırı alarmı | **BLOCKED** | Farklı ağda genelleme ve uzun süreli gerçek Wi-Fi benign FPR kabulü tamamlanmadan kapalı. |
| Çok sınıflı (Multiclass) birleşik model | **NOT RUN** | Sınıf başına bağımsız veri desteği sağlanmadığı için başlatılmadı. |

---

## 11. Projeyi `FINAL` Olarak Tamamlamak İçin Zorunlu Kalan İşler

1. **Kullanıcı indirme onayı ile bağımsız pilot verinin alınması:** Önerilen `CTU-13` (3–4 senaryo, ~`2–8 GB`) ve/veya `CSE-CIC-IDS2018` seçili günler (`s3://cse-cic-ids2018/`, ~`10–25 GB`) için açık indirme onayı verilmesi.
2. **Bağımsız kampanya eğitim ve değerlendirmesi:** Bot, DDoS ve PortScan (farklı ağ doğrulaması) için veri sızıntısız kampanya-ayrımlı eğitim, baseline karşılaştırması, kalibrasyon ve bağımsız test.
3. **Canlı Wi-Fi uzun benign FPR kabulü:** Testi geçen aday modellerin gerçek Wi-Fi benign trafiğinde yanlış alarm oranının ölçülmesi ve yalnızca kabul eşiğini geçenlerin canlı alarma açılması.
4. **Opsiyonel Codex frontend güncellemesi:** [FRONTEND_CODEX_HANDOFF.md](FRONTEND_CODEX_HANDOFF.md) içindeki yeni `socEvent` ve canlı 5 saniyelik hedef penceresi kartlarının arayüze eklenmesi.
5. **Nihai `FINAL` Windows paketi:** 1–3. adımlar **PASS** olduktan sonra yeni temiz Windows ZIP'inin üretilip doğrulanması.
