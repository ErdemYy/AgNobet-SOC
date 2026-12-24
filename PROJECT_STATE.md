# PROJECT_STATE

## MASTER FINAL ve 2.0.0-rc.5 · 24 Aralık 2026

[Sonuç](docs/v2/MASTER_FINAL_REPORT.md) · [Test matrisi](docs/v2/TEST_MATRIX_FINAL.md) · [Sürüm notları](docs/v2/RC5_RELEASE_NOTES.md) · [13 sınıf](docs/v2/DETECTION_COVERAGE_MATRIX_FINAL.md) · [Model kararı](docs/v2/MODEL_DECISION_FINAL.md) · [Arayüz](docs/v2/UI_AUDIT_FINAL.md) · [İlerleme](docs/v2/MASTER_FINAL_PROGRESS.md)

- Güncel aday `Agnobet-2.0.0-rc.5-Windows.zip` (`b2b2a8f8…`), kaynak `a440173`. Paket denemeleri **PASS**, bütün rotalar iki rolle. **Üretim onayı yok**; rc.4 ve rc.5 görsel kabulü kullanıcıda.
- Normal loopback **PASS**, ama önceki derlemede (`0722b53f…`); bütçe 3 / 3 bitti. İki fark: `shortcut.py` ve laboratuvarın disk uyarısı.
- 3.974 test: 3.946 geçti, 21 atlandı, 1 engelli, 6 motor testi koşmadı. Karar eşliği rc.4 ile 34 girdi, fark 0.
- 13 sınıf 1 / 7 / 2 / 3; destek artmadı. Bağımsız doğrulama yok. Beş aday (dört model, bir kural) elendi; ML **BLOCKED**, AI-02C **NOT_READY**.
- B17 ve B18 pakette. B13 fiziksel ağda **NOT_STARTED**, B14 **UNRESOLVED**. `final-2` sağlam.

## MASTER-06 · 23 Aralık 2026

[Sonuç](docs/v2/MASTER_06_REPORT.md) · [Modeller](docs/v2/AI_06_MODEL_COMPARISON.md) · [Veri ve özellikler](docs/v2/AI_06_DATA_AND_FEATURES.md) · [Deney planı](docs/v2/MASTER_06_EXPERIMENT_PLAN.md) · [AI-02C](docs/v2/AI_02C_READINESS_M06.md) · [İlerleme](docs/v2/MASTER_06_PROGRESS.md)

- Paket değişmedi: **2.0.0-rc.4**. B17 ve B18 yalnız kaynak kodda düzeltildi; B18 rc.4'te **açık**.
- AI-02B elemesi yeniden üretildi (normal kayıtta 933 ve 114 olay, izin 0). AIT akışıyla eğitilen iki yeni aday da **REJECTED**.
- AIT akış verisi ürünün özelliklerine uymuyor (0 EXACT). Bağımsız doğrulama yok; ML **BLOCKED**, AI-02C **NOT_READY**.
- 3.802 test: 3.774 geçti, 21 atlandı, 1 engelli, 6 motor testi koşmadı. Karar eşliği 34 girdi, fark 0. `final-2` sağlam.

## MASTER-04 + MASTER-05 ve 2.0.0-rc.4 · 23 Aralık 2026

[Sonuç](docs/v2/MASTER_04_05_REPORT.md) · [Kabul](docs/v2/RC4_ACCEPTANCE_REPORT.md) · [Test matrisi](docs/v2/RC4_TEST_MATRIX.md) · [Sürüm notları](docs/v2/RC4_RELEASE_NOTES.md) · [Tespit doğrulaması](docs/v2/DETECTION_VALIDATION_RC4.md) · [13 sınıf](docs/v2/DETECTION_COVERAGE_MATRIX_RC4.md) · [İlerleme](docs/v2/MASTER_04_05_PROGRESS.md)

- Güncel aday `Agnobet-2.0.0-rc.4-Windows.zip` (`7489fe90…`), kaynak `1963c24`. Paket duman testi **PASS**. Normal loopback **PASS**: 2 tamamlandı, 1 arayüzden iptal, alarm 0; bütçe 3 / 3 bitti. **Üretim onayı yok**; görsel kabul kullanıcıda.
- B15 ve B16 kapandı: 116 sayfa görünümünde ham kod 0; tablet sayfası TR %22, EN %21 kısa. Alarm kararları rc.3 kaynağıyla aynı (34 girdi, fark 0).
- 3.683 test: 3.655 geçti, 21 atlandı, 1 engelli, 6 motor testi koşmadı.
- 13 sınıfın hiçbirinde bağımsız doğrulama yok. Çevrimdışı doğrulama aracı hazır, veri yok. B14 **UNRESOLVED**, B13 fiziksel ağda sınanmadı.
- Suricata ve Zeek dosyadan, geri yükleme provası sentetik veriyle geçti. `final-2` sağlam, DETECT-02B **NOT_READY**, ML **BLOCKED**.

## MASTER AI-03 ve 2.0.0-rc.3 · 23 Aralık 2026

[Sonuç](docs/v2/MASTER_AI03_REPORT.md) · [Kabul](docs/v2/RC3_ACCEPTANCE_REPORT.md) · [Test matrisi](docs/v2/RC3_TEST_MATRIX.md) · [Sürüm notları](docs/v2/RC3_RELEASE_NOTES.md) · [İlerleme](docs/v2/MASTER_AI03_PROGRESS.md)

- Güncel aday `Agnobet-2.0.0-rc.3-Windows.zip` (`cacd03fe…`), kaynak `b8579af`. Paket duman testi **PASS**. **Üretim onayı yok**; görsel kabul kullanıcıda.
- Normal loopback **PASS**: 2 tamamlandı, 1 arayüzden iptal, alarm 0; bütçe 3 / 3 bitti. Gölge analiz kapalı kaldı. Yeni bulgular B15, B16. Fiziksel ağ rc.3 ile denenmedi.
- Vitest 953, E2E 190/190, Windows 977 + 19 atlandı, araştırma 408, betikler 58, Python hizmetleri 963/972 (1 engelli, 6 motor testi koşmadı, 2 atlandı).
- AI-02B eğitildi, iki model de elendi. Gölge yolu pakette, kapalı gelir, onaylı model yok. ML etkinleştirme **BLOCKED**.
- Suricata ve Zeek dosyadan, geri yükleme sentetik veriyle geçti. B14 **UNRESOLVED**. `final-2` sağlam, DETECT-02B **NOT_READY**.

## LIVE-04A · 23 Aralık 2026

[Rapor](docs/v2/LIVE_04A_REPORT.md) · [Sensör](docs/v2/SENSOR_RELIABILITY_REPORT.md) · [Uç noktalar](docs/v2/ENDPOINT_VISIBILITY_REPORT.md) · [TCP 53 alarmı](docs/v2/DNS_ALARM_INVESTIGATION.md) · [DETECT-03B önerisi](docs/v2/DETECT_03B_POLICY_PROPOSAL.md) · [Regresyon](docs/v2/LIVE_04A_REGRESSION_REPORT.md) · [Kapsam matrisi](docs/v2/DETECTION_COVERAGE_MATRIX_LIVE_04A.md)

- B9–B13 kaynak kodda düzeltildi, yalnız çevrimdışı doğrulandı. **Paketlenmedi**; güncel paket hâlâ rc.2. Motor, eşikler ve alarm politikası aynı.
- B14 alarmı **UNRESOLVED**.
- Vitest 891, Windows 909 + 19 atlandı, araştırma 394, betikler 58. E2E ve Python hizmetleri koşmadı (Docker kapalı).
- rc.2 görsel kabulü verildi. `final-2` sağlam. DETECT-02B **NOT_READY**, ML **BLOCKED**, üretim onayı yok.

## LIVE-03 · 23 Aralık 2026

[Rapor](docs/v2/LIVE_03_REPORT.md) · [Dedektörler](docs/v2/LIVE_03_DETECTOR_HEALTH.md) · [Performans](docs/v2/LIVE_03_PERFORMANCE.md) · [Gizlilik](docs/v2/LIVE_03_PRIVACY_REPORT.md) · [Arayüz](docs/v2/LIVE_03_UI_VALIDATION.md)

- rc.2 ile gerçek Wi-Fi'da tek pasif oturum tamamlandı: 295,4 sn, 207.898 paket, kayıp ölçülemedi. **Üretim onayı veya tespit başarısı değildir.**
- Yedi dedektör çalıştı, UDP/ICMP ısınması tamamlandı. 1 orta alarm: bu bilgisayardan yerel bir uca yoğun TCP 53; sınıflandırılmadı.
- Sensör **PARTIAL**: dört okuma hatası (B13). Arayüz bulguları B11, B12.
- Geçici profil silindi, ham PCAP yok. `final-2` sağlam. DETECT-02B **NOT_READY**, ML **BLOCKED**.

## RC2 kabulü · 23 Aralık 2026

[Kabul](docs/v2/RC2_ACCEPTANCE_REPORT.md) · [Performans](docs/v2/RC2_PERFORMANCE_COMPARISON.md) · [LIVE-03 kartı](docs/v2/LIVE_03_ACCEPTANCE_CARD.md)

- `2.0.0-rc.2` izole loopback'te **PASS**: 2 tamamlandı, 1 arayüzden iptal, alarm 0. **Üretim onayı değildir**; görsel kabul kullanıcıda.
- B1, B2, B4 gerçek koşuda doğrulandı. B3 kısmen: Durdur hep erişilebilir, ama sayfa hâlâ uzun (B9).
- CPU'da ürün gerilemesi görülmedi (B5). Ürün kodu değişmedi.
- `final-2` sağlam. LIVE-03 **NOT_READY** (yalnız kullanıcı onayları), DETECT-02B **NOT_READY**, ML **BLOCKED**.

## 2.0.0-rc.2 · 23 Aralık 2026

[Rapor](docs/v2/RC2_RELEASE_REPORT.md) · [Regresyon](docs/v2/RC2_REGRESSION_REPORT.md) · [Görseller](docs/v2/RC2_VISUAL_COMPARISON.md) · [Python ortamı](docs/v2/RC2_ENVIRONMENT_AUDIT.md) · [Sürüm notları](docs/v2/RC2_WINDOWS_RELEASE_NOTES.md) · [LIVE-03 kartı](docs/v2/LIVE_03_ACCEPTANCE_CARD.md)

- Güncel aday `Agnobet-2.0.0-rc.2-Windows.zip` (`6f7188c6…`), kod `d2ae2e8`. **Sürüm adayı, üretim onayı yok.** B1–B4 düzeltildi; Python kodu rc.1 ile aynı.
- Vitest 876, E2E 187/187, Windows 894 + 19 atlandı, araştırma 394, Python 963/972 (1 engelli, 6 motor testi koşmadı, 2 atlandı).
- AğNöbet'in kendi Python'u: `.tools/python` ve `.venv-agnobet`. Eski `.venv` duruyor.
- rc.2 loopback kabulü sonradan geçti (yukarıda); görsel kabul kullanıcıda.
- `final-2` sağlam. LIVE-03 **NOT_READY**, DETECT-02B **NOT_READY**, ML **BLOCKED**.

## RC1 entegrasyonu · 22 Aralık 2026

[Rapor](docs/v2/RC1_INTEGRATION_REPORT.md) · [Test matrisi](docs/v2/RC1_FULL_TEST_MATRIX.md) · [Güvenlik](docs/v2/RC1_SECURITY_VALIDATION.md) · [Riskler](docs/v2/RC1_REMAINING_RISKS.md) · [RC2](docs/v2/RC2_BACKLOG.md) · [LIVE-03 kartı](docs/v2/LIVE_03_ACCEPTANCE_CARD.md)

- rc.1 kaynağıyla Python 962 geçti, **1 engelli**, 9 koşulmadı; E2E 187/187; Windows 894 + 19 atlandı; Vitest 844; araştırma 394; betikler 58. Ürün hatası bulunmadı, ürün kodu değişmedi.
- Şifreli geri yükleme **BLOCKED**. `pg_dump` yedeği doğrulandı, geri yükleme doğrulanmadı.
- Geçici test sunucuları kaldırıldı; mevcut Docker kaynakları aynı.
- `final-2` sağlam. LIVE-03 **NOT_READY** (kullanıcı onayları), DETECT-02B **NOT_READY**, ML **BLOCKED**. Üretim onayı yok.

## RC1 kabulü · 22 Aralık 2026

[Kabul](docs/v2/RC1_ACCEPTANCE_REPORT.md) · [Görsel inceleme](docs/v2/RC1_VISUAL_REVIEW.md) · [Kalan testler](docs/v2/RC1_REMAINING_TESTS.md) · [LIVE-03](docs/v2/LIVE_03_READINESS.md) · [Kullanıcı rehberi](docs/v2/KULLANICI_BASLANGIC_REHBERI.md)

- `2.0.0-rc.1` izole loopback'te **PASS**: 2 tamamlandı, 1 Durdur düğmesiyle iptal, alarm 0. Yeni bitiş nedenleri gerçek koşuda doğru. **Üretim onayı değildir**; görsel kabul kullanıcıda.
- Dört küçük arayüz bulgusu (K1–K4) açık. Ürün kodu değişmedi.
- Docker gerektiren testler sonradan koştu (yukarıda).
- `final-2` sağlam. LIVE-03 **NOT_READY** (yalnız kullanıcı onayları), DETECT-02B **NOT_READY**, ML **BLOCKED**.

## UI-02B.2 ve 2.0.0-rc.1 · 22 Aralık 2026

[Rapor](docs/v2/UI_02B2_REPORT.md) · [Sürüm](docs/v2/VERSION_2_RC1_REPORT.md) · [Motor eşliği](docs/v2/ENGINE_DECISION_PARITY_REPORT.md) · [Sürüm notları](docs/v2/WINDOWS_RC1_RELEASE_NOTES.md) · [LIVE-03 kartı](docs/v2/LIVE_03_ACCEPTANCE_CARD.md) · [Mühür uyumluluğu](docs/v2/DETECT_02B_COMPATIBILITY_REVIEW.md)

- Güncel aday `Agnobet-2.0.0-rc.1-Windows.zip` (`bd980fc1…`), uygulama `b7b7af7`. **Sürüm adayı, üretim onayı yok.** UI-02B.1'in görsel kabulü verildi.
- R1–R5, beacon doluluğu ve bitiş nedenleri tamam. Motor kararları önceki motorla birebir aynı.
- Telefonda Komuta Merkezi 1.724 px (hedef 1.700), masaüstünde canlı sayfa 3.884 px (hedef 3.600): iki hedef az farkla kaçtı.
- Bu paketle **loopback kabulü yapılmadı**. Docker kapalı olduğundan E2E ve veritabanı testleri koşmadı.
- `final-2` sağlam. DETECT-02B ve LIVE-03 **NOT_READY**, ML **BLOCKED**.

## UI-02B.1-R kabul ve kaynak denetimi · 22 Aralık 2026

[Kabul](docs/v2/UI_02B1_ACCEPTANCE_REPORT.md) · [Görsel inceleme](docs/v2/UI_02B1_VISUAL_ACCEPTANCE.md) · [Temizlik planı](docs/v2/RESOURCE_CLEANUP_PLAN.md) · [UI-02B.2 planı](docs/v2/UI_02B2_IMPLEMENTATION_PLAN.md)

- UI-02B.1 paketi üç normal loopback koşusunu geçti: 2 tamamlandı, 1 iptal, alarm 0. **Teknik kabul PASS, görsel kabul bekliyor.** Ürün kodu değişmedi.
- Beş arayüz bulgusu (R1–R5) UI-02B.2'ye kaldı. UI-02B.1'in "kesilen metin 0" sonucu düzeltildi.
- RESOURCE-01: onaylı 48 öğe silindi, boş alan 33,0 GiB. [Ayrıntı](docs/v2/RESOURCE_CLEANUP_PLAN.md).
- `final-2` sağlam. DETECT-02B ve LIVE-03 **NOT_READY**, ML **BLOCKED**.

## UI-02B.1 SOC arayüzü · 22 Aralık 2026

[Rapor](docs/v2/UI_02B1_REPORT.md) · [Önce/sonra](docs/v2/UI_02B1_VISUAL_COMPARISON.md) · [Testler](docs/v2/UI_02B1_TEST_REPORT.md) · [Ekranlar](docs/v2/UI_02B1_RESPONSIVE_REPORT.md) · [API önerisi](docs/v2/UI_02B2_API_PROPOSAL.md) · [Sürüm planı](docs/v2/VERSION_2_RC1_PLAN.md) · [LIVE-03](docs/v2/LIVE_03_READINESS.md)

- Komuta Merkezi, grafik, topoloji, dedektör sağlığı, kaynak adları, boş ve kesik durumlar yenilendi. 17 bulgunun 14'ü kapandı, G16 ve G17 kısmen, G14 (sürüm) yalnız planlandı.
- Güncel aday `Agnobet-UI-02B1-Windows.zip` (`552b89d2…`), uygulama `bde3fab`. Motor UI-02A ile aynı. **Loopback kabulü yapılmadı**; görüntüler kurgulanmış veriden.
- E2E 187/187, Vitest 835. API geri yükleme testi hâlâ Docker koruması nedeniyle **engelli**. `final-2` sağlam, DETECT-02B **NOT_READY**, LIVE-03 **NOT_READY**, ML **BLOCKED**, görsel kabul kullanıcıda.

## UI-02A.1 çalışma zamanı kabulü · 22 Aralık 2026

[Kabul](docs/v2/UI_02A_ACCEPTANCE_REPORT.md) · [Ölçümler](docs/v2/UI_02A_RUNTIME_METRICS.json) · [Görsel inceleme](docs/v2/UI_02A_VISUAL_REVIEW.md) · [UI-02B planı](docs/v2/UI_02B_DESIGN_PLAN.md) · [LIVE-03](docs/v2/LIVE_03_READINESS.md)

- UI-02A Windows adayı izole loopback'te **PASS**: 2 tamamlandı, 1 Durdur düğmesiyle iptal, alarm 0. Dedektör tablosu API ile 48/48 satırda eşleşti; sekme başına tek SSE, HTTP yedeği çalıştı.
- Isınmanın tamamlanması ve alarm kökeni görülmedi. 17 görsel bulgu UI-02B planında; kod değişmedi.
- P22 kapandı. `final-2` sağlam. DETECT-02B **NOT_READY**, LIVE-03 **NOT_READY** (kullanıcı onayı), ML **BLOCKED**, nihai görsel kabul kullanıcıda.

## UI-02A dedektör ve sensör sağlığı · 22 Aralık 2026

[Rapor](docs/v2/UI_02A_REPORT.md) · [Testler](docs/v2/UI_02A_TEST_REPORT.md) · [API](docs/v2/UI_02A_API_CHANGES.md) · [Paket](docs/v2/WINDOWS_UI_02A_RELEASE_CANDIDATE.md) · Görüntüler *(görsel yerel arşivde)*

- Sekiz dedektörün sağlığı arayüzde; kapanış sonrası değerler "Bilinmiyor", Windows yakalama ile kayıtlı sensörler ayrı, sekme başına tek SSE akışı.
- Güncel aday `Agnobet-UI-02A-Windows.zip` (`84dbf553…`), uygulama `3035060`. Tespit kararları DETECT-03A ile aynı. Loopback kabulü yukarıda.
- E2E 187/187, API 268 geçti ve geri yükleme testi Docker koruması nedeniyle **engelli**. `final-2` sağlam, DETECT-02B **NOT_READY**, ML **BLOCKED**, görsel kabul kullanıcıda.

## DETECT-03A.1 normal trafik kabulü · 22 Aralık 2026

[Kabul](docs/v2/DETECT_03A_ACCEPTANCE_REPORT.md) · [Ölçümler](docs/v2/DETECT_03A_RUNTIME_METRICS.json) · [Motor manifesti](docs/v2/DETECT_03A_ENGINE_MANIFEST.json) · [Riskler](docs/v2/DETECT_03A_REMAINING_RISKS.md) · [Arayüz planı](docs/v2/DETECT_03A_UI_INTEGRATION_PLAN.md)

- DETECT-03A Windows adayı izole loopback'te üç normal koşuyla **PASS**: 2 tamamlandı, 1 Durdur düğmesiyle iptal; alarm 0, kapasite kaybı 0.
- Kapasite yalıtımı yük altında doğrulanmadı; sinyal oluşmadığı için alarm gerekçesi yolu gerçek uygulamada çalışmadı.
- P21 kapandı. `final-2` sağlam. DETECT-02B **NOT_READY** (P19 ve izinler), ML **BLOCKED**, üretim onayı yok.

## DETECT-03A V1 güvenilirlik ve kapasite · 22 Aralık 2026

[Rapor](docs/v2/DETECT_03A_REPORT.md) · [Yalıtım](docs/v2/V1_CAPACITY_ISOLATION_REPORT.md) · [Alarm](docs/v2/V1_ALARM_RELIABILITY_REPORT.md) · [Karşılaştırma](docs/v2/V1_BEFORE_AFTER_COMPARISON.md) · [Performans](docs/v2/V1_MEMORY_PERFORMANCE_REPORT.md) · [Mühür](docs/v2/DETECT_02B_SEAL_IMPACT_REPORT.md) · [Paket](docs/v2/WINDOWS_DETECT_03A_RELEASE_CANDIDATE.md)

- Bir dedektörün kapasite kaybı artık yalnız kendisini etkiliyor; ortak veri kusuru hâlâ hepsini durduruyor. Durum tabloları sınırlı. Eşikler ve alarm politikası aynı.
- Kapasite baskısı olmayan beş yerel kayıtta eski ve yeni motor birebir aynı. Muhstik'te 34 tarama sinyali: 1 → 3 alarm, 32 → 0 çekimser.
- Güncel aday `Agnobet-DETECT-03A-Windows.zip` (`9fd93653…`), uygulama kaynağı `56c449e`. Loopback kabulü yukarıda.
- `final-2` mührü sağlam; yeni motorun normal trafik kabulü yapıldı. DETECT-02B **NOT_READY**, ML **BLOCKED**.

## AI-02A özellik, hız ve tarama araştırması · 22 Aralık 2026

[Rapor](docs/v2/AI_02A_RESEARCH_REPORT.md) · [V1 incelemesi](docs/v2/V1_DETECTION_RELIABILITY_REVIEW.md) · [Karşılaştırma](docs/v2/AI_02A_DETECTION_COMPARISON.md) · [Performans](docs/v2/AI_02A_PERFORMANCE_REPORT.md) · [Özellikler](docs/v2/AI_02A_FEATURE_SCHEMA_V2.md) · [Veri](docs/v2/AI_02A_DATA_INTEGRITY_REPORT.md) · [AI-02B taslağı](docs/v2/AI_02B_TRAINING_PLAN.md) · [Gölge](docs/v2/AI_SHADOW_READINESS.md)

- Yatay taramada basit yayılım kuralı, eğitilmiş ağaç modelleriyle aynı düzeyde aday buldu (42.941 / 41.905 / 41.249; 49.774 pencere). Geliştirme bulgusu, doğrulama değil.
- **V1 bulgusu:** periyodiklik tablosu dolunca bütün dedektörlerin sinyali çekimser kalabiliyor. Ürün kodu değişmedi.
- Özellik çıkarımı 1,4–13 kat hızlandı, eski 37 özellik 90.863 pencerede aynı. v2 adayı 42 özellik.
- Model eğitilmedi. ML **BLOCKED**, metrik kapısı NOT_MET, gölge çalışma hazır değil.

## AI-01B dış veriyle değerlendirme · 22 Aralık 2026

[Rapor](docs/v2/AI_01B_EXTERNAL_VALIDATION_REPORT.md) · [Veri](docs/v2/AI_01B_DATASET_AUDIT.md) · [Genelleme](docs/v2/AI_01B_GENERALIZATION_REPORT.md) · [Özellikler](docs/v2/AI_01B_FEATURE_STABILITY_REPORT.md) · [Modeller](docs/v2/AI_01B_MODEL_COMPARISON.md) · [AI-02](docs/v2/AI_02_READINESS.md)

- Dört model yeniden eğitilmeden 7 IoT-23 senaryosunda denendi. **Genelleme gösterilemedi**; hiçbir model önceden yazılan kuralı geçmedi.
- Ağaç modelleri yatay taramayı buldu, komuta trafiğini büyük ölçüde kaçırdı. LightGBM, Echo'da 881 normal pencerenin 151'inde aday üretti.
- Metrik kapısı NOT_MET (etiketler aynı kayıttan). ML **BLOCKED**, ürün kodu ve eşikler aynı.
- V1 bulgusu: yatay taramada durum sınırına ulaşılıyor; periyodik bağlantı kuralı normal bir cihazda da sinyal veriyor.

## AI-01A yerel eğitim · 22 Aralık 2026

[Eğitim](docs/v2/AI_01A_TRAINING_REPORT.md) · [Karşılaştırma](docs/v2/AI_01A_MODEL_COMPARISON.md) · [Sızıntı](docs/v2/AI_01A_DATA_LEAKAGE_REPORT.md) · [Kaynak](docs/v2/AI_01A_RESOURCE_BENCHMARK.md) · [Bağımsız veri](docs/v2/INDEPENDENT_DATASET_RESEARCH.md)

- Dört aile yerel CSE-CIC-IDS2018 ile eğitildi, tekrar üretilebilir. Yalnız geliştirme; ML etkinleştirme **BLOCKED**, ürüne bağlı değil.
- Denetimli modeller aynı kampanyayı görünce botu buluyor, görmediği türe genellemiyor. Selde istatistiksel model paket hızı kuralını geçmiyor.
- Etiketler takvime dayandığı için metrik kapısı NOT_MET; oran yayımlanmadı.

## Güncel aday ve AI-01 temeli · 22 Aralık 2026

[Paket](docs/v2/WINDOWS_UPDATED_CANDIDATE_REPORT.md) · [Gecikme](docs/v2/LATENCY_VALIDATION_REPORT.md) · [Özellikler](docs/v2/AI_01_FEATURE_PIPELINE_REPORT.md) · [Veri](docs/v2/AI_01_DATA_REQUIREMENTS.md)

- Güncel aday `Agnobet-LATENCY-RC1-Windows.zip` (`95043308…`), uygulama kaynağı `e957a4a`. Yönetici ve analist duman testi geçti; gerçek yakalama yapılmadı.
- Gecikme izleri bağımsız denetleniyor (`latency_check.py`); sentetik alarm zinciri paketli uygulamada uçtan uca geçti.
- AI-01: `agnobet-live-window-v1`, 37 özellik, kayıt ve canlı okuyucu aynı kod. Ürüne bağlı değil.
- Mühür `final-2` sağlam. DETECT-02B başlamadı: yürütme yolu ve O1/O2/O4/O7 kullanıcı kararı.

## A2 gerçek doğrulama ve gecikme altyapısı · 22 Aralık 2026

[Rapor](docs/v2/LAB_A2_LATENCY_REPORT.md) · [Kanıt](docs/v2/LAB_A2_STOP_EVIDENCE.json). Mühür `final-2` bozulmadı.

- A2 **OBSERVED**: 3. `normal` koşusunda durdurma süren bir web isteğine denk geldi; sonrasında işlem başlamadı.
- Gecikmenin beş aşaması damgalanıyor, izler `latency_traces.py` ile üretiliyor. Yalnız çevrimdışı doğrulandı.
- Benzetimde 84 saldırı koşusunun yalnız 28–38'i yeni alarm satırı açıyor; diğerlerinin gecikmesi ölçülemez.

O günkü engellerden yeni Windows adayı kapandı; güncel durum yukarıda.

## Ön kayıt final-2 (A1–A4) · 22 Aralık 2026

[Rapor](docs/v2/LAB_PREREGISTRATION_V2_REPORT.md). `final-2`, `dec47a54…f60df4a9`, kaynak commit `338626f`. `final-1` kuralları aynen; eklenen: 180 sabit birim, geçersiz kayıt ile dedektör başarısızlığı ayrımı, önceden sabit koşu sırası.

- A1 kapandı: web sunucusu, model işçisi, tarayıcı ve test sürücüsü yönetici yetkisiz.
- A2 o gün yalnız çevrimdışı doğrulanmıştı.
- Güncel aday `Agnobet-SEAL-V2-Windows.zip` (`57d5f593…`), yalnız HTTP duman testi.

Güncel engeller yukarıda.

## Ön kayıt mühürlendi (O3-M) · 22 Aralık 2026

[Rapor](docs/v2/LAB_PREREGISTRATION_SEAL_REPORT.md). `agnobet-lab-preregistration-v1/final-1`, `48df6556…38c71f02`, 2026-12-22T08:54:12Z, kaynak commit `c13c4a3`. Kurallar taslak 4 ile aynı. Kural ya da değerlendirme kodu değişirse mühür bozulur ve sonuç üretilmez; değişiklik yeni sürüm ister.

O günkü aday `Agnobet-O3M-SEALED-Windows.zip` (`a466ff53…`), yalnız HTTP duman testi. Faz 1 adayından tek içerik farkı `lab_preregistration.py`.

O gün açık olan A1–A4 için yukarıya bakın. DETECT-02B başlamadı; Faz 2 izinleri verilmedi.

## Faz 1 PASS · Yeniden test · 22 Aralık 2026

[Rapor](docs/v2/LAB_PHASE1_RETEST_REPORT.md) · [Kanıt](docs/v2/LAB_PHASE1_RETEST_EVIDENCE.json). PHASE1-FIX adayıyla, yalnız `normal`: 2 tamamlanan, 1 iptal edilen koşu; sıradaki koşu başlamadı. R1–R8 karşılandı. Kayıtlar taslak 4'e bağlı, Durdur'dan sonra yeni işlem yok, arayüz metni doğru, 0 alarm.

Tespit başarısı ölçülmedi. Bu test sırasında ön kayıt mühürsüzdü; sonradan mühürlendi (yukarıda).

## PHASE1-FIX · 22 Aralık 2026

[Rapor](docs/v2/LAB_PHASE1_FIX_REPORT.md) · [Yeniden test planı](docs/v2/LAB_PHASE1_RETEST_PLAN.md). Kullanıcı Faz 1'i kısmi kabul etti. Üç sorun düzeltildi ve çevrimdışı doğrulandı:

- Referans ve arşiv kayıtları taslak 4 özetine ve kimliğine bağlı. Eksik ya da uyuşmayan özet reddedilir; taslak mühürlü görünemez.
- Durdur'dan sonra yeni işlem başlamaz. Süren ve sonradan başlayan işlemler ayrı kaydedilir. Kapanış ve oturum sonu da trafiği durdurur.
- Normal senaryonun arayüz metni düzeltildi.

Yeni aday `Agnobet-PHASE1-FIX-Windows.zip` (`04ecaad4…`), yalnız HTTP duman testi. Gerçek koşu sonradan T1–T3 ile yapıldı (yukarıda). Ön kayıt mühürsüz, eşikler ve metrik kapısı aynı.

## DETECT-02A.3 Faz 1 · Normal trafik · 22 Aralık 2026

[Rapor](docs/v2/LAB_PHASE1_NORMAL_TRAFFIC_REPORT.md) · [Kaynaklar](docs/v2/LAB_PHASE1_RESOURCE_REPORT.md) · [Kanıt](docs/v2/LAB_PHASE1_EVIDENCE.json). **İlk koşu KISMİ:** 8 ölçütün 7'si karşılandı; kalan ölçüt yeniden testte kapandı.

- İki süreç oturumunda 4 tamamlanmış ve 1 iptal edilmiş `normal` koşu. Başlamayan koşunun kaydı yok. Zincirler geçerli, alarm yok, kapanış temiz.
- **Engel:** Windows adayı ön kayıt özetini kayıtlara yazmıyor. Taslak 4 özetiyle okuyucu beş kaydı da reddediyor (`preregistration_mismatch`).
- Yalnız loopback yakalandı. Saldırı senaryosu, fiziksel yakalama, Docker, model ve eşik değişikliği yok. Tespit başarısı ölçülmedi.
- DETECT-02B hazır değil; ön kayıt mühürlenmedi.

## DETECT-02A.3 kararları (K1–K5, Ü1–Ü2) · 22 Aralık 2026

Kullanıcı K1–K5 kararlarını ve Ü1–Ü2 ürün değişikliklerini koşullarıyla kabul etti; uygulandı. [Uygulama raporu](docs/v2/DETECT_02A_3_IMPLEMENTATION_REPORT.md) · [Kabul kartı](docs/v2/DETECT_02B_ACCEPTANCE_CARD.md).

- Ön kayıt **taslak 4** (`35ed8e48…`), mühürlenmedi. Hedefler, metrik kapısı, V1 alarm politikaları ve eşikleri aynı.
- K1 grup = süreç oturumu (yeniden başlatma bağımsızlığın kanıtı değil). K2 6 grup, ICC = 0,02 planlama varsayımı; duyarlılık korunur; hatasız 180 koşu. K3 `dos` birleşik ve senaryo bazında. K4 negatif çekimserler paydada, kapsam koşulu hükümde. K5 gecikme izi geçerlilik koşulları.
- Ü1 `processSession` ve gerçek `clock.domain`; Ü2 `perf_counter` ve sekme görünürlüğü. Çözünürlük doğruluk değildir.
- Faz 0 yeniden geçti. Yeni Windows adayı `Agnobet-DETECT-02A3-Windows.zip` (kurulmadı, yayımlanmadı).
- Lab koşusu, trafik, yakalama, Docker ve model işi yok. Faz 1 sonradan koşuldu (yukarıda).

## DETECT-02A.3 · 22 Aralık 2026

[Ön kayıt mühür öncesi inceleme](docs/v2/PREREGISTRATION_SEAL_REVIEW.md). Kullanıcı O3 için seçenek B'yi seçti; ön kayıt mühürlenmedi (taslak 3, `9d97df3a…`). Hedefler aynı.

Bulgular:

- **Yuvarlama açığı kapandı.** Kararlar artık yuvarlanmamış değerlerle veriliyor: 3 alarm için 172 değil 173 negatif gerekir.
- **Grup kuralı yanlış alarmı da kapsıyor.**
- **Bağımlılık:** İki grup orta düzey ICC'yi karşılayamaz. Etkili çare daha çok bağımsız oturum.
- **Batch sorunu:** Attack Lab'da grup bugün ≤ 9 koşuluk batch; mühürden önce grup tanımı kararı (K1) gerekiyor.
- **Ölçüm belirsizliği:** Aynı makinede ± ~20 ms. Sunucu monotonik saati 16 ms adımlı. Gizli sekme ölçümü geçersiz kılar.
- **Kaynak:** Boş RAM 5,3 GB (6 GiB gerekli), disk 24,7 GB.
- **Düzeltme:** Koşu sayısı yanlış hesaplanmıştı. `dos` sınıfı `syn_flood` ve `udp_flood`'u birlikte kapsadığından iki grupta 146 koşu yeter, dünkü 178 değil.

Faz 0 çevrimdışı kabul geçti. Trafik, yakalama, Docker, model ve ürün kodu değişikliği yok.

## DETECT-02A.2 · 21 Aralık 2026

[Laboratuvar çalışma zamanı hazırlığı](docs/v2/DETECT_02A_2_REPORT.md).

- Attack Lab'a bağlananlar: [bağımsız referans kaydı, değişmez koşu arşivi ve gecikme damgaları](docs/v2/LAB_RUNTIME_INTEGRATION_REPORT.md).
- 15 Aralık yakalama hatalarının [kök nedeni](docs/v2/LAB_CAPTURE_FAILURE_ANALYSIS.md): koşu sırasında aynı hesapla yeniden giriş. Koruma doğru çalıştı. Attack Lab artık kuyruğu durduruyor ve yakalama yoksa trafik üretmiyor.
- Çevrimdışı meşru yük fixture'ları: flood adayı yok. V1 `outbound_volume` büyük yedek yüklemesini işaretliyor.
- Ön kayıt taslak 2 (`21e160b5…`): O3 seçenek B, hedefler aynı.
- Doğrulama yalnız sahte süreçler ve çevrimdışı veriyle yapıldı. Trafik, yakalama, Docker, model ve eşik değişikliği yok.

## DETECT-02A.1 · 21 Aralık 2026

[Laboratuvar koşusu için çevrimdışı hazırlık](docs/v2/DETECT_02A_1_REPORT.md). Hazırlanan bileşenler: Attack Lab rapor adaptörü, [bağımsız referans etiket günlüğü](docs/v2/LAB_REFERENCE_LABEL_CONTRACT.md), [gecikme ölçüm sözleşmesi](docs/v2/DETECTION_LATENCY_CONTRACT.md) ve [ön kayıt taslağı](docs/v2/LAB_PREREGISTRATION_DRAFT.md) (`ef77375f…`, onaysız). Mevcut Attack Lab kaydı `NOT_EVALUABLE`: 9 koşudan 8'i yakalama hatası, kalan 1 normal koşunun etiketi bağımsız değil. n = 30 ile hedefler nokta tahminiyle değerlendirilebilir, %95 güvenle kanıtlanamaz. Trafik, lab, Docker, model ve ürün kodu değişikliği yok.

## DETECT-02A · 21 Aralık 2026

[Kontrollü doğrulama altyapısı](docs/v2/DETECT_02A_REPORT.md). V1 flood sinyalleri eklemeli `agnobet-flood-classification-v1` alanı taşıyor: aday, kanıt kalitesi, görünür kaynak ve doğrulanmış sınıf ayrı. Doğrulanmış sınıf her zaman boş. `attackType`, eşikler ve geçmiş alarmlar değişmedi. [Doğrulama laboratuvarı](docs/v2/CONTROLLED_LAB_ARCHITECTURE.md) ve [uygulama telemetrisi](docs/v2/APPLICATION_TELEMETRY_CONTRACT.md) yalnız çevrimdışı ve sentetik verilerle çalıştı. Kapı NOT_MET. Disk %95 dolu; lab için RAM ön koşulu sağlanmıyor. İzole lab, ML ve üretim onaysız.

## DETECT-01B · 21 Aralık 2026

[Veri doğrulaması ve gölge değerlendirmesi](docs/v2/DETECT_01B_REPORT.md). Yerel CSE-CIC-IDS2018 DDoS kayıtları bütün (7/7 CRC), ama takvim etiketli, tek yakalama ve önceden kullanılmış: [geliştirme verisi](docs/v2/DATASET_LABEL_VALIDATION.md). Metrik kapısı NOT_MET, oran üretilmedi. 126 birimde Benign'de aday yok. HOIC'nin 10/30 birimi V1 eşiğinin sınırında DoS sınıfıyla. LOIC-UDP 6/6. DDoS kuralı hiç tetiklenmedi. Arayüz flood alarmlarını kaynağı doğrulanmamış aday olarak gösteriyor. V1, eşikler ve API değişmedi. ML engelli, üretim onaysız.

## DETECT-01A · 21 Aralık 2026

[Çevrimdışı DoS/DDoS doğrulaması](docs/v2/DETECT_01A_REPORT.md). V1 değişmedi. Yanına araştırma/gölge incelemesi eklendi. Bağımsız etiketli veri yetersiz olduğundan precision, recall ve F1 üretilmedi. Kayıtlı DDoS kesitinde V1 sınıfı DoS, gölge sınıf vermiyor. DoS kesiti düşük hacimli, hacim kuralları kapsamıyor. [Kapsam matrisi](docs/v2/DETECTION_COVERAGE_MATRIX.md): fiziksel doğrulama hiçbir sınıfta yok. Teknik PARTIAL, canlı saldırı doğrulaması yok, ML engelli, üretim onaysız.

## LIVE-02 · 21 Aralık 2026

[Grafik ve kalite güncellemesi](docs/v2/LIVE_02_REPORT.md) ayrı Windows adayında boşta ve maskeli test girdileriyle doğrulandı. Fiziksel kanıt LIVE-01R2'ye ait. Sürücü kaybı bilinmiyor. DETECT-01 çevrimdışı kayıt incelemesine hazır.

## LIVE-01R2 · Fiziksel gözlem · 21 Aralık 2026

[Kısmi doğrulama](docs/v2/LIVE_01R2_CAPTURE_REPORT.md). Ayrı onaylı ikinci denemede 30,1 saniye, 7.379 paket ve iki yön gözlendi. Kontrollü kapanış doğrulandı. Grafik saati ve ölçülmeyen kayıp sayaçları açık.

## LIVE-01R2 · 21 Aralık 2026

[Kullanıcı beyanları bekleniyor](docs/v2/LIVE_01R2_REPORT.md). Private ve yönetici yetkisi doğrulandı. Boşta HTTP/SSE ve uygulama kapanışı sınandı. Fiziksel gözlem 0 saniye.

## LIVE-01R · 21 Aralık 2026

[Ön kontrol BLOCKED](docs/v2/LIVE_01R_REPORT.md). Windows yönetici yetkisi doğrulandı. Etkin Wi-Fi kategorisi Public. Özel ağ koşulu sağlanmadı. Fiziksel gözlem 0 saniye.

## LIVE-01 · 21 Aralık 2026

[Ön kontrol BLOCKED](docs/v2/LIVE_01_REPORT.md). INTEG-02 dosyaları ve Npcap yapılandırması doğrulandı. AdminOnly açık, Windows süreci yükseltilmemiş. Fiziksel gözlem 0 saniye. Gerçek ağ ve canlı arayüz doğrulanmadı. [DETECT-01](docs/v2/DETECT_01_READINESS.md) beklemede.

## INTEG-02 · 21 Aralık 2026

`integration/v2` · Uygulama 534e155. [Entegrasyon özeti](docs/v2/INTEG_02_REPORT.md) · [API](docs/v2/API_TEST_RECOVERY_REPORT.md) · [Windows](docs/v2/DEPLOYMENT_VALIDATION_REPORT.md) · [LIVE-01](docs/v2/LIVE_01_ACCEPTANCE_CARD.md)

Redis kaynaklı altı başarısızlık ve bir kapanış hatası izole test ortamında giderildi. API 268 geçti, korumalı geri yüklemede bir başarısızlık ve bir kapanış hatası var. Windows paketi ayrı üretildi. Teknik kabul kısmi. Görsel kabul ve ikinci cihaz açık. Fiziksel ağ doğrulanmadı, ML aktivasyonu engelli, üretim onaysız.

## INTEG-01 · 21 Aralık 2026

Güncel yerel dal `integration/v2`. Foundation 03815e2 ve Detection 7b3bd3b, 617340b ile birleştirildi. Uygulama 9d5e617 ile paketlendi. Windows başlatma ve kapanış doğrulandı. Teknik durum PARTIAL, görsel durum REVIEW_REQUIRED. Fiziksel ağ ve üretim doğrulanmadı, ML aktivasyonu engelli.

[Entegrasyon raporu](docs/v2/INTEG_01_REPORT.md) · [Test sonuçları](docs/v2/INTEGRATION_TEST_REPORT.md) · [Windows adayı](docs/v2/WINDOWS_RELEASE_CANDIDATE.md)

## Önceki Foundation kaydı

Güncelleme: 2026-12-20 · Dal: `v2/foundation` · Taban: `3812390` (main, v1.6.0)

| Alan | Durum |
|---|---|
| Birinci dönem (v1.6.0) | `main` üzerinde, değiştirilmedi |
| V2-00 Depo denetimi | Tamamlandı — `docs/v2/REPOSITORY_AUDIT.md` |
| V2-01 Command Center | Uygulandı — `docs/v2/V2_01_REPORT.md` |
| V2-01B Premium frontend | Uygulandı · TECHNICAL_STATUS: PARTIAL · VISUAL_STATUS: REVIEW_REQUIRED · PRODUCTION_STATUS: NOT_APPROVED — `docs/v2/V2-01B_REPORT.md` |
| V2-01C Modül sayfaları | Uygulandı · TECHNICAL_STATUS: PARTIAL · VISUAL_STATUS: REVIEW_REQUIRED · PRODUCTION_STATUS: NOT_APPROVED — `docs/v2/V2-01C_REPORT.md` |
| V2-02 … V2-08 | Planlandı — `docs/v2/MASTER_ROADMAP.md` |

## Son doğrulama (2026-12-20, V2-01C)
* Typecheck, lint, production build (standart + Windows profil A + DEMO profil B): PASS
* Vitest: 774/774 PASS · fixture araçları pytest: 6/6 PASS
* Kontrast: 23/23 PASS
* Tarayıcı denetimi (Chromium, production build): DEMO 87/87, gerçek profil 52/52 PASS
* Playwright E2E, ana API pytest: çalıştırılamadı (Docker yok)

## Özellik sınıflandırması
`docs/v2/REPOSITORY_AUDIT.md` §15.
