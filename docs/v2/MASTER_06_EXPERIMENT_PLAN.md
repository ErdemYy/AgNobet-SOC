# MASTER-06 deney planı (ön kayıt)

**Kimlik:** `m06-flow-1` · **Kapsam:** `FLOW_RESEARCH_ONLY` · **Kullanım:** geliştirme
**Makine tarafından doğrulanan tanım:** `docs/evidence/master-06/flow-experiment.json`
(kod: `research/ai/flow_pilot.py`; `run` komutu, bu tanım commit edilmemişse veya kod, veri özeti,
etiket haritası ya da plan değişmişse çalışmayı reddeder).

Bu plan final-2 değildir ve kullanıcı adına verilmiş bir bağımsız değerlendirme onayı sayılmaz.

## Onay

Kullanıcının MASTER-06 iletisi: `TRAIN_LOCAL=EVET`, `AIT_PILOT_2=EVET`, `DATA_LOCAL=EVET`. İzin yalnız
yerel araştırma eğitimini kapsar. Canlı etkinleştirme, dağıtım ve ayrılmış veri kapsam dışıdır.

## Ön kayıttan önce bilinenler

Dürüstlük için: aşağıdakiler plan yazılırken **biliniyordu**. Hiçbir model eğitilmemiş, hiçbir model
çıktısı görülmemişti.

- Etiket adlarının akış sayıları, zaman aralıkları ve uçları.
- 10 saniyelik pencere başına sınıf desteği: russellmitchell 121, fox 21 yatay tarama penceresi.
- Taramanın birkaç dakikada binlerce hedefe gittiği. Bu nedenle yalın "kaç farklı hedef" kuralının
  taramanın büyük bölümünü bulması bekleniyordu.
- Kod, eğitim yapmadan (`check`) ve uydurma akışlarla (`synthetic`) çalıştırıldı.

## Soru

Bir AIT ortamının akış başlangıçlarıyla eğitilen model, diğer ortamda yatay makine keşfi pencerelerinden
yalın hedef sayımının kaçırdıklarını, daha fazla normal etiketli olay işaretlemeden bulabiliyor mu?

Dikey port taraması, web taraması, DoS/DDoS, gerçek ev ağı ve paket modeli bu sorunun dışındadır.
RC4'ün desteklediği "hızlı TCP port taraması" ile kesişim yalnız 10 saniyede en az 20 uç noktaya giden
yatay biçimdedir. `service_scan` (dikey) ortam başına yalnız 4–8 pencere verdiği için sorulmadı ve sayı
büyütmek için hedefe **katılmadı**.

## Veri ve gruplar

| Ortam | Rol | Sınıf desteği (pencere) | Tarayan cihaz | Tarama olayı |
|---|---|---|---|---|
| russellmitchell | geliştirme | 121 tarama, 110.524 normal | 1 | 1 |
| fox | geliştirme | 21 tarama, 118.967 normal | 1 | 1 |

Kaynak: AIT Netflow v2, `10.5281/zenodo.13168643`. Altı ortam (harrison, santos, shaw, wardbeck, wheeler,
wilson) kodda adıyla reddedilir. İki ortam bu deneyden sonra **görülmüş** sayılır.

## Bölünme

- Bir ortam bütünüyle eğitim, diğeri bütünüyle değerlendirme tarafında. Satır bölme yok.
- Kalibrasyon: eğitim ortamındaki her cihazın normal pencerelerinin ilk %20'si. Ardından 620 s boşluk
  bırakılır; en uzun özellik belleği 600 s'dir.
- Dönüşüm, medyan, ölçek, ağırlık ve eşik yalnız eğitim ortamından öğrenilir.
- **Uygunluk (mevcut `models.MIN_UNITS`, değişmedi):** sınıf başına en az 30 eğitim penceresi.

| Yön | Eğitim taraması | Durum |
|---|---:|---|
| russellmitchell → fox | 121 | eğitilir; ancak değerlendirme tarafında 21 (<30) tarama var |
| fox → russellmitchell | 21 | **eğitilmez** (21/30) |

Sonuç olarak iki yönlü karşılaştırma kurulamıyor. Tek yönden çıkabilecek **en iyi** karar
`INSUFFICIENT_DATA`'dır. Bu, sonuç görülmeden böyle sabitlenmiştir.

## Adaylar ve karşılaştırmalar

| Yöntem | Ayar |
|---|---|
| `logistic` (ilk aday) | işaretli log1p, medyan + eksiklik bayrağı, L2 C=1, dengeli sınıf |
| `lightgbm` (kontrollü karşılaştırma) | AI-02B ayarları, değiştirilmedi |
| `start_spread` (yalın kural) | 10 dakikada 86'dan fazla hedef |
| `one_column` | penceredeki hedef sayısı, kalibrasyon en yükseğinin üstü |
| `robust_behaviour` | normal medyanlardan uzaklık; yetersiz ölçekte çekimser |

Eşik: kalibrasyon penceresinin en yüksek puanının üstü. AI-02B kök neden incelemesi, %1 bütçe ile sıfır
olay şartının birbiriyle çeliştiğini gösterdi. AI-02B'nin %1 noktası yalnız bilgi olarak raporlanır.
Ayar araması yok. Tohum 20261222, tekrar aynı, diğer 20261223.

`NOT_COMPARABLE`: V1 (paket ve yanıt zamanı ister), dondurulmuş yayılma kuralı (yanıtlanma payı pencere
sonunda bilinmiyor), AI-02B modelleri (başka şema).

## Başarısızlık kuralları

1. Değerlendirilen bir yönde, `start_spread`'in kaçırdığından fazla pencere kazanmıyorsa.
2. `start_spread`'den fazla normal etiketli olay işaretliyorsa.
3. İki yön de değerlendirilmişse ve kazanç yalnız birindeyse.
4. Karıştırılmış etiketle eğitilen aynı model, taramaların en az yarısı kadarını buluyorsa.
5. Aynı tohumla tekrar aynı puanları vermiyorsa.
6. `one_column` en az onun kadar taramayı, daha fazla olay işaretlemeden buluyorsa.

Herhangi biri → `REJECTED`. Hiçbiri yoksa ama bir yön eğitilemediyse ya da değerlendirme tarafında 30'dan
az tarama penceresi varsa → `INSUFFICIENT_DATA`. Aksi halde → `RESEARCH_ONLY`. Bu deneyden ürün adayı
çıkamaz.

## Ölçüm kapısı

Etiketler yayıncıya aittir ve bağımsız değildir. Precision, recall, F1, PR-AUC ve ROC-AUC `null` kalır.
Yalnız sayılar raporlanır.

## Bütçe

Yön ve model başına 5 eğitim (ana, tekrar, başka tohum, karışık etiket, yalnız eksiklik), 60 dakika,
4 iş parçacığı, en az 1,5 GB boş RAM.

## Sapmalar

Ön kayıttan sonraki her sapma buraya tarihiyle yazılır. Şu an: yok.
