# Ön Kayıt Mühür Öncesi İnceleme (DETECT-02A.3)

22 Aralık 2026 · Dal `integration/v2`

Kullanıcı O3 için seçenek B'yi (%95 güven aralığı sınırı) seçti. Ön kayıt mühürlenmeden önce istenen altı kontrol bu belgede. Hepsi çevrimdışı yapıldı.

Yapılmayanlar: trafik üretimi, yakalama, Docker, model eğitimi. Hedefler değişmedi ve gevşetilmedi. Elde değerlendirilebilir hiçbir lab sonucu yok, bu yüzden hiçbir değişiklik bir sonuca bakılarak yapılmadı.

- Ön kayıt bu incelemede: **taslak 3**, özet `9d97df3add392089746a662fd70abf7c11a88719a545aa2c1f38005b412340cf`, durum `draft_rule_b_selected_unsealed`.
- Kararlardan sonra: **taslak 4**, özet `35ed8e48d2da6d0b7737f5385515153b257bb5c0414a89b06264aa06e76c7de9`, durum `draft_k1_k5_accepted_unsealed` (§8).
- Kanıtlar:
  - `docs/evidence/detect-02a-3/preregistration-draft-3.json` (iki koşu aynı),
  - `docs/evidence/detect-02a-3/clock-and-budget-measurements.json`.
- Kod: `research/validation/preregistration.py`. Testler `research/validation/tests/test_detect02a_2.py` içinde.

## 1. Taslak 2'den taslak 3'e değişenler

Değişikliklerin hiçbiri hedefleri gevşetmiyor. Hepsi kuralı aynı ya da daha sıkı bırakıyor.

| Değişiklik | Neden |
|---|---|
| Kararlar yuvarlanmamış değerlerle verilir. Yuvarlama yalnız raporda. | Taslak 2, 4 basamağa yuvarlanmış sınırla karar veriyordu. 3 alarm / 172 birimde gerçek üst sınır 0,050019 (hedefin üstünde), ama yuvarlanınca 0,05 olup hedefi geçiyordu. Doğru değer 173 birim. |
| Grup kuralı yanlış alarmı da kapsar. | Taslak 2'de her grup yalnız recall, precision ve F1 için tek başına hedefi karşılıyordu. Artık her grubun negatif kontrollerinde de yanlış alarm oranı ≤ %5 olmalı. Her grup negatiflerin de payını taşımalı. |
| Grup payı genelleştirildi: her grup ≥ (2/3)/g. | 2 grupta 1/3 (değişmedi). 3 grupta 2/9, 4 grupta 1/6. |
| Bağımlılık duyarlılığı eklendi. | §3. Raporlanır; varsayılan ICC kararı (K2) verilene kadar hükme girmez. |

## 2. Örneklem yeterliliği (grup koşuluyla)

### 2.1 Hata sayısına göre toplam

Gereken toplam birim sayısı (Wilson, yuvarlanmamış):

| Hata | Pozitif, sınıf başına (recall alt sınırı ≥ 0,90) | Negatif (yanlış alarm üst sınırı ≤ 0,05) |
|---|---|---|
| 0 | 35 | 73 |
| 1 | 53 | 110 |
| 2 | 69 | 142 |
| 3 | 84 | **173** (taslak 2'de 172) |

**35 pozitif ve 73 negatif, yalnız kusursuz sonuç varsayımında asgaridir.**

### 2.2 Grup koşulunun etkisi

Grup koşulu iki grupta toplam ihtiyacı **artırmaz**. En kötü durumda bütün hatalar tek gruba düşer; o grup yine de nokta hedefini karşılar. Örnekler:

- 3 kaçırma, 42 birimlik grupta %7,1 eder.
- 3 alarm, 87 birimlik grupta %3,4 eder.

4 grupta ise etkiler: 3 kaçırma tek gruba düşerse en az 30 birimlik grup gerekir, toplam 84 yerine 120.

Dengeli iki grupta gruplar eşit bölündüğü için toplam bir yukarı yuvarlanır:

- pozitifler sınıf başına 36 (18 + 18),
- negatifler 74 (37 + 37).

### 2.3 Sınıflar ve koşu sayısı (düzeltme)

Adaptörde `syn_flood` ve `udp_flood` ikisi de `dos` sınıfına sayılıyor. Lab'da iki saldırı sınıfı var: `dos` ve `ddos`. Dünkü kartta yazılan "3 senaryo × 35 = 178 koşu" fazla sayımdı.

Doğru hesap, 2 grup ve hatasız durum için:

| Sınıf | Senaryo | Koşu |
|---|---|---|
| `dos` | 18 `syn_flood` + 18 `udp_flood` | 36 |
| `ddos` | 36 `ddos` | 36 |
| Negatif | 74 `normal` | 74 |
| **Toplam** | | **146 koşu, yaklaşık 1,8–2,4 saat** |

`dos` sınıfı iki farklı mekanizmayı birleştiriyor. Biri 18'den az örnekle ve farklı dedektörle çalışıyor. Bu yüzden her senaryonun nokta hedeflerini ayrıca karşılaması önerilir (K3). Bu kural hatasız durumda koşu sayısını değiştirmez.

## 3. Oturum içi bağımlılık ve tekrarlar

**Sorun:** Wilson aralığı birimlerin bağımsız olduğunu varsayar. Aynı oturumdaki koşular aynı makineyi, saati, yükü ve dedektör durumunu paylaşır. Aralarındaki korelasyon (ICC, ρ) aralığı olduğundan dar gösterir.

Etkin örneklem: n_etkin = n / (1 + (m − 1)·ρ). Burada m, ağırlıklı grup büyüklüğüdür (Kish).

Hatasız sonuçta hedefe ulaşmak için gereken dengeli toplam (pozitif sınıf başına / negatif); "—" erişilemez demek:

| Grup | ρ = 0 | ρ = 0,01 | ρ = 0,02 | ρ = 0,05 | ρ = 0,10 |
|---|---|---|---|---|---|
| 2 | 36 / 74 | 42 / 114 | 54 / 266 | 266 / — | — / — |
| 3 | 36 / 75 | 42 / 96 | 45 / 141 | 81 / — | — / — |
| 4 | 36 / 76 | 40 / 92 | 44 / 116 | 60 / 796 | 252 / — |
| 6 | 36 / 78 | 42 / 84 | 42 / 96 | 48 / 180 | 78 / — |
| 8 | 40 / 80 | 40 / 80 | 40 / 88 | 48 / 128 | 56 / 752 |

**Sonuçlar:**

1. **İki grup orta düzey bağımlılığı karşılayamaz.** g grupla etkin örneklem hiçbir zaman g/ρ'yu geçemez. ρ = 0,05'te iki grup en çok 40 etkin birim verir; 73 negatife hiçbir koşu sayısıyla ulaşılamaz.
2. Bağımlılığa karşı etkili çare daha fazla koşu değil, **daha fazla bağımsız oturum grubudur**. Örneğin ρ = 0,02'de:
   - 6 grup: 42 + 42 pozitif + 96 negatif = 180 koşu,
   - 2 grup: 54 + 54 + 266 = 374 koşu.
3. **ICC bu verilerden tahmin edilemez.** Hatasız sonuçta varyans sıfırdır. ρ ancak önceden varsayılabilir. Bu yüzden bir kullanıcı kararıdır (K2).
4. **Tekrarların anlamı:** Aynı üretecin tekrar koşuları büyük ölçüde aynı paket desenini üretir. Bu yüzden n, tekrarlanabilirliği ölçer; genellemeyi ölçmez. Grup sayısı artırılsa bile iddia "bu üreteçler, bu lab, bu makine" ile sınırlıdır. Rapor bunu açıkça yazar. Saldırı çeşitliliği yoktur.

### 3.1 Grup tanımı (mühürden önce karar gerekir, K1)

Bugünkü kodda oturum grubu, referans kaydındaki `runGroup` alanıdır. Bu alan her `start()` çağrısında yeniden açılır (`attack-lab/<tarih>/<rastgele>`). Bir `start()` en çok 9 koşu alır. Bu yüzden 146 koşu en az 17 gruba bölünür. Bu küçük grupların iki sorunu var:

- **Bağımsız değiller.** Aynı uygulama sürecinde arka arkaya koşarlar. Gruplar arası bağımsızlık varsayımı abartılı olur.
- **Grup kuralı aşırı sıkılaşır.** 2–4 birimlik bir grupta tek hata, o grubun nokta hedefini düşürür. Bu, her batch'te sıfır hata anlamına gelir.

İki seçenek:

| | (a) Grup = batch | (b) Grup = operatör oturumu (öneri) |
|---|---|---|
| Tanım | Her `start()` | Uygulamanın yeniden başlatılmasıyla ayrılan, önceden ilan edilmiş lab oturumu; birden çok batch içerir |
| Kod | Değişiklik yok | Küçük ürün değişikliği: arşiv ve referans kaydına süreç oturum kimliği (`lab_timing.CLOCK_DOMAIN`) yazılır, adaptör grubu buna göre kurar. Ayrı onay gerekir (K6 ile birlikte). |
| Bağımsızlık | Abartılı | Gerçekçi (yeniden başlatma, ayrı saat alanı) |
| Grup kuralı | Batch başına pratikte sıfır hata | Tasarlandığı gibi |
| Grup sayısı | ≥ 17 | Kullanıcı seçer: en az 2. Bağımlılığa karşı 4–6 önerilir (§3 tablosu). |

Ek bir gözlem: referans kaydının `clock.domain` alanı bugün `attack-lab/<batch>` yazıyor. Oysa monotonik okumalar sunucu sürecinin saatinden gelir. (b) seçeneği bu alanı da düzeltir; yapılacak değişiklik, gerçek saat alanını yazmaktır.

## 4. Kesinleşen karar kuralları (seçenek B)

Her mekanizma ve her sınıf için hepsi birlikte sağlanır. Bütün değerler yuvarlanmamış; birim bir koşudur.

| Ölçüt | Tanım | Kural |
|---|---|---|
| Recall(c) | c olarak doğru sınıflanan / c etiketli birim. Çekimser ve yanlış sınıf kaçırmadır. | Wilson %95 alt sınırı ≥ 0,90 |
| Precision(c) | Doğru c adayı / mekanizmanın c dediği bütün adaylar (negatif ve diğer sınıflardakiler dahil) | Wilson %95 alt sınırı ≥ 0,90. Aday yoksa karşılanmaz. |
| F1(c) | Kesin aralık yok | Muhafazakâr alt değer 2·P_alt·R_alt/(P_alt + R_alt) ≥ 0,90 |
| Yanlış alarm oranı | Negatif kontroldeki aday / negatif kontrol | Wilson %95 üst sınırı ≤ 0,05. Çekimserler ayrıca ve muhafazakâr oranla raporlanır, hükme girmez. |
| Gruplar | Her grup | Her sınıfın ve negatiflerin ≥ (2/3)/g payını taşır; recall, precision, F1 ve yanlış alarm nokta hedeflerini tek başına karşılar |
| Medyan uçtan uca gecikme | Yalnız `lab_live` izleri | Dağılımdan bağımsız %95 medyan aralığının üst ucu ≤ 15 sn |
| Kapı ve bütünlük | `METRIC_GATE` aynen | Bağımsız etiket, ≥ 30 + 30, ≥ 2 grup, bütünlük %100. Geçilmezse `NOT_EVALUABLE`. |

**Çoklu karşılaştırma:** Hüküm "her ölçüt ve her sınıf geçer" biçimindedir (kesişim–birleşim testi). Bu yüzden ayrıca düzeltme gerekmez; birleşik hata payı %5'i aşmaz.

**Açık kalan kural kararları:** K1 (grup tanımı), K2 (ICC), K3 (senaryo başına nokta hedefi), K4 (çekimser negatiflerin hükme girmesi).

## 5. Referans günlüğünün sunucuyla aynı süreçte çalışması

**Ne korunuyor:**

- **Etiket sızıntısı yok.** Etiket yalnız senaryo adından gelir.
- Kayıt sensör çıktısı okunmadan önce mühürlenir; bu sıra testle sabit.
- Kayıtta dedektör, kural, sinyal ya da pencere alanı bulunamaz; yazıcı reddeder.
- Dedektör çıktısı etiketi değiştiremez.
- **Sonradan düzenleme görünür.** Kayıtlar hash zinciriyle bağlı. Tek bir satır değişirse zincir kırılır; okuyucu da yazıcı da reddeder.

**Ne korunmuyor:**

| Tehdit | Aynı süreçteki etki | Önlem |
|---|---|---|
| Sunucuda hata ya da ele geçirilme | Aynı süreç hem referansı hem sonucu yazabilir. Zincir imzasız; bütün zinciri tutarlı biçimde yeniden yazan bir yazıcı yakalanmaz. | Zincir başlarını sunucu dışında sabitlemek: her oturumdan sonra `archiveHead` ve `referenceHead` değerlerini commit'lenen bir kanıt dosyasına yazmak. Okuyucu bu değerleri artık veriyor. |
| Ortak saat | Referans başlangıcı ile dedektör kararı aynı işletim sistemi saatini okur. Gecikme için bu istenen bir özellik. Etiket zamanlamasında saat sapması iki tarafı birlikte kaydırır. | Monotonik okumalar ayrı alanlarda; farklı alanlar birbirinden çıkarılmaz. |
| Ortak çökme | Sunucu çökerse ikisi birlikte durur. | Yarım koşu `aborted` ya da `failed_precheck` olarak kalır ve atılmaz. |
| Ortak kaynak baskısı | Yük altında referans yazımı gecikebilir. | Referans zamanı üretecin kendi başlangıç ve bitiş okumasıdır, yazım anı değildir. |

**Değerlendirme:**

- Aynı süreç, bu lab'ın amacı için **yeterli**: dedektörün etiketten bağımsız ölçülmesi ve kazara sızıntının dışlanması.
- Kötü niyetli ya da hatalı bir sunucuya karşı **yeterli değil**. Bu sınırlama raporda yazılır.
- Zincir başlarının dışarıda sabitlenmesi düşük maliyetli bir iyileştirmedir. Kabul planının parçası (Faz 1 ve 2).
- Gerçek süreç ayrımı (üreteci ayrı süreçte çalıştırmak) ürün kodu değişikliğidir. Ayrı onay ister (K6).

## 6. Sunucu–tarayıcı ölçüm belirsizliği

Ölçümler: `docs/evidence/detect-02a-3/clock-and-budget-measurements.json`.

| Saat | Kaynak | Ölçülen adım |
|---|---|---|
| Sunucu UTC (`time.time`) | GetSystemTimeAsFileTime, ayarlanabilir | 1 ms |
| Sunucu monotonik (`time.monotonic`) | GetTickCount64 | **15,6 ms** (ölçülen 16 ms) |
| Sunucu `perf_counter` | QueryPerformanceCounter | 0,1 µs (kullanılmıyor) |
| Tarayıcı `Date.now` | Uygulama içi Chromium 156 | 1 ms |
| Tarayıcı `performance.now` | Aynı; çapraz köken yalıtımı yok | 0,1 ms |

Uçtan uca gecikme, referans başlangıcından (sunucu UTC) arayüzde görünmeye (tarayıcı UTC) kadar ölçülür. Belirsizlik kaynakları:

| Kaynak | Büyüklük | Not |
|---|---|---|
| İki UTC okumasının çözünürlüğü | ± 2 ms | Ölçüldü |
| Sunucu ile tarayıcı saat farkı | Aynı makinede tek işletim sistemi saati: ≈ 0. **Başka cihazda bilinmiyor**. | Ölçüm yalnız aynı makinede geçerli. Başka cihazda sonuç geçersiz sayılır. |
| Koşu sırasında NTP saat düzeltmesi | Bilinmiyor; ani adım olabilir | Her damgada UTC ve monotonik birlikte var. Oturum başı ve sonundaki UTC–monotonik farkı karşılaştırılarak saptanır. 50 ms'den büyük fark ölçümü geçersiz kılar (K5). |
| React çizimi ile ekrana boyama arası | 0 ile ~1 kare (16,7 ms) arası; ölçüm kısa tarafta | Görünme damgası çizim anında alınır, boyama anında değil. Ölçülmedi. |
| Sunucu monotonik çözünürlüğü | ± 16 ms (karar → kayıt aralığı) | Saniye ölçeğindeki hedef için önemsiz. `perf_counter`'a geçiş önerilir (K7). |
| **Gizli sekme kısıtlaması** | **Sınırsız** | Chromium, arka plandaki sekmede zamanlayıcıları en az 1 sn'ye, 5 dakikadan sonra zincirli zamanlayıcıları dakikada bire indirir. 3 sn'lik yoklama bundan etkilenir. Ölçülmedi. Damga şu an sekmenin görünür olup olmadığını kaydetmiyor (K7). |

**Belirsizlik değil, gerçek gecikme olanlar:**

- 10 sn pencere kapanışı (0–10 sn),
- 3 sn REST yoklaması (0–3 sn).

Bunlar ölçülen gecikmenin parçasıdır ve hedefe dahildir.

**Sonuç:** Aynı makinede, sekme görünürken ve saat adımı yokken toplam ölçüm belirsizliği yaklaşık **± 20 ms**. Bu 15 sn hedefinin yanında küçüktür. Bu üç koşulun biri bozulursa belirsizlik sınırsızdır ve iz atılır. `measure()` bu yüzden eşitleme beyanı olmadan `presentation` aşamasını `utc_not_synchronised` döndürür. Beyan ancak koşu anında, bu koşullar doğrulanınca yapılır.

## 7. Disk ve RAM bütçesi (22 Aralık, yeniden ölçüldü)

| Kaynak | Ölçülen | Gerek | Durum |
|---|---|---|---|
| Boş RAM (6 örnek, 5 sn arayla) | 5,28–5,36 GB (toplam 15,25 GB) | ≥ 6 GiB (P2) | ✗ Yaklaşık 1 GB eksik. O4 gerekir. |
| Boş commit | 12,15 GB | Uygulamanın kendi eşiği 2 GiB + 96 MiB | ✓ |
| `C:` boş | 24,68 GB | ≥ 10 GiB (P3, arşiv kapısı) | ✓ |
| `%LOCALAPPDATA%\AgNobet` | 45,7 GB | Bilgi | Önceki aşamalardan; silinmedi |
| `ProfessionalLive` profili | 0,71 MB | Bilgi | |
| Koşunun disk ihtiyacı | 146 koşu × en çok 64 KiB arşiv ≈ 9,1 MiB üst sınır; referans günlüğü < 1 MiB; ham pcap yazılmaz | ≤ 256 MiB arşiv sınırı | ✓ İhmal edilebilir |

En büyük bellek kullanıcıları Claude masaüstü süreçleri (yaklaşık 1 GB), Defender ve Explorer. Ajan hiçbir süreci sonlandırmadı.

## 8. Kararların uygulanması (taslak 4, 22 Aralık)

Kullanıcı K1–K5 kararlarını ve Ü1–Ü2 ürün değişikliklerini koşullarıyla kabul etti. Hedefler, `METRIC_GATE`, V1 alarm politikaları ve eşikleri değişmedi. Hiçbir lab sonucu yokken uygulandı; her değişiklik kuralı sıkılaştırır ya da yalnız raporlamaya ekler.

| Karar | Ön kayıttaki karşılığı | Dikkat |
|---|---|---|
| K1 | `GROUP_DEFINITION = process_session_separated_by_application_restart`; okuyucu grubu `processSession` alanından kurar | Yeniden başlatma doğrulanabilir bir sınırdır, bağımsızlığın kanıtı değildir (sınırlılık listesine eklendi). |
| K2 | `PLANNED_SESSION_GROUPS = 6`, `DEPENDENCE_ICC = 0.02`, `DEPENDENCE_ICC_BASIS = planning_assumption_not_measured`; hükümde `plannedSessionGroups` ve `dependenceAdjusted` (recall ve yanlış alarm) | 0,02 ölçüm değildir. 0–0,10 duyarlılık tablosu her çıktıda korunur. Hatasız plan 42 / 42 / 96 = 180 koşu. |
| K3 | `SUBCLASS_SCENARIOS["dos"] = (syn_flood, udp_flood)`, `SUBCLASS_SHARE_MIN = 1/3`; çıktıda `byScenario`, hükümde `eachScenario` | Precision senaryo bazında tanımlı değil (iddia sınıf düzeyinde); birleşik `dos` bütün kurallara tabi. |
| K4 | Çekimserler paydada; `evaluableUnits`, `evaluableCoverage`, `evaluableCoverageCi95`, `conservativeRateAbstainAsAlarm`; hükümde `coverageConditionMet` (`NEGATIVE_COVERAGE_MIN = 0.90`, Wilson alt sınırı) | 96 negatifte en çok 3 çekimser kapsam koşulunu geçer (93/96 alt sınır 0,912; 91/96 0,884). |
| K5 | `LATENCY_VALIDITY`; `latency_trace_reasons()` ve izlerde `conditions` alanı. Geçersiz iz gerekçesiyle "ölçülmedi" sayılır | Koşulu kaydedilmemiş iz de geçersizdir. Çözünürlük doğruluk değildir (§6). |

Ürün tarafı:

- **Ü1:** `lab_timing.PROCESS_SESSION`; referans kaydında `processSession`, `clock.domain = lab_timing.CLOCK_DOMAIN`, `clock.source`; arşivde `processSession`. Okuyucu alanları isteğe bağlı kabul eder; eski kayıtlar batch grubuna düşer. Arşiv ile referansın oturumu uyuşmazsa birim `process_session_mismatch` ile reddedilir.
- **Ü2:** sunucu damgaları ve üreteç başlangıç/bitiş okumaları `perf_counter`; damgada `clockSource`. Tarayıcı görünme damgasında `visibility.state` ve `visibility.visibleSinceUtc`. §6'daki belirsizlik bütçesi değişmez: çözünürlük 16 ms → 0,1 µs oldu, ama ± ~20 ms'lik aynı makine belirsizliği zamanlayıcı ve hizalamadan gelir.

Kanıt: `docs/evidence/detect-02a-3/preregistration-draft-4.json` (iki üretim aynı; SHA-256 `3b3a1574…a238509e7`).
