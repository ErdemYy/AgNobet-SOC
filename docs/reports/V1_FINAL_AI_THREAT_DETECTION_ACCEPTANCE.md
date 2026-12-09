# AğNöbet · Yapay zekâ ve tehdit doğrulama son kabulü

5 Aralık 2026 · Windows 11 x64 · Yerel hoca gösterimi. Resmî v1.0 ve production yayın onayı **NO-GO**.

## 503 ve model çalışma zamanı

Önceki temiz Windows adayında, orijinal Yörünge WebGL sahnesi açıkken modelleri sırayla değiştirerek altı tahmin çalıştırıldı. Altısı HTTP 200 döndü. Bu koşuda tarihsel 503 oluşmadı. Önceki aday, kaynak kabulü, işlem/Job Object, zaman aşımı ve bazı çıktı hatalarını tek hata koduna topluyordu. Tarihsel olayın kök nedeni **belirlenemedi**. [Önceki ZIP ile kontrollü tekrar](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/final-ai-baseline/windows-acceptance.json)

Yeni işçi her istekte artefakt kimliğini doğrular ve yalnız bir Booster’ı kısa süre bellekte tutar. Model değiştiğinde önceki Booster bırakılır. Yeni süreç bağımlılıkları ilk istekte yükler. **256 MiB Job Object**, **7 saniye** istek sınırı, tek model isteği, tek LightGBM tahmin thread’i ve **20 saniye** boşta kalma süresi kullanılır. Çalışma zamanı durumları kaynak kabulü, süreç başlatma, job atama, bağımlılık, yükleme, tahmin, TreeSHAP, serileştirme ve kanıt yazma ayrımını görünür kılar. Zaman aşımı işlemi kapatır. Kontrollü basınç, eşzamanlılık ve zaman aşımı testleri gerçek kullanıcının RAM’ini doldurmadan çalıştırıldı.

Onaylı Wi-Fi kabul koşusunda ilk Bro isteği **1.391 ms**, aynı doğrulanmış modelle tekrar **16 ms**, CSV’ye model değişimi **47 ms** ölçüldü. Yörünge WebGL açıkken 4/4 istek başarıyla tamamlandı. Model değişimlerinde **47 ve 63 ms**, hemen sonraki sıcak isteklerde **16 ve 32 ms** ölçüldü. Ayrı kontrollü Windows testinde süre aşımı işçiyi kapattı ve sonraki iki istek soğuk/sıcak olarak doğru sonucu verdi. [Gerçek Windows kabulü](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/ai-threat-qa-real-01/windows-acceptance.json) · [Zaman aşımı ve kurtarma](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/ai-threat-worker-recovery.json)

## Başlık gözlemleri ve parite

Dumpcap, aynı Npcap arayüzünde kendi yerel IP kapsamıyla çalışır. Yakalama açık onay gerektirir, non-promiscuous modda ve 128 baytlık kesitle sınırlıdır. İki yönlü TCP/UDP tablosu en çok 256 uç çifti tutar. İlk görülen uç yönü belirler. Son gözlemden 30 saniye sonra çift bırakılır. Tüm yakalama 60 saniye veya 100.000 paketle sınırlıdır. IPv4 IP toplam uzunluğu ve doğrudan çözümlenebilir IPv6 başlık/payload uzunluğu kullanılır. Parçalanmış veya güvenilir IP boyutu türetilemeyen satırlar eksik IP baytı taşır. Wire byte sayacı ayrıca kalır. Tarayıcı yalnız maskeli uçları ve sınırlı metadatayı alır. Başlık verisi bir model girdisi olarak kaydedilmez.

Arşivlenmiş Zeek conn ile aynı SHA-256 değerini taşıyan 36 paketlik yerel fixture karşılaştırıldı. TCP/UDP yönü, hedef port ve dört sayaç eşleşen **5/5** çiftte aynı. **2 µs** toleransla süre **2/5** eşleşti. Altıncı referans akışı ICMP idi. Servis ve Zeek bağlantı durumu sağlanamadı. Bu sonuç **kısmi sayaç paritesi** sağlar. **agnobet-flow-v1 tam paritesi FAIL** ve hem Bro hem CSV canlı tahmini bloke. CSV’nin tarihsel Argus/Zeek parite sonucu da başarısızdır. [Parite kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/ai-threat-flow-parity.json) · [Model özellik sözleşmesi](../ml/feature-contract.md)

Onaylı gerçek Windows yakalaması, Realtek 8852BE üzerinde **0 → 100 paket**, **27.097 bayt**, **88 TCP / 12 UDP** ve bir ölçümde **6 aktif çift**, **29 paket/s** ve **6.251 bayt/s** gösterdi. SOC içinde çift yönlü ayrıntı açıldı. Durdurma sonrası UI/backend paket sayısı **100** ve tespit sayısı **0**. AğNöbet’in Dumpcap PID’si ve yerel portları kapandı. AğNöbet’ten önce Wireshark’ın açtığı ayrı işlem korundu. [Maskeli canlı ekran](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/ai-threat-qa-real-01/live-network.png)

Modelin girdileri sırasıyla süre (s), iki yönün paket ve IP bayt sayıları, iki yönün paket başına IP baytı ve saniyede IP baytı, dönüş bayt/paket oranı ve transport, servis, hedef port sınıfı kategorileridir. Çıktı matrisi float32 ve kategori kodları sözleşme sırasındadır. Eksik dört temel sayaç tahmini durdurur. Tanımsız oranlar NaN kalır. Servis kategorileri Zeek bağlantı gözlemini kullanır. Başlık aracının ilk-görülme yönü ve 30 saniyelik gözlem tablosu, Zeek TCP durum makinesini veya servis belirlemesini yerine getirmez.

## Model değerlendirmesi ve çevrimdışı doğrulama

Sekiz korunan artefakt sabit SHA-256 allowlist’iyle doğrulandı. İki ağırlık LightGBM 4.7.0 çalışma zamanında çalıştı. Ocak testini yeniden hesaplayan betik donmuş ağırlık, kalibrasyon, eşik ve prepared split hash’lerini kullanır. Şubat train/validation/calibration ayrımlarıyla tarih kesişimi yok. Aynı özellik vektörlerinin bölümler arasındaki çakışması ayrı hesaplanır. Yeni eğitim veya eşik ayarı yapılmadı.

| Model | Ocak örnekleri | TP / FP / FN / TN | F1 | ROC-AUC | PR-AUC |
| --- | ---: | --- | ---: | ---: | ---: |
| flow-bro-2026.11.1 | 432.772 | 2534 / 1023 / 896 / 428319 | 0,72535 | 0,99786 | 0,77381 |
| flow-csv-2026.11.1 | 1.087.203 | 19437 / 6132 / 2778 / 1058856 | 0,81354 | 0,99844 | 0,93341 |

Tam test, tekil görülmemiş alt küme, dengeli doğruluk ve sınıf başına ölçümler Model Lab’da görünür. Tehdit Doğrulama Laboratuvarı seçili sentetik mekanizma fixture’ını gerçek ağırlıklarla yeniden çalıştırır. Beklenen ve gözlenen ikili sınıf, skor, fixture hash’i ve kanıt kimliği kaydedilir. Etiketli Ocak testinde DoS ve diğer ailelerin **modelin ikili sonucuna** dağılımı ayrıca hesaplandı. Model bir atak ailesi tahmini üretmediği için çok sınıflı kabul bloke. Veri setindeki DoS etiketi tek/çok kaynak ayrımını veya DDoS’u doğrulamaz. Gerçek etiketli DDoS doğrulaması ve o sınıfın eşik testleri yapılmadı. Başlık/model parite açığı ve ayrı DDoS etiketinin yokluğu yeni eğitim için gerekli koşulları karşılamıyor. [Yerel yeniden değerlendirme](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/ai-threat-evaluation.json) · [Veri kökeni ve kullanım şartları](https://research.unsw.edu.au/projects/unsw-nb15-dataset)

Bro modeli DoS etiketli 170 satırın **162** tanesine attack ve **8** tanesine benign verdi. CSV modeli 1.167 satırın **1.111** tanesine attack ve **56** tanesine benign verdi. Normal sınıf negatif kontrolünde yanlış pozitifler sırasıyla **1.023 / 429.342** ve **6.132 / 1.064.988**. Dengeli doğruluk Bro için **0,86820**, CSV için **0,934595**. Bunlar mevcut eşikteki ikili ölçümlerdir.

Bir model yalnız çoğunluk sınıfı benign verse tam test doğruluğu Bro’da yaklaşık **%99,2**, CSV’de **%98,0** olurdu. Bu nedenle genel doğruluğu tek başına yorumlamak yerine dengeli doğruluk, atak sınıfı ölçümleri ve karışıklık matrisi birlikte gösterilir.

## SOC ve motor sınırı

Orijinal Next.js SOC navigasyonu, tema, Landing, olay ve kanıt ayrıntıları, sensörler ve Yörünge korundu. Yerel profil üretim veritabanına, Redis’e ve gerçek motorlara bağlanmadı. Tarayıcıda sentetik vaka ve kanıt fixture’ları yalnız test rotalarında çalıştırıldı. Yakalanan başlıklar ve laboratuvar tahminleri otomatik tespit veya vaka oluşturmadı. Üretim SOC E2E kabulü bloke.

Mevcut kota doğrulayıcısı özel engine çıktı alanı, hard byte ve inode limitleri, mount kimliği, sahiplik ve kaynak temizleme kanıtını birlikte ister. Salt okunur sistem sorgusunda C: için NTFS, Docker için Linux overlayfs ve cgroup v2 görüldü. Bu bilgiler ve Job Object ölçümleri Linux proje kotası kanıtı sağlamaz. Ayrı test alanı için bu kanıt sağlanmadı. Docker Desktop/WSL ayarlarına, mount’lara, Docker ağlarına, volume’lere ve container’lara müdahale edilmedi. Suricata ve Zeek başlatılmadı. [Kota kanıt kapıları](V1_QUOTA_CAPABILITY_AND_GAPS.md)

## Tekrar üretim ve Windows teslimi

Son temiz çıkarmada 1280 × 800 yatay viewport’ta Genel Bakış, Canlı Ağ İzleme, Model Lab, değerlendirme, Tehdit Doğrulama ve Yörünge kontrol edildi. Fiziksel Android cihaz testi yapılmadı. 375 px görünüm ve WebGL küresi ayrıca doğrulandı. Ayrı fiziksel Windows ya da VM **UNVERIFIED**.

Host boş RAM yakalama öncesi **3,33 GiB**, yakalama örneğinde **3,61 GiB** idi. WebGL testi sonrasındaki çalışma kümeleri **30,5 MiB Python API**, **158,5 MiB Node** ve **57,0 MiB model işçisi**. Aynı ölçümde birikmiş CPU zamanı sırasıyla **0,59 / 5,06 / 1,39 s**. Yakalama sırasında örneklenen Dumpcap çalışma kümesi **11,1 MiB** ve CPU zamanı **0,06 s**. Bu değerler anlık örneklerdir. C: sürücüsünde **170,68 GiB** boş disk görüldü. Job ve host rezerv sınırları yükseltilmedi. Uygulamanın yerel profilinde kilit ve model kanıtı dosyaları oluştu. [Tablet görünümü](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/ai-threat-qa-real-01/tablet-threat-lab.png)

| Kontrol | Tekrar üretim komutu |
| --- | --- |
| Önceki adayda 503 tekrar arama | node deploy/professional-live/acceptance.cjs ESKİ_ÇIKARIM KANIT --baseline-reliability |
| Yeni ZIP, gerçek tahmin, WebGL, rol, TR/EN, tablet, yeniden başlatma | node deploy/professional-live/acceptance.cjs YENİ_ÇIKARIM KANIT |
| İzinli gerçek yakalama, yeni sayaçlar ve süreç kapatma | Yukarıdaki komut ve kullanıcının açık onayıyla **--capture** |
| 10 hedefli yerel test | .venv/Scripts/python.exe deploy/professional-live/test_local.py -v |
| Arşiv Zeek karşılaştırması | .venv/Scripts/python.exe deploy/professional-live/verify_flow_parity.py KANIT.json |
| Donmuş modellerin test değerlendirmesi | .venv/Scripts/python.exe deploy/professional-live/verify_evaluation.py data/ml KANIT.json |
| Paketli işçinin zaman aşımından kurtarması | YENİ_ÇIKARIM/app/python/python.exe -B deploy/professional-live/test_worker_recovery.py KANIT.json |

Teslim arşivi **105.476.696 bayt**, **3.370** payload dosyası ve manifest içerir. Açılmış payload **286.499.317 bayt**. Temiz çıkarmadaki her dosya manifestten doğrulandı. ZIP SHA-256 **3aac9dc1cff29cbbbc69a83fbfbe56e19f63a473d3bdb73cdda5a6d39b8d3e20**. Onaylı tek gerçek yakalamadan sonra Model Lab hazırlık etiketinin metni düzeltildi. Teslim ZIP’indeki dokuz Python çalışma zamanı dosyası gerçek yakalamadaki adayla aynı SHA-256 değerlerini taşır. Son ZIP’te giriş, hazır etiketi, tahmin, WebGL, tablet görünümü ve yeniden başlatma tekrar geçti. [Windows ZIP](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/ai-threat-candidate-02/Agnobet-Professional-SOC-AI-Threat-Detection-Windows.zip) · [Son temiz ZIP kabul kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/ai-threat-qa-final-02/windows-acceptance.json) · [Türkçe gösterim kılavuzu](../PROFESSOR_AI_THREAT_DETECTION_DEMO_TR.md)

Golden PCAP, iki şifreli yedek, önceki RC2 ZIP’i ve sekiz artefakt özgün hash’leriyle doğrulandı. Önceki Professor Demo ZIP’i **4490a35c704556285b9615d6f91e1a8725baf0f13a5a7a5d10e6ef1cd2bb1e5f**, önceki Live Monitoring ZIP’i **02e7184ba201f612e8017661ae0c1e88280e056f727cef95503b2ec8cf9897a0** olarak eşleşti. Git HEAD ve index değişmedi. AFET360, sürücüler ve canlı PostgreSQL/Redis üzerinde değişiklik yapılmadı. [Koruma hash kayıtları](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/protected-ai-threat.json)

## Son kabul

| Kabul | Sonuç |
| --- | --- |
| ORIGINAL_SOC_UI | **PASS** |
| REAL_WIFI_CAPTURE | **PASS** |
| INFERENCE_503_RELIABILITY | **PASS** · ölçülen koşular ve kontrollü kurtarma. Tarihsel neden belirsiz |
| FLOW_FEATURE_PARITY | **FAIL** · tam model şeması için. Yön ve sayaçlar fixture’da kısmen doğrulandı |
| REAL_LIVE_MODEL_INFERENCE | **BLOCKED** · başlık/akış semantiği uyumsuz |
| MODEL_EVALUATION | **PASS** · donmuş ikili modeller |
| NEW_MODEL_TRAINING | **NOT RUN** |
| MULTICLASS_THREAT_DETECTION | **BLOCKED** |
| DDOS_CLASSIFICATION | **BLOCKED** |
| OFFLINE_THREAT_VALIDATION | **PASS** · ikili tahmin ve etiketli test ölçümleri |
| SURICATA_ZEEK | **BLOCKED** · hard kota kabulü yok |
| SOC_E2E | **BLOCKED** · üretim motoru ve kalıcı tespit zinciri devreye alınmadı |
| WINDOWS_DEMO | **PASS** · temiz çıkarım ve aynı Windows hostu. İkinci Windows PC/VM **UNVERIFIED** |
| ANDROID_TABLET_LAYOUT | **PASS** · 1280 × 800 viewport. Fiziksel tablet **NOT RUN** |
