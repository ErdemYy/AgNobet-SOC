# TASKS

## MASTER FINAL ve 2.0.0-rc.5 · 24 Aralık 2026

- [x] Kaynak denetimi, backend düzeltmeleri, 13 sınıf için ikinci denetim; [rapor](docs/v2/MASTER_FINAL_REPORT.md).
- [x] Ön kayıtlı iki eşikli kural deneyi: **REJECTED**; [karar](docs/v2/MODEL_DECISION_FINAL.md).
- [x] B17 ve B18 pakette; arayüz denetimi; tablet Komuta Merkezi ile açılır.
- [x] Tam test, rc.5 paketi, kararlılık, geri dönüş, masaüstü simgesi; [matris](docs/v2/TEST_MATRIX_FINAL.md).
- [ ] rc.5 görsel kabulü (kullanıcı).
- [ ] Android uygulamasının gerçek tablette denenmesi (kullanıcı).
- [ ] B13 fiziksel gözlem (ayrı izin) ve B14 için kanıt.
- [ ] Bağımsız etiketli veri; lisansı uygun yeni bir kaynak.
- [ ] `lightgbm` için düzeltilmiş sürüm çıkınca CVE istisnasını kaldır (`.github/workflows/ci.yml`).

## MASTER-06 · 23 Aralık 2026

- [x] AI-02B kök neden, AIT pilotu, özellik eşliği, ön kayıtlı deney; [rapor](docs/v2/MASTER_06_REPORT.md).
- [x] AI-02C değerlendirme aracı; [hazırlık](docs/v2/AI_02C_READINESS_M06.md).
- [x] B17 ve B18, kaynak kodda; görseller *(görsel yerel arşivde)*.
- [x] B17 ve B18'in pakete girmesi (rc.5, yukarıda).
- [ ] Bağımsız etiketli yeni veri ailesi (kullanıcı kararı).

## MASTER-04 + MASTER-05 ve 2.0.0-rc.4 · 23 Aralık 2026

- [x] B15, B16, B9–B13 regresyonları, durdurma kaydedicisi, Ruff farkı; [rapor](docs/v2/MASTER_04_05_REPORT.md).
- [x] 13 sınıf matrisi, çevrimdışı olay denetimi, karar eşliği, motorlar, geri yükleme provası.
- [x] Tam test, rc.4 paketi, yakalamasız paket kabulü; [matris](docs/v2/RC4_TEST_MATRIX.md).
- [x] rc.4 ile en fazla üç normal loopback koşusu; [kabul](docs/v2/RC4_ACCEPTANCE_REPORT.md).
- [ ] rc.4 görsel kabulü (kullanıcı); toplu inceleme *(görsel yerel arşivde)*.
- [ ] B13 fiziksel gözlem (ayrı izin); [kart](docs/v2/B13_PHYSICAL_OBSERVATION_CARD.md).
- [ ] Bağımsız etiketli veri (kullanıcı kararı).
- [x] B17, B18: kaynakta tamam, pakette değil (yukarıda).

## MASTER AI-03 ve 2.0.0-rc.3 · 23 Aralık 2026

- [x] DETECT-03B, UI-03, ENGINE-01, RECOVERY-01, AI-02B eğitimi, AI-03 gölge yolu; [rapor](docs/v2/MASTER_AI03_REPORT.md).
- [x] Tam test, rc.3 paketi, paket duman testi; [matris](docs/v2/RC3_TEST_MATRIX.md).
- [x] rc.3 ile üç normal loopback koşusu; [kabul](docs/v2/RC3_ACCEPTANCE_REPORT.md).
- [x] rc.3 görsel kabulü (kullanıcı, 23 Aralık 2026); toplu inceleme *(görsel yerel arşivde)*.
- [x] B15 ve B16 (rc.4, yukarıda); [liste](docs/v2/RC2_BACKLOG.md).
- [ ] AI-02C bağımsız doğrulama (veri yok).

## LIVE-04A · 23 Aralık 2026

- [x] B9–B13 düzeltmeleri, B14 incelemesi, kapsam matrisi; [rapor](docs/v2/LIVE_04A_REPORT.md).
- [x] rc.2 görsel kabulü (kullanıcı).
- [x] Yeni paket, E2E ve loopback kabulü (rc.3, yukarıda).
- [x] DETECT-03B (yukarıda).
- [ ] B13'ün gerçek ağda doğrulanması (ayrı onay).

## LIVE-03 · 23 Aralık 2026

- [x] Gerçek ağda tek pasif gözlem; [rapor](docs/v2/LIVE_03_REPORT.md).
- [x] B11–B14 LIVE-04A'da ele alındı; B14 çözülmedi; [liste](docs/v2/RC2_BACKLOG.md).
- [x] rc.2 görsel kabulü (kullanıcı).

## RC2 kabulü · 23 Aralık 2026

- [x] rc.2 ile üç normal koşu, performans karşılaştırması (B5), görseller, LIVE-03 kartı; [rapor](docs/v2/RC2_ACCEPTANCE_REPORT.md).
- [x] LIVE-03 kullanıcı onayları (yukarıda).
- [x] B9 ve B10 (LIVE-04A); [liste](docs/v2/RC2_BACKLOG.md).

## 2.0.0-rc.2 · 23 Aralık 2026

- [x] B1–B4, bağımsız Python ortamı (B8), `2.0.0-rc.2` paketi, tam regresyon; [rapor](docs/v2/RC2_RELEASE_REPORT.md).
- [x] rc.2 görsel kabulü (kullanıcı).
- [x] rc.2 ile normal loopback kabulü (yukarıda).
- [ ] B6 ve B7; [liste](docs/v2/RC2_BACKLOG.md).

## RC1 entegrasyonu · 22 Aralık 2026

- [x] rc.1 entegrasyon, E2E ve regresyon testleri; [matris](docs/v2/RC1_FULL_TEST_MATRIX.md).
- [ ] Şifreli geri yükleme (**BLOCKED**, karar bekliyor).
- [x] RC2 B1–B4 ve B8 (yukarıda); B5–B7 açık.
- [x] LIVE-03 kullanıcı onayları (yukarıda).

## RC1 kabulü · 22 Aralık 2026

- [x] rc.1 ile üç normal koşu, performans karşılaştırması, görsel inceleme, kullanıcı rehberi; [rapor](docs/v2/RC1_ACCEPTANCE_REPORT.md).
- [ ] rc.1 görsel kabulü (kullanıcı).
- [x] K1–K4 arayüz bulguları [RC2 listesine](docs/v2/RC2_BACKLOG.md) B1–B4 olarak alındı.
- [x] Docker testleri D1–D7 (yukarıda).

## UI-02B.2 ve 2.0.0-rc.1 · 22 Aralık 2026

- [x] R1–R5, beacon doluluğu, bitiş nedenleri, kısalan sayfalar, `2.0.0-rc.1`, RC1 paketi; [rapor](docs/v2/UI_02B2_REPORT.md).
- [x] UI-02B.1 görsel kabulü (kullanıcı).
- [x] rc.1 ile normal loopback kabulü (yukarıda).
- [x] E2E ve veritabanı testlerinin bu kodla koşulması (yukarıda).
- [ ] rc.1 ekranlarının görsel kabulü (kullanıcı).

## UI-02B.1-R kabul ve kaynak denetimi · 22 Aralık 2026

- [x] Üç normal koşu, görsel inceleme dosyası, disk denetimi, UI-02B.2 planı; [rapor](docs/v2/UI_02B1_ACCEPTANCE_REPORT.md).
- [x] RESOURCE-01 temizliği, 1. ve 2. adım; [sonuç](docs/v2/RESOURCE_CLEANUP_PLAN.md).
- [ ] Temizliğin 3. ve 4. adımı (onay bekliyor, zorunlu değil).
- [x] R1–R5 bulguları; [plan](docs/v2/UI_02B2_IMPLEMENTATION_PLAN.md) (yukarıda).

## UI-02B.1 SOC arayüzü · 22 Aralık 2026

- [x] UI-02B.1: grafik ekseni, topoloji, kaynak adları, kapasite, boş ve kesik durumlar, Öncelikli inceleme; [rapor](docs/v2/UI_02B1_REPORT.md).
- [ ] Görsel kabul (kullanıcı).
- [x] UI-02B.1 paketiyle normal loopback kabulü.
- [x] UI-02B.2: beacon doluluğu, canlı sayfanın kalan uzunluğu, mobil yoğunluk (yukarıda).
- [x] `2.0.0-rc.1` geçişi; [plan](docs/v2/VERSION_2_RC1_PLAN.md) (yukarıda).

## UI-02A.1 çalışma zamanı kabulü · 22 Aralık 2026

- [x] Üç normal koşu, arayüz-API eşliği, görsel inceleme, UI-02B planı, LIVE-03 hazırlığı; [rapor](docs/v2/UI_02A_ACCEPTANCE_REPORT.md).
- [x] UI-02B.1 (yukarıda).
- [ ] LIVE-03: kısa pasif fiziksel gözlem (ayrı onay).

## UI-02A dedektör ve sensör sağlığı · 22 Aralık 2026

- [x] Dedektör sağlığı, ayrı sensör durumları, bilinmeyen değerler, tek SSE akışı, UI-02A Windows adayı; [rapor](docs/v2/UI_02A_REPORT.md).
- [ ] Kullanıcının görsel kabulü.
- [x] UI-02A paketiyle normal trafik kabulü (UI-02A.1).
- [ ] Şifreli geri yükleme testinin desteklenen bir yolla doğrulanması (Docker koruması).

## DETECT-03A.1 normal trafik kabulü · 22 Aralık 2026

- [x] Üç normal koşu, kayıt ve sayaç denetimi, motor manifesti, arayüz planı; [rapor](docs/v2/DETECT_03A_ACCEPTANCE_REPORT.md).
- [ ] Kapasite yalıtımının çalışan uygulamada yük altında denenmesi (ayrı onay).
- [x] Komuta Merkezi: kapanış sonrası eski sıfırlar, "0/3 sensör" metni, akış sınırı mesajı (UI-02A).

## DETECT-03A V1 güvenilirlik ve kapasite · 22 Aralık 2026

- [x] Hataların eski motorda üretilmesi, kapasite yalıtımı, sınırlı tablolar, çekimserlik gerekçeleri; [rapor](docs/v2/DETECT_03A_REPORT.md).
- [x] Eski ve yeni motor karşılaştırması, performans, mühür etkisi, DETECT-03A Windows adayı.
- [x] Yeni paketle kısa normal trafik kabulü (DETECT-03A.1).
- [ ] Bütçeyi tek başına dolduran tarama hâlâ çekimser; tasarım kararı.
- [ ] Kernel paket kaybının pencere kalitesine bağlanması (kapsam dışıydı).
- [x] Dedektör sayaçlarının arayüzde gösterilmesi (UI-02A).
- [ ] Normal periyodik bağlantılar için politika (kullanıcı kararı).

## AI-02A özellik, hız ve tarama araştırması · 22 Aralık 2026

- [x] Özellik şeması v2, hızlı çıkarıcı, etiket kuralı v2, tarama karşılaştırması, V1 incelemesi; [rapor](docs/v2/AI_02A_RESEARCH_REPORT.md).
- [x] V1: kapasite kaybını yalnız ilgili dedektöre yazmak ve sözlük büyümesini sınırlamak (DETECT-03A).
- [ ] Yayılım kuralının açılmamış kayıtta bir kez denenmesi (indirme onayı).
- [ ] Daha fazla normal cihaz verisi; AI-02B'den önce.
- [ ] Hızlı çıkarıcıda en uzun duraklamanın azaltılması.

## AI-01B dış veriyle değerlendirme · 22 Aralık 2026

- [x] Seçilmiş IoT-23 kayıtları, dondurma kaydı ve tek seferlik değerlendirme; [rapor](docs/v2/AI_01B_EXTERNAL_VALIDATION_REPORT.md).
- [x] AI-02A: periyodiklik ve hedef yayılımı özellikleri, sınırlı akış yaşı.
- [x] V1: yatay taramada durum sınırı incelemesi (kod değişmedi; düzeltme yukarıda).
- [ ] Bağımsız etiketli veri: metrik kapısı hâlâ geçilmedi.

## AI-01A yerel eğitim · 22 Aralık 2026

- [x] Dört ailenin eğitimi, kontroller, açıklamalar, kayıt; [rapor](docs/v2/AI_01A_TRAINING_REPORT.md).
- [x] Bağımsız veri araştırması (indirme yok); [rapor](docs/v2/INDEPENDENT_DATASET_RESEARCH.md).
- [x] Dış veri seçimi ve indirme (AI-01B, IoT-23).
- [ ] Çıkarıcı hızı: yoğun selde canlı hıza yetişmiyor.

## Güncel aday ve AI-01 temeli · 22 Aralık 2026

- [x] LATENCY-RC1 Windows adayı, bütünlük ve iki rollü duman testi; [rapor](docs/v2/WINDOWS_UPDATED_CANDIDATE_REPORT.md).
- [x] Bağımsız gecikme denetimi ve sentetik uçtan uca zincir; [rapor](docs/v2/LATENCY_VALIDATION_REPORT.md).
- [x] AI-01 özellik çıkarımı, sızıntı kontrolleri, model arayüzü; [rapor](docs/v2/AI_01_FEATURE_PIPELINE_REPORT.md).
- [x] AI-01 geliştirme eğitimi (AI-01A).
- [ ] Bağımsız eğitim ve kabul verisi (kullanıcı onayı); [gereksinimler](docs/v2/AI_01_DATA_REQUIREMENTS.md).
- [ ] Çıkarıcının canlı sensör yanında yük ve eşlik ölçümü (yakalama onayı ister).

## A2 ve gecikme altyapısı · 22 Aralık 2026

- [x] A2-N: gerçek `normal` koşusunda durdurma, **OBSERVED**; [rapor](docs/v2/LAB_A2_LATENCY_REPORT.md).
- [x] Gecikme aşamaları, iz üretici ve çevrimdışı fixture'lar.
- [x] Faz 2 hazırlık denetimi (salt okunur).
- [x] Gecikme damgalarını içeren yeni Windows adayı (LATENCY-RC1).
- [ ] Mühürlü sıranın yürütülme yolu (kullanıcı kararı).
- [ ] Faz 2 izinleri O1, O2, O4, O7.

## final-2 (A1–A4) · 22 Aralık 2026

- [x] A1: yetki ayrımı (`least_privilege.py`, `scripts/lab_session/`); gerçek süreçlerde ölçüldü.
- [x] A2 çevrimdışı: `test_stop_in_flight.py`.
- [x] A3 ve A4: `study.py`, `final-2` mührü; [rapor](docs/v2/LAB_PREREGISTRATION_V2_REPORT.md).
- [x] SEAL-V2 Windows adayı ve HTTP duman testi.
- [x] A2-N ve gecikme izi toplama kapandı; kalanlar yukarıda.

## O3-M mühür · 22 Aralık 2026

- [x] Ön kayıt `final-1` mühürlendi, mühür koruması ve testleri; [rapor](docs/v2/LAB_PREREGISTRATION_SEAL_REPORT.md).
- [x] O3M-SEALED Windows adayı ve HTTP duman testi.
- [x] A1, A3 ve A4 kapandı; A2 gerçek koşusu ve Faz 2 izinleri yukarıda.

## PHASE1-FIX · 22 Aralık 2026

- [x] Ön kayıt bağı, durdurma yayılımı, normal senaryo metni; testler `test_phase1_fix.py` (arka uç ve araştırma).
- [x] Regresyonlar, Faz 0, PHASE1-FIX Windows adayı ve HTTP duman testi.
- [x] T1–T3 onayı ve kısa yeniden test: **PASS**, [rapor](docs/v2/LAB_PHASE1_RETEST_REPORT.md).
- [x] Mühür (O3-M) ve yeni aday. Faz 2 yukarıda.

## DETECT-02A.3 Faz 1 · 22 Aralık 2026

- [x] [Normal trafik koşusu](docs/v2/LAB_PHASE1_NORMAL_TRAFFIC_REPORT.md): 4 tamamlanan, 1 iptal edilen; zincir başları kanıtta.
- [x] Ölçüt 1.4: ön kayıt özeti kayıtlara bağlandı (PHASE1-FIX) ve gerçek koşuyla doğrulandı.
- [x] PHASE1-FIX ile düzeltildi: `normal` koşusundaki "Saldırı trafiği gönderiliyor" metni; Durdur sonrası 200 KB'lık yerel aktarım.
- [ ] Mühür (O3-M), Faz 2 (O1, O2, O4, O7).

## DETECT-02A.3 kararları (K1–K5, Ü1–Ü2) · 22 Aralık 2026

- [x] K1–K5 ön kayıtta (taslak 4, `35ed8e48…`); testler `research/validation/tests/test_detect02a_3.py`.
- [x] Ü1 süreç oturumu ve saat alanı; Ü2 `perf_counter` ve sekme görünürlüğü; testler `deploy/professional-live/test_detect02a3_session_clock.py`, `apps/web/src/lib/latency.test.ts`.
- [x] Backend, web ve araştırma regresyonları; Faz 0 yeniden; Windows adayı ve paket duman testi.
- [x] Faz 1 (O1-N, O2-N, O7-N) koşuldu: KISMİ; yeniden testte PASS.
- [ ] Ü3 kararı (isteğe bağlı).

## DETECT-02A.3 · 22 Aralık 2026

- [x] Grup koşullu örneklem yeterliliği ve bağımlılık duyarlılığı (`preregistration.py`, taslak 3).
- [x] Karar kuralları: yuvarlanmamış değerler, grup kuralına yanlış alarm, kesişim–birleşim hükmü.
- [x] Referans günlüğü bağımsızlık değerlendirmesi; arşiv okuyucusu zincir başlarını veriyor.
- [x] Sunucu ve tarayıcı saat ölçümü; disk ve RAM yeniden ölçümü.
- [x] [Normal trafik kabul planı](docs/v2/LAB_NORMAL_TRAFFIC_ACCEPTANCE_PLAN.md); Faz 0 geçti.
- [ ] Kullanıcı kararları: [kart](docs/v2/DETECT_02B_ACCEPTANCE_CARD.md) §4 K1–K5, §5 Ü1–Ü3.
- [ ] ~~Faz 1 (O1-N, O2-N)~~ PASS; mühür (O3-M), Faz 2 (O1, O2, O4, O7).

## DETECT-02A.2 · 21 Aralık 2026

- [x] P6: Attack Lab referans etiket yazıcısı (`lab_reference.py`), sensörden önce mühür.
- [x] P8: koşu başına değişmez arşiv ve disk bütçesi (`lab_run_archive.py`).
- [x] P9: karar, kayıt, REST iletim ve ilk görünme damgaları ([entegrasyon](docs/v2/LAB_RUNTIME_INTEGRATION_REPORT.md)).
- [x] P10: [yakalama hatası analizi](docs/v2/LAB_CAPTURE_FAILURE_ANALYSIS.md) ve oturum sahipliği düzeltmesi.
- [x] P11: çevrimdışı meşru yük negatif kontrolleri (`research/validation/negative_controls.py`).
- [x] Ön kayıt taslak 2: O3 seçenek B, grup başına koşul, hata başına örneklem tablosu.
- [ ] Gerçek lab koşusunda doğrula: referans/arşiv yazımı, P10 düzeltmesi, saat eşitleme belirsizliği.
- [ ] Kullanıcı kararı: `outbound_volume` meşru yedekleme davranışı (alarm politikası).
- [ ] Kullanıcı onayı: [DETECT-02B kartı](docs/v2/DETECT_02B_ACCEPTANCE_CARD.md) §4 (O1, O2, O3, O4, O7).

## DETECT-02A.1 · 21 Aralık 2026

- [x] Attack Lab rapor adaptörü (`research/validation/attack_lab_adapter.py`).
- [x] [Bağımsız referans etiket günlüğü](docs/v2/LAB_REFERENCE_LABEL_CONTRACT.md).
- [x] [Gecikme ölçüm sözleşmesi](docs/v2/DETECTION_LATENCY_CONTRACT.md).
- [x] [Ön kayıt taslağı ve istatistiksel yeterlilik](docs/v2/LAB_PREREGISTRATION_DRAFT.md).
- [ ] DETECT-02A.2 (onay gerekir, ürün kodu): Attack Lab üretecine referans günlüğü (P6), koşu başına arşiv (P8), alarm ve arayüz zaman damgaları (P9).
- [ ] İnceleme: 15 Aralık `lab_capture_not_running` hatası (P10).
- [ ] Kullanıcı onayı: [DETECT-02B kartı](docs/v2/DETECT_02B_ACCEPTANCE_CARD.md) O1–O4 ve O3 karar kuralı.

## DETECT-02A · 21 Aralık 2026

- [x] [Disk ve kaynak envanteri](docs/v2/RESOURCE_BUDGET_REPORT.md). Silme yok.
- [x] V1 flood sınıflandırmasını sürümlü ve eklemeli alanla ayır; arayüzde dört durum.
- [x] [Doğrulama laboratuvarı çekirdeği](docs/v2/CONTROLLED_LAB_ARCHITECTURE.md) ve [uygulama telemetrisi sözleşmesi](docs/v2/APPLICATION_TELEMETRY_CONTRACT.md).
- [x] [Bağımsız doğrulama protokolü ve model eğitim sözleşmesi](docs/v2/INDEPENDENT_VALIDATION_PROTOCOL.md).
- [x] Çevrimdışı: Attack Lab → defter adaptörü, saldırgan tarafı günlüğü, canlı gecikme saati (DETECT-02A.1).
- [ ] Kullanıcı onayı: [DETECT-02B kartı](docs/v2/DETECT_02B_ACCEPTANCE_CARD.md) O1–O4 ve sayısal kabul alt sınırları.
- [ ] Kullanıcı kararı: disk yer açma adayları.

## DETECT-01B · 21 Aralık 2026

- [x] [2018 kayıt envanteri, bütünlük ve etiket kökeni](docs/v2/DATASET_PROVENANCE_REPORT.md). Sınırlı salt okunur `.deflate` okuyucusu.
- [x] [Etiket güvenilirliği ve kapı kararı](docs/v2/DATASET_LABEL_VALIDATION.md): NOT_MET.
- [x] [V1 ve gölge 2018 değerlendirmesi, yedi politika](docs/v2/DETECTION_POLICY_EVALUATION.md). Arayüzde kaynağı doğrulanmamış flood adayı ve kanıt yetersizliği.
- [x] [Canlı özellik sözleşmesi](docs/v2/LIVE_FEATURE_CONTRACT.md) ve [AI-01 planı](docs/v2/AI_01_TRAINING_PLAN.md).
- [ ] Kullanıcı onayı: bağımsız ikinci DDoS yakalaması veya izole lab etiketli üretimi (AI-01 §8 A/B).
- [ ] Kullanıcı kararı: V1 motorunda flood sınıf adı ve AI-01 sayısal kabul alt sınırları.

## DETECT-01A · 21 Aralık 2026

- [x] [13 sınıf kapsam matrisi](docs/v2/DETECTION_COVERAGE_MATRIX.md) ve [DoS/DDoS kayıt incelemesi](docs/v2/DOS_DDOS_VALIDATION_REPORT.md). Eşikler sabit.
- [x] Gölge inceleme, ön kayıtlı metrik kapılı [benchmark](docs/v2/DETECTION_BENCHMARK_RESULTS.md) ve [ML hazırlığı](docs/v2/ML_RESEARCH_READINESS.md).
- [x] [DETECT-01B](docs/v2/DETECT_01B_REPORT.md): yerel 2018 DDoS kayıtlarında kural kapısı.
- [x] Kullanıcı kararı: UDP port eşlemesi, yön çekimserliği, SYN sayımı, sınıf adı, eksik pencere, ICMP ısınması, düşük hızlı DoS kapsamı. [DETECT-01B](docs/v2/DETECTION_POLICY_EVALUATION.md)
- [ ] Ayrı onayla izole lab kabul koşusu (≥30 epizot, ≥2 oturum, sınıf başına).

## LIVE-02 · 21 Aralık 2026

- [x] [Grafik zamanını, ölçüm durumlarını ve Windows adayını doğrula](docs/v2/LIVE_02_REPORT.md).
- [x] [13 sınıflı DETECT-01 planını hazırla](docs/v2/DETECT_01_TEST_PLAN.md).
- [x] Etiketli DoS/DDoS kesitlerinde yön ve SYN tekrarları için kayıt bazlı inceleme yap. Eşikleri sabit tut. [DETECT-01A](docs/v2/DOS_DDOS_VALIDATION_REPORT.md)

## LIVE-01R2 · Fiziksel gözlem · 21 Aralık 2026

- [x] [İki yönlü yerel trafik, HTTP/SSE, performans, gizlilik ve kapanış kanıtlarını kaydet](docs/v2/LIVE_01R2_CAPTURE_REPORT.md).
- [x] Komuta Merkezi grafik saatini ve çekirdek/arayüz kaybı ölçüm olanaklarını incele.

## LIVE-01R2 · 21 Aralık 2026

- [x] [Private, yönetici, fiziksel adaptör hazırlığı, boşta SSE ve kapanış](docs/v2/LIVE_01R2_REPORT.md).
- [x] Ağ beyanları, kayıt planı, ürün izinleri ve son manuel onay sonrasında tek fiziksel gözlem ve kontrollü durdurma.

## LIVE-01R · 21 Aralık 2026

- [x] [Yükseltilmiş ön kontrolü kaydet](docs/v2/LIVE_01R_REPORT.md). Paket, Npcap ve kaynak bütçesi geçti.
- [ ] Aynı yetkili Wi-Fi için özel ağ koşulunu doğrula. LIVE-01 kabul kartı ve son manuel onay sonrasında tek gözlem ve kapanış doğrulamasını tamamla.

## LIVE-01 · 21 Aralık 2026

- [x] INTEG-02 paketini ve salt okunur ön koşulları doğrula, [yönetici yetkisi engelini kaydet](docs/v2/LIVE_01_REPORT.md).
- [ ] Yetkili Windows yönetici bağlamı, ayrı profil, tek bağdaştırıcı, görünür durdurma kontrolü ve kullanıcının son manuel onayı.
- [ ] En fazla 60 saniyelik tek gözlemde veri hattı, gizlilik, süreklilik ve kapanış kanıtları. [DETECT-01](docs/v2/DETECT_01_READINESS.md) beklemede.

## INTEG-02 · 21 Aralık 2026

- [x] Dokuz API bulgusunu ayrı incele, Redis kapsamını geçici ortamda doğrula ve [sonuçları kaydet](docs/v2/API_TEST_RECOVERY_REPORT.md).
- [x] Ölçüm yokluğu açıklamasını düzelt, [ayrı Windows adayını doğrula](docs/v2/DEPLOYMENT_VALIDATION_REPORT.md) ve [LIVE-01 kabul kartını hazırla](docs/v2/LIVE_01_ACCEPTANCE_CARD.md).
- [ ] Korumayı değiştirmeden desteklenen ortamda tam şifreli geri yüklemeyi ve hedef bütünlüğünü doğrula.
- [ ] İkinci fiziksel Windows cihazı ve kullanıcı görsel değerlendirmesi.
- [ ] Açık kullanıcı onayı sonrasında LIVE-01. PAR-009A politikaları, ML aktivasyonu ve üretim ayrı kararlardır.

## INTEG-01 · 21 Aralık 2026

- [x] Kontrollü merge, canlı kalite ve oturum, V3, model durumu, kaynak ve rol kontrolleri
- [x] [Test raporu](docs/v2/INTEGRATION_TEST_REPORT.md), görsel matris *(görsel yerel arşivde)* ve taşınabilir paket
- [x] İzole Redis ve geri yükleme koşullarında 7 API başarısızlığı ve 2 kapanış hatasını yeniden incele (INTEG-02, geri yükleme engeli sürüyor)
- [ ] Kullanıcı görsel değerlendirmesi ve temiz ikinci Windows cihazında doğrulama
- [ ] Fiziksel ağ izni, PAR-009A politika kararı, ayrı ML ve üretim kabulü

## V2-01b — Command Center düzeltmeleri (V2-01B ile uygulandı)
- [ ] Kullanıcı görsel incelemesi (VISUAL_STATUS: REVIEW_REQUIRED) — `docs/v2/screenshots/v2-01b/`
- [ ] E2E beklentileri doğrulanınca girişten sonraki varsayılan sayfayı `/command-center` yap (`lib/safe-redirect.ts` `DEFAULT_AFTER_LOGIN`; auth.spec 45/202/390 güncellenmeli) — Docker gerekli
- [ ] Command Center için Playwright spec (boş, kısıtlı, Windows canlı profili, DEMO profili)
- [x] `/detections` sayfasına `severity` ve `since` URL parametreleri
- [x] Navigasyonu 9 bölüme sadeleştir, faz rozetlerini kaldır, boş bölümleri gizle
- [x] Kompakt durum şeridi, ağaç topoloji, ayrık boş durumlar, güvenli başlatma CTA'sı
- [x] Yalıtılmış DEMO / TEST FIXTURE profili (`scripts/v2_fixture_proxy.mjs`)
- [ ] Docker açıkken tüm E2E (`auth.spec.ts` yönetici navigasyon adımı yeni gruba göre güncellendi)

## V2-01c — Modül sayfalarını yeni sisteme taşı
- [ ] Kullanıcı görsel incelemesi (VISUAL_STATUS: REVIEW_REQUIRED) — `docs/v2/screenshots/v2-01c/`
- [x] Tehditler (`/detections`) ve dedektör kataloğu `cc-*` sistemine taşındı
- [x] Olaylar (`/incidents`) ve olay detayı `cc-*` sistemine taşındı
- [x] Sade filtreler, derin bağlantı eşitlemesi, kompakt mobil kartlar
- [x] DEMO metinleri, ölçülmeyen paket kaybı, analiz türü etiketleri
- [x] Fixture araçları yalnız kendi geçici profiliyle çalışır; yazmalar engelli
- [x] `soc.css` sabit renkleri token'lara taşındı (avatar ve `.lns` bloğunda birkaç sabit kaldı)
- [ ] Docker açıkken `e2e/detections.spec.ts` ve `e2e/incidents.spec.ts` (güncel ekranlarla henüz koşulmadı)
- [ ] Windows API: `detections_catalog` yapılandırmasını yalnız yöneticiye döndür (ana API ile aynı sözleşme; bugün yalnız `mode` metni dönüyor)
- [ ] Inter yazı tipini lisans/boyut kontrolüyle kendi barındır (V2-08 ile birleşebilir)

## V2-02 — Topoloji, veri kalitesi, sözleşme dürüstlüğü
- [ ] Windows `soc_api.py` sessiz boş yanıtları → `not_supported_in_profile` (API_CONTRACTS.md §2.1)
- [ ] Canlı anlık görüntüye `session.captureLoss` (§2.3)
- [ ] Ana API `/api/v1/topology` (§2.2) + Topoloji modülü
- [ ] Bildirim uç noktası + okundu durumu (§2.4)
- [ ] `server.py` tablo tabanlı yönlendirici (davranış değişmeden)
- [ ] Windows `deploy/professional-live` testleri için CI işi

## V2-03 … V2-08
Bkz. `docs/v2/MASTER_ROADMAP.md` ve `docs/v2/SYSTEM_ARCHITECTURE.md` §3.

## Yerel doğrulama görevleri (bulut/otomasyon ile yapılamaz)
- [ ] L-01 Windows + Npcap: yetkilendirilmiş ağda canlı oturumla Command Center dolu durum görsel doğrulaması (1440×900, 1920×1080, 1280×800, mobil)
- [ ] L-02 Docker Desktop açıkken `pnpm --filter web e2e` ve ana API `uv run pytest`
- [ ] L-03 Npcap ile gölge çıkarım gecikmesi ölçümü (V2-04)
- [ ] L-04 Laboratuvar arka plan trafiğinde 24 saatlik yanlış alarm ölçümü (V2-04)
- [ ] L-05 NVDA/Narrator ile Command Center ekran okuyucu kontrolü
