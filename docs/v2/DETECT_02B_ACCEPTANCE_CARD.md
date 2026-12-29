# DETECT-02B Kabul Kartı · İzole Doğrulama Laboratuvarı

22 Aralık 2026, DETECT-03A motor düzeltmesi ve yeni aday ile güncellendi.

**Bu kart kendi başına izin vermez.** Aşağıdaki her karar ve onay kullanıcı tarafından ayrı ayrı işaretlenir. Önceki onaylar bu koşu için geçerli değildir: LIVE-01R2, Paket A/B/C, DETECT-02A.2 ürün kodu ve O3 seçenek B tercihi.

**Durum:**

- Kullanıcı 22 Aralık'ta O3 için **seçenek B**'yi (%95 aralık sınırı) seçti.
- Kullanıcı 22 Aralık'ta K1–K5 kararlarını ve Ü1–Ü2 ürün değişikliklerini koşullarıyla kabul etti. İkisi de uygulandı (§4, §5).
- **Ön kayıt mühürlendi** (O3-M): `final-1`, `48df6556…38c71f02`, 2026-12-22T08:54:12Z, kaynak commit `c13c4a3`. Kurallar taslak 4 ile aynı ([rapor](LAB_PREREGISTRATION_SEAL_REPORT.md)).
- Faz 0 yeni kodla yeniden koşuldu ve geçti. Yeni Windows adayı `Agnobet-DETECT-02A3-Windows.zip` (§5).
- Faz 1 izinleri verildi ve kullanıldı. **Faz 1 sonucu PASS** ([yeniden test](LAB_PHASE1_RETEST_REPORT.md)). İlk koşu KISMİ idi ([rapor](LAB_PHASE1_NORMAL_TRAFFIC_REPORT.md)); açık kalan ölçüt 1.4 yeniden testte kapandı.
- **P14 kodda düzeltildi** ([PHASE1-FIX](LAB_PHASE1_FIX_REPORT.md)) ve gerçek normal trafik koşusuyla doğrulandı.
- **Geçerli sürüm `final-2`**: `dec47a54…f60df4a9`, 2026-12-22T09:09:45Z, kaynak commit `338626f`. Aynı kurallar, artı 180 sabit birim ve sabit sıra ([rapor](LAB_PREREGISTRATION_V2_REPORT.md)). `final-1` tarihsel kanıttır.
- Faz 2 izinlerinin **hiçbiri verilmedi**. DETECT-02B başlamadı. Eksikler: mühürlü sıranın yürütülme yolu ve Faz 2 izinleri ([denetim](LAB_A2_LATENCY_REPORT.md)).

İnceleme belgeleri:

- [PREREGISTRATION_SEAL_REVIEW.md](PREREGISTRATION_SEAL_REVIEW.md)
- [LAB_NORMAL_TRAFFIC_ACCEPTANCE_PLAN.md](LAB_NORMAL_TRAFFIC_ACCEPTANCE_PLAN.md)
- [LAB_PREREGISTRATION_DRAFT.md](LAB_PREREGISTRATION_DRAFT.md)

## 1. Kapsam

- Yalnız mevcut izole loopback laboratuvarı (`127.77.0.0/24`, Npcap loopback). Fiziksel ağ yok. Harici hedef yok.
- Mevcut Attack Lab üreteçleri. Yeni saldırı aracı ya da trafik üreteci yok.
- Sonuçlar yalnız `lab_live`. Asla `live` sayılmaz.
- Model aktivasyonu, otomatik müdahale ve eşik değişikliği yok.
- İddia "bu üreteçler, bu lab, bu makine" ile sınırlıdır. Tekrarlar tekrarlanabilirliği ölçer, genellemeyi ölçmez.

## 2. Ön koşullar

| # | Koşul | Durum (22 Aralık) |
|---|---|---|
| P1 | Lab yalıtımı | ✓ Faz 1'in sekiz koşusunda geçti. Faz 2'de her koşuda yeniden denetlenir. |
| P2 | ≥ 6 GiB kararlı boş RAM | ✓ İlk koşuda en düşük 6,66 GiB, yeniden testte 7,00 GiB. Faz 2 öncesinde yeniden ölçülmeli (O4). |
| P3 | ≥ 10 GiB boş disk | ✓ 21,9 GiB. Koşunun ihtiyacı < 10 MiB, çünkü ham pcap yazılmıyor. |
| P4 | Docker kaynakları | Yalnız O5 için; ölçülmedi |
| P5 | Ön kayıt mühürlü | ✓ `final-2`, `dec47a54…`. Kural ya da değerlendirme kodu değişirse mühür bozulur ve sonuç `NOT_EVALUABLE` olur. |
| P6 | Bağımsız referans günlüğü | ✓ Etiket sızıntısına karşı yeterli. Sunucu hatası ya da ele geçirilmesine karşı yeterli değil; Faz 1 zincir başları commit'li kanıtta. |
| P7 | Windows, Npcap ve Firewall değişmez | Kural |
| P8 | Koşu başına değişmez arşiv | ✓ |
| P9 | Gecikme damgaları | ✓ Sunucu damgası `perf_counter` (Ü2), görünme damgasında sekme görünürlüğü (Ü2). Çözünürlük doğruluk değildir: belirsizlik aynı makinede yine ± ~20 ms. Geçersiz izler K5'e göre ayrılır. |
| P10 | Yakalama hatası | ✓ Kök neden ve düzeltme. Faz 1'de sekiz gerçek yakalamanın hiçbirinde hata yok. |
| P11 | Meşru yük negatif kontrolleri | ✓ Çevrimdışı. Lab'da yalnız `normal`. |
| P12 | Faz 0 çevrimdışı kabul | ✓ 22 Aralık'ta Ü1–Ü2 sonrası yeniden geçti |
| P13 | Faz 1 normal trafik duman testi | ✓ **PASS** · R1–R8 karşılandı |
| P14 | Ön kayıt özetinin koşu kayıtlarına yazılması | ✓ Gerçek koşuda üç referans ve üç arşiv kaydı taslak 4'e bağlı, `sealed = false`. Güncel aday `final-2` özetini sunuyor (HTTP ile doğrulandı); kayıtlara yazılması Faz 2'nin ilk koşusunda denetlenir. |
| P15 | Yetki ayrımı (A1) | ✓ Web sunucusu, sürücü ve tarayıcı orta düzeyde ölçüldü. Yalnız API ve yakalama yetkili |
| P16 | İşlem ortasında durdurma (A2) | ✓ **OBSERVED** · Gerçek `normal` koşusunda bir web isteği sırasında; sonra başlayan işlem yok. DNS ve dosya parçası için yalnız çevrimdışı |
| P17 | Örneklem uzatma kuralı ve koşu sırası (A3, A4) | ✓ `final-2`: 180 sabit, ek koşu yok, tam sıra mühürlü |
| P18 | Gecikme izi toplama | **Çevrimdışı ✓** · Paketli uygulamada sentetik alarmla uçtan uca geçti, gerçek alarmla görülmedi. Sonuç `latency_check` `usable: true` olmadan raporlanmaz ([rapor](LATENCY_VALIDATION_REPORT.md)). Birleşen alarmlar ölçülemez: benzetimde 84 saldırı koşusunun 28–38'i ölçülebilir |
| P19 | Mühürlü sıranın yürütülme yolu | ✗ Yok; kullanıcı kararı |
| P20 | Gecikme damgalarını içeren Windows adayı | ✓ LATENCY-RC1, `95043308…b5a8b62` ([rapor](WINDOWS_UPDATED_CANDIDATE_REPORT.md)) |
| P21 | Motor düzeltmesinden sonra (DETECT-03A) normal trafik kabulü | ✓ PASS, DETECT-03A `9fd93653…0e81a6`; 2 tamamlanan, 1 iptal ([rapor](DETECT_03A_ACCEPTANCE_REPORT.md), [manifest](DETECT_03A_ENGINE_MANIFEST.json), [etki](DETECT_02B_SEAL_IMPACT_REPORT.md)). İşlem ortasında durdurma bu paketle gözlenmedi |
| P22 | Ölçülecek paket UI-02A olursa normal trafik kabulü | ✓ PASS, UI-02A `84dbf553…2328c27c`; 2 tamamlanan, 1 iptal ([rapor](UI_02A_ACCEPTANCE_REPORT.md)). `live_ids.py` `9ff185a6…`, kararlar DETECT-03A ile aynı |

## 3. Kesinleşen karar kuralı (seçenek B; mühürlü)

Bütün değerler yuvarlanmamış; birim bir koşudur. Her sınıf ve her ölçüt birlikte geçmeli.

| Ölçüt | Kural |
|---|---|
| Recall | Wilson %95 alt sınırı ≥ 0,90. Çekimser ve yanlış sınıf kaçırmadır. |
| Precision | Wilson %95 alt sınırı ≥ 0,90. Payda, mekanizmanın o sınıf dediği bütün adaylar. |
| F1 | 2·P_alt·R_alt/(P_alt + R_alt) ≥ 0,90 |
| Yanlış alarm | Wilson %95 üst sınırı ≤ 0,05 |
| Grup | Grup = süreç oturumu (K1). Her grup her sınıfın ve negatiflerin ≥ (2/3)/g payını taşır, dört nokta hedefini tek başına karşılar. Grup sayısı ≥ 6 (K2). |
| Bağımlılık | ICC = 0,02 ile Kish etkin örneklemde recall alt sınırı ≥ 0,90 ve yanlış alarm üst sınırı ≤ 0,05 (K2). 0; 0,01; 0,02; 0,05; 0,10 için duyarlılık her zaman raporlanır. |
| `dos` senaryoları | `syn_flood` ve `udp_flood` her biri: sınıf birimlerinin ≥ 1/3'ü ve recall nokta değeri ≥ 0,90; ayrıca birleşik `dos` sınıfı bütün kurallara tabi (K3) |
| Negatif kapsamı | Çekimserler paydada kalır; değerlendirilebilir kapsamın Wilson %95 alt sınırı ≥ 0,90 (K4) |
| Gecikme | Medyanın %95 aralığının üst ucu ≤ 15 sn, yalnız K5'e göre geçerli `lab_live` izleri |
| Kapı | `METRIC_GATE` aynen; bütünlük %100 |

**Gereken birim** (hatasız; 1 hata olunca):

- pozitif, sınıf başına: 35 (1 hatayla 53),
- negatif: 73 (1 alarmla 110),
- dengeli iki grupta: 36 ve 74.

Lab'da iki saldırı sınıfı var: `dos` (`syn_flood` + `udp_flood`) ve `ddos`.

## 4. Kararlar (kabul edildi, 22 Aralık; mühürlü)

- [x] **K1. Oturum grubu = süreç oturumu.** Önceden ilan edilmiş, uygulamanın yeniden başlatılmasıyla ayrılan operatör oturumu. Sunucu her süreç başlangıcında `processSession` (`proc/<16 hex>`) üretir; referans ve arşiv kayıtlarına yazar; okuyucu grubu bundan kurar. İki kaydın oturumu uyuşmazsa birim reddedilir. **Sınırlılık:** yeniden başlatma kayıtlarda doğrulanabilen bir sınırdır; grupların istatistiksel bağımsızlığını kendiliğinden kanıtlamaz. Aynı makine, aynı üreteç ve aynı ağ yığını gruplar arasında ortaktır.
- [x] **K2. Altı oturumlu tasarım; ICC = 0,02 planlama varsayımı.** 0,02 ölçülmüş bir sonuç değildir: ICC hatasız sonuçlardan tahmin edilemez. Bu değerde düzeltilmiş sınırlar hükme girer. 0; 0,01; 0,02; 0,05; 0,10 duyarlılık tablosu her raporda korunur.

  | Grup | `dos` / `ddos` / negatif | Koşu (hatasız) | Süre (45–60 sn/koşu) |
  |---|---|---|---|
  | 6 | 42 / 42 / 96 | 180 | 2,3–3,0 sa (6 × ~30 dk) |

  `dos` 21 `syn_flood` + 21 `udp_flood` olarak planlanır. 180 koşu sabittir, ek koşu yapılmaz (A3). Tek hata bile hedefi düşürür. İki grupla ρ = 0,05 karşılanamaz.
- [x] **K3. `dos` hem birleşik hem senaryo bazında.** Birleşik `dos` bütün kurallara tabidir. Her senaryo ayrıca raporlanır ve recall nokta hedefini tek başına karşılar; sınıf birimlerinin en az 1/3'ünü taşır. Precision senaryo bazında tanımlı değildir, çünkü dedektörün iddiası sınıf düzeyindedir (`dos`); yalnız sınıf için raporlanır.
- [x] **K4. Negatif kontrolde çekimserlik.** Çekimser kararlar örneklemden çıkarılmaz, paydada kalır. Ayrıca raporlanır: sayı, değerlendirilebilir kapsam (karar verilen / toplam) ve çekimseri alarm sayan muhafazakâr oran. **Kapsam koşulu hükme girer:** kapsamın Wilson %95 alt sınırı ≥ 0,90. 96 negatifte en çok 3 çekimser.
- [x] **K5. Gecikme izinin geçerliliği.** Bir iz ancak şu koşulların hepsinde sayılır:
  - tarayıcı ve sunucu aynı makinede,
  - sekme görünür,
  - sekme, alarm kaydedildiğinden beri kesintisiz görünür (`visibleSinceUtc ≤ persisted.utc`),
  - saat adımı yok,
  - UTC ve monotonik süreler arasındaki fark ≤ 50 ms.

  Koşulları kaydedilmemiş ya da sağlamayan izler atılmaz; gerekçesiyle "ölçülmedi" sayılır.

## 5. Ürün değişiklikleri (uygulandı, 22 Aralık)

Trafik üretmez. V1 alarm politikaları, eşikleri ve fiziksel canlı izleme değişmedi. Eski kayıtlar ve eski istemciler geçerli kalır (alanlar isteğe bağlı).

- [x] **Ü1.** `lab_timing.PROCESS_SESSION` ve `process_session()`. Referans kaydına `processSession` yazılıyor; `clock.domain` artık gerçek saat alanı (`sensor-proc/…`), `clock.source = perf_counter`. Arşiv kaydı ve sonuç da `processSession` taşıyor. Okuyucu ve adaptör grubu bundan kuruyor; alanı olmayan eski kayıtlar batch grubuna düşer.
- [x] **Ü2.** Sunucu damgaları ve üreteç başlangıç/bitiş okumaları `time.perf_counter` (QueryPerformanceCounter, ~0,1 µs adım). Üreteç döngülerinin hız ve süre sınırları `time.monotonic` ile kaldı. Damgalar `clockSource` taşıyor. Tarayıcı görünme damgası `visibility.state` ve `visibility.visibleSinceUtc` taşıyor; satırda `data-visible-state` ve `data-visible-since-utc`. **Çözünürlük doğruluk değildir:** zamanlayıcı, 3 sn yoklama ve UTC hizalaması ölçümü sınırlar; belirsizlik aynı makinede ± ~20 ms olarak kalır.
- [ ] **Ü3 (isteğe bağlı, karar verilmedi).** Referans yazıcısının ayrı süreçte çalışması.

**Windows adayı:** `%USERPROFILE%\Documents\AgNobet-kits\DETECT-02A3\delivery\Agnobet-DETECT-02A3-Windows.zip` (özetler ve duman testi: [DETECT_02A_3_IMPLEMENTATION_REPORT.md](DETECT_02A_3_IMPLEMENTATION_REPORT.md)). Kurulmadı, yayımlanmadı. Faz 1 bu adayla yapıldı. Faz 1 yeniden testi `Agnobet-PHASE1-FIX-Windows.zip` (`04ecaad4…`) ile yapıldı. **Güncel aday:** `AgNobet-kits\SEAL-V2\delivery\Agnobet-SEAL-V2-Windows.zip` (`57d5f593…`).

## 6. Lab koşusu izinleri (Faz 1 ve mühür verildi)

**Faz 1, yalnız normal trafik** ([plan](LAB_NORMAL_TRAFFIC_ACCEPTANCE_PLAN.md)):

- [x] **O1-N.** DETECT-02A3 adayıyla, izole loopback lab'da yalnız `normal` senaryosunun 2 oturumda (arada uygulama yeniden başlatılarak) 3'er koşu çalışması. Bu, `normal` koşuları için Npcap loopback yakalamasını da başlatır. Yaklaşık 10 dk; saldırı senaryosu yok, fiziksel arayüz yok, Docker yok.
- [x] **O2-N.** Faz 1 için ayrı bir profil klasörü (`AgNobet-kits\DETECT-02A3\phase1-profile`) kullanılması; referans günlüğü ve arşivin oraya yazılması. Mevcut ProfessionalLive profiline dokunulmaz. Silme yok.
- [x] **O7-N.** Faz 1 boyunca aynı hesapla başka yerden giriş yapılmaz; alarm sekmesi aynı makinede ve görünür kalır.
- [x] **O4 (Faz 1).** Boş RAM 6 GiB'ın altındaysa (son ölçüm 5,3 GB) uygulamaları sen kapatırsın. Ajan süreç sonlandırmaz.

Bu dört izin 22 Aralık koşusunda kullanıldı; yeni bir koşu için geçerli değil.

**Faz 1 yeniden testi** ([plan](LAB_PHASE1_RETEST_PLAN.md)):

- [x] **T1.** PHASE1-FIX adayıyla en çok 3 `normal` koşusu ve loopback yakalaması.
- [x] **T2.** Yeni `PHASE1-FIX\retest-profile` klasörüne kayıt yazılması.
- [x] **T3.** Başka giriş yapılmaması; gerekirse RAM'i kullanıcının açması.

Bu üç izin kullanıldı; yeni bir koşu için geçerli değil.

**Mühür:**

- [x] **O3-M.** Taslak 4'ün mühürlenmesi. Yeni özet hesaplandı ve testle sabitlendi; durum `final`. Mühürden sonra değişiklik yeni sürüm gerektirir.

**Durdurma doğrulaması** ([kapsam](LAB_PREREGISTRATION_V2_REPORT.md)):

- [x] **A2-N.** SEAL-V2 adayı ve yeni `stop-profile` ile yalnız `normal`; en çok 6 kısa koşu ve loopback yakalaması.

Bu izin kullanıldı (3 koşu); yeni bir koşu için geçerli değil.

**Faz 2, istatistik koşusu:**

- [ ] **O1.** 6 oturumda (her biri yeniden başlatmayla ayrılmış) `syn_flood`, `udp_flood`, `ddos` ve `normal` senaryoları; sabit 180 koşu, mühürlü sırayla. Her senaryo en çok 60 sn.
- [ ] **O2.** Faz 2 kayıtlarının yazılması. Arşiv ≤ 256 MiB, silme yok.
- [ ] **O4.** Gerekiyorsa RAM için uygulamaları sen kapatırsın. Ajan süreç sonlandırmaz.
- [ ] **O7.** Koşu boyunca aynı hesapla başka yerden giriş yapılmaz. Arayüz sekmesi aynı makinede ve görünür kalır.

**İsteğe bağlı:**

- [ ] **O5.** Docker güvenlik laboratuvarı.
- [ ] **O6.** Gerçek proxy sayaçları.
- [ ] **O8.** Lab içi meşru yük üreteci tasarımı.

**Ayrı politika kararı (DETECT-02B kapsamı dışında):** V1 `outbound_volume`, büyük meşru yedek yüklemesini işaretliyor.

## 7. Sıra

1. ~~K1–K5 kararları, Ü1 ve Ü2.~~ Tamam.
2. ~~Faz 0'ın yeniden koşulması.~~ Tamam.
3. ~~Faz 1 koşusu.~~ PASS (yeniden testle).
4. ~~P14 düzeltmesi ve yeni aday.~~ Tamam, gerçek koşuyla doğrulandı.
5. ~~O3-M ile mühür; mühürlü özetin ürüne işlenmesi ve yeni aday.~~ Tamam.
6. ~~A1, A3, A4 ve `final-2`.~~ Tamam. ~~A2.~~ OBSERVED.
7. Yürütme yolu (P19). ~~Yeni paketle normal trafik kabulü (P21).~~ PASS.
8. O1, O2, O4 ve O7 ile Faz 2.

Faz 1 geçti ve ön kayıt mühürlü. P19 kapanmadan Faz 2 yapılmamalı.

## 8. Kabul ölçütleri (Faz 2)

1. Defter, referans günlüğü ve arşiv bütünlüğü %100. Zincir başları her oturumdan sonra commit'lenmiş kanıtta.
2. Metrik kapısı sınıf başına `MET`.
3. Hükmü `study.assess_study()` verir: §3'teki kural, K1–K5 ve A3–A4, `final-2` özetine göre.
4. Başarısız ve iptal edilen koşular arşivde ve raporda.
5. Gecikme yalnız geçerli `lab_live` izlerinden, belirsizliğiyle; ölçülen ve ölçülmeyen koşu sayısı birlikte verilir.
6. Bütün sonuçlar `lab_live`.

Kabul edilse bile bu bir **laboratuvar doğrulamasıdır**: canlı saldırı doğrulaması, ML aktivasyonu ya da üretim onayı değildir. `USER_VISUAL_ACCEPTED` ve `PRODUCTION_READY` yalnız kullanıcı kararıdır.
