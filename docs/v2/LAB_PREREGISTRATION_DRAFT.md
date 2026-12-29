# Laboratuvar Ön Kayıt Taslağı

> Taslak 4, 22 Aralık 2026'da `final-1` olarak mühürlendi: [mühür raporu](LAB_PREREGISTRATION_SEAL_REPORT.md). Bu belge taslakların geçmişidir.

22 Aralık 2026 · Durum **`draft_k1_k5_accepted_unsealed`**. Kullanıcı O3 için seçenek B'yi seçti ve K1–K5 kararlarını kabul etti. Mühür ayrı izindir (O3-M); bkz. [DETECT-02B kartı](DETECT_02B_ACCEPTANCE_CARD.md).

- Şema `agnobet-lab-preregistration-v1`. Kod `research/validation/preregistration.py`.
- **Taslak 4 (22 Aralık), geçerli: `35ed8e48d2da6d0b7737f5385515153b257bb5c0414a89b06264aa06e76c7de9`.**
  - Kanıt `docs/evidence/detect-02a-3/preregistration-draft-4.json`.
  - K1 grup = süreç oturumu; K2 6 grup ve ICC = 0,02 (planlama varsayımı, ölçüm değil), duyarlılık korunur; K3 `dos` birleşik ve senaryo bazında; K4 negatif çekimserler paydada, kapsam alt sınırı ≥ 0,90; K5 gecikme izi geçerlilik koşulları. Plan: hatasız 180 koşu.
  - Ayrıntı: [PREREGISTRATION_SEAL_REVIEW.md](PREREGISTRATION_SEAL_REVIEW.md) §8.
- Taslak 3 (22 Aralık): `9d97df3add392089746a662fd70abf7c11a88719a545aa2c1f38005b412340cf`.
  - Kanıt `docs/evidence/detect-02a-3/preregistration-draft-3.json`.
  - Ayrıntı: [PREREGISTRATION_SEAL_REVIEW.md](PREREGISTRATION_SEAL_REVIEW.md).
  - Değişiklikler: kararlar yuvarlanmamış değerlerle; grup kuralı yanlış alarmı da kapsar; grup payı (2/3)/g; bağımlılık duyarlılığı raporlanır.
- Taslak 2 (21 Aralık): `21e160b5ebca0440c22b374bd23364eaf7cd7c54ccf12e74d5aa5cacab50e10d`. Kanıt `docs/evidence/detect-02a-2/preregistration-draft-2.json`.
- Taslak 1 (DETECT-02A.1): `ef77375fa03bc60dcc37339eb9baefe884a6d19037520cd08356b78def4b0be6`. Kanıt `docs/evidence/detect-02a-1/preregistration-draft.json`.
- **Hedefler dört taslakta da aynı.** Değişiklikler hiçbir lab sonucu yokken yapıldı ve kuralı yalnız sıkılaştırdı.
- Özet bir testle sabitlendi. Sonuçlar görüldükten sonra yapılan her değişiklik incelemede görünür. Sonuçlara bakarak eşik değiştirilmez.

## 1. Önerilen proje hedefleri

| Hedef | Değer |
|---|---|
| Sınıf başına recall | ≥ %90 |
| Sınıf başına precision | ≥ %90 |
| Sınıf başına F1 | ≥ 0,90 |
| Negatif kontrol epizotlarında yanlış alarm oranı | ≤ %5 |
| Medyan uçtan uca tespit gecikmesi | ≤ 15 sn (yalnız `lab_live` izleri) |
| Sınıf başına birim | ≥ 30 pozitif ve ≥ 30 negatif kontrol |
| Bağımsız oturum grubu | ≥ 2 |
| Kanıt bütünlüğü | %100 (defter ve referans günlüğü zinciri) |

Hedefler değişmemiş metrik kapısının **arkasındadır**. Kapının koşulları:

- etiket kaynağı `independent`,
- ≥ 30 pozitif ve ≥ 30 negatif birim,
- ≥ 2 grup.

Kapı geçilmezse ya da bütünlük bozuksa sonuç `NOT_EVALUABLE` olur. Nokta tahmini bile üretilmez.

## 2. Önceden sabitlenen sayma kuralları

- **Birim** bir senaryo koşusudur (epizot). Paket ya da pencere birim değildir. Paket, akış ve olay düzeyleri karıştırılmaz.
- **Recall(c)** = gözlenen sınıfı c olan adaylar / c etiketli birimler.
  - Çekimser kararlar ve başka sınıf verilen adaylar **kaçırma sayılır**.
  - Değerlendirmeden çıkarılmazlar; çekimser sayısı ayrıca raporlanır.
- **Precision(c)** = doğru c adayları / mekanizmanın c dediği bütün adaylar. Negatif kontrol ve diğer sınıf birimlerindeki c adayları da paydaya girer.
- **Yanlış alarm oranı** = negatif kontrol birimlerindeki adaylar / negatif kontrol birimleri. Negatif kontrollerdeki çekimserler ayrıca raporlanır. Çekimserleri alarm sayan muhafazakâr oran da yanında verilir.
- "Sınıf başına 30 negatif" için, bütün sınıflarla aynı negatif kontrol kümesi kullanılır. Bu kümede en az 30 birim bulunur.
- Bütün oranlar %95 Wilson aralığıyla raporlanır.
- **Önerilen karar kuralı:** `point_estimate_with_reported_ci`. Hedef nokta tahminiyle değerlendirilir, aralık her zaman yanında yazılır. Aralık sınırının da hedefi sağlaması gerekip gerekmediği O3'te kullanıcı tarafından seçilir.

## 3. İstatistiksel yeterlilik (hesaplandı)

| Asgari örneklemde (n = 30) | Sonuç |
|---|---|
| 30/30 doğru → recall aralığı | [0,887 ; 1,000]. Alt sınır %90'ın **altında**. |
| 29/30 doğru → recall aralığı | [0,833 ; 0,994] |
| Nokta hedefiyle izin verilen kaçırma | en çok 3 (27/30 = %90) |
| 0/30 yanlış alarm → aralık | [0,000 ; 0,114]. Üst sınır %5'in **üstünde**. |
| Nokta hedefiyle izin verilen yanlış alarm | en çok 1 (1/30 = %3,3) |
| Medyan gecikme aralığı | 10. ve 21. sıralı değerler |

Hedefin aralık sınırıyla gösterilebilmesi için gereken birim sayısı:

- recall ≥ %90 için **35** birim (sıfır kaçırmayla),
- yanlış alarm ≤ %5 için **73** negatif kontrol (sıfır alarmla).

Sonuç: 30 birimlik asgari örneklem, hedeflerin **nokta tahminini** değerlendirebilir. Ama %95 güvenle **kanıtlayamaz**.

Diğer sınırlamalar:

- Bir oturum grubundaki birimler birbirinden bağımsız değildir.
- İki grup, gruplar arası değişkenliği tahmin etmeye yetmez.
- Loopback lab fiziksel bir ağ değildir.
- Saldırı çeşitleri yalnız Attack Lab senaryolarıyla sınırlıdır.

## 4. Veri kökeni

| Kaynak | Durum |
|---|---|
| Mevcut kayıt `attack-lab.json`, 15 Aralık 2026 | SHA `29e059b9…a813b`. 9 koşudan 8'i `lab_capture_not_running` hatası. 1 normal koşu `schedule_context` etiketiyle. `NOT_EVALUABLE`. |
| Sentetik fixture | Etiket `constructed`. Kapıyı açamaz. |
| `ATTACK_LAB_RESULTS_2026-12-14.md` (8/8) | Yalnız özet tablodur; bağımsız etiket ya da koşu başına ham kayıt içermez. Değerlendirmeye girmez. |

## 5. Karar kuralı: O3 seçenek B, %95 aralık sınırı

Kullanıcı 22 Aralık'ta seçti. Taslak 3'teki kesin biçimi ve açık kararlar (K1–K5): [PREREGISTRATION_SEAL_REVIEW.md](PREREGISTRATION_SEAL_REVIEW.md) §4. Bu bölüm taslak 2 metnidir.

| Ölçüt | Kural |
|---|---|
| Recall(c) | Wilson %95 **alt** sınırı ≥ %90 |
| Precision(c) | Wilson %95 **alt** sınırı ≥ %90 |
| F1(c) | F1 için kesin aralık yok. İki alt sınırdan muhafazakâr değer: F1_alt = 2·P_alt·R_alt / (P_alt + R_alt) ≥ 0,90 |
| Yanlış alarm oranı | Wilson %95 **üst** sınırı ≤ %5 |
| Medyan uçtan uca gecikme | Dağılımdan bağımsız %95 medyan aralığının üst ucu ≤ 15 sn |
| Oturum içi bağımlılık | Her oturum grubu birimlerin en az üçte birini taşır. **Her grup tek başına** nokta hedeflerini (recall, precision, F1) karşılar. Bir grup diğerini taşıyamaz. |
| Birim ve grup sayısı | Metrik kapısı aynen: bağımsız etiket, ≥ 30 + 30 birim, ≥ 2 grup |

### 5.1 Örneklem yeterliliği

**35 pozitif ve 73 negatif birim, yalnız kusursuz sonuç varsayımında asgari değerdir.** Her hata gereken sayıyı artırır:

| Hata sayısı | Recall alt sınırı ≥ %90 için gereken birim | Yanlış alarm üst sınırı ≤ %5 için gereken negatif birim |
|---|---|---|
| 0 | 35 | 73 |
| 1 | 53 | 110 |
| 2 | 69 | 142 |
| 3 | 84 | 172 (taslak 3'te yuvarlanmamış değerle 173) |

- Precision için de aynı tablo geçerlidir: paydası mekanizmanın o sınıf dediği adaylardır.
- F1 muhafazakâr kuralı, hem precision hem recall alt sınırı ≥ %90 olduğunda karşılanır. Dolayısıyla F1 kendi başına ek birim gerektirmez.
- Medyan aralığı en az 6 iz ister. n = 30'da 10. ve 21. sıralı değerler kullanılır.

### 5.2 Oturum içi bağımlılık

Wilson aralığı birimlerin bağımsız olduğunu varsayar. Bir oturum grubundaki koşular aynı makineyi, saati ve yükü paylaşır. Bu nedenle aralık olduğundan dar görünebilir. Taslak 2 bunu tam düzeltemez; üç önlem alır:

1. Grup başına nokta hedefi: kötü bir grup, iyi bir grubun arkasına saklanamaz.
2. Grup başına en az üçte bir pay: bir grup sonuca hâkim olamaz.
3. Sınırlama olarak raporlanır: iki grup, gruplar arası değişkenliği tahmin etmeye yetmez.

Etkin örneklem büyüklüğünü düzeltmek için grup içi korelasyon tahmini gerekir. Bunun için en az 5–10 bağımsız grup gerekir ve ayrı bir karar konusudur.

### 5.3 Karşılaştırma

Eski kural (`point_estimate_with_reported_ci`) karşılaştırma için kodda duruyor. 37/40 doğru recall örneği nokta kuralını geçer (%92,5), aralık kuralını geçmez (alt sınır yaklaşık 0,80). Bu örnek testle sabitlendi.
