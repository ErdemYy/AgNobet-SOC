# MASTER-13 · Üç model adayı: nihai teslim raporu

26–27 Aralık 2026 · Dal `master-13/ai`, başlangıç `de09302` · [Plan](MASTER_13_DENEY_PLANI.md) · [Model kartları](MASTER_13_MODEL_KARTLARI.md) · [Veri uygunluğu](MASTER_13_VERI_UYGUNLUGU.md) · Kanıtlar: `docs/evidence/master-13/`

## Kısa sonuç

1. **Üç adayın üçü de bu görevde gerçekten eğitildi** ve gerçek kayıtlarda puan üretti: Isolation Forest, LightGBM, Autoencoder.
2. **Hiçbiri kabul edilmedi.** Üçü de kuralların kaçırdığı yapay durumların bir kısmını gördü, ama temiz trafikte önceden yazılan sınırlardan fazla işaret verdi.
3. **Uygulamada denenebiliyor:** Ölçüm ve analiz → Model denemeleri → **Kayıt üzerinde dene**. Puan, sekiz kuralın aynı kayıttaki uyarılarıyla yan yana görünür.
4. **Canlı alarmı etkileyen model sayısı 0.** Onaylı model listesi boş, sekiz kuralın eşikleri ve kararları aynı.
5. **Bağımsız etiketli sınama yok.** İki uygun kaynak bulundu; indirme ve lisans kullanıcının onayını ister.

## Önceki sonuç, bu görevdeki sonuç, gereken deney

| | Ne | Durum |
|---|---|---|
| Önceki | MASTER-09: Isolation Forest, K5 2/12; kişisel 1/5 yarım saat, 23/40 karışım | Bilinerek başlandı |
| Bu görev | Aynı orman yeniden eğitildi; sayılar birebir çıktı. Autoencoder ve LightGBM ilk kez aynı bölmelerde ölçüldü | Aşağıda |
| Gereken | Yeni bir normal gün (yanlış işaret) ve bağımsız etiketli kayıt (yakalama) | Kullanıcının kararı |

## Ofis deneyi · `m13-three-1`

Altı bilgisayar, 37,33 temiz saat ve **yapay** 120 karışım. Üçlü sayılar üç tohumun sırasıyladır. Bütün veri daha önce görüldü; sonuçlar geliştirme sonucudur.

| Yöntem | Karar | Gördüğü yapay karışım (120) | Yanlış olay, saatte | Kuralların konuşmadığı yanlış olay, saatte | İşaretli temiz yarım saat (19) | İşaretli kontrol |
|---|---|---|---|---|---|---|
| Isolation Forest | NO_ADDED_VALUE | 101 / 103 / 96 | 1,02 / 1,71 / 1,07 | 0,94 / 1,39 / 0,94 | 5 / 7 / 7 | 2 / 4 / 3 (12'de) |
| LightGBM, hiç görmediği aile | NO_ADDED_VALUE | 105 / 104 / 104 | 0,46 / 0,46 / 0,46 | 0,32 / 0,32 / 0,32 | 1 / 1 / 2 | 16 / 19 / 17 (60'ta) |
| Autoencoder | REJECTED_LOAD | 106 / 108 / 103 | 2,63 / 3,05 / 2,33 | 1,98 / 2,25 / 1,79 | 6 / 5 / 4 | 5 / 6 / 4 (12'de) |
| *Sekiz V1 kuralı* | ana motor | 72 | 0,24 | – | – | – |
| *Medyan/sapma* | referans | 82 | 0,70 | 0,64 | 2 | 1 (12'de) |
| *Doğrusal yeniden kurma* | referans | 96 | 2,84 | 2,09 | 4 | 6 (12'de) |
| *Lojistik regresyon* | referans | 96 | 0,67 | – | 1 | 13 (60'ta) |
| *Hedef sayısı* | referans | 39 | 0,56 | – | 4 | 5 (60'ta) |

LightGBM'in ve lojistik regresyonun saatlik yanlış olayları ile işaretli temiz yarım saatleri, bütün aileleri görmüş modelle temiz cumada ölçüldü. Kurallarda "gördü", karışımın temiz ikizine göre fazladan uyarı demektir; bu yüzden kontrol sütunu onlar için hesaplanamaz. Kontrol yarım saatleri LightGBM'de beş ayrı modelle sayılır; bu yüzden payda 60'tır.

### Kurallar ve model yan yana (yapay karışımlar, ilk tohum)

| | İkisi de | Yalnız kurallar | **Yalnız model** | İkisi de görmedi | Temiz ikizi zaten işaretli, ayrı tutuldu |
|---|---:|---:|---:|---:|---:|
| Isolation Forest | 58 | 2 | **24** | 16 | 20 |
| LightGBM | 49 | 5 | **24** | 10 | 32 |
| Autoencoder | 39 | 3 | **17** | 11 | 50 |
| Medyan/sapma | 51 | 15 | **22** | 22 | 10 |

Kurallar 120 karışımın 48'ini kaçırdı. Ayrı tutulanlar da sayılsaydı yalnız modelin gördüğü sayı ormanda 31, LightGBM'de 38, autoencoder'da 37 olurdu. Bu fazlalık modelin başarısı sayılmaz, çünkü o yarım saatler karışım olmadan da işaretliydi.

**Sonradan düzeltilen sayım:** Deney, bir kuralın saatler süren kanıtının içine düşen her model işaretini "kural da gördü" diye saymıştı. Kuralın yalnız konuştuğu an sayılınca modelin tek başına kaldığı yanlış olaylar arttı. Tabloda düzeltilmiş sayı vardır ([three-after.json](../evidence/master-13/three-after.json)); yakalama sayıları ve kararlar değişmedi.

**Yayıncının bot akışları (zayıf etiket, görülmüş veri):** Üç bilgisayarın (B, D, F) gerçek trafiğindeki 599 bot penceresinde LightGBM ve orman neredeyse sustu. Üç tohumun toplamında LightGBM 1.797 pencerenin 3'ünü, orman 14'ünü işaretledi. Autoencoder 158'ini (%8,8) işaretledi; bu, temiz pencerelerdeki payından (%20,2) düşüktür. 599 pencerenin 504'ü puanlıydı. Yapay karışımlardaki yüksek sayılar gerçek yakalama oranı gibi okunmamalıdır.

## Kişisel iki gün · `m13-own-1`

1. gün (25 Aralık) eğitim, 2. gün (26 Aralık) ölçüm: 2,66 saat, 949 puanlı pencere, 5 tam yarım saat, **yapay** 40 karışım. İkinci gün artık bağımsız değildir. Kişisel sınırlar ofis K5'inden ayrıdır. Ham kayıt ve özetler yalnız bu bilgisayardadır.

| Yöntem | İşaretli dilim (≤ %2) | Saatte olay (≤ 2) | İşaretli temiz yarım saat (≤ %10) | V1'in sustuğu ilk yarım saatler (≥ %80) | Karar |
|---|---|---|---|---|---|
| Isolation Forest, üç tohum | %0,32 / 0,53 / 0,42 | 0,38 | **1/5**, üçünde de | hide_and_seek 4/4 | REJECTED |
| Autoencoder, üç tohum | %0 | 0 | 0/5 | **en çok 1/4** | REJECTED |
| Medyan/sapma | %0 | 0 | 0/5 | **2/4** | REJECTED |
| Doğrusal yeniden kurma | %0 | 0 | 0/5 | **2/4** | REJECTED |

İlk tohum önceki deneyin sayılarını aynen verdi (%0,32; 0,38; 1/5; 23/40).

### Sekiz kural aynı paketlerde

Kurallar 2. günün aynı ham kaydında ve aynı 40 karışımda çalıştırıldı. Çıkan pencereler saklanan özetle birebir aynı, okuma hatası 0.

- **Temiz günde kurallar 6 uyarı verdi** (saatte 2,25): 4'ü giden veri miktarı, 2'si düzenli bağlantı kuralından. Orman 1 yanlış olay ekledi; o anda hiçbir kural konuşmadı.
- Karışımların 24'ünde kurallar yeni bir uyarı ekledi, orman 23 / 22 / 23'ünü işaretledi. Bunların 10'unun temiz ikizi de işaretliydi.

| 40 yapay karışım | İkisi de | Yalnız kurallar | **Yalnız model** | İkisi de görmedi | Temiz ikizi zaten işaretli |
|---|---:|---:|---:|---:|---:|
| Isolation Forest | 10 / 9 / 9 | 8 / 9 / 9 | **3 / 3 / 4** | 9 / 9 / 8 | 10 |
| Autoencoder | 0 / 0 / 3 | 24 / 24 / 21 | 0 / 0 / 1 | 16 / 16 / 15 | 0 |
| Medyan/sapma | 1 | 23 | 2 | 14 | 0 |
| Doğrusal | 8 | 16 | 2 | 14 | 0 |

Ofis bilgisayarlarında eğitilen LightGBM bu ağda daha gürültülüydü: işaretli dilim 1. gün %3,0–9,0, 2. gün %0,5–2,8; temiz yarım saatlerin 8'de 2–5'i ve 5'te 1–5'i. Başka bir ağda öğrenilen model olduğu gibi kullanılamaz.

### 138. dakikadaki işaret

- Art arda üç pencere, 30 saniye. En yüksek puan eşiğin **%3,5** üstünde; üç pencerenin en düşüğü %0,25 üstünde. 949 puanın 4'ü daha eşiğin %5 altına kadar yaklaştı.
- Çevresindeki on dakikanın tamamı puanlıydı; boşluk veya ısınma etkisi yok. İşaretler arası 60 saniyeden kısa olduğu için tek olay sayıldı.
- Olağandan **yüksek** olan ölçümler: son bir dakikada denenen farklı adres, bağlanılan farklı adres, açık bağlantı, gelen paket ve bayt payı, saniyedeki bayt.
- Bu fark ölçülmüştür, nedeni kanıtlanmamıştır. Süre veriden çıkarılmadı. Değerler yalnız yerel dosyadadır.

### Dondurulan iki günlük aday

İki gün artık eğitimdir: 2.393 pencereyle bir orman eğitildi ve eşiğiyle birlikte donduruldu (`WAITS_FOR_A_NEW_DAY`). Yeni bir günde en az **10 geçerli, tam ve temiz yarım saat** birikince **bir kez** ölçülür. O ana kadar araç yalnız geçerli süreyi söyler, sonucu söylemez. Aday ve 1. günün özeti 8 Ocak, 2. günün özeti 9 Ocak 2027'den sonra araç ilk çalıştığında silinir.

## Ölçütler

Bağımsız precision, recall, F1, PR-AUC, ROC-AUC, karışıklık matrisi ve olay gecikmesi: `null`. Neden: bağımsız etiketli kayıt yok; yapay karışımda saldırının doğal sıklığı yoktur. Hiçbir yerde puan yüzdeye çevrilip olasılık diye yazılmadı.

## Uygulamaya bağlantı

**Model denemeleri** sayfası üç sekmeye ayrıldı: **Canlı tespit**, **Kayıt üzerinde dene**, **Teknik ayrıntılar**.

| Konu | Nasıl çalışıyor |
|---|---|
| Başlatma | Kayıt ve model seçilir, **Analizi başlat**'a basılır. Ayrı ve sınırlı bir yerel süreç, gerçek model dosyasıyla kaydın paketlerini inceler |
| Seçenekler | Dört model (üç aday ve medyan/sapma), beş kayıt: iki normal, üç yapay karışım. Liste kodda sabittir; dosya yolu, model yükleme veya komut kabul edilmez |
| Denetim | Model ve kayıt dosyası özetiyle sabitlenir. Farklı dosya, değişik girdi sırası veya eski şema açılmaz ve nedeni yazılır |
| Yetki | Yalnız bu bilgisayardaki oturum; CSRF ve kaynak denetimi zorunlu. Tablet başlatamaz. Okuma isteği hiçbir şey başlatmaz |
| Durdurma | **Durdur** süreci bitirir. Aynı anda tek deneme olur. Çıkış yapınca sonuç silinir, başka kullanıcı göremez |
| Canlı sistem | Uyarı, olay, bildirim, topoloji ve sayaçlar değişmez. Sekiz kural kayıtta ayrı bir bellekte çalışır |
| Komut satırı | Aynı işlev: `python -m research.ai.trials run <model> <kayıt>` |

Yirmi model/kayıt birleşiminin hepsi çalıştırıldı (3,6–7,3 saniye). İlk geçerli puan kaydın 100. saniyesinde çıkıyor.

Tablo, işaretlenen bölüm sayısını verir. İki normal kayıtta her işaret yanlıştır.

| Kayıt | Isolation Forest | LightGBM | Autoencoder | Medyan/sapma | Kural uyarısı |
|---|---:|---:|---:|---:|---:|
| Normal 1 | 0 | 0 | 0 | 0 | 1 |
| Normal 2 | 3 | 1 | 0 | 2 | 0 |
| Hide and Seek karışımı | 1 | 1 | 1 | 5 | 1, zararlı trafikten önce |
| Hakai karışımı | 6 | 1 | 3 | 2 | 3, biri zararlı trafikten önce |
| Torii karışımı | 1 | 6 | 0 | 1 | 1, zararlı trafikten önce |

Bunlar tek bir bilgisayardan seçilmiş örneklerdir, başarı ölçümü değildir. Örnekteki LightGBM, Hakai ve Torii'yi eğitimde gördü, Hide and Seek'i görmedi; sayfa bunu yazar.

### Canlı yan yol: hazır, kapalı, yalnız kayıtla sınandı

AI-03 yan yolu artık bu modellerin girdi sözleşmesini ve bir dakikalık puan ortalamasını biliyor. **Onaylı model listesi (`PINNED_MODELS`) boştur, canlıda model çalışmaz.** Kayıttan oynatmayla ölçülenler:

- Dört model, beş kayıt: yan süreçteki 20 puan dizisi, uygulamadaki denemeyle aynı pencerelerde ve yuvarlama sınırında aynı (en büyük fark 0,0000005). Kuyruk kaybı 0. ([three-stream.json](../evidence/master-13/three-stream.json))
- **34 sabit girdide sekiz kuralın kararları birebir aynı:** 34 / 34, dört model yan yolda açıkken ve kapalıyken, MASTER-07'deki özetlerle de aynı. 4,35 milyon paket, 2.119 kural sinyali, okuma hatası 0. Modeller bu girdilerin 7'sinde toplam 292.552 puan üretti; ötekiler ilk puana yetmeyecek kadar kısadır. ([three-parity.json](../evidence/master-13/three-parity.json))
- **Yan yolun atladığı kayıt ayrı sayılır.** Oynatma gerçek ağdan çok daha hızlıdır ve yan yolu beklemez: bir girdide (torii) yan yol 19.031 paket kaydını atladı, ötekilerde 0. Kurallar hiçbir paketi kaybetmedi.
- **Maliyet, dört model birlikte:** bir pencere için ortanca 0,56 ms, p95 0,80 ms. Yan süreç normal trafikte 50 MiB, yoğun yapay UDP yükünde 127 MiB bellek ayırdı; kapanışı en çok 0,14 saniye sürdü. ([three-cost.json](../evidence/master-13/three-cost.json))
- **Ana motorun paket başına işlemci süresi:** normal trafikte 95,2 → 93,8 µs (fark ölçüm oynaması), yoğun yapay yükte 107,3 → 124,0 µs (%16 fazla). Kararlar aynıdır. Ana motor yan yolu beklemez.

### İncelemede bulunan ve düzeltilen hatalar

| Hata | Etkisi | Durum |
|---|---|---|
| Çıkış ile saniyelik oturum denetimi iki kilidi ters sırada alıyordu | Bellekte deneme sonucu varken (eski sürümlerde yalnız canlı yapay zekâ denemesi açıkken) nadir bir zamanlamada sunucu kilitlenebilirdi | Düzeltildi; testi eski kodda başarısız |
| Bitmiş deneme, sonucu yazılmadan "tamamlandı" görünebiliyordu | Sayfa "okunamadı" deyip takibi bırakırdı | Düzeltildi; testi eski kodda başarısız |
| 0,7 saniyeden yavaş yanıt her seferinde iptal ediliyor, tek kayıp yanıt takibi bitiriyordu | Sayfa takılı kalabilir, Durdur düğmesi kaybolabilirdi | Düzeltildi; testleri eski kodda başarısız |
| Eşiğe çok yakın puan tabloda eşikle aynı görünüyordu | "0,55 / 0,55, eşiğin üstünde" | Tabloda altı basamak |
| Sayfa, modelin "bu bilgisayarı" öğrendiğini söylüyordu | Kullanıcının kendi bilgisayarı sanılabilirdi | "Kayıttaki ofis bilgisayarı" |
| `own_training train` yeni günün sonucunu erken gösterebilirdi | "Bir kez ölç" kuralını bozardı | Aday beklerken komut çalışmaz |

## Yeniden üretim

Proje klasöründe, PowerShell ile. Hiçbiri kayıt başlatmaz.

```powershell
# Tek komutluk örnek (yaklaşık 7 sn)
.\.venv-agnobet\Scripts\python.exe -m research.ai.trials run isolation-forest mixed-hide-and-seek

# Adayı kayıtlı reçeteyle yeniden eğit, kanıtla karşılaştır
.\.venv-agnobet\Scripts\python.exe -m research.ai.three_again isolation_forest     # ~10 sn
.\.venv-agnobet\Scripts\python.exe -m research.ai.three_again lightgbm             # ~20 sn
.\.venv-agnobet\Scripts\python.exe -m research.ai.three_again autoencoder          # ~60 sn

# Deneyin saklanan sonucu
.\.venv-agnobet\Scripts\python.exe -m research.ai.three told
```

26 Aralık'ta her adaydan bir model böyle yeniden eğitildi (H bilgisayarı ve `hide_and_seek` görmemiş LightGBM, ilk tohum); eşik, işaret sayıları ve **model dosyasının özeti** kanıttakiyle aynı çıktı ([three-again.json](../evidence/master-13/three-again.json)). Eksik kayıt veya paket varsa komut neyin gerektiğini adıyla yazar.

## Kaynak ölçümleri

Bu bilgisayarda, yalnız işlemciyle ölçüldü. Ekran kartı gerekmez. Üç adayın deneyi 406 saniye sürdü.

| | Bir eğitim, ortanca / en uzun | Eğitimde en yüksek bellek | En büyük model dosyası | Bir puan, p50 / p95 |
|---|---|---:|---:|---|
| Isolation Forest | 0,23 / 0,51 sn | 220 MiB | 279 kB | 0,19 / 0,26 ms |
| Autoencoder | 9,3 / 15,5 sn | 196 MiB | 16,7 kB | 0,22 / 0,27 ms |
| LightGBM | 8,6 / 10,9 sn | 305 MiB | 358 kB | 0,17–0,40 / 0,21–0,52 ms |
| *Medyan/sapma* | 0,04 / 0,05 sn | 253 MiB | 2,9 kB | 0,01 / 0,01 ms |

Uygulamadaki 45 dakikalık bir deneme 3,6–7,3 saniye sürer ve ilk geçerli puan kaydın 100. saniyesinde çıkar. Pakete yeni kütüphane eklenmedi. Bunlar kayıttan oynatma ölçümleridir; gerçek ağ kapasitesi veya sürücü kaybı ölçülmedi (`null`).

## Testler

Son kodla (`7218ceb`, paketin kaynağı):

| Test | Sonuç |
|---|---|
| Windows sunucusu, bütün testler | 1.221 geçti, 19 atlandı |
| Araştırma | 801 geçti |
| Web birim testleri | 1.103 geçti |
| Windows tarayıcı testleri, gerçek yerel API ve gerçek modelle, paketteki arayüzün aynısında | 46 / 46 |
| Servisler ve veri sözleşmesi, veritabanı istemeyenler | servisler 690, sözleşme 45 geçti |
| Betikler | 64 + 5 geçti |
| Tür denetimi (`tsc`, `mypy`), lint (`eslint`, Ruff) | temiz; yeni Ruff bulgusu 0 |
| Paket denemeleri | 13 / 13 |
| Dokunma ve klavye (`touch` denemesi) | 256 ekran durumu: 4 genişlik, 2 dil; bulgu 0 |
| Sunucu sürümünün tarayıcı testleri (geçici PostgreSQL ve Redis) | 190 / 190, tek koşuda |
| Servislerin veritabanı isteyen testleri (aynı geçici servisler) | 269 geçti |

**Bu görevin istediği durumlar:** gerçek model dosyası; komut satırı = yerel süreç = arayüz; iki farklı kayıtta farklı puan; eksik, bozuk ve değiştirilmiş model; değişik girdi sırası; boş kayıt; veri boşluğu; çıkış; iptal; çift başlatma; sınırlı kuyruk; kapanış. Bunlar `test_ai_trial.py`, `test_ai_deviation_shadow.py` ve `trials.spec.ts` içindedir. Birim testlerindeki trafik ve modeller uydurmadır; gerçek dosyalar son testlerde, tarayıcı testinde ve paket denemesinde kullanılır.

**İlk koşularda takılanlar:** İki araştırma testi, ürünün araştırma kodundan yalnız tek yan süreçte yararlandığını varsayıyordu; ikinci yan süreç eklendi ve liste yine kesin tutuldu. Tarayıcı testlerinin bir koşusu, arayüzün sabit dosyaları kopyalanmadığı için boşa gitti. Kişisel kural ölçümü ilk denemede benim koyduğum süre sınırıyla kesildi; bu yüzden 2. günün ham kaydı iki kez okundu.

**Kaynak koruması:** Paket denemeleri sırasında aynı bilgisayarda büyük bir derleme çalışıyordu. Uygulamanın kendi koruması, işlemci veya bellek dolunca denemeleri birkaç kez durdurdu. Koruma ve sınırlar değiştirilmedi; yarıda kalanlar yinelendi ([package.json](../evidence/master-13/package.json)).

**27 Aralık'ta tamamlananlar:** Dokunma denemesi ve Docker isteyen testler 26 Aralık'ta bellek yetmediği için yarım kalmıştı. Bilgisayar sakinken tamamlandı ve üründe düzeltilecek bir sorun çıkmadı. Dokunma denemesi, her biri klavye ve kenara dokunma bölümünü de içeren dört kısa koşuya bölündü (`TOUCH_SIZES`).

**Denemenin kendisinde bulunan boşluk:** 390 genişliğindeki ilk koşuda İngilizce demo sayfası, düğmeleri gelmeden ölçülmüş ve boş ölçüm geçmiş sayılmıştı. `touch.cjs` artık düğmeleri bekler ve hiç düğme ölçülmeyen sayfayı reddeder; 390 genişliği yeniden ölçülüp geçti. Öteki koşularda en az bir düğme ölçülmeyen sayfa yoktu.

**Koşulmayanlar:** `test_encrypted_synthetic_database_and_evidence_restore` (Docker'ı kendisi başlatmak ister, deponun koruması bunu yasaklar) ve gerçek motor isteyen testler (`engines`, `live`). Geçmiş sayılmadı.

## Teslim edilenler

| | |
|---|---|
| Paket | `Agnobet-2.0.0-rc.10-Windows.zip`, yerel aday, **yayımlanmadı** |
| SHA-256 | `359d048f7774dae0533c419ced27d647f925f043ee517be9e99fa9591d8f64a5` |
| Paketin kaynağı | `7218ceb`; sonraki commit'ler yalnız belge, kanıt ve deneme betiğidir |
| Açılış | `AgNobet-kits/MASTER-13/AGNOBETI_AC.cmd` (deneme profiliyle) |
| Pakette olmayanlar | Model dosyaları, deneme kayıtları ve kişisel veriler; yalnız bu bilgisayardadır |
| Kod | Yerel `master-13/ai` dalı; push, birleştirme, etiket veya kurulum yapılmadı |

## Bilinen sınırlar

- Bütün ofis verisi ve iki kişisel gün daha önce görüldü. Buradaki hiçbir sayı bağımsız başarı değildir.
- Karışımlar yapaydır; gerçek yakalama oranı bilinmiyor.
- CICIDS2017'nin yayıncı koşullarının yerel kaydı yok; yalnız araştırmada ve atıfla kullanılır.
- Canlı yan yol gerçek ağda bu modellerle hiç çalıştırılmadı.
- rc.10 yayımlanmadı ve kurulmadı. Kurulu sürüm ve masaüstü kısayolu rc.6'dır.
