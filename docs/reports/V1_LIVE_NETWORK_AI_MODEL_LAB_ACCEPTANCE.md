# AğNöbet · Canlı ağ ve yapay zekâ laboratuvarı kabulü

5 Aralık 2026 · Windows 11 x64 · Yerel hoca gösterimi. Resmî v1.0 ve production **NO-GO**.

## Korunan SOC ve veri kapsamı

Windows adayı **apps/web** içindeki orijinal Next.js uygulamasının üretim derlemesini çalıştırır. Landing, SOC düzeni, tipografi, menü, mevcut rotalar, Yörünge bileşenleri ve dil sistemi aynı kaynaklardan gelir. Yerel profile iki SOC rotası eklendi. Geçmiş kayıtların, tespitlerin ve vakaların yerel görünümü boş. Önceki bağımsız ZIP’in SHA-256 değeri **4490a35c704556285b9615d6f91e1a8725baf0f13a5a7a5d10e6ef1cd2bb1e5f** olarak yeniden doğrulandı. O arşivdeki örnek kayıtların kaynağı sentetik demo.

Bağdaştırıcı **Realtek 8852BE Wireless LAN WiFi 6 PCI-E NIC**, Windows adı **Wi-Fi**, fiziksel medya **Native 802.11**, GUID **{…}**. Windows GUID’i TShark ve Dumpcap NPF aygıtıyla eşleşti. TShark ve Dumpcap **5.0.0**, Npcap **1.89** ve hizmet çalışır durumda. Dumpcap standart oturumdan **EN10MB** bağ türünü bildirdi.

Yakalama yalnız yönetici rolünün açık onayından sonra başlar. Kernel filtresi arayüzün tercih edilen yerel IP adreslerini sınırlar ve süreç sonrasında her satır tekrar denetlenir. **-p** kullanılır. 128 baytlık yakalama kesiti, 2 MiB kernel tamponu, 60 saniye ve 100.000 paket sınırı vardır. PCAP süreci yalnız standart çıkış borusuna yazar. Arayüz 48 son gözlem ve en fazla 256 süreli TCP/UDP çifti tutar. IP’ler oturuma özgü takma kimliklerle gönderilir. Byte ölçümü çerçeve uzunluğundan, paket ve byte hızları son beş tam saniyelik kovalardan gelir. Süreç kapandıktan sonra hız sıfırlanır ve gözlemler iki dakika içinde bellekten kaldırılır.

Kullanıcının onayladığı tek gerçek Windows koşusunda, SOC üzerinden başlatılan yakalama **0 → 124 paket**, **17.864 bayt**, **112 TCP** ve **12 UDP** gösterdi. Bir ölçümde **16,4 paket/s**, **2.520 bayt/s** ve **20 aktif TCP/UDP çifti** vardı. Maskeli bağlantı ayrıntısı açıldı. SOC sayacı ile backend durdurma sonrasında **124** üzerinde eşleşti. **0 kural tespiti** oluştu. Dumpcap PID’sinin sonlandığı işlem listesinden doğrulandı. Ekran görüntüsü ve kabul JSON’u ham paket veya gerçek IP adresi içermez. [Canlı SOC ekranı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/qa-03-real/live-network.png) · [Windows gerçek yakalama kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/qa-03-real/windows-acceptance.json)

## Envanter ve eğitim

Sekiz korunan dosyanın SHA-256 değeri sabit allowlist’e ve yerel manifestlere göre doğrulandı. İkisi LightGBM ikili GBDT metin ağırlığıdır. İki kalibrasyon JSON’u izotonik eğrileri, iki manifest dosya kimliklerini, iki rapor eğitim ve test kanıtını taşır. Sağlanan host anomaly yöntemi robust z tabanıdır ve eğitilmiş bir sınıflandırıcı olarak sayılmadı.

| Model | Eğitim / araştırma kaynağı | Ağırlık dosyası SHA-256 |
| --- | --- | --- |
| flow-bro-2026.11.1 | UNSW-NB15 Bro conn, deneysel | dd4e2234ce131ffd2e7e1504ef93e1b8b529d3321f62772b8f0afdd75c3fdee8 |
| flow-csv-2026.11.1 | UNSW-NB15 Argus CSV, deneysel ve Zeek paritesi başarısız | 6baa257d46e166548b708a2365fbb64fd2fab7e505bf358edc068287e20f92b8 |

Model şeması **agnobet-flow-v1**, hedef sınıfları **benign / attack**, sürüm **2026.11.1**. Laboratuvar arşivdeki eğitimin UTC zamanını, parametreleri, seed’i, süreyi, ayrım boyutlarını ve en iyi iterasyonu gösterir. İterasyon bazında training / validation loss geçmişi ve eğitim framework sürümü belgelenemedi. Mevcut eğitim kanıtı yeterli olduğundan üretim dosyalarına dokunulmadan, yeniden eğitim yerine donmuş modellerin değerlendirmesi çalıştırıldı. Runtime, tek alt süreçte Python 3.12.10 ve LightGBM 4.7.0 kullanır. Pinned model metni önce özgün baytlarıyla doğrulanır. Windows CRLF satır sonları yükleme anında LF’ye çevrilir. Bu dönüşüm, LightGBM metnindeki ağaç konumlarıyla uyumu sağlar. Korunan dosyalar bayt olarak korunur.

## Model değerlendirmesi

Her model için kayıtlı prepared manifest, raw kaynak manifesti, dört NPZ ayrımı ve model artefakt kimliği doğrulandı. Yerel test yeniden hesaplaması orijinal raporla örnek sayısı, ROC-AUC, PR-AUC ve karışıklık matrisi düzeyinde eşleşti. **capture-holdout-v2** ayrımı test için Ocak 2015, train/validation/calibration için Şubat 2015 kullanır. Tarih ayrımı yeniden üretildi. IP içermeyen eş özellik vektörleri, ayrı akışlarda da oluşabilir. Tam testte Bro için 139.982, CSV için 371.123 satır en az bir geliştirme ayrımında görülen özellik vektörüne sahipti. Bu nedenle genel sızıntısızlık iddiası yok. Ek alt küme testte bir kez görülen ve hiçbir geliştirme ayrımında görülmeyen vektörleri kullanır.

| Model / test seçimi | Örnek | TP / FP / FN / TN | ROC-AUC | PR-AUC |
| --- | ---: | --- | ---: | ---: |
| Bro · tam Ocak | 432.772 | 2534 / 1023 / 896 / 428319 | 0,99786 | 0,77381 |
| Bro · görülmemiş tekil vektör | 274.069 | Laboratuvarda | 0,99738 | 0,77058 |
| CSV · tam Ocak | 1.087.203 | 19437 / 6132 / 2778 / 1058856 | 0,99844 | 0,93341 |
| CSV · görülmemiş tekil vektör | 584.743 | Laboratuvarda | 0,99723 | 0,79670 |

Tam testte **attack** sınıfının kesinlik, duyarlılık, F1 ve yanlış pozitif oranı Bro için sırasıyla **0,71240 / 0,73878 / 0,72535 / 0,002383** ve CSV için **0,76018 / 0,87495 / 0,81354 / 0,005758**. Model ve test SHA-256 değerleri, test ayrımının tarih sınırları ve alt kümenin tam karışıklık matrisi yeniden hesaplama kaydında bulunur. [Yerel değerlendirme kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/evaluation.json)

Tahmin girdileri sentetik, sabit özellik vektörleridir. Dört model/örnek eşleşmesinin çıktısı üretim registry yükleyicisi ve kalibratörüyle karşılaştırıldı. Kabul koşusunda Bro **http_exchange** olasılığı **0,998035363458** ve ölçülen süre **5,6335 ms**. CSV **unanswered_tcp** olasılığı **0,000000000000** ve süre **7,0111 ms**. Bu süreler tahmin, kalibrasyon ve TreeSHAP hesaplamasını kapsar. Skorlar doğrulanmış güvenlik vakasına dönüşmez. [Akademik veri kaynağı ve koşulları](https://research.unsw.edu.au/projects/unsw-nb15-dataset)

Canlı paket başlıkları ile modelin beklediği çift yönlü Zeek conn servis semantiği, süre ve IP bayt sayaçları arasında doğrulanmış eşleme bulunmadı. **LIVE MODEL INTEGRATION = BLOCKED — FEATURE SCHEMA MISMATCH.** Suricata ve Zeek, hard disk kotası doğrulanmış bir çalışma ortamı olmadığı için başlatılmadı. Pakette ham veri seti veya PCAP yok.

## Tekrar üretme ve kaynak ölçümü

Gerçek kabulde host boş RAM, Chrome açıkken **2,95 GiB**, yakalama esnasındaki ölçümde **2,92 GiB** idi. Tekil çalışma kümesi örnekleri yerel Python için **30,2 MiB**, Next.js Node işlemi için **153,7 MiB**, Dumpcap için **11,1 MiB**. Bunlar tepe bellek değeri değildir. Windows Job Object yerel işlem ağacı için **1.152 MiB**, tahmin alt süreci için **256 MiB** sınır uygular. Tahmin tek eşzamanlı istek, tek LightGBM tahmin thread’i ve 7 saniye alt süreç zaman aşımı ile çalışır. Host için 2 GiB RAM, 1 GiB commit ve 512 MiB boş disk rezervi korunur. Gerçek yakalama koşusunda disk üzerinde yakalama dosyası oluşmadı.

Teslim diskinde ölçülen boş alan **171,44 GiB**. İki tahmin kaydı **1.890 bayt** kullandı. Sayaçlar kullanıcı alanına ulaşan ve IP kapsamı kontrolünü geçen paketleri sayar. Sürücüde düşen paket sayısı bu sürümde ölçülmez. IPv6 uzantı başlıkları, port çıkarmadan IP protokol numarasıyla gösterilir.

| Test | Sonuç ve yöntem |
| --- | --- |
| NET-01 / NET-02 / NET-03 | **PASS** · Windows GUID eşleşmesi, açık başlatma, gerçek paket artışı |
| NET-04 / NET-05 / NET-09 | **PASS** · Durdurma, Dumpcap çıkışı, UI ve backend sayacı eşleşmesi |
| NET-06 / NET-07 / NET-10 | **PASS** · Yetkisiz ve yanlış arayüz isteği reddi, başlangıç ve boş durum, kaynağın live işareti |
| NET-08 | **PASS (fixture)** · Bozuk boru başlığı ve süreç temizliği; gerçek sürücü ayarlarına müdahale edilmedi |
| ML-01 / ML-02 / ML-03 | **PASS** · Sekiz artefakt, iki gerçek Booster, Windows paketi içinden iki tahmin |
| ML-04 / ML-05 / ML-06 / ML-07 | **PASS** · Sabit fixture, üretim yükleyicisiyle karşılaştırma, şema ve girdi reddi |
| ML-08 / ML-09 | **PASS** · Hash’li test kökeni ve arşiv eğitim özeti. Per-iteration eğitim geçmişi mevcut değil |
| ML-10 | **PASS** · Gerçek Windows Job Object, 256 MiB sınırında 300 MiB test tahsisini reddetti |
| SOC-01 / SOC-02 / SOC-05 / SOC-06 | **PASS** · Orijinal açılış, gerçek bağlantı ayrıntısı, oturum ve rol kontrolleri, TR/EN |
| SOC-03 | **PASS** · Son ZIP’te orijinal rotalar açıldı. Tespit, vaka ve telemetri kanıt ayrıntıları ayrı tarayıcı fixture’larıyla test edildi |
| SOC-04 | **PASS** · Boş kanıt durumu ve illüstratif kürenin WebGL ile çizimi |
| SOC-07 / SOC-08 | **PASS** · Kapatma ve yeniden başlatma, bağımlılık ve motor durumları |

Yerel testler **deploy/professional-live/test_local.py**, temiz ZIP kabulü **deploy/professional-live/acceptance.cjs**, offline değerlendirme **deploy/professional-live/verify_evaluation.py** üzerinden tekrar edilebilir. Sekiz Python kabul testi, 568 web regresyon testi ve son web düzenlemesinden sonra 17 hedefli test geçti. Son temiz çıkarmada 375 px genişlikte Model Lab sayfası yatay taşma üretmedi. Tarayıcı kontrollerinde sayfa hatası veya SOC sayfalarından harici HTTP isteği görülmedi. İlk temiz paket denemesinde eksik Narwhals runtime bağımlılığı paketlemeye eklendi. Son adayın genişletilmiş koşularından birinde görsel testlerden sonra tahmin isteği kaynak/çalışma zamanı kategorisinde 503 ile döndü. Aynı ZIP ile tahmin ve görsel testlerin sırası değiştirilerek koşu tamamlandı ve iki gerçek tahmin yeniden doğrulandı. [Son ZIP tarayıcı kabulü](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/qa-04-final-3/windows-acceptance.json) · [Yörünge WebGL](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/qa-04-final-3/orbital-globe.png) · [Mobil Model Lab](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/qa-04-final-3/model-lab-mobile.png)

## Teslim

**Agnobet-Professional-SOC-Live-Monitoring-Windows.zip** · **105.468.152 bayt** · **3.369** payload dosyası, manifest ve **286.471.136 bayt** açılmış payload. ZIP SHA-256 **02e7184ba201f612e8017661ae0c1e88280e056f727cef95503b2ec8cf9897a0**. Temiz çıkarmada her dosyanın SHA-256 değeri doğrulandı. Onaylı gerçek Wi-Fi koşusundan sonra Genel Bakış’a canlı ekrana işaret eden Windows metni ve bağlantısı eklendi. Son ZIP’teki yakalama ve model çalışma zamanı dosyaları gerçek koşudakilerle bayt düzeyinde eşleşir. [Yeni Windows ZIP](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/candidate-04/Agnobet-Professional-SOC-Live-Monitoring-Windows.zip) · [Türkçe kılavuz](../PROFESSOR_LIVE_DEMO_GUIDE_TR.md)

Önceki demo arşivi, Golden PCAP, korunan model kaynakları, şifreli yedekler ve AFET360 kaynaklarına yazma işlemi yapılmadı. Docker container, ağ, volume, PostgreSQL migration, Wireshark kurulumu, Npcap sürücü veya servis yapılandırması değiştirilmedi. Yakalama ve bağımlılık kontrolleri yükseltilmemiş Windows oturumunda gerçekleştirildi.

| Kabul | Durum |
| --- | --- |
| ORIGINAL_PROFESSIONAL_UI | **PASS** |
| REAL_WIFI_CAPTURE | **PASS** |
| LIVE_SOC_TELEMETRY | **PASS** |
| MODEL_ARTIFACT_VERIFICATION | **PASS** |
| REAL_MODEL_INFERENCE | **PASS** · REAL_INFERENCE_VERIFIED |
| TRAINING_EVIDENCE | **PARTIAL** · eğitim özeti doğrulandı, iterasyon geçmişi bulunamadı |
| MODEL_EVALUATION | **PASS** · LAB_EVALUATION_VERIFIED |
| LIVE_TRAFFIC_AI_INTEGRATION | **BLOCKED** · FEATURE SCHEMA MISMATCH |
| SURICATA_ZEEK_REAL_ENGINE | **BLOCKED** · hard disk kotası doğrulanmadı |
| WINDOWS_DEMO | **FAIL (bağımsız cihaz kabulü)** · Bu Windows 11 hostunda temiz ZIP kurulumu ve başlatma başarılı. Ayrı Windows PC veya VM’de kurulum yapılmadı. |
