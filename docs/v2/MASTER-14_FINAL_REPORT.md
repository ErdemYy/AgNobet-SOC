# MASTER-14 · Nihai rapor

27 Aralık 2026 · Dal `master-14/bc-shadow` (yerel) · Paket `2.0.0-rc.11` (yerel aday, yayımlanmadı) · Kanıtlar: `docs/evidence/master-14/`

## Altı kısa cevap

| Soru | Cevap |
|---|---|
| Kişisel model üçüncü gün sınamasını geçti mi? | **Evet.** Bir kez sınandı, dört sınırın dördünü de tuttu. Kararı `RESEARCH_CANDIDATE`: araştırma adayı, onaylı model değil |
| Hangi model en başarılı oldu? | **Kabul edilen model yok.** Kendi günlerinizde kişisel Isolation Forest, bağımsız kayıtta LightGBM öne çıktı (F1 0,74–0,75). Ama LightGBM o kayıttaki 22 saldırının yalnız 1–2'sini gördü |
| Bağımsız veride hangi sonuçları elde ettik? | İki kayıt birer kez ölçüldü. Birincide üç model de **kabul koşullarını geçemedi**. İkincide etiketli süre yetmedi, **karar verilemedi** |
| Modeller sekiz kurala ne kadar katkı sağladı? | Üçüncü günde kişisel model, kuralların kaçırdığı 16 yapay durumun **8'ini** gördü ve hiç yanlış işaret eklemedi. Kurallar da modelin kaçırdığı 11 durumu gördü. Bağımsız kayıtlarda ise hiçbir model, kuralların görmediği bir saldırıyı **görmedi** |
| Canlı gösterim için hangi engeller kaldı? | Kişisel model **açıklama koşulunda kaldı**: adı verilen üç ölçüm puandaki artışın %34,7'sini anlatıyor, sınır %40'tı. Bu yüzden gerçek ağdaki bir saatlik ölçüm de açılamıyor. 11 koşulun 9'u tamam. Onaylı model de yok |
| 6 Ocak'ta ne gösterebilirim? | [Son bölümde](#6-ocak-sunumu) adım adım yazıyor |

## 1. Üçüncü gün (MASTER-14A)

### Kaydın niteliği

| Denetim | Sonuç |
|---|---|
| Paket | 2.491.440 alındı, **0 kaçtı** |
| Süre | 5,04 saat; 1.813 dilimin 1.805'i kullanılabilir |
| Geçerli tam yarım saat | **10** (gereken en az 10) |
| Kuralların okuduğu dilimler | Saklanan özetle birebir aynı, okuma hatası 0 |

Kayıt sürerken aynı bilgisayarda geliştirme yapıldı (zaman çizelgesi). Paket kaybı olmadı; bu trafiğin günlük kullanımı ne kadar değiştirdiği ölçülmedi.

### Tek sınama

Model ve eşiği 26 Aralık'ta dondurulmuştu. Sınırlar o günden beri değişmedi.

| Ölçü | Sınır | Sonuç |
|---|---|---|
| İşaretlenen dilim | ≤ %2 | **%0** (1.803 puanın 0'ı) |
| Saatte yanlış olay | ≤ 2 | **0** |
| İşaretli temiz yarım saat | ≤ %10 | **0 / 10** |
| Kuralların sustuğu türde yakalama | ≥ %80 | **4 / 4** (`hide_and_seek` ve `mirai`, ilk yarım saat) |

**Bu ne demek değil?**

- On yarım saat az örnektir. Sıfır işaret görülse de gerçek oran istatistiksel olarak **%25,9'a kadar** çıkabilir (tek yönlü %95 üst sınır). Sınırın altında kaldığı kanıtlanmış değildir.
- Yakalama, trafiğinize sonradan bindirilen **yapay** karışımlarla ölçüldü. Gerçek saldırı hakkında bir şey söylemez.
- 1.803 puanın 105'i eşiğe %10'dan yakındı. Model sessiz kaldı, ama bol payla değil.

### Önceki iki günle karşılaştırma

| | 1. gün, 25 Aralık | 2. gün, 26 Aralık | 3. gün, 27 Aralık |
|---|---|---|---|
| Bu modelin eğitiminde | Evet | Evet | **Hayır** |
| Süre | 4,03 saat | 2,66 saat | 5,04 saat |
| Puan / işaret | 1.440 / 3 | 949 / 4 | 1.803 / **0** |
| En yüksek puan, eşik = 1 | 1,019 | 1,051 | 0,964 |
| Ortanca puan, eşik = 1 | 0,818 | 0,802 | 0,821 |

İlk iki günün işaretleri başarısızlık sayılmaz: eşik, eğitim puanlarının küçük bir payı üstünde kalacak biçimde seçilir. Yeni günün ortanca puanı eskilerle aynı düzeydedir; davranış belirgin değişmemiş görünüyor.

MASTER-13'te yalnız 1. günle eğitilen model 2. günde 1/5 temiz yarım saat işaretleyip elenmişti. İki günle eğitmek bu sorunu üçüncü günde göstermedi. Bir gün, sorunun bittiğini kanıtlamaz.

## 2. Bağımsız veri (MASTER-14B)

### İki kayıt

| | Windows7AD-1 | Windows7full-1 |
|---|---|---|
| İndirilen | 1.581.328.775 bayt | 5.332.089.210 bayt |
| Boyut ve MD5 | Yayıncınınkiyle aynı | Yayıncınınkiyle aynı |
| Süre ve paket | 168 saat, 4.532.550 | 168 saat, 14.832.569 |
| 22 özelliği hesaplanan dilim | 39.787 / 39.790 | 51.324 / 51.334 |
| Bunların temiz / zararlı / bilinmeyen payı | 28.244 / 281 / 11.262 | 11.997 / 36.684 / 2.643 |
| Paket ve etiket saatleri arasındaki fark | 0 saniye | 0 saniye |
| Eğitimde görülmüş bir dilimin kopyası | 0 | 0 |

Plan, sınırlar ve kod her sınamadan önce kaydedildi, her kayda bir kez bakıldı.

**"Bağımsız veriyi eğitimde ve eşikte kullanma" kuralı**

- **LightGBM için tam uygulandı.** Model başka bilgisayarlarda eğitilmişti ve dondurulmuştu; bu kayıtlardan hiçbir şey öğrenmedi.
- **Isolation Forest ve autoencoder için uygulanamadı.** Bu iki yöntem tek bir bilgisayarın olağanını öğrenir. Bu yüzden her kaydın önceki **temiz** bölümünde yeniden eğitildiler, eşikleri de oradan geldi; sonraki bölümde sınandılar. Zararlı dilimler ve sınama bölümü eğitime girmedi. Yani onlar için sınanan şey hazır model değil, yöntemin kendisidir.

### Birinci kayıt: Windows7AD-1

Üç tohumun aralığı. LightGBM kaydın tamamında, ötekiler eğitimden sonraki bölümde ölçüldü; satırlar bu yüzden bire bir karşılaştırılamaz.

| Ölçü | LightGBM | Isolation Forest | Autoencoder |
|---|---|---|---|
| Precision | 0,93–0,94 | 1,00 | 0,00 veya ölçülemedi |
| Recall | 0,62–0,63 | 0,11–0,43 | 0,00 |
| F1 | 0,74–0,75 | 0,20–0,60 | 0,00 |
| PR-AUC | 0,83 | 0,87–0,90 | 0,48–0,80 |
| ROC-AUC | 0,97 | 0,93 | 0,95–0,97 |
| Yanlış işaretlenen temiz dilim | %0,10–0,13 | %0 | %0–0,01 |
| **Görülen saldırı** | **1–2 / 22** | **1 / 14** | **0 / 14** |
| Saatte yanlış uyarı | 0,10–0,12 | 0 | 0–0,11 |
| İlk işarete kadar geçen süre (ortanca) | 40–60 sn | 100–920 sn | Hiç görmedi |
| Karar | Ek katkı yok | Ek katkı yok | Tohumlar birbirini tutmadı |
| Tutmayan koşullar | K1, K6 | K1, K6 | K1, K3, K6, K7, A1 |

K1 en az altı bilgisayar, K3 tohumların uyumu, K6 kuralların görmediği bir saldırı türünü yakalamak, K7 ve A1 basit yöntemlerden iyi olmaktır.

**Dilim ölçüsü iyi, saldırı ölçüsü kötü. Neden?** Zararlı dilimlerin çoğu tek bir uzun saldırıya ait (yaklaşık 37 dakika). LightGBM onu görünce recall yükseliyor. Saldırıların ortancası ise yalnız **10 saniye**. Modeller son bir dakikanın ortalamasına baktığı için bu kısa olaylar büyük olasılıkla ortalamada kayboluyor.

### İkinci kayıt: Windows7full-1

**Karar verilemedi.** Zararlı trafik tek türdendi ve 102 saat neredeyse kesintisiz sürdü: DNS üzerinden komuta merkezine bağlanma denemeleri. Kaydın sınama bölümüne hiç zararlı dilim düşmedi.

| Ne görüldü? | Sonuç |
|---|---|
| Isolation Forest ve autoencoder | Yakalama **ölçülemedi**. 21,9 temiz saatte Isolation Forest 0, autoencoder 0–1 yanlış uyarı verdi |
| LightGBM, kaydın tamamı | Zararlı dilimlerin yalnız **%2'sini** işaretledi (precision 0,98, recall 0,02, F1 0,03–0,04) |
| LightGBM, yanlış işaret | Temiz dilimlerin %0,26–0,28'i, saatte 0,06–0,09 yanlış uyarı |
| Saldırı dönemi | 2 dönemin birini gördü. İki dönem oran hesaplamak için çok az |

PR-AUC burada 0,98 çıkıyor, ama dilimlerin yaklaşık %90'ı zararlı olduğu için şans düzeyi de o kadar yüksek. Bu sayı başarı olarak anlatılmamalı.

### Kurallarla karşılaştırma

Kural uyarısı bir puan değil, bir andır; arkasında bazen saatlerce süren bir kanıt aralığı olur. Bu yüzden iki ayrı sayım var:

| Windows7AD-1 | Sekiz kural | Rastgele kaydırılmış aynı uyarılar |
|---|---|---|
| Saldırı, uyarının **kanıt aralığına** düşüyor (planlanan sayım) | 21 / 22 | 8,3 / 22 |
| Kural saldırı sırasında veya sonraki bir dakikada **konuştu** | **2 / 22** | 0,7 / 22 |

- Planlanan sayım kurallar için cömerttir. Konuştukları ana bakınca kurallar da saldırıların çoğunu **o anda** söylemedi. 2 / 22, rastgeleden güvenle ayrılmıyor: rastgele kaydırmaların %12'si en az bu kadar iyi.
- İkinci sayım birinci kayıt görüldükten sonra yazıldı. Yalnız açıklamadır, hiçbir kararı değiştirmedi.
- Kurallar sınama bölümünde 14 saldırının 13'ünü planlanan sayımla gördü: precision 0,45, saatte 0,51 yanlış uyarı, ortanca gecikme 51 dakika.
- **İki sayımda da sonuç aynı: kuralların görmediği hiçbir saldırıyı bir model görmedi.** Modellerin eklediği yanlış uyarı saatte 0–0,12.
- İkinci kayıtta kurallar iki dönemi de gördü ve temiz bölümde hiç yanlış uyarı vermedi. Dönemler o kadar uzun ki bunu rastgele uyarılar da çoğu zaman başarırdı.

### Kaynak ve lisans

Bendl, Š., Valeros, V., Garcia, S. (2023), *CTU-SME-11* 1.0.0, Stratosphere Laboratory, CTU Prague; Zenodo, <https://doi.org/10.5281/zenodo.7958259>. Lisans: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Ham paketleri on saniyelik sayısal özetlere çevirdik; yazarlar bu kullanımı onaylamış sayılmaz. Veri Git'e veya pakete girmedi.

Ayrıntı: `independent-ctu-sme-11-win7ad-1-report.md` ve `independent-ctu-sme-11-win7full-1-report.md`.

## 3. Modeller ve sekiz kural

Üçüncü günün aynı paketleri ve aynı 40 yapay karışım. Yalnız kişisel modelin bu günde bir kararı vardır. Ötekiler başka bir ağda öğrendi, **karar verilmeden** yalnız karşılaştırma için bakıldı; sınırları ve eşikleri değişmedi.

| | İşaretli dilim | Saatte yanlış olay | İşaretli temiz yarım saat | Gördüğü karışım (40) |
|---|---|---|---|---|
| **Kişisel Isolation Forest** | %0 | 0 | 0 / 10 | 21 |
| LightGBM (ofis) | %0 | 0 | 0 / 10 | 32 |
| Autoencoder (ofis) | %1,9 | 1,39 | 2 / 10 | 33 |
| Isolation Forest (ofis) | %42,9 | 6,55 | **10 / 10** | Sayılmaz, temizi de işaretli |
| Medyan/sapma (ofis, referans) | %31,3 | 5,56 | 8 / 10 | Sayılmaz, çoğunun temizi de işaretli |
| *Sekiz kural* | – | 2 uyarı, saatte 0,4 | – | 24 |

| 40 karışım | İkisi de | Yalnız kurallar | **Yalnız model** | İkisi de görmedi |
|---|---:|---:|---:|---:|
| Kişisel Isolation Forest | 13 | 11 | **8** | 8 |
| LightGBM (ofis) | 22 | 2 | **10** | 6 |
| Autoencoder (ofis) | 24 | 0 | **9** | 7 |

Zararlı yazılım türüne göre, dört karışımdan kaçı görüldü (karışımın ilk yarım saati / altı saat sonrası):

| Tür | Kişisel model | Sekiz kural |
|---|---|---|
| `hide_and_seek` | 4 / 4 | **0** / 4 |
| `mirai` | 4 / 1 | **0** / 4 |
| `muhstik` | 4 / 4 | 4 / 4 |
| `hakai` | **0 / 0** | 4 / 4 |
| `torii` | **0 / 0** | **0 / 0** |

- Model en çok, kuralların henüz konuşmadığı ilk yarım saatte işe yarıyor.
- `torii` neredeyse hiç trafik üretmiyor. Kişisel model de kurallar da onu görmedi.
- **LightGBM bu günde daha çok karışım gördü ve hiç işaret vermedi.** Aynı model 1. ve 2. günde temiz yarım saatlerin 8'de 2–5'ini ve 5'te 1–5'ini işaretlemişti. Gün gün bu kadar değişen bir modele tek günle güvenilmez. Üstelik karışımların kaynağı, eğitiminde gördüğü veri kümesidir.

## 4. Canlı gölge analizi: 11 koşul (MASTER-14C)

Sınırlar üçüncü günün sonucu görülmeden yazılmıştı ([koşullar](MASTER_14C_AKADEMIK_GOLGE.md)) ve değişmedi. Karar sayılardan üretildi, elle yazılmadı; paketteki uygulama aynı listeyi gösteriyor ve gösterimi açmıyor.

| # | Koşul | Sonuç | Kanıt |
|---|---|---|---|
| 1 | Uyarılar model açıkken ve kapalıyken aynı | Tamam | 11 test; pakette izinsiz ve izinli çalışmada aynı 14 uyarı |
| 2 | Model uyarı, olay veya bildirim üretemez | Tamam | 2 test; kodun bu bölümlere erişimi yok |
| 3 | Üçüncü günün tek sınaması | Tamam | Bölüm 1 |
| 4 | Model dosyası doğru ve süresi geçerli | Tamam | Özet ve girdi sözleşmesi tutuyor; son gün 8 Ocak 2027 20.19 |
| 5 | Canlı puan, sonradan hesaplananla aynı | Tamam | 5 kayıt, 1.079 puan, farklı 0, kuyruk kaybı 0 |
| 6 | Açıklama, puanı yükselten ölçümleri doğru söylüyor | **Kaldı** | Artışın **%34,7'si**; sınır en az %40. Rastgele üç ölçümde %9,3 |
| 7 | Gerçek izlemede en az bir saat kayıpsız çalışma | **Ölçülmedi** | 6. koşul kaldığı için ölçüm izni açılamaz |
| 8 | Model hata verse de izleme sürüyor | Tamam | 6 test; pakette yan süreç öldürüldü, izleme sürdü |
| 9 | Ekranda hep "Alarm değildir" yazıyor | Tamam | 8 test; pakette üç genişlik, iki dil |
| 10 | Sonuç yoksa örnek veri gösterilmiyor | Tamam | 7 test |
| 11 | Ekranda adres, cihaz veya site adı yok | Tamam | 2 test; yalnız Yapay zekâ ekranı için geçerli |

### 6. koşul neden kaldı?

Model bir dilimi işaretlediğinde ekran en çok üç ölçüm söyler. Koşul şunu sorar: bu üçü olağan değerine çekilirse puandaki artışın en az %40'ı kayboluyor mu? 707 işaretli dilimde yanıt %34,7 oldu.

- **Seçilen ölçümler rastgele değil:** rastgele üç ölçüm yalnız %9,3 anlatıyor.
- **Sorun, artışın çok dağılması:** puanı ortalama 17,6 ölçüm birlikte yükseltiyor. Her adımda en iyisi seçilse bile üç ölçüm %36,0'da kalıyor. Dört ölçümle %43,6 olurdu.
- **Olası neden:** model yalnız sizin ev bilgisayarınızı öğrendi. Bu deneme ofis kayıtlarıyla yapıldı; model temiz ofis dilimlerinin de yarısından fazlasını (333'te 174) işaretledi, yani her şeyi biraz yabancı buldu.

Ölçüm sayısını dörde çıkarmak veya sınırı %34'e indirmek modeli geçirirdi. İkisi de **sonucu gördükten sonra kural değiştirmek** olur; yapılmadı. Yinelemek için: `python -m research.ai.research_permit why`.

### Bir saatlik gerçek ölçüm

Ölçüm izni yalnız öteki on koşul tamamken açılır. Bu yüzden hazırlık bu modelle tamamlanamadı: araç, ekran ve kayıt mekanizması hazır ve pakette denendi, ama açılmıyor. Fiziksel yakalama başlatılmadı.

## 5. Testler

| Takım | Sonuç |
|---|---|
| Windows sunucusu | 1.341 geçti, 24 atlandı |
| Araştırma | 941 geçti |
| Python servisleri, veritabanı istemeyen | 734 geçti, 1 atlandı |
| Python servisleri, Docker'daki PostgreSQL ile | 269 geçti |
| Vitest (88 dosya) | 1.143 geçti |
| TypeScript, ESLint | Bulgu yok |
| Ruff | Yeni bulgu yok (eskiden kalanlar sayılıyor) |
| Playwright, sunucu sürümü | 190 / 190, tek koşuda |
| Playwright, Windows sürümü | 47 / 47, tek koşuda |
| Paket: açılış, yeniden başlatma, giriş, kaynak, kodlar, tablet, durdurma, kayıtlı analiz, gölge, araştırma izni | Hepsi geçti |
| Paket: dokunma ve klavye, 360 / 390 / 820 / 1440 piksel | Geçti; dokunmatik genişliklerde küçük, örtülü veya taşan hedef 0 |

Atlanan testler yönetici yetkisi, geliştirici kipi veya ayrı motor ister; **geçmiş sayılmaz**. 1440 pikselde fare düzeni kullanılır; oradaki hedefler dokunma ölçüsünde değildir ve bu hata sayılmaz.

### Bulunan ve düzeltilen sorunlar

| Sorun | Düzeltme |
|---|---|
| Hazırlama aracı koşulların kanıtını uygulamanın bakmadığı klasöre yazıyordu | Araç düzeltildi, test eklendi |
| Araştırma bandı telefonda ekranın çoğunu kaplıyordu | Yerleşim küçültüldü |
| Ekran "modeller normal trafiği çok sık işaretledi" diyordu; üç model için de doğru değildi | "Hiçbiri kabul koşullarının hepsini geçmedi" yazıldı |
| İndirme bağlantısı kopunca baştan başlıyordu | Kaldığı yerden sürüyor |
| Paketin gölge denetimi puanı eski yerinde arıyordu | Denetim yeni yeri arıyor; puan şartı aynı |

### Performans

rc.11'in koduyla, hazır kayıtlar gerçek ağdan çok daha hızlı oynatıldı. **Canlı ağ kapasitesi ölçülmedi.** İki koşu yapıldı; ikincisinde bilgisayar yaklaşık iki kat yavaştı, bu yüzden aralık veriliyor.

| Ölçü | Olağan karışım | Yoğun UDP seli |
|---|---|---|
| Yakalama iş parçacığının paket başına işlemcisi, gölge kapalı → açık | 76 → 83 µs ve 145 → 163 µs (**+%9–13**) | 96 → 114 µs ve 173 → 216 µs (**+%19–25**) |
| Dört modelin bir dilimi değerlendirmesi, açıklamayla (p95) | 3,7–11,6 ms | Tek dilim oluştu, puan üretilmedi |
| Yan sürecin en yüksek belleği | 51 MB | 128 MB |
| Kuyrukta kaybolan | 0 | 0 |
| Sekiz kuralın kararları gölge açıkken | Aynı | Aynı |

Her on saniyede bir dilim oluştuğu için 12 ms'lik değerlendirme sorun değildir. Bağımsız kayıtta tek puan: LightGBM 0,13 ms, Isolation Forest 0,06 ms, autoencoder 0,08 ms (p95); eklenen bellek en çok 1,9 MB.

## 6. Windows paketi

| Bilgi | Değer |
|---|---|
| Dosya | `Agnobet-2.0.0-rc.11-Windows.zip`, 107.841.345 bayt |
| SHA-256 | `8cb541fc31bd1fa99898c55691def071c434fe4d3893985fa3d11d244d6a0320` |
| Kaynak | commit `7906343` |
| Liste denetimi | Listedeki 3.619 dosyanın hepsi tutuyor; arşiv ile açılmış klasör birebir aynı |
| Açılış | `AgNobet-kits\MASTER-14\AGNOBETI_AC.cmd`, ayrı deneme profiliyle |
| İçinde olmayanlar | Model, kayıt, özet ve kişisel bilgi |

Eski paketler, kurulu sürüm (rc.6) ve masaüstü kısayolu değişmedi. rc.10 arşivinin özeti yeniden hesaplandı, aynı.

## 7. Bilinen sınırlar

- Onaylı model yok. `PINNED_MODELS` boş, sekiz kuralın eşikleri ve uyarı kararları aynı.
- Kişisel model 8 Ocak 2027 20.19'da silinir ve uzatılamaz. Yalnız bu bilgisayarı, kendi ağınızda öğrendi.
- Kişisel günlerde "saldırı yoktu" bilgisi yalnız beyandır.
- Karışımlar yapaydır: küçük Linux cihazlarının 2018–2019 tarihli zararlı trafiği bilgisayarınızın adresine bindirildi.
- Bağımsız sonuç iki sanal Windows 7 bilgisayarından, tek laboratuvardan geliyor. Kabul için en az altı bilgisayar gerekiyordu.
- Kişisel model bağımsız kayıtta sınanmadı; yalnız bu bilgisayar için eğitildi. Orada aynı yöntem, o bilgisayarın kendi temiz süresiyle yeniden eğitildi.

## Korunanlar

`C:\Datasets`, üç günün ham kayıtları, özetler, modeller, eski paketler, `master-12` dalı ve diğer projeler olduğu gibi duruyor. Push, birleştirme, etiket veya yayın yapılmadı. Ek 47,6 GB indirilmedi.

## 6 Ocak sunumu

**Canlı yapay zekâ puanı gösterilemez**, çünkü 6. koşul kaldı. Aşağıdakilerin hepsi bugün, rc.11 paketinde çalışıyor.

| Sıra | Ekran | Ne söyleyebilirsiniz? |
|---|---|---|
| 1 | İzleme ve Tehditler | "Uyarıları sekiz açık kural veriyor. Yapay zekâ bu kararlara karışmıyor." |
| 2 | Yapay zekâ → **Kayıtlı analiz** | "Eğittiğimiz üç model hazır bir kayıtta şu anda gerçekten çalışıyor." Kayıt olarak **Hide and Seek karışımı**, model olarak **LightGBM** seçin: 15. dakikadan sonra puan yükselir, kurallar yanında görünür |
| 3 | Aynı ekranda **Normal ofis trafiği 2** | "Modeller temiz trafikte de yanılabiliyor. Bu yüzden canlıya almadık." Model olarak **Isolation Forest** seçin: temiz kayıtta 125 puanın 10'unu işaretler |
| 4 | Yapay zekâ → **Canlı analiz → Araştırma gösterimi** | "Bir modeli açmadan önce 11 koşul yazdık. Bu model 9'unu geçti, birinde kaldı; sınırı değiştirmedik." |
| 5 | Bu rapor | Üç günün karşılaştırması ve bağımsız veri sonucu |

Kayıtlı analizdeki kayıtlar hazırdır, canlı ağ değildir; ekran bunu yazar, siz de söyleyin.

**Söylemeyin:** "Yapay zekâ saldırıyı yakaladı" veya "saldırı olasılığı yüzde şu kadar". Ölçtüğümüz bu değil.

**Önceden yapın**

- **Sunumu bu bilgisayarla yapın.** Modeller ve hazır kayıtlar pakette yoktur, yalnız burada durur; başka bilgisayarda kayıtlı analiz açılmaz.
- En geç 5 Ocak'ta `AgNobet-kits\MASTER-14\AGNOBETI_AC.cmd` ile açıp 2. sırayı bir kez deneyin.
- İzleme ve Cihazlar sayfaları gerçek adres gösterebilir; yansıtmadan önce bakın.
- Üniversite ağında izleme açacaksanız yalnız kendi bilgisayarınızı izleyin ve ağın kurallarını önceden sorun. Açmadan da 2–5. sıralar gösterilebilir.
