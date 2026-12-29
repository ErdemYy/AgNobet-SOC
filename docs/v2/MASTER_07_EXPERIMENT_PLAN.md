# MASTER-07 deney planı (ön kayıt)

**Kimlik:** `m07-deviation-1` · **Görev:** `own_behaviour_deviation` · **Kullanım:** geliştirme
**Makine tanımı:** `docs/evidence/master-07/deviation-plan.json`. `train` komutu, bu tanım commit
edilmemişse ya da kodun ürettiği tanımdan farklıysa çalışmayı reddeder.

## Soru

Bir bilgisayarın 10 saniyelik trafik penceresi, **aynı bilgisayarın** geçmişteki olağan düzeyinden ne
kadar sapıyor? Isolation Forest bunu medyan ve mutlak sapmaya dayanan basit yöntemden daha iyi mi
ayırıyor?

Bu soru saldırı tespiti değildir. Puan; saldırı olasılığı, kötü niyet veya tehdit anlamına gelmez.

## Plan yazılırken bilinenler

- CICIDS2017 Çarşamba ve Cuma kayıtları V1 çalışmalarında kullanıldı. **Görülmüş geliştirme
  verisidir**, bağımsız doğrulama sayılamaz.
- Bu kayıtlardan v2 penceresi hiç çıkarılmadı. Pencere sayıları, değerleri ve hiçbir model çıktısı
  bilinmiyordu.
- AI-01A'daki Isolation Forest başka bir soruyu (tarama) yanıtlayamamıştı; ayarı buraya taşınmadı.

## Veri ve gruplar

| | |
|---|---|
| Kaynak | CICIDS2017, Canadian Institute for Cybersecurity (Sharafaldin, Lashkari, Ghorbani, ICISSP 2018) |
| Grup | Cihaz. Her cihazın **kendi modeli** olur; cihazlar ve ağlar birleştirilmez |
| Görünüm | Yalnız cihazın kendi IPv4 paketleri; canlı yakalama süzgecinin verdiğiyle aynı. İlk 128 bayt |
| Cihazlar | Kayıttaki 11 iç cihaz, çıktıda A–K harfleriyle. Yayıncı takviminde saldırı hedefi olan iki sunucu (web sunucusu, Heartbleed hedefi) dışarıda |
| Eğitim | Çarşamba, cihazın pencerelerinin ilk %70'i |
| Kalibrasyon | Çarşamba, kalan son bölüm; arada en az 600 sn boşluk |
| Değerlendirme | Cuma, bütünüyle ayrı gün |

- 600 sn, girdilerin en uzun geçmişidir. Geçmişi sınırsız olan `contact_interval_cv_min` bu yüzden girdi
  değildir.
- Medyan, ölçek, ağaçlar yalnız eğitim bölümünden öğrenilir. Eşik yalnız kalibrasyondan gelir.
- Örtüşen pencere yoktur; aynı günün pencereleri rastgele bölünmez.

**En az veri:** eğitim 720 yargılanabilir pencere (2 saat; her ağaç 256 örnek alır, örnekler en az 2,8
kat fazladan seçilsin), kalibrasyon 300 (yüzde birlik nokta en az 3 pencereye dayansın), değerlendirme
360 (1 saat). Koşulu sağlamayan cihaz `INSUFFICIENT_DATA` olur ve sonuçtan sessizce çıkarılmaz.

## Yöntemler

| Yöntem | Ayar |
|---|---|
| `robust` (basit referans) | Öğrenilen medyan ve 1,4826 × MAD; en büyük üç uzaklığın ortalaması; en az 10 girdi |
| `isolation_forest` | 100 ağaç, ağaç başına 256 örnek, bütün girdiler; tohum 20261224, tekrar 20261225 ve 20261226 |

Ayar araması yok. Puan yönü: yüksek = daha sıra dışı. Eşik: kalibrasyon pencerelerinin en çok %1'inin
aştığı puan. Bu, yeni veride %1 işaretleme zorlamaz; yeni veride oran serbesttir ve ölçülen şeydir.
Puan kalibre olasılık değildir.

## Ölçümler

Her cihaz için ayrı: pencere sayısı, yargılanan ve çekimser pencere (nedenleriyle), gözlem kapsamı,
işaretlenen pencere oranı, ayrı olay/saat (60 sn'den kısa aralar birleşir), olay başına pencere, süre.

**Ayırt etme:** Etiketli gerçek sapma yok. Yapısı gereği bilinen tek farkı kullanıyoruz: cihaz A'nın
modeli, A'nın Cuma pencereleri ile **diğer cihazların** Cuma pencerelerini ayırabiliyor mu? Cihaz başına
ROC-AUC, birim cihaz. Bu bir "davranış başka" ölçüsüdür, saldırı başarısı değildir.

**Takvim bağlamı (yalnız keşif):** Yayıncı Cuma 10:02–11:02'de (yerel saat, UTC−3) beş cihazda bot
etkinliği bildiriyor. Bu aralıkta ve dışında işaretlenen oran yan yana verilir. Takvim etiketi zayıftır;
precision, recall, F1 yazılmaz (`null`).

## Karar kuralları (sonuç görülmeden)

| | Koşul |
|---|---|
| K1 Veri | En az 6 cihaz en az veri koşulunu sağlar |
| K2 Yük | Cuma işaretlenen oranın cihaz ortancası ≤ %2, en kötü cihaz ≤ %5, olay/saat ortancası ≤ 2 |
| K3 Kararlılık | Üç tohumda Cuma puanlarının Spearman uyumu her cihazda ≥ 0,90 |
| K4 Ek değer | ROC-AUC, basit yöntemi cihazların en az üçte ikisinde geçer **ve** ortanca fark ≥ 0,02 |

- K1–K4 birlikte: `RESEARCH_CANDIDATE`. K4 yoksa: `NO_ADDED_VALUE`, basit yöntem yeter. K2 yoksa:
  `REJECTED_LOAD`. K3 yoksa: `REJECTED_UNSTABLE`. K1 yoksa: `INSUFFICIENT_DATA`.
- Basit yöntem de K1 ve K2 ile değerlendirilir.
- **En iyi sonuç bile gölge yetkisi vermez.** Model CICIDS2017 cihazlarının modelidir; kullanıcının
  bilgisayarı için kendi normal kaydı, bağımsız doğrulama ve kullanıcı onayı gerekir.

## Doğruluk koşulları

Saf Python puanı ile scikit-learn puanı aynı girdilerde en çok `1e-9` farklı olabilir; aşılırsa model
yazılmaz. Dosya, yeni bir süreçte yeniden yüklenip aynı puanı vermelidir.
