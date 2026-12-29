# MASTER-09 · İkinci model denemesinin planı

25 Aralık 2026. Bu plan, ayrılmış altı bilgisayarın sonuçlarına bakılmadan **önce** kaydedildi. Makine tarafından okunan hali: [`deviation-plan.json`](../evidence/master-09/deviation-plan.json). Kod planla uyuşmuyorsa veya plan kaydedilmemişse deney çalışmaz; sonucu varsa ikinci kez çalışmaz.

## Neden ikinci deneme

İlk denemede (`m07-deviation-1`) Isolation Forest çok fazla normal trafik işaretledi ve reddedildi. O plan, sınırları ve sonucu değişmedi. İnceleme, modelin sıralamasının iyi olduğunu, sorunun **eşikte** olduğunu gösterdi: eşik, eğitim gününün yalnız son bölümünden geliyordu ve günün geri kalanını temsil etmiyordu.

## Ne değişti

| Konu | İlk deneme | Bu deneme |
|---|---|---|
| Girdi | 16 girdi, ikisi 10 dakika geriye bakar | 22 girdi, hiçbiri 10 dakika geriye bakmaz |
| İlk puan | 10 dakika sonra | yaklaşık 1 dakika sonra |
| Eşik | Günün son bölümü | Bütün gün: gün 6 parçaya bölünür, her parçayı onu ve çevresini (610 sn) görmemiş bir model puanlar |
| Puan | Tek bir 10 saniyelik pencere | Son bir dakikanın ortalaması (en az 3 pencere) |
| Model | 100 ağaç, 256 örnek | Aynı |

## Hangi bilgisayar ne için

- **Yöntemi seçmek için:** A, C, E, G, I. Bütün seçimler bunlara bakılarak yapıldı.
- **Onay için, bir kez:** B, D, F, H, J, K.

Eğitim çarşamba, ölçüm cuma günüdür. Her bilgisayar kendi modelini alır.

## Kaçırma ölçümü

Hiç konuşmayan bir model yük sınırlarını kolayca geçer. Bu yüzden her bilgisayarın cuma gününden iki parçanın üzerine gerçek zararlı yazılım trafiği bindirilir: hakai, hide_and_seek, mirai, muhstik, torii; her birinin ilk yarım saati ve altı saat sonraki yarım saati. Aynı parçanın temiz hali kontroldür. Aynı kayıtlar bugünkü V1 kurallarından da geçer.

Bir durumda bulaşmadan sonra en az 3 pencere eşiği aşarsa "fark edildi" sayılır.

## Karar kuralları

K1–K4 ilk denemenin aynısıdır ve aynı kodla hesaplanır. K5–K7 yenidir ve kararı yalnız zorlaştırır.

| Kural | Sınır |
|---|---|
| K1 | En az 6 bilgisayar ölçüldü |
| K2 | İşaretlenen pay: ortanca ≤ %2, en kötü ≤ %5; saatte ortanca ≤ 2 olay |
| K3 | Farklı başlangıç sayılarıyla sıralama uyumu ≥ 0,90 |
| K4 | Basit modele göre bilgisayarların en az 2/3'ünde daha iyi, ortanca kazanç ≥ 0,02 |
| K5 | Temiz yarım saatlerin en çok %10'unda "fark edildi" |
| K6 | V1 kurallarının sustuğu (≤ %20) en az bir zararlı yazılım yarım saatini ≥ %80 fark eder |
| K7 | Toplamda basit modelden daha çok durumu fark eder |

Yük geçmezse `REJECTED_LOAD`, kararsızsa `REJECTED_UNSTABLE`, K4–K7'den biri tutmazsa `NO_ADDED_VALUE`, hepsi tutarsa `RESEARCH_CANDIDATE`.

**İkincil ölçüm, karara girmez:** aynı model bütün gün yerine güne yayılmış sekiz yarım saatle eğitilir. Bu, uygulamanın kısa oturumlarından öğrenmenin mümkün olup olmadığını gösterir.

## Geliştirme bilgisayarlarındaki sonuç (seçimde kullanıldı, kanıt değildir)

Yük ortanca %0,52, en kötü %1,38, saatte 0,25 olay. Temiz yarım saatlerde 0/10. V1'in sustuğu hide_and_seek ilk yarım saatinde 10/10. torii hiç fark edilmedi.

## Bilinen sınırlar

- Onay bilgisayarları ilk denemede eski yöntemle ölçülmüştü; toplu sonuçları biliniyordu. Tamamen görülmemiş veri değildir.
- Zararlı yazılım küçük Linux cihazlarından gelir, ofis bilgisayarından değil. Bindirme yapaydır; örneğin zararlı yazılımın kullandığı DNS sunucusu ofis ağında yoktur.
- Kayıtlar 2017–2018 tarihlidir. Hiçbiri sizin ağınız değildir.
- Precision, recall ve benzerleri hesaplanmaz: yapay karışımda saldırının doğal sıklığı yoktur.

**Geçse bile** canlı kullanım izni vermez. Bunun için bağımsız etiketli veri ve kullanıcının kararı gerekir.
